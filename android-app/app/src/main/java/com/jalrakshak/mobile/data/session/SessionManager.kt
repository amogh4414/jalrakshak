package com.jalrakshak.mobile.data.session

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import com.jalrakshak.mobile.BuildConfig
import com.jalrakshak.mobile.domain.model.UserProfile
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import java.net.URI
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Pure URL normalization & HTTPS validation utility (unit-testable without Android runtime).
 */
object ServerUrlPolicy {
    fun normalizeAndValidate(raw: String): Result<String> {
        val trimmed = raw.trim().trimEnd('/')
        if (trimmed.isEmpty()) {
            return Result.failure(IllegalArgumentException("Enter the backend HTTPS URL."))
        }
        val uri = runCatching { URI(trimmed) }.getOrNull()
            ?: return Result.failure(IllegalArgumentException("Enter a valid URL (for example, https://your-tunnel.devtunnels.ms)."))
        val scheme = uri.scheme?.lowercase()
        val host = uri.host?.lowercase()
        if (host.isNullOrBlank()) {
            return Result.failure(IllegalArgumentException("URL must include a hostname."))
        }
        val isLocalLoopback = host == "127.0.0.1" || host == "localhost" || host == "10.0.2.2"
        if (scheme == "https") {
            return Result.success(trimmed)
        }
        if (scheme == "http" && isLocalLoopback) {
            return Result.success(trimmed)
        }
        return Result.failure(
            IllegalArgumentException(
                "Use HTTPS for remote backends (HTTP is only allowed for localhost, 127.0.0.1, or 10.0.2.2)."
            )
        )
    }

    fun isExpired(expiresAtEpochMs: Long, nowEpochMs: Long = System.currentTimeMillis()): Boolean {
        return expiresAtEpochMs <= nowEpochMs
    }
}

/**
 * Stores opaque Bearer access tokens encrypted with Android Keystore AES-256-GCM.
 * Never logs token values or credentials.
 */
class SessionManager(context: Context) {

    private val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
    private val json = Json { ignoreUnknownKeys = true }

    private val _baseUrl = MutableStateFlow(loadBaseUrl())
    val baseUrl: StateFlow<String> = _baseUrl.asStateFlow()

    private val _activeJobId = MutableStateFlow(prefs.getString(KEY_ACTIVE_JOB, null))
    val activeJobId: StateFlow<String?> = _activeJobId.asStateFlow()

    @Volatile
    private var cachedToken: String? = null

    @Volatile
    private var cachedExpiresAt: Long = 0L

    init {
        cachedToken = decrypt(prefs.getString(KEY_ENCRYPTED_TOKEN, null))
        cachedExpiresAt = prefs.getLong(KEY_EXPIRES_AT, 0L)
        if (cachedToken != null && ServerUrlPolicy.isExpired(cachedExpiresAt)) {
            clearSession()
        }
    }

    private fun loadBaseUrl(): String {
        return prefs.getString(KEY_BASE_URL, BuildConfig.DEFAULT_BASE_URL)
            ?.takeIf { it.isNotBlank() }
            ?: BuildConfig.DEFAULT_BASE_URL
    }

    fun updateBaseUrl(rawUrl: String): Result<String> {
        val validated = ServerUrlPolicy.normalizeAndValidate(rawUrl)
        validated.onSuccess { clean ->
            prefs.edit().putString(KEY_BASE_URL, clean).apply()
            _baseUrl.value = clean
        }
        return validated
    }

    fun saveSession(token: String, expiresInSeconds: Long, user: UserProfile) {
        val expiresAt = System.currentTimeMillis() + (expiresInSeconds.coerceAtLeast(60L) * 1000L)
        val encrypted = encrypt(token)
        val userJson = json.encodeToString(user)
        prefs.edit()
            .putString(KEY_ENCRYPTED_TOKEN, encrypted)
            .putLong(KEY_EXPIRES_AT, expiresAt)
            .putString(KEY_USER_PROFILE, userJson)
            .apply()
        cachedToken = token
        cachedExpiresAt = expiresAt
    }

    fun updateCachedUser(user: UserProfile) {
        prefs.edit().putString(KEY_USER_PROFILE, json.encodeToString(user)).apply()
    }

    fun getValidToken(): String? {
        val token = cachedToken ?: return null
        if (ServerUrlPolicy.isExpired(cachedExpiresAt)) {
            clearSession()
            return null
        }
        return token
    }

    fun getExpiresAtEpochMs(): Long = cachedExpiresAt

    fun getCachedUser(): UserProfile? {
        val raw = prefs.getString(KEY_USER_PROFILE, null) ?: return null
        return runCatching { json.decodeFromString<UserProfile>(raw) }.getOrNull()
    }

    fun setActiveJobId(jobId: String?) {
        val clean = jobId?.trim()?.takeIf { it.isNotEmpty() }
        if (clean == null) {
            prefs.edit().remove(KEY_ACTIVE_JOB).apply()
        } else {
            prefs.edit().putString(KEY_ACTIVE_JOB, clean).apply()
        }
        _activeJobId.value = clean
    }

    fun clearSession() {
        cachedToken = null
        cachedExpiresAt = 0L
        prefs.edit()
            .remove(KEY_ENCRYPTED_TOKEN)
            .remove(KEY_EXPIRES_AT)
            .remove(KEY_USER_PROFILE)
            .remove(KEY_ACTIVE_JOB)
            .apply()
        _activeJobId.value = null
    }

    private fun getOrCreateKey(): SecretKey {
        val keyStore = KeyStore.getInstance(ANDROID_KEYSTORE).apply { load(null) }
        val existing = keyStore.getKey(KEY_ALIAS, null) as? SecretKey
        if (existing != null) return existing

        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, ANDROID_KEYSTORE)
        val spec = KeyGenParameterSpec.Builder(
            KEY_ALIAS,
            KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT,
        )
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256)
            .build()
        generator.init(spec)
        return generator.generateKey()
    }

    private fun encrypt(plainText: String): String {
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.ENCRYPT_MODE, getOrCreateKey())
        val iv = cipher.iv
        val cipherBytes = cipher.doFinal(plainText.toByteArray(Charsets.UTF_8))
        val combined = ByteArray(1 + iv.size + cipherBytes.size)
        combined[0] = iv.size.toByte()
        System.arraycopy(iv, 0, combined, 1, iv.size)
        System.arraycopy(cipherBytes, 0, combined, 1 + iv.size, cipherBytes.size)
        return Base64.encodeToString(combined, Base64.NO_WRAP)
    }

    private fun decrypt(encoded: String?): String? {
        if (encoded.isNullOrBlank()) return null
        return runCatching {
            val combined = Base64.decode(encoded, Base64.NO_WRAP)
            val ivSize = combined[0].toInt() and 0xFF
            val iv = combined.copyOfRange(1, 1 + ivSize)
            val cipherBytes = combined.copyOfRange(1 + ivSize, combined.size)
            val cipher = Cipher.getInstance(TRANSFORMATION)
            cipher.init(Cipher.DECRYPT_MODE, getOrCreateKey(), GCMParameterSpec(128, iv))
            String(cipher.doFinal(cipherBytes), Charsets.UTF_8)
        }.getOrNull()
    }

    companion object {
        private const val PREFS_NAME = "jalrakshak_secure_session"
        private const val ANDROID_KEYSTORE = "AndroidKeyStore"
        private const val KEY_ALIAS = "jalrakshak_bearer_key_v1"
        private const val TRANSFORMATION = "AES/GCM/NoPadding"
        private const val KEY_ENCRYPTED_TOKEN = "encrypted_bearer_token"
        private const val KEY_EXPIRES_AT = "expires_at_epoch_ms"
        private const val KEY_USER_PROFILE = "cached_user_profile"
        private const val KEY_BASE_URL = "backend_base_url"
        private const val KEY_ACTIVE_JOB = "active_job_id"
    }
}

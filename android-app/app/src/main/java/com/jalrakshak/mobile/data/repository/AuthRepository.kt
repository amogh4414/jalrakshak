package com.jalrakshak.mobile.data.repository

import com.jalrakshak.mobile.data.remote.ApiResult
import com.jalrakshak.mobile.data.remote.JalRakshakApiClient
import com.jalrakshak.mobile.data.session.SessionManager
import com.jalrakshak.mobile.domain.model.*
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

class AuthRepository(
    private val api: JalRakshakApiClient,
    private val sessionManager: SessionManager,
) {
    private val _sessionState = MutableStateFlow<AuthSessionState>(AuthSessionState.Restoring)
    val sessionState: StateFlow<AuthSessionState> = _sessionState.asStateFlow()

    val baseUrl: StateFlow<String> = sessionManager.baseUrl
    val activeJobId: StateFlow<String?> = sessionManager.activeJobId

    fun updateBaseUrl(rawUrl: String): Result<String> = sessionManager.updateBaseUrl(rawUrl)

    fun setActiveJobId(jobId: String?) {
        sessionManager.setActiveJobId(jobId)
        val current = _sessionState.value
        if (current is AuthSessionState.Authenticated) {
            _sessionState.value = current.copy(activeJobId = jobId)
        }
    }

    suspend fun restoreSession() {
        val token = sessionManager.getValidToken()
        if (token == null) {
            _sessionState.value = AuthSessionState.Unauthenticated
            return
        }
        when (val result = api.getSession()) {
            is ApiResult.Success -> {
                sessionManager.updateCachedUser(result.data)
                _sessionState.value = AuthSessionState.Authenticated(
                    user = result.data,
                    activeJobId = sessionManager.activeJobId.value,
                    expiresAtEpochMs = sessionManager.getExpiresAtEpochMs(),
                )
            }
            is ApiResult.Error -> {
                if (result.isUnauthorized) {
                    sessionManager.clearSession()
                    _sessionState.value = AuthSessionState.SessionExpired(
                        "Your previous session expired. Please sign in again."
                    )
                } else {
                    // Offline/transient error: retain cached user so user can retry cleanly
                    val cached = sessionManager.getCachedUser()
                    if (cached != null) {
                        _sessionState.value = AuthSessionState.Authenticated(
                            user = cached,
                            activeJobId = sessionManager.activeJobId.value,
                            expiresAtEpochMs = sessionManager.getExpiresAtEpochMs(),
                        )
                    } else {
                        _sessionState.value = AuthSessionState.Unauthenticated
                    }
                }
            }
        }
    }

    suspend fun login(userId: String, password: String): ApiResult<UserProfile> {
        return when (val result = api.login(userId, password)) {
            is ApiResult.Success -> {
                val payload = result.data
                sessionManager.saveSession(
                    token = payload.accessToken,
                    expiresInSeconds = payload.expiresIn,
                    user = payload.user,
                )
                val expiresAt = sessionManager.getExpiresAtEpochMs()
                _sessionState.value = AuthSessionState.Authenticated(
                    user = payload.user,
                    activeJobId = sessionManager.activeJobId.value,
                    expiresAtEpochMs = expiresAt,
                )
                ApiResult.Success(payload.user)
            }
            is ApiResult.Error -> result
        }
    }

    suspend fun registerVillage(request: RegisterVillageRequest): ApiResult<RegisterVillageResponse> =
        api.registerVillage(request)

    suspend fun refreshHealth(): ApiResult<HealthResponse> = api.getHealth()

    suspend fun logout() {
        runCatching { api.logout() }
        sessionManager.clearSession()
        _sessionState.value = AuthSessionState.Unauthenticated
    }

    fun handleUnauthorized() {
        if (_sessionState.value is AuthSessionState.Authenticated) {
            sessionManager.clearSession()
            _sessionState.value = AuthSessionState.SessionExpired(
                "Session expired or revoked by an administrator. Please sign in again."
            )
        }
    }
}

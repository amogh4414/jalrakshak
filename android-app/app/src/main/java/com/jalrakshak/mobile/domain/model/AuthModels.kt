package com.jalrakshak.mobile.domain.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/**
 * Matches MOBILE_API_CONTRACT.md user identity shape.
 */
@Serializable
data class UserProfile(
    val id: String,
    val role: String,
    val status: String = "active",
    @SerialName("display_name") val displayName: String? = null,
    @SerialName("village_name") val villageName: String? = null,
    val location: String? = null,
    val contact: String? = null,
    @SerialName("created_at") val createdAt: String? = null,
    @SerialName("review_reason") val reviewReason: String? = null,
    @SerialName("reviewed_at") val reviewedAt: String? = null,
    @SerialName("reviewed_by") val reviewedBy: String? = null,
) {
    val userRole: UserRole get() = UserRole.fromWire(role)
    val isPending: Boolean get() = status.equals("pending", ignoreCase = true)
    val isRejected: Boolean get() = status.equals("rejected", ignoreCase = true)
    val isDisabled: Boolean get() = status.equals("disabled", ignoreCase = true)
    val isActive: Boolean get() = status.equals("active", ignoreCase = true)
    val displayLabel: String get() = displayName?.takeIf { it.isNotBlank() } ?: id
}

enum class UserRole(val wireValue: String, val label: String) {
    VILLAGE("village", "Community Reporter"),
    OPERATOR("operator", "Field Operator"),
    ADMIN("admin", "Administrator"),
    UNKNOWN("unknown", "User");

    companion object {
        fun fromWire(value: String?): UserRole = when (value?.lowercase()) {
            "village", "community" -> VILLAGE
            "operator" -> OPERATOR
            "admin" -> ADMIN
            else -> UNKNOWN
        }
    }
}

@Serializable
data class MobileLoginRequest(
    @SerialName("user_id") val userId: String,
    val password: String,
)

@Serializable
data class MobileLoginResponse(
    @SerialName("access_token") val accessToken: String,
    @SerialName("token_type") val tokenType: String = "Bearer",
    @SerialName("expires_in") val expiresIn: Long = 28800L,
    val user: UserProfile,
)

@Serializable
data class RegisterVillageRequest(
    @SerialName("user_id") val userId: String,
    val password: String,
    @SerialName("village_name") val villageName: String,
    @SerialName("display_name") val displayName: String? = null,
    val location: String? = null,
    val contact: String? = null,
)

@Serializable
data class RegisterVillageResponse(
    val user: UserProfile,
    val message: String,
)

@Serializable
data class HealthResponse(
    val status: String,
    val components: Map<String, Boolean> = emptyMap(),
    val limitation: String = ScreeningDefaults.LIMITATION,
)

sealed interface AuthSessionState {
    data object Restoring : AuthSessionState
    data object Unauthenticated : AuthSessionState
    data class SessionExpired(val message: String) : AuthSessionState
    data class Authenticated(
        val user: UserProfile,
        val activeJobId: String? = null,
        val expiresAtEpochMs: Long,
    ) : AuthSessionState
}

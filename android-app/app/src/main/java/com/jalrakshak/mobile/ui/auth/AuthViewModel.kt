package com.jalrakshak.mobile.ui.auth

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.jalrakshak.mobile.data.remote.ApiResult
import com.jalrakshak.mobile.data.repository.AuthRepository
import com.jalrakshak.mobile.domain.model.AuthSessionState
import com.jalrakshak.mobile.domain.model.RegisterVillageRequest
import com.jalrakshak.mobile.domain.model.RegisterVillageResponse
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class AuthUiState(
    val isLoading: Boolean = false,
    val error: String? = null,
    val registrationResult: RegisterVillageResponse? = null,
)

class AuthViewModel(
    private val authRepository: AuthRepository,
) : ViewModel() {

    val sessionState: StateFlow<AuthSessionState> = authRepository.sessionState
    val baseUrl: StateFlow<String> = authRepository.baseUrl

    private val _uiState = MutableStateFlow(AuthUiState())
    val uiState: StateFlow<AuthUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            authRepository.restoreSession()
        }
    }

    fun updateBaseUrl(rawUrl: String): Result<String> {
        val result = authRepository.updateBaseUrl(rawUrl)
        if (result.isSuccess) {
            _uiState.update { it.copy(error = null) }
        }
        return result
    }

    fun login(userId: String, password: String) {
        val cleanUser = userId.trim()
        if (cleanUser.isEmpty() || password.isEmpty()) {
            _uiState.update { it.copy(error = "Enter both your user ID and password.") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null) }
            when (val result = authRepository.login(cleanUser, password)) {
                is ApiResult.Success -> _uiState.update { it.copy(isLoading = false, error = null) }
                is ApiResult.Error -> _uiState.update { it.copy(isLoading = false, error = result.message) }
            }
        }
    }

    fun registerVillage(
        userId: String,
        password: String,
        villageName: String,
        displayName: String,
        location: String,
        contact: String,
    ) {
        val cleanUser = userId.trim().lowercase()
        val cleanVillage = villageName.trim()
        if (cleanUser.length < 3) {
            _uiState.update { it.copy(error = "User ID must be at least 3 characters.") }
            return
        }
        if (password.length < 12) {
            _uiState.update { it.copy(error = "Password must be at least 12 characters.") }
            return
        }
        if (cleanVillage.isEmpty()) {
            _uiState.update { it.copy(error = "Community / village name is required.") }
            return
        }

        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null, registrationResult = null) }
            val req = RegisterVillageRequest(
                userId = cleanUser,
                password = password,
                villageName = cleanVillage,
                displayName = displayName.trim().takeIf { it.isNotEmpty() },
                location = location.trim().takeIf { it.isNotEmpty() },
                contact = contact.trim().takeIf { it.isNotEmpty() },
            )
            when (val result = authRepository.registerVillage(req)) {
                is ApiResult.Success -> _uiState.update {
                    it.copy(isLoading = false, error = null, registrationResult = result.data)
                }
                is ApiResult.Error -> _uiState.update {
                    it.copy(isLoading = false, error = result.message)
                }
            }
        }
    }

    fun refreshSession() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null) }
            authRepository.restoreSession()
            _uiState.update { it.copy(isLoading = false) }
        }
    }

    fun logout() {
        viewModelScope.launch {
            authRepository.logout()
            _uiState.update { AuthUiState() }
        }
    }

    fun clearError() {
        _uiState.update { it.copy(error = null) }
    }

    fun clearRegistrationResult() {
        _uiState.update { it.copy(registrationResult = null, error = null) }
    }
}

package com.jalrakshak.mobile.ui.community

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.jalrakshak.mobile.data.remote.ApiResult
import com.jalrakshak.mobile.data.repository.CommunityRepository
import com.jalrakshak.mobile.domain.model.Complaint
import com.jalrakshak.mobile.domain.model.CreateComplaintRequest
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.time.LocalDate

data class CommunityUiState(
    val isLoading: Boolean = false,
    val isSubmitting: Boolean = false,
    val complaints: List<Complaint> = emptyList(),
    val selectedComplaint: Complaint? = null,
    val error: String? = null,
    val submissionSuccess: Complaint? = null,
) {
    val publishedFindings: List<Complaint>
        get() = complaints.filter { it.effectivePublishedSummary != null || it.status == "summary_published" }
}

class CommunityViewModel(
    private val repository: CommunityRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(CommunityUiState())
    val uiState: StateFlow<CommunityUiState> = _uiState.asStateFlow()

    fun loadComplaints() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null) }
            when (val result = repository.getComplaints()) {
                is ApiResult.Success -> _uiState.update {
                    it.copy(isLoading = false, complaints = result.data.complaints, error = null)
                }
                is ApiResult.Error -> _uiState.update {
                    it.copy(isLoading = false, error = result.message)
                }
            }
        }
    }

    fun loadComplaintDetail(complaintId: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null) }
            when (val result = repository.getComplaintDetail(complaintId)) {
                is ApiResult.Success -> _uiState.update {
                    it.copy(isLoading = false, selectedComplaint = result.data, error = null)
                }
                is ApiResult.Error -> _uiState.update {
                    it.copy(isLoading = false, error = result.message)
                }
            }
        }
    }

    fun submitComplaint(
        villageName: String,
        affectedArea: String,
        locationDetails: String,
        category: String,
        description: String,
        gpsCoordinates: String?,
        onSubmitted: (Complaint) -> Unit,
    ) {
        if (affectedArea.isBlank() || locationDetails.isBlank() || description.isBlank()) {
            _uiState.update { it.copy(error = "Locality, manual location, and description are required.") }
            return
        }
        val obsParts = mutableListOf<String>()
        if (category.isNotBlank()) obsParts.add("Category: $category")
        if (!gpsCoordinates.isNullOrBlank()) obsParts.add("GPS: $gpsCoordinates")
        val observations = obsParts.joinToString(" | ").takeIf { it.isNotEmpty() }

        viewModelScope.launch {
            _uiState.update { it.copy(isSubmitting = true, error = null, submissionSuccess = null) }
            val request = CreateComplaintRequest(
                villageName = villageName.trim().takeIf { it.isNotEmpty() },
                locationDetails = locationDetails.trim(),
                affectedArea = affectedArea.trim(),
                description = description.trim(),
                observations = observations,
                submissionDate = LocalDate.now().toString(),
            )
            when (val result = repository.submitComplaint(request)) {
                is ApiResult.Success -> {
                    _uiState.update { state ->
                        state.copy(
                            isSubmitting = false,
                            submissionSuccess = result.data,
                            complaints = listOf(result.data) + state.complaints.filterNot { it.id == result.data.id },
                            error = null,
                        )
                    }
                    onSubmitted(result.data)
                }
                is ApiResult.Error -> _uiState.update {
                    it.copy(isSubmitting = false, error = result.message)
                }
            }
        }
    }

    fun clearError() {
        _uiState.update { it.copy(error = null) }
    }

    fun clearSubmissionSuccess() {
        _uiState.update { it.copy(submissionSuccess = null) }
    }
}

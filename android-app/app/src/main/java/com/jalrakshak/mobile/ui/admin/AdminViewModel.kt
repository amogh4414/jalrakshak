package com.jalrakshak.mobile.ui.admin

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.jalrakshak.mobile.data.remote.ApiResult
import com.jalrakshak.mobile.data.repository.AdminRepository
import com.jalrakshak.mobile.domain.model.*
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class AdminUiState(
    val isLoading: Boolean = false,
    val overview: AdminOverviewResponse? = null,
    val pendingRegistrations: List<UserProfile> = emptyList(),
    val users: List<UserProfile> = emptyList(),
    val complaints: List<Complaint> = emptyList(),
    val jobs: List<JobInfo> = emptyList(),
    val requests: List<OperatorRequest> = emptyList(),
    val error: String? = null,
    val infoMessage: String? = null,
)

class AdminViewModel(
    private val repository: AdminRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(AdminUiState())
    val uiState: StateFlow<AdminUiState> = _uiState.asStateFlow()

    fun loadAll() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null) }
            val overviewRes = repository.getOverview()
            val regRes = repository.getRegistrations("pending")
            val usersRes = repository.getUsers()
            val compRes = repository.getComplaints()
            val jobsRes = repository.getJobs()
            val reqRes = repository.getOperatorRequests()

            val firstError = listOfNotNull(
                (overviewRes as? ApiResult.Error)?.message,
                (regRes as? ApiResult.Error)?.message,
                (compRes as? ApiResult.Error)?.message,
                (jobsRes as? ApiResult.Error)?.message,
            ).firstOrNull()

            _uiState.update {
                it.copy(
                    isLoading = false,
                    overview = (overviewRes as? ApiResult.Success)?.data ?: it.overview,
                    pendingRegistrations = (regRes as? ApiResult.Success)?.data?.registrations ?: it.pendingRegistrations,
                    users = (usersRes as? ApiResult.Success)?.data?.users ?: it.users,
                    complaints = (compRes as? ApiResult.Success)?.data?.complaints ?: it.complaints,
                    jobs = (jobsRes as? ApiResult.Success)?.data?.jobs ?: it.jobs,
                    requests = (reqRes as? ApiResult.Success)?.data?.requests ?: it.requests,
                    error = firstError,
                )
            }
        }
    }

    fun reviewRegistration(userId: String, decision: String, reason: String?) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null, infoMessage = null) }
            when (val res = repository.reviewRegistration(userId, decision, reason)) {
                is ApiResult.Success -> {
                    _uiState.update { it.copy(infoMessage = "Updated registration for ${res.data.id} (${res.data.status}).") }
                    loadAll()
                }
                is ApiResult.Error -> _uiState.update { it.copy(isLoading = false, error = res.message) }
            }
        }
    }

    fun reviewComplaint(complaintId: String, decision: String, reason: String?) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null, infoMessage = null) }
            when (val res = repository.reviewComplaint(complaintId, decision, reason)) {
                is ApiResult.Success -> {
                    _uiState.update { it.copy(infoMessage = "Complaint #${res.data.id.take(8)} marked ${res.data.status}.") }
                    loadAll()
                }
                is ApiResult.Error -> _uiState.update { it.copy(isLoading = false, error = res.message) }
            }
        }
    }

    fun createJobFromComplaint(complaintId: String, name: String?, operatorId: String?) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null, infoMessage = null) }
            when (val res = repository.createJobFromComplaint(complaintId, name, operatorId)) {
                is ApiResult.Success -> {
                    _uiState.update { it.copy(infoMessage = "Created job ${res.data.job.id} from complaint.") }
                    loadAll()
                }
                is ApiResult.Error -> _uiState.update { it.copy(isLoading = false, error = res.message) }
            }
        }
    }

    fun createJob(name: String) {
        if (name.isBlank()) {
            _uiState.update { it.copy(error = "Enter a job name.") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null, infoMessage = null) }
            when (val res = repository.createJob(name)) {
                is ApiResult.Success -> {
                    _uiState.update { it.copy(infoMessage = "Created investigation job ${res.data.id}.") }
                    loadAll()
                }
                is ApiResult.Error -> _uiState.update { it.copy(isLoading = false, error = res.message) }
            }
        }
    }

    fun assignOperator(jobId: String, userId: String) {
        if (userId.isBlank()) {
            _uiState.update { it.copy(error = "Enter an operator user ID.") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null, infoMessage = null) }
            when (val res = repository.assignOperator(jobId, userId)) {
                is ApiResult.Success -> {
                    _uiState.update { it.copy(infoMessage = "Assigned $userId to $jobId.") }
                    loadAll()
                }
                is ApiResult.Error -> _uiState.update { it.copy(isLoading = false, error = res.message) }
            }
        }
    }

    fun createOperator(userId: String, password: String, displayName: String, assignDemo: Boolean) {
        if (userId.isBlank() || password.length < 12) {
            _uiState.update { it.copy(error = "Provide a user ID and password of at least 12 characters.") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null, infoMessage = null) }
            when (val res = repository.createOperator(userId, password, displayName, assignDemo)) {
                is ApiResult.Success -> {
                    _uiState.update { it.copy(infoMessage = "Created operator ${res.data.id}.") }
                    loadAll()
                }
                is ApiResult.Error -> _uiState.update { it.copy(isLoading = false, error = res.message) }
            }
        }
    }

    fun publishSummary(jobId: String, summaryText: String) {
        if (summaryText.isBlank()) {
            _uiState.update { it.copy(error = "Enter the public summary text before publishing.") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null, infoMessage = null) }
            when (val res = repository.publishJobSummary(jobId, summaryText, publish = true)) {
                is ApiResult.Success -> {
                    _uiState.update { it.copy(infoMessage = "Published public summary for job $jobId.") }
                    loadAll()
                }
                is ApiResult.Error -> _uiState.update { it.copy(isLoading = false, error = res.message) }
            }
        }
    }

    fun respondRequest(requestId: String, status: String, responseText: String) {
        if (responseText.isBlank()) {
            _uiState.update { it.copy(error = "Enter a response message.") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null, infoMessage = null) }
            when (val res = repository.respondOperatorRequest(requestId, status, responseText)) {
                is ApiResult.Success -> {
                    _uiState.update { it.copy(infoMessage = "Updated request #${res.data.id.take(8)} ($status).") }
                    loadAll()
                }
                is ApiResult.Error -> _uiState.update { it.copy(isLoading = false, error = res.message) }
            }
        }
    }

    fun clearMessages() {
        _uiState.update { it.copy(error = null, infoMessage = null) }
    }
}

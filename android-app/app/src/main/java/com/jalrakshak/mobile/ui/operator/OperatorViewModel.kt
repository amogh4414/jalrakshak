package com.jalrakshak.mobile.ui.operator

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.jalrakshak.mobile.data.remote.ApiResult
import com.jalrakshak.mobile.data.repository.AuthRepository
import com.jalrakshak.mobile.data.repository.OperatorRepository
import com.jalrakshak.mobile.domain.model.*
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class OperatorUiState(
    val isLoading: Boolean = false,
    val isScreening: Boolean = false,
    val isUploadingCsv: Boolean = false,
    val isAskingAnalyst: Boolean = false,
    val health: HealthResponse? = null,
    val jobs: List<JobInfo> = emptyList(),
    val activeJobId: String? = null,
    val jobSummary: JobSummary? = null,
    val history: JobHistoryResponse? = null,
    val latestResult: ScreeningResult? = null,
    val latestInput: SampleInput? = null,
    val csvResult: CsvScreeningResult? = null,
    val analystResponse: AnalystResponse? = null,
    val analystHistory: List<AnalystResponse> = emptyList(),
    val requests: List<OperatorRequest> = emptyList(),
    val error: String? = null,
    val infoMessage: String? = null,
) {
    val activeJob: JobInfo? get() = jobs.firstOrNull { it.id == activeJobId }
}

class OperatorViewModel(
    private val repository: OperatorRepository,
    private val authRepository: AuthRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        OperatorUiState(activeJobId = authRepository.activeJobId.value)
    )
    val uiState: StateFlow<OperatorUiState> = _uiState.asStateFlow()

    fun loadDashboard() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null) }
            val healthRes = repository.getHealth()
            val health = (healthRes as? ApiResult.Success)?.data
            when (val jobsRes = repository.getAssignedJobs()) {
                is ApiResult.Success -> {
                    val list = jobsRes.data.jobs
                    val current = _uiState.value.activeJobId
                    val chosenId = when {
                        current != null && list.any { it.id == current } -> current
                        jobsRes.data.demoJobId != null && list.any { it.id == jobsRes.data.demoJobId } -> jobsRes.data.demoJobId
                        else -> list.firstOrNull()?.id
                    }
                    authRepository.setActiveJobId(chosenId)
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            health = health,
                            jobs = list,
                            activeJobId = chosenId,
                            error = null,
                        )
                    }
                    if (chosenId != null) {
                        loadJobContext(chosenId)
                    }
                }
                is ApiResult.Error -> _uiState.update {
                    it.copy(isLoading = false, health = health, error = jobsRes.message)
                }
            }
        }
    }

    fun selectJob(jobId: String) {
        authRepository.setActiveJobId(jobId)
        _uiState.update {
            it.copy(
                activeJobId = jobId,
                error = null,
                infoMessage = "Switched active job to $jobId",
                latestResult = null,
                latestInput = null,
                csvResult = null,
            )
        }
        loadJobContext(jobId)
    }

    fun loadJobContext(jobId: String) {
        viewModelScope.launch {
            val summaryRes = repository.getJobSummary(jobId)
            val historyRes = repository.getJobHistory(jobId)
            val reqRes = repository.getRequests(jobId)
            _uiState.update { state ->
                val history = (historyRes as? ApiResult.Success)?.data
                val lastSaved = history?.samples?.lastOrNull()
                state.copy(
                    jobSummary = (summaryRes as? ApiResult.Success)?.data ?: state.jobSummary,
                    history = history ?: state.history,
                    latestResult = state.latestResult ?: lastSaved?.result,
                    latestInput = state.latestInput ?: lastSaved?.effectiveInput,
                    requests = (reqRes as? ApiResult.Success)?.data?.requests ?: state.requests,
                )
            }
        }
    }

    fun screenSample(sample: SampleInput, onSuccess: () -> Unit) {
        val jobId = _uiState.value.activeJobId
        if (jobId.isNullOrBlank()) {
            _uiState.update { it.copy(error = "Select an assigned investigation job before screening.") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isScreening = true, error = null, infoMessage = null) }
            when (val result = repository.screenSample(jobId, sample)) {
                is ApiResult.Success -> {
                    _uiState.update {
                        it.copy(
                            isScreening = false,
                            latestInput = sample,
                            latestResult = result.data,
                            error = null,
                        )
                    }
                    loadJobContext(jobId)
                    onSuccess()
                }
                is ApiResult.Error -> _uiState.update {
                    it.copy(isScreening = false, error = result.message)
                }
            }
        }
    }

    fun uploadCsv(fileName: String, csvBytes: ByteArray) {
        val jobId = _uiState.value.activeJobId
        if (jobId.isNullOrBlank()) {
            _uiState.update { it.copy(error = "Select an assigned job before uploading a CSV file.") }
            return
        }
        if (csvBytes.isEmpty()) {
            _uiState.update { it.copy(error = "Selected CSV file is empty.") }
            return
        }
        if (csvBytes.size > ScreeningDefaults.MAX_CSV_BYTES) {
            _uiState.update { it.copy(error = "CSV exceeds the 256 KiB server limit (${csvBytes.size / 1024} KiB).") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isUploadingCsv = true, error = null, infoMessage = null) }
            when (val result = repository.screenCsv(jobId, fileName, csvBytes)) {
                is ApiResult.Success -> {
                    val valid = result.data.rows.count { it.result != null }
                    val invalid = result.data.rows.count { it.result == null }
                    _uiState.update {
                        it.copy(
                            isUploadingCsv = false,
                            csvResult = result.data,
                            infoMessage = "Processed ${result.data.rows.size} rows ($valid screened, $invalid invalid).",
                            error = null,
                        )
                    }
                    loadJobContext(jobId)
                }
                is ApiResult.Error -> _uiState.update {
                    it.copy(isUploadingCsv = false, error = result.message)
                }
            }
        }
    }

    fun openCsvRow(row: CsvRowResult, onOpen: () -> Unit) {
        val res = row.result ?: return
        _uiState.update {
            it.copy(
                latestInput = row.measurements,
                latestResult = res,
            )
        }
        onOpen()
    }

    fun openSavedSample(entry: SavedSampleEntry, onOpen: () -> Unit) {
        val res = entry.result ?: return
        _uiState.update {
            it.copy(
                latestInput = entry.effectiveInput,
                latestResult = res,
            )
        }
        onOpen()
    }

    fun askAnalyst(
        mode: AnalystMode,
        question: String,
        useGemini: Boolean,
    ) {
        val jobId = _uiState.value.activeJobId
        if (jobId.isNullOrBlank()) {
            _uiState.update { it.copy(error = "Select an assigned job before using the AI Analyst.") }
            return
        }

        val req = if (mode == AnalystMode.BATCH) {
            val batchSamples = _uiState.value.csvResult?.rows
                ?.mapNotNull { it.measurements }
                ?.take(100)
                .orEmpty()
                .ifEmpty {
                    _uiState.value.history?.samples
                        ?.mapNotNull { it.effectiveInput }
                        ?.take(100)
                        .orEmpty()
                }
            if (batchSamples.isEmpty()) {
                _uiState.update { it.copy(error = "Screen at least one sample or CSV batch in this job first.") }
                return
            }
            AnalystRequest(mode = mode.wireValue, samples = batchSamples, useGemini = useGemini)
        } else {
            val sample = _uiState.value.latestInput
            if (sample == null) {
                _uiState.update { it.copy(error = "Screen a sample in this job first so the Analyst can cite saved evidence.") }
                return
            }
            if (mode == AnalystMode.QUESTION && question.isBlank()) {
                _uiState.update { it.copy(error = "Enter a question (1–500 characters).") }
                return
            }
            AnalystRequest(
                mode = mode.wireValue,
                sample = sample,
                question = if (mode == AnalystMode.QUESTION) question.trim().take(500) else null,
                useGemini = useGemini,
            )
        }

        viewModelScope.launch {
            _uiState.update { it.copy(isAskingAnalyst = true, error = null) }
            when (val result = repository.askAnalyst(jobId, req)) {
                is ApiResult.Success -> _uiState.update { state ->
                    state.copy(
                        isAskingAnalyst = false,
                        analystResponse = result.data,
                        analystHistory = listOf(result.data) + state.analystHistory,
                        error = null,
                    )
                }
                is ApiResult.Error -> _uiState.update {
                    it.copy(isAskingAnalyst = false, error = result.message)
                }
            }
        }
    }

    fun loadRequests() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null) }
            when (val result = repository.getRequests(_uiState.value.activeJobId)) {
                is ApiResult.Success -> _uiState.update {
                    it.copy(isLoading = false, requests = result.data.requests)
                }
                is ApiResult.Error -> _uiState.update {
                    it.copy(isLoading = false, error = result.message)
                }
            }
        }
    }

    fun createRequest(category: String, title: String, details: String, onDone: () -> Unit) {
        val jobId = _uiState.value.activeJobId
        if (jobId.isNullOrBlank()) {
            _uiState.update { it.copy(error = "Select an active investigation job first.") }
            return
        }
        if (title.isBlank() || details.isBlank()) {
            _uiState.update { it.copy(error = "Title and details are required.") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null) }
            when (val result = repository.createRequest(jobId, category, title, details)) {
                is ApiResult.Success -> {
                    _uiState.update { state ->
                        state.copy(
                            isLoading = false,
                            requests = listOf(result.data) + state.requests,
                            infoMessage = "Request submitted to administrator.",
                        )
                    }
                    onDone()
                }
                is ApiResult.Error -> _uiState.update {
                    it.copy(isLoading = false, error = result.message)
                }
            }
        }
    }

    fun clearMessages() {
        _uiState.update { it.copy(error = null, infoMessage = null) }
    }
}

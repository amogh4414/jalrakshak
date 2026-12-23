package com.jalrakshak.mobile.data.repository

import com.jalrakshak.mobile.data.remote.ApiResult
import com.jalrakshak.mobile.data.remote.JalRakshakApiClient
import com.jalrakshak.mobile.domain.model.*

class OperatorRepository(private val api: JalRakshakApiClient) {
    suspend fun getHealth(): ApiResult<HealthResponse> = api.getHealth()

    suspend fun getAssignedJobs(): ApiResult<JobsListResponse> {
        val primary = api.getOperatorJobs()
        return if (primary is ApiResult.Error && primary.isUnsupportedEndpoint) {
            api.getAssignedJobs()
        } else {
            primary
        }
    }

    suspend fun getJobSummary(jobId: String): ApiResult<JobSummary> = api.getJobSummary(jobId)

    suspend fun getJobHistory(jobId: String, sampleAfter: Long = 0L, analystAfter: Long = 0L): ApiResult<JobHistoryResponse> =
        api.getJobHistory(jobId, sampleAfter, analystAfter)

    suspend fun screenSample(jobId: String, sample: SampleInput): ApiResult<ScreeningResult> =
        api.screenSample(jobId, sample)

    suspend fun screenCsv(jobId: String, fileName: String, bytes: ByteArray): ApiResult<CsvScreeningResult> {
        val upload = api.screenCsvUpload(jobId, fileName, bytes)
        // Graceful fallback to raw text/csv endpoint if connected to older server build
        return if (upload is ApiResult.Error && upload.isUnsupportedEndpoint) {
            api.screenCsvRaw(jobId, bytes)
        } else {
            upload
        }
    }

    suspend fun askAnalyst(jobId: String, request: AnalystRequest): ApiResult<AnalystResponse> =
        api.askAnalyst(jobId, request)

    suspend fun getRequests(jobId: String? = null): ApiResult<OperatorRequestsResponse> =
        api.getOperatorRequests(jobId)

    suspend fun createRequest(jobId: String, category: String, title: String, details: String): ApiResult<OperatorRequest> =
        api.createOperatorRequest(
            jobId = jobId,
            payload = CreateOperatorRequestPayload(category = category, title = title.trim(), details = details.trim()),
        )
}

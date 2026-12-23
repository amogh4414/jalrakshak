package com.jalrakshak.mobile.data.remote

import com.jalrakshak.mobile.domain.model.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.DeserializationStrategy
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.JsonElement
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.IOException
import java.net.SocketTimeoutException
import java.net.URLEncoder
import java.util.concurrent.TimeUnit

/**
 * Central OkHttp API client implementing MOBILE_API_CONTRACT.md and API_CONTRACT.md v1.
 *
 * Security invariants:
 * - Uses Authorization: Bearer <token> (no cookies).
 * - Sends X-Jalrakshak-Request: 1 on EVERY write request (including login & registration).
 * - Sends X-Jalrakshak-Job: <id> on job-scoped requests.
 * - Never logs bearer tokens, passwords, or secrets.
 */
class JalRakshakApiClient(
    private val baseUrlProvider: () -> String,
    private val tokenProvider: () -> String?,
    private val onUnauthorized: () -> Unit = {},
    private val httpClient: OkHttpClient = defaultClient(),
) {
    private val json = JsonConfig.instance
    private val jsonMediaType = "application/json; charset=utf-8".toMediaType()
    private val csvMediaType = "text/csv; charset=utf-8".toMediaType()

    private fun url(path: String): String = baseUrlProvider().trimEnd('/') + path

    private suspend fun <T> execute(
        method: String,
        path: String,
        body: RequestBody? = null,
        requiresAuth: Boolean = true,
        jobId: String? = null,
        deserializer: DeserializationStrategy<T>,
    ): ApiResult<T> = withContext(Dispatchers.IO) {
        val builder = Request.Builder().url(url(path))
        val isWrite = method in WRITE_METHODS
        if (isWrite) {
            builder.header(HEADER_REQUEST, "1")
        }
        if (requiresAuth) {
            val token = tokenProvider()
            if (token.isNullOrBlank()) {
                return@withContext ApiResult.Error(
                    message = "Please sign in to JalRakshak.",
                    statusCode = 401,
                    isUnauthorized = true,
                )
            }
            builder.header("Authorization", "Bearer $token")
        }
        if (!jobId.isNullOrBlank()) {
            builder.header(HEADER_JOB, jobId.trim())
        }
        builder.header("Accept", "application/json")
        builder.method(method, if (isWrite && body == null) "".toRequestBody(null) else body)

        try {
            httpClient.newCall(builder.build()).execute().use { response ->
                val raw = response.body.string()
                if (!response.isSuccessful) {
                    if (response.code == 401 && requiresAuth) {
                        onUnauthorized()
                    }
                    return@withContext ApiErrorParser.parse(response.code, raw)
                }
                val parsed = runCatching { json.decodeFromString(deserializer, raw) }
                parsed.fold(
                    onSuccess = { ApiResult.Success(it) },
                    onFailure = { ex ->
                        ApiResult.Error(
                            message = "Unexpected response format from server: ${ex.message ?: "parse error"}",
                            statusCode = response.code,
                        )
                    },
                )
            }
        } catch (_: SocketTimeoutException) {
            ApiResult.Error(
                message = "Request timed out. Verify the backend server is reachable and retry.",
                isNetworkError = true,
                isTimeout = true,
            )
        } catch (e: IOException) {
            ApiResult.Error(
                message = "Unable to connect to ${baseUrlProvider()}. Check your network and server URL.",
                isNetworkError = true,
            )
        }
    }

    private suspend fun executeEmpty(
        method: String,
        path: String,
        body: RequestBody? = null,
        requiresAuth: Boolean = true,
        jobId: String? = null,
    ): ApiResult<Unit> = withContext(Dispatchers.IO) {
        val builder = Request.Builder().url(url(path))
        val isWrite = method in WRITE_METHODS
        if (isWrite) {
            builder.header(HEADER_REQUEST, "1")
        }
        if (requiresAuth) {
            val token = tokenProvider()
            if (token.isNullOrBlank()) {
                return@withContext ApiResult.Error(
                    message = "Please sign in to JalRakshak.",
                    statusCode = 401,
                    isUnauthorized = true,
                )
            }
            builder.header("Authorization", "Bearer $token")
        }
        if (!jobId.isNullOrBlank()) {
            builder.header(HEADER_JOB, jobId.trim())
        }
        builder.method(method, if (isWrite && body == null) "".toRequestBody(null) else body)
        try {
            httpClient.newCall(builder.build()).execute().use { response ->
                val raw = response.body.string()
                if (!response.isSuccessful) {
                    if (response.code == 401 && requiresAuth) {
                        onUnauthorized()
                    }
                    return@withContext ApiErrorParser.parse(response.code, raw)
                }
                ApiResult.Success(Unit)
            }
        } catch (_: SocketTimeoutException) {
            ApiResult.Error(
                message = "Request timed out. Please retry.",
                isNetworkError = true,
                isTimeout = true,
            )
        } catch (_: IOException) {
            ApiResult.Error(
                message = "Network error reaching ${baseUrlProvider()}.",
                isNetworkError = true,
            )
        }
    }

    private inline fun <reified T> jsonBody(value: T): RequestBody =
        json.encodeToString(value).toRequestBody(jsonMediaType)

    private fun enc(value: String): String = URLEncoder.encode(value, "UTF-8")

    // --- Authentication & Health ---

    suspend fun login(userId: String, password: String): ApiResult<MobileLoginResponse> =
        execute(
            method = "POST",
            path = "/api/v1/mobile/login",
            body = jsonBody(MobileLoginRequest(userId = userId.trim().lowercase(), password = password)),
            requiresAuth = false,
            deserializer = MobileLoginResponse.serializer(),
        )

    suspend fun logout(): ApiResult<Unit> =
        executeEmpty(method = "POST", path = "/api/v1/logout", requiresAuth = true)

    suspend fun getSession(): ApiResult<UserProfile> =
        execute(method = "GET", path = "/api/v1/session", deserializer = UserProfile.serializer())

    suspend fun getHealth(): ApiResult<HealthResponse> =
        execute(method = "GET", path = "/health", deserializer = HealthResponse.serializer())

    suspend fun registerVillage(request: RegisterVillageRequest): ApiResult<RegisterVillageResponse> =
        execute(
            method = "POST",
            path = "/api/v1/register/village",
            body = jsonBody(request),
            requiresAuth = false,
            deserializer = RegisterVillageResponse.serializer(),
        )

    // --- Community / Village ---

    suspend fun submitComplaint(request: CreateComplaintRequest): ApiResult<Complaint> =
        execute(
            method = "POST",
            path = "/api/v1/village/complaints",
            body = jsonBody(request),
            deserializer = Complaint.serializer(),
        )

    suspend fun getVillageComplaints(): ApiResult<ComplaintsListResponse> =
        execute(
            method = "GET",
            path = "/api/v1/village/complaints",
            deserializer = ComplaintsListResponse.serializer(),
        )

    suspend fun getVillageComplaintDetail(complaintId: String): ApiResult<Complaint> =
        execute(
            method = "GET",
            path = "/api/v1/village/complaints/${enc(complaintId)}",
            deserializer = Complaint.serializer(),
        )

    // --- Operator & Staff ---

    suspend fun getAssignedJobs(): ApiResult<JobsListResponse> =
        execute(
            method = "GET",
            path = "/api/v1/jobs",
            deserializer = JobsListResponse.serializer(),
        )

    suspend fun getOperatorJobs(): ApiResult<JobsListResponse> =
        execute(
            method = "GET",
            path = "/api/v1/operator/jobs",
            deserializer = JobsListResponse.serializer(),
        )

    suspend fun getCurrentJob(jobId: String): ApiResult<JobInfo> =
        execute(
            method = "GET",
            path = "/api/v1/jobs/current",
            jobId = jobId,
            deserializer = JobInfo.serializer(),
        )

    suspend fun getJobSummary(jobId: String): ApiResult<JobSummary> =
        execute(
            method = "GET",
            path = "/api/v1/jobs/summary",
            jobId = jobId,
            deserializer = JobSummary.serializer(),
        )

    suspend fun getJobHistory(
        jobId: String,
        sampleAfter: Long = 0L,
        analystAfter: Long = 0L,
    ): ApiResult<JobHistoryResponse> = execute(
        method = "GET",
        path = "/api/v1/jobs/history?sample_after=$sampleAfter&analyst_after=$analystAfter",
        jobId = jobId,
        deserializer = JobHistoryResponse.serializer(),
    )

    suspend fun getEvaluationMetrics(): ApiResult<JsonElement> =
        execute(
            method = "GET",
            path = "/api/v1/evaluation/metrics",
            deserializer = JsonElement.serializer(),
        )

    suspend fun screenSample(jobId: String, sample: SampleInput): ApiResult<ScreeningResult> =
        execute(
            method = "POST",
            path = "/api/v1/screen",
            body = jsonBody(sample),
            jobId = jobId,
            deserializer = ScreeningResult.serializer(),
        )

    suspend fun screenCsvUpload(
        jobId: String,
        fileName: String,
        csvBytes: ByteArray,
    ): ApiResult<CsvScreeningResult> {
        val partBody = csvBytes.toRequestBody(csvMediaType)
        val multipart = MultipartBody.Builder()
            .setType(MultipartBody.FORM)
            .addFormDataPart("file", fileName.ifBlank { "samples.csv" }, partBody)
            .build()
        return execute(
            method = "POST",
            path = "/api/v1/screen-csv/upload",
            body = multipart,
            jobId = jobId,
            deserializer = CsvScreeningResult.serializer(),
        )
    }

    suspend fun screenCsvRaw(
        jobId: String,
        csvBytes: ByteArray,
    ): ApiResult<CsvScreeningResult> = execute(
        method = "POST",
        path = "/api/v1/screen-csv",
        body = csvBytes.toRequestBody(csvMediaType),
        jobId = jobId,
        deserializer = CsvScreeningResult.serializer(),
    )

    suspend fun askAnalyst(jobId: String, request: AnalystRequest): ApiResult<AnalystResponse> =
        execute(
            method = "POST",
            path = "/api/v1/analyst",
            body = jsonBody(request),
            jobId = jobId,
            deserializer = AnalystResponse.serializer(),
        )

    suspend fun getOperatorRequests(jobId: String? = null): ApiResult<OperatorRequestsResponse> =
        execute(
            method = "GET",
            path = "/api/v1/operator/requests",
            jobId = jobId,
            deserializer = OperatorRequestsResponse.serializer(),
        )

    suspend fun createOperatorRequest(
        jobId: String,
        payload: CreateOperatorRequestPayload,
    ): ApiResult<OperatorRequest> = execute(
        method = "POST",
        path = "/api/v1/operator/requests",
        body = jsonBody(payload),
        jobId = jobId,
        deserializer = OperatorRequest.serializer(),
    )

    // --- Administrator ---

    suspend fun getAdminOverview(): ApiResult<AdminOverviewResponse> =
        execute(
            method = "GET",
            path = "/api/v1/admin/overview",
            deserializer = AdminOverviewResponse.serializer(),
        )

    suspend fun getAdminRegistrations(status: String = "pending"): ApiResult<RegistrationsListResponse> =
        execute(
            method = "GET",
            path = "/api/v1/admin/registrations?status=${enc(status)}",
            deserializer = RegistrationsListResponse.serializer(),
        )

    suspend fun reviewRegistration(
        userId: String,
        request: ReviewRegistrationRequest,
    ): ApiResult<UserProfile> = execute(
        method = "POST",
        path = "/api/v1/admin/registrations/${enc(userId)}/review",
        body = jsonBody(request),
        deserializer = UserProfile.serializer(),
    )

    suspend fun getAdminUsers(role: String = "", status: String = ""): ApiResult<UsersListResponse> =
        execute(
            method = "GET",
            path = "/api/v1/admin/users?role=${enc(role)}&status=${enc(status)}",
            deserializer = UsersListResponse.serializer(),
        )

    suspend fun createOperator(payload: CreateOperatorPayload): ApiResult<UserProfile> =
        execute(
            method = "POST",
            path = "/api/v1/admin/operators",
            body = jsonBody(payload),
            deserializer = UserProfile.serializer(),
        )

    suspend fun updateUserStatus(userId: String, status: String): ApiResult<UserProfile> =
        execute(
            method = "PATCH",
            path = "/api/v1/admin/users/${enc(userId)}",
            body = jsonBody(UpdateUserStatusRequest(status = status)),
            deserializer = UserProfile.serializer(),
        )

    suspend fun getAdminComplaints(status: String = ""): ApiResult<ComplaintsListResponse> =
        execute(
            method = "GET",
            path = "/api/v1/admin/complaints?status=${enc(status)}",
            deserializer = ComplaintsListResponse.serializer(),
        )

    suspend fun getAdminComplaintDetail(complaintId: String): ApiResult<Complaint> =
        execute(
            method = "GET",
            path = "/api/v1/admin/complaints/${enc(complaintId)}",
            deserializer = Complaint.serializer(),
        )

    suspend fun reviewComplaint(
        complaintId: String,
        request: ReviewComplaintRequest,
    ): ApiResult<Complaint> = execute(
        method = "POST",
        path = "/api/v1/admin/complaints/${enc(complaintId)}/review",
        body = jsonBody(request),
        deserializer = Complaint.serializer(),
    )

    suspend fun createJobFromComplaint(
        complaintId: String,
        request: CreateJobFromComplaintRequest,
    ): ApiResult<CreateJobFromComplaintResponse> = execute(
        method = "POST",
        path = "/api/v1/admin/complaints/${enc(complaintId)}/create-job",
        body = jsonBody(request),
        deserializer = CreateJobFromComplaintResponse.serializer(),
    )

    suspend fun getAdminJobs(): ApiResult<JobsListResponse> =
        execute(
            method = "GET",
            path = "/api/v1/admin/jobs",
            deserializer = JobsListResponse.serializer(),
        )

    suspend fun getAdminJobDetail(jobId: String): ApiResult<JobInfo> =
        execute(
            method = "GET",
            path = "/api/v1/admin/jobs/${enc(jobId)}",
            deserializer = JobInfo.serializer(),
        )

    suspend fun createJob(name: String): ApiResult<JobInfo> =
        execute(
            method = "POST",
            path = "/api/v1/admin/jobs",
            body = jsonBody(CreateJobRequest(name = name.trim())),
            deserializer = JobInfo.serializer(),
        )

    suspend fun assignOperator(jobId: String, userId: String): ApiResult<Unit> =
        executeEmpty(
            method = "POST",
            path = "/api/v1/admin/assignments",
            body = jsonBody(JobAssignmentRequest(jobId = jobId, userId = userId.trim().lowercase())),
        )

    suspend fun unassignOperator(jobId: String, userId: String): ApiResult<Unit> =
        executeEmpty(
            method = "DELETE",
            path = "/api/v1/admin/assignments",
            body = jsonBody(JobAssignmentRequest(jobId = jobId, userId = userId.trim().lowercase())),
        )

    suspend fun getAdminOperatorRequests(
        status: String = "",
        jobId: String = "",
    ): ApiResult<OperatorRequestsResponse> = execute(
        method = "GET",
        path = "/api/v1/admin/operator-requests?status=${enc(status)}&job_id=${enc(jobId)}",
        deserializer = OperatorRequestsResponse.serializer(),
    )

    suspend fun respondOperatorRequest(
        requestId: String,
        payload: RespondOperatorRequestPayload,
    ): ApiResult<OperatorRequest> = execute(
        method = "POST",
        path = "/api/v1/admin/operator-requests/${enc(requestId)}/respond",
        body = jsonBody(payload),
        deserializer = OperatorRequest.serializer(),
    )

    suspend fun publishJobSummary(
        jobId: String,
        summaryText: String,
        publish: Boolean = true,
    ): ApiResult<JsonElement> = execute(
        method = "POST",
        path = "/api/v1/admin/jobs/${enc(jobId)}/publish-summary",
        body = jsonBody(PublishSummaryRequest(summaryText = summaryText.trim(), publish = publish)),
        deserializer = JsonElement.serializer(),
    )

    companion object {
        const val HEADER_REQUEST = "X-Jalrakshak-Request"
        const val HEADER_JOB = "X-Jalrakshak-Job"
        private val WRITE_METHODS = setOf("POST", "PUT", "PATCH", "DELETE")

        fun defaultClient(): OkHttpClient = OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(25, TimeUnit.SECONDS)
            .writeTimeout(25, TimeUnit.SECONDS)
            .callTimeout(35, TimeUnit.SECONDS)
            .retryOnConnectionFailure(true)
            .build()
    }
}

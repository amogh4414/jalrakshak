package com.jalrakshak.mobile.domain.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject

/**
 * Job, operator request, evaluation metrics, and admin models matching MOBILE_API_CONTRACT.md.
 */
@Serializable
data class JobInfo(
    val id: String,
    val name: String = "",
    val status: String? = null,
    @SerialName("created_by") val createdBy: String? = null,
    @SerialName("created_at") val createdAt: String? = null,
    @SerialName("is_demo") val isDemo: Boolean = false,
    @SerialName("sample_count") val sampleCount: Int? = null,
    @SerialName("analyst_count") val analystCount: Int? = null,
    @SerialName("assigned_users") val assignedUsers: List<String> = emptyList(),
    @SerialName("complaint_id") val complaintId: String? = null,
    @SerialName("published_summary") val publishedSummary: String? = null,
    @SerialName("summary_text") val summaryText: String? = null,
    @SerialName("last_screening_at") val lastScreeningAt: String? = null,
) {
    val isDefaultDemo: Boolean
        get() = isDemo || id == ScreeningDefaults.DEMO_JOB_ID
}

@Serializable
data class JobsListResponse(
    val jobs: List<JobInfo> = emptyList(),
    @SerialName("demo_job_id") val demoJobId: String? = ScreeningDefaults.DEMO_JOB_ID,
)

@Serializable
data class JobSummary(
    @SerialName("job_id") val jobId: String? = null,
    val name: String? = null,
    val scope: String? = null,
    @SerialName("is_demo") val isDemo: Boolean = false,
    @SerialName("sample_count") val sampleCount: Int = 0,
    @SerialName("analyst_count") val analystCount: Int = 0,
    @SerialName("flagged_count") val flaggedCount: Int = 0,
    @SerialName("last_screening_at") val lastScreeningAt: String? = null,
    val counts: JsonObject? = null,
)

@Serializable
data class JobHistoryResponse(
    val samples: List<SavedSampleEntry> = emptyList(),
    val analyst: List<SavedAnalystEntry> = emptyList(),
    @SerialName("sample_cursor") val sampleCursor: Long? = null,
    @SerialName("analyst_cursor") val analystCursor: Long? = null,
    @SerialName("next_sample_after") val nextSampleAfter: Long? = null,
    @SerialName("next_analyst_after") val nextAnalystAfter: Long? = null,
)

@Serializable
data class OperatorRequest(
    val id: String,
    @SerialName("job_id") val jobId: String? = null,
    @SerialName("user_id") val userId: String? = null,
    val category: String = "investigation",
    val title: String = "",
    val details: String = "",
    val status: String = "pending",
    val response: String? = null,
    @SerialName("responded_by") val respondedBy: String? = null,
    @SerialName("responded_at") val respondedAt: String? = null,
    @SerialName("created_at") val createdAt: String? = null,
)

@Serializable
data class OperatorRequestsResponse(
    val requests: List<OperatorRequest> = emptyList(),
)

@Serializable
data class CreateOperatorRequestPayload(
    val category: String,
    val title: String,
    val details: String,
)

@Serializable
data class AdminOverviewResponse(
    val counts: Map<String, Int> = emptyMap(),
    @SerialName("pending_registrations") val pendingRegistrations: Int? = null,
    @SerialName("open_complaints") val openComplaints: Int? = null,
    @SerialName("total_jobs") val totalJobs: Int? = null,
    @SerialName("pending_requests") val pendingRequests: Int? = null,
    @SerialName("active_operators") val activeOperators: Int? = null,
    val evaluation: JsonElement? = null,
    val metrics: JsonElement? = null,
    val summary: JsonObject? = null,
)

@Serializable
data class RegistrationsListResponse(
    val registrations: List<UserProfile> = emptyList(),
)

@Serializable
data class UsersListResponse(
    val users: List<UserProfile> = emptyList(),
)

@Serializable
data class ReviewRegistrationRequest(
    val decision: String, // "approve" or "reject"
    val reason: String? = null,
)

@Serializable
data class ReviewComplaintRequest(
    val decision: String, // "under_review", "approve", or "reject"
    val reason: String? = null,
)

@Serializable
data class CreateJobFromComplaintRequest(
    val name: String? = null,
    @SerialName("operator_user_id") val operatorUserId: String? = null,
)

@Serializable
data class CreateJobFromComplaintResponse(
    val job: JobInfo,
    val complaint: Complaint,
)

@Serializable
data class CreateJobRequest(
    val name: String,
)

@Serializable
data class JobAssignmentRequest(
    @SerialName("job_id") val jobId: String,
    @SerialName("user_id") val userId: String,
)

@Serializable
data class CreateOperatorPayload(
    @SerialName("user_id") val userId: String,
    val password: String,
    @SerialName("display_name") val displayName: String? = null,
    @SerialName("assign_demo") val assignDemo: Boolean = true,
)

@Serializable
data class UpdateUserStatusRequest(
    val status: String, // "active" or "disabled"
)

@Serializable
data class RespondOperatorRequestPayload(
    val status: String,
    val response: String,
)

@Serializable
data class PublishSummaryRequest(
    @SerialName("summary_text") val summaryText: String,
    val publish: Boolean = true,
)

package com.jalrakshak.mobile.domain.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject

/**
 * Job, operator request, evaluation metrics, and admin models matching
 * MOBILE_API_CONTRACT.md & API_CONTRACT.md.
 */
@Serializable
data class JobInfo(
    val id: String,
    val name: String = "",
    val status: String? = null,
    @SerialName("data_scope") val dataScope: String? = null,
    @SerialName("created_by") val createdBy: String? = null,
    val created: Long? = null,
    @SerialName("is_demo") val isDemo: Boolean = false,
    @SerialName("sample_count") val sampleCount: Int? = null,
    @SerialName("analyst_count") val analystCount: Int? = null,
    @SerialName("open_requests") val openRequests: Int? = null,
    @SerialName("assigned_users") val assignedUsers: List<String> = emptyList(),
    @SerialName("complaint_id") val complaintId: String? = null,
    @SerialName("summary_published") val summaryPublished: Boolean = false,
    @SerialName("admin_summary") val adminSummary: String? = null,
    @SerialName("summary_text") val summaryText: String? = null,
    val complaint: Complaint? = null,
) {
    val isDefaultDemo: Boolean
        get() = isDemo || id == ScreeningDefaults.DEMO_JOB_ID

    val effectiveSummaryText: String?
        get() = adminSummary?.takeIf { it.isNotBlank() } ?: summaryText?.takeIf { it.isNotBlank() }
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
    @SerialName("dual_flagged_count") val dualFlaggedCount: Int = 0,
    @SerialName("classifier_only_count") val classifierOnlyCount: Int = 0,
    @SerialName("anomaly_only_count") val anomalyOnlyCount: Int = 0,
    @SerialName("below_cutoffs_count") val belowCutoffsCount: Int = 0,
    @SerialName("disagreement_count") val disagreementCount: Int = 0,
    @SerialName("operator_request_count") val operatorRequestCount: Int = 0,
    @SerialName("open_operator_requests") val openOperatorRequests: Int = 0,
    @SerialName("last_screened_at") val lastScreenedAt: Long? = null,
    @SerialName("priority_counts") val priorityCounts: Map<String, Int> = emptyMap(),
    @SerialName("cluster_counts") val clusterCounts: Map<String, Int> = emptyMap(),
)

/**
 * MOBILE_API_CONTRACT.md: {job_id, samples, analyst, samples_next, analyst_next}
 */
@Serializable
data class JobHistoryResponse(
    @SerialName("job_id") val jobId: String? = null,
    val samples: List<SavedSampleEntry> = emptyList(),
    val analyst: List<SavedAnalystEntry> = emptyList(),
    @SerialName("samples_next") val samplesNext: Long? = null,
    @SerialName("analyst_next") val analystNext: Long? = null,
)

@Serializable
data class OperatorRequest(
    val id: String,
    @SerialName("job_id") val jobId: String? = null,
    @SerialName("job_name") val jobName: String? = null,
    @SerialName("job_is_demo") val jobIsDemo: Boolean? = null,
    @SerialName("user_id") val userId: String? = null,
    val category: String = "additional_investigation",
    val title: String = "",
    val details: String = "",
    val status: String = "open",
    @SerialName("admin_response") val adminResponse: String? = null,
    val response: String? = null,
    @SerialName("responded_by") val respondedBy: String? = null,
    @SerialName("responded_at") val respondedAt: Long? = null,
    val created: Long? = null,
) {
    val effectiveResponse: String?
        get() = adminResponse?.takeIf { it.isNotBlank() } ?: response?.takeIf { it.isNotBlank() }
}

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

/**
 * API_CONTRACT.md section 6: GET /api/v1/admin/overview
 */
@Serializable
data class AdminOverviewResponse(
    @SerialName("pending_village_registrations") val pendingVillageRegistrations: Int = 0,
    @SerialName("approved_villages") val approvedVillages: Int = 0,
    @SerialName("rejected_villages") val rejectedVillages: Int = 0,
    @SerialName("active_operators") val activeOperators: Int = 0,
    @SerialName("disabled_operators") val disabledOperators: Int = 0,
    @SerialName("operational_jobs") val operationalJobs: Int = 0,
    @SerialName("demo_jobs") val demoJobs: Int = 0,
    @SerialName("operational_samples") val operationalSamples: Int = 0,
    @SerialName("demo_samples") val demoSamples: Int = 0,
    @SerialName("complaints_by_status") val complaintsByStatus: Map<String, Int> = emptyMap(),
    @SerialName("operator_requests_by_status") val operatorRequestsByStatus: Map<String, Int> = emptyMap(),
    @SerialName("global_evaluation_metrics") val globalEvaluationMetrics: JsonElement? = null,
    @SerialName("demo_job_id") val demoJobId: String? = null,
    val limitation: String? = null,
) {
    val openComplaintsCount: Int
        get() = (complaintsByStatus["submitted"] ?: 0) + (complaintsByStatus["under_review"] ?: 0)
    val pendingRequestsCount: Int
        get() = (operatorRequestsByStatus["open"] ?: 0) + (operatorRequestsByStatus["in_review"] ?: 0)
    val totalJobsCount: Int
        get() = operationalJobs + demoJobs
}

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
    @SerialName("assign_demo") val assignDemo: Boolean = false,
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

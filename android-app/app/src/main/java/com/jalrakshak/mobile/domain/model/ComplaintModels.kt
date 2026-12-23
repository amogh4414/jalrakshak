package com.jalrakshak.mobile.domain.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/**
 * Matches MOBILE_API_CONTRACT.md community complaint routes.
 * Status lifecycle: submitted -> under_review -> approved | rejected
 * -> linked to investigation job -> screening_complete -> summary_published.
 */
@Serializable
data class Complaint(
    val id: String,
    @SerialName("user_id") val userId: String? = null,
    @SerialName("village_name") val villageName: String? = null,
    @SerialName("location_details") val locationDetails: String = "",
    @SerialName("affected_area") val affectedArea: String = "",
    val description: String = "",
    val observations: String? = null,
    val category: String? = null,
    @SerialName("submission_date") val submissionDate: String? = null,
    @SerialName("created_at") val createdAt: String? = null,
    @SerialName("updated_at") val updatedAt: String? = null,
    val status: String = "submitted",
    @SerialName("admin_reason") val adminReason: String? = null,
    @SerialName("review_reason") val reviewReason: String? = null,
    @SerialName("reviewed_by") val reviewedBy: String? = null,
    @SerialName("reviewed_at") val reviewedAt: String? = null,
    @SerialName("job_id") val jobId: String? = null,
    @SerialName("published_summary") val publishedSummary: String? = null,
    @SerialName("summary_text") val summaryText: String? = null,
    @SerialName("published_at") val publishedAt: String? = null,
    @SerialName("status_history") val statusHistory: List<ComplaintStatusEvent> = emptyList(),
) {
    val parsedStatus: ComplaintStatus get() = ComplaintStatus.fromWire(status)
    val effectivePublishedSummary: String?
        get() = publishedSummary?.takeIf { it.isNotBlank() }
            ?: summaryText?.takeIf { it.isNotBlank() }
    val effectiveAdminNote: String?
        get() = adminReason?.takeIf { it.isNotBlank() }
            ?: reviewReason?.takeIf { it.isNotBlank() }
}

@Serializable
data class ComplaintStatusEvent(
    val status: String,
    val timestamp: String? = null,
    val note: String? = null,
    val actor: String? = null,
)

@Serializable
data class ComplaintsListResponse(
    val complaints: List<Complaint> = emptyList(),
)

/**
 * Note: MOBILE_API_CONTRACT.md specifies:
 * {village_name?, location_details, affected_area, description, observations?, submission_date?}
 * Category/GPS coordinates are included inside observations to preserve exact backend schema compatibility.
 */
@Serializable
data class CreateComplaintRequest(
    @SerialName("village_name") val villageName: String? = null,
    @SerialName("location_details") val locationDetails: String,
    @SerialName("affected_area") val affectedArea: String,
    val description: String,
    val observations: String? = null,
    @SerialName("submission_date") val submissionDate: String? = null,
)

enum class ComplaintStatus(val wireValue: String, val displayLabel: String, val stepIndex: Int) {
    SUBMITTED("submitted", "Submitted", 0),
    UNDER_REVIEW("under_review", "Under Review", 1),
    APPROVED("approved", "Approved", 2),
    REJECTED("rejected", "Rejected", 2),
    ASSIGNED("assigned", "Assigned", 3),
    SCREENING_COMPLETE("screening_complete", "Screening Complete", 4),
    SUMMARY_PUBLISHED("summary_published", "Summary Published", 5),
    UNKNOWN("unknown", "In Progress", 0);

    companion object {
        fun fromWire(value: String?): ComplaintStatus =
            entries.firstOrNull { it.wireValue.equals(value, ignoreCase = true) } ?: UNKNOWN
    }
}

val COMPLAINT_CATEGORIES = listOf(
    "Cloudy or Discolored Water",
    "Unusual Odor or Taste",
    "Sediment or Particles",
    "Supply Disruption / Pressure",
    "Suspected Surface Contamination",
    "Routine Community Check",
)

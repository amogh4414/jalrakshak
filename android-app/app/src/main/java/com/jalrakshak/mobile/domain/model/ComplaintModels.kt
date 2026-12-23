package com.jalrakshak.mobile.domain.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

/**
 * Matches MOBILE_API_CONTRACT.md & API_CONTRACT.md community complaint routes.
 * Complaint objects contain:
 * - strings: id, village_user_id, village_name, location_details, affected_area, description,
 *            submission_date (ISO date), status, limitation
 * - nullable strings: observations, review_reason, reviewed_by, job_id
 * - integer Unix seconds: created, updated, nullable reviewed_at
 * - published_summary: null or {text, reviewed_by, reviewed_at, limitation}
 */
@Serializable
data class PublishedSummaryDto(
    val text: String = "",
    @SerialName("reviewed_by") val reviewedBy: String? = null,
    @SerialName("reviewed_at") val reviewedAt: Long? = null,
    val limitation: String? = null,
)

@Serializable
data class Complaint(
    val id: String,
    @SerialName("village_user_id") val villageUserId: String? = null,
    @SerialName("user_id") val userId: String? = null,
    @SerialName("village_name") val villageName: String? = null,
    @SerialName("location_details") val locationDetails: String = "",
    @SerialName("affected_area") val affectedArea: String = "",
    val description: String = "",
    val observations: String? = null,
    @SerialName("submission_date") val submissionDate: String? = null,
    val created: Long? = null,
    val updated: Long? = null,
    val status: String = "submitted",
    val limitation: String? = null,
    @SerialName("review_reason") val reviewReason: String? = null,
    @SerialName("admin_reason") val adminReason: String? = null,
    @SerialName("reviewed_by") val reviewedBy: String? = null,
    @SerialName("reviewed_at") val reviewedAt: Long? = null,
    @SerialName("job_id") val jobId: String? = null,
    @SerialName("published_summary") val publishedSummary: PublishedSummaryDto? = null,
    @SerialName("summary_text") val summaryText: String? = null,
    val job: JobInfo? = null,
) {
    val parsedStatus: ComplaintStatus get() = ComplaintStatus.fromWire(status)

    val effectivePublishedSummary: String?
        get() = publishedSummary?.text?.takeIf { it.isNotBlank() }
            ?: summaryText?.takeIf { it.isNotBlank() }

    val effectiveAdminNote: String?
        get() = reviewReason?.takeIf { it.isNotBlank() }
            ?: adminReason?.takeIf { it.isNotBlank() }

    val formattedReviewedAt: String?
        get() = reviewedAt?.let(::formatUnixSeconds)

    val formattedPublishedAt: String?
        get() = publishedSummary?.reviewedAt?.let(::formatUnixSeconds)

    val formattedCreatedDate: String
        get() = submissionDate?.takeIf { it.isNotBlank() }
            ?: created?.let(::formatUnixSeconds)
            ?: "—"
}

internal fun formatUnixSeconds(epochSeconds: Long): String {
    return runCatching {
        DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm")
            .withZone(ZoneId.systemDefault())
            .format(Instant.ofEpochSecond(epochSeconds))
    }.getOrElse { epochSeconds.toString() }
}

@Serializable
data class ComplaintsListResponse(
    val complaints: List<Complaint> = emptyList(),
)

/**
 * MOBILE_API_CONTRACT.md:
 * {village_name?, location_details, affected_area, description, observations?, submission_date?}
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

package com.jalrakshak.mobile.domain.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/**
 * Matches API_CONTRACT.md AI Analyst section and jalrakshak/analyst_api.py.
 */
enum class AnalystMode(val wireValue: String, val displayLabel: String, val description: String) {
    SAMPLE("sample", "Sample Brief", "Structured summary of all four screening models"),
    QUESTION("question", "Ask Evidence", "Ask a specific question grounded in saved screening evidence"),
    DISAGREEMENT("disagreement", "Disagreement", "Compare classifier and anomaly detector signals"),
    BATCH("batch", "Batch Summary", "Aggregate screening summary across 1–100 saved samples"),
    LAB_REPORT("lab_report", "Lab Follow-Up", "Formatted follow-up briefing for laboratory review"),
}

@Serializable
data class AnalystRequest(
    val mode: String,
    val sample: SampleInput? = null,
    val samples: List<SampleInput>? = null,
    val question: String? = null,
    @SerialName("use_gemini") val useGemini: Boolean = true,
)

@Serializable
data class AnalystSection(
    val id: String,
    val text: String,
)

@Serializable
data class AnalystResponse(
    @SerialName("schema_version") val schemaVersion: String = "1",
    val mode: String,
    val title: String,
    val source: String = "deterministic",
    val model: String? = null,
    @SerialName("fallback_reason") val fallbackReason: String? = null,
    @SerialName("sample_ids") val sampleIds: List<String?> = emptyList(),
    val sections: List<AnalystSection> = emptyList(),
    val limitation: String = ScreeningDefaults.LIMITATION,
)

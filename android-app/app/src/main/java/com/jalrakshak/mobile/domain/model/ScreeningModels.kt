package com.jalrakshak.mobile.domain.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject

/**
 * Matches API_CONTRACT.md v1 & MOBILE_API_CONTRACT.md screening, regression,
 * classification, anomaly (with Phase 3 IQR deviations), and clustering schemas.
 */
object ScreeningDefaults {
    const val LIMITATION =
        "Screening prototype only. Confirm findings with appropriate laboratory testing. " +
            "This tool cannot certify drinking water."
    const val DEMO_JOB_ID = "demo-default-water-screening"
    const val MAX_CSV_BYTES = 256 * 1024
    const val MAX_CSV_RECORDS = 100
}

enum class ChemicalParameter(
    val wireKey: String,
    val label: String,
    val unit: String,
    val section: String,
    val nullable: Boolean,
    val trainingMin: Double,
    val trainingMax: Double,
    val trainingMedian: Double,
    val hint: String,
) {
    PH(
        wireKey = "ph",
        label = "pH",
        unit = "pH",
        section = "Acidity & Mineral Balance",
        nullable = true,
        trainingMin = 0.23,
        trainingMax = 13.54,
        trainingMedian = 7.03,
        hint = "0 – 14 (optional)",
    ),
    HARDNESS(
        wireKey = "Hardness",
        label = "Hardness",
        unit = "mg/L",
        section = "Acidity & Mineral Balance",
        nullable = false,
        trainingMin = 47.43,
        trainingMax = 323.12,
        trainingMedian = 197.46,
        hint = "e.g. 180",
    ),
    SOLIDS(
        wireKey = "Solids",
        label = "Total Dissolved Solids",
        unit = "source ppm",
        section = "Solids & Ionic Strength",
        nullable = false,
        trainingMin = 320.94,
        trainingMax = 61227.20,
        trainingMedian = 20784.57,
        hint = "e.g. 18000",
    ),
    SULFATE(
        wireKey = "Sulfate",
        label = "Sulfate",
        unit = "mg/L",
        section = "Solids & Ionic Strength",
        nullable = true,
        trainingMin = 129.00,
        trainingMax = 481.03,
        trainingMedian = 333.07,
        hint = "e.g. 330 (optional)",
    ),
    CONDUCTIVITY(
        wireKey = "Conductivity",
        label = "Conductivity",
        unit = "µS/cm",
        section = "Solids & Ionic Strength",
        nullable = false,
        trainingMin = 181.48,
        trainingMax = 708.23,
        trainingMedian = 424.46,
        hint = "e.g. 420",
    ),
    CHLORAMINES(
        wireKey = "Chloramines",
        label = "Chloramines",
        unit = "source scale",
        section = "Disinfection & Organics",
        nullable = false,
        trainingMin = 1.68,
        trainingMax = 13.04,
        trainingMedian = 7.11,
        hint = "e.g. 7.1",
    ),
    ORGANIC_CARBON(
        wireKey = "Organic_carbon",
        label = "Organic Carbon",
        unit = "source scale",
        section = "Disinfection & Organics",
        nullable = false,
        trainingMin = 4.37,
        trainingMax = 27.01,
        trainingMedian = 14.18,
        hint = "e.g. 14",
    ),
    TRIHALOMETHANES(
        wireKey = "Trihalomethanes",
        label = "Trihalomethanes",
        unit = "source scale",
        section = "Disinfection & Organics",
        nullable = true,
        trainingMin = 8.18,
        trainingMax = 120.03,
        trainingMedian = 66.67,
        hint = "e.g. 65 (optional)",
    ),
    TURBIDITY(
        wireKey = "Turbidity",
        label = "Turbidity",
        unit = "NTU",
        section = "Optical Clarity",
        nullable = false,
        trainingMin = 1.49,
        trainingMax = 6.74,
        trainingMedian = 3.97,
        hint = "e.g. 4.2",
    );

    companion object {
        val groupedBySection: Map<String, List<ChemicalParameter>>
            get() = entries.groupBy { it.section }
        fun byWireKey(key: String): ChemicalParameter? = entries.firstOrNull { it.wireKey == key }
    }
}

@Serializable
data class SampleInput(
    @SerialName("sample_id") val sampleId: String? = null,
    val ph: Double? = null,
    @SerialName("Hardness") val hardness: Double? = null,
    @SerialName("Solids") val solids: Double? = null,
    @SerialName("Chloramines") val chloramines: Double? = null,
    @SerialName("Sulfate") val sulfate: Double? = null,
    @SerialName("Conductivity") val conductivity: Double? = null,
    @SerialName("Organic_carbon") val organicCarbon: Double? = null,
    @SerialName("Trihalomethanes") val trihalomethanes: Double? = null,
    @SerialName("Turbidity") val turbidity: Double? = null,
) {
    fun valueFor(param: ChemicalParameter): Double? = when (param) {
        ChemicalParameter.PH -> ph
        ChemicalParameter.HARDNESS -> hardness
        ChemicalParameter.SOLIDS -> solids
        ChemicalParameter.CHLORAMINES -> chloramines
        ChemicalParameter.SULFATE -> sulfate
        ChemicalParameter.CONDUCTIVITY -> conductivity
        ChemicalParameter.ORGANIC_CARBON -> organicCarbon
        ChemicalParameter.TRIHALOMETHANES -> trihalomethanes
        ChemicalParameter.TURBIDITY -> turbidity
    }

    fun toRawMap(): Map<String, Double?> = linkedMapOf(
        "ph" to ph,
        "Hardness" to hardness,
        "Solids" to solids,
        "Chloramines" to chloramines,
        "Sulfate" to sulfate,
        "Conductivity" to conductivity,
        "Organic_carbon" to organicCarbon,
        "Trihalomethanes" to trihalomethanes,
        "Turbidity" to turbidity,
    )

    companion object {
        /** Reference example directly from MOBILE_API_CONTRACT.md */
        val CONTRACT_EXAMPLE = SampleInput(
            sampleId = "FIELD-104",
            ph = 7.2,
            hardness = 180.0,
            solids = 18000.0,
            chloramines = 7.1,
            sulfate = 330.0,
            conductivity = 420.0,
            organicCarbon = 14.0,
            trihalomethanes = 65.0,
            turbidity = 4.2,
        )
    }
}

@Serializable
data class ScreeningResult(
    @SerialName("sample_id") val sampleId: String? = null,
    @SerialName("schema_version") val schemaVersion: String = "1",
    val status: String = "complete",
    val regression: RegressionResult = RegressionResult(),
    val classification: ClassificationResult = ClassificationResult(),
    val anomaly: AnomalyResult = AnomalyResult(),
    val cluster: ClusterResult = ClusterResult(),
    val summary: ScreeningSummary = ScreeningSummary(),
)

@Serializable
data class RegressionResult(
    val status: String = "unavailable",
    val reason: String? = null,
    @SerialName("artifact_version") val artifactVersion: String? = null,
    val target: String? = "ph",
    val unit: String? = "pH",
    val estimate: Double? = null,
    val observed: Double? = null,
    val residual: Double? = null,
)

@Serializable
data class ClassificationResult(
    val status: String = "unavailable",
    val reason: String? = null,
    @SerialName("artifact_version") val artifactVersion: String? = null,
    @SerialName("dataset_label") val datasetLabel: Int? = null,
    val score: Double? = null,
    val threshold: Double? = null,
) {
    val isFlagged: Boolean get() = datasetLabel == 0
}

@Serializable
data class AnomalyResult(
    val status: String = "unavailable",
    val reason: String? = null,
    @SerialName("artifact_version") val artifactVersion: String? = null,
    val score: Double? = null,
    val cutoff: Double? = null,
    val flag: Boolean? = null,
    val deviations: List<AnomalyDeviation>? = emptyList(),
)

@Serializable
data class AnomalyDeviation(
    val feature: String,
    val observed: Double,
    @SerialName("training_median") val trainingMedian: Double,
    @SerialName("training_q1") val trainingQ1: Double,
    @SerialName("training_q3") val trainingQ3: Double,
    @SerialName("offset_in_iqrs") val offsetInIqrs: Double,
)

@Serializable
data class ClusterResult(
    val status: String = "unavailable",
    val reason: String? = null,
    @SerialName("artifact_version") val artifactVersion: String? = null,
    val id: Int? = null,
    val label: String? = null,
    val comparisons: List<ClusterComparison> = emptyList(),
)

@Serializable
data class ClusterComparison(
    val feature: String,
    val observed: Double? = null,
    val median: Double,
    @SerialName("reference_median") val referenceMedian: Double,
)

@Serializable
data class ScreeningSummary(
    val action: String = "",
    val priority: String = "verify_measurements",
    val reasons: List<String> = emptyList(),
    @SerialName("data_quality_flags") val dataQualityFlags: List<String> = emptyList(),
    val limitation: String = ScreeningDefaults.LIMITATION,
)

@Serializable
data class FieldValidationError(
    val field: String = "input",
    val message: String = "Invalid value.",
)

@Serializable
data class CsvScreeningResult(
    @SerialName("schema_version") val schemaVersion: String = "1",
    val limitation: String = ScreeningDefaults.LIMITATION,
    val rows: List<CsvRowResult> = emptyList(),
)

@Serializable
data class CsvRowResult(
    val record: Int,
    @SerialName("sample_id") val sampleId: String? = null,
    val measurements: SampleInput? = null,
    val result: ScreeningResult? = null,
    val errors: List<FieldValidationError> = emptyList(),
)

/**
 * Client-side pre-validation matching jalrakshak/member4_api.py:validate().
 * Server validation remains authoritative.
 */
object SampleValidator {
    fun validate(rawInputs: Map<ChemicalParameter, String>, sampleId: String?): Pair<SampleInput?, Map<ChemicalParameter, String>> {
        val fieldErrors = linkedMapOf<ChemicalParameter, String>()
        val parsedValues = mutableMapOf<ChemicalParameter, Double?>()
        val missingParams = mutableListOf<ChemicalParameter>()

        for (param in ChemicalParameter.entries) {
            val raw = rawInputs[param]?.trim().orEmpty()
            if (raw.isEmpty()) {
                missingParams.add(param)
                parsedValues[param] = null
                if (!param.nullable) {
                    fieldErrors[param] = "${param.label} is required."
                }
            } else {
                val number = raw.toDoubleOrNull()
                if (number == null || !number.isFinite() || number < 0.0) {
                    fieldErrors[param] = "Enter a finite non-negative number."
                } else if (param == ChemicalParameter.PH && number > 14.0) {
                    fieldErrors[param] = "pH must be between 0 and 14."
                } else {
                    parsedValues[param] = number
                }
            }
        }

        if (missingParams.size > 1) {
            for (param in missingParams) {
                if (param.nullable && param !in fieldErrors) {
                    fieldErrors[param] = "At most one optional value (pH, Sulfate, or Trihalomethanes) may be blank."
                }
            }
        }

        if (fieldErrors.isNotEmpty()) {
            return null to fieldErrors
        }

        val cleanId = sampleId?.trim()?.takeIf { it.isNotEmpty() }
        val input = SampleInput(
            sampleId = cleanId,
            ph = parsedValues[ChemicalParameter.PH],
            hardness = parsedValues[ChemicalParameter.HARDNESS],
            solids = parsedValues[ChemicalParameter.SOLIDS],
            chloramines = parsedValues[ChemicalParameter.CHLORAMINES],
            sulfate = parsedValues[ChemicalParameter.SULFATE],
            conductivity = parsedValues[ChemicalParameter.CONDUCTIVITY],
            organicCarbon = parsedValues[ChemicalParameter.ORGANIC_CARBON],
            trihalomethanes = parsedValues[ChemicalParameter.TRIHALOMETHANES],
            turbidity = parsedValues[ChemicalParameter.TURBIDITY],
        )
        return input to emptyMap()
    }
}

@Serializable
data class SavedSampleEntry(
    val id: Long? = null,
    @SerialName("sample_id") val sampleId: String? = null,
    val created: Long? = null,
    @SerialName("user_id") val userId: String? = null,
    val measurements: SampleInput? = null,
    val input: SampleInput? = null,
    val result: ScreeningResult? = null,
    val raw: JsonObject? = null,
) {
    val effectiveInput: SampleInput? get() = measurements ?: input
    val formattedCreated: String get() = created?.let(::formatUnixSeconds) ?: ""
}

@Serializable
data class SavedAnalystEntry(
    val id: Long? = null,
    val created: Long? = null,
    @SerialName("user_id") val userId: String? = null,
    val question: String? = null,
    val result: AnalystResponse? = null,
    val response: AnalystResponse? = null,
    val raw: JsonElement? = null,
) {
    val effectiveResponse: AnalystResponse? get() = result ?: response
}

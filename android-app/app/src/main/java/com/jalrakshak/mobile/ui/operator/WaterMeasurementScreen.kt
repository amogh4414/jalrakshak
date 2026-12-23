package com.jalrakshak.mobile.ui.operator

import android.net.Uri
import android.provider.OpenableColumns
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.jalrakshak.mobile.domain.model.*
import com.jalrakshak.mobile.ui.components.*

@Composable
fun WaterMeasurementScreen(
    uiState: OperatorUiState,
    onScreenSample: (SampleInput, onSuccess: () -> Unit) -> Unit,
    onUploadCsv: (fileName: String, bytes: ByteArray) -> Unit,
    onOpenCsvRow: (CsvRowResult) -> Unit,
    onNavigateResults: () -> Unit,
    onClearMessages: () -> Unit,
) {
    val context = LocalContext.current
    var sampleId by remember { mutableStateOf("") }
    var values by remember {
        mutableStateOf(ChemicalParameter.entries.associateWith { "" })
    }
    var fieldErrors by remember { mutableStateOf<Map<ChemicalParameter, String>>(emptyMap()) }

    val csvLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument(),
    ) { uri: Uri? ->
        if (uri != null) {
            var name = "samples.csv"
            context.contentResolver.query(uri, null, null, null, null)?.use { cursor ->
                val idx = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                if (idx >= 0 && cursor.moveToFirst()) {
                    name = cursor.getString(idx) ?: name
                }
            }
            val bytes = runCatching {
                context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
            }.getOrNull()
            if (bytes != null) {
                onUploadCsv(name, bytes)
            }
        }
    }

    Scaffold(containerColor = MaterialTheme.colorScheme.background) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            SectionHeader(
                title = "Water Measurements",
                subtitle = "Active job: ${uiState.activeJobId ?: "None selected"}",
                action = {
                    AssistChip(
                        onClick = {
                            val ex = SampleInput.CONTRACT_EXAMPLE
                            sampleId = ex.sampleId.orEmpty()
                            values = ChemicalParameter.entries.associateWith { p ->
                                ex.valueFor(p)?.toString().orEmpty()
                            }
                            fieldErrors = emptyMap()
                        },
                        label = { Text("Fill FIELD-104") },
                    )
                },
            )

            ScreeningDisclaimerBanner()

            if (!uiState.error.isNullOrBlank()) {
                ErrorBanner(message = uiState.error, onDismiss = onClearMessages)
            }
            if (!uiState.infoMessage.isNullOrBlank()) {
                Surface(
                    color = MaterialTheme.colorScheme.secondaryContainer,
                    shape = RoundedCornerShape(10.dp),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Text(
                        text = uiState.infoMessage,
                        modifier = Modifier.padding(12.dp),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSecondaryContainer,
                    )
                }
            }

            // CSV Document Picker Card
            Surface(
                color = MaterialTheme.colorScheme.surface,
                shape = RoundedCornerShape(14.dp),
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.7f)),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text("Batch CSV Screening", style = MaterialTheme.typography.titleSmall)
                            Text(
                                "UTF-8 CSV · max 100 rows & 256 KiB · canonical column headers",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                        FilledTonalButton(
                            onClick = { csvLauncher.launch(arrayOf("text/csv", "text/comma-separated-values", "text/plain")) },
                            enabled = !uiState.isUploadingCsv && uiState.activeJobId != null,
                        ) {
                            Icon(Icons.Outlined.UploadFile, contentDescription = null, modifier = Modifier.size(18.dp))
                            Spacer(Modifier.width(6.dp))
                            Text(if (uiState.isUploadingCsv) "Uploading…" else "Pick CSV")
                        }
                    }

                    uiState.csvResult?.let { csv ->
                        HorizontalDivider(color = MaterialTheme.colorScheme.outline.copy(alpha = 0.4f))
                        csv.rows.forEach { row ->
                            val isValid = row.result != null
                            Surface(
                                onClick = { if (isValid) onOpenCsvRow(row) },
                                color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.45f),
                                shape = RoundedCornerShape(8.dp),
                                modifier = Modifier.fillMaxWidth(),
                            ) {
                                Row(
                                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 8.dp),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    verticalAlignment = Alignment.CenterVertically,
                                ) {
                                    Column(modifier = Modifier.weight(1f)) {
                                        Text(
                                            text = "Row ${row.record}: ${row.sampleId ?: "(no ID)"}",
                                            style = MaterialTheme.typography.labelMedium,
                                        )
                                        if (!isValid) {
                                            Text(
                                                text = row.errors.joinToString("; ") { "${it.field}: ${it.message}" },
                                                style = MaterialTheme.typography.bodySmall,
                                                color = MaterialTheme.colorScheme.error,
                                            )
                                        }
                                    }
                                    StatusBadge(
                                        label = if (isValid) "OPEN" else "INVALID",
                                        tone = if (isValid) BadgeTone.TEAL else BadgeTone.CORAL,
                                    )
                                }
                            }
                        }
                    }
                }
            }

            // Sample ID
            OutlinedTextField(
                value = sampleId,
                onValueChange = { sampleId = it },
                label = { Text("Sample ID (optional)") },
                placeholder = { Text("e.g. FIELD-104") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )

            Text(
                text = "At most one optional measurement (pH, Sulfate, or Trihalomethanes) may be left blank. No unit conversion is performed.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )

            // 4 Scientific Worksheet Sections
            ChemicalParameter.groupedBySection.forEach { (sectionTitle, params) ->
                Surface(
                    color = MaterialTheme.colorScheme.surface,
                    shape = RoundedCornerShape(14.dp),
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.7f)),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Column(
                        modifier = Modifier.padding(14.dp),
                        verticalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        Text(sectionTitle, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.primary)
                        params.forEach { param ->
                            val err = fieldErrors[param]
                            OutlinedTextField(
                                value = values[param].orEmpty(),
                                onValueChange = { next ->
                                    values = values.toMutableMap().apply { put(param, next) }
                                    fieldErrors = fieldErrors - param
                                },
                                label = { Text("${param.label} (${param.unit})${if (param.nullable) "" else " *"}") },
                                placeholder = { Text(param.hint) },
                                isError = err != null,
                                supportingText = {
                                    Text(err ?: "Observed range: ${param.trainingMin}–${param.trainingMax} ${param.unit}")
                                },
                                singleLine = true,
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                                modifier = Modifier.fillMaxWidth(),
                            )
                        }
                    }
                }
            }

            Button(
                onClick = {
                    val (sample, errors) = SampleValidator.validate(values, sampleId)
                    fieldErrors = errors
                    if (sample != null) {
                        onScreenSample(sample, onNavigateResults)
                    }
                },
                enabled = !uiState.isScreening && uiState.activeJobId != null,
                modifier = Modifier.fillMaxWidth().height(54.dp),
                shape = RoundedCornerShape(12.dp),
            ) {
                if (uiState.isScreening) {
                    CircularProgressIndicator(
                        modifier = Modifier.size(20.dp),
                        strokeWidth = 2.dp,
                        color = MaterialTheme.colorScheme.onPrimary,
                    )
                    Spacer(Modifier.width(10.dp))
                    Text("Running Remote Screening…")
                } else {
                    Icon(Icons.Outlined.Analytics, contentDescription = null, modifier = Modifier.size(20.dp))
                    Spacer(Modifier.width(8.dp))
                    Text("Run Screening Models")
                }
            }
        }
    }
}

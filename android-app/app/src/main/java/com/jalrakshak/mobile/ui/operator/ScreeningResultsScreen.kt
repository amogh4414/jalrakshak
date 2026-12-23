package com.jalrakshak.mobile.ui.operator

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.Science
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.jalrakshak.mobile.domain.model.SavedSampleEntry
import com.jalrakshak.mobile.ui.components.*
import com.jalrakshak.mobile.ui.theme.FlagAnomalyCoral
import com.jalrakshak.mobile.ui.theme.FlagReviewAmber
import com.jalrakshak.mobile.ui.theme.MonoMetricLarge

@Composable
fun ScreeningResultsScreen(
    uiState: OperatorUiState,
    onOpenAnalyst: () -> Unit,
    onOpenMeasurements: () -> Unit,
    onSelectSavedSample: (SavedSampleEntry) -> Unit,
) {
    val result = uiState.latestResult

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
                title = "Model Screening Results",
                subtitle = result?.sampleId?.let { "Sample: $it · Schema v${result.schemaVersion}" }
                    ?: "Remote backend predictions only",
            )

            ScreeningDisclaimerBanner(result?.summary?.limitation ?: com.jalrakshak.mobile.domain.model.ScreeningDefaults.LIMITATION)

            if (result == null) {
                EmptyState(
                    icon = Icons.Outlined.Science,
                    title = "No screening result selected",
                    description = "Submit manual water measurements or pick a CSV file to run all four remote screening models.",
                    actionLabel = "Enter Measurements",
                    onAction = onOpenMeasurements,
                )
            } else {
                // Summary Action Band
                val priorityTone = when (result.summary.priority) {
                    "verify_measurements" -> BadgeTone.AMBER
                    "review_for_followup" -> BadgeTone.CORAL
                    else -> BadgeTone.TEAL
                }
                Surface(
                    color = MaterialTheme.colorScheme.surface,
                    shape = RoundedCornerShape(14.dp),
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.7f)),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            StatusBadge(result.summary.priority.replace('_', ' ').uppercase(), priorityTone)
                            StatusBadge(result.status.uppercase(), BadgeTone.OCEAN)
                        }
                        Text(result.summary.action, style = MaterialTheme.typography.titleMedium)
                        result.summary.dataQualityFlags.forEach { flag ->
                            Text("• $flag", style = MaterialTheme.typography.bodySmall, color = FlagReviewAmber)
                        }
                        Button(
                            onClick = onOpenAnalyst,
                            modifier = Modifier.fillMaxWidth(),
                        ) {
                            Icon(Icons.Outlined.AutoAwesome, contentDescription = null, modifier = Modifier.size(18.dp))
                            Spacer(Modifier.width(8.dp))
                            Text("Explain with AI Analyst")
                        }
                    }
                }

                // 1. Member 1 — pH Regression (Ridge)
                val reg = result.regression
                ResultSectionCard(
                    title = "1. pH Regression (Member 1 · Ridge)",
                    status = reg.status,
                ) {
                    if (reg.estimate != null) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                        ) {
                            MetricReadout("Estimated pH", "%.3f".format(reg.estimate))
                            MetricReadout("Observed pH", reg.observed?.let { "%.2f".format(it) } ?: "Missing")
                            MetricReadout("Residual", reg.residual?.let { "%+.3f".format(it) } ?: "—")
                        }
                        Spacer(Modifier.height(8.dp))
                        PhScaleChart(estimate = reg.estimate, observed = reg.observed)
                        Text(
                            text = "Note: Treat pH estimate as weak context only (holdout R² ≈ 0.007). Always rely on measured pH for decisions.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    } else {
                        Text(reg.reason ?: "Regression unavailable.", style = MaterialTheme.typography.bodySmall)
                    }
                }

                // 2. Potability Classification (Random Forest)
                val cls = result.classification
                ResultSectionCard(
                    title = "2. Dataset-Label Classification (RF)",
                    status = cls.status,
                    tone = if (cls.isFlagged) BadgeTone.AMBER else BadgeTone.TEAL,
                ) {
                    if (cls.score != null && cls.threshold != null) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                        ) {
                            MetricReadout("Dataset Label", cls.datasetLabel?.toString() ?: "—")
                            MetricReadout("Class-0 Score", "%.4f".format(cls.score))
                            MetricReadout("Cutoff", "%.4f".format(cls.threshold))
                        }
                        Spacer(Modifier.height(8.dp))
                        ThresholdGaugeBar(
                            score = cls.score,
                            threshold = cls.threshold,
                            flaggedColor = FlagReviewAmber,
                        )
                        Text(
                            text = if (cls.isFlagged) {
                                "Reached review threshold for dataset label 0 (non-calibrated score, not a health-risk probability)."
                            } else {
                                "Below class-0 review threshold. No model flag does not certify drinking water."
                            },
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    } else {
                        Text(cls.reason ?: "Classification unavailable.", style = MaterialTheme.typography.bodySmall)
                    }
                }

                // 3. Anomaly Detection (Isolation Forest + Phase 3 IQR Deviations)
                val ano = result.anomaly
                ResultSectionCard(
                    title = "3. Anomaly Detection (Isolation Forest)",
                    status = if (ano.flag == true) "flagged" else ano.status,
                    tone = if (ano.flag == true) BadgeTone.CORAL else BadgeTone.TEAL,
                ) {
                    if (ano.score != null && ano.cutoff != null) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                        ) {
                            MetricReadout("Rarity Score", "%.4f".format(ano.score))
                            MetricReadout("Cutoff", "%.4f".format(ano.cutoff))
                            MetricReadout("Flag", if (ano.flag == true) "YES" else "NO")
                        }
                        Spacer(Modifier.height(8.dp))
                        ThresholdGaugeBar(
                            score = ano.score,
                            threshold = ano.cutoff,
                            minValue = 0.30,
                            maxValue = 0.70,
                            flaggedColor = FlagAnomalyCoral,
                        )
                        if (!ano.deviations.isNullOrEmpty()) {
                            Spacer(Modifier.height(6.dp))
                            Text("Top Training-IQR Deviations", style = MaterialTheme.typography.labelLarge)
                            IqrDeviationChart(deviations = ano.deviations)
                        }
                    } else {
                        Text(ano.reason ?: "Anomaly detector unavailable.", style = MaterialTheme.typography.bodySmall)
                    }
                }

                // 4. Water-Profile Clustering (K-Means k=2)
                val clu = result.cluster
                ResultSectionCard(
                    title = "4. Water-Profile Clustering (K-Means)",
                    status = clu.status,
                    tone = BadgeTone.OCEAN,
                ) {
                    if (clu.label != null) {
                        Text(
                            text = "Profile ${clu.id}: ${clu.label}",
                            style = MaterialTheme.typography.titleSmall,
                        )
                        Text(
                            text = "Descriptive context only (holdout silhouette 0.075 — weak separation).",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        if (clu.comparisons.isNotEmpty()) {
                            Spacer(Modifier.height(6.dp))
                            ClusterComparisonBars(comparisons = clu.comparisons)
                        }
                    } else {
                        Text(clu.reason ?: "Clustering unavailable.", style = MaterialTheme.typography.bodySmall)
                    }
                }

                // Reasons list
                if (result.summary.reasons.isNotEmpty()) {
                    Surface(
                        color = MaterialTheme.colorScheme.surface,
                        shape = RoundedCornerShape(14.dp),
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.7f)),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text("Evidence Notes", style = MaterialTheme.typography.titleSmall)
                            result.summary.reasons.forEach { reason ->
                                Text("• $reason", style = MaterialTheme.typography.bodySmall)
                            }
                        }
                    }
                }
            }

            // Recent history samples in active job
            val savedSamples = uiState.history?.samples.orEmpty()
            if (savedSamples.isNotEmpty()) {
                SectionHeader(title = "Saved Samples in Job", subtitle = "Tap any entry to inspect results")
                savedSamples.takeLast(8).reversed().forEach { entry ->
                    Surface(
                        onClick = { onSelectSavedSample(entry) },
                        color = MaterialTheme.colorScheme.surface,
                        shape = RoundedCornerShape(10.dp),
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.6f)),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Column {
                                Text(entry.sampleId ?: entry.result?.sampleId ?: "Sample #${entry.id ?: "?"}", style = MaterialTheme.typography.labelLarge)
                                Text(entry.formattedCreated, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                            StatusBadge(entry.result?.summary?.priority?.take(6)?.uppercase() ?: "OPEN", BadgeTone.OCEAN)
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun ResultSectionCard(
    title: String,
    status: String,
    tone: BadgeTone = BadgeTone.OCEAN,
    content: @Composable ColumnScope.() -> Unit,
) {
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
                Text(title, style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                StatusBadge(status.uppercase(), tone)
            }
            content()
        }
    }
}

@Composable
private fun MetricReadout(label: String, value: String) {
    Column {
        Text(label, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text(value, style = MonoMetricLarge.copy(fontSize = MaterialTheme.typography.titleLarge.fontSize))
    }
}

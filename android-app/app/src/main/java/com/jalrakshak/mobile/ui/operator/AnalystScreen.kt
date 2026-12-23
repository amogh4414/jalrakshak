package com.jalrakshak.mobile.ui.operator

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.*
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.Send
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.jalrakshak.mobile.domain.model.AnalystMode
import com.jalrakshak.mobile.ui.components.*

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun AnalystScreen(
    uiState: OperatorUiState,
    onAsk: (mode: AnalystMode, question: String, useGemini: Boolean) -> Unit,
    onClearMessages: () -> Unit,
) {
    var selectedMode by remember { mutableStateOf(AnalystMode.SAMPLE) }
    var question by remember { mutableStateOf("") }
    var useGemini by remember { mutableStateOf(true) }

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
                title = "Gemini AI Analyst",
                subtitle = "Grounded strictly in backend-computed evidence (no API keys in app)",
            )

            ScreeningDisclaimerBanner()

            if (!uiState.error.isNullOrBlank()) {
                ErrorBanner(message = uiState.error, onDismiss = onClearMessages)
            }

            Surface(
                color = MaterialTheme.colorScheme.surface,
                shape = RoundedCornerShape(14.dp),
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.7f)),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text(
                        text = "Active sample: ${uiState.latestInput?.sampleId ?: uiState.latestResult?.sampleId ?: "None screened yet"}",
                        style = MaterialTheme.typography.labelLarge,
                        color = MaterialTheme.colorScheme.primary,
                    )

                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        AnalystMode.entries.forEach { mode ->
                            FilterChip(
                                selected = selectedMode == mode,
                                onClick = { selectedMode = mode },
                                label = { Text(mode.displayLabel) },
                            )
                        }
                    }

                    Text(
                        text = selectedMode.description,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text("Use Gemini selection", style = MaterialTheme.typography.labelLarge)
                            Text(
                                "Turn off for deterministic local-only interpretation",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                        Switch(checked = useGemini, onCheckedChange = { useGemini = it })
                    }

                    if (selectedMode == AnalystMode.QUESTION) {
                        OutlinedTextField(
                            value = question,
                            onValueChange = { if (it.length <= 500) question = it },
                            label = { Text("Your question (${question.length}/500)") },
                            placeholder = { Text("e.g. Why did the classifier and anomaly detector disagree?") },
                            minLines = 2,
                            maxLines = 4,
                            modifier = Modifier.fillMaxWidth(),
                        )
                    }

                    Button(
                        onClick = { onAsk(selectedMode, question, useGemini) },
                        enabled = !uiState.isAskingAnalyst,
                        modifier = Modifier.fillMaxWidth().height(48.dp),
                    ) {
                        if (uiState.isAskingAnalyst) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(18.dp),
                                strokeWidth = 2.dp,
                                color = MaterialTheme.colorScheme.onPrimary,
                            )
                            Spacer(Modifier.width(8.dp))
                            Text("Requesting grounded brief…")
                        } else {
                            Icon(Icons.AutoMirrored.Outlined.Send, contentDescription = null, modifier = Modifier.size(18.dp))
                            Spacer(Modifier.width(8.dp))
                            Text("Generate Analyst Brief")
                        }
                    }
                }
            }

            uiState.analystResponse?.let { brief ->
                Surface(
                    color = MaterialTheme.colorScheme.surface,
                    shape = RoundedCornerShape(14.dp),
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.secondary.copy(alpha = 0.5f)),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(6.dp),
                            ) {
                                Icon(Icons.Outlined.AutoAwesome, contentDescription = null, tint = MaterialTheme.colorScheme.secondary)
                                Text(brief.title, style = MaterialTheme.typography.titleMedium)
                            }
                            StatusBadge(
                                label = brief.source.uppercase(),
                                tone = if (brief.source == "gemini") BadgeTone.OCEAN else BadgeTone.NEUTRAL,
                            )
                        }
                        if (!brief.model.isNullOrBlank()) {
                            Text("Model: ${brief.model}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        if (!brief.fallbackReason.isNullOrBlank()) {
                            Text("Fallback reason: ${brief.fallbackReason}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        HorizontalDivider(color = MaterialTheme.colorScheme.outline.copy(alpha = 0.4f))
                        brief.sections.forEach { sec ->
                            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                Text(
                                    text = sec.id.replace('_', ' ').uppercase(),
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.primary,
                                )
                                Text(sec.text, style = MaterialTheme.typography.bodyMedium)
                            }
                        }
                        ScreeningDisclaimerBanner(brief.limitation)
                    }
                }
            }
        }
    }
}

package com.jalrakshak.mobile.ui.operator

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.*
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.jalrakshak.mobile.domain.model.JobInfo
import com.jalrakshak.mobile.domain.model.UserProfile
import com.jalrakshak.mobile.ui.components.*

@Composable
fun OperatorHomeScreen(
    user: UserProfile,
    uiState: OperatorUiState,
    onRefresh: () -> Unit,
    onSelectJob: (String) -> Unit,
    onOpenMeasurements: () -> Unit,
    onOpenResults: () -> Unit,
    onOpenAnalyst: () -> Unit,
    onOpenRequests: () -> Unit,
    onLogout: () -> Unit,
) {
    LaunchedEffect(Unit) { onRefresh() }

    Scaffold(containerColor = MaterialTheme.colorScheme.background) { padding ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(padding),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            item {
                OceanHeroHeader(
                    title = "Field Operator Desk",
                    subtitle = "${user.displayLabel} · ${uiState.health?.status?.uppercase() ?: "CONNECTING"}",
                    badge = "Scientific Screening",
                    trailing = {
                        IconButton(onClick = onLogout) {
                            Icon(Icons.AutoMirrored.Outlined.Logout, contentDescription = "Sign out", tint = MaterialTheme.colorScheme.onPrimary)
                        }
                    },
                )
            }

            item { ScreeningDisclaimerBanner() }

            if (!uiState.error.isNullOrBlank()) {
                item { ErrorBanner(message = uiState.error, onRetry = onRefresh) }
            }

            // Health component readiness strip
            uiState.health?.let { health ->
                item {
                    Surface(
                        color = MaterialTheme.colorScheme.surface,
                        shape = RoundedCornerShape(12.dp),
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.7f)),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Column(
                            modifier = Modifier.padding(12.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp),
                        ) {
                            Text("Remote Model Readiness", style = MaterialTheme.typography.labelLarge)
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(6.dp),
                            ) {
                                listOf("regression", "classification", "anomaly", "cluster").forEach { key ->
                                    val ready = health.components[key] == true
                                    StatusBadge(
                                        label = "${key.take(4).uppercase()}: ${if (ready) "OK" else "OFF"}",
                                        tone = if (ready) BadgeTone.TEAL else BadgeTone.CORAL,
                                    )
                                }
                            }
                        }
                    }
                }
            }

            // Quick workspace actions
            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    WorkspaceActionCard(
                        icon = Icons.Outlined.Science,
                        title = "Measure / CSV",
                        subtitle = "Screen sample",
                        onClick = onOpenMeasurements,
                        modifier = Modifier.weight(1f),
                    )
                    WorkspaceActionCard(
                        icon = Icons.Outlined.Analytics,
                        title = "Model Results",
                        subtitle = if (uiState.latestResult != null) "View latest" else "No screen yet",
                        onClick = onOpenResults,
                        modifier = Modifier.weight(1f),
                    )
                }
            }
            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    WorkspaceActionCard(
                        icon = Icons.Outlined.AutoAwesome,
                        title = "AI Analyst",
                        subtitle = "Evidence brief",
                        onClick = onOpenAnalyst,
                        modifier = Modifier.weight(1f),
                    )
                    WorkspaceActionCard(
                        icon = Icons.Outlined.AssignmentLate,
                        title = "Lab Requests",
                        subtitle = "${uiState.requests.size} tracked",
                        onClick = onOpenRequests,
                        modifier = Modifier.weight(1f),
                    )
                }
            }

            uiState.jobSummary?.let { summary ->
                item {
                    Surface(
                        color = MaterialTheme.colorScheme.surface,
                        shape = RoundedCornerShape(14.dp),
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.7f)),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Row(
                            modifier = Modifier.fillMaxWidth().padding(14.dp),
                            horizontalArrangement = Arrangement.SpaceBetween,
                        ) {
                            Column {
                                Text("Samples", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                Text("${summary.sampleCount}", style = MaterialTheme.typography.titleLarge)
                            }
                            Column {
                                Text("Flagged", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                Text("${summary.flaggedCount}", style = MaterialTheme.typography.titleLarge)
                            }
                            Column {
                                Text("Analyst Calls", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                Text("${summary.analystCount}", style = MaterialTheme.typography.titleLarge)
                            }
                        }
                    }
                }
            }

            item {
                SectionHeader(
                    title = "Assigned Investigation Jobs",
                    subtitle = "Tap a job to set it as your active X-Jalrakshak-Job scope",
                    action = {
                        IconButton(onClick = onRefresh) {
                            Icon(Icons.Outlined.Refresh, contentDescription = "Refresh jobs")
                        }
                    },
                )
            }

            if (uiState.isLoading && uiState.jobs.isEmpty()) {
                item { LoadingState("Loading assigned jobs…") }
            } else if (uiState.jobs.isEmpty()) {
                item {
                    EmptyState(
                        icon = Icons.Outlined.WorkOutline,
                        title = "No jobs assigned yet",
                        description = "Ask an administrator to assign you to an investigation job or the default demo job.",
                    )
                }
            } else {
                items(uiState.jobs, key = { it.id }) { job ->
                    JobCard(
                        job = job,
                        isSelected = job.id == uiState.activeJobId,
                        onClick = { onSelectJob(job.id) },
                    )
                }
            }
        }
    }
}

@Composable
private fun WorkspaceActionCard(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    title: String,
    subtitle: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Surface(
        onClick = onClick,
        modifier = modifier,
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(14.dp),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.7f)),
    ) {
        Row(
            modifier = Modifier.padding(14.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Icon(icon, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
            Column {
                Text(title, style = MaterialTheme.typography.titleSmall)
                Text(subtitle, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@Composable
private fun JobCard(
    job: JobInfo,
    isSelected: Boolean,
    onClick: () -> Unit,
) {
    Surface(
        onClick = onClick,
        modifier = Modifier.fillMaxWidth(),
        color = if (isSelected) MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.45f) else MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(14.dp),
        border = BorderStroke(
            width = if (isSelected) 1.5.dp else 1.dp,
            color = if (isSelected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline.copy(alpha = 0.7f),
        ),
    ) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(job.name.ifBlank { job.id }, style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                if (job.isDefaultDemo) {
                    StatusBadge("DEMO JOB", BadgeTone.OCEAN)
                } else if (isSelected) {
                    StatusBadge("ACTIVE", BadgeTone.TEAL)
                }
            }
            Text("Job ID: ${job.id}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                job.sampleCount?.let {
                    Text("$it samples", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                job.status?.let {
                    Text("Status: $it", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}

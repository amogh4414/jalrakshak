package com.jalrakshak.mobile.ui.community

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.*
import androidx.compose.material.icons.outlined.Check
import androidx.compose.material.icons.outlined.FactCheck
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import com.jalrakshak.mobile.domain.model.Complaint
import com.jalrakshak.mobile.domain.model.ComplaintStatus
import com.jalrakshak.mobile.ui.components.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ComplaintDetailScreen(
    complaintId: String,
    uiState: CommunityUiState,
    onLoad: (String) -> Unit,
    onBack: () -> Unit,
) {
    LaunchedEffect(complaintId) {
        onLoad(complaintId)
    }

    val complaint = uiState.selectedComplaint?.takeIf { it.id == complaintId }
        ?: uiState.complaints.firstOrNull { it.id == complaintId }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Report Tracking") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back")
                    }
                },
                actions = {
                    IconButton(onClick = { onLoad(complaintId) }) {
                        Icon(Icons.Outlined.Refresh, contentDescription = "Refresh status")
                    }
                },
            )
        },
        containerColor = MaterialTheme.colorScheme.background,
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            if (!uiState.error.isNullOrBlank()) {
                ErrorBanner(message = uiState.error, onRetry = { onLoad(complaintId) })
            }
            if (complaint == null) {
                LoadingState("Loading complaint details…")
            } else {
                ComplaintHeaderCard(complaint)
                StatusTimelineCard(complaint)
                complaint.effectiveAdminNote?.let { note ->
                    Surface(
                        color = MaterialTheme.colorScheme.surface,
                        shape = RoundedCornerShape(14.dp),
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.7f)),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Column(
                            modifier = Modifier.padding(16.dp),
                            verticalArrangement = Arrangement.spacedBy(6.dp),
                        ) {
                            Text("Administrator Update", style = MaterialTheme.typography.titleSmall)
                            Text(note, style = MaterialTheme.typography.bodyMedium)
                            complaint.reviewedAt?.let {
                                Text("Updated: $it", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }
                }
                complaint.effectivePublishedSummary?.let { summary ->
                    Surface(
                        color = MaterialTheme.colorScheme.secondaryContainer.copy(alpha = 0.55f),
                        shape = RoundedCornerShape(14.dp),
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.secondary.copy(alpha = 0.5f)),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Column(
                            modifier = Modifier.padding(16.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp),
                        ) {
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(8.dp),
                            ) {
                                Icon(Icons.AutoMirrored.Outlined.FactCheck, contentDescription = null, tint = MaterialTheme.colorScheme.secondary)
                                Text("Published Community Finding", style = MaterialTheme.typography.titleMedium)
                            }
                            Text(summary, style = MaterialTheme.typography.bodyMedium)
                            complaint.publishedAt?.let {
                                Text("Published: $it", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }
                }
                ScreeningDisclaimerBanner()
            }
        }
    }
}

@Composable
private fun ComplaintHeaderCard(complaint: Complaint) {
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
                Text("Ref #${complaint.id}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                StatusBadge(
                    label = complaint.parsedStatus.displayLabel,
                    tone = when (complaint.parsedStatus) {
                        ComplaintStatus.SUMMARY_PUBLISHED -> BadgeTone.TEAL
                        ComplaintStatus.REJECTED -> BadgeTone.CORAL
                        ComplaintStatus.APPROVED, ComplaintStatus.ASSIGNED, ComplaintStatus.SCREENING_COMPLETE -> BadgeTone.OCEAN
                        else -> BadgeTone.AMBER
                    },
                )
            }
            Text(complaint.affectedArea.ifBlank { "Reported Locality" }, style = MaterialTheme.typography.titleLarge)
            Text(complaint.locationDetails, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            HorizontalDivider(color = MaterialTheme.colorScheme.outline.copy(alpha = 0.4f))
            Text(complaint.description, style = MaterialTheme.typography.bodyMedium)
            complaint.observations?.takeIf { it.isNotBlank() }?.let { obs ->
                Text(obs, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            Text(
                text = "Submitted: ${complaint.submissionDate ?: complaint.createdAt ?: "—"}",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
private fun StatusTimelineCard(complaint: Complaint) {
    val isRejected = complaint.parsedStatus == ComplaintStatus.REJECTED
    val steps = if (isRejected) {
        listOf("Submitted", "Under Review", "Rejected")
    } else {
        listOf("Submitted", "Under Review", "Approved", "Assigned", "Screening Complete", "Summary Published")
    }
    val currentStep = complaint.parsedStatus.stepIndex.coerceIn(0, steps.lastIndex)

    Surface(
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(14.dp),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.7f)),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text("Status Timeline", style = MaterialTheme.typography.titleMedium)
            steps.forEachIndexed { idx, label ->
                val done = idx <= currentStep
                val dotColor = when {
                    isRejected && idx == steps.lastIndex -> MaterialTheme.colorScheme.error
                    done -> MaterialTheme.colorScheme.secondary
                    else -> MaterialTheme.colorScheme.surfaceVariant
                }
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Box(
                        modifier = Modifier.size(22.dp).clip(CircleShape).background(dotColor),
                        contentAlignment = Alignment.Center,
                    ) {
                        if (done) {
                            Icon(
                                Icons.Outlined.Check,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.onSecondary,
                                modifier = Modifier.size(14.dp),
                            )
                        }
                    }
                    Text(
                        text = label,
                        style = if (idx == currentStep) MaterialTheme.typography.titleSmall else MaterialTheme.typography.bodyMedium,
                        color = if (done) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
    }
}

package com.jalrakshak.mobile.ui.community

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.*
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.jalrakshak.mobile.domain.model.Complaint
import com.jalrakshak.mobile.domain.model.ComplaintStatus
import com.jalrakshak.mobile.domain.model.UserProfile
import com.jalrakshak.mobile.ui.components.*

@Composable
fun CommunityHomeScreen(
    user: UserProfile,
    uiState: CommunityUiState,
    onRefresh: () -> Unit,
    onReportConcern: () -> Unit,
    onOpenComplaint: (Complaint) -> Unit,
    onOpenFindings: () -> Unit,
    onLogout: () -> Unit,
) {
    LaunchedEffect(Unit) {
        onRefresh()
    }

    Scaffold(
        floatingActionButton = {
            ExtendedFloatingActionButton(
                onClick = onReportConcern,
                icon = { Icon(Icons.Outlined.AddCircleOutline, contentDescription = null) },
                text = { Text("Report Concern") },
                containerColor = MaterialTheme.colorScheme.secondary,
                contentColor = MaterialTheme.colorScheme.onSecondary,
            )
        },
        containerColor = MaterialTheme.colorScheme.background,
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding),
            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 16.dp, bottom = 92.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            item {
                OceanHeroHeader(
                    title = "Hello, ${user.displayLabel}",
                    subtitle = user.villageName?.let { "$it · Community Reporter" } ?: "Community Reporter Portal",
                    badge = "Account ${user.status}",
                    trailing = {
                        IconButton(onClick = onLogout) {
                            Icon(
                                Icons.AutoMirrored.Outlined.Logout,
                                contentDescription = "Sign out",
                                tint = MaterialTheme.colorScheme.onPrimary,
                            )
                        }
                    },
                )
            }

            item {
                ScreeningDisclaimerBanner()
            }

            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    CommunitySummaryTile(
                        label = "My Reports",
                        value = uiState.complaints.size.toString(),
                        icon = Icons.AutoMirrored.Outlined.Assignment,
                        modifier = Modifier.weight(1f),
                    )
                    CommunitySummaryTile(
                        label = "Published Findings",
                        value = uiState.publishedFindings.size.toString(),
                        icon = Icons.AutoMirrored.Outlined.FactCheck,
                        onClick = onOpenFindings,
                        modifier = Modifier.weight(1f),
                    )
                }
            }

            if (!uiState.error.isNullOrBlank()) {
                item {
                    ErrorBanner(message = uiState.error, onRetry = onRefresh)
                }
            }

            item {
                SectionHeader(
                    title = "Your Submitted Reports",
                    subtitle = "Tap any report to track status updates and findings",
                    action = {
                        IconButton(onClick = onRefresh) {
                            Icon(Icons.Outlined.Refresh, contentDescription = "Refresh reports")
                        }
                    },
                )
            }

            if (uiState.isLoading && uiState.complaints.isEmpty()) {
                item { LoadingState("Loading community reports…") }
            } else if (uiState.complaints.isEmpty()) {
                item {
                    EmptyState(
                        icon = Icons.Outlined.WaterDrop,
                        title = "No reports submitted yet",
                        description = "Report cloudy water, unusual odor, sediment, or supply concerns in your locality so administrators can assign field screening.",
                        actionLabel = "Report a Water Concern",
                        onAction = onReportConcern,
                    )
                }
            } else {
                items(uiState.complaints, key = { it.id }) { complaint ->
                    ComplaintCard(
                        complaint = complaint,
                        onClick = { onOpenComplaint(complaint) },
                    )
                }
            }
        }
    }
}

@Composable
private fun CommunitySummaryTile(
    label: String,
    value: String,
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    modifier: Modifier = Modifier,
    onClick: (() -> Unit)? = null,
) {
    val content: @Composable () -> Unit = {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Icon(icon, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(20.dp))
            Text(value, style = MaterialTheme.typography.headlineMedium, color = MaterialTheme.colorScheme.onSurface)
            Text(label, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
    if (onClick != null) {
        Surface(
            onClick = onClick,
            modifier = modifier,
            color = MaterialTheme.colorScheme.surface,
            shape = RoundedCornerShape(14.dp),
            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.7f)),
        ) { content() }
    } else {
        Surface(
            modifier = modifier,
            color = MaterialTheme.colorScheme.surface,
            shape = RoundedCornerShape(14.dp),
            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.7f)),
        ) { content() }
    }
}

@Composable
fun ComplaintCard(
    complaint: Complaint,
    onClick: () -> Unit,
) {
    val tone = when (complaint.parsedStatus) {
        ComplaintStatus.SUMMARY_PUBLISHED -> BadgeTone.TEAL
        ComplaintStatus.SCREENING_COMPLETE -> BadgeTone.OCEAN
        ComplaintStatus.REJECTED -> BadgeTone.CORAL
        ComplaintStatus.APPROVED, ComplaintStatus.ASSIGNED -> BadgeTone.OCEAN
        else -> BadgeTone.AMBER
    }
    Surface(
        onClick = onClick,
        modifier = Modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(14.dp),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.7f)),
    ) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = "Ref #${complaint.id.take(10)}",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                StatusBadge(label = complaint.parsedStatus.displayLabel, tone = tone)
            }
            Text(
                text = complaint.affectedArea.ifBlank { complaint.locationDetails },
                style = MaterialTheme.typography.titleMedium,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            Text(
                text = complaint.description,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = complaint.submissionDate ?: complaint.createdAt?.take(10) ?: "—",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                if (complaint.effectivePublishedSummary != null) {
                    Text(
                        text = "View published summary →",
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.secondary,
                    )
                }
            }
        }
    }
}

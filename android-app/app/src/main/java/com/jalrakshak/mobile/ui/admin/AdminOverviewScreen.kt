package com.jalrakshak.mobile.ui.admin

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.*
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import com.jalrakshak.mobile.domain.model.UserProfile
import com.jalrakshak.mobile.ui.components.*

@Composable
fun AdminOverviewScreen(
    user: UserProfile,
    uiState: AdminUiState,
    onRefresh: () -> Unit,
    onOpenRegistrations: () -> Unit,
    onOpenComplaints: () -> Unit,
    onOpenJobs: () -> Unit,
    onOpenRequests: () -> Unit,
    onLogout: () -> Unit,
) {
    LaunchedEffect(Unit) { onRefresh() }

    val pendingRegs = uiState.overview?.pendingVillageRegistrations ?: uiState.pendingRegistrations.size
    val openComplaints = uiState.overview?.openComplaintsCount
        ?: uiState.complaints.count { it.status == "submitted" || it.status == "under_review" }
    val totalJobs = uiState.overview?.totalJobsCount ?: uiState.jobs.size
    val pendingReqs = uiState.overview?.pendingRequestsCount
        ?: uiState.requests.count { it.status.equals("open", ignoreCase = true) || it.status.equals("in_review", ignoreCase = true) }

    Scaffold(containerColor = MaterialTheme.colorScheme.background) { padding ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(padding),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            item {
                OceanHeroHeader(
                    title = "Administrator Console",
                    subtitle = "${user.displayLabel} · Reviews, assignments & public findings",
                    badge = "Role: Admin",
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
            if (!uiState.infoMessage.isNullOrBlank()) {
                item {
                    Surface(
                        color = MaterialTheme.colorScheme.secondaryContainer,
                        shape = RoundedCornerShape(10.dp),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Text(uiState.infoMessage, modifier = Modifier.padding(12.dp), style = MaterialTheme.typography.bodySmall)
                    }
                }
            }

            item {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    AdminStatCard("Pending Accounts", "$pendingRegs", Icons.Outlined.PersonAdd, onOpenRegistrations, Modifier.weight(1f))
                    AdminStatCard("Open Complaints", "$openComplaints", Icons.Outlined.ReportProblem, onOpenComplaints, Modifier.weight(1f))
                }
            }
            item {
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    AdminStatCard("Investigation Jobs", "$totalJobs", Icons.Outlined.WorkOutline, onOpenJobs, Modifier.weight(1f))
                    AdminStatCard("Operator Requests", "$pendingReqs", Icons.Outlined.AssignmentLate, onOpenRequests, Modifier.weight(1f))
                }
            }

            item {
                SectionHeader(
                    title = "Management Workflows",
                    action = {
                        IconButton(onClick = onRefresh) {
                            Icon(Icons.Outlined.Refresh, contentDescription = "Refresh admin data")
                        }
                    },
                )
            }

            item {
                AdminMenuRow(
                    icon = Icons.Outlined.VerifiedUser,
                    title = "Review Community Registrations",
                    subtitle = "Approve or reject pending village reporter accounts",
                    onClick = onOpenRegistrations,
                )
            }
            item {
                AdminMenuRow(
                    icon = Icons.AutoMirrored.Outlined.FactCheck,
                    title = "Complaints & Job Creation",
                    subtitle = "Approve/reject reports and create linked screening jobs",
                    onClick = onOpenComplaints,
                )
            }
            item {
                AdminMenuRow(
                    icon = Icons.Outlined.Engineering,
                    title = "Jobs, Operators & Publish Findings",
                    subtitle = "Assign operators, create accounts, publish public summaries",
                    onClick = onOpenJobs,
                )
            }
            item {
                AdminMenuRow(
                    icon = Icons.Outlined.Science,
                    title = "Operator Lab Requests",
                    subtitle = "Track and respond to field investigation requests",
                    onClick = onOpenRequests,
                )
            }
        }
    }
}

@Composable
private fun AdminStatCard(
    label: String,
    value: String,
    icon: ImageVector,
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
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Icon(icon, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(20.dp))
            Text(value, style = MaterialTheme.typography.headlineMedium)
            Text(label, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun AdminMenuRow(
    icon: ImageVector,
    title: String,
    subtitle: String,
    onClick: () -> Unit,
) {
    Surface(
        onClick = onClick,
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(14.dp),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.7f)),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(
            modifier = Modifier.padding(14.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Icon(icon, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
            Column(modifier = Modifier.weight(1f)) {
                Text(title, style = MaterialTheme.typography.titleSmall)
                Text(subtitle, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            Icon(Icons.Outlined.ChevronRight, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

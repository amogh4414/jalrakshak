package com.jalrakshak.mobile.ui.admin

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.*
import androidx.compose.material.icons.outlined.FactCheck
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.jalrakshak.mobile.domain.model.Complaint
import com.jalrakshak.mobile.domain.model.ComplaintStatus
import com.jalrakshak.mobile.ui.components.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AdminComplaintsScreen(
    uiState: AdminUiState,
    onReview: (complaintId: String, decision: String, reason: String?) -> Unit,
    onCreateJob: (complaintId: String, name: String?, operatorId: String?) -> Unit,
    onRefresh: () -> Unit,
    onBack: () -> Unit,
) {
    var createJobTarget by remember { mutableStateOf<Complaint?>(null) }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Complaints Review") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back")
                    }
                },
            )
        },
        containerColor = MaterialTheme.colorScheme.background,
    ) { padding ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(padding),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            if (!uiState.error.isNullOrBlank()) {
                item { ErrorBanner(message = uiState.error, onRetry = onRefresh) }
            }
            if (uiState.complaints.isEmpty()) {
                item {
                    EmptyState(
                        icon = Icons.AutoMirrored.Outlined.FactCheck,
                        title = "No complaints found",
                        description = "Submitted community water concerns will appear here for review.",
                    )
                }
            } else {
                items(uiState.complaints, key = { it.id }) { c ->
                    Surface(
                        color = MaterialTheme.colorScheme.surface,
                        shape = RoundedCornerShape(14.dp),
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.7f)),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                Text("Ref #${c.id.take(10)}", style = MaterialTheme.typography.labelSmall)
                                StatusBadge(
                                    c.parsedStatus.displayLabel,
                                    when (c.parsedStatus) {
                                        ComplaintStatus.SUMMARY_PUBLISHED -> BadgeTone.TEAL
                                        ComplaintStatus.REJECTED -> BadgeTone.CORAL
                                        ComplaintStatus.APPROVED, ComplaintStatus.ASSIGNED -> BadgeTone.OCEAN
                                        else -> BadgeTone.AMBER
                                    },
                                )
                            }
                            Text(c.affectedArea.ifBlank { c.locationDetails }, style = MaterialTheme.typography.titleMedium)
                            Text(c.description, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            c.jobId?.let {
                                Text("Linked job: $it", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.primary)
                            }
                            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                if (c.status == "submitted") {
                                    TextButton(onClick = { onReview(c.id, "under_review", null) }) { Text("Start Review") }
                                }
                                if (c.status == "submitted" || c.status == "under_review") {
                                    Button(onClick = { onReview(c.id, "approve", null) }) { Text("Approve") }
                                    OutlinedButton(onClick = { onReview(c.id, "reject", "Does not meet review criteria.") }) { Text("Reject") }
                                }
                                if (c.status == "approved" && c.jobId == null) {
                                    Button(onClick = { createJobTarget = c }) { Text("Create Job") }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    createJobTarget?.let { target ->
        var jobName by remember { mutableStateOf("Investigation: ${target.affectedArea.ifBlank { target.id.take(6) }}") }
        var operatorId by remember { mutableStateOf("") }
        AlertDialog(
            onDismissRequest = { createJobTarget = null },
            title = { Text("Create Investigation Job") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    OutlinedTextField(
                        value = jobName,
                        onValueChange = { jobName = it },
                        label = { Text("Job Name") },
                        modifier = Modifier.fillMaxWidth(),
                    )
                    OutlinedTextField(
                        value = operatorId,
                        onValueChange = { operatorId = it },
                        label = { Text("Assign Operator User ID (optional)") },
                        placeholder = { Text("e.g. operator-one") },
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            },
            confirmButton = {
                Button(onClick = {
                    onCreateJob(target.id, jobName, operatorId)
                    createJobTarget = null
                }) { Text("Create") }
            },
            dismissButton = { TextButton(onClick = { createJobTarget = null }) { Text("Cancel") } },
        )
    }
}

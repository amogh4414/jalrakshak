package com.jalrakshak.mobile.ui.admin

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.WorkOutline
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.jalrakshak.mobile.domain.model.JobInfo
import com.jalrakshak.mobile.ui.components.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AdminJobsScreen(
    uiState: AdminUiState,
    onCreateJob: (String) -> Unit,
    onAssignOperator: (jobId: String, userId: String) -> Unit,
    onPublishSummary: (jobId: String, summaryText: String) -> Unit,
    onBack: () -> Unit,
) {
    var showCreateJob by remember { mutableStateOf(false) }
    var assignTarget by remember { mutableStateOf<JobInfo?>(null) }
    var publishTarget by remember { mutableStateOf<JobInfo?>(null) }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Jobs & Public Findings") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back")
                    }
                },
            )
        },
        floatingActionButton = {
            ExtendedFloatingActionButton(
                onClick = { showCreateJob = true },
                icon = { Icon(Icons.Outlined.Add, contentDescription = null) },
                text = { Text("New Job") },
            )
        },
        containerColor = MaterialTheme.colorScheme.background,
    ) { padding ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(padding),
            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 16.dp, bottom = 92.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            item { ScreeningDisclaimerBanner() }
            if (uiState.jobs.isEmpty()) {
                item {
                    EmptyState(
                        icon = Icons.Outlined.WorkOutline,
                        title = "No investigation jobs yet",
                        description = "Create a new job or generate one from an approved community complaint.",
                    )
                }
            } else {
                items(uiState.jobs, key = { it.id }) { job ->
                    Surface(
                        color = MaterialTheme.colorScheme.surface,
                        shape = RoundedCornerShape(14.dp),
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.7f)),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                Text(job.name.ifBlank { job.id }, style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                                if (job.isDefaultDemo) StatusBadge("DEMO", BadgeTone.OCEAN)
                            }
                            Text("ID: ${job.id}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            Text("Samples: ${job.sampleCount ?: 0} · Analyst: ${job.analystCount ?: 0}", style = MaterialTheme.typography.bodySmall)
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                OutlinedButton(onClick = { assignTarget = job }) { Text("Assign Operator") }
                                Button(onClick = { publishTarget = job }) { Text("Publish Summary") }
                            }
                        }
                    }
                }
            }
        }
    }

    if (showCreateJob) {
        var name by remember { mutableStateOf("") }
        AlertDialog(
            onDismissRequest = { showCreateJob = false },
            title = { Text("Create Investigation Job") },
            text = {
                OutlinedTextField(
                    value = name,
                    onValueChange = { name = it },
                    label = { Text("Job Name") },
                    modifier = Modifier.fillMaxWidth(),
                )
            },
            confirmButton = {
                Button(onClick = { onCreateJob(name); showCreateJob = false }) { Text("Create") }
            },
            dismissButton = { TextButton(onClick = { showCreateJob = false }) { Text("Cancel") } },
        )
    }

    assignTarget?.let { job ->
        var operatorId by remember { mutableStateOf("") }
        AlertDialog(
            onDismissRequest = { assignTarget = null },
            title = { Text("Assign Operator to ${job.name.ifBlank { job.id }}") },
            text = {
                OutlinedTextField(
                    value = operatorId,
                    onValueChange = { operatorId = it },
                    label = { Text("Operator User ID") },
                    placeholder = { Text("e.g. operator-one") },
                    modifier = Modifier.fillMaxWidth(),
                )
            },
            confirmButton = {
                Button(onClick = { onAssignOperator(job.id, operatorId); assignTarget = null }) { Text("Assign") }
            },
            dismissButton = { TextButton(onClick = { assignTarget = null }) { Text("Cancel") } },
        )
    }

    publishTarget?.let { job ->
        var summary by remember { mutableStateOf(job.publishedSummary ?: job.summaryText ?: "") }
        AlertDialog(
            onDismissRequest = { publishTarget = null },
            title = { Text("Publish Public Finding") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(
                        "Visible to the linked community reporter after publication. Include a clear screening-only note.",
                        style = MaterialTheme.typography.bodySmall,
                    )
                    OutlinedTextField(
                        value = summary,
                        onValueChange = { summary = it },
                        label = { Text("Public summary text") },
                        minLines = 3,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            },
            confirmButton = {
                Button(onClick = { onPublishSummary(job.id, summary); publishTarget = null }) { Text("Publish") }
            },
            dismissButton = { TextButton(onClick = { publishTarget = null }) { Text("Cancel") } },
        )
    }
}

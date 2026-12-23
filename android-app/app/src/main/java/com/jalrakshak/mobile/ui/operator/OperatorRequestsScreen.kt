package com.jalrakshak.mobile.ui.operator

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.AssignmentLate
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.jalrakshak.mobile.ui.components.*

@Composable
fun OperatorRequestsScreen(
    uiState: OperatorUiState,
    onRefresh: () -> Unit,
    onCreateRequest: (category: String, title: String, details: String, onDone: () -> Unit) -> Unit,
    onClearMessages: () -> Unit,
) {
    LaunchedEffect(Unit) { onRefresh() }

    var showDialog by remember { mutableStateOf(false) }

    Scaffold(
        floatingActionButton = {
            ExtendedFloatingActionButton(
                onClick = { showDialog = true },
                icon = { Icon(Icons.Outlined.Add, contentDescription = null) },
                text = { Text("New Request") },
            )
        },
        containerColor = MaterialTheme.colorScheme.background,
    ) { padding ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(padding),
            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 16.dp, bottom = 92.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            item {
                SectionHeader(
                    title = "Investigation & Lab Requests",
                    subtitle = "Job: ${uiState.activeJobId ?: "All my requests"}",
                )
            }
            if (!uiState.error.isNullOrBlank()) {
                item { ErrorBanner(message = uiState.error, onDismiss = onClearMessages) }
            }
            if (uiState.requests.isEmpty()) {
                item {
                    EmptyState(
                        icon = Icons.Outlined.AssignmentLate,
                        title = "No requests raised yet",
                        description = "Raise an investigation or confirmatory laboratory testing request for administrator review.",
                        actionLabel = "Raise Request",
                        onAction = { showDialog = true },
                    )
                }
            } else {
                items(uiState.requests, key = { it.id }) { req ->
                    Surface(
                        color = MaterialTheme.colorScheme.surface,
                        shape = RoundedCornerShape(14.dp),
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.7f)),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                            ) {
                                StatusBadge(req.category.uppercase(), BadgeTone.OCEAN)
                                StatusBadge(
                                    label = req.status.uppercase(),
                                    tone = when (req.status.lowercase()) {
                                        "approved", "resolved" -> BadgeTone.TEAL
                                        "rejected" -> BadgeTone.CORAL
                                        else -> BadgeTone.AMBER
                                    },
                                )
                            }
                            Text(req.title, style = MaterialTheme.typography.titleMedium)
                            Text(req.details, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            req.effectiveResponse?.let { resp ->
                                HorizontalDivider(color = MaterialTheme.colorScheme.outline.copy(alpha = 0.4f))
                                Text("Admin response: $resp", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.secondary)
                            }
                        }
                    }
                }
            }
        }
    }

    if (showDialog) {
        var category by remember { mutableStateOf("additional_lab_testing") }
        var title by remember { mutableStateOf("") }
        var details by remember { mutableStateOf("") }
        AlertDialog(
            onDismissRequest = { showDialog = false },
            title = { Text("Raise Request") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        FilterChip(
                            selected = category == "additional_lab_testing",
                            onClick = { category = "additional_lab_testing" },
                            label = { Text("Lab Testing") },
                        )
                        FilterChip(
                            selected = category == "additional_investigation",
                            onClick = { category = "additional_investigation" },
                            label = { Text("Investigation") },
                        )
                    }
                    OutlinedTextField(
                        value = title,
                        onValueChange = { title = it },
                        label = { Text("Title *") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    OutlinedTextField(
                        value = details,
                        onValueChange = { details = it },
                        label = { Text("Details *") },
                        minLines = 3,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            },
            confirmButton = {
                Button(onClick = {
                    onCreateRequest(category, title, details) { showDialog = false }
                }) { Text("Submit") }
            },
            dismissButton = {
                TextButton(onClick = { showDialog = false }) { Text("Cancel") }
            },
        )
    }
}

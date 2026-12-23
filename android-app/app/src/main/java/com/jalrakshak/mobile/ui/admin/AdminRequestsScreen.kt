package com.jalrakshak.mobile.ui.admin

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.AssignmentLate
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.jalrakshak.mobile.domain.model.OperatorRequest
import com.jalrakshak.mobile.ui.components.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AdminRequestsScreen(
    uiState: AdminUiState,
    onRespond: (requestId: String, status: String, responseText: String) -> Unit,
    onBack: () -> Unit,
) {
    var respondTarget by remember { mutableStateOf<OperatorRequest?>(null) }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Operator Requests") },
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
            if (uiState.requests.isEmpty()) {
                item {
                    EmptyState(
                        icon = Icons.Outlined.AssignmentLate,
                        title = "No operator requests",
                        description = "Field operator investigation and laboratory testing requests will appear here.",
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
                            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                StatusBadge(req.category.uppercase(), BadgeTone.OCEAN)
                                StatusBadge(req.status.uppercase(), BadgeTone.AMBER)
                            }
                            Text(req.title, style = MaterialTheme.typography.titleMedium)
                            Text(req.details, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            req.response?.takeIf { it.isNotBlank() }?.let {
                                Text("Response: $it", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.secondary)
                            }
                            Button(onClick = { respondTarget = req }) {
                                Text("Respond")
                            }
                        }
                    }
                }
            }
        }
    }

    respondTarget?.let { req ->
        var status by remember { mutableStateOf("approved") }
        var text by remember { mutableStateOf("") }
        AlertDialog(
            onDismissRequest = { respondTarget = null },
            title = { Text("Respond to Request") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        FilterChip(selected = status == "approved", onClick = { status = "approved" }, label = { Text("Approved") })
                        FilterChip(selected = status == "rejected", onClick = { status = "rejected" }, label = { Text("Rejected") })
                        FilterChip(selected = status == "completed", onClick = { status = "completed" }, label = { Text("Completed") })
                    }
                    OutlinedTextField(
                        value = text,
                        onValueChange = { text = it },
                        label = { Text("Response message") },
                        minLines = 3,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            },
            confirmButton = {
                Button(onClick = {
                    onRespond(req.id, status, text)
                    respondTarget = null
                }) { Text("Send") }
            },
            dismissButton = { TextButton(onClick = { respondTarget = null }) { Text("Cancel") } },
        )
    }
}

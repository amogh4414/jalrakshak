package com.jalrakshak.mobile.ui.admin

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.VerifiedUser
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.jalrakshak.mobile.domain.model.UserProfile
import com.jalrakshak.mobile.ui.components.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AdminRegistrationsScreen(
    uiState: AdminUiState,
    onReview: (userId: String, decision: String, reason: String?) -> Unit,
    onRefresh: () -> Unit,
    onBack: () -> Unit,
) {
    var rejectTarget by remember { mutableStateOf<UserProfile?>(null) }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Community Registrations") },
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
            if (uiState.pendingRegistrations.isEmpty()) {
                item {
                    EmptyState(
                        icon = Icons.Outlined.VerifiedUser,
                        title = "No pending registrations",
                        description = "All community reporter registrations have been reviewed.",
                    )
                }
            } else {
                items(uiState.pendingRegistrations, key = { it.id }) { reg ->
                    Surface(
                        color = MaterialTheme.colorScheme.surface,
                        shape = RoundedCornerShape(14.dp),
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.7f)),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                Text(reg.displayLabel, style = MaterialTheme.typography.titleMedium)
                                StatusBadge(reg.status.uppercase(), BadgeTone.AMBER)
                            }
                            Text("User ID: ${reg.id}", style = MaterialTheme.typography.labelSmall)
                            Text("Community: ${reg.villageName ?: "—"} · ${reg.location ?: ""}", style = MaterialTheme.typography.bodySmall)
                            reg.contact?.let { Text("Contact: $it", style = MaterialTheme.typography.bodySmall) }
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Button(
                                    onClick = { onReview(reg.id, "approve", null) },
                                    modifier = Modifier.weight(1f),
                                ) { Text("Approve") }
                                OutlinedButton(
                                    onClick = { rejectTarget = reg },
                                    modifier = Modifier.weight(1f),
                                ) { Text("Reject") }
                            }
                        }
                    }
                }
            }
        }
    }

    rejectTarget?.let { target ->
        var reason by remember { mutableStateOf("") }
        AlertDialog(
            onDismissRequest = { rejectTarget = null },
            title = { Text("Reject ${target.id}?") },
            text = {
                OutlinedTextField(
                    value = reason,
                    onValueChange = { reason = it },
                    label = { Text("Reason * (required)") },
                    modifier = Modifier.fillMaxWidth(),
                )
            },
            confirmButton = {
                Button(
                    enabled = reason.isNotBlank(),
                    onClick = {
                        onReview(target.id, "reject", reason.trim())
                        rejectTarget = null
                    },
                ) { Text("Reject") }
            },
            dismissButton = { TextButton(onClick = { rejectTarget = null }) { Text("Cancel") } },
        )
    }
}

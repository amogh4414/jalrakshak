package com.jalrakshak.mobile.ui.community

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.*
import androidx.compose.material.icons.outlined.FactCheck
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.jalrakshak.mobile.ui.components.*

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PublicFindingsScreen(
    uiState: CommunityUiState,
    onRefresh: () -> Unit,
    onBack: () -> Unit,
) {
    LaunchedEffect(Unit) { onRefresh() }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Published Findings") },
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
            item {
                ScreeningDisclaimerBanner(
                    text = "Published findings summarize screening reviews for community awareness. Confirm drinking-water safety through certified laboratory testing."
                )
            }
            if (uiState.publishedFindings.isEmpty()) {
                item {
                    EmptyState(
                        icon = Icons.AutoMirrored.Outlined.FactCheck,
                        title = "No published findings yet",
                        description = "Administrator-reviewed screening summaries will appear here after an investigation job is completed and published.",
                    )
                }
            } else {
                items(uiState.publishedFindings, key = { it.id }) { item ->
                    Surface(
                        color = MaterialTheme.colorScheme.surface,
                        shape = RoundedCornerShape(14.dp),
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.secondary.copy(alpha = 0.4f)),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Column(
                            modifier = Modifier.padding(16.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp),
                        ) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                            ) {
                                Text("Ref #${item.id.take(10)}", style = MaterialTheme.typography.labelSmall)
                                StatusBadge("PUBLISHED", BadgeTone.TEAL)
                            }
                            Text(item.affectedArea.ifBlank { item.locationDetails }, style = MaterialTheme.typography.titleMedium)
                            Text(
                                text = item.effectivePublishedSummary ?: "Summary published by administrator.",
                                style = MaterialTheme.typography.bodyMedium,
                            )
                            item.formattedPublishedAt?.let {
                                Text("Published: $it", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }
                }
            }
        }
    }
}

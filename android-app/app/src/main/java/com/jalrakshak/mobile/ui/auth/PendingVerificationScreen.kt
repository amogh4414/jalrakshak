package com.jalrakshak.mobile.ui.auth

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.HourglassTop
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.jalrakshak.mobile.domain.model.UserProfile
import com.jalrakshak.mobile.ui.components.BadgeTone
import com.jalrakshak.mobile.ui.components.ScreeningDisclaimerBanner
import com.jalrakshak.mobile.ui.components.StatusBadge

@Composable
fun PendingVerificationScreen(
    user: UserProfile,
    isLoading: Boolean,
    onRefresh: () -> Unit,
    onLogout: () -> Unit,
) {
    Scaffold(containerColor = MaterialTheme.colorScheme.background) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(24.dp),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Surface(
                color = MaterialTheme.colorScheme.surface,
                shape = RoundedCornerShape(16.dp),
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(
                    modifier = Modifier.padding(24.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Icon(
                        imageVector = Icons.Outlined.HourglassTop,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.size(44.dp),
                    )
                    Text(
                        text = "Account ${user.status.replaceFirstChar { it.uppercase() }}",
                        style = MaterialTheme.typography.headlineSmall,
                    )
                    StatusBadge(
                        label = user.status.uppercase(),
                        tone = if (user.isPending) BadgeTone.AMBER else BadgeTone.CORAL,
                    )
                    Text(
                        text = if (user.isPending) {
                            "Your community reporter account (${user.id}) is awaiting administrator verification."
                        } else {
                            "This account (${user.id}) cannot access protected workflows while its status is ${user.status}."
                        },
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    if (!user.reviewReason.isNullOrBlank()) {
                        Text(
                            text = "Note: ${user.reviewReason}",
                            style = MaterialTheme.typography.bodySmall,
                        )
                    }
                    Spacer(Modifier.height(6.dp))
                    Button(
                        onClick = onRefresh,
                        enabled = !isLoading,
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Icon(Icons.Outlined.Refresh, contentDescription = null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(8.dp))
                        Text("Check Verification Status")
                    }
                    OutlinedButton(
                        onClick = onLogout,
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Text("Sign Out")
                    }
                }
            }
            Spacer(Modifier.height(16.dp))
            ScreeningDisclaimerBanner()
        }
    }
}

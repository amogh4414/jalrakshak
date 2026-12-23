package com.jalrakshak.mobile.ui.community

import android.Manifest
import android.annotation.SuppressLint
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.*
import androidx.compose.material.icons.outlined.MyLocation
import androidx.compose.material.icons.outlined.Send
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import com.google.android.gms.location.LocationServices
import com.jalrakshak.mobile.domain.model.COMPLAINT_CATEGORIES
import com.jalrakshak.mobile.domain.model.Complaint
import com.jalrakshak.mobile.domain.model.UserProfile
import com.jalrakshak.mobile.ui.components.ErrorBanner
import com.jalrakshak.mobile.ui.components.ScreeningDisclaimerBanner

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun ReportConcernScreen(
    user: UserProfile,
    uiState: CommunityUiState,
    onSubmit: (
        villageName: String,
        affectedArea: String,
        locationDetails: String,
        category: String,
        description: String,
        gpsCoordinates: String?,
        onSubmitted: (Complaint) -> Unit,
    ) -> Unit,
    onSubmittedNavigate: (Complaint) -> Unit,
    onBack: () -> Unit,
    onDismissError: () -> Unit,
) {
    val context = LocalContext.current
    var villageName by remember { mutableStateOf(user.villageName.orEmpty()) }
    var affectedArea by remember { mutableStateOf(user.location.orEmpty()) }
    var locationDetails by remember { mutableStateOf("") }
    var selectedCategory by remember { mutableStateOf(COMPLAINT_CATEGORIES.first()) }
    var description by remember { mutableStateOf("") }
    var gpsCoordinates by remember { mutableStateOf<String?>(null) }
    var locationNote by remember { mutableStateOf<String?>(null) }

    @SuppressLint("MissingPermission")
    fun fetchCurrentLocation() {
        val client = LocationServices.getFusedLocationProviderClient(context)
        client.lastLocation
            .addOnSuccessListener { loc ->
                if (loc != null) {
                    gpsCoordinates = "%.5f, %.5f".format(loc.latitude, loc.longitude)
                    locationNote = "Captured GPS coordinates (±${loc.accuracy.toInt()} m)."
                } else {
                    locationNote = "GPS location unavailable right now. You can continue with manual location."
                }
            }
            .addOnFailureListener {
                locationNote = "Could not retrieve GPS location. Please enter manual location details."
            }
    }

    val permissionLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestMultiplePermissions(),
    ) { grants ->
        val granted = grants[Manifest.permission.ACCESS_FINE_LOCATION] == true ||
            grants[Manifest.permission.ACCESS_COARSE_LOCATION] == true
        if (granted) {
            fetchCurrentLocation()
        } else {
            locationNote = "Location permission declined. Manual location is completely fine."
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Report a Water Concern") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = "Back")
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
                .padding(horizontal = 16.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            ScreeningDisclaimerBanner(
                text = "Your report requests review and possible field water screening. It is not an emergency hotline or water-safety certification."
            )

            if (!uiState.error.isNullOrBlank()) {
                ErrorBanner(message = uiState.error, onDismiss = onDismissError)
            }

            Surface(
                color = MaterialTheme.colorScheme.surface,
                shape = RoundedCornerShape(16.dp),
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.7f)),
            ) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    OutlinedTextField(
                        value = villageName,
                        onValueChange = { villageName = it },
                        label = { Text("Community / Village Name") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    OutlinedTextField(
                        value = affectedArea,
                        onValueChange = { affectedArea = it },
                        label = { Text("Locality / Ward *") },
                        placeholder = { Text("e.g. North ward") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    OutlinedTextField(
                        value = locationDetails,
                        onValueChange = { locationDetails = it },
                        label = { Text("Manual Location / Landmark *") },
                        placeholder = { Text("e.g. Community tap near the school") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )

                    // Optional GPS button with explicit permission request
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        OutlinedButton(
                            onClick = {
                                val hasFine = ContextCompat.checkSelfPermission(
                                    context, Manifest.permission.ACCESS_FINE_LOCATION
                                ) == PackageManager.PERMISSION_GRANTED
                                val hasCoarse = ContextCompat.checkSelfPermission(
                                    context, Manifest.permission.ACCESS_COARSE_LOCATION
                                ) == PackageManager.PERMISSION_GRANTED
                                if (hasFine || hasCoarse) {
                                    fetchCurrentLocation()
                                } else {
                                    permissionLauncher.launch(
                                        arrayOf(
                                            Manifest.permission.ACCESS_COARSE_LOCATION,
                                            Manifest.permission.ACCESS_FINE_LOCATION,
                                        )
                                    )
                                }
                            },
                        ) {
                            Icon(Icons.Outlined.MyLocation, contentDescription = null, modifier = Modifier.size(18.dp))
                            Spacer(Modifier.width(6.dp))
                            Text(if (gpsCoordinates != null) "Update GPS" else "Attach GPS (Optional)")
                        }
                        if (gpsCoordinates != null) {
                            Text(
                                text = gpsCoordinates!!,
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.secondary,
                            )
                        }
                    }
                    if (!locationNote.isNullOrBlank()) {
                        Text(
                            text = locationNote!!,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }

                    Text("Concern Category", style = MaterialTheme.typography.labelLarge)
                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        COMPLAINT_CATEGORIES.forEach { cat ->
                            FilterChip(
                                selected = selectedCategory == cat,
                                onClick = { selectedCategory = cat },
                                label = { Text(cat, style = MaterialTheme.typography.labelMedium) },
                            )
                        }
                    }

                    OutlinedTextField(
                        value = description,
                        onValueChange = { description = it },
                        label = { Text("Describe the concern *") },
                        placeholder = { Text("Describe appearance, odor, timing, or affected households…") },
                        minLines = 3,
                        maxLines = 6,
                        modifier = Modifier.fillMaxWidth(),
                    )

                    Button(
                        onClick = {
                            onSubmit(
                                villageName,
                                affectedArea,
                                locationDetails,
                                selectedCategory,
                                description,
                                gpsCoordinates,
                                onSubmittedNavigate,
                            )
                        },
                        enabled = !uiState.isSubmitting,
                        modifier = Modifier.fillMaxWidth().height(52.dp),
                        shape = RoundedCornerShape(12.dp),
                    ) {
                        if (uiState.isSubmitting) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(20.dp),
                                strokeWidth = 2.dp,
                                color = MaterialTheme.colorScheme.onPrimary,
                            )
                            Spacer(Modifier.width(8.dp))
                            Text("Submitting…")
                        } else {
                            Icon(Icons.AutoMirrored.Outlined.Send, contentDescription = null, modifier = Modifier.size(18.dp))
                            Spacer(Modifier.width(8.dp))
                            Text("Submit Water Concern")
                        }
                    }
                }
            }
        }
    }
}

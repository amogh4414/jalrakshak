package com.jalrakshak.mobile.ui.navigation

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.*
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.jalrakshak.mobile.AppContainer
import com.jalrakshak.mobile.domain.model.AuthSessionState
import com.jalrakshak.mobile.domain.model.UserProfile
import com.jalrakshak.mobile.domain.model.UserRole
import com.jalrakshak.mobile.ui.admin.*
import com.jalrakshak.mobile.ui.auth.*
import com.jalrakshak.mobile.ui.community.*
import com.jalrakshak.mobile.ui.components.LoadingState
import com.jalrakshak.mobile.ui.operator.*

@Composable
fun JalRakshakApp(container: AppContainer) {
    val authViewModel: AuthViewModel = viewModel { AuthViewModel(container.authRepository) }
    val sessionState by authViewModel.sessionState.collectAsStateWithLifecycle()
    val authUiState by authViewModel.uiState.collectAsStateWithLifecycle()
    val baseUrl by authViewModel.baseUrl.collectAsStateWithLifecycle()

    when (val state = sessionState) {
        is AuthSessionState.Restoring -> {
            Surface(modifier = Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
                Box(contentAlignment = Alignment.Center) {
                    LoadingState("Restoring secure session…")
                }
            }
        }
        is AuthSessionState.Unauthenticated,
        is AuthSessionState.SessionExpired -> {
            val expiredMsg = (state as? AuthSessionState.SessionExpired)?.message
            AuthNavGraph(
                baseUrl = baseUrl,
                uiState = authUiState,
                sessionExpiredMessage = expiredMsg,
                onLogin = authViewModel::login,
                onRegister = authViewModel::registerVillage,
                onUpdateBaseUrl = authViewModel::updateBaseUrl,
                onDismissError = authViewModel::clearError,
                onClearReg = authViewModel::clearRegistrationResult,
            )
        }
        is AuthSessionState.Authenticated -> {
            val user = state.user
            if (!user.isActive) {
                PendingVerificationScreen(
                    user = user,
                    isLoading = authUiState.isLoading,
                    onRefresh = authViewModel::refreshSession,
                    onLogout = authViewModel::logout,
                )
            } else {
                when (user.userRole) {
                    UserRole.VILLAGE -> CommunityNavGraph(container, user, authViewModel::logout)
                    UserRole.OPERATOR -> OperatorNavGraph(container, user, authViewModel::logout)
                    UserRole.ADMIN -> AdminNavGraph(container, user, authViewModel::logout)
                    UserRole.UNKNOWN -> PendingVerificationScreen(
                        user = user,
                        isLoading = authUiState.isLoading,
                        onRefresh = authViewModel::refreshSession,
                        onLogout = authViewModel::logout,
                    )
                }
            }
        }
    }
}

@Composable
private fun AuthNavGraph(
    baseUrl: String,
    uiState: AuthUiState,
    sessionExpiredMessage: String?,
    onLogin: (String, String) -> Unit,
    onRegister: (String, String, String, String, String, String) -> Unit,
    onUpdateBaseUrl: (String) -> Result<String>,
    onDismissError: () -> Unit,
    onClearReg: () -> Unit,
) {
    val navController = rememberNavController()
    NavHost(navController = navController, startDestination = Routes.LOGIN) {
        composable(Routes.LOGIN) {
            LoginScreen(
                baseUrl = baseUrl,
                uiState = uiState,
                sessionExpiredMessage = sessionExpiredMessage,
                onLogin = onLogin,
                onNavigateRegister = {
                    onClearReg()
                    navController.navigate(Routes.REGISTER)
                },
                onUpdateBaseUrl = onUpdateBaseUrl,
                onDismissError = onDismissError,
            )
        }
        composable(Routes.REGISTER) {
            RegisterScreen(
                uiState = uiState,
                onRegister = onRegister,
                onBack = {
                    onClearReg()
                    navController.popBackStack()
                },
                onDismissError = onDismissError,
            )
        }
    }
}

private data class BottomTab(val route: String, val label: String, val icon: ImageVector)

@Composable
private fun CommunityNavGraph(
    container: AppContainer,
    user: UserProfile,
    onLogout: () -> Unit,
) {
    val navController = rememberNavController()
    val vm: CommunityViewModel = viewModel { CommunityViewModel(container.communityRepository) }
    val uiState by vm.uiState.collectAsStateWithLifecycle()
    val tabs = listOf(
        BottomTab(Routes.COMMUNITY_HOME, "Reports", Icons.Outlined.Home),
        BottomTab(Routes.COMMUNITY_REPORT, "Report", Icons.Outlined.AddCircleOutline),
        BottomTab(Routes.COMMUNITY_FINDINGS, "Findings", Icons.AutoMirrored.Outlined.FactCheck),
    )
    val currentRoute = navController.currentBackStackEntryAsState().value?.destination?.route

    Scaffold(
        bottomBar = {
            if (tabs.any { it.route == currentRoute }) {
                NavigationBar {
                    tabs.forEach { tab ->
                        NavigationBarItem(
                            selected = currentRoute == tab.route,
                            onClick = {
                                navController.navigate(tab.route) {
                                    popUpTo(Routes.COMMUNITY_HOME) { saveState = true }
                                    launchSingleTop = true
                                    restoreState = true
                                }
                            },
                            icon = { Icon(tab.icon, contentDescription = tab.label) },
                            label = { Text(tab.label) },
                        )
                    }
                }
            }
        },
    ) { padding ->
        NavHost(
            navController = navController,
            startDestination = Routes.COMMUNITY_HOME,
            modifier = Modifier.padding(padding),
        ) {
            composable(Routes.COMMUNITY_HOME) {
                CommunityHomeScreen(
                    user = user,
                    uiState = uiState,
                    onRefresh = vm::loadComplaints,
                    onReportConcern = { navController.navigate(Routes.COMMUNITY_REPORT) },
                    onOpenComplaint = { c -> navController.navigate(Routes.complaintDetail(c.id)) },
                    onOpenFindings = { navController.navigate(Routes.COMMUNITY_FINDINGS) },
                    onLogout = onLogout,
                )
            }
            composable(Routes.COMMUNITY_REPORT) {
                ReportConcernScreen(
                    user = user,
                    uiState = uiState,
                    onSubmit = vm::submitComplaint,
                    onSubmittedNavigate = { created ->
                        navController.navigate(Routes.complaintDetail(created.id)) {
                            popUpTo(Routes.COMMUNITY_HOME)
                        }
                    },
                    onBack = { navController.popBackStack() },
                    onDismissError = vm::clearError,
                )
            }
            composable(Routes.COMMUNITY_FINDINGS) {
                PublicFindingsScreen(
                    uiState = uiState,
                    onRefresh = vm::loadComplaints,
                    onBack = { navController.popBackStack() },
                )
            }
            composable(
                route = Routes.COMMUNITY_COMPLAINT_DETAIL,
                arguments = listOf(navArgument("id") { type = NavType.StringType }),
            ) { entry ->
                val id = entry.arguments?.getString("id").orEmpty()
                ComplaintDetailScreen(
                    complaintId = id,
                    uiState = uiState,
                    onLoad = vm::loadComplaintDetail,
                    onBack = { navController.popBackStack() },
                )
            }
        }
    }
}

@Composable
private fun OperatorNavGraph(
    container: AppContainer,
    user: UserProfile,
    onLogout: () -> Unit,
) {
    val navController = rememberNavController()
    val vm: OperatorViewModel = viewModel {
        OperatorViewModel(container.operatorRepository, container.authRepository)
    }
    val uiState by vm.uiState.collectAsStateWithLifecycle()
    val tabs = listOf(
        BottomTab(Routes.OPERATOR_HOME, "Jobs", Icons.Outlined.WorkOutline),
        BottomTab(Routes.OPERATOR_MEASURE, "Measure", Icons.Outlined.Science),
        BottomTab(Routes.OPERATOR_RESULTS, "Results", Icons.Outlined.Analytics),
        BottomTab(Routes.OPERATOR_ANALYST, "Analyst", Icons.Outlined.AutoAwesome),
        BottomTab(Routes.OPERATOR_REQUESTS, "Requests", Icons.Outlined.AssignmentLate),
    )
    val currentRoute = navController.currentBackStackEntryAsState().value?.destination?.route

    Scaffold(
        bottomBar = {
            NavigationBar {
                tabs.forEach { tab ->
                    NavigationBarItem(
                        selected = currentRoute == tab.route,
                        onClick = {
                            navController.navigate(tab.route) {
                                popUpTo(Routes.OPERATOR_HOME) { saveState = true }
                                launchSingleTop = true
                                restoreState = true
                            }
                        },
                        icon = { Icon(tab.icon, contentDescription = tab.label) },
                        label = { Text(tab.label) },
                    )
                }
            }
        },
    ) { padding ->
        NavHost(
            navController = navController,
            startDestination = Routes.OPERATOR_HOME,
            modifier = Modifier.padding(padding),
        ) {
            composable(Routes.OPERATOR_HOME) {
                OperatorHomeScreen(
                    user = user,
                    uiState = uiState,
                    onRefresh = vm::loadDashboard,
                    onSelectJob = vm::selectJob,
                    onOpenMeasurements = { navController.navigate(Routes.OPERATOR_MEASURE) },
                    onOpenResults = { navController.navigate(Routes.OPERATOR_RESULTS) },
                    onOpenAnalyst = { navController.navigate(Routes.OPERATOR_ANALYST) },
                    onOpenRequests = { navController.navigate(Routes.OPERATOR_REQUESTS) },
                    onLogout = onLogout,
                )
            }
            composable(Routes.OPERATOR_MEASURE) {
                WaterMeasurementScreen(
                    uiState = uiState,
                    onScreenSample = vm::screenSample,
                    onUploadCsv = vm::uploadCsv,
                    onOpenCsvRow = { row ->
                        vm.openCsvRow(row) { navController.navigate(Routes.OPERATOR_RESULTS) }
                    },
                    onNavigateResults = { navController.navigate(Routes.OPERATOR_RESULTS) },
                    onClearMessages = vm::clearMessages,
                )
            }
            composable(Routes.OPERATOR_RESULTS) {
                ScreeningResultsScreen(
                    uiState = uiState,
                    onOpenAnalyst = { navController.navigate(Routes.OPERATOR_ANALYST) },
                    onOpenMeasurements = { navController.navigate(Routes.OPERATOR_MEASURE) },
                    onSelectSavedSample = { entry -> vm.openSavedSample(entry) {} },
                )
            }
            composable(Routes.OPERATOR_ANALYST) {
                AnalystScreen(
                    uiState = uiState,
                    onAsk = vm::askAnalyst,
                    onClearMessages = vm::clearMessages,
                )
            }
            composable(Routes.OPERATOR_REQUESTS) {
                OperatorRequestsScreen(
                    uiState = uiState,
                    onRefresh = vm::loadRequests,
                    onCreateRequest = vm::createRequest,
                    onClearMessages = vm::clearMessages,
                )
            }
        }
    }
}

@Composable
private fun AdminNavGraph(
    container: AppContainer,
    user: UserProfile,
    onLogout: () -> Unit,
) {
    val navController = rememberNavController()
    val vm: AdminViewModel = viewModel { AdminViewModel(container.adminRepository) }
    val uiState by vm.uiState.collectAsStateWithLifecycle()

    NavHost(navController = navController, startDestination = Routes.ADMIN_OVERVIEW) {
        composable(Routes.ADMIN_OVERVIEW) {
            AdminOverviewScreen(
                user = user,
                uiState = uiState,
                onRefresh = vm::loadAll,
                onOpenRegistrations = { navController.navigate(Routes.ADMIN_REGISTRATIONS) },
                onOpenComplaints = { navController.navigate(Routes.ADMIN_COMPLAINTS) },
                onOpenJobs = { navController.navigate(Routes.ADMIN_JOBS) },
                onOpenRequests = { navController.navigate(Routes.ADMIN_REQUESTS) },
                onLogout = onLogout,
            )
        }
        composable(Routes.ADMIN_REGISTRATIONS) {
            AdminRegistrationsScreen(
                uiState = uiState,
                onReview = vm::reviewRegistration,
                onRefresh = vm::loadAll,
                onBack = { navController.popBackStack() },
            )
        }
        composable(Routes.ADMIN_COMPLAINTS) {
            AdminComplaintsScreen(
                uiState = uiState,
                onReview = vm::reviewComplaint,
                onCreateJob = vm::createJobFromComplaint,
                onRefresh = vm::loadAll,
                onBack = { navController.popBackStack() },
            )
        }
        composable(Routes.ADMIN_JOBS) {
            AdminJobsScreen(
                uiState = uiState,
                onCreateJob = vm::createJob,
                onAssignOperator = vm::assignOperator,
                onPublishSummary = vm::publishSummary,
                onBack = { navController.popBackStack() },
            )
        }
        composable(Routes.ADMIN_REQUESTS) {
            AdminRequestsScreen(
                uiState = uiState,
                onRespond = vm::respondRequest,
                onBack = { navController.popBackStack() },
            )
        }
    }
}

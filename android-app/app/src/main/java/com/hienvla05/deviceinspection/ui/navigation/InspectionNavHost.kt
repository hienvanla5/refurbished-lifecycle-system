package com.hienvla05.deviceinspection.ui.navigation

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.ui.auth.AuthViewModel
import com.hienvla05.deviceinspection.ui.auth.LoginScreen
import com.hienvla05.deviceinspection.ui.home.TechnicianHomeScreen
import com.hienvla05.deviceinspection.ui.queue.InspectionQueueViewModel
import com.hienvla05.deviceinspection.ui.scanner.ImeiScannerScreen
import com.hienvla05.deviceinspection.ui.scanner.ImeiScannerViewModel
import com.hienvla05.deviceinspection.ui.session.InspectionSessionScreen
import com.hienvla05.deviceinspection.ui.session.InspectionSessionViewModel

@Composable
fun InspectionNavHost(
    authViewModel: AuthViewModel,
    deviceRepository: DeviceRepository,
) {
    val uiState by authViewModel.uiState.collectAsState()
    val navController = rememberNavController()
    val queueViewModel: InspectionQueueViewModel = viewModel(
        factory = InspectionQueueViewModel.Factory(deviceRepository),
    )
    val queueUiState by queueViewModel.uiState.collectAsState()

    if (uiState.isBootstrapping) {
        Surface(
            modifier = Modifier.fillMaxSize(),
            color = MaterialTheme.colorScheme.background,
        ) {
            Box(contentAlignment = Alignment.Center) {
                CircularProgressIndicator()
            }
        }
        return
    }

    val isAuthenticated = uiState.authenticatedUser != null

    LaunchedEffect(isAuthenticated) {
        val currentRoute = navController.currentBackStackEntry?.destination?.route
        if (isAuthenticated) {
            queueViewModel.ensureLoaded()
            if (currentRoute == null || currentRoute == AppRoutes.LOGIN) {
                navController.navigate(AppRoutes.TECHNICIAN_HOME) {
                    popUpTo(0) { inclusive = true }
                }
            }
        } else {
            queueViewModel.resetForLogout()
            if (currentRoute != AppRoutes.LOGIN) {
                navController.navigate(AppRoutes.LOGIN) {
                    popUpTo(0) { inclusive = true }
                }
            }
        }
    }

    LaunchedEffect(queueUiState.startedSession) {
        val started = queueUiState.startedSession ?: return@LaunchedEffect
        queueViewModel.consumeStartedSession()
        navController.navigate(
            AppRoutes.inspectionSession(deviceId = started.deviceId, lockedNow = true),
        )
    }

    NavHost(
        navController = navController,
        startDestination = if (isAuthenticated) AppRoutes.TECHNICIAN_HOME else AppRoutes.LOGIN,
    ) {
        composable(AppRoutes.LOGIN) {
            LoginScreen(
                uiState = uiState,
                onUsernameChange = authViewModel::onUsernameChange,
                onPasswordChange = authViewModel::onPasswordChange,
                onSaveApiBaseUrl = authViewModel::onApiBaseUrlSave,
                onTestConnection = authViewModel::testServerConnection,
                onSubmitLogin = authViewModel::submitLogin,
                onSnackbarShown = authViewModel::consumeSnackbar,
            )
        }

        composable(AppRoutes.TECHNICIAN_HOME) {
            TechnicianHomeScreen(
                uiState = uiState,
                queueUiState = queueUiState,
                onRefreshHealth = authViewModel::refreshHealth,
                onLogout = authViewModel::logout,
                onSnackbarShown = authViewModel::consumeSnackbar,
                onSelectQueueSegment = queueViewModel::selectSegment,
                onQueueSearchChange = queueViewModel::onSearchQueryChange,
                onQueueSubmitSearch = queueViewModel::submitSearch,
                onQueueClearSearch = queueViewModel::clearSearch,
                onQueueRefresh = queueViewModel::refresh,
                onQueueLoadMore = queueViewModel::loadNextPage,
                onStartInspection = queueViewModel::startInspection,
                onOpenInspectingDevice = { device ->
                    navController.navigate(
                        AppRoutes.inspectionSession(deviceId = device.deviceId, lockedNow = false),
                    )
                },
                onOpenScanner = {
                    navController.navigate(AppRoutes.IMEI_SCANNER)
                },
                onQueueSnackbarShown = queueViewModel::consumeSnackbar,
            )
        }

        composable(AppRoutes.IMEI_SCANNER) {
            val scannerViewModel: ImeiScannerViewModel = viewModel(
                factory = ImeiScannerViewModel.Factory(deviceRepository),
            )
            val scannerUiState by scannerViewModel.uiState.collectAsState()

            LaunchedEffect(scannerUiState.startedSession) {
                val started = scannerUiState.startedSession ?: return@LaunchedEffect
                scannerViewModel.consumeStartedSession()
                queueViewModel.notifyExternalSessionStarted(started.deviceId)
                navController.navigate(
                    AppRoutes.inspectionSession(deviceId = started.deviceId, lockedNow = true),
                ) {
                    popUpTo(AppRoutes.IMEI_SCANNER) { inclusive = true }
                }
            }

            ImeiScannerScreen(
                uiState = scannerUiState,
                knownQueueCodes = queueUiState.knownQueueCodes,
                onNavigateBack = { navController.popBackStack() },
                onSelectMode = scannerViewModel::selectMode,
                onToggleTorch = scannerViewModel::toggleTorch,
                onCandidatesDetected = scannerViewModel::onCandidatesDetected,
                onSelectCandidate = scannerViewModel::selectCandidate,
                onResumeScanning = scannerViewModel::resumeScanning,
                onStartInspection = scannerViewModel::startInspectionForMatchedDevice,
                onOpenInspectingDevice = { device ->
                    navController.navigate(
                        AppRoutes.inspectionSession(deviceId = device.deviceId, lockedNow = false),
                    ) {
                        popUpTo(AppRoutes.IMEI_SCANNER) { inclusive = true }
                    }
                },
                onSearchInQueue = { code ->
                    queueViewModel.applySearchAndRefresh(code)
                    navController.popBackStack()
                },
                onOpenManualDialog = scannerViewModel::openManualDialog,
                onDismissManualDialog = scannerViewModel::dismissManualDialog,
                onManualInputChange = scannerViewModel::onManualInputChange,
                onSubmitManualLookup = scannerViewModel::submitManualLookup,
                onRetryLookup = scannerViewModel::retryLookup,
            )
        }

        composable(
            route = AppRoutes.INSPECTION_SESSION,
            arguments = listOf(
                navArgument(AppRoutes.ARG_DEVICE_ID) { type = NavType.StringType },
                navArgument(AppRoutes.ARG_LOCKED_NOW) {
                    type = NavType.BoolType
                    defaultValue = false
                },
            ),
        ) { backStackEntry ->
            val deviceId = backStackEntry.arguments?.getString(AppRoutes.ARG_DEVICE_ID).orEmpty()
            val lockedNow = backStackEntry.arguments?.getBoolean(AppRoutes.ARG_LOCKED_NOW) ?: false
            val sessionViewModel: InspectionSessionViewModel = viewModel(
                key = "inspection-session-$deviceId",
                factory = InspectionSessionViewModel.Factory(
                    deviceId = deviceId,
                    justLockedNow = lockedNow,
                    deviceRepository = deviceRepository,
                ),
            )
            val sessionUiState by sessionViewModel.uiState.collectAsState()

            InspectionSessionScreen(
                uiState = sessionUiState,
                onNavigateBack = {
                    queueViewModel.refresh()
                    navController.popBackStack()
                },
                onRetry = sessionViewModel::loadDetail,
            )
        }
    }
}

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
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavHostController
import androidx.navigation.NavOptionsBuilder
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.hienvla05.deviceinspection.data.local.db.InMemoryInspectionDraftStore
import com.hienvla05.deviceinspection.data.local.db.InspectionDraftStore
import com.hienvla05.deviceinspection.data.repository.AiAssistantRepository
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.data.repository.InspectionRepository
import com.hienvla05.deviceinspection.data.repository.WarrantyRepository
import com.hienvla05.deviceinspection.data.sync.InspectionSyncScheduler
import com.hienvla05.deviceinspection.data.sync.NoOpInspectionSyncScheduler
import com.hienvla05.deviceinspection.data.sync.OfflineInspectionSyncEngine
import com.hienvla05.deviceinspection.ui.ai.AiAssistantScreen
import com.hienvla05.deviceinspection.ui.ai.AiAssistantViewModel
import com.hienvla05.deviceinspection.ui.auth.AuthViewModel
import com.hienvla05.deviceinspection.ui.auth.LoginScreen
import com.hienvla05.deviceinspection.ui.checklist.InspectionChecklistScreen
import com.hienvla05.deviceinspection.ui.checklist.InspectionChecklistViewModel
import com.hienvla05.deviceinspection.ui.common.DeviceUiFormatters
import com.hienvla05.deviceinspection.ui.home.TechnicianHomeScreen
import com.hienvla05.deviceinspection.ui.queue.InspectionQueueViewModel
import com.hienvla05.deviceinspection.ui.refurbish.RefurbishDetailScreen
import com.hienvla05.deviceinspection.ui.refurbish.RefurbishViewModel
import com.hienvla05.deviceinspection.ui.scanner.ImeiScannerScreen
import com.hienvla05.deviceinspection.ui.scanner.ImeiScannerViewModel
import com.hienvla05.deviceinspection.ui.session.InspectionSessionScreen
import com.hienvla05.deviceinspection.ui.session.InspectionSessionViewModel
import com.hienvla05.deviceinspection.ui.warranty.WarrantyTicketDetailScreen
import com.hienvla05.deviceinspection.ui.warranty.WarrantyViewModel

private fun NavHostController.navigateIfResumed(
    route: String,
    builder: NavOptionsBuilder.() -> Unit = {},
) {
    val currentState = currentBackStackEntry?.lifecycle?.currentState
    if (currentState != null && currentState != Lifecycle.State.RESUMED) {
        return
    }
    navigate(route) {
        launchSingleTop = true
        builder()
    }
}

@Composable
fun InspectionNavHost(
    authViewModel: AuthViewModel,
    deviceRepository: DeviceRepository,
    inspectionRepository: InspectionRepository,
    warrantyRepository: WarrantyRepository,
    aiAssistantRepository: AiAssistantRepository,
    draftStore: InspectionDraftStore = InMemoryInspectionDraftStore(),
    syncScheduler: InspectionSyncScheduler = NoOpInspectionSyncScheduler,
    offlineSyncEngine: OfflineInspectionSyncEngine? = null,
) {
    val uiState by authViewModel.uiState.collectAsState()
    val navController = rememberNavController()
    val queueViewModel: InspectionQueueViewModel = viewModel(
        factory = InspectionQueueViewModel.Factory(
            deviceRepository = deviceRepository,
            draftStore = draftStore,
            syncScheduler = syncScheduler,
            offlineSyncEngine = offlineSyncEngine,
        ),
    )
    val refurbishViewModel: RefurbishViewModel = viewModel(
        factory = RefurbishViewModel.Factory(
            deviceRepository = deviceRepository,
            inspectionRepository = inspectionRepository,
        ),
    )
    val warrantyViewModel: WarrantyViewModel = viewModel(
        factory = WarrantyViewModel.Factory(
            warrantyRepository = warrantyRepository,
        ),
    )

    val queueUiState by queueViewModel.uiState.collectAsState()
    val refurbishUiState by refurbishViewModel.uiState.collectAsState()
    val warrantyUiState by warrantyViewModel.uiState.collectAsState()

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
            refurbishViewModel.ensureLoaded()
            warrantyViewModel.ensureLoaded()
            if (currentRoute == null || currentRoute == AppRoutes.LOGIN) {
                navController.navigate(AppRoutes.TECHNICIAN_HOME) {
                    popUpTo(0) { inclusive = true }
                }
            }
        } else {
            queueViewModel.resetForLogout()
            refurbishViewModel.resetForLogout()
            warrantyViewModel.resetForLogout()
            inspectionRepository.clearCatalogCache()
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
                onAutoDiscoverServer = authViewModel::autoDiscoverServer,
            )
        }

        composable(AppRoutes.TECHNICIAN_HOME) {
            TechnicianHomeScreen(
                uiState = uiState,
                queueUiState = queueUiState,
                refurbishUiState = refurbishUiState,
                warrantyUiState = warrantyUiState,
                onRefreshHealth = authViewModel::refreshHealth,
                onLogout = authViewModel::logout,
                onSnackbarShown = authViewModel::consumeSnackbar,
                onTabSelected = { tabIndex ->
                    when (tabIndex) {
                        0 -> queueViewModel.ensureLoaded()
                        1 -> refurbishViewModel.ensureLoaded()
                        else -> warrantyViewModel.ensureLoaded()
                    }
                },
                onSelectQueueSegment = queueViewModel::selectSegment,
                onQueueSearchChange = queueViewModel::onSearchQueryChange,
                onQueueSubmitSearch = queueViewModel::submitSearch,
                onQueueClearSearch = queueViewModel::clearSearch,
                onQueueRefresh = queueViewModel::refresh,
                onQueueLoadMore = queueViewModel::loadNextPage,
                onStartInspection = queueViewModel::startInspection,
                onOpenInspectingDevice = { device ->
                    navController.navigateIfResumed(
                        AppRoutes.inspectionSession(deviceId = device.deviceId, lockedNow = false),
                    )
                },
                onOpenOfflineDraft = { draftDeviceId ->
                    navController.navigateIfResumed(AppRoutes.inspectionChecklist(draftDeviceId))
                },
                onSyncPendingDrafts = queueViewModel::syncPendingDraftsNow,
                onOpenScanner = {
                    navController.navigateIfResumed(AppRoutes.IMEI_SCANNER)
                },
                onQueueSnackbarShown = queueViewModel::consumeSnackbar,
                onRefurbishSearchChange = refurbishViewModel::onSearchQueryChange,
                onRefurbishSubmitSearch = refurbishViewModel::submitSearch,
                onRefurbishClearSearch = refurbishViewModel::clearSearch,
                onRefurbishRefresh = refurbishViewModel::refresh,
                onRefurbishLoadMore = refurbishViewModel::loadNextPage,
                onOpenRefurbishDevice = { device ->
                    refurbishViewModel.openDeviceSheet(device)
                    navController.navigateIfResumed(AppRoutes.refurbishDetail(device.deviceId))
                },
                onDismissRefurbishSheet = refurbishViewModel::dismissDeviceSheet,
                onRetryRefurbishDetail = refurbishViewModel::retryLoadActiveDetail,
                onToggleRefurbishReplacement = refurbishViewModel::toggleReplacementSelection,
                onRefurbishNoteChange = refurbishViewModel::onCompletionNoteChange,
                onRequestConfirmRefurbish = refurbishViewModel::requestConfirmComplete,
                onDismissRefurbishConfirmDialog = refurbishViewModel::dismissConfirmCompleteDialog,
                onConfirmRefurbishComplete = refurbishViewModel::submitCompleteRefurbish,
                onRefurbishSnackbarShown = refurbishViewModel::consumeSnackbar,
                onSelectWarrantyFilter = warrantyViewModel::selectFilter,
                onWarrantySearchChange = warrantyViewModel::onSearchQueryChange,
                onWarrantySubmitSearch = warrantyViewModel::submitSearch,
                onWarrantyClearSearch = warrantyViewModel::clearSearch,
                onWarrantyRefresh = warrantyViewModel::refresh,
                onWarrantyLoadMore = warrantyViewModel::loadNextPage,
                onOpenWarrantyTicket = { ticket ->
                    warrantyViewModel.openTicketSheet(ticket)
                    navController.navigateIfResumed(AppRoutes.warrantyDetail(ticket.ticketId))
                },
                onDismissWarrantySheet = warrantyViewModel::dismissTicketSheet,
                onSelectWarrantyTargetStatus = warrantyViewModel::selectTargetStatus,
                onWarrantyResolutionNoteChange = warrantyViewModel::onResolutionNoteChange,
                onRequestSubmitWarrantyStatus = warrantyViewModel::requestSubmitStatusUpdate,
                onDismissWarrantyCloseDialog = warrantyViewModel::dismissCloseConfirmDialog,
                onConfirmCloseWarrantyTicket = warrantyViewModel::confirmCloseTicket,
                onWarrantySnackbarShown = warrantyViewModel::consumeSnackbar,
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
                onOpenQrLabel = scannerViewModel::openQrLabel,
                onRetryQrLabel = scannerViewModel::retryQrLabel,
                onDismissQrLabel = scannerViewModel::dismissQrLabelSheet,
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
                onOpenChecklist = { targetDeviceId ->
                    navController.navigateIfResumed(AppRoutes.inspectionChecklist(targetDeviceId))
                },
                onRetry = { sessionViewModel.loadDetail(isRefresh = false) },
                onRefresh = sessionViewModel::refresh,
                onJustLockedNoticeConsumed = sessionViewModel::consumeJustLockedNotice,
            )
        }

        composable(
            route = AppRoutes.INSPECTION_CHECKLIST,
            arguments = listOf(
                navArgument(AppRoutes.ARG_DEVICE_ID) { type = NavType.StringType },
            ),
        ) { backStackEntry ->
            val deviceId = backStackEntry.arguments?.getString(AppRoutes.ARG_DEVICE_ID).orEmpty()
            val checklistViewModel: InspectionChecklistViewModel = viewModel(
                key = "inspection-checklist-$deviceId",
                factory = InspectionChecklistViewModel.Factory(
                    deviceId = deviceId,
                    deviceRepository = deviceRepository,
                    inspectionRepository = inspectionRepository,
                    draftStore = draftStore,
                    syncScheduler = syncScheduler,
                ),
            )
            val checklistUiState by checklistViewModel.uiState.collectAsState()

            InspectionChecklistScreen(
                uiState = checklistUiState,
                onNavigateBack = { navController.popBackStack() },
                onFinishToQueue = {
                    queueViewModel.refresh()
                    navController.popBackStack(AppRoutes.TECHNICIAN_HOME, inclusive = false)
                },
                onRetryLoad = { checklistViewModel.loadInitialData(forceRefresh = true) },
                onSelectFilter = checklistViewModel::selectFilter,
                onSelectResultStatus = checklistViewModel::selectResultStatus,
                onUpdateDeductedPoints = checklistViewModel::updateDeductedPoints,
                onUpdateNote = checklistViewModel::updateNote,
                onOpenPartPicker = checklistViewModel::openPartPicker,
                onDismissPartPicker = checklistViewModel::dismissPartPicker,
                onPartSearchChange = checklistViewModel::onPartSearchChange,
                onPartCategorySelect = checklistViewModel::onPartCategorySelect,
                onTogglePartInStockOnly = checklistViewModel::onTogglePartInStockOnly,
                onSelectSuggestedPart = checklistViewModel::selectSuggestedPart,
                onClearSuggestedPart = checklistViewModel::clearSuggestedPart,
                onRetryLoadParts = { checklistViewModel.loadCompatibleParts(forceRefresh = true) },
                onAttachDefectPhoto = checklistViewModel::attachAndUploadDefectPhoto,
                onRetryPhotoUpload = checklistViewModel::retryPhotoUpload,
                onRemoveDefectPhoto = checklistViewModel::removeDefectPhoto,
                onOpenFillRemainingPassDialog = checklistViewModel::openFillRemainingPassDialog,
                onDismissFillRemainingPassDialog = checklistViewModel::dismissFillRemainingPassDialog,
                onConfirmFillRemainingAsPass = checklistViewModel::confirmFillRemainingAsPass,
                onRequestSubmit = checklistViewModel::requestSubmitInspection,
                onDismissConfirmSubmitDialog = checklistViewModel::dismissConfirmSubmitDialog,
                onConfirmSubmit = checklistViewModel::confirmSubmitInspection,
                onScrollHandled = checklistViewModel::consumeScrollRequest,
                onSnackbarShown = checklistViewModel::consumeSnackbar,
                onTransientMessage = checklistViewModel::showTransientMessage,
                onOpenAiAssistant = { focusCriteriaId ->
                    navController.navigateIfResumed(
                        AppRoutes.aiAssistant(
                            deviceId = deviceId,
                            focusCriteriaId = focusCriteriaId,
                        ),
                    )
                },
            )
        }

        composable(
            route = AppRoutes.AI_ASSISTANT,
            arguments = listOf(
                navArgument(AppRoutes.ARG_DEVICE_ID) { type = NavType.StringType },
                navArgument(AppRoutes.ARG_FOCUS_CRITERIA_ID) {
                    type = NavType.StringType
                    defaultValue = ""
                },
            ),
        ) { backStackEntry ->
            val deviceId = backStackEntry.arguments?.getString(AppRoutes.ARG_DEVICE_ID).orEmpty()
            val focusCriteriaId = backStackEntry.arguments
                ?.getString(AppRoutes.ARG_FOCUS_CRITERIA_ID)
                ?.trim()
                ?.ifEmpty { null }

            val checklistOwner = remember(backStackEntry) {
                runCatching { navController.getBackStackEntry(AppRoutes.INSPECTION_CHECKLIST) }
                    .getOrElse { backStackEntry }
            }
            val checklistViewModel: InspectionChecklistViewModel = viewModel(
                viewModelStoreOwner = checklistOwner,
                key = "inspection-checklist-$deviceId",
                factory = InspectionChecklistViewModel.Factory(
                    deviceId = deviceId,
                    deviceRepository = deviceRepository,
                    inspectionRepository = inspectionRepository,
                    draftStore = draftStore,
                    syncScheduler = syncScheduler,
                ),
            )
            val aiViewModel: AiAssistantViewModel = viewModel(
                viewModelStoreOwner = checklistOwner,
                key = "ai-assistant-$deviceId",
                factory = AiAssistantViewModel.Factory(
                    deviceId = deviceId,
                    aiAssistantRepository = aiAssistantRepository,
                    initialFocusCriteriaId = focusCriteriaId,
                ),
            )

            val checklistUiState by checklistViewModel.uiState.collectAsState()
            val aiUiState by aiViewModel.uiState.collectAsState()

            val modelHeadline = remember(checklistUiState.device) {
                val model = checklistUiState.device?.deviceModel
                if (model != null) {
                    DeviceUiFormatters.formatModelHeadline(
                        brand = model.brand,
                        modelName = model.modelName,
                        storageCapacity = model.storageCapacity,
                    )
                } else {
                    ""
                }
            }
            LaunchedEffect(modelHeadline, checklistUiState.device?.receiptCode, focusCriteriaId) {
                aiViewModel.syncChecklistContext(
                    modelHeadline = modelHeadline,
                    receiptCode = checklistUiState.device?.receiptCode.orEmpty(),
                    focusCriteriaId = focusCriteriaId,
                    applyFocusChange = true,
                )
            }

            AiAssistantScreen(
                uiState = aiUiState,
                checklistItems = checklistUiState.items,
                onNavigateBack = { navController.popBackStack() },
                onInputTextChange = aiViewModel::onInputTextChange,
                onSendCurrentInput = { aiViewModel.sendCurrentInput(checklistUiState.items) },
                onSendQuickPrompt = { prompt ->
                    aiViewModel.sendQuickPrompt(prompt, checklistUiState.items)
                },
                onRetryErrorEntry = { entry ->
                    aiViewModel.retryErrorEntry(entry, checklistUiState.items)
                },
                onClearFocusCriteria = aiViewModel::clearFocusCriteria,
                onClearConversation = aiViewModel::clearConversation,
                onAttachSuggestedPart = { criteriaId, part ->
                    checklistViewModel.applyAiSuggestedPart(criteriaId = criteriaId, aiPart = part)
                    navController.popBackStack()
                },
                onRequestPickTargetCriterion = aiViewModel::requestSelectTargetCriterion,
                onDismissTargetCriterionPicker = aiViewModel::dismissTargetCriterionPicker,
                onSnackbarShown = aiViewModel::consumeSnackbar,
            )
        }

        composable(
            route = AppRoutes.REFURBISH_DETAIL,
            arguments = listOf(
                navArgument(AppRoutes.ARG_DEVICE_ID) { type = NavType.StringType },
            ),
        ) { backStackEntry ->
            val deviceId = backStackEntry.arguments?.getString(AppRoutes.ARG_DEVICE_ID).orEmpty()
            LaunchedEffect(deviceId) {
                if (deviceId.isNotBlank()) {
                    refurbishViewModel.openDeviceById(deviceId)
                }
            }

            RefurbishDetailScreen(
                uiState = refurbishUiState,
                onNavigateBack = {
                    refurbishViewModel.dismissDeviceSheet()
                    navController.popBackStack()
                },
                onRetry = refurbishViewModel::retryLoadActiveDetail,
                onToggleReplacement = refurbishViewModel::toggleReplacementSelection,
                onCompletionNoteChange = refurbishViewModel::onCompletionNoteChange,
                onRequestConfirmComplete = refurbishViewModel::requestConfirmComplete,
                onDismissConfirmDialog = refurbishViewModel::dismissConfirmCompleteDialog,
                onConfirmComplete = refurbishViewModel::submitCompleteRefurbish,
                onSnackbarShown = refurbishViewModel::consumeSnackbar,
            )
        }

        composable(
            route = AppRoutes.WARRANTY_DETAIL,
            arguments = listOf(
                navArgument(AppRoutes.ARG_TICKET_ID) { type = NavType.StringType },
            ),
        ) { backStackEntry ->
            val ticketId = backStackEntry.arguments?.getString(AppRoutes.ARG_TICKET_ID).orEmpty()
            LaunchedEffect(ticketId) {
                if (ticketId.isNotBlank()) {
                    warrantyViewModel.openTicketById(ticketId)
                }
            }

            WarrantyTicketDetailScreen(
                uiState = warrantyUiState,
                currentUserId = uiState.authenticatedUser?.userId,
                onNavigateBack = {
                    warrantyViewModel.dismissTicketSheet()
                    navController.popBackStack()
                },
                onSelectTargetStatus = warrantyViewModel::selectTargetStatus,
                onResolutionNoteChange = warrantyViewModel::onResolutionNoteChange,
                onRequestSubmitStatus = warrantyViewModel::requestSubmitStatusUpdate,
                onDismissCloseDialog = warrantyViewModel::dismissCloseConfirmDialog,
                onConfirmCloseTicket = warrantyViewModel::confirmCloseTicket,
                onSnackbarShown = warrantyViewModel::consumeSnackbar,
            )
        }
    }
}

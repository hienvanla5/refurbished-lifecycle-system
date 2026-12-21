package com.hienvla05.deviceinspection.ui.checklist

import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.Build
import androidx.compose.material.icons.outlined.CameraAlt
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.CheckCircleOutline
import androidx.compose.material.icons.outlined.CloudDone
import androidx.compose.material.icons.outlined.CloudOff
import androidx.compose.material.icons.outlined.CloudUpload
import androidx.compose.material.icons.outlined.DeleteOutline
import androidx.compose.material.icons.outlined.DoneAll
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.PhotoLibrary
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material.icons.outlined.Remove
import androidx.compose.material.icons.outlined.Save
import androidx.compose.material.icons.outlined.Sync
import androidx.compose.material.icons.outlined.WarningAmber
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Slider
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.core.content.ContextCompat
import coil.compose.SubcomposeAsyncImage
import com.hienvla05.deviceinspection.data.local.db.DraftSyncStatus
import com.hienvla05.deviceinspection.data.media.DefectPhotoCompressor
import com.hienvla05.deviceinspection.data.remote.dto.InspectionRecordPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.SparePartItemDto
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.domain.scoring.InspectionResultStatus
import com.hienvla05.deviceinspection.domain.scoring.InspectionScoringResult
import com.hienvla05.deviceinspection.domain.scoring.OverallGrade
import com.hienvla05.deviceinspection.ui.common.DeviceUiFormatters
import com.hienvla05.deviceinspection.ui.theme.LocalSemanticColors
import kotlinx.coroutines.launch
import java.io.File
import java.math.BigDecimal
import kotlin.math.roundToInt

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun InspectionChecklistScreen(
    uiState: InspectionChecklistUiState,
    onNavigateBack: () -> Unit,
    onFinishToQueue: () -> Unit,
    onRetryLoad: () -> Unit,
    onSelectFilter: (ChecklistFilter) -> Unit,
    onSelectResultStatus: (String, InspectionResultStatus) -> Unit,
    onUpdateDeductedPoints: (String, Int) -> Unit,
    onUpdateNote: (String, String) -> Unit,
    onOpenPartPicker: (String) -> Unit,
    onDismissPartPicker: () -> Unit,
    onPartSearchChange: (String) -> Unit,
    onPartCategorySelect: (String?) -> Unit,
    onTogglePartInStockOnly: () -> Unit,
    onSelectSuggestedPart: (SparePartItemDto) -> Unit,
    onClearSuggestedPart: (String) -> Unit,
    onRetryLoadParts: () -> Unit,
    onAttachDefectPhoto: (String, File) -> Unit,
    onRetryPhotoUpload: (String) -> Unit,
    onRemoveDefectPhoto: (String) -> Unit,
    onOpenFillRemainingPassDialog: () -> Unit,
    onDismissFillRemainingPassDialog: () -> Unit,
    onConfirmFillRemainingAsPass: () -> Unit,
    onRequestSubmit: () -> Unit,
    onDismissConfirmSubmitDialog: () -> Unit,
    onConfirmSubmit: () -> Unit,
    onScrollHandled: () -> Unit,
    onSnackbarShown: () -> Unit,
    onTransientMessage: (String) -> Unit,
    onOpenAiAssistant: (String?) -> Unit = {},
) {
    val context = LocalContext.current
    val coroutineScope = rememberCoroutineScope()
    val snackbarHostState = remember { SnackbarHostState() }
    val lazyListState = rememberLazyListState()

    var showExitConfirmDialog by rememberSaveable { mutableStateOf(false) }
    var previewPhotoModel by remember { mutableStateOf<Any?>(null) }
    var pendingCaptureCriteriaId by rememberSaveable { mutableStateOf<String?>(null) }
    var pendingCaptureUriString by rememberSaveable { mutableStateOf<String?>(null) }
    var pendingCaptureFilePath by rememberSaveable { mutableStateOf<String?>(null) }
    var pendingGalleryCriteriaId by rememberSaveable { mutableStateOf<String?>(null) }
    var pendingPermissionCriteriaId by rememberSaveable { mutableStateOf<String?>(null) }

    val takePictureLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.TakePicture(),
    ) { success ->
        val criteriaId = pendingCaptureCriteriaId
        val uriString = pendingCaptureUriString
        val rawFilePath = pendingCaptureFilePath
        pendingCaptureCriteriaId = null
        pendingCaptureUriString = null
        pendingCaptureFilePath = null
        if (success && criteriaId != null && uriString != null) {
            coroutineScope.launch {
                val compressedResult = DefectPhotoCompressor.compressFromUri(
                    context = context,
                    sourceUri = android.net.Uri.parse(uriString),
                    criteriaKey = criteriaId,
                )
                DefectPhotoCompressor.deletePendingPhotoIfManaged(rawFilePath)
                compressedResult
                    .onSuccess { compressedFile ->
                        onAttachDefectPhoto(criteriaId, compressedFile)
                    }
                    .onFailure {
                        onTransientMessage("Không thể xử lý ảnh vừa chụp. Vui lòng thử lại.")
                    }
            }
        } else {
            DefectPhotoCompressor.deletePendingPhotoIfManaged(rawFilePath)
        }
    }

    val startCameraCapture: (String) -> Unit = { criteriaId ->
        runCatching {
            val handle = DefectPhotoCompressor.createCaptureFile(context, criteriaId)
            pendingCaptureCriteriaId = criteriaId
            pendingCaptureUriString = handle.contentUri.toString()
            pendingCaptureFilePath = handle.file.absolutePath
            takePictureLauncher.launch(handle.contentUri)
        }.onFailure {
            pendingCaptureCriteriaId = null
            pendingCaptureUriString = null
            pendingCaptureFilePath = null
            onTransientMessage("Không thể mở camera chụp ảnh lỗi trên thiết bị này.")
        }
    }

    val cameraPermissionLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestPermission(),
    ) { granted ->
        val targetId = pendingPermissionCriteriaId
        pendingPermissionCriteriaId = null
        if (granted && targetId != null) {
            startCameraCapture(targetId)
        } else if (!granted) {
            onTransientMessage("Cần quyền máy ảnh để chụp ảnh lỗi, hoặc bạn có thể chọn ảnh từ thư viện.")
        }
    }

    val pickPhotoLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.PickVisualMedia(),
    ) { uri ->
        val criteriaId = pendingGalleryCriteriaId
        pendingGalleryCriteriaId = null
        if (uri != null && criteriaId != null) {
            coroutineScope.launch {
                val compressedResult = DefectPhotoCompressor.compressFromUri(
                    context = context,
                    sourceUri = uri,
                    criteriaKey = criteriaId,
                )
                compressedResult
                    .onSuccess { compressedFile ->
                        onAttachDefectPhoto(criteriaId, compressedFile)
                    }
                    .onFailure {
                        onTransientMessage("Không thể nén ảnh từ thư viện. Vui lòng chọn ảnh khác.")
                    }
            }
        }
    }

    val requestCapturePhoto: (String) -> Unit = { criteriaId ->
        val hasCameraPermission = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.CAMERA,
        ) == PackageManager.PERMISSION_GRANTED
        if (hasCameraPermission) {
            startCameraCapture(criteriaId)
        } else {
            pendingPermissionCriteriaId = criteriaId
            cameraPermissionLauncher.launch(Manifest.permission.CAMERA)
        }
    }

    val requestPickPhoto: (String) -> Unit = { criteriaId ->
        pendingGalleryCriteriaId = criteriaId
        pickPhotoLauncher.launch(
            PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly),
        )
    }

    val visibleRows = remember(uiState.items, uiState.activeFilter) {
        InspectionChecklistViewModel.buildVisibleRows(
            items = uiState.items,
            filter = uiState.activeFilter,
        )
    }

    LaunchedEffect(uiState.snackbarMessage) {
        val message = uiState.snackbarMessage ?: return@LaunchedEffect
        snackbarHostState.showSnackbar(message)
        onSnackbarShown()
    }

    LaunchedEffect(uiState.scrollRequestToken) {
        val targetCriteriaId = uiState.scrollToCriteriaId ?: return@LaunchedEffect
        val index = InspectionChecklistViewModel.findRowIndexForCriteria(
            rows = visibleRows,
            criteriaId = targetCriteriaId,
        )
        if (index >= 0) {
            lazyListState.animateScrollToItem(index)
        }
        onScrollHandled()
    }

    BackHandler(enabled = uiState.hasUnsavedProgress) {
        showExitConfirmDialog = true
    }

    val handleTopBack: () -> Unit = {
        if (uiState.submittedRecord != null || uiState.queuedOfflineSync) {
            onFinishToQueue()
        } else if (uiState.hasUnsavedProgress) {
            showExitConfirmDialog = true
        } else {
            onNavigateBack()
        }
    }

    val modelHeadline = remember(uiState.device) {
        val model = uiState.device?.deviceModel
        if (model != null) {
            DeviceUiFormatters.formatModelHeadline(
                brand = model.brand,
                modelName = model.modelName,
                storageCapacity = model.storageCapacity,
            )
        } else {
            "Kiểm định phần cứng"
        }
    }

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        snackbarHost = { SnackbarHost(hostState = snackbarHostState) },
        topBar = {
            TopAppBar(
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.surface,
                ),
                navigationIcon = {
                    IconButton(
                        onClick = handleTopBack,
                        modifier = Modifier.size(48.dp),
                    ) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Outlined.ArrowBack,
                            contentDescription = "Quay lại",
                        )
                    }
                },
                title = {
                    Column {
                        Text(
                            text = modelHeadline,
                            style = MaterialTheme.typography.titleMedium,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                        val subtitle = buildString {
                            uiState.device?.receiptCode?.let { append(it) }
                            if (uiState.totalCount > 0 && uiState.submittedRecord == null) {
                                if (isNotEmpty()) append(" · ")
                                append("Đã chấm ${uiState.assessedCount}/${uiState.totalCount}")
                            }
                        }
                        if (subtitle.isNotEmpty()) {
                            Text(
                                text = subtitle,
                                style = MaterialTheme.typography.labelMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                            )
                        }
                    }
                },
                actions = {
                    if (uiState.submittedRecord == null && uiState.totalCount > 0) {
                        IconButton(
                            onClick = { onOpenAiAssistant(null) },
                            modifier = Modifier.size(48.dp),
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.AutoAwesome,
                                contentDescription = "Mở trợ lý chẩn đoán",
                                tint = MaterialTheme.colorScheme.primary,
                            )
                        }
                        IconButton(
                            onClick = onOpenFillRemainingPassDialog,
                            modifier = Modifier.size(48.dp),
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.DoneAll,
                                contentDescription = "Đánh dấu đạt các mục chưa chấm",
                            )
                        }
                    }
                },
            )
        },
        bottomBar = {
            if (uiState.submittedRecord == null && !uiState.queuedOfflineSync &&
                uiState.items.isNotEmpty() && uiState.liveScoring != null
            ) {
                LiveScoreBottomBar(
                    scoring = uiState.liveScoring,
                    assessedCount = uiState.assessedCount,
                    totalCount = uiState.totalCount,
                    isSubmitting = uiState.isSubmitting,
                    onSubmitClick = onRequestSubmit,
                )
            }
        },
    ) { innerPadding ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .consumeWindowInsets(innerPadding)
                .imePadding(),
        ) {
            when {
                uiState.submittedRecord != null -> {
                    InspectionSubmittedResultContent(
                        record = uiState.submittedRecord,
                        onFinishToQueue = onFinishToQueue,
                    )
                }
                uiState.queuedOfflineSync && uiState.liveScoring != null -> {
                    InspectionQueuedOfflineContent(
                        modelHeadline = modelHeadline,
                        receiptCode = uiState.device?.receiptCode.orEmpty(),
                        scoring = uiState.liveScoring,
                        pendingPhotoCount = uiState.pendingOfflinePhotoCount,
                        onRetrySubmitNow = onConfirmSubmit,
                        onFinishToQueue = onFinishToQueue,
                    )
                }
                uiState.isLoading && uiState.items.isEmpty() -> {
                    Box(
                        modifier = Modifier.fillMaxSize(),
                        contentAlignment = Alignment.Center,
                    ) {
                        Column(
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(12.dp),
                        ) {
                            CircularProgressIndicator()
                            Text(
                                text = "Đang tải bảng kiểm định 25 hạng mục...",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }
                uiState.errorMessage != null && uiState.items.isEmpty() -> {
                    Column(
                        modifier = Modifier
                            .fillMaxSize()
                            .padding(24.dp),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.Center,
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.ErrorOutline,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.error,
                            modifier = Modifier.size(40.dp),
                        )
                        Spacer(modifier = Modifier.height(10.dp))
                        Text(
                            text = uiState.errorMessage,
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        Spacer(modifier = Modifier.height(14.dp))
                        OutlinedButton(
                            onClick = onRetryLoad,
                            modifier = Modifier.heightIn(min = 48.dp),
                        ) {
                            Text("Thử lại")
                        }
                    }
                }
                else -> {
                    Column(modifier = Modifier.fillMaxSize()) {
                        val progress = if (uiState.totalCount > 0) {
                            uiState.assessedCount.toFloat() / uiState.totalCount.toFloat()
                        } else {
                            0f
                        }
                        LinearProgressIndicator(
                            progress = { progress },
                            trackColor = MaterialTheme.colorScheme.surfaceVariant,
                            modifier = Modifier
                                .fillMaxWidth()
                                .height(4.dp),
                        )

                        if (uiState.isOfflineDraftMode || uiState.draftSyncStatus != null) {
                            ChecklistDraftSyncStrip(
                                isOfflineDraftMode = uiState.isOfflineDraftMode,
                                draftSyncStatus = uiState.draftSyncStatus,
                                draftSyncError = uiState.draftSyncError,
                                assessedCount = uiState.assessedCount,
                                totalCount = uiState.totalCount,
                            )
                        }

                        ChecklistFilterBar(
                            uiState = uiState,
                            onSelectFilter = onSelectFilter,
                        )

                        if (visibleRows.isEmpty()) {
                            Box(
                                modifier = Modifier
                                    .fillMaxSize()
                                    .padding(24.dp),
                                contentAlignment = Alignment.Center,
                            ) {
                                Column(
                                    horizontalAlignment = Alignment.CenterHorizontally,
                                    verticalArrangement = Arrangement.spacedBy(10.dp),
                                ) {
                                    Icon(
                                        imageVector = Icons.Outlined.CheckCircleOutline,
                                        contentDescription = null,
                                        tint = MaterialTheme.colorScheme.primary,
                                        modifier = Modifier.size(36.dp),
                                    )
                                    Text(
                                        text = when (uiState.activeFilter) {
                                            ChecklistFilter.Missing -> "Tuyệt vời! Bạn đã chấm đủ tất cả 25 hạng mục."
                                            ChecklistFilter.Issues -> "Chưa có hạng mục nào được đánh dấu hao mòn hoặc cần thay."
                                            else -> "Không có hạng mục nào trong nhóm này."
                                        },
                                        style = MaterialTheme.typography.bodyMedium,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    )
                                    OutlinedButton(
                                        onClick = { onSelectFilter(ChecklistFilter.All) },
                                        modifier = Modifier.heightIn(min = 48.dp),
                                    ) {
                                        Text("Xem tất cả 25 hạng mục")
                                    }
                                }
                            }
                        } else {
                            LazyColumn(
                                state = lazyListState,
                                modifier = Modifier.fillMaxSize(),
                                contentPadding = PaddingValues(
                                    start = 16.dp,
                                    end = 16.dp,
                                    top = 12.dp,
                                    bottom = 24.dp,
                                ),
                                verticalArrangement = Arrangement.spacedBy(12.dp),
                            ) {
                                items(visibleRows, key = { it.key }) { row ->
                                    when (row) {
                                        is ChecklistListRow.GroupHeader -> {
                                            GroupHeaderBanner(
                                                groupName = row.groupName,
                                                assessed = row.assessedInGroup,
                                                total = row.totalInGroup,
                                            )
                                        }
                                        is ChecklistListRow.CriterionItem -> {
                                            CriterionChecklistCard(
                                                item = row.state,
                                                apiBaseUrl = uiState.apiBaseUrl,
                                                highlightMissing = uiState.highlightMissing && !row.state.isAssessed,
                                                onSelectStatus = { status ->
                                                    onSelectResultStatus(row.state.criterion.criteriaId, status)
                                                },
                                                onChangeDeduction = { points ->
                                                    onUpdateDeductedPoints(row.state.criterion.criteriaId, points)
                                                },
                                                onNoteChange = { note ->
                                                    onUpdateNote(row.state.criterion.criteriaId, note)
                                                },
                                                onOpenPartPicker = {
                                                    onOpenPartPicker(row.state.criterion.criteriaId)
                                                },
                                                onOpenAiForCriterion = {
                                                    onOpenAiAssistant(row.state.criterion.criteriaId)
                                                },
                                                onClearPart = {
                                                    onClearSuggestedPart(row.state.criterion.criteriaId)
                                                },
                                                onCapturePhoto = {
                                                    requestCapturePhoto(row.state.criterion.criteriaId)
                                                },
                                                onPickPhotoFromGallery = {
                                                    requestPickPhoto(row.state.criterion.criteriaId)
                                                },
                                                onRetryUploadPhoto = {
                                                    onRetryPhotoUpload(row.state.criterion.criteriaId)
                                                },
                                                onRemovePhoto = {
                                                    onRemoveDefectPhoto(row.state.criterion.criteriaId)
                                                },
                                                onPreviewPhoto = { model ->
                                                    previewPhotoModel = model
                                                },
                                            )
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    val activePickerItem = uiState.activePartPickerItem
    if (activePickerItem != null) {
        CompatiblePartsPickerSheet(
            criterionName = activePickerItem.criterion.criteriaName,
            criteriaId = activePickerItem.criterion.criteriaId,
            deviceModelId = uiState.device?.modelId.orEmpty(),
            modelHeadline = modelHeadline,
            parts = uiState.compatibleParts,
            selectedPartId = activePickerItem.suggestedPart?.partId,
            searchQuery = uiState.partSearchQuery,
            selectedCategory = uiState.partCategoryFilter,
            inStockOnly = uiState.partInStockOnly,
            isLoading = uiState.isLoadingParts,
            errorMessage = uiState.partsErrorMessage,
            onSearchChange = onPartSearchChange,
            onCategorySelect = onPartCategorySelect,
            onToggleInStockOnly = onTogglePartInStockOnly,
            onSelectPart = onSelectSuggestedPart,
            onRetryLoad = onRetryLoadParts,
            onDismiss = onDismissPartPicker,
        )
    }

    if (uiState.showFillRemainingPassDialog) {
        AlertDialog(
            onDismissRequest = onDismissFillRemainingPassDialog,
            title = { Text("Đánh dấu đạt các mục trống?") },
            text = {
                Text(
                    "Hệ thống sẽ đặt ${uiState.missingCount} hạng mục chưa chấm thành \"Đạt chuẩn\" (0 điểm trừ). Các mục bạn đã chấm trước đó sẽ giữ nguyên.",
                )
            },
            confirmButton = {
                Button(
                    onClick = onConfirmFillRemainingAsPass,
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Text("Đặt đạt chuẩn")
                }
            },
            dismissButton = {
                TextButton(
                    onClick = onDismissFillRemainingPassDialog,
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Text("Hủy")
                }
            },
        )
    }

    if (uiState.showConfirmSubmitDialog && uiState.liveScoring != null) {
        ConfirmSubmitInspectionDialog(
            scoring = uiState.liveScoring,
            failReplaceWithoutPartCount = uiState.failReplaceWithoutPartCount,
            onConfirm = onConfirmSubmit,
            onDismiss = onDismissConfirmSubmitDialog,
        )
    }

    if (showExitConfirmDialog) {
        AlertDialog(
            onDismissRequest = { showExitConfirmDialog = false },
            title = { Text("Tạm rời khỏi phiếu kiểm định?") },
            text = {
                Text(
                    "Tiến độ ${uiState.assessedCount}/${uiState.totalCount} hạng mục đã được tự động lưu nháp trên máy. Bạn có thể mở lại để kiểm tra tiếp kể cả khi mất mạng.",
                )
            },
            confirmButton = {
                Button(
                    onClick = {
                        showExitConfirmDialog = false
                        onNavigateBack()
                    },
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Text("Lưu nháp & thoát")
                }
            },
            dismissButton = {
                TextButton(
                    onClick = { showExitConfirmDialog = false },
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Text("Ở lại chấm tiếp")
                }
            },
        )
    }

    previewPhotoModel?.let { model ->
        Dialog(onDismissRequest = { previewPhotoModel = null }) {
            Surface(
                shape = RoundedCornerShape(16.dp),
                color = MaterialTheme.colorScheme.surface,
            ) {
                Column(
                    modifier = Modifier.padding(12.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    SubcomposeAsyncImage(
                        model = model,
                        contentDescription = "Xem lớn ảnh lỗi kiểm định",
                        contentScale = ContentScale.Fit,
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(max = 420.dp)
                            .clip(RoundedCornerShape(12.dp)),
                    )
                    OutlinedButton(
                        onClick = { previewPhotoModel = null },
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 48.dp),
                    ) {
                        Text("Đóng ảnh")
                    }
                }
            }
        }
    }
}

@Composable
private fun ChecklistFilterBar(
    uiState: InspectionChecklistUiState,
    onSelectFilter: (ChecklistFilter) -> Unit,
) {
    Surface(
        color = MaterialTheme.colorScheme.surface,
        tonalElevation = 1.dp,
    ) {
        LazyRow(
            modifier = Modifier
                .fillMaxWidth()
                .padding(vertical = 8.dp),
            contentPadding = PaddingValues(horizontal = 16.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            item(key = "filter_all") {
                FilterChip(
                    selected = uiState.activeFilter == ChecklistFilter.All,
                    onClick = { onSelectFilter(ChecklistFilter.All) },
                    label = { Text("Tất cả (${uiState.totalCount})") },
                    modifier = Modifier.heightIn(min = 40.dp),
                )
            }
            item(key = "filter_missing") {
                FilterChip(
                    selected = uiState.activeFilter == ChecklistFilter.Missing,
                    onClick = { onSelectFilter(ChecklistFilter.Missing) },
                    label = { Text("Chưa chấm (${uiState.missingCount})") },
                    modifier = Modifier.heightIn(min = 40.dp),
                )
            }
            item(key = "filter_issues") {
                FilterChip(
                    selected = uiState.activeFilter == ChecklistFilter.Issues,
                    onClick = { onSelectFilter(ChecklistFilter.Issues) },
                    label = { Text("Lỗi & Hao mòn (${uiState.issueCount})") },
                    modifier = Modifier.heightIn(min = 40.dp),
                )
            }
            items(uiState.orderedGroups, key = { "filter_grp_$it" }) { groupName ->
                val groupItems = uiState.items.filter { it.criterion.groupName == groupName }
                val doneInGroup = groupItems.count { it.isAssessed }
                FilterChip(
                    selected = uiState.activeFilter == ChecklistFilter.Group(groupName),
                    onClick = { onSelectFilter(ChecklistFilter.Group(groupName)) },
                    label = { Text("$groupName $doneInGroup/${groupItems.size}") },
                    modifier = Modifier.heightIn(min = 40.dp),
                )
            }
        }
    }
}

@Composable
private fun GroupHeaderBanner(
    groupName: String,
    assessed: Int,
    total: Int,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .padding(top = 6.dp, bottom = 2.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            text = groupName,
            style = MaterialTheme.typography.titleSmall.copy(fontWeight = FontWeight.SemiBold),
            color = MaterialTheme.colorScheme.primary,
        )
        Surface(
            color = if (assessed == total && total > 0) {
                MaterialTheme.colorScheme.primaryContainer
            } else {
                MaterialTheme.colorScheme.surfaceVariant
            },
            shape = RoundedCornerShape(999.dp),
        ) {
            Text(
                text = "$assessed/$total đã chấm",
                style = MaterialTheme.typography.labelSmall.copy(fontFeatureSettings = "tnum"),
                color = if (assessed == total && total > 0) {
                    MaterialTheme.colorScheme.onPrimaryContainer
                } else {
                    MaterialTheme.colorScheme.onSurfaceVariant
                },
                modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp),
            )
        }
    }
}

@Composable
private fun CriterionChecklistCard(
    item: CriterionAssessmentState,
    apiBaseUrl: String,
    highlightMissing: Boolean,
    onSelectStatus: (InspectionResultStatus) -> Unit,
    onChangeDeduction: (Int) -> Unit,
    onNoteChange: (String) -> Unit,
    onOpenPartPicker: () -> Unit,
    onOpenAiForCriterion: () -> Unit,
    onClearPart: () -> Unit,
    onCapturePhoto: () -> Unit,
    onPickPhotoFromGallery: () -> Unit,
    onRetryUploadPhoto: () -> Unit,
    onRemovePhoto: () -> Unit,
    onPreviewPhoto: (Any) -> Unit,
) {
    val semanticColors = LocalSemanticColors.current
    val orderLabel = item.criterion.displayOrder.toString().padStart(2, '0')
    val borderColor = when {
        highlightMissing -> MaterialTheme.colorScheme.error
        item.resultStatus == InspectionResultStatus.FAIL_REPLACE ->
            MaterialTheme.colorScheme.error.copy(alpha = 0.55f)
        item.resultStatus == InspectionResultStatus.DEGRADED ->
            semanticColors.warningAccent.copy(alpha = 0.65f)
        item.resultStatus == InspectionResultStatus.PASS ->
            MaterialTheme.colorScheme.primary.copy(alpha = 0.45f)
        else -> MaterialTheme.colorScheme.outlineVariant
    }

    Surface(
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(16.dp),
        border = BorderStroke(if (highlightMissing) 1.75.dp else 1.dp, borderColor),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(10.dp),
                verticalAlignment = Alignment.Top,
            ) {
                Box(
                    modifier = Modifier
                        .size(30.dp)
                        .clip(CircleShape)
                        .background(
                            when (item.resultStatus) {
                                InspectionResultStatus.PASS -> MaterialTheme.colorScheme.primaryContainer
                                InspectionResultStatus.DEGRADED -> semanticColors.warningContainer
                                InspectionResultStatus.FAIL_REPLACE -> MaterialTheme.colorScheme.errorContainer
                                null -> if (highlightMissing) {
                                    MaterialTheme.colorScheme.errorContainer
                                } else {
                                    MaterialTheme.colorScheme.surfaceVariant
                                }
                            },
                        ),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(
                        text = orderLabel,
                        style = MaterialTheme.typography.labelMedium.copy(
                            fontWeight = FontWeight.Bold,
                            fontFeatureSettings = "tnum",
                        ),
                        color = when (item.resultStatus) {
                            InspectionResultStatus.PASS -> MaterialTheme.colorScheme.onPrimaryContainer
                            InspectionResultStatus.DEGRADED -> semanticColors.onWarningContainer
                            InspectionResultStatus.FAIL_REPLACE -> MaterialTheme.colorScheme.onErrorContainer
                            null -> if (highlightMissing) {
                                MaterialTheme.colorScheme.onErrorContainer
                            } else {
                                MaterialTheme.colorScheme.onSurfaceVariant
                            }
                        },
                    )
                }

                Column(
                    modifier = Modifier.weight(1f),
                    verticalArrangement = Arrangement.spacedBy(4.dp),
                ) {
                    Text(
                        text = item.criterion.criteriaName,
                        style = MaterialTheme.typography.titleSmall,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                    Text(
                        text = "Tiêu chuẩn đạt: ${item.criterion.passStandard}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    if (item.criterion.isCritical || highlightMissing) {
                        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            if (item.criterion.isCritical) {
                                Surface(
                                    color = MaterialTheme.colorScheme.errorContainer,
                                    shape = RoundedCornerShape(6.dp),
                                ) {
                                    Text(
                                        text = "Hạng mục then chốt",
                                        style = MaterialTheme.typography.labelSmall,
                                        color = MaterialTheme.colorScheme.onErrorContainer,
                                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 2.dp),
                                    )
                                }
                            }
                            if (highlightMissing) {
                                Surface(
                                    color = MaterialTheme.colorScheme.errorContainer,
                                    shape = RoundedCornerShape(6.dp),
                                ) {
                                    Text(
                                        text = "Cần đánh giá",
                                        style = MaterialTheme.typography.labelSmall,
                                        color = MaterialTheme.colorScheme.onErrorContainer,
                                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 2.dp),
                                    )
                                }
                            }
                        }
                    }
                }
            }

            // Hàng 3 nút đánh giá 1 chạm (vùng chạm >= 48dp, khoảng cách 8dp)
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                ResultChoiceButton(
                    label = "Đạt chuẩn",
                    selected = item.resultStatus == InspectionResultStatus.PASS,
                    selectedBg = MaterialTheme.colorScheme.primary,
                    selectedFg = MaterialTheme.colorScheme.onPrimary,
                    onClick = { onSelectStatus(InspectionResultStatus.PASS) },
                    modifier = Modifier.weight(1f),
                )
                ResultChoiceButton(
                    label = "Hao mòn",
                    selected = item.resultStatus == InspectionResultStatus.DEGRADED,
                    selectedBg = semanticColors.warningContainer,
                    selectedFg = semanticColors.onWarningContainer,
                    selectedBorder = semanticColors.warningAccent,
                    onClick = { onSelectStatus(InspectionResultStatus.DEGRADED) },
                    modifier = Modifier.weight(1f),
                )
                ResultChoiceButton(
                    label = "Cần thay",
                    selected = item.resultStatus == InspectionResultStatus.FAIL_REPLACE,
                    selectedBg = MaterialTheme.colorScheme.errorContainer,
                    selectedFg = MaterialTheme.colorScheme.onErrorContainer,
                    selectedBorder = MaterialTheme.colorScheme.error,
                    onClick = { onSelectStatus(InspectionResultStatus.FAIL_REPLACE) },
                    modifier = Modifier.weight(1f),
                )
            }

            AnimatedVisibility(visible = item.hasIssue) {
                Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)

                    DeductionPickerSection(
                        minDeduction = item.criterion.minDeduction,
                        maxDeduction = item.criterion.maxDeduction,
                        currentDeduction = item.deductedPoints,
                        onChangeDeduction = onChangeDeduction,
                    )

                    if (item.needsPartSuggestion) {
                        SuggestedPartSection(
                            suggestedPart = item.suggestedPart,
                            isCritical = item.criterion.isCritical,
                            onOpenPartPicker = onOpenPartPicker,
                            onOpenAiForCriterion = onOpenAiForCriterion,
                            onClearPart = onClearPart,
                        )
                    } else {
                        OutlinedButton(
                            onClick = onOpenAiForCriterion,
                            shape = RoundedCornerShape(12.dp),
                            modifier = Modifier
                                .fillMaxWidth()
                                .heightIn(min = 48.dp),
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.AutoAwesome,
                                contentDescription = null,
                                modifier = Modifier.size(18.dp),
                            )
                            Spacer(modifier = Modifier.width(8.dp))
                            Text("Hỏi trợ lý chẩn đoán")
                        }
                    }

                    DefectPhotoEvidenceSection(
                        localPhotoPath = item.localPhotoPath,
                        uploadedImageUrl = item.uploadedImageUrl,
                        apiBaseUrl = apiBaseUrl,
                        isUploading = item.isUploadingPhoto,
                        uploadError = item.photoUploadError,
                        onCapturePhoto = onCapturePhoto,
                        onPickPhotoFromGallery = onPickPhotoFromGallery,
                        onRetryUpload = onRetryUploadPhoto,
                        onRemovePhoto = onRemovePhoto,
                        onPreviewPhoto = onPreviewPhoto,
                    )

                    OutlinedTextField(
                        value = item.note,
                        onValueChange = onNoteChange,
                        label = { Text("Ghi chú kỹ thuật (tùy chọn)") },
                        placeholder = { Text("Mô tả ngắn tình trạng đo kiểm...") },
                        maxLines = 3,
                        shape = RoundedCornerShape(12.dp),
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            }
        }
    }
}

@Composable
private fun ResultChoiceButton(
    label: String,
    selected: Boolean,
    selectedBg: androidx.compose.ui.graphics.Color,
    selectedFg: androidx.compose.ui.graphics.Color,
    selectedBorder: androidx.compose.ui.graphics.Color = selectedBg,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Surface(
        color = if (selected) selectedBg else MaterialTheme.colorScheme.surfaceContainerLow,
        contentColor = if (selected) selectedFg else MaterialTheme.colorScheme.onSurfaceVariant,
        shape = RoundedCornerShape(12.dp),
        border = BorderStroke(
            width = if (selected) 1.5.dp else 1.dp,
            color = if (selected) selectedBorder else MaterialTheme.colorScheme.outlineVariant,
        ),
        modifier = modifier
            .heightIn(min = 48.dp)
            .clip(RoundedCornerShape(12.dp))
            .clickable(onClick = onClick),
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 6.dp, vertical = 10.dp),
            contentAlignment = Alignment.Center,
        ) {
            Text(
                text = label,
                style = MaterialTheme.typography.labelMedium.copy(
                    fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
                ),
                textAlign = TextAlign.Center,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )
        }
    }
}

@Composable
private fun DeductionPickerSection(
    minDeduction: Int,
    maxDeduction: Int,
    currentDeduction: Int,
    onChangeDeduction: (Int) -> Unit,
) {
    val fixed = minDeduction >= maxDeduction
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = "Điểm trừ hạng mục",
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                Text(
                    text = if (fixed) {
                        "Mức trừ cố định: $minDeduction điểm"
                    } else {
                        "Khung chuẩn: từ $minDeduction đến $maxDeduction điểm"
                    },
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }

            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Surface(
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    shape = RoundedCornerShape(10.dp),
                ) {
                    IconButton(
                        onClick = { onChangeDeduction(currentDeduction - 1) },
                        enabled = !fixed && currentDeduction > minDeduction,
                        modifier = Modifier.size(48.dp),
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.Remove,
                            contentDescription = "Giảm điểm trừ",
                        )
                    }
                }
                Text(
                    text = "-$currentDeduction đ",
                    style = MaterialTheme.typography.titleMedium.copy(
                        fontWeight = FontWeight.Bold,
                        fontFeatureSettings = "tnum",
                    ),
                    color = MaterialTheme.colorScheme.error,
                    modifier = Modifier.padding(horizontal = 4.dp),
                )
                Surface(
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    shape = RoundedCornerShape(10.dp),
                ) {
                    IconButton(
                        onClick = { onChangeDeduction(currentDeduction + 1) },
                        enabled = !fixed && currentDeduction < maxDeduction,
                        modifier = Modifier.size(48.dp),
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.Add,
                            contentDescription = "Tăng điểm trừ",
                        )
                    }
                }
            }
        }

        if (!fixed) {
            Slider(
                value = currentDeduction.coerceIn(minDeduction, maxDeduction).toFloat(),
                onValueChange = { onChangeDeduction(it.roundToInt()) },
                valueRange = minDeduction.toFloat()..maxDeduction.toFloat(),
                steps = (maxDeduction - minDeduction - 1).coerceAtLeast(0),
                modifier = Modifier.fillMaxWidth(),
            )
        }
    }
}

@Composable
private fun SuggestedPartSection(
    suggestedPart: SparePartItemDto?,
    isCritical: Boolean,
    onOpenPartPicker: () -> Unit,
    onOpenAiForCriterion: () -> Unit,
    onClearPart: () -> Unit,
) {
    val semanticColors = LocalSemanticColors.current

    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(
            text = "Linh kiện kho đề xuất thay thế",
            style = MaterialTheme.typography.labelLarge,
            color = MaterialTheme.colorScheme.onSurface,
        )

        if (isCritical) {
            Surface(
                color = MaterialTheme.colorScheme.errorContainer,
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Text(
                    text = "Lưu ý: Hư hỏng nặng bo mạch chính sẽ tự động xếp loại không đạt chuẩn thu mua.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onErrorContainer,
                    modifier = Modifier.padding(10.dp),
                )
            }
        }

        if (suggestedPart == null) {
            FilledTonalButton(
                onClick = onOpenPartPicker,
                shape = RoundedCornerShape(12.dp),
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(min = 48.dp),
            ) {
                Icon(
                    imageVector = Icons.Outlined.Build,
                    contentDescription = null,
                    modifier = Modifier.size(18.dp),
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text("Chọn linh kiện từ kho")
            }
            OutlinedButton(
                onClick = onOpenAiForCriterion,
                shape = RoundedCornerShape(12.dp),
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(min = 48.dp),
            ) {
                Icon(
                    imageVector = Icons.Outlined.AutoAwesome,
                    contentDescription = null,
                    modifier = Modifier.size(18.dp),
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text("Hỏi trợ lý chẩn đoán")
            }
        } else {
            val isOutOfStock = suggestedPart.stockQuantity <= 0 || suggestedPart.isOutOfStock
            val isLowStock = !isOutOfStock &&
                (suggestedPart.isLowStock || suggestedPart.stockQuantity <= suggestedPart.minStockThreshold)

            Surface(
                color = MaterialTheme.colorScheme.surfaceContainerLow,
                shape = RoundedCornerShape(12.dp),
                border = BorderStroke(
                    1.dp,
                    if (isOutOfStock) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.primary,
                ),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(
                    modifier = Modifier.padding(12.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Text(
                        text = suggestedPart.partName,
                        style = MaterialTheme.typography.titleSmall,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            text = suggestedPart.partCode,
                            style = MaterialTheme.typography.labelMedium.copy(
                                fontFamily = FontFamily.Monospace,
                            ),
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        Text(
                            text = DeviceUiFormatters.formatVnd(suggestedPart.unitPrice),
                            style = MaterialTheme.typography.titleSmall.copy(
                                fontWeight = FontWeight.SemiBold,
                                fontFeatureSettings = "tnum",
                            ),
                            color = MaterialTheme.colorScheme.primary,
                        )
                    }

                    val (stockBg, stockFg, stockText) = when {
                        isOutOfStock -> Triple(
                            MaterialTheme.colorScheme.errorContainer,
                            MaterialTheme.colorScheme.onErrorContainer,
                            "Hết hàng trong kho · Cần nhập thêm trước khi xuất",
                        )
                        isLowStock -> Triple(
                            semanticColors.warningContainer,
                            semanticColors.onWarningContainer,
                            "Tồn kho thấp · Còn ${suggestedPart.stockQuantity} cái",
                        )
                        else -> Triple(
                            MaterialTheme.colorScheme.primaryContainer,
                            MaterialTheme.colorScheme.onPrimaryContainer,
                            "Sẵn trong kho · Còn ${suggestedPart.stockQuantity} cái",
                        )
                    }
                    Surface(
                        color = stockBg,
                        shape = RoundedCornerShape(8.dp),
                    ) {
                        Text(
                            text = stockText,
                            style = MaterialTheme.typography.labelSmall,
                            color = stockFg,
                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                        )
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        OutlinedButton(
                            onClick = onOpenPartPicker,
                            shape = RoundedCornerShape(10.dp),
                            modifier = Modifier
                                .weight(1f)
                                .heightIn(min = 48.dp),
                        ) {
                            Text("Đổi linh kiện")
                        }
                        TextButton(
                            onClick = onClearPart,
                            modifier = Modifier.heightIn(min = 48.dp),
                        ) {
                            Text(
                                text = "Bỏ chọn",
                                color = MaterialTheme.colorScheme.error,
                            )
                        }
                    }
                    TextButton(
                        onClick = onOpenAiForCriterion,
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 48.dp),
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.AutoAwesome,
                            contentDescription = null,
                            modifier = Modifier.size(16.dp),
                        )
                        Spacer(modifier = Modifier.width(6.dp))
                        Text("Hỏi trợ lý chẩn đoán thêm")
                    }
                }
            }
        }
    }
}

@Composable
private fun DefectPhotoEvidenceSection(
    localPhotoPath: String?,
    uploadedImageUrl: String?,
    apiBaseUrl: String,
    isUploading: Boolean,
    uploadError: String?,
    onCapturePhoto: () -> Unit,
    onPickPhotoFromGallery: () -> Unit,
    onRetryUpload: () -> Unit,
    onRemovePhoto: () -> Unit,
    onPreviewPhoto: (Any) -> Unit,
) {
    val previewModel: Any? = remember(localPhotoPath, uploadedImageUrl, apiBaseUrl) {
        when {
            !localPhotoPath.isNullOrBlank() -> File(localPhotoPath)
            !uploadedImageUrl.isNullOrBlank() -> DeviceRepository.resolveMediaUrl(apiBaseUrl, uploadedImageUrl)
            else -> null
        }
    }

    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(
            text = "Ảnh minh chứng lỗi",
            style = MaterialTheme.typography.labelLarge,
            color = MaterialTheme.colorScheme.onSurface,
        )

        if (previewModel == null) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                OutlinedButton(
                    onClick = onCapturePhoto,
                    shape = RoundedCornerShape(12.dp),
                    contentPadding = PaddingValues(horizontal = 10.dp, vertical = 8.dp),
                    modifier = Modifier
                        .weight(1f)
                        .heightIn(min = 48.dp),
                ) {
                    Icon(
                        imageVector = Icons.Outlined.CameraAlt,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp),
                    )
                    Spacer(modifier = Modifier.width(6.dp))
                    Text("Chụp ảnh lỗi", maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
                OutlinedButton(
                    onClick = onPickPhotoFromGallery,
                    shape = RoundedCornerShape(12.dp),
                    contentPadding = PaddingValues(horizontal = 10.dp, vertical = 8.dp),
                    modifier = Modifier
                        .weight(1f)
                        .heightIn(min = 48.dp),
                ) {
                    Icon(
                        imageVector = Icons.Outlined.PhotoLibrary,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp),
                    )
                    Spacer(modifier = Modifier.width(6.dp))
                    Text("Thư viện", maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
            }
        } else {
            Surface(
                color = MaterialTheme.colorScheme.surfaceContainerLow,
                shape = RoundedCornerShape(12.dp),
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Row(
                    modifier = Modifier.padding(10.dp),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Box(
                        modifier = Modifier
                            .size(68.dp)
                            .clip(RoundedCornerShape(10.dp))
                            .background(MaterialTheme.colorScheme.surfaceVariant)
                            .clickable { onPreviewPhoto(previewModel) },
                        contentAlignment = Alignment.Center,
                    ) {
                        SubcomposeAsyncImage(
                            model = previewModel,
                            contentDescription = "Ảnh minh chứng lỗi",
                            contentScale = ContentScale.Crop,
                            modifier = Modifier.fillMaxSize(),
                        )
                        if (isUploading) {
                            Box(
                                modifier = Modifier
                                    .fillMaxSize()
                                    .background(MaterialTheme.colorScheme.scrim.copy(alpha = 0.45f)),
                                contentAlignment = Alignment.Center,
                            ) {
                                CircularProgressIndicator(
                                    modifier = Modifier.size(22.dp),
                                    strokeWidth = 2.dp,
                                    color = MaterialTheme.colorScheme.onPrimary,
                                )
                            }
                        }
                    }

                    Column(
                        modifier = Modifier.weight(1f),
                        verticalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        when {
                            isUploading -> {
                                Text(
                                    text = "Đang nén và tải ảnh lên...",
                                    style = MaterialTheme.typography.labelMedium,
                                    color = MaterialTheme.colorScheme.primary,
                                )
                            }
                            uploadError != null -> {
                                Text(
                                    text = uploadError,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.error,
                                    maxLines = 2,
                                    overflow = TextOverflow.Ellipsis,
                                )
                                TextButton(
                                    onClick = onRetryUpload,
                                    contentPadding = PaddingValues(horizontal = 8.dp),
                                    modifier = Modifier.heightIn(min = 48.dp),
                                ) {
                                    Icon(
                                        imageVector = Icons.Outlined.Refresh,
                                        contentDescription = null,
                                        modifier = Modifier.size(16.dp),
                                    )
                                    Spacer(modifier = Modifier.width(4.dp))
                                    Text("Tải lại ảnh")
                                }
                            }
                            uploadedImageUrl.isNullOrBlank() -> {
                                val semanticColors = LocalSemanticColors.current
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(4.dp),
                                ) {
                                    Icon(
                                        imageVector = Icons.Outlined.CloudUpload,
                                        contentDescription = null,
                                        tint = semanticColors.warningAccent,
                                        modifier = Modifier.size(16.dp),
                                    )
                                    Text(
                                        text = "Đã lưu trên máy · chờ mạng tải lên",
                                        style = MaterialTheme.typography.labelMedium,
                                        color = semanticColors.onWarningContainer,
                                    )
                                }
                            }
                            else -> {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(4.dp),
                                ) {
                                    Icon(
                                        imageVector = Icons.Outlined.CheckCircle,
                                        contentDescription = null,
                                        tint = MaterialTheme.colorScheme.primary,
                                        modifier = Modifier.size(16.dp),
                                    )
                                    Text(
                                        text = "Đã đính kèm ảnh lỗi",
                                        style = MaterialTheme.typography.labelMedium,
                                        color = MaterialTheme.colorScheme.primary,
                                    )
                                }
                                Text(
                                    text = "Chạm ảnh để phóng to",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                        }
                    }

                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        IconButton(
                            onClick = onCapturePhoto,
                            enabled = !isUploading,
                            modifier = Modifier.size(48.dp),
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.CameraAlt,
                                contentDescription = "Chụp lại ảnh lỗi",
                            )
                        }
                        IconButton(
                            onClick = onRemovePhoto,
                            enabled = !isUploading,
                            modifier = Modifier.size(48.dp),
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.DeleteOutline,
                                contentDescription = "Xóa ảnh lỗi",
                                tint = MaterialTheme.colorScheme.error,
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun LiveScoreBottomBar(
    scoring: InspectionScoringResult,
    assessedCount: Int,
    totalCount: Int,
    isSubmitting: Boolean,
    onSubmitClick: () -> Unit,
) {
    val semanticColors = LocalSemanticColors.current
    val (gradeBg, gradeFg) = when (scoring.overallGrade) {
        OverallGrade.A -> MaterialTheme.colorScheme.primaryContainer to MaterialTheme.colorScheme.onPrimaryContainer
        OverallGrade.B -> MaterialTheme.colorScheme.tertiaryContainer to MaterialTheme.colorScheme.onTertiaryContainer
        OverallGrade.C -> semanticColors.warningContainer to semanticColors.onWarningContainer
        OverallGrade.REJECTED -> MaterialTheme.colorScheme.errorContainer to MaterialTheme.colorScheme.onErrorContainer
    }

    Surface(
        color = MaterialTheme.colorScheme.surface,
        tonalElevation = 3.dp,
        shadowElevation = 8.dp,
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.fillMaxWidth()) {
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .navigationBarsPadding()
                    .padding(horizontal = 16.dp, vertical = 12.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column(
                        modifier = Modifier.weight(1f),
                        verticalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(6.dp),
                        ) {
                            Text(
                                text = "${scoring.overallScore}/100",
                                style = MaterialTheme.typography.titleMedium.copy(
                                    fontWeight = FontWeight.Bold,
                                    fontFeatureSettings = "tnum",
                                ),
                                color = MaterialTheme.colorScheme.onSurface,
                                maxLines = 1,
                            )
                            Surface(
                                color = gradeBg,
                                shape = RoundedCornerShape(8.dp),
                            ) {
                                Text(
                                    text = DeviceUiFormatters.gradeShortLabel(scoring.overallGrade.apiValue),
                                    style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.SemiBold),
                                    color = gradeFg,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis,
                                    modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                                )
                            }
                        }
                        val subHint = if (scoring.isRejected) {
                            scoring.rejectedReasons.firstOrNull() ?: "Không đạt chuẩn thu mua"
                        } else {
                            scoring.recommendedWarrantyMonths?.let { "Bảo hành gợi ý: $it tháng" }
                                ?: "Tạm tính theo các mục đã chấm"
                        }
                        Text(
                            text = subHint,
                            style = MaterialTheme.typography.bodySmall,
                            color = if (scoring.isRejected) {
                                MaterialTheme.colorScheme.error
                            } else {
                                MaterialTheme.colorScheme.onSurfaceVariant
                            },
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }

                    Spacer(modifier = Modifier.width(10.dp))

                    Column(
                        horizontalAlignment = Alignment.End,
                        verticalArrangement = Arrangement.spacedBy(2.dp),
                    ) {
                        Text(
                            text = "Giá đề xuất",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        Text(
                            text = DeviceUiFormatters.formatVnd(scoring.suggestedPrice),
                            style = MaterialTheme.typography.titleMedium.copy(
                                fontWeight = FontWeight.Bold,
                                fontFeatureSettings = "tnum",
                            ),
                            color = MaterialTheme.colorScheme.primary,
                            maxLines = 1,
                        )
                        if (scoring.totalReplacementCost > BigDecimal.ZERO) {
                            Text(
                                text = "Linh kiện: -${DeviceUiFormatters.formatVnd(scoring.totalReplacementCost)}",
                                style = MaterialTheme.typography.labelSmall.copy(fontFeatureSettings = "tnum"),
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                maxLines = 1,
                            )
                        }
                    }
                }

                Button(
                    onClick = onSubmitClick,
                    enabled = !isSubmitting,
                    shape = RoundedCornerShape(12.dp),
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(min = 48.dp),
                ) {
                    if (isSubmitting) {
                        CircularProgressIndicator(
                            modifier = Modifier.size(18.dp),
                            strokeWidth = 2.dp,
                            color = MaterialTheme.colorScheme.onPrimary,
                        )
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("Đang gửi phiếu kiểm định...")
                    } else {
                        Text("Gửi phiếu kiểm định ($assessedCount/$totalCount)")
                    }
                }
            }
        }
    }
}

@Composable
private fun ConfirmSubmitInspectionDialog(
    scoring: InspectionScoringResult,
    failReplaceWithoutPartCount: Int,
    onConfirm: () -> Unit,
    onDismiss: () -> Unit,
) {
    val semanticColors = LocalSemanticColors.current

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Xác nhận gửi phiếu kiểm định") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text(
                    text = "Điểm tổng: ${scoring.overallScore}/100 · ${DeviceUiFormatters.gradeLabel(scoring.overallGrade.apiValue)}",
                    style = MaterialTheme.typography.titleSmall,
                )
                Text(
                    text = "Giá thu mua đề xuất: ${DeviceUiFormatters.formatVnd(scoring.suggestedPrice)}",
                    style = MaterialTheme.typography.bodyMedium,
                )
                if (scoring.totalReplacementCost > BigDecimal.ZERO) {
                    Text(
                        text = "Tổng chi phí linh kiện thay thế: ${DeviceUiFormatters.formatVnd(scoring.totalReplacementCost)}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                if (scoring.isRejected) {
                    Surface(
                        color = MaterialTheme.colorScheme.errorContainer,
                        shape = RoundedCornerShape(10.dp),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Text(
                            text = "Máy không đạt chuẩn thu mua và sẽ tự động chuyển trạng thái hoàn trả khách ngay sau khi gửi.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onErrorContainer,
                            modifier = Modifier.padding(10.dp),
                        )
                    }
                }
                if (!scoring.isRejected && failReplaceWithoutPartCount > 0) {
                    Surface(
                        color = semanticColors.warningContainer,
                        shape = RoundedCornerShape(10.dp),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Row(
                            modifier = Modifier.padding(10.dp),
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalAlignment = Alignment.Top,
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.WarningAmber,
                                contentDescription = null,
                                tint = semanticColors.onWarningContainer,
                                modifier = Modifier.size(18.dp),
                            )
                            Text(
                                text = "Có $failReplaceWithoutPartCount hạng mục cần thay chưa chọn linh kiện kho. Bạn nên gắn linh kiện để hệ thống trừ đúng chi phí linh kiện.",
                                style = MaterialTheme.typography.bodySmall,
                                color = semanticColors.onWarningContainer,
                            )
                        }
                    }
                }
            }
        },
        confirmButton = {
            Button(
                onClick = onConfirm,
                modifier = Modifier.heightIn(min = 48.dp),
            ) {
                Text("Xác nhận gửi")
            }
        },
        dismissButton = {
            TextButton(
                onClick = onDismiss,
                modifier = Modifier.heightIn(min = 48.dp),
            ) {
                Text("Kiểm tra lại")
            }
        },
    )
}

@Composable
private fun InspectionSubmittedResultContent(
    record: InspectionRecordPayloadDto,
    onFinishToQueue: () -> Unit,
) {
    val modelHeadline = DeviceUiFormatters.formatModelHeadline(
        brand = record.deviceModel.brand,
        modelName = record.deviceModel.modelName,
        storageCapacity = record.deviceModel.storageCapacity,
    )

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Surface(
            color = if (record.isRejected) {
                MaterialTheme.colorScheme.errorContainer
            } else {
                MaterialTheme.colorScheme.primaryContainer
            },
            shape = RoundedCornerShape(16.dp),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Row(
                modifier = Modifier.padding(16.dp),
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(
                    imageVector = if (record.isRejected) {
                        Icons.Outlined.ErrorOutline
                    } else {
                        Icons.Outlined.CheckCircleOutline
                    },
                    contentDescription = null,
                    tint = if (record.isRejected) {
                        MaterialTheme.colorScheme.onErrorContainer
                    } else {
                        MaterialTheme.colorScheme.onPrimaryContainer
                    },
                    modifier = Modifier.size(30.dp),
                )
                Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
                    Text(
                        text = if (record.isRejected) {
                            "Phiếu đã lưu — Không đạt chuẩn thu mua"
                        } else {
                            "Đã nộp phiếu kiểm định thành công"
                        },
                        style = MaterialTheme.typography.titleMedium,
                        color = if (record.isRejected) {
                            MaterialTheme.colorScheme.onErrorContainer
                        } else {
                            MaterialTheme.colorScheme.onPrimaryContainer
                        },
                    )
                    Text(
                        text = if (record.isRejected) {
                            "Thiết bị đã tự động chuyển sang trạng thái hoàn trả khách."
                        } else {
                            "Hồ sơ đã chuyển tới quầy bán hàng để thỏa thuận giá thu mua với khách."
                        },
                        style = MaterialTheme.typography.bodySmall,
                        color = if (record.isRejected) {
                            MaterialTheme.colorScheme.onErrorContainer
                        } else {
                            MaterialTheme.colorScheme.onPrimaryContainer
                        },
                    )
                }
            }
        }

        Surface(
            color = MaterialTheme.colorScheme.surface,
            shape = RoundedCornerShape(16.dp),
            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Text(
                    text = modelHeadline,
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                ResultKeyValueRow("Mã phiếu tiếp nhận", record.receiptCode, isMono = true)
                ResultKeyValueRow("Điểm sức khỏe", "${record.overallScore}/100")
                ResultKeyValueRow("Phân hạng", DeviceUiFormatters.gradeLabel(record.overallGrade))
                ResultKeyValueRow("Chi phí linh kiện", DeviceUiFormatters.formatVnd(record.totalReplacementCost))
                record.suggestedPrice?.let {
                    ResultKeyValueRow("Giá thu mua đề xuất", DeviceUiFormatters.formatVnd(it))
                }
                record.recommendedWarrantyMonths?.let {
                    ResultKeyValueRow("Bảo hành tiêu chuẩn", "$it tháng")
                }
                ResultKeyValueRow("Trạng thái thiết bị", DeviceUiFormatters.statusLabel(record.deviceStatus))
            }
        }

        Button(
            onClick = onFinishToQueue,
            shape = RoundedCornerShape(12.dp),
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 48.dp),
        ) {
            Text("Quay lại hàng đợi kiểm định")
        }
    }
}

@Composable
private fun ResultKeyValueRow(
    label: String,
    value: String,
    isMono: Boolean = false,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.weight(1f),
        )
        Spacer(modifier = Modifier.width(12.dp))
        Text(
            text = value,
            style = if (isMono) {
                MaterialTheme.typography.bodyMedium.copy(
                    fontFamily = FontFamily.Monospace,
                    fontWeight = FontWeight.SemiBold,
                )
            } else {
                MaterialTheme.typography.bodyMedium.copy(
                    fontWeight = FontWeight.SemiBold,
                    fontFeatureSettings = "tnum",
                )
            },
            textAlign = TextAlign.End,
            color = MaterialTheme.colorScheme.onSurface,
        )
    }
}

@Composable
private fun ChecklistDraftSyncStrip(
    isOfflineDraftMode: Boolean,
    draftSyncStatus: String?,
    draftSyncError: String?,
    assessedCount: Int,
    totalCount: Int,
) {
    val semanticColors = LocalSemanticColors.current
    val (bgColor, fgColor, icon, label) = when {
        draftSyncStatus == DraftSyncStatus.SYNC_FAILED -> QuadStrip(
            MaterialTheme.colorScheme.errorContainer,
            MaterialTheme.colorScheme.onErrorContainer,
            Icons.Outlined.ErrorOutline,
            draftSyncError?.takeIf { it.isNotBlank() } ?: "Đồng bộ phiếu chưa thành công — hãy kiểm tra lại.",
        )
        draftSyncStatus == DraftSyncStatus.SYNCING -> QuadStrip(
            MaterialTheme.colorScheme.primaryContainer,
            MaterialTheme.colorScheme.onPrimaryContainer,
            Icons.Outlined.Sync,
            "Đang đồng bộ phiếu kiểm định lên máy chủ...",
        )
        draftSyncStatus == DraftSyncStatus.PENDING_SYNC -> QuadStrip(
            semanticColors.warningContainer,
            semanticColors.onWarningContainer,
            Icons.Outlined.CloudUpload,
            "Chờ có mạng để tự đồng bộ phiếu ($assessedCount/$totalCount mục).",
        )
        isOfflineDraftMode -> QuadStrip(
            semanticColors.warningContainer,
            semanticColors.onWarningContainer,
            Icons.Outlined.CloudOff,
            "Chế độ ngoại tuyến · Tự động lưu nháp trên máy.",
        )
        assessedCount > 0 -> QuadStrip(
            MaterialTheme.colorScheme.surfaceContainerLow,
            MaterialTheme.colorScheme.onSurfaceVariant,
            Icons.Outlined.Save,
            "Đã tự động lưu nháp trên máy",
        )
        else -> return
    }

    Surface(
        color = bgColor,
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Icon(
                imageVector = icon,
                contentDescription = null,
                tint = fgColor,
                modifier = Modifier.size(16.dp),
            )
            Text(
                text = label,
                style = MaterialTheme.typography.labelMedium,
                color = fgColor,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f),
            )
        }
    }
}

private data class QuadStrip<A, B, C, D>(
    val first: A,
    val second: B,
    val third: C,
    val fourth: D,
)

@Composable
private fun InspectionQueuedOfflineContent(
    modelHeadline: String,
    receiptCode: String,
    scoring: InspectionScoringResult,
    pendingPhotoCount: Int,
    onRetrySubmitNow: () -> Unit,
    onFinishToQueue: () -> Unit,
) {
    val semanticColors = LocalSemanticColors.current

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Surface(
            color = semanticColors.warningContainer,
            shape = RoundedCornerShape(16.dp),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Row(
                modifier = Modifier.padding(16.dp),
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(
                    imageVector = Icons.Outlined.CloudDone,
                    contentDescription = null,
                    tint = semanticColors.onWarningContainer,
                    modifier = Modifier.size(30.dp),
                )
                Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
                    Text(
                        text = "Đã lưu phiếu chờ đồng bộ tự động",
                        style = MaterialTheme.typography.titleMedium,
                        color = semanticColors.onWarningContainer,
                    )
                    Text(
                        text = "Thiết bị hiện chưa kết nối máy chủ. Ứng dụng sẽ tự động tải ảnh lỗi và gửi phiếu một lần duy nhất ngay khi có mạng trở lại.",
                        style = MaterialTheme.typography.bodySmall,
                        color = semanticColors.onWarningContainer,
                    )
                }
            }
        }

        Surface(
            color = MaterialTheme.colorScheme.surface,
            shape = RoundedCornerShape(16.dp),
            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Text(
                    text = modelHeadline,
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                if (receiptCode.isNotBlank()) {
                    ResultKeyValueRow("Mã phiếu tiếp nhận", receiptCode, isMono = true)
                }
                ResultKeyValueRow("Điểm tạm tính", "${scoring.overallScore}/100")
                ResultKeyValueRow("Phân hạng dự kiến", DeviceUiFormatters.gradeLabel(scoring.overallGrade.apiValue))
                ResultKeyValueRow("Giá đề xuất", DeviceUiFormatters.formatVnd(scoring.suggestedPrice))
                if (pendingPhotoCount > 0) {
                    ResultKeyValueRow("Ảnh lỗi chờ tải lên", "$pendingPhotoCount ảnh")
                }
                ResultKeyValueRow("Trạng thái đồng bộ", "Chờ có mạng")
            }
        }

        Button(
            onClick = onFinishToQueue,
            shape = RoundedCornerShape(12.dp),
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 48.dp),
        ) {
            Text("Quay lại hàng đợi kiểm định")
        }

        OutlinedButton(
            onClick = onRetrySubmitNow,
            shape = RoundedCornerShape(12.dp),
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 48.dp),
        ) {
            Icon(
                imageVector = Icons.Outlined.Sync,
                contentDescription = null,
                modifier = Modifier.size(18.dp),
            )
            Spacer(modifier = Modifier.width(8.dp))
            Text("Thử đồng bộ ngay")
        }
    }
}

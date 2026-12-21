package com.hienvla05.deviceinspection.ui.scanner

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.ContextWrapper
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.provider.Settings
import android.util.Size
import android.view.MotionEvent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.core.Camera
import androidx.camera.core.CameraSelector
import androidx.camera.core.FocusMeteringAction
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.Preview
import androidx.camera.core.resolutionselector.ResolutionSelector
import androidx.camera.core.resolutionselector.ResolutionStrategy
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import com.hienvla05.deviceinspection.ui.theme.TealPrimaryDark
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.CameraAlt
import androidx.compose.material.icons.outlined.CheckCircleOutline
import androidx.compose.material.icons.outlined.DocumentScanner
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.FlashOff
import androidx.compose.material.icons.outlined.FlashOn
import androidx.compose.material.icons.outlined.Keyboard
import androidx.compose.material.icons.outlined.PlayArrow
import androidx.compose.material.icons.outlined.QrCode2
import androidx.compose.material.icons.outlined.QrCodeScanner
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.Smartphone
import androidx.compose.material.icons.outlined.TabletAndroid
import androidx.compose.material.icons.outlined.WarningAmber
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.RoundRect
import androidx.compose.ui.graphics.ClipOp
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipPath
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import coil.compose.SubcomposeAsyncImage
import com.hienvla05.deviceinspection.data.remote.dto.DeviceListItemDto
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.scanner.ScanCandidate
import com.hienvla05.deviceinspection.scanner.ScannerMode
import com.hienvla05.deviceinspection.ui.common.DeviceUiFormatters
import com.hienvla05.deviceinspection.ui.common.QrInspectionLabelSheet
import java.util.concurrent.Executors

private val ScannerAccentTeal = TealPrimaryDark
private val ScannerLockedGreen = Color(0xFF34D399)
private val ScannerHudScrim = Color(0xCC0F172A)

@Composable
fun ImeiScannerScreen(
    uiState: ImeiScannerUiState,
    knownQueueCodes: Set<String>,
    onNavigateBack: () -> Unit,
    onSelectMode: (ScannerMode) -> Unit,
    onToggleTorch: () -> Unit,
    onCandidatesDetected: (List<ScanCandidate>, ScannerMode, Long) -> Unit,
    onSelectCandidate: (ScanCandidate) -> Unit,
    onResumeScanning: () -> Unit,
    onStartInspection: () -> Unit,
    onOpenInspectingDevice: (DeviceListItemDto) -> Unit,
    onSearchInQueue: (String) -> Unit,
    onOpenManualDialog: () -> Unit,
    onDismissManualDialog: () -> Unit,
    onManualInputChange: (String) -> Unit,
    onSubmitManualLookup: () -> Unit,
    onRetryLookup: () -> Unit,
    onOpenQrLabel: (String) -> Unit = {},
    onRetryQrLabel: () -> Unit = {},
    onDismissQrLabel: () -> Unit = {},
) {
    val context = LocalContext.current
    val lifecycleOwner = LocalLifecycleOwner.current
    val haptic = LocalHapticFeedback.current

    var hasCameraPermission by remember {
        mutableStateOf(
            ContextCompat.checkSelfPermission(context, Manifest.permission.CAMERA) ==
                PackageManager.PERMISSION_GRANTED,
        )
    }
    var hasRequestedPermission by remember { mutableStateOf(false) }
    var hasFlashUnit by remember { mutableStateOf(false) }
    var cameraBindError by remember { mutableStateOf<String?>(null) }

    val permissionLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestPermission(),
    ) { granted ->
        hasCameraPermission = granted
        hasRequestedPermission = true
    }

    // Tự động kiểm tra lại quyền khi quay từ màn hình Cài đặt hệ thống về
    DisposableEffect(lifecycleOwner) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_RESUME) {
                hasCameraPermission = ContextCompat.checkSelfPermission(
                    context,
                    Manifest.permission.CAMERA,
                ) == PackageManager.PERMISSION_GRANTED
            }
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        onDispose { lifecycleOwner.lifecycle.removeObserver(observer) }
    }

    LaunchedEffect(Unit) {
        if (!hasCameraPermission && !hasRequestedPermission) {
            hasRequestedPermission = true
            permissionLauncher.launch(Manifest.permission.CAMERA)
        }
    }

    BoxWithConstraints(
        modifier = Modifier
            .fillMaxSize()
            .background(Color.Black),
    ) {
        val maxSheetHeight = (maxHeight * 0.68f).coerceAtLeast(260.dp)
        if (hasCameraPermission) {
            CameraXLivePreview(
                mode = uiState.mode,
                isTorchEnabled = uiState.isTorchEnabled,
                isPaused = !uiState.isScanningActive || uiState.showManualDialog,
                knownQueueCodes = knownQueueCodes,
                onFlashAvailabilityChanged = { hasFlashUnit = it },
                onCameraError = { cameraBindError = it },
                onCandidatesLocked = { candidates, mode, elapsedMs ->
                    haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                    onCandidatesDetected(candidates, mode, elapsedMs)
                },
                modifier = Modifier.fillMaxSize(),
            )

            ScannerViewfinderOverlay(
                mode = uiState.mode,
                isLocked = !uiState.isScanningActive,
                modifier = Modifier.fillMaxSize(),
            )
        } else {
            val activity = context.findActivity()
            val permanentlyDenied = hasRequestedPermission &&
                activity != null &&
                !ActivityCompat.shouldShowRequestPermissionRationale(
                    activity,
                    Manifest.permission.CAMERA,
                )
            CameraPermissionFallback(
                permanentlyDenied = permanentlyDenied,
                onRequestPermission = { permissionLauncher.launch(Manifest.permission.CAMERA) },
                onOpenAppSettings = {
                    val intent = Intent(
                        Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                        Uri.fromParts("package", context.packageName, null),
                    )
                    context.startActivity(intent)
                },
                onOpenManualDialog = onOpenManualDialog,
                modifier = Modifier.fillMaxSize(),
            )
        }

        // Top HUD bar (edge-to-edge safe)
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .statusBarsPadding()
                .padding(horizontal = 12.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Surface(
                color = ScannerHudScrim,
                shape = CircleShape,
            ) {
                IconButton(
                    onClick = onNavigateBack,
                    modifier = Modifier.size(48.dp),
                ) {
                    Icon(
                        imageVector = Icons.AutoMirrored.Outlined.ArrowBack,
                        contentDescription = "Quay lại hàng đợi",
                        tint = Color.White,
                    )
                }
            }

            Surface(
                color = ScannerHudScrim,
                shape = RoundedCornerShape(999.dp),
            ) {
                Text(
                    text = if (uiState.mode == ScannerMode.BARCODE) {
                        "Quét mã vạch / QR"
                    } else {
                        "Đọc số IMEI (OCR)"
                    },
                    style = MaterialTheme.typography.titleMedium,
                    color = Color.White,
                    modifier = Modifier.padding(horizontal = 16.dp, vertical = 10.dp),
                )
            }

            if (hasCameraPermission && hasFlashUnit) {
                Surface(
                    color = if (uiState.isTorchEnabled) {
                        ScannerAccentTeal.copy(alpha = 0.28f)
                    } else {
                        ScannerHudScrim
                    },
                    shape = CircleShape,
                ) {
                    IconButton(
                        onClick = onToggleTorch,
                        modifier = Modifier.size(48.dp),
                    ) {
                        Icon(
                            imageVector = if (uiState.isTorchEnabled) {
                                Icons.Outlined.FlashOn
                            } else {
                                Icons.Outlined.FlashOff
                            },
                            contentDescription = if (uiState.isTorchEnabled) {
                                "Tắt đèn pin"
                            } else {
                                "Bật đèn pin"
                            },
                            tint = if (uiState.isTorchEnabled) ScannerAccentTeal else Color.White,
                        )
                    }
                }
            } else {
                Spacer(modifier = Modifier.size(48.dp))
            }
        }

        // Bottom deck: controls while scanning OR result sheet when a code is captured
        Box(
            modifier = Modifier
                .align(Alignment.BottomCenter)
                .fillMaxWidth(),
        ) {
            if (uiState.lookupState is ScannerLookupState.Idle) {
                ScannerBottomControls(
                    mode = uiState.mode,
                    cameraError = cameraBindError,
                    onSelectMode = onSelectMode,
                    onOpenManualDialog = onOpenManualDialog,
                )
            } else {
                ScannerResultSheet(
                    uiState = uiState,
                    onSelectCandidate = onSelectCandidate,
                    onResumeScanning = onResumeScanning,
                    onStartInspection = onStartInspection,
                    onOpenInspectingDevice = onOpenInspectingDevice,
                    onSearchInQueue = onSearchInQueue,
                    onRetryLookup = onRetryLookup,
                    onOpenQrLabel = onOpenQrLabel,
                    modifier = Modifier.heightIn(max = maxSheetHeight),
                )
            }
        }
    }

    if (uiState.showManualDialog) {
        ManualLookupDialog(
            query = uiState.manualInput,
            errorMessage = uiState.manualInputError,
            onQueryChange = onManualInputChange,
            onDismiss = onDismissManualDialog,
            onSubmit = onSubmitManualLookup,
        )
    }

    if (uiState.showQrLabelSheet) {
        QrInspectionLabelSheet(
            isLoading = uiState.isLoadingQrLabel,
            payload = uiState.qrLabelPayload,
            errorMessage = uiState.qrLabelErrorMessage,
            onRetry = onRetryQrLabel,
            onDismiss = onDismissQrLabel,
        )
    }
}

@Composable
private fun CameraXLivePreview(
    mode: ScannerMode,
    isTorchEnabled: Boolean,
    isPaused: Boolean,
    knownQueueCodes: Set<String>,
    onFlashAvailabilityChanged: (Boolean) -> Unit,
    onCameraError: (String?) -> Unit,
    onCandidatesLocked: (List<ScanCandidate>, ScannerMode, Long) -> Unit,
    modifier: Modifier = Modifier,
) {
    val context = LocalContext.current
    val lifecycleOwner = LocalLifecycleOwner.current
    val mainExecutor = remember(context) { ContextCompat.getMainExecutor(context) }
    val analysisExecutor = remember { Executors.newSingleThreadExecutor() }
    val latestCallback by rememberUpdatedState(onCandidatesLocked)

    val analyzer = remember {
        ImeiCameraAnalyzer(
            initialMode = mode,
            onCandidatesLocked = { candidates, detectedMode, elapsedMs ->
                mainExecutor.execute {
                    latestCallback(candidates, detectedMode, elapsedMs)
                }
            },
        )
    }

    var boundCamera by remember { mutableStateOf<Camera?>(null) }
    val previewView = remember {
        PreviewView(context).apply {
            implementationMode = PreviewView.ImplementationMode.COMPATIBLE
            scaleType = PreviewView.ScaleType.FILL_CENTER
        }
    }

    LaunchedEffect(mode) {
        analyzer.setMode(mode)
    }

    LaunchedEffect(isPaused) {
        analyzer.setPaused(isPaused)
    }

    LaunchedEffect(knownQueueCodes) {
        analyzer.setKnownQueueCodes(knownQueueCodes)
    }

    LaunchedEffect(boundCamera, isTorchEnabled) {
        val camera = boundCamera ?: return@LaunchedEffect
        if (camera.cameraInfo.hasFlashUnit()) {
            runCatching { camera.cameraControl.enableTorch(isTorchEnabled) }
        }
    }

    DisposableEffect(lifecycleOwner) {
        val cameraProviderFuture = ProcessCameraProvider.getInstance(context)
        var providerRef: ProcessCameraProvider? = null

        val bindRunnable = Runnable {
            try {
                val cameraProvider = cameraProviderFuture.get()
                providerRef = cameraProvider
                cameraProvider.unbindAll()

                val preview = Preview.Builder()
                    .build()
                    .also { it.surfaceProvider = previewView.surfaceProvider }

                val resolutionSelector = ResolutionSelector.Builder()
                    .setResolutionStrategy(
                        ResolutionStrategy(
                            Size(1280, 720),
                            ResolutionStrategy.FALLBACK_RULE_CLOSEST_HIGHER_THEN_LOWER,
                        ),
                    )
                    .build()

                val imageAnalysis = ImageAnalysis.Builder()
                    .setResolutionSelector(resolutionSelector)
                    .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                    .build()
                    .also { analysis ->
                        analysis.setAnalyzer(analysisExecutor, analyzer)
                    }

                val camera = cameraProvider.bindToLifecycle(
                    lifecycleOwner,
                    CameraSelector.DEFAULT_BACK_CAMERA,
                    preview,
                    imageAnalysis,
                )
                boundCamera = camera
                onFlashAvailabilityChanged(camera.cameraInfo.hasFlashUnit())
                onCameraError(null)
            } catch (exc: Exception) {
                onCameraError("Không thể khởi động máy ảnh trên thiết bị này. Hãy thử nhập mã thủ công.")
            }
        }
        cameraProviderFuture.addListener(bindRunnable, mainExecutor)

        onDispose {
            runCatching { providerRef?.unbindAll() }
            boundCamera = null
            analyzer.release()
            analysisExecutor.shutdown()
        }
    }

    AndroidView(
        factory = {
            previewView.apply {
                setOnTouchListener { view, event ->
                    if (event.action == MotionEvent.ACTION_UP) {
                        val camera = boundCamera
                        if (camera != null) {
                            val point = meteringPointFactory.createPoint(event.x, event.y)
                            val action = FocusMeteringAction.Builder(point).build()
                            runCatching { camera.cameraControl.startFocusAndMetering(action) }
                        }
                        view.performClick()
                    }
                    true
                }
            }
        },
        modifier = modifier,
    )
}

@Composable
private fun ScannerViewfinderOverlay(
    mode: ScannerMode,
    isLocked: Boolean,
    modifier: Modifier = Modifier,
) {
    val frameStrokeColor = if (isLocked) ScannerLockedGreen else ScannerAccentTeal

    Box(modifier = modifier) {
        Canvas(modifier = Modifier.fillMaxSize()) {
            val boxWidth = size.width * 0.84f
            val boxHeight = if (mode == ScannerMode.OCR) {
                (size.height * 0.16f).coerceIn(110.dp.toPx(), 160.dp.toPx())
            } else {
                (size.height * 0.28f).coerceIn(180.dp.toPx(), 260.dp.toPx())
            }
            val left = (size.width - boxWidth) / 2f
            val top = (size.height - boxHeight) * 0.42f
            val rect = Rect(left, top, left + boxWidth, top + boxHeight)
            val cornerRadius = 18.dp.toPx()

            val cutoutPath = Path().apply {
                addRoundRect(RoundRect(rect, CornerRadius(cornerRadius, cornerRadius)))
            }
            clipPath(cutoutPath, clipOp = ClipOp.Difference) {
                drawRect(Color.Black.copy(alpha = 0.56f))
            }

            // Viền mảnh dẫn hướng
            drawRoundRect(
                color = Color.White.copy(alpha = 0.35f),
                topLeft = rect.topLeft,
                size = rect.size,
                cornerRadius = CornerRadius(cornerRadius, cornerRadius),
                style = Stroke(width = 1.5.dp.toPx()),
            )

            // 4 góc định vị Precision Teal
            val bracketLen = 28.dp.toPx()
            val strokePx = 4.dp.toPx()
            val stroke = Stroke(width = strokePx, cap = StrokeCap.Round)

            // Top-left
            drawLine(frameStrokeColor, Offset(rect.left, rect.top + bracketLen), Offset(rect.left, rect.top + cornerRadius / 2), stroke.width, stroke.cap)
            drawLine(frameStrokeColor, Offset(rect.left + cornerRadius / 2, rect.top), Offset(rect.left + bracketLen, rect.top), stroke.width, stroke.cap)

            // Top-right
            drawLine(frameStrokeColor, Offset(rect.right - bracketLen, rect.top), Offset(rect.right - cornerRadius / 2, rect.top), stroke.width, stroke.cap)
            drawLine(frameStrokeColor, Offset(rect.right, rect.top + cornerRadius / 2), Offset(rect.right, rect.top + bracketLen), stroke.width, stroke.cap)

            // Bottom-left
            drawLine(frameStrokeColor, Offset(rect.left, rect.bottom - bracketLen), Offset(rect.left, rect.bottom - cornerRadius / 2), stroke.width, stroke.cap)
            drawLine(frameStrokeColor, Offset(rect.left + cornerRadius / 2, rect.bottom), Offset(rect.left + bracketLen, rect.bottom), stroke.width, stroke.cap)

            // Bottom-right
            drawLine(frameStrokeColor, Offset(rect.right - bracketLen, rect.bottom), Offset(rect.right - cornerRadius / 2, rect.bottom), stroke.width, stroke.cap)
            drawLine(frameStrokeColor, Offset(rect.right, rect.bottom - cornerRadius / 2), Offset(rect.right, rect.bottom - bracketLen), stroke.width, stroke.cap)
        }
    }
}

@Composable
private fun ScannerBottomControls(
    mode: ScannerMode,
    cameraError: String?,
    onSelectMode: (ScannerMode) -> Unit,
    onOpenManualDialog: () -> Unit,
) {
    Surface(
        color = MaterialTheme.colorScheme.surface.copy(alpha = 0.96f),
        shape = RoundedCornerShape(topStart = 24.dp, topEnd = 24.dp),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .navigationBarsPadding()
                .padding(horizontal = 16.dp, vertical = 16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            if (!cameraError.isNullOrBlank()) {
                Surface(
                    color = MaterialTheme.colorScheme.errorContainer,
                    shape = RoundedCornerShape(12.dp),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Text(
                        text = cameraError,
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onErrorContainer,
                        modifier = Modifier.padding(12.dp),
                    )
                }
            }

            Text(
                text = if (mode == ScannerMode.BARCODE) {
                    "Đưa mã vạch 15 số IMEI hoặc mã QR vào khung ngắm. Chạm màn hình để lấy nét."
                } else {
                    "Đưa dòng số IMEI trên màn hình cài đặt (*#06#) hoặc tem mờ vào khung ngang."
                },
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )

            SingleChoiceSegmentedButtonRow(
                modifier = Modifier.fillMaxWidth(),
            ) {
                SegmentedButton(
                    selected = mode == ScannerMode.BARCODE,
                    onClick = { onSelectMode(ScannerMode.BARCODE) },
                    shape = SegmentedButtonDefaults.itemShape(index = 0, count = 2),
                    icon = {
                        Icon(
                            imageVector = Icons.Outlined.QrCodeScanner,
                            contentDescription = null,
                            modifier = Modifier.size(18.dp),
                        )
                    },
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Text(
                        text = "Mã vạch / QR",
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
                SegmentedButton(
                    selected = mode == ScannerMode.OCR,
                    onClick = { onSelectMode(ScannerMode.OCR) },
                    shape = SegmentedButtonDefaults.itemShape(index = 1, count = 2),
                    icon = {
                        Icon(
                            imageVector = Icons.Outlined.DocumentScanner,
                            contentDescription = null,
                            modifier = Modifier.size(18.dp),
                        )
                    },
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Text(
                        text = "Đọc chữ OCR",
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }

            OutlinedButton(
                onClick = onOpenManualDialog,
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(min = 48.dp),
                shape = RoundedCornerShape(12.dp),
            ) {
                Icon(
                    imageVector = Icons.Outlined.Keyboard,
                    contentDescription = null,
                    modifier = Modifier.size(18.dp),
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text("Nhập IMEI hoặc mã phiếu thủ công")
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ScannerResultSheet(
    uiState: ImeiScannerUiState,
    onSelectCandidate: (ScanCandidate) -> Unit,
    onResumeScanning: () -> Unit,
    onStartInspection: () -> Unit,
    onOpenInspectingDevice: (DeviceListItemDto) -> Unit,
    onSearchInQueue: (String) -> Unit,
    onRetryLookup: () -> Unit,
    onOpenQrLabel: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    Surface(
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(topStart = 24.dp, topEnd = 24.dp),
        tonalElevation = 4.dp,
        modifier = modifier.fillMaxWidth(),
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .navigationBarsPadding()
                .padding(horizontal = 16.dp, vertical = 18.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                uiState.detectedMode?.let { mode ->
                    Surface(
                        color = MaterialTheme.colorScheme.primaryContainer,
                        shape = RoundedCornerShape(8.dp),
                    ) {
                        Text(
                            text = if (mode == ScannerMode.BARCODE) "Quét mã vạch" else "Đọc chữ OCR",
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.onPrimaryContainer,
                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                        )
                    }
                }
                uiState.decodeLatencyMs?.let { ms ->
                    Surface(
                        color = MaterialTheme.colorScheme.surfaceVariant,
                        shape = RoundedCornerShape(8.dp),
                    ) {
                        Text(
                            text = "Giải mã $ms ms",
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                        )
                    }
                }
            }

            if (uiState.candidates.size > 1) {
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(
                        text = "Phát hiện nhiều mã trên màn hình, chọn mã cần tra cứu:",
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp),
                    ) {
                        uiState.candidates.forEach { candidate ->
                            FilterChip(
                                selected = uiState.selectedCode == candidate.code,
                                onClick = { onSelectCandidate(candidate) },
                                label = {
                                    Text(
                                        text = "${candidate.label}: ${candidate.code}",
                                        style = MaterialTheme.typography.labelMedium.copy(
                                            fontFamily = FontFamily.Monospace,
                                        ),
                                    )
                                },
                            )
                        }
                    }
                }
            } else if (!uiState.selectedCode.isNullOrBlank()) {
                Text(
                    text = uiState.selectedCode,
                    style = MaterialTheme.typography.titleMedium.copy(fontFamily = FontFamily.Monospace),
                    color = MaterialTheme.colorScheme.onSurface,
                )
            }

            when (val lookup = uiState.lookupState) {
                is ScannerLookupState.Searching -> {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp),
                        modifier = Modifier.padding(vertical = 8.dp),
                    ) {
                        CircularProgressIndicator(modifier = Modifier.size(22.dp), strokeWidth = 2.5.dp)
                        Text(
                            text = "Đang đối chiếu thiết bị trong hàng đợi...",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }

                is ScannerLookupState.ReadyToInspect -> {
                    MatchedDeviceSummary(
                        device = lookup.device,
                        apiBaseUrl = uiState.apiBaseUrl,
                    )

                    if (!uiState.startErrorMessage.isNullOrBlank()) {
                        Surface(
                            color = MaterialTheme.colorScheme.errorContainer,
                            shape = RoundedCornerShape(12.dp),
                            modifier = Modifier.fillMaxWidth(),
                        ) {
                            Row(
                                modifier = Modifier.padding(12.dp),
                                verticalAlignment = Alignment.Top,
                                horizontalArrangement = Arrangement.spacedBy(8.dp),
                            ) {
                                Icon(
                                    imageVector = Icons.Outlined.ErrorOutline,
                                    contentDescription = null,
                                    tint = MaterialTheme.colorScheme.onErrorContainer,
                                    modifier = Modifier.size(18.dp),
                                )
                                Text(
                                    text = uiState.startErrorMessage,
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onErrorContainer,
                                )
                            }
                        }
                    }

                    Button(
                        onClick = onStartInspection,
                        enabled = !uiState.isStartingInspection,
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 48.dp),
                        shape = RoundedCornerShape(12.dp),
                    ) {
                        if (uiState.isStartingInspection) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(18.dp),
                                strokeWidth = 2.dp,
                                color = MaterialTheme.colorScheme.onPrimary,
                            )
                            Spacer(modifier = Modifier.width(8.dp))
                            Text("Đang khóa nhận máy...")
                        } else {
                            Icon(
                                imageVector = Icons.Outlined.PlayArrow,
                                contentDescription = null,
                                modifier = Modifier.size(20.dp),
                            )
                            Spacer(modifier = Modifier.width(6.dp))
                            Text("Nhận & bắt đầu kiểm định")
                        }
                    }

                    OutlinedButton(
                        onClick = onResumeScanning,
                        enabled = !uiState.isStartingInspection,
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 48.dp),
                        shape = RoundedCornerShape(12.dp),
                    ) {
                        Text("Quét máy khác")
                    }
                }

                is ScannerLookupState.MissingCornerImages -> {
                    MatchedDeviceSummary(
                        device = lookup.device,
                        apiBaseUrl = uiState.apiBaseUrl,
                    )
                    val missingLabel = DeviceUiFormatters.formatMissingAngles(lookup.device.missingImageTypes)
                    val missingNotice = if (missingLabel.isNotEmpty()) {
                        "Thiết bị chưa đủ 4 ảnh góc tiếp nhận (còn thiếu: $missingLabel). Vui lòng yêu cầu quầy bổ sung ảnh trước khi kiểm định."
                    } else {
                        "Thiết bị chưa đủ 4 ảnh góc tiếp nhận nên chưa thể nhận kiểm định."
                    }
                    ResultNoticeBanner(
                        icon = Icons.Outlined.WarningAmber,
                        message = missingNotice,
                        isError = true,
                    )
                    OutlinedButton(
                        onClick = onResumeScanning,
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 48.dp),
                        shape = RoundedCornerShape(12.dp),
                    ) {
                        Text("Quét lại")
                    }
                }

                is ScannerLookupState.AlreadyInspecting -> {
                    MatchedDeviceSummary(
                        device = lookup.device,
                        apiBaseUrl = uiState.apiBaseUrl,
                    )
                    ResultNoticeBanner(
                        icon = Icons.Outlined.WarningAmber,
                        message = "Thiết bị này đã được nhận kiểm định và đang trong quá trình xử lý.",
                        isError = false,
                    )
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        OutlinedButton(
                            onClick = onResumeScanning,
                            modifier = Modifier
                                .weight(1f)
                                .heightIn(min = 48.dp),
                            shape = RoundedCornerShape(12.dp),
                        ) {
                            Text("Quét máy khác")
                        }
                        FilledTonalButton(
                            onClick = { onOpenInspectingDevice(lookup.device) },
                            modifier = Modifier
                                .weight(1f)
                                .heightIn(min = 48.dp),
                            shape = RoundedCornerShape(12.dp),
                        ) {
                            Text("Xem hồ sơ")
                        }
                    }
                }

                is ScannerLookupState.OtherStatus -> {
                    MatchedDeviceSummary(
                        device = lookup.device,
                        apiBaseUrl = uiState.apiBaseUrl,
                    )
                    val statusLabel = DeviceUiFormatters.statusLabel(lookup.device.status)
                    val canPrintLabel = DeviceRepository.canViewQrLabel(lookup.device.status)
                    ResultNoticeBanner(
                        icon = if (canPrintLabel) Icons.Outlined.QrCode2 else Icons.Outlined.WarningAmber,
                        message = if (canPrintLabel) {
                            "Thiết bị đang ở trạng thái \"$statusLabel\". Bạn có thể xem lại và in tem kiểm định (chế độ chỉ đọc)."
                        } else {
                            "Thiết bị đang ở trạng thái \"$statusLabel\", không nằm trong hàng đợi chờ kiểm định."
                        },
                        isError = false,
                    )
                    if (canPrintLabel) {
                        Button(
                            onClick = { onOpenQrLabel(lookup.device.deviceId) },
                            modifier = Modifier
                                .fillMaxWidth()
                                .heightIn(min = 48.dp),
                            shape = RoundedCornerShape(12.dp),
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.QrCode2,
                                contentDescription = null,
                                modifier = Modifier.size(20.dp),
                            )
                            Spacer(modifier = Modifier.width(8.dp))
                            Text("Xem & in tem kiểm định")
                        }
                    }
                    OutlinedButton(
                        onClick = onResumeScanning,
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 48.dp),
                        shape = RoundedCornerShape(12.dp),
                    ) {
                        Text("Quét máy khác")
                    }
                }

                is ScannerLookupState.PublicQrDetected -> {
                    ResultNoticeBanner(
                        icon = Icons.Outlined.WarningAmber,
                        message = "Đây là tem QR truy xuất công khai. Quét mã vạch IMEI hoặc nhập mã phiếu trên máy để xem lại và in tem kiểm định.",
                        isError = false,
                    )
                    OutlinedButton(
                        onClick = onResumeScanning,
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 48.dp),
                        shape = RoundedCornerShape(12.dp),
                    ) {
                        Text("Quét lại")
                    }
                }

                is ScannerLookupState.NotFound -> {
                    ResultNoticeBanner(
                        icon = Icons.Outlined.Search,
                        message = "Chưa tìm thấy hồ sơ tiếp nhận khớp với mã \"${lookup.code}\". Hãy kiểm tra máy đã được tiếp nhận tại quầy hay chưa.",
                        isError = false,
                    )
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        OutlinedButton(
                            onClick = onResumeScanning,
                            modifier = Modifier
                                .weight(1f)
                                .heightIn(min = 48.dp),
                            shape = RoundedCornerShape(12.dp),
                        ) {
                            Text("Quét lại")
                        }
                        FilledTonalButton(
                            onClick = { onSearchInQueue(lookup.code) },
                            modifier = Modifier
                                .weight(1f)
                                .heightIn(min = 48.dp),
                            shape = RoundedCornerShape(12.dp),
                        ) {
                            Text("Tìm trong hàng đợi")
                        }
                    }
                }

                is ScannerLookupState.Error -> {
                    ResultNoticeBanner(
                        icon = Icons.Outlined.ErrorOutline,
                        message = lookup.message,
                        isError = true,
                    )
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        OutlinedButton(
                            onClick = onResumeScanning,
                            modifier = Modifier
                                .weight(1f)
                                .heightIn(min = 48.dp),
                            shape = RoundedCornerShape(12.dp),
                        ) {
                            Text("Quét lại")
                        }
                        Button(
                            onClick = onRetryLookup,
                            modifier = Modifier
                                .weight(1f)
                                .heightIn(min = 48.dp),
                            shape = RoundedCornerShape(12.dp),
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.Refresh,
                                contentDescription = null,
                                modifier = Modifier.size(18.dp),
                            )
                            Spacer(modifier = Modifier.width(6.dp))
                            Text("Thử lại")
                        }
                    }
                }

                ScannerLookupState.Idle -> Unit
            }
        }
    }
}

@Composable
private fun MatchedDeviceSummary(
    device: DeviceListItemDto,
    apiBaseUrl: String,
) {
    val modelHeadline = DeviceUiFormatters.formatModelHeadline(
        brand = device.deviceModel.brand,
        modelName = device.deviceModel.modelName,
        storageCapacity = device.deviceModel.storageCapacity,
    )
    val thumbUrl = DeviceRepository.resolveMediaUrl(apiBaseUrl, device.thumbnailUrl)
    val isTablet = device.deviceModel.deviceType.equals("TABLET", ignoreCase = true)
    val fallbackIcon = if (isTablet) Icons.Outlined.TabletAndroid else Icons.Outlined.Smartphone

    Surface(
        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.6f),
        shape = RoundedCornerShape(14.dp),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(
            modifier = Modifier.padding(12.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Box(
                modifier = Modifier
                    .size(56.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(MaterialTheme.colorScheme.surface),
                contentAlignment = Alignment.Center,
            ) {
                if (thumbUrl.isNullOrBlank()) {
                    Icon(
                        imageVector = fallbackIcon,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                } else {
                    SubcomposeAsyncImage(
                        model = thumbUrl,
                        contentDescription = modelHeadline,
                        contentScale = ContentScale.Crop,
                        modifier = Modifier.fillMaxSize(),
                        error = {
                            Icon(
                                imageVector = fallbackIcon,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        },
                    )
                }
            }

            Column(
                modifier = Modifier.weight(1f),
                verticalArrangement = Arrangement.spacedBy(2.dp),
            ) {
                Text(
                    text = modelHeadline,
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
                val meta = buildList {
                    add(device.receiptCode)
                    device.color?.takeIf { it.isNotBlank() }?.let { add(it) }
                }.joinToString(" · ")
                Text(
                    text = meta,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Icon(
                        imageVector = Icons.Outlined.CheckCircleOutline,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.size(15.dp),
                    )
                    Text(
                        text = DeviceUiFormatters.statusLabel(device.status),
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.primary,
                    )
                }
            }
        }
    }
}

@Composable
private fun ResultNoticeBanner(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    message: String,
    isError: Boolean,
) {
    val bg = if (isError) {
        MaterialTheme.colorScheme.errorContainer
    } else {
        MaterialTheme.colorScheme.surfaceVariant
    }
    val fg = if (isError) {
        MaterialTheme.colorScheme.onErrorContainer
    } else {
        MaterialTheme.colorScheme.onSurfaceVariant
    }
    Surface(
        color = bg,
        shape = RoundedCornerShape(12.dp),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(
            modifier = Modifier.padding(12.dp),
            verticalAlignment = Alignment.Top,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Icon(
                imageVector = icon,
                contentDescription = null,
                tint = fg,
                modifier = Modifier.size(18.dp),
            )
            Text(
                text = message,
                style = MaterialTheme.typography.bodyMedium,
                color = fg,
            )
        }
    }
}

@Composable
private fun CameraPermissionFallback(
    permanentlyDenied: Boolean,
    onRequestPermission: () -> Unit,
    onOpenAppSettings: () -> Unit,
    onOpenManualDialog: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Box(
        modifier = modifier
            .background(MaterialTheme.colorScheme.background)
            .padding(24.dp),
        contentAlignment = Alignment.Center,
    ) {
        Surface(
            color = MaterialTheme.colorScheme.surface,
            shape = RoundedCornerShape(20.dp),
            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Column(
                modifier = Modifier.padding(20.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Icon(
                    imageVector = Icons.Outlined.CameraAlt,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(40.dp),
                )
                Text(
                    text = "Cần quyền truy cập máy ảnh",
                    style = MaterialTheme.typography.titleLarge,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                Text(
                    text = if (permanentlyDenied) {
                        "Quyền máy ảnh đang bị tắt trong cài đặt thiết bị. Hãy mở Cài đặt để cấp quyền quét IMEI/OCR."
                    } else {
                        "Ứng dụng sử dụng máy ảnh để quét mã vạch, mã QR và đọc số IMEI trực tiếp trên thiết bị."
                    },
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Button(
                    onClick = if (permanentlyDenied) onOpenAppSettings else onRequestPermission,
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(min = 48.dp),
                    shape = RoundedCornerShape(12.dp),
                ) {
                    Text(if (permanentlyDenied) "Mở cài đặt ứng dụng" else "Cấp quyền máy ảnh")
                }
                OutlinedButton(
                    onClick = onOpenManualDialog,
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(min = 48.dp),
                    shape = RoundedCornerShape(12.dp),
                ) {
                    Text("Nhập IMEI thủ công")
                }
            }
        }
    }
}

@Composable
private fun ManualLookupDialog(
    query: String,
    errorMessage: String?,
    onQueryChange: (String) -> Unit,
    onDismiss: () -> Unit,
    onSubmit: () -> Unit,
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Tra cứu IMEI hoặc mã phiếu") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(
                    text = "Nhập 15 chữ số IMEI, số Serial hoặc mã phiếu tiếp nhận để mở nhanh hồ sơ.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                OutlinedTextField(
                    value = query,
                    onValueChange = onQueryChange,
                    singleLine = true,
                    label = { Text("IMEI / Mã phiếu") },
                    placeholder = { Text("VD: 353912345678901") },
                    isError = !errorMessage.isNullOrBlank(),
                    supportingText = errorMessage?.let { msg -> { Text(msg) } },
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                    keyboardActions = KeyboardActions(onSearch = { onSubmit() }),
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        },
        confirmButton = {
            Button(
                onClick = onSubmit,
                modifier = Modifier.heightIn(min = 48.dp),
            ) {
                Text("Tra cứu")
            }
        },
        dismissButton = {
            TextButton(
                onClick = onDismiss,
                modifier = Modifier.heightIn(min = 48.dp),
            ) {
                Text("Đóng")
            }
        },
    )
}

private tailrec fun Context.findActivity(): Activity? = when (this) {
    is Activity -> this
    is ContextWrapper -> baseContext.findActivity()
    else -> null
}

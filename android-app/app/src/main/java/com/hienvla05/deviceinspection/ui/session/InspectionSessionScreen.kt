package com.hienvla05.deviceinspection.ui.session

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.automirrored.outlined.FactCheck
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.hienvla05.deviceinspection.data.remote.dto.DeviceDetailDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceImageItemDto
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.ui.common.DeviceUiFormatters
import com.hienvla05.deviceinspection.ui.common.KeyValueMetaRow
import com.hienvla05.deviceinspection.ui.common.NetworkPhotoBox
import com.hienvla05.deviceinspection.ui.common.SemanticStatusPill
import com.hienvla05.deviceinspection.ui.common.SemanticTone
import com.hienvla05.deviceinspection.ui.common.ZoomableImageDialog
import java.math.BigDecimal

private val FOUR_ANGLE_ORDER = listOf("FRONT", "BACK", "LEFT_EDGE", "RIGHT_EDGE")

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun InspectionSessionScreen(
    uiState: InspectionSessionUiState,
    onNavigateBack: () -> Unit,
    onOpenChecklist: (String) -> Unit,
    onRetry: () -> Unit,
    onRefresh: () -> Unit = onRetry,
    onJustLockedNoticeConsumed: () -> Unit = {},
) {
    val snackbarHostState = remember { SnackbarHostState() }
    var copiedNotice by remember { mutableStateOf<String?>(null) }
    var previewPhoto by remember { mutableStateOf<Pair<String, String>?>(null) }

    LaunchedEffect(uiState.justLockedNow) {
        if (uiState.justLockedNow) {
            onJustLockedNoticeConsumed()
            snackbarHostState.showSnackbar("Đã nhận máy kiểm định")
        }
    }

    LaunchedEffect(copiedNotice) {
        val msg = copiedNotice
        if (!msg.isNullOrBlank()) {
            snackbarHostState.showSnackbar(msg)
            copiedNotice = null
        }
    }

    val detail = uiState.detail
    val canStartChecklist = detail != null &&
        detail.latestInspection == null &&
        detail.status == DeviceRepository.STATUS_INSPECTING

    Scaffold(
        snackbarHost = { SnackbarHost(hostState = snackbarHostState) },
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.surface,
                ),
                navigationIcon = {
                    IconButton(
                        onClick = onNavigateBack,
                        modifier = Modifier.size(48.dp),
                    ) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Outlined.ArrowBack,
                            contentDescription = "Quay lại hàng đợi",
                        )
                    }
                },
                title = {
                    Text(
                        text = detail?.receiptCode ?: "Hồ sơ đang kiểm định",
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                },
            )
        },
        bottomBar = {
            if (canStartChecklist) {
                Surface(
                    color = MaterialTheme.colorScheme.surface,
                    tonalElevation = 2.dp,
                    shadowElevation = 6.dp,
                ) {
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .navigationBarsPadding()
                            .padding(horizontal = 16.dp, vertical = 12.dp),
                    ) {
                        Button(
                            onClick = { onOpenChecklist(detail.deviceId) },
                            shape = RoundedCornerShape(12.dp),
                            modifier = Modifier
                                .fillMaxWidth()
                                .heightIn(min = 52.dp),
                        ) {
                            Icon(
                                imageVector = Icons.AutoMirrored.Outlined.FactCheck,
                                contentDescription = null,
                                modifier = Modifier.size(20.dp),
                            )
                            Spacer(modifier = Modifier.width(8.dp))
                            Text("Bắt đầu chấm 25 hạng mục")
                        }
                    }
                }
            }
        },
    ) { innerPadding ->
        PullToRefreshBox(
            isRefreshing = uiState.isRefreshing,
            onRefresh = onRefresh,
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .consumeWindowInsets(innerPadding),
        ) {
            when {
                uiState.isLoading && detail == null -> {
                    Box(
                        modifier = Modifier.fillMaxSize(),
                        contentAlignment = Alignment.Center,
                    ) {
                        CircularProgressIndicator()
                    }
                }
                uiState.errorMessage != null && detail == null -> {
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
                            modifier = Modifier.size(38.dp),
                        )
                        Spacer(modifier = Modifier.height(10.dp))
                        Text(
                            text = uiState.errorMessage,
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        Spacer(modifier = Modifier.height(14.dp))
                        OutlinedButton(
                            onClick = onRetry,
                            modifier = Modifier.heightIn(min = 48.dp),
                        ) {
                            Text("Thử lại")
                        }
                    }
                }
                detail != null -> {
                    SessionDetailBody(
                        detail = detail,
                        apiBaseUrl = uiState.apiBaseUrl,
                        onCopied = { copiedNotice = it },
                        onPreviewPhoto = { url, title -> previewPhoto = url to title },
                    )
                }
            }
        }
    }

    previewPhoto?.let { (url, title) ->
        ZoomableImageDialog(
            imageUrl = url,
            title = title,
            onDismiss = { previewPhoto = null },
        )
    }
}

@Composable
private fun SessionDetailBody(
    detail: DeviceDetailDto,
    apiBaseUrl: String,
    onCopied: (String) -> Unit,
    onPreviewPhoto: (String, String) -> Unit,
) {
    val modelHeadline = DeviceUiFormatters.formatModelHeadline(
        brand = detail.deviceModel.brand,
        modelName = detail.deviceModel.modelName,
        storageCapacity = detail.deviceModel.storageCapacity,
    )
    val cornerImages = FOUR_ANGLE_ORDER.mapNotNull { angle ->
        detail.images.firstOrNull { it.imageType == angle }
    }
    val localizedColor = DeviceUiFormatters.localizeColorName(detail.color)

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 14.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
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
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.Top,
                ) {
                    Text(
                        text = modelHeadline,
                        style = MaterialTheme.typography.titleLarge,
                        color = MaterialTheme.colorScheme.onSurface,
                        modifier = Modifier.weight(1f),
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                    SemanticStatusPill(
                        text = DeviceUiFormatters.statusLabel(detail.status),
                        tone = when (detail.status) {
                            DeviceRepository.STATUS_INSPECTING -> SemanticTone.INFO
                            DeviceRepository.STATUS_RETURNED_TO_SELLER -> SemanticTone.ERROR
                            else -> SemanticTone.SUCCESS
                        },
                    )
                }

                HorizontalDivider()

                KeyValueMetaRow(
                    label = "Mã phiếu",
                    value = detail.receiptCode,
                    isMono = true,
                    copyValue = detail.receiptCode,
                    copyLabel = "mã phiếu",
                    onCopied = onCopied,
                )
                KeyValueMetaRow(
                    label = "Loại thiết bị",
                    value = DeviceUiFormatters.deviceTypeLabel(detail.deviceModel.deviceType),
                )
                KeyValueMetaRow(
                    label = "IMEI 1",
                    value = detail.imei1,
                    isMono = true,
                    copyValue = detail.imei1,
                    copyLabel = "IMEI 1",
                    onCopied = onCopied,
                )
                detail.imei2?.takeIf { it.isNotBlank() }?.let { imei2 ->
                    KeyValueMetaRow(
                        label = "IMEI 2",
                        value = imei2,
                        isMono = true,
                        copyValue = imei2,
                        copyLabel = "IMEI 2",
                        onCopied = onCopied,
                    )
                }
                detail.serialNumber?.takeIf { it.isNotBlank() }?.let { serial ->
                    KeyValueMetaRow(
                        label = "Số Serial",
                        value = serial,
                        isMono = true,
                        copyValue = serial,
                        copyLabel = "Số Serial",
                        onCopied = onCopied,
                    )
                }
                if (localizedColor.isNotEmpty()) {
                    KeyValueMetaRow(
                        label = "Màu sắc",
                        value = localizedColor,
                    )
                }
                detail.accessoriesNote?.takeIf { it.isNotBlank() }?.let { acc ->
                    KeyValueMetaRow(
                        label = "Phụ kiện đi kèm",
                        value = acc,
                    )
                }
                detail.initialConditionNote?.takeIf { it.isNotBlank() }?.let { cond ->
                    KeyValueMetaRow(
                        label = "Ngoại quan tiếp nhận",
                        value = cond,
                    )
                }
            }
        }

        if (cornerImages.isNotEmpty()) {
            Surface(
                color = MaterialTheme.colorScheme.surface,
                shape = RoundedCornerShape(16.dp),
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Text(
                        text = "Ảnh ngoại quan 4 góc tiếp nhận",
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                    val rows = cornerImages.chunked(2)
                    rows.forEach { pair ->
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(10.dp),
                        ) {
                            pair.forEach { image ->
                                CornerPhotoTile(
                                    image = image,
                                    apiBaseUrl = apiBaseUrl,
                                    onClickZoom = onPreviewPhoto,
                                    modifier = Modifier.weight(1f),
                                )
                            }
                            if (pair.size == 1) {
                                Spacer(modifier = Modifier.weight(1f))
                            }
                        }
                    }
                }
            }
        }

        val submitted = detail.latestInspection
        if (submitted != null) {
            val hasReplacements = detail.replacements.isNotEmpty() ||
                runCatching { BigDecimal(submitted.totalReplacementCost) > BigDecimal.ZERO }
                    .getOrDefault(false)
            val gradeCapHint = DeviceUiFormatters.gradeCapExplanationVi(
                score = submitted.overallScore,
                grade = submitted.overallGrade,
                hasReplacements = hasReplacements,
            )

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
                        text = "Kết quả kiểm định đã nộp",
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                    KeyValueMetaRow(
                        label = "Điểm & Phân hạng",
                        value = "${submitted.overallScore}/100 · ${DeviceUiFormatters.gradeLabel(submitted.overallGrade)}",
                    )
                    if (gradeCapHint != null) {
                        Text(
                            text = gradeCapHint,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    submitted.suggestedPrice?.let { price ->
                        KeyValueMetaRow(
                            label = "Giá thu mua đề xuất",
                            value = DeviceUiFormatters.formatVnd(price),
                        )
                    }
                    KeyValueMetaRow(
                        label = "Chi phí linh kiện dự kiến",
                        value = DeviceUiFormatters.formatVnd(submitted.totalReplacementCost),
                    )
                    Text(
                        text = if (submitted.overallGrade.equals("REJECTED", ignoreCase = true)) {
                            "Thiết bị không đạt chuẩn thu mua và đã chuyển sang hoàn trả khách."
                        } else {
                            "Phiếu kiểm định đã lưu trên hệ thống, đang chờ nhân viên quầy thỏa thuận giá với khách."
                        },
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
    }
}

@Composable
private fun CornerPhotoTile(
    image: DeviceImageItemDto,
    apiBaseUrl: String,
    onClickZoom: (String, String) -> Unit,
    modifier: Modifier = Modifier,
) {
    val label = DeviceUiFormatters.imageAngleLabel(image.imageType)
    val fullUrl = DeviceRepository.resolveMediaUrl(apiBaseUrl, image.imageUrl)

    Column(
        modifier = modifier,
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        NetworkPhotoBox(
            imageUrl = fullUrl,
            contentDescription = "Ảnh $label",
            emptyMessage = "Chưa có ảnh $label",
            onClickZoom = { validUrl -> onClickZoom(validUrl, "Ảnh $label") },
            modifier = Modifier
                .fillMaxWidth()
                .aspectRatio(4f / 3f),
        )
        Text(
            text = label,
            style = MaterialTheme.typography.labelMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

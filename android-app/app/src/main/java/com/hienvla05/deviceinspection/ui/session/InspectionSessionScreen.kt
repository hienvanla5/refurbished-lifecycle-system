package com.hienvla05.deviceinspection.ui.session

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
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
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.CheckCircleOutline
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.ImageNotSupported
import androidx.compose.material.icons.outlined.LockClock
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import coil.compose.SubcomposeAsyncImage
import com.hienvla05.deviceinspection.data.remote.dto.DeviceDetailDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceImageItemDto
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.ui.common.DeviceUiFormatters

private val FOUR_ANGLE_ORDER = listOf("FRONT", "BACK", "LEFT_EDGE", "RIGHT_EDGE")

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun InspectionSessionScreen(
    uiState: InspectionSessionUiState,
    onNavigateBack: () -> Unit,
    onOpenChecklist: (String) -> Unit,
    onRetry: () -> Unit,
) {
    Scaffold(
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
                        text = uiState.detail?.receiptCode ?: "Hồ sơ đang kiểm định",
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                },
                actions = {
                    IconButton(
                        onClick = onRetry,
                        modifier = Modifier.size(48.dp),
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.Refresh,
                            contentDescription = "Tải lại hồ sơ",
                        )
                    }
                },
            )
        },
    ) { innerPadding ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .consumeWindowInsets(innerPadding),
        ) {
            when {
                uiState.isLoading && uiState.detail == null -> {
                    Box(
                        modifier = Modifier.fillMaxSize(),
                        contentAlignment = Alignment.Center,
                    ) {
                        CircularProgressIndicator()
                    }
                }
                uiState.errorMessage != null && uiState.detail == null -> {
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
                uiState.detail != null -> {
                    SessionDetailBody(
                        detail = uiState.detail,
                        apiBaseUrl = uiState.apiBaseUrl,
                        justLockedNow = uiState.justLockedNow,
                        onOpenChecklist = { onOpenChecklist(uiState.detail.deviceId) },
                        onNavigateBack = onNavigateBack,
                    )
                }
            }
        }
    }
}

@Composable
private fun SessionDetailBody(
    detail: DeviceDetailDto,
    apiBaseUrl: String,
    justLockedNow: Boolean,
    onOpenChecklist: () -> Unit,
    onNavigateBack: () -> Unit,
) {
    val modelHeadline = DeviceUiFormatters.formatModelHeadline(
        brand = detail.deviceModel.brand,
        modelName = detail.deviceModel.modelName,
        storageCapacity = detail.deviceModel.storageCapacity,
    )
    val cornerImages = FOUR_ANGLE_ORDER.mapNotNull { angle ->
        detail.images.firstOrNull { it.imageType == angle }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Surface(
            color = MaterialTheme.colorScheme.primaryContainer,
            shape = RoundedCornerShape(16.dp),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Row(
                modifier = Modifier.padding(14.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Icon(
                    imageVector = if (justLockedNow) {
                        Icons.Outlined.CheckCircleOutline
                    } else {
                        Icons.Outlined.LockClock
                    },
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onPrimaryContainer,
                    modifier = Modifier.size(26.dp),
                )
                Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text(
                        text = if (justLockedNow) {
                            "Đã khóa nhận kiểm định thành công"
                        } else {
                            "Thiết bị đang trong phiên kiểm định"
                        },
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onPrimaryContainer,
                    )
                    Text(
                        text = "Trạng thái hiện tại: ${DeviceUiFormatters.statusLabel(detail.status)} · Máy đã được giữ riêng để tránh kiểm trùng.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onPrimaryContainer.copy(alpha = 0.88f),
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
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text(
                    text = modelHeadline,
                    style = MaterialTheme.typography.titleLarge,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                InfoRow(label = "Mã phiếu tiếp nhận", value = detail.receiptCode, isMono = true)
                InfoRow(label = "Loại thiết bị", value = DeviceUiFormatters.deviceTypeLabel(detail.deviceModel.deviceType))
                InfoRow(label = "IMEI 1", value = detail.imei1, isMono = true)
                detail.imei2?.takeIf { it.isNotBlank() }?.let {
                    InfoRow(label = "IMEI 2", value = it, isMono = true)
                }
                detail.serialNumber?.takeIf { it.isNotBlank() }?.let {
                    InfoRow(label = "Số Serial", value = it, isMono = true)
                }
                detail.color?.takeIf { it.isNotBlank() }?.let {
                    InfoRow(label = "Màu sắc", value = it)
                }
                detail.accessoriesNote?.takeIf { it.isNotBlank() }?.let {
                    InfoRow(label = "Phụ kiện đi kèm", value = it)
                }
                detail.initialConditionNote?.takeIf { it.isNotBlank() }?.let {
                    InfoRow(label = "Ngoại quan lúc tiếp nhận", value = it)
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
                val submitted = detail.latestInspection
                if (submitted != null) {
                    Text(
                        text = "Kết quả kiểm định đã nộp",
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                    InfoRow(
                        label = "Điểm & Phân hạng",
                        value = "${submitted.overallScore}/100 · ${DeviceUiFormatters.gradeLabel(submitted.overallGrade)}",
                    )
                    submitted.suggestedPrice?.let { price ->
                        InfoRow(
                            label = "Giá thu mua đề xuất",
                            value = DeviceUiFormatters.formatVnd(price),
                        )
                    }
                    InfoRow(
                        label = "Chi phí linh kiện dự kiến",
                        value = DeviceUiFormatters.formatVnd(submitted.totalReplacementCost),
                    )
                    Text(
                        text = if (submitted.overallGrade.equals("REJECTED", ignoreCase = true)) {
                            "Thiết bị không đạt chuẩn thu mua và đã chuyển sang trạng thái hoàn trả khách."
                        } else {
                            "Phiếu kiểm định đã lưu lên hệ thống, đang chờ nhân viên quầy thỏa thuận giá với khách."
                        },
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Button(
                        onClick = onNavigateBack,
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 48.dp),
                        shape = RoundedCornerShape(12.dp),
                    ) {
                        Text("Quay lại hàng đợi kiểm định")
                    }
                } else {
                    Text(
                        text = "Bước tiếp theo: Chấm 25 hạng mục phần cứng",
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                    Text(
                        text = "Đánh giá chi tiết 25 hạng mục kỹ thuật, chụp ảnh lỗi và chọn linh kiện kho tương thích ngay trên điện thoại.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    if (detail.status == DeviceRepository.STATUS_INSPECTING) {
                        Button(
                            onClick = onOpenChecklist,
                            modifier = Modifier
                                .fillMaxWidth()
                                .heightIn(min = 48.dp),
                            shape = RoundedCornerShape(12.dp),
                        ) {
                            Text("Bắt đầu chấm 25 hạng mục")
                        }
                    }
                    OutlinedButton(
                        onClick = onNavigateBack,
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 48.dp),
                        shape = RoundedCornerShape(12.dp),
                    ) {
                        Text("Quay lại hàng đợi kiểm định")
                    }
                }
            }
        }
    }
}

@Composable
private fun InfoRow(
    label: String,
    value: String,
    isMono: Boolean = false,
) {
    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(2.dp),
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.labelMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Text(
            text = value,
            style = if (isMono) {
                MaterialTheme.typography.bodyMedium.copy(fontFamily = FontFamily.Monospace)
            } else {
                MaterialTheme.typography.bodyMedium
            },
            color = MaterialTheme.colorScheme.onSurface,
        )
    }
}

@Composable
private fun CornerPhotoTile(
    image: DeviceImageItemDto,
    apiBaseUrl: String,
    modifier: Modifier = Modifier,
) {
    val label = DeviceUiFormatters.imageAngleLabel(image.imageType)
    val fullUrl = DeviceRepository.resolveMediaUrl(apiBaseUrl, image.imageUrl)

    Column(
        modifier = modifier,
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .aspectRatio(4f / 3f)
                .clip(RoundedCornerShape(12.dp))
                .background(MaterialTheme.colorScheme.surfaceVariant),
            contentAlignment = Alignment.Center,
        ) {
            SubcomposeAsyncImage(
                model = fullUrl,
                contentDescription = "Ảnh $label",
                contentScale = ContentScale.Crop,
                modifier = Modifier.fillMaxSize(),
                loading = {
                    Box(contentAlignment = Alignment.Center) {
                        CircularProgressIndicator(
                            modifier = Modifier.size(20.dp),
                            strokeWidth = 2.dp,
                        )
                    }
                },
                error = {
                    Box(contentAlignment = Alignment.Center) {
                        Icon(
                            imageVector = Icons.Outlined.ImageNotSupported,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.size(24.dp),
                        )
                    }
                },
            )
        }
        Text(
            text = label,
            style = MaterialTheme.typography.labelMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

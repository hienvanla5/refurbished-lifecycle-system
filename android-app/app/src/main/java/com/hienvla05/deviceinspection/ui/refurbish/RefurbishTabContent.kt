package com.hienvla05.deviceinspection.ui.refurbish

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Build
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.ContentCopy
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Inventory2
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.Smartphone
import androidx.compose.material.icons.outlined.TabletAndroid
import androidx.compose.material.icons.outlined.Verified
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import coil.compose.SubcomposeAsyncImage
import com.hienvla05.deviceinspection.data.remote.dto.DeviceListItemDto
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.ui.common.DeviceUiFormatters
import com.hienvla05.deviceinspection.ui.common.OfflineBannerStrip
import com.hienvla05.deviceinspection.ui.common.SemanticStatusPill
import com.hienvla05.deviceinspection.ui.common.SemanticTone
import com.hienvla05.deviceinspection.ui.common.copyTextToClipboard

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun RefurbishTabContent(
    uiState: RefurbishUiState,
    isOfflineSession: Boolean = false,
    onSearchQueryChange: (String) -> Unit,
    onSubmitSearch: () -> Unit,
    onClearSearch: () -> Unit,
    onRefresh: () -> Unit,
    onLoadMore: () -> Unit,
    onOpenDevice: (DeviceListItemDto) -> Unit,
    onCopiedNotice: (String) -> Unit = {},
    // Giữ tham số mặc định để tương thích ngược với caller cũ
    onDismissSheet: () -> Unit = {},
    onRetryDetail: () -> Unit = {},
    onToggleReplacement: (String) -> Unit = {},
    onCompletionNoteChange: (String) -> Unit = {},
    onRequestConfirmComplete: () -> Unit = {},
    onDismissConfirmDialog: () -> Unit = {},
    onConfirmComplete: () -> Unit = {},
    modifier: Modifier = Modifier,
) {
    val keyboardController = LocalSoftwareKeyboardController.current

    Column(modifier = modifier.fillMaxSize()) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 10.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            if (isOfflineSession) {
                OfflineBannerStrip(
                    message = "Đang ngoại tuyến · Kết nối mạng để cập nhật tiến độ thay linh kiện.",
                )
            }

            OutlinedTextField(
                value = uiState.searchQuery,
                onValueChange = onSearchQueryChange,
                modifier = Modifier.fillMaxWidth(),
                singleLine = true,
                placeholder = {
                    Text(
                        text = "Tìm IMEI, Serial, mã phiếu...",
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                },
                leadingIcon = {
                    Icon(imageVector = Icons.Outlined.Search, contentDescription = null)
                },
                trailingIcon = {
                    if (uiState.searchQuery.isNotEmpty()) {
                        IconButton(
                            onClick = onClearSearch,
                            modifier = Modifier.size(48.dp),
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.Close,
                                contentDescription = "Xóa từ khóa tìm kiếm",
                            )
                        }
                    }
                },
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                keyboardActions = KeyboardActions(
                    onSearch = {
                        keyboardController?.hide()
                        onSubmitSearch()
                    },
                ),
                shape = RoundedCornerShape(14.dp),
            )
        }

        PullToRefreshBox(
            isRefreshing = uiState.isRefreshing,
            onRefresh = onRefresh,
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth(),
        ) {
            when {
                uiState.isLoading && uiState.devices.isEmpty() -> {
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
                                text = "Đang tải danh sách máy thay linh kiện...",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }
                uiState.errorMessage != null && uiState.devices.isEmpty() -> {
                    RefurbishStatePlaceholder(
                        icon = Icons.Outlined.ErrorOutline,
                        title = "Không thể tải danh sách",
                        message = uiState.errorMessage,
                        actionLabel = "Thử lại",
                        onAction = onRefresh,
                        isError = true,
                    )
                }
                uiState.devices.isEmpty() -> {
                    val hasSearch = uiState.searchQuery.isNotBlank()
                    RefurbishStatePlaceholder(
                        icon = Icons.Outlined.Inventory2,
                        title = if (hasSearch) {
                            "Không tìm thấy thiết bị phù hợp"
                        } else {
                            "Chưa có máy cần thay linh kiện"
                        },
                        message = if (hasSearch) {
                            "Kiểm tra lại chuỗi IMEI, số Serial hoặc mã phiếu vừa nhập."
                        } else {
                            "Các máy đã được Quản trị viên duyệt xuất kho linh kiện sẽ xuất hiện tại đây."
                        },
                        actionLabel = if (hasSearch) "Xóa tìm kiếm" else "Tải lại",
                        onAction = if (hasSearch) onClearSearch else onRefresh,
                        isError = false,
                    )
                }
                else -> {
                    LazyColumn(
                        modifier = Modifier.fillMaxSize(),
                        contentPadding = PaddingValues(
                            start = 16.dp,
                            end = 16.dp,
                            top = 4.dp,
                            bottom = 32.dp,
                        ),
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        items(uiState.devices, key = { it.deviceId }) { device ->
                            RefurbishDeviceCard(
                                device = device,
                                progress = uiState.progressByDeviceId[device.deviceId],
                                apiBaseUrl = uiState.apiBaseUrl,
                                onOpen = { onOpenDevice(device) },
                                onCopiedNotice = onCopiedNotice,
                            )
                        }
                        if (uiState.currentPage < uiState.totalPages) {
                            item(key = "refurbish_load_more") {
                                OutlinedButton(
                                    onClick = onLoadMore,
                                    enabled = !uiState.isLoadingMore,
                                    shape = RoundedCornerShape(12.dp),
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .heightIn(min = 48.dp),
                                ) {
                                    if (uiState.isLoadingMore) {
                                        CircularProgressIndicator(
                                            modifier = Modifier.size(16.dp),
                                            strokeWidth = 2.dp,
                                        )
                                        Spacer(modifier = Modifier.width(8.dp))
                                        Text("Đang tải thêm...")
                                    } else {
                                        Text("Tải thêm thiết bị")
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

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun RefurbishDeviceCard(
    device: DeviceListItemDto,
    progress: RefurbishDeviceProgress?,
    apiBaseUrl: String,
    onOpen: () -> Unit,
    onCopiedNotice: (String) -> Unit,
) {
    val context = LocalContext.current
    val headline = DeviceUiFormatters.formatModelHeadline(
        brand = device.deviceModel.brand,
        modelName = device.deviceModel.modelName,
        storageCapacity = device.deviceModel.storageCapacity,
    )
    val thumbUrl = DeviceRepository.resolveMediaUrl(apiBaseUrl, device.thumbnailUrl)
    val fallbackIcon = if (device.deviceModel.deviceType.equals("TABLET", ignoreCase = true)) {
        Icons.Outlined.TabletAndroid
    } else {
        Icons.Outlined.Smartphone
    }

    val localizedColor = DeviceUiFormatters.localizeColorName(device.color)
    val secondaryMeta = buildList {
        add(device.receiptCode)
        if (localizedColor.isNotEmpty()) add(localizedColor)
    }.joinToString(" · ")

    val isAllCompleted = progress?.isAllCompleted == true
    val totalParts = progress?.totalReplacements ?: device.replacementCount
    val pendingParts = progress?.pendingReplacements ?: device.replacementCount
    val effectiveScore = progress?.latestScore ?: device.latestScore
    val effectiveGrade = progress?.latestGrade ?: device.latestGrade
    val gradeCapHint = DeviceUiFormatters.gradeCapExplanationVi(
        score = effectiveScore,
        grade = effectiveGrade,
        hasReplacements = totalParts > 0,
    )

    Surface(
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(16.dp),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.Top,
            ) {
                Box(
                    modifier = Modifier
                        .size(64.dp)
                        .clip(RoundedCornerShape(12.dp))
                        .background(MaterialTheme.colorScheme.surfaceVariant),
                    contentAlignment = Alignment.Center,
                ) {
                    if (thumbUrl != null) {
                        SubcomposeAsyncImage(
                            model = thumbUrl,
                            contentDescription = headline,
                            contentScale = ContentScale.Crop,
                            modifier = Modifier.fillMaxSize(),
                            loading = {
                                Icon(
                                    imageVector = fallbackIcon,
                                    contentDescription = null,
                                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                                    modifier = Modifier.size(26.dp),
                                )
                            },
                            error = {
                                Icon(
                                    imageVector = fallbackIcon,
                                    contentDescription = null,
                                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                                    modifier = Modifier.size(28.dp),
                                )
                            },
                        )
                    } else {
                        Icon(
                            imageVector = fallbackIcon,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.size(28.dp),
                        )
                    }
                }

                Column(
                    modifier = Modifier.weight(1f),
                    verticalArrangement = Arrangement.spacedBy(4.dp),
                ) {
                    Text(
                        text = headline,
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                    Text(
                        text = secondaryMeta,
                        style = MaterialTheme.typography.bodySmall.copy(
                            fontFamily = FontFamily.Monospace,
                        ),
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp),
                        modifier = Modifier
                            .clip(RoundedCornerShape(6.dp))
                            .clickable {
                                copyTextToClipboard(context, "IMEI", device.imei1)
                                onCopiedNotice("Đã sao chép IMEI ${device.imei1}")
                            }
                            .padding(vertical = 2.dp),
                    ) {
                        Text(
                            text = "IMEI: ${device.imei1}",
                            style = MaterialTheme.typography.bodyMedium.copy(
                                fontFamily = FontFamily.Monospace,
                            ),
                            color = MaterialTheme.colorScheme.onSurface,
                            maxLines = 1,
                        )
                        Icon(
                            imageVector = Icons.Outlined.ContentCopy,
                            contentDescription = "Sao chép IMEI",
                            tint = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.size(14.dp),
                        )
                    }
                }
            }

            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                if (progress != null && progress.isAllCompleted) {
                    SemanticStatusPill(
                        text = "Đã lắp xong ${progress.completedReplacements}/${progress.totalReplacements} · Chờ khóa",
                        tone = SemanticTone.SUCCESS,
                        icon = Icons.Outlined.Verified,
                    )
                } else {
                    val label = if (pendingParts > 0) {
                        "Cần thay $pendingParts linh kiện"
                    } else {
                        "Đang thay linh kiện"
                    }
                    SemanticStatusPill(
                        text = label,
                        tone = SemanticTone.WARNING,
                    )
                }

                if (effectiveScore != null) {
                    val gradeText = DeviceUiFormatters.gradeShortLabel(effectiveGrade)
                    SemanticStatusPill(
                        text = "$effectiveScore/100 · $gradeText",
                        tone = SemanticTone.INFO,
                    )
                }
            }

            if (gradeCapHint != null) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Icon(
                        imageVector = Icons.Outlined.Info,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.size(14.dp),
                    )
                    Text(
                        text = gradeCapHint,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }

            if (isAllCompleted) {
                OutlinedButton(
                    onClick = onOpen,
                    shape = RoundedCornerShape(12.dp),
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(min = 48.dp),
                ) {
                    Text("Xem chi tiết")
                }
            } else {
                Button(
                    onClick = onOpen,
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
                    Text("Xác nhận thay linh kiện")
                }
            }
        }
    }
}

@Composable
private fun RefurbishStatePlaceholder(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    title: String,
    message: String,
    actionLabel: String,
    onAction: () -> Unit,
    isError: Boolean,
) {
    Box(
        modifier = Modifier
            .fillMaxSize()
            .padding(24.dp),
        contentAlignment = Alignment.Center,
    ) {
        Surface(
            color = MaterialTheme.colorScheme.surface,
            shape = RoundedCornerShape(16.dp),
            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Column(
                modifier = Modifier.padding(20.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Icon(
                    imageVector = icon,
                    contentDescription = null,
                    tint = if (isError) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(36.dp),
                )
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                Text(
                    text = message,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(modifier = Modifier.height(4.dp))
                OutlinedButton(
                    onClick = onAction,
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Icon(
                        imageVector = Icons.Outlined.Refresh,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp),
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                    Text(actionLabel)
                }
            }
        }
    }
}

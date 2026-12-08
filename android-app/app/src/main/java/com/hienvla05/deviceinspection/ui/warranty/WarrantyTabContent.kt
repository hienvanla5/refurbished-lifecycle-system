package com.hienvla05.deviceinspection.ui.warranty

import androidx.compose.foundation.BorderStroke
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
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.AssignmentTurnedIn
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.ContentCopy
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.EventAvailable
import androidx.compose.material.icons.outlined.PersonOutline
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.VerifiedUser
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.hienvla05.deviceinspection.data.remote.dto.WarrantyTicketItemDto
import com.hienvla05.deviceinspection.ui.common.DeviceUiFormatters
import com.hienvla05.deviceinspection.ui.common.OfflineBannerStrip
import com.hienvla05.deviceinspection.ui.common.SemanticStatusPill
import com.hienvla05.deviceinspection.ui.common.SemanticTone
import com.hienvla05.deviceinspection.ui.common.copyTextToClipboard

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun WarrantyTabContent(
    uiState: WarrantyUiState,
    currentUserId: String?,
    isOfflineSession: Boolean = false,
    onSelectFilter: (WarrantyFilterTab) -> Unit,
    onSearchQueryChange: (String) -> Unit,
    onSubmitSearch: () -> Unit,
    onClearSearch: () -> Unit,
    onRefresh: () -> Unit,
    onLoadMore: () -> Unit,
    onOpenTicket: (WarrantyTicketItemDto) -> Unit,
    onCopiedNotice: (String) -> Unit = {},
    // Giữ các callback mặc định để tương thích ngược với caller cũ
    onDismissSheet: () -> Unit = {},
    onSelectTargetStatus: (String) -> Unit = {},
    onResolutionNoteChange: (String) -> Unit = {},
    onRequestSubmitStatus: () -> Unit = {},
    onDismissCloseDialog: () -> Unit = {},
    onConfirmCloseTicket: () -> Unit = {},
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
                    message = "Đang ngoại tuyến · Kết nối mạng để cập nhật phiếu bảo hành.",
                )
            }

            OutlinedTextField(
                value = uiState.searchQuery,
                onValueChange = onSearchQueryChange,
                modifier = Modifier.fillMaxWidth(),
                singleLine = true,
                placeholder = {
                    Text(
                        text = "Tìm mã phiếu, IMEI, mô tả lỗi...",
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

            LazyRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                items(WarrantyFilterTab.entries, key = { it.name }) { tab ->
                    val label = formatFilterLabel(tab = tab, uiState = uiState)
                    FilterChip(
                        selected = uiState.activeFilter == tab,
                        onClick = { onSelectFilter(tab) },
                        label = {
                            Text(
                                text = label,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                            )
                        },
                        modifier = Modifier.heightIn(min = 48.dp),
                    )
                }
            }
        }

        PullToRefreshBox(
            isRefreshing = uiState.isRefreshing,
            onRefresh = onRefresh,
            modifier = Modifier
                .weight(1f)
                .fillMaxWidth(),
        ) {
            when {
                uiState.isLoading && uiState.tickets.isEmpty() -> {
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
                                text = "Đang tải danh sách phiếu bảo hành...",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }
                uiState.errorMessage != null && uiState.tickets.isEmpty() -> {
                    WarrantyStatePlaceholder(
                        icon = Icons.Outlined.ErrorOutline,
                        title = "Không thể tải danh sách",
                        message = uiState.errorMessage,
                        actionLabel = "Thử lại",
                        onAction = onRefresh,
                        isError = true,
                    )
                }
                uiState.tickets.isEmpty() -> {
                    val hasSearch = uiState.searchQuery.isNotBlank()
                    WarrantyStatePlaceholder(
                        icon = Icons.Outlined.VerifiedUser,
                        title = if (hasSearch) {
                            "Không tìm thấy phiếu bảo hành"
                        } else {
                            "Chưa có phiếu bảo hành trong mục này"
                        },
                        message = if (hasSearch) {
                            "Kiểm tra lại mã phiếu bảo hành, IMEI hoặc từ khóa vừa nhập."
                        } else {
                            "Các phiếu được giao cho bạn hoặc đang chờ kỹ thuật viên tiếp nhận sẽ xuất hiện tại đây."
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
                        items(uiState.tickets, key = { it.ticketId }) { ticket ->
                            WarrantyTicketCard(
                                ticket = ticket,
                                currentUserId = currentUserId,
                                onOpen = { onOpenTicket(ticket) },
                                onCopiedNotice = onCopiedNotice,
                            )
                        }
                        if (uiState.currentPage < uiState.totalPages) {
                            item(key = "warranty_load_more") {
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
                                        Text("Tải thêm phiếu bảo hành")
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
private fun WarrantyTicketCard(
    ticket: WarrantyTicketItemDto,
    currentUserId: String?,
    onOpen: () -> Unit,
    onCopiedNotice: (String) -> Unit,
) {
    val context = LocalContext.current
    val headline = DeviceUiFormatters.formatModelHeadline(
        brand = ticket.deviceModel.brand,
        modelName = ticket.deviceModel.modelName,
        storageCapacity = ticket.deviceModel.storageCapacity,
    )
    val isUnassigned = ticket.technicianId.isNullOrBlank()
    val isAssignedToMe = !isUnassigned && ticket.technicianId == currentUserId
    val colorVi = DeviceUiFormatters.localizeColorName(ticket.color)
    val subLine = buildList {
        add(ticket.ticketCode)
        if (colorVi.isNotEmpty()) add(colorVi)
    }.joinToString(" · ")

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
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.Top,
            ) {
                Column(
                    modifier = Modifier.weight(1f),
                    verticalArrangement = Arrangement.spacedBy(3.dp),
                ) {
                    Text(
                        text = headline,
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                    Text(
                        text = subLine,
                        style = MaterialTheme.typography.bodySmall.copy(
                            fontFamily = FontFamily.Monospace,
                        ),
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
                Spacer(modifier = Modifier.width(8.dp))
                SemanticStatusPill(
                    text = DeviceUiFormatters.warrantyTicketStatusLabel(ticket.ticketStatus),
                    tone = warrantyStatusTone(ticket.ticketStatus),
                )
            }

            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                modifier = Modifier
                    .clip(RoundedCornerShape(6.dp))
                    .clickable {
                        copyTextToClipboard(context, "IMEI", ticket.imei1)
                        onCopiedNotice("Đã sao chép IMEI ${ticket.imei1}")
                    }
                    .padding(vertical = 2.dp),
            ) {
                Text(
                    text = "IMEI: ${ticket.imei1}",
                    style = MaterialTheme.typography.bodyMedium.copy(fontFamily = FontFamily.Monospace),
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

            Surface(
                color = MaterialTheme.colorScheme.surfaceContainerLow,
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Text(
                    text = ticket.issueDescription,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
                )
            }

            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                val assignText = when {
                    isUnassigned && !ticket.isClosed -> "Chưa phân công · Có thể nhận"
                    isAssignedToMe -> "Bạn đang phụ trách"
                    else -> "Phụ trách: ${ticket.technicianName ?: "Kỹ thuật viên"}"
                }
                val assignTone = when {
                    isUnassigned && !ticket.isClosed -> SemanticTone.WARNING
                    isAssignedToMe -> SemanticTone.INFO
                    else -> SemanticTone.NEUTRAL
                }
                SemanticStatusPill(
                    text = assignText,
                    tone = assignTone,
                    icon = Icons.Outlined.PersonOutline,
                )

                val endDateFormatted = DeviceUiFormatters.formatIsoDate(ticket.warrantyEndDate)
                if (endDateFormatted.isNotEmpty()) {
                    SemanticStatusPill(
                        text = "Hạn BH: $endDateFormatted",
                        tone = SemanticTone.NEUTRAL,
                        icon = Icons.Outlined.EventAvailable,
                    )
                }
            }

            val primaryActionLabel = when {
                ticket.isClosed -> "Xem kết quả xử lý"
                isUnassigned -> "Nhận xử lý"
                ticket.ticketStatus == "RECEIVED" -> "Bắt đầu kiểm tra"
                ticket.ticketStatus == "DIAGNOSING" -> "Cập nhật kiểm tra"
                ticket.ticketStatus == "REPAIRING" -> "Hoàn tất / Đóng phiếu"
                else -> "Mở phiếu bảo hành"
            }

            if (ticket.isClosed) {
                OutlinedButton(
                    onClick = onOpen,
                    shape = RoundedCornerShape(12.dp),
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(min = 48.dp),
                ) {
                    Text(primaryActionLabel)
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
                        imageVector = if (isUnassigned) {
                            Icons.Outlined.AssignmentTurnedIn
                        } else {
                            Icons.Outlined.VerifiedUser
                        },
                        contentDescription = null,
                        modifier = Modifier.size(18.dp),
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                    Text(primaryActionLabel)
                }
            }
        }
    }
}

internal fun warrantyStatusTone(status: String): SemanticTone = when (status) {
    "RECEIVED" -> SemanticTone.WARNING
    "DIAGNOSING", "REPAIRING" -> SemanticTone.INFO
    "COMPLETED" -> SemanticTone.SUCCESS
    "REJECTED" -> SemanticTone.ERROR
    else -> SemanticTone.NEUTRAL
}

private fun formatFilterLabel(
    tab: WarrantyFilterTab,
    uiState: WarrantyUiState,
): String {
    val hasCounts = uiState.statusCounts.isNotEmpty() || uiState.allTotal > 0 || uiState.openCount > 0
    return when (tab) {
        WarrantyFilterTab.OPEN -> "Đang mở (${uiState.openCount})"
        WarrantyFilterTab.RECEIVED -> {
            val count = uiState.statusCounts["RECEIVED"] ?: 0
            if (hasCounts) "Mới tiếp nhận ($count)" else "Mới tiếp nhận"
        }
        WarrantyFilterTab.DIAGNOSING -> {
            val count = uiState.statusCounts["DIAGNOSING"] ?: 0
            if (hasCounts) "Đang kiểm tra ($count)" else "Đang kiểm tra"
        }
        WarrantyFilterTab.REPAIRING -> {
            val count = uiState.statusCounts["REPAIRING"] ?: 0
            if (hasCounts) "Đang sửa ($count)" else "Đang sửa"
        }
        WarrantyFilterTab.COMPLETED -> {
            val count = uiState.statusCounts["COMPLETED"] ?: 0
            if (hasCounts) "Hoàn tất ($count)" else "Hoàn tất"
        }
        WarrantyFilterTab.REJECTED -> {
            val count = uiState.statusCounts["REJECTED"] ?: 0
            if (hasCounts) "Từ chối ($count)" else "Từ chối"
        }
        WarrantyFilterTab.ALL -> if (hasCounts) "Tất cả (${uiState.allTotal})" else "Tất cả"
    }
}

@Composable
private fun WarrantyStatePlaceholder(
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

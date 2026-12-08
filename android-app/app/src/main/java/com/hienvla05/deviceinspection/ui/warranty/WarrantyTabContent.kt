package com.hienvla05.deviceinspection.ui.warranty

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
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.AssignmentTurnedIn
import androidx.compose.material.icons.outlined.BuildCircle
import androidx.compose.material.icons.outlined.CheckCircleOutline
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.Handyman
import androidx.compose.material.icons.outlined.PersonOutline
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.VerifiedUser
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
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import coil.compose.SubcomposeAsyncImage
import com.hienvla05.deviceinspection.data.remote.dto.WarrantyTicketItemDto
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.ui.common.DeviceUiFormatters
import com.hienvla05.deviceinspection.ui.theme.LocalSemanticColors

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun WarrantyTabContent(
    uiState: WarrantyUiState,
    currentUserId: String?,
    onSelectFilter: (WarrantyFilterTab) -> Unit,
    onSearchQueryChange: (String) -> Unit,
    onSubmitSearch: () -> Unit,
    onClearSearch: () -> Unit,
    onRefresh: () -> Unit,
    onLoadMore: () -> Unit,
    onOpenTicket: (WarrantyTicketItemDto) -> Unit,
    onDismissSheet: () -> Unit,
    onSelectTargetStatus: (String) -> Unit,
    onResolutionNoteChange: (String) -> Unit,
    onRequestSubmitStatus: () -> Unit,
    onDismissCloseDialog: () -> Unit,
    onConfirmCloseTicket: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val keyboardController = LocalSoftwareKeyboardController.current
    var previewImageUrl by remember { mutableStateOf<String?>(null) }

    Column(modifier = modifier.fillMaxSize()) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(
                    text = "Xử lý bảo hành",
                    style = MaterialTheme.typography.titleLarge,
                    color = MaterialTheme.colorScheme.onBackground,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                val subtitle = buildString {
                    append("${uiState.openCount} phiếu đang mở")
                    if (uiState.unassignedCount > 0) {
                        append(" · ${uiState.unassignedCount} phiếu chờ nhận")
                    }
                }
                Text(
                    text = subtitle,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }

            OutlinedTextField(
                value = uiState.searchQuery,
                onValueChange = onSearchQueryChange,
                modifier = Modifier.fillMaxWidth(),
                singleLine = true,
                placeholder = {
                    Text(
                        text = "Tìm mã phiếu, IMEI hoặc mô tả lỗi...",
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

    val activeTicket = uiState.activeTicket
    if (activeTicket != null) {
        val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
        ModalBottomSheet(
            onDismissRequest = onDismissSheet,
            sheetState = sheetState,
            containerColor = MaterialTheme.colorScheme.surface,
        ) {
            WarrantyTicketDetailSheetBody(
                ticket = activeTicket,
                uiState = uiState,
                currentUserId = currentUserId,
                onSelectTargetStatus = onSelectTargetStatus,
                onResolutionNoteChange = onResolutionNoteChange,
                onRequestSubmitStatus = onRequestSubmitStatus,
                onPreviewImage = { previewImageUrl = it },
                onClose = onDismissSheet,
            )
        }
    }

    if (uiState.showCloseConfirmDialog && activeTicket != null) {
        val isReject = uiState.selectedTargetStatus == "REJECTED"
        AlertDialog(
            onDismissRequest = onDismissCloseDialog,
            title = {
                Text(
                    if (isReject) {
                        "Xác nhận từ chối bảo hành?"
                    } else {
                        "Xác nhận hoàn tất & trả máy?"
                    },
                )
            },
            text = {
                Text(
                    if (isReject) {
                        "Phiếu ${activeTicket.ticketCode} sẽ được đóng với lý do từ chối và thiết bị sẽ quay về trạng thái đã bán để bàn giao lại cho khách."
                    } else {
                        "Phiếu ${activeTicket.ticketCode} sẽ được đóng hoàn tất, lưu lịch sử bảo hành điện tử và trả thiết bị về trạng thái đã bán."
                    },
                )
            },
            confirmButton = {
                Button(
                    onClick = onConfirmCloseTicket,
                    colors = if (isReject) {
                        ButtonDefaults.buttonColors(
                            containerColor = MaterialTheme.colorScheme.error,
                            contentColor = MaterialTheme.colorScheme.onError,
                        )
                    } else {
                        ButtonDefaults.buttonColors()
                    },
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Text(if (isReject) "Đóng & từ chối" else "Hoàn tất trả máy")
                }
            },
            dismissButton = {
                TextButton(
                    onClick = onDismissCloseDialog,
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Text("Kiểm tra lại")
                }
            },
        )
    }

    previewImageUrl?.let { url ->
        Dialog(onDismissRequest = { previewImageUrl = null }) {
            Surface(
                shape = RoundedCornerShape(16.dp),
                color = MaterialTheme.colorScheme.surface,
            ) {
                Column(
                    modifier = Modifier.padding(12.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    SubcomposeAsyncImage(
                        model = url,
                        contentDescription = "Ảnh tiếp nhận bảo hành",
                        contentScale = ContentScale.Fit,
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 220.dp, max = 460.dp)
                            .clip(RoundedCornerShape(12.dp)),
                    )
                    TextButton(
                        onClick = { previewImageUrl = null },
                        modifier = Modifier
                            .align(Alignment.End)
                            .heightIn(min = 48.dp),
                    ) {
                        Text("Đóng")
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
) {
    val semanticColors = LocalSemanticColors.current
    val headline = DeviceUiFormatters.formatModelHeadline(
        brand = ticket.deviceModel.brand,
        modelName = ticket.deviceModel.modelName,
        storageCapacity = ticket.deviceModel.storageCapacity,
    )
    val (statusBg, statusFg) = warrantyStatusColors(ticket.ticketStatus)
    val isUnassigned = ticket.technicianId.isNullOrBlank()
    val isAssignedToMe = !isUnassigned && ticket.technicianId == currentUserId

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
                    verticalArrangement = Arrangement.spacedBy(2.dp),
                ) {
                    Text(
                        text = ticket.ticketCode,
                        style = MaterialTheme.typography.labelLarge.copy(
                            fontFamily = FontFamily.Monospace,
                            fontWeight = FontWeight.SemiBold,
                        ),
                        color = MaterialTheme.colorScheme.primary,
                    )
                    Text(
                        text = headline,
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
                Spacer(modifier = Modifier.width(8.dp))
                Surface(
                    color = statusBg,
                    shape = RoundedCornerShape(8.dp),
                ) {
                    Text(
                        text = DeviceUiFormatters.warrantyTicketStatusLabel(ticket.ticketStatus),
                        style = MaterialTheme.typography.labelSmall,
                        color = statusFg,
                        maxLines = 1,
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 5.dp),
                    )
                }
            }

            Text(
                text = "IMEI: ${ticket.imei1} · Hạn BH: ${DeviceUiFormatters.formatIsoDate(ticket.warrantyEndDate)}",
                style = MaterialTheme.typography.bodySmall.copy(fontFamily = FontFamily.Monospace),
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )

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
                    isUnassigned -> "Chưa phân công · Có thể nhận xử lý"
                    isAssignedToMe -> "Bạn đang phụ trách"
                    else -> "Phụ trách: ${ticket.technicianName ?: "Kỹ thuật viên"}"
                }
                val assignBg = if (isUnassigned) {
                    semanticColors.warningContainer
                } else {
                    MaterialTheme.colorScheme.surfaceVariant
                }
                val assignFg = if (isUnassigned) {
                    semanticColors.onWarningContainer
                } else {
                    MaterialTheme.colorScheme.onSurfaceVariant
                }
                Surface(
                    color = assignBg,
                    shape = RoundedCornerShape(8.dp),
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.PersonOutline,
                            contentDescription = null,
                            tint = assignFg,
                            modifier = Modifier.size(14.dp),
                        )
                        Text(
                            text = assignText,
                            style = MaterialTheme.typography.labelSmall,
                            color = assignFg,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                }
            }

            val primaryActionLabel = when {
                ticket.isClosed -> "Xem kết quả xử lý"
                ticket.ticketStatus == "RECEIVED" && isUnassigned -> "Nhận kiểm tra & xử lý"
                else -> "Cập nhật tiến độ xử lý"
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
                        imageVector = Icons.Outlined.Handyman,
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

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun WarrantyTicketDetailSheetBody(
    ticket: WarrantyTicketItemDto,
    uiState: WarrantyUiState,
    currentUserId: String?,
    onSelectTargetStatus: (String) -> Unit,
    onResolutionNoteChange: (String) -> Unit,
    onRequestSubmitStatus: () -> Unit,
    onPreviewImage: (String) -> Unit,
    onClose: () -> Unit,
) {
    val headline = DeviceUiFormatters.formatModelHeadline(
        brand = ticket.deviceModel.brand,
        modelName = ticket.deviceModel.modelName,
        storageCapacity = ticket.deviceModel.storageCapacity,
    )
    val intakePhotoUrl = DeviceRepository.resolveMediaUrl(uiState.apiBaseUrl, ticket.intakeImageUrl)
    val (statusBg, statusFg) = warrantyStatusColors(ticket.ticketStatus)

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .verticalScroll(rememberScrollState())
            .navigationBarsPadding()
            .imePadding()
            .padding(horizontal = 18.dp, vertical = 8.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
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
                    text = ticket.ticketCode,
                    style = MaterialTheme.typography.labelLarge.copy(
                        fontFamily = FontFamily.Monospace,
                        fontWeight = FontWeight.SemiBold,
                    ),
                    color = MaterialTheme.colorScheme.primary,
                )
                Text(
                    text = headline,
                    style = MaterialTheme.typography.titleLarge,
                    color = MaterialTheme.colorScheme.onSurface,
                )
            }
            Spacer(modifier = Modifier.width(8.dp))
            Surface(
                color = statusBg,
                shape = RoundedCornerShape(8.dp),
            ) {
                Text(
                    text = DeviceUiFormatters.warrantyTicketStatusLabel(ticket.ticketStatus),
                    style = MaterialTheme.typography.labelMedium,
                    color = statusFg,
                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp),
                )
            }
        }

        WarrantyProgressStepRow(currentStatus = ticket.ticketStatus)

        Surface(
            color = MaterialTheme.colorScheme.surfaceContainerLow,
            shape = RoundedCornerShape(12.dp),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Column(
                modifier = Modifier.padding(14.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                WarrantyMetaLine("IMEI", ticket.imei1, isMono = true)
                WarrantyMetaLine("Hóa đơn", ticket.invoiceCode, isMono = true)
                WarrantyMetaLine(
                    "Hạn bảo hành",
                    "${DeviceUiFormatters.formatIsoDate(ticket.warrantyEndDate)} (${ticket.warrantyMonths} tháng)",
                )
                WarrantyMetaLine(
                    "Khách hàng",
                    "${ticket.buyer.fullName} · ${ticket.buyer.maskedPhoneNumber}",
                )
                val techLabel = when {
                    ticket.technicianId.isNullOrBlank() -> "Chưa phân công (tự gán khi bạn nhận)"
                    ticket.technicianId == currentUserId -> "Bạn đang phụ trách"
                    else -> ticket.technicianName ?: "Kỹ thuật viên"
                }
                WarrantyMetaLine("Phụ trách", techLabel)
            }
        }

        Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(
                text = "Mô tả sự cố tiếp nhận",
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.onSurface,
            )
            Surface(
                color = MaterialTheme.colorScheme.surface,
                shape = RoundedCornerShape(12.dp),
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Text(
                    text = ticket.issueDescription,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                    modifier = Modifier.padding(12.dp),
                )
            }
        }

        if (intakePhotoUrl != null) {
            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text(
                    text = "Ảnh ngoại quan lúc tiếp nhận",
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                SubcomposeAsyncImage(
                    model = intakePhotoUrl,
                    contentDescription = "Ảnh tiếp nhận bảo hành",
                    contentScale = ContentScale.Crop,
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(168.dp)
                        .clip(RoundedCornerShape(12.dp))
                        .background(MaterialTheme.colorScheme.surfaceVariant)
                        .clickable { onPreviewImage(intakePhotoUrl) },
                )
            }
        }

        HorizontalDivider()

        if (ticket.isClosed || ticket.allowedNextStatuses.isEmpty()) {
            Surface(
                color = if (ticket.ticketStatus == "REJECTED") {
                    MaterialTheme.colorScheme.errorContainer
                } else {
                    MaterialTheme.colorScheme.primaryContainer
                },
                shape = RoundedCornerShape(12.dp),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(
                    modifier = Modifier.padding(14.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Text(
                        text = if (ticket.ticketStatus == "REJECTED") {
                            "Phiếu đã đóng — Từ chối bảo hành"
                        } else {
                            "Phiếu đã hoàn tất — Đã trả máy cho khách"
                        },
                        style = MaterialTheme.typography.titleSmall,
                        color = if (ticket.ticketStatus == "REJECTED") {
                            MaterialTheme.colorScheme.onErrorContainer
                        } else {
                            MaterialTheme.colorScheme.onPrimaryContainer
                        },
                    )
                    if (!ticket.resolutionNote.isNullOrBlank()) {
                        Text(
                            text = ticket.resolutionNote,
                            style = MaterialTheme.typography.bodyMedium,
                            color = if (ticket.ticketStatus == "REJECTED") {
                                MaterialTheme.colorScheme.onErrorContainer
                            } else {
                                MaterialTheme.colorScheme.onPrimaryContainer
                            },
                        )
                    }
                    ticket.closedAt?.takeIf { it.isNotBlank() }?.let { closed ->
                        Text(
                            text = "Đóng lúc: ${DeviceUiFormatters.formatTimestamp(closed)}",
                            style = MaterialTheme.typography.labelSmall,
                            color = if (ticket.ticketStatus == "REJECTED") {
                                MaterialTheme.colorScheme.onErrorContainer
                            } else {
                                MaterialTheme.colorScheme.onPrimaryContainer
                            },
                        )
                    }
                }
            }
        } else {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text(
                    text = "Chọn bước xử lý tiếp theo",
                    style = MaterialTheme.typography.titleSmall,
                    color = MaterialTheme.colorScheme.onSurface,
                )

                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    ticket.allowedNextStatuses.forEach { nextStatus ->
                        FilterChip(
                            selected = uiState.selectedTargetStatus == nextStatus,
                            onClick = { onSelectTargetStatus(nextStatus) },
                            label = { Text(warrantyActionLabel(nextStatus)) },
                            modifier = Modifier.heightIn(min = 48.dp),
                        )
                    }
                }

                val isClosing = uiState.requiresResolutionNote
                OutlinedTextField(
                    value = uiState.resolutionNote,
                    onValueChange = onResolutionNoteChange,
                    label = {
                        Text(
                            if (isClosing) {
                                if (uiState.selectedTargetStatus == "REJECTED") {
                                    "Lý do từ chối bảo hành (bắt buộc)"
                                } else {
                                    "Kết quả sửa chữa & bàn giao (bắt buộc)"
                                }
                            } else {
                                "Ghi chú chẩn đoán / tiến độ (tùy chọn)"
                            },
                        )
                    },
                    placeholder = {
                        Text(
                            when (uiState.selectedTargetStatus) {
                                "DIAGNOSING" -> "Ví dụ: Đã nhận máy tại bàn kỹ thuật, đang đo dòng nguồn..."
                                "REPAIRING" -> "Ví dụ: Đã xác định lỗi loa ngoài, tiến hành thay mới..."
                                "REJECTED" -> "Ví dụ: Máy có dấu hiệu rơi vỡ/vào nước ngoài phạm vi bảo hành..."
                                else -> "Ví dụ: Đã thay linh kiện bảo hành và kiểm tra đạt chuẩn..."
                            },
                        )
                    },
                    isError = uiState.noteValidationError != null,
                    supportingText = {
                        when {
                            uiState.noteValidationError != null -> Text(uiState.noteValidationError)
                            isClosing -> Text("Tối thiểu 5 ký tự · Thiết bị sẽ tự động trả về trạng thái đã bán khi đóng.")
                        }
                    },
                    minLines = 2,
                    maxLines = 4,
                    enabled = !uiState.isUpdatingStatus,
                    modifier = Modifier.fillMaxWidth(),
                )

                val target = uiState.selectedTargetStatus
                val isReject = target == "REJECTED"
                Button(
                    onClick = onRequestSubmitStatus,
                    enabled = !uiState.isUpdatingStatus && target != null,
                    colors = if (isReject) {
                        ButtonDefaults.buttonColors(
                            containerColor = MaterialTheme.colorScheme.error,
                            contentColor = MaterialTheme.colorScheme.onError,
                        )
                    } else {
                        ButtonDefaults.buttonColors()
                    },
                    shape = RoundedCornerShape(12.dp),
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(min = 52.dp),
                ) {
                    if (uiState.isUpdatingStatus) {
                        CircularProgressIndicator(
                            modifier = Modifier.size(18.dp),
                            strokeWidth = 2.dp,
                            color = MaterialTheme.colorScheme.onPrimary,
                        )
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("Đang cập nhật...")
                    } else {
                        Icon(
                            imageVector = when (target) {
                                "COMPLETED" -> Icons.Outlined.CheckCircleOutline
                                "REPAIRING" -> Icons.Outlined.BuildCircle
                                else -> Icons.Outlined.AssignmentTurnedIn
                            },
                            contentDescription = null,
                            modifier = Modifier.size(20.dp),
                        )
                        Spacer(modifier = Modifier.width(8.dp))
                        Text(warrantyActionLabel(target.orEmpty()))
                    }
                }
            }
        }

        FilledTonalButton(
            onClick = onClose,
            shape = RoundedCornerShape(12.dp),
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 48.dp),
        ) {
            Text("Đóng")
        }
        Spacer(modifier = Modifier.height(8.dp))
    }
}

@Composable
private fun WarrantyProgressStepRow(currentStatus: String) {
    val steps = listOf(
        "RECEIVED" to "Tiếp nhận",
        "DIAGNOSING" to "Kiểm tra",
        "REPAIRING" to "Sửa chữa",
        if (currentStatus == "REJECTED") "REJECTED" to "Từ chối" else "COMPLETED" to "Hoàn tất",
    )
    val currentIndex = when (currentStatus) {
        "RECEIVED" -> 0
        "DIAGNOSING" -> 1
        "REPAIRING" -> 2
        "COMPLETED", "REJECTED" -> 3
        else -> 0
    }

    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        steps.forEachIndexed { idx, (code, label) ->
            val reached = idx <= currentIndex
            val isRejectedStep = code == "REJECTED" && currentStatus == "REJECTED"
            val bg = when {
                isRejectedStep -> MaterialTheme.colorScheme.errorContainer
                reached -> MaterialTheme.colorScheme.primaryContainer
                else -> MaterialTheme.colorScheme.surfaceVariant
            }
            val fg = when {
                isRejectedStep -> MaterialTheme.colorScheme.onErrorContainer
                reached -> MaterialTheme.colorScheme.onPrimaryContainer
                else -> MaterialTheme.colorScheme.onSurfaceVariant
            }
            Surface(
                color = bg,
                shape = RoundedCornerShape(8.dp),
                modifier = Modifier.weight(1f),
            ) {
                Text(
                    text = label,
                    style = MaterialTheme.typography.labelSmall,
                    color = fg,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.padding(horizontal = 6.dp, vertical = 6.dp),
                )
            }
        }
    }
}

@Composable
private fun WarrantyMetaLine(
    label: String,
    value: String,
    isMono: Boolean = false,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.Top,
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(modifier = Modifier.width(12.dp))
        Text(
            text = value,
            style = if (isMono) {
                MaterialTheme.typography.bodySmall.copy(
                    fontFamily = FontFamily.Monospace,
                    fontWeight = FontWeight.Medium,
                )
            } else {
                MaterialTheme.typography.bodySmall.copy(fontWeight = FontWeight.Medium)
            },
            color = MaterialTheme.colorScheme.onSurface,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.weight(1f, fill = false),
        )
    }
}

@Composable
private fun warrantyStatusColors(status: String): Pair<androidx.compose.ui.graphics.Color, androidx.compose.ui.graphics.Color> {
    val semantic = LocalSemanticColors.current
    return when (status) {
        "RECEIVED" -> semantic.warningContainer to semantic.onWarningContainer
        "DIAGNOSING" -> MaterialTheme.colorScheme.tertiaryContainer to MaterialTheme.colorScheme.onTertiaryContainer
        "REPAIRING" -> MaterialTheme.colorScheme.primaryContainer to MaterialTheme.colorScheme.onPrimaryContainer
        "COMPLETED" -> MaterialTheme.colorScheme.secondaryContainer to MaterialTheme.colorScheme.onSecondaryContainer
        "REJECTED" -> MaterialTheme.colorScheme.errorContainer to MaterialTheme.colorScheme.onErrorContainer
        else -> MaterialTheme.colorScheme.surfaceVariant to MaterialTheme.colorScheme.onSurfaceVariant
    }
}

private fun warrantyActionLabel(targetStatus: String): String = when (targetStatus) {
    "DIAGNOSING" -> "Nhận kiểm tra"
    "REPAIRING" -> "Chuyển sửa chữa"
    "COMPLETED" -> "Hoàn tất trả máy"
    "REJECTED" -> "Từ chối bảo hành"
    else -> "Cập nhật tiến độ"
}

private fun formatFilterLabel(
    tab: WarrantyFilterTab,
    uiState: WarrantyUiState,
): String = when (tab) {
    WarrantyFilterTab.OPEN -> "Đang mở (${uiState.openCount})"
    WarrantyFilterTab.RECEIVED -> {
        val count = uiState.statusCounts["RECEIVED"] ?: 0
        if (count > 0) "Chờ nhận ($count)" else "Chờ nhận"
    }
    WarrantyFilterTab.DIAGNOSING -> {
        val count = uiState.statusCounts["DIAGNOSING"] ?: 0
        if (count > 0) "Đang kiểm tra ($count)" else "Đang kiểm tra"
    }
    WarrantyFilterTab.REPAIRING -> {
        val count = uiState.statusCounts["REPAIRING"] ?: 0
        if (count > 0) "Đang sửa ($count)" else "Đang sửa"
    }
    WarrantyFilterTab.COMPLETED -> {
        val count = uiState.statusCounts["COMPLETED"] ?: 0
        if (count > 0) "Hoàn tất ($count)" else "Hoàn tất"
    }
    WarrantyFilterTab.REJECTED -> {
        val count = uiState.statusCounts["REJECTED"] ?: 0
        if (count > 0) "Từ chối ($count)" else "Từ chối"
    }
    WarrantyFilterTab.ALL -> if (uiState.allTotal > 0) "Tất cả (${uiState.allTotal})" else "Tất cả"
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

package com.hienvla05.deviceinspection.ui.warranty

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.AssignmentTurnedIn
import androidx.compose.material.icons.outlined.BuildCircle
import androidx.compose.material.icons.outlined.Check
import androidx.compose.material.icons.outlined.CheckCircleOutline
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.RadioButtonUnchecked
import androidx.compose.material.icons.outlined.WarningAmber
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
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
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.hienvla05.deviceinspection.data.remote.dto.WarrantyTicketItemDto
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.ui.common.DeviceUiFormatters
import com.hienvla05.deviceinspection.ui.common.KeyValueMetaRow
import com.hienvla05.deviceinspection.ui.common.NetworkPhotoBox
import com.hienvla05.deviceinspection.ui.common.SemanticStatusPill
import com.hienvla05.deviceinspection.ui.common.SemanticTone
import com.hienvla05.deviceinspection.ui.common.ZoomableImageDialog
import com.hienvla05.deviceinspection.ui.theme.LocalSemanticColors

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun WarrantyTicketDetailScreen(
    uiState: WarrantyUiState,
    currentUserId: String?,
    onNavigateBack: () -> Unit,
    onSelectTargetStatus: (String) -> Unit,
    onResolutionNoteChange: (String) -> Unit,
    onRequestSubmitStatus: () -> Unit,
    onDismissCloseDialog: () -> Unit,
    onConfirmCloseTicket: () -> Unit,
    onSnackbarShown: () -> Unit,
) {
    val snackbarHostState = remember { SnackbarHostState() }
    var copiedNotice by remember { mutableStateOf<String?>(null) }
    var previewImageUrl by remember { mutableStateOf<String?>(null) }
    var showDiscardDraftDialog by remember { mutableStateOf(false) }

    val ticket = uiState.activeTicket
    val initialNote = ticket?.resolutionNote.orEmpty()
    val hasUnsavedNote = ticket != null &&
        !ticket.isClosed &&
        uiState.resolutionNote.trim() != initialNote.trim() &&
        uiState.resolutionNote.isNotBlank()

    // Nếu phiếu vừa đóng hoàn tất (activeTicket được reset về null), tự động quay về danh sách
    var sawActiveTicket by remember { mutableStateOf(ticket != null) }
    LaunchedEffect(ticket) {
        if (ticket != null) {
            sawActiveTicket = true
        } else if (sawActiveTicket && !uiState.isUpdatingStatus) {
            onNavigateBack()
        }
    }

    val handleBack = {
        if (uiState.isUpdatingStatus) {
            Unit
        } else if (hasUnsavedNote) {
            showDiscardDraftDialog = true
        } else {
            onNavigateBack()
        }
    }

    BackHandler(enabled = uiState.isUpdatingStatus || hasUnsavedNote) {
        handleBack()
    }

    LaunchedEffect(uiState.snackbarMessage) {
        val msg = uiState.snackbarMessage
        if (!msg.isNullOrBlank()) {
            snackbarHostState.showSnackbar(msg)
            onSnackbarShown()
        }
    }

    LaunchedEffect(copiedNotice) {
        val msg = copiedNotice
        if (!msg.isNullOrBlank()) {
            snackbarHostState.showSnackbar(msg)
            copiedNotice = null
        }
    }

    val target = uiState.selectedTargetStatus
    val isRejectTarget = target == "REJECTED"
    val canSubmit = ticket != null &&
        !ticket.isClosed &&
        ticket.allowedNextStatuses.isNotEmpty()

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
                        onClick = handleBack,
                        enabled = !uiState.isUpdatingStatus,
                        modifier = Modifier.size(48.dp),
                    ) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Outlined.ArrowBack,
                            contentDescription = "Quay lại danh sách bảo hành",
                        )
                    }
                },
                title = {
                    Text(
                        text = ticket?.ticketCode ?: "Chi tiết bảo hành",
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                },
            )
        },
        bottomBar = {
            if (canSubmit) {
                Surface(
                    color = MaterialTheme.colorScheme.surface,
                    tonalElevation = 2.dp,
                    shadowElevation = 6.dp,
                ) {
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .navigationBarsPadding()
                            .imePadding()
                            .padding(horizontal = 16.dp, vertical = 12.dp),
                    ) {
                        Button(
                            onClick = onRequestSubmitStatus,
                            enabled = !uiState.isUpdatingStatus && target != null,
                            colors = if (isRejectTarget) {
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
                            } else if (target == null) {
                                Text("Chọn bước xử lý bên trên để tiếp tục")
                            } else {
                                Icon(
                                    imageVector = when (target) {
                                        "COMPLETED" -> Icons.Outlined.CheckCircleOutline
                                        "REPAIRING" -> Icons.Outlined.BuildCircle
                                        "REJECTED" -> Icons.Outlined.WarningAmber
                                        else -> Icons.Outlined.AssignmentTurnedIn
                                    },
                                    contentDescription = null,
                                    modifier = Modifier.size(20.dp),
                                )
                                Spacer(modifier = Modifier.width(8.dp))
                                Text(warrantyDetailActionLabel(target, ticket.technicianId.isNullOrBlank()))
                            }
                        }
                    }
                }
            }
        },
    ) { innerPadding ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .consumeWindowInsets(innerPadding),
        ) {
            if (ticket == null) {
                Box(
                    modifier = Modifier.fillMaxSize(),
                    contentAlignment = Alignment.Center,
                ) {
                    CircularProgressIndicator()
                }
            } else {
                WarrantyDetailBody(
                    ticket = ticket,
                    uiState = uiState,
                    currentUserId = currentUserId,
                    onSelectTargetStatus = onSelectTargetStatus,
                    onResolutionNoteChange = onResolutionNoteChange,
                    onCopied = { copiedNotice = it },
                    onPreviewImage = { previewImageUrl = it },
                )
            }
        }
    }

    if (uiState.showCloseConfirmDialog && ticket != null) {
        AlertDialog(
            onDismissRequest = onDismissCloseDialog,
            title = {
                Text(
                    if (isRejectTarget) {
                        "Xác nhận từ chối bảo hành?"
                    } else {
                        "Xác nhận hoàn tất & trả máy?"
                    },
                )
            },
            text = {
                Text(
                    if (isRejectTarget) {
                        "Phiếu ${ticket.ticketCode} sẽ được đóng với lý do từ chối và thiết bị sẽ tự động chuyển về trạng thái Đã bán lẻ để bàn giao lại cho khách. Thao tác này không thể hoàn tác."
                    } else {
                        "Phiếu ${ticket.ticketCode} sẽ được đóng hoàn tất, lưu lịch sử bảo hành điện tử và tự động chuyển thiết bị về trạng thái Đã bán lẻ. Thao tác này không thể hoàn tác."
                    },
                )
            },
            confirmButton = {
                Button(
                    onClick = onConfirmCloseTicket,
                    colors = if (isRejectTarget) {
                        ButtonDefaults.buttonColors(
                            containerColor = MaterialTheme.colorScheme.error,
                            contentColor = MaterialTheme.colorScheme.onError,
                        )
                    } else {
                        ButtonDefaults.buttonColors()
                    },
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Text(if (isRejectTarget) "Xác nhận từ chối" else "Xác nhận hoàn tất")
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

    if (showDiscardDraftDialog) {
        AlertDialog(
            onDismissRequest = { showDiscardDraftDialog = false },
            title = { Text("Bỏ nội dung biên bản đang gõ?") },
            text = {
                Text("Biên bản xử lý bảo hành chưa được xác nhận lưu. Bạn có muốn rời màn hình này không?")
            },
            confirmButton = {
                Button(
                    onClick = {
                        showDiscardDraftDialog = false
                        onNavigateBack()
                    },
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Text("Rời màn hình")
                }
            },
            dismissButton = {
                TextButton(
                    onClick = { showDiscardDraftDialog = false },
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Text("Ở lại")
                }
            },
        )
    }

    previewImageUrl?.let { url ->
        ZoomableImageDialog(
            imageUrl = url,
            title = "Ảnh ngoại quan lúc tiếp nhận",
            onDismiss = { previewImageUrl = null },
        )
    }
}

@Composable
private fun WarrantyDetailBody(
    ticket: WarrantyTicketItemDto,
    uiState: WarrantyUiState,
    currentUserId: String?,
    onSelectTargetStatus: (String) -> Unit,
    onResolutionNoteChange: (String) -> Unit,
    onCopied: (String) -> Unit,
    onPreviewImage: (String) -> Unit,
) {
    val semantic = LocalSemanticColors.current
    val headline = DeviceUiFormatters.formatModelHeadline(
        brand = ticket.deviceModel.brand,
        modelName = ticket.deviceModel.modelName,
        storageCapacity = ticket.deviceModel.storageCapacity,
    )
    val intakePhotoUrl = DeviceRepository.resolveMediaUrl(uiState.apiBaseUrl, ticket.intakeImageUrl)
    val colorVi = DeviceUiFormatters.localizeColorName(ticket.color)
    val isUnassigned = ticket.technicianId.isNullOrBlank()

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
                verticalArrangement = Arrangement.spacedBy(14.dp),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.Top,
                ) {
                    Text(
                        text = headline,
                        style = MaterialTheme.typography.titleLarge,
                        color = MaterialTheme.colorScheme.onSurface,
                        modifier = Modifier.weight(1f),
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                    SemanticStatusPill(
                        text = DeviceUiFormatters.warrantyTicketStatusLabel(ticket.ticketStatus),
                        tone = warrantyStatusTone(ticket.ticketStatus),
                    )
                }

                WarrantyConnectedStepper(currentStatus = ticket.ticketStatus)

                HorizontalDivider()

                KeyValueMetaRow(
                    label = "IMEI",
                    value = ticket.imei1,
                    isMono = true,
                    copyValue = ticket.imei1,
                    copyLabel = "IMEI",
                    onCopied = onCopied,
                )
                KeyValueMetaRow(
                    label = "Hóa đơn bán lẻ",
                    value = ticket.invoiceCode,
                    isMono = true,
                    copyValue = ticket.invoiceCode,
                    copyLabel = "mã hóa đơn",
                    onCopied = onCopied,
                )
                if (colorVi.isNotEmpty()) {
                    KeyValueMetaRow(
                        label = "Màu sắc",
                        value = colorVi,
                    )
                }
                KeyValueMetaRow(
                    label = "Hạn bảo hành",
                    value = "${DeviceUiFormatters.formatIsoDate(ticket.warrantyEndDate)} (${ticket.warrantyMonths} tháng)",
                )
                KeyValueMetaRow(
                    label = "Khách hàng",
                    value = "${ticket.buyer.fullName} · ${ticket.buyer.maskedPhoneNumber}",
                )
                val techLabel = when {
                    isUnassigned -> "Chưa phân công"
                    ticket.technicianId == currentUserId -> "Bạn đang phụ trách"
                    else -> ticket.technicianName ?: "Kỹ thuật viên"
                }
                KeyValueMetaRow(
                    label = "Phụ trách",
                    value = techLabel,
                )
            }
        }

        if (!ticket.isClosed && isUnassigned) {
            Surface(
                color = semantic.infoContainer,
                shape = RoundedCornerShape(12.dp),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Row(
                    modifier = Modifier.padding(12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    Icon(
                        imageVector = Icons.Outlined.Info,
                        contentDescription = null,
                        tint = semantic.onInfoContainer,
                        modifier = Modifier.size(20.dp),
                    )
                    Text(
                        text = "Phiếu này chưa có kỹ thuật viên phụ trách. Khi bạn xác nhận bước xử lý bên dưới, hệ thống sẽ gán phiếu cho bạn.",
                        style = MaterialTheme.typography.bodySmall,
                        color = semantic.onInfoContainer,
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
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Text(
                    text = "Tình trạng lúc tiếp nhận",
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                )

                // Khung trích dẫn chỉ đọc (không viền OutlinedTextField để không gây nhầm là ô nhập)
                Surface(
                    color = MaterialTheme.colorScheme.surfaceContainerLow,
                    shape = RoundedCornerShape(10.dp),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(IntrinsicSize.Min),
                    ) {
                        Box(
                            modifier = Modifier
                                .width(4.dp)
                                .fillMaxHeight()
                                .background(MaterialTheme.colorScheme.primary),
                        )
                        Column(
                            modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                            verticalArrangement = Arrangement.spacedBy(4.dp),
                        ) {
                            Text(
                                text = "Phản ánh của khách hàng (chỉ đọc)",
                                style = MaterialTheme.typography.labelMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                            Text(
                                text = ticket.issueDescription,
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurface,
                            )
                        }
                    }
                }

                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(
                        text = "Ảnh ngoại quan lúc tiếp nhận",
                        style = MaterialTheme.typography.labelLarge,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                    NetworkPhotoBox(
                        imageUrl = intakePhotoUrl,
                        contentDescription = "Ảnh ngoại quan tiếp nhận bảo hành",
                        emptyMessage = "Không đính kèm ảnh ngoại quan lúc tiếp nhận",
                        onClickZoom = onPreviewImage,
                        modifier = if (intakePhotoUrl != null) {
                            Modifier
                                .fillMaxWidth()
                                .aspectRatio(16f / 10f)
                        } else {
                            Modifier.fillMaxWidth()
                        },
                    )
                }
            }
        }

        if (ticket.isClosed || ticket.allowedNextStatuses.isEmpty()) {
            val isRejected = ticket.ticketStatus == "REJECTED"
            val resultBg = if (isRejected) {
                MaterialTheme.colorScheme.errorContainer
            } else {
                semantic.successContainer
            }
            val resultFg = if (isRejected) {
                MaterialTheme.colorScheme.onErrorContainer
            } else {
                semantic.onSuccessContainer
            }
            Surface(
                color = resultBg,
                shape = RoundedCornerShape(14.dp),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Text(
                        text = if (isRejected) {
                            "Phiếu đã đóng — Từ chối bảo hành"
                        } else {
                            "Phiếu đã hoàn tất — Đã trả máy cho khách"
                        },
                        style = MaterialTheme.typography.titleSmall,
                        color = resultFg,
                    )
                    if (!ticket.resolutionNote.isNullOrBlank()) {
                        Text(
                            text = ticket.resolutionNote,
                            style = MaterialTheme.typography.bodyMedium,
                            color = resultFg,
                        )
                    }
                    ticket.closedAt?.takeIf { it.isNotBlank() }?.let { closed ->
                        val rel = DeviceUiFormatters.formatRelativeTimeVi(closed)
                        if (rel.label.isNotEmpty()) {
                            Text(
                                text = "Đóng ${rel.label}",
                                style = MaterialTheme.typography.labelMedium,
                                color = resultFg,
                            )
                        }
                    }
                }
            }
        } else {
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
                        text = "Chọn bước xử lý tiếp theo",
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                    )

                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        ticket.allowedNextStatuses.forEach { nextStatus ->
                            WarrantyTargetOptionCard(
                                targetStatus = nextStatus,
                                isUnassigned = isUnassigned,
                                selected = uiState.selectedTargetStatus == nextStatus,
                                enabled = !uiState.isUpdatingStatus,
                                onClick = { onSelectTargetStatus(nextStatus) },
                            )
                        }
                    }

                    val isClosing = uiState.requiresResolutionNote
                    val isReject = uiState.selectedTargetStatus == "REJECTED"

                    if (isClosing) {
                        val warnBg = if (isReject) {
                            MaterialTheme.colorScheme.errorContainer
                        } else {
                            semantic.warningContainer
                        }
                        val warnFg = if (isReject) {
                            MaterialTheme.colorScheme.onErrorContainer
                        } else {
                            semantic.onWarningContainer
                        }
                        Surface(
                            color = warnBg,
                            shape = RoundedCornerShape(12.dp),
                            modifier = Modifier.fillMaxWidth(),
                        ) {
                            Row(
                                modifier = Modifier.padding(12.dp),
                                verticalAlignment = Alignment.Top,
                                horizontalArrangement = Arrangement.spacedBy(10.dp),
                            ) {
                                Icon(
                                    imageVector = Icons.Outlined.WarningAmber,
                                    contentDescription = null,
                                    tint = warnFg,
                                    modifier = Modifier.size(20.dp),
                                )
                                Text(
                                    text = "Lưu ý quan trọng: Khi xác nhận đóng phiếu, thiết bị sẽ tự động chuyển về trạng thái Đã bán lẻ và không thể mở lại phiếu bảo hành này.",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = warnFg,
                                )
                            }
                        }
                    }

                    val trimmedLength = uiState.resolutionNote.trim().length
                    OutlinedTextField(
                        value = uiState.resolutionNote,
                        onValueChange = onResolutionNoteChange,
                        label = {
                            Text(
                                when {
                                    isClosing && isReject -> "Lý do từ chối bảo hành *"
                                    isClosing -> "Kết quả sửa chữa & bàn giao *"
                                    else -> "Ghi chú chẩn đoán / tiến độ (tùy chọn)"
                                },
                            )
                        },
                        placeholder = {
                            Text(
                                when (uiState.selectedTargetStatus) {
                                    "DIAGNOSING" -> "Ví dụ: Đã nhận máy, đang kiểm tra nguồn và loa..."
                                    "REPAIRING" -> "Ví dụ: Xác định lỗi cáp loa, bắt đầu thay mới..."
                                    "REJECTED" -> "Ví dụ: Máy có dấu hiệu vào nước làm oxy hóa bo mạch..."
                                    "COMPLETED" -> "Ví dụ: Đã thay loa ngoài bảo hành miễn phí, đo kiểm đạt chuẩn..."
                                    else -> "Chọn bước xử lý ở trên rồi nhập biên bản..."
                                },
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                            )
                        },
                        isError = uiState.noteValidationError != null,
                        supportingText = {
                            when {
                                uiState.noteValidationError != null -> {
                                    Text(uiState.noteValidationError)
                                }
                                isClosing -> {
                                    Text(
                                        "Biên bản bắt buộc tối thiểu $MIN_WARRANTY_CLOSING_NOTE_LENGTH ký tự (đã nhập $trimmedLength/$MIN_WARRANTY_CLOSING_NOTE_LENGTH).",
                                    )
                                }
                            }
                        },
                        minLines = 3,
                        maxLines = 5,
                        enabled = !uiState.isUpdatingStatus,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            }
        }
    }
}

@Composable
private fun WarrantyTargetOptionCard(
    targetStatus: String,
    isUnassigned: Boolean,
    selected: Boolean,
    enabled: Boolean,
    onClick: () -> Unit,
) {
    val semantic = LocalSemanticColors.current
    val isReject = targetStatus == "REJECTED"
    val isCompleted = targetStatus == "COMPLETED"

    val borderColor = when {
        selected && isReject -> MaterialTheme.colorScheme.error
        selected && isCompleted -> semantic.successAccent
        selected -> MaterialTheme.colorScheme.primary
        else -> MaterialTheme.colorScheme.outlineVariant
    }
    val bgColor = when {
        selected && isReject -> MaterialTheme.colorScheme.errorContainer
        selected && isCompleted -> semantic.successContainer
        selected -> semantic.infoContainer
        else -> MaterialTheme.colorScheme.surfaceContainerLow
    }
    val fgColor = when {
        selected && isReject -> MaterialTheme.colorScheme.onErrorContainer
        selected && isCompleted -> semantic.onSuccessContainer
        selected -> semantic.onInfoContainer
        else -> MaterialTheme.colorScheme.onSurface
    }

    val title = warrantyDetailActionLabel(targetStatus, isUnassigned)
    val subtitle = when (targetStatus) {
        "DIAGNOSING" -> "Tiếp nhận thiết bị tại bàn kỹ thuật để kiểm tra nguyên nhân lỗi"
        "REPAIRING" -> "Đã xác định lỗi thuộc phạm vi bảo hành và tiến hành khắc phục"
        "COMPLETED" -> "Đã sửa chữa đạt chuẩn, đóng phiếu và bàn giao máy cho khách"
        "REJECTED" -> "Lỗi do rơi vỡ, vào nước hoặc can thiệp ngoài phạm vi bảo hành"
        else -> ""
    }

    Surface(
        color = bgColor,
        shape = RoundedCornerShape(12.dp),
        border = BorderStroke(if (selected) 2.dp else 1.dp, borderColor),
        modifier = Modifier
            .fillMaxWidth()
            .clickable(enabled = enabled, onClick = onClick),
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 14.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Icon(
                imageVector = if (selected) {
                    Icons.Outlined.CheckCircleOutline
                } else {
                    Icons.Outlined.RadioButtonUnchecked
                },
                contentDescription = null,
                tint = if (selected) borderColor else MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.size(22.dp),
            )
            Column(
                modifier = Modifier.weight(1f),
                verticalArrangement = Arrangement.spacedBy(2.dp),
            ) {
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleSmall,
                    color = fgColor,
                )
                if (subtitle.isNotEmpty()) {
                    Text(
                        text = subtitle,
                        style = MaterialTheme.typography.bodySmall,
                        color = if (selected) fgColor else MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
    }
}

@Composable
private fun WarrantyConnectedStepper(currentStatus: String) {
    val semantic = LocalSemanticColors.current
    val isRejectedFinal = currentStatus == "REJECTED"
    val steps = listOf(
        "Tiếp nhận",
        "Kiểm tra",
        "Sửa chữa",
        if (isRejectedFinal) "Từ chối" else "Hoàn tất",
    )
    val currentIndex = when (currentStatus) {
        "RECEIVED" -> 0
        "DIAGNOSING" -> 1
        "REPAIRING" -> 2
        "COMPLETED", "REJECTED" -> 3
        else -> 0
    }

    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            steps.indices.forEach { idx ->
                val isCompletedStep = idx < currentIndex || (idx == 3 && currentStatus == "COMPLETED")
                val isCurrentStep = idx == currentIndex && currentStatus != "COMPLETED"

                val circleSize = 26.dp
                when {
                    idx == 3 && isRejectedFinal -> {
                        Box(
                            modifier = Modifier
                                .size(circleSize)
                                .clip(CircleShape)
                                .background(MaterialTheme.colorScheme.error),
                            contentAlignment = Alignment.Center,
                        ) {
                            Text(
                                text = "!",
                                style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.Bold),
                                color = MaterialTheme.colorScheme.onError,
                            )
                        }
                    }
                    isCompletedStep -> {
                        Box(
                            modifier = Modifier
                                .size(circleSize)
                                .clip(CircleShape)
                                .background(semantic.successAccent),
                            contentAlignment = Alignment.Center,
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.Check,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.surface,
                                modifier = Modifier.size(15.dp),
                            )
                        }
                    }
                    isCurrentStep -> {
                        Box(
                            modifier = Modifier
                                .size(circleSize)
                                .clip(CircleShape)
                                .background(semantic.infoContainer)
                                .border(2.dp, semantic.infoAccent, CircleShape),
                            contentAlignment = Alignment.Center,
                        ) {
                            Text(
                                text = "${idx + 1}",
                                style = MaterialTheme.typography.labelSmall.copy(fontWeight = FontWeight.Bold),
                                color = semantic.onInfoContainer,
                            )
                        }
                    }
                    else -> {
                        Box(
                            modifier = Modifier
                                .size(circleSize)
                                .clip(CircleShape)
                                .border(1.5.dp, MaterialTheme.colorScheme.outlineVariant, CircleShape),
                            contentAlignment = Alignment.Center,
                        ) {
                            Text(
                                text = "${idx + 1}",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }

                if (idx < steps.lastIndex) {
                    val connectorActive = idx < currentIndex
                    Box(
                        modifier = Modifier
                            .weight(1f)
                            .height(2.dp)
                            .background(
                                if (connectorActive) {
                                    semantic.successAccent
                                } else {
                                    MaterialTheme.colorScheme.outlineVariant
                                },
                            ),
                    )
                }
            }
        }

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            steps.forEachIndexed { idx, label ->
                val isCurrent = idx == currentIndex
                val isPassed = idx < currentIndex
                val textColor = when {
                    idx == 3 && isRejectedFinal -> MaterialTheme.colorScheme.error
                    isCurrent -> MaterialTheme.colorScheme.onSurface
                    isPassed -> semantic.onSuccessContainer
                    else -> MaterialTheme.colorScheme.onSurfaceVariant
                }
                Text(
                    text = label,
                    style = if (isCurrent) {
                        MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.Bold)
                    } else {
                        MaterialTheme.typography.labelSmall
                    },
                    color = textColor,
                    textAlign = TextAlign.Center,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f),
                )
            }
        }
    }
}

internal fun warrantyDetailActionLabel(
    targetStatus: String,
    isUnassigned: Boolean,
): String = when (targetStatus) {
    "DIAGNOSING" -> if (isUnassigned) "Nhận xử lý & bắt đầu kiểm tra" else "Bắt đầu kiểm tra"
    "REPAIRING" -> if (isUnassigned) "Nhận xử lý & chuyển sửa chữa" else "Chuyển sang sửa chữa"
    "COMPLETED" -> if (isUnassigned) "Nhận xử lý & hoàn tất trả máy" else "Hoàn tất trả máy"
    "REJECTED" -> if (isUnassigned) "Nhận xử lý & từ chối bảo hành" else "Từ chối bảo hành"
    else -> "Xác nhận cập nhật"
}

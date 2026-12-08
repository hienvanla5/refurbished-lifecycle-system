package com.hienvla05.deviceinspection.ui.refurbish

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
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
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.CheckCircleOutline
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Verified
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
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
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.hienvla05.deviceinspection.data.remote.dto.CompleteRefurbishPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceReplacementSummaryDto
import com.hienvla05.deviceinspection.ui.common.DeviceUiFormatters
import com.hienvla05.deviceinspection.ui.common.KeyValueMetaRow
import com.hienvla05.deviceinspection.ui.common.SemanticStatusPill
import com.hienvla05.deviceinspection.ui.common.SemanticTone
import com.hienvla05.deviceinspection.ui.theme.LocalSemanticColors

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun RefurbishDetailScreen(
    uiState: RefurbishUiState,
    onNavigateBack: () -> Unit,
    onRetry: () -> Unit,
    onToggleReplacement: (String) -> Unit,
    onCompletionNoteChange: (String) -> Unit,
    onRequestConfirmComplete: () -> Unit,
    onDismissConfirmDialog: () -> Unit,
    onConfirmComplete: () -> Unit,
    onSnackbarShown: () -> Unit,
) {
    val snackbarHostState = remember { SnackbarHostState() }
    var copiedNotice by remember { mutableStateOf<String?>(null) }
    var showDiscardNoteDialog by remember { mutableStateOf(false) }

    val hasUnsavedNote = uiState.completionNote.isNotBlank() && uiState.pendingReplacements.isNotEmpty()
    val handleBack = {
        if (uiState.isSubmittingCompletion) {
            Unit
        } else if (hasUnsavedNote) {
            showDiscardNoteDialog = true
        } else {
            onNavigateBack()
        }
    }

    BackHandler(enabled = uiState.isSubmittingCompletion || hasUnsavedNote) {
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

    val summary = uiState.activeDeviceSummary
    val detail = uiState.activeDeviceDetail
    val receiptCode = detail?.receiptCode ?: summary?.receiptCode
    val pending = uiState.pendingReplacements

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
                        enabled = !uiState.isSubmittingCompletion,
                        modifier = Modifier.size(48.dp),
                    ) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Outlined.ArrowBack,
                            contentDescription = "Quay lại danh sách thay linh kiện",
                        )
                    }
                },
                title = {
                    Text(
                        text = receiptCode ?: "Chi tiết thay linh kiện",
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                },
            )
        },
        bottomBar = {
            if (!uiState.isLoadingDetail && uiState.detailErrorMessage == null && pending.isNotEmpty()) {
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
                            onClick = onRequestConfirmComplete,
                            enabled = !uiState.isSubmittingCompletion && uiState.selectedReplacementIds.isNotEmpty(),
                            shape = RoundedCornerShape(12.dp),
                            modifier = Modifier
                                .fillMaxWidth()
                                .heightIn(min = 52.dp),
                        ) {
                            if (uiState.isSubmittingCompletion) {
                                CircularProgressIndicator(
                                    modifier = Modifier.size(18.dp),
                                    strokeWidth = 2.dp,
                                    color = MaterialTheme.colorScheme.onPrimary,
                                )
                                Spacer(modifier = Modifier.width(8.dp))
                                Text("Đang xác nhận hoàn tất...")
                            } else {
                                Icon(
                                    imageVector = Icons.Outlined.CheckCircleOutline,
                                    contentDescription = null,
                                    modifier = Modifier.size(20.dp),
                                )
                                Spacer(modifier = Modifier.width(8.dp))
                                Text("Xác nhận đã thay xong (${uiState.selectedReplacementIds.size})")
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
            when {
                uiState.isLoadingDetail && detail == null -> {
                    Box(
                        modifier = Modifier.fillMaxSize(),
                        contentAlignment = Alignment.Center,
                    ) {
                        Column(
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(10.dp),
                        ) {
                            CircularProgressIndicator()
                            Text(
                                text = "Đang tải danh sách linh kiện đã xuất kho...",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }
                uiState.detailErrorMessage != null && detail == null -> {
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
                            text = uiState.detailErrorMessage,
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
                else -> {
                    val modelSource = detail?.deviceModel ?: summary?.deviceModel
                    val headline = if (modelSource != null) {
                        DeviceUiFormatters.formatModelHeadline(
                            brand = modelSource.brand,
                            modelName = modelSource.modelName,
                            storageCapacity = modelSource.storageCapacity,
                        )
                    } else {
                        "Thiết bị thay linh kiện"
                    }
                    val imei1 = detail?.imei1 ?: summary?.imei1.orEmpty()
                    val colorVi = DeviceUiFormatters.localizeColorName(detail?.color ?: summary?.color)
                    val replacements = uiState.activeReplacements
                    val inspection = detail?.latestInspection
                    val gradeCapHint = DeviceUiFormatters.gradeCapExplanationVi(
                        score = inspection?.overallScore,
                        grade = inspection?.overallGrade,
                        hasReplacements = replacements.isNotEmpty(),
                    )

                    Column(
                        modifier = Modifier
                            .fillMaxSize()
                            .verticalScroll(rememberScrollState())
                            .padding(horizontal = 16.dp, vertical = 14.dp),
                        verticalArrangement = Arrangement.spacedBy(14.dp),
                    ) {
                        uiState.completionResult?.let { result ->
                            RefurbishCompletionResultCard(result = result)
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
                                        text = if (pending.isEmpty() && replacements.isNotEmpty()) {
                                            "Chờ khóa hồ sơ"
                                        } else {
                                            "Cần thay ${pending.size} linh kiện"
                                        },
                                        tone = if (pending.isEmpty() && replacements.isNotEmpty()) {
                                            SemanticTone.SUCCESS
                                        } else {
                                            SemanticTone.WARNING
                                        },
                                    )
                                }

                                HorizontalDivider()

                                if (!receiptCode.isNullOrBlank()) {
                                    KeyValueMetaRow(
                                        label = "Mã phiếu",
                                        value = receiptCode,
                                        isMono = true,
                                        copyValue = receiptCode,
                                        copyLabel = "mã phiếu",
                                        onCopied = { copiedNotice = it },
                                    )
                                }
                                if (imei1.isNotBlank()) {
                                    KeyValueMetaRow(
                                        label = "IMEI 1",
                                        value = imei1,
                                        isMono = true,
                                        copyValue = imei1,
                                        copyLabel = "IMEI 1",
                                        onCopied = { copiedNotice = it },
                                    )
                                }
                                if (colorVi.isNotEmpty()) {
                                    KeyValueMetaRow(
                                        label = "Màu sắc",
                                        value = colorVi,
                                    )
                                }
                                if (inspection != null) {
                                    KeyValueMetaRow(
                                        label = "Điểm & Phân hạng",
                                        value = "${inspection.overallScore}/100 · ${DeviceUiFormatters.gradeLabel(inspection.overallGrade)}",
                                    )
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
                                    text = "Linh kiện đã xuất kho (${uiState.completedReplacements.size}/${replacements.size} xong)",
                                    style = MaterialTheme.typography.titleMedium,
                                    color = MaterialTheme.colorScheme.onSurface,
                                )

                                if (replacements.isEmpty()) {
                                    Text(
                                        text = "Chưa có linh kiện xuất kho nào gắn với hồ sơ này.",
                                        style = MaterialTheme.typography.bodyMedium,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    )
                                } else {
                                    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                        replacements.forEach { rep ->
                                            ReplacementPartChecklistRow(
                                                item = rep,
                                                isSelected = rep.replacementId in uiState.selectedReplacementIds,
                                                enabled = !rep.isCompleted && !uiState.isSubmittingCompletion,
                                                onToggle = { onToggleReplacement(rep.replacementId) },
                                            )
                                        }
                                    }
                                }

                                if (pending.isNotEmpty()) {
                                    HorizontalDivider()
                                    OutlinedTextField(
                                        value = uiState.completionNote,
                                        onValueChange = onCompletionNoteChange,
                                        label = { Text("Ghi chú nghiệm thu sau thay (tùy chọn)") },
                                        placeholder = { Text("Ví dụ: Đã lắp pin mới, dòng sạc ổn định") },
                                        minLines = 2,
                                        maxLines = 4,
                                        enabled = !uiState.isSubmittingCompletion,
                                        modifier = Modifier.fillMaxWidth(),
                                    )
                                } else if (replacements.isNotEmpty() && uiState.completionResult == null) {
                                    val semantic = LocalSemanticColors.current
                                    Surface(
                                        color = semantic.successContainer,
                                        shape = RoundedCornerShape(12.dp),
                                        modifier = Modifier.fillMaxWidth(),
                                    ) {
                                        Row(
                                            modifier = Modifier.padding(14.dp),
                                            horizontalArrangement = Arrangement.spacedBy(10.dp),
                                            verticalAlignment = Alignment.CenterVertically,
                                        ) {
                                            Icon(
                                                imageVector = Icons.Outlined.Verified,
                                                contentDescription = null,
                                                tint = semantic.onSuccessContainer,
                                            )
                                            Text(
                                                text = "Toàn bộ linh kiện đã xác nhận lắp đặt xong. Hồ sơ đang chờ Quản trị viên chốt giá và niêm phong.",
                                                style = MaterialTheme.typography.bodySmall,
                                                color = semantic.onSuccessContainer,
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

    if (uiState.showConfirmCompleteDialog) {
        val selectedCount = uiState.selectedReplacementIds.size
        AlertDialog(
            onDismissRequest = onDismissConfirmDialog,
            title = { Text("Xác nhận đã thay xong linh kiện?") },
            text = {
                Text(
                    "Hệ thống sẽ ghi nhận bạn đã hoàn tất lắp đặt $selectedCount linh kiện và tự động tính lại điểm chất lượng, phân hạng của thiết bị.",
                )
            },
            confirmButton = {
                Button(
                    onClick = onConfirmComplete,
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Text("Xác nhận hoàn tất")
                }
            },
            dismissButton = {
                TextButton(
                    onClick = onDismissConfirmDialog,
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Text("Kiểm tra lại")
                }
            },
        )
    }

    if (showDiscardNoteDialog) {
        AlertDialog(
            onDismissRequest = { showDiscardNoteDialog = false },
            title = { Text("Bỏ ghi chú đang nhập?") },
            text = {
                Text("Ghi chú nghiệm thu chưa được gửi xác nhận. Bạn có muốn rời màn hình này không?")
            },
            confirmButton = {
                Button(
                    onClick = {
                        showDiscardNoteDialog = false
                        onNavigateBack()
                    },
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Text("Rời màn hình")
                }
            },
            dismissButton = {
                TextButton(
                    onClick = { showDiscardNoteDialog = false },
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Text("Ở lại")
                }
            },
        )
    }
}

@Composable
private fun ReplacementPartChecklistRow(
    item: DeviceReplacementSummaryDto,
    isSelected: Boolean,
    enabled: Boolean,
    onToggle: () -> Unit,
) {
    val semantic = LocalSemanticColors.current
    val borderColor = when {
        item.isCompleted -> semantic.successAccent
        isSelected -> MaterialTheme.colorScheme.primary
        else -> MaterialTheme.colorScheme.outlineVariant
    }
    val containerColor = when {
        item.isCompleted -> semantic.successContainer.copy(alpha = 0.55f)
        isSelected -> MaterialTheme.colorScheme.surfaceContainerLow
        else -> MaterialTheme.colorScheme.surface
    }

    Surface(
        color = containerColor,
        shape = RoundedCornerShape(12.dp),
        border = BorderStroke(if (isSelected && !item.isCompleted) 1.5.dp else 1.dp, borderColor),
        modifier = Modifier
            .fillMaxWidth()
            .clickable(enabled = enabled, onClick = onToggle),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 10.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            if (item.isCompleted) {
                Box(
                    modifier = Modifier.size(48.dp),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(
                        imageVector = Icons.Outlined.CheckCircle,
                        contentDescription = "Đã thay xong",
                        tint = semantic.successAccent,
                    )
                }
            } else {
                Checkbox(
                    checked = isSelected,
                    onCheckedChange = { onToggle() },
                    enabled = enabled,
                )
            }

            Column(
                modifier = Modifier.weight(1f),
                verticalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                Text(
                    text = item.partName,
                    style = MaterialTheme.typography.titleSmall,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                Text(
                    text = "${item.partCode} · Số lượng: ${item.quantity}",
                    style = MaterialTheme.typography.bodySmall.copy(
                        fontFamily = FontFamily.Monospace,
                    ),
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Text(
                    text = if (item.isCompleted) {
                        val byName = item.replacedByName?.takeIf { it.isNotBlank() } ?: "Kỹ thuật viên"
                        "Đã lắp xong · $byName"
                    } else {
                        "Chờ xác nhận lắp đặt"
                    },
                    style = MaterialTheme.typography.bodySmall,
                    color = if (item.isCompleted) {
                        semantic.onSuccessContainer
                    } else {
                        MaterialTheme.colorScheme.onSurfaceVariant
                    },
                )
            }
        }
    }
}

@Composable
private fun RefurbishCompletionResultCard(result: CompleteRefurbishPayloadDto) {
    val semantic = LocalSemanticColors.current
    val gradeCapHint = DeviceUiFormatters.gradeCapExplanationVi(
        score = result.overallScore,
        grade = result.overallGrade,
        hasReplacements = result.totalReplacements > 0,
    )

    Surface(
        color = semantic.successContainer,
        shape = RoundedCornerShape(14.dp),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Icon(
                    imageVector = Icons.Outlined.Verified,
                    contentDescription = null,
                    tint = semantic.onSuccessContainer,
                    modifier = Modifier.size(22.dp),
                )
                Text(
                    text = if (result.readyForLock) {
                        "Đã hoàn tất lắp đặt toàn bộ linh kiện"
                    } else {
                        "Đã cập nhật ${result.completedReplacements}/${result.totalReplacements} linh kiện"
                    },
                    style = MaterialTheme.typography.titleSmall,
                    color = semantic.onSuccessContainer,
                )
            }

            val scoreDeltaText = buildString {
                append("Điểm cập nhật: ${result.previousOverallScore} → ${result.overallScore}/100")
                if (result.restoredPoints > 0) {
                    append(" (+${result.restoredPoints})")
                }
                append(" · ${DeviceUiFormatters.gradeLabel(result.overallGrade)}")
            }
            Text(
                text = scoreDeltaText,
                style = MaterialTheme.typography.bodyMedium.copy(
                    fontWeight = FontWeight.SemiBold,
                    fontFeatureSettings = "tnum",
                ),
                color = semantic.onSuccessContainer,
            )

            if (gradeCapHint != null) {
                Text(
                    text = gradeCapHint,
                    style = MaterialTheme.typography.bodySmall,
                    color = semantic.onSuccessContainer,
                )
            }

            Text(
                text = if (result.readyForLock) {
                    "Hồ sơ đã sẵn sàng để Quản trị viên chốt giá bán lẻ và niêm phong."
                } else {
                    "Vẫn còn ${result.pendingReplacements} linh kiện chờ lắp đặt trước khi khóa hồ sơ."
                },
                style = MaterialTheme.typography.bodySmall,
                color = semantic.onSuccessContainer,
            )
        }
    }
}

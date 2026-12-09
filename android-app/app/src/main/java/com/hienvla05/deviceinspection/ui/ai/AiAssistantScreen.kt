package com.hienvla05.deviceinspection.ui.ai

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
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.automirrored.outlined.Send
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.Build
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.DeleteSweep
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.Inventory2
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material.icons.outlined.WarningAmber
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledIconButton
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.SuggestionChip
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.hienvla05.deviceinspection.data.remote.dto.AiSuggestedPartDto
import com.hienvla05.deviceinspection.data.repository.AiAssistantRepository
import com.hienvla05.deviceinspection.domain.scoring.InspectionResultStatus
import com.hienvla05.deviceinspection.ui.checklist.CriterionAssessmentState
import com.hienvla05.deviceinspection.ui.common.DeviceUiFormatters
import com.hienvla05.deviceinspection.ui.common.SemanticStatusPill
import com.hienvla05.deviceinspection.ui.common.SemanticTone
import com.hienvla05.deviceinspection.ui.theme.LocalSemanticColors

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AiAssistantScreen(
    uiState: AiAssistantUiState,
    checklistItems: List<CriterionAssessmentState>,
    onNavigateBack: () -> Unit,
    onInputTextChange: (String) -> Unit,
    onSendCurrentInput: () -> Unit,
    onSendQuickPrompt: (String) -> Unit,
    onRetryErrorEntry: (AiChatEntry.ErrorNotice) -> Unit,
    onClearFocusCriteria: () -> Unit,
    onClearConversation: () -> Unit,
    onAttachSuggestedPart: (criteriaId: String, part: AiSuggestedPartDto) -> Unit,
    onRequestPickTargetCriterion: (AiSuggestedPartDto) -> Unit,
    onDismissTargetCriterionPicker: () -> Unit,
    onSnackbarShown: () -> Unit,
) {
    val snackbarHostState = remember { SnackbarHostState() }
    val listState = rememberLazyListState()

    val focusItem = remember(uiState.focusCriteriaId, checklistItems) {
        uiState.focusCriteriaId?.let { id ->
            checklistItems.firstOrNull { it.criterion.criteriaId.equals(id, ignoreCase = true) }
        }
    }
    val issueCount = remember(checklistItems) {
        checklistItems.count { it.hasIssue }
    }
    val quickPrompts = remember(uiState.focusCriteriaId) {
        AiAssistantViewModel.quickSymptomSuggestionsFor(uiState.focusCriteriaId)
    }

    LaunchedEffect(uiState.snackbarMessage) {
        val message = uiState.snackbarMessage ?: return@LaunchedEffect
        snackbarHostState.showSnackbar(message)
        onSnackbarShown()
    }

    LaunchedEffect(uiState.messages.size, uiState.isSending) {
        if (uiState.messages.isNotEmpty() || uiState.isSending) {
            val lastIndex = uiState.messages.size + if (uiState.isSending) 1 else 0
            listState.animateScrollToItem(lastIndex)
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
                        onClick = onNavigateBack,
                        modifier = Modifier.size(48.dp),
                    ) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Outlined.ArrowBack,
                            contentDescription = "Quay lại bảng kiểm định",
                        )
                    }
                },
                title = {
                    Column {
                        Text(
                            text = "Trợ lý chẩn đoán",
                            style = MaterialTheme.typography.titleMedium,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                        val subtitle = buildString {
                            if (uiState.modelHeadline.isNotBlank()) {
                                append(uiState.modelHeadline)
                            }
                            if (uiState.receiptCode.isNotBlank()) {
                                if (isNotEmpty()) append(" · ")
                                append(uiState.receiptCode)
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
                    if (uiState.messages.isNotEmpty() && !uiState.isSending) {
                        IconButton(
                            onClick = onClearConversation,
                            modifier = Modifier.size(48.dp),
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.DeleteSweep,
                                contentDescription = "Bắt đầu hội thoại mới",
                            )
                        }
                    }
                },
            )
        },
        bottomBar = {
            AiComposerBottomBar(
                inputText = uiState.inputText,
                isSending = uiState.isSending,
                canSend = uiState.canSend,
                showMinLengthHint = uiState.showMinLengthHint,
                onInputTextChange = onInputTextChange,
                onSendClick = onSendCurrentInput,
            )
        },
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .consumeWindowInsets(innerPadding),
        ) {
            if (focusItem != null || issueCount > 0) {
                AiContextStrip(
                    focusItem = focusItem,
                    issueCount = issueCount,
                    onClearFocusCriteria = onClearFocusCriteria,
                )
            }

            LazyColumn(
                state = listState,
                modifier = Modifier
                    .weight(1f)
                    .fillMaxWidth(),
                contentPadding = PaddingValues(horizontal = 16.dp, vertical = 14.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                if (uiState.messages.isEmpty() && !uiState.isSending) {
                    item(key = "welcome_card") {
                        AiWelcomeAndQuickPromptsCard(
                            focusCriterionName = focusItem?.criterion?.criteriaName,
                            quickPrompts = quickPrompts,
                            isSending = uiState.isSending,
                            onSelectPrompt = onSendQuickPrompt,
                        )
                    }
                } else {
                    item(key = "quick_prompts_inline") {
                        AiCompactQuickPromptStrip(
                            quickPrompts = quickPrompts,
                            isSending = uiState.isSending,
                            onSelectPrompt = onSendQuickPrompt,
                        )
                    }
                }

                items(uiState.messages, key = { it.id }) { entry ->
                    when (entry) {
                        is AiChatEntry.TechnicianPrompt -> {
                            TechnicianPromptBubble(entry = entry)
                        }
                        is AiChatEntry.AssistantReply -> {
                            AssistantReplyBlock(
                                entry = entry,
                                activeFocusCriteriaId = uiState.focusCriteriaId,
                                checklistItems = checklistItems,
                                onAttachPart = { part ->
                                    val targetId = AiAssistantViewModel.resolveAutoTargetCriteriaId(
                                        part = part,
                                        focusCriteriaId = uiState.focusCriteriaId ?: entry.focusCriteriaId,
                                        checklistItems = checklistItems,
                                    )
                                    if (targetId != null) {
                                        onAttachSuggestedPart(targetId, part)
                                    } else {
                                        onRequestPickTargetCriterion(part)
                                    }
                                },
                            )
                        }
                        is AiChatEntry.ErrorNotice -> {
                            AssistantErrorCard(
                                entry = entry,
                                isSending = uiState.isSending,
                                onRetry = { onRetryErrorEntry(entry) },
                                onNavigateBack = onNavigateBack,
                            )
                        }
                    }
                }

                if (uiState.isSending) {
                    item(key = "loading_turn") {
                        AssistantLoadingBubble()
                    }
                }
            }
        }
    }

    val partForPicker = uiState.pendingPartForTargetPicker
    if (partForPicker != null) {
        TargetCriterionPickerDialog(
            part = partForPicker,
            checklistItems = checklistItems,
            onSelectCriterion = { criteriaId ->
                onDismissTargetCriterionPicker()
                onAttachSuggestedPart(criteriaId, partForPicker)
            },
            onDismiss = onDismissTargetCriterionPicker,
        )
    }
}

@Composable
private fun AiContextStrip(
    focusItem: CriterionAssessmentState?,
    issueCount: Int,
    onClearFocusCriteria: () -> Unit,
) {
    Surface(
        color = MaterialTheme.colorScheme.surfaceContainerLow,
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 16.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Icon(
                    imageVector = Icons.Outlined.AutoAwesome,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(18.dp),
                )
                Column(
                    modifier = Modifier.weight(1f),
                    verticalArrangement = Arrangement.spacedBy(2.dp),
                ) {
                    if (focusItem != null) {
                        val orderLabel = focusItem.criterion.displayOrder.toString().padStart(2, '0')
                        Text(
                            text = "Hạng mục $orderLabel: ${focusItem.criterion.criteriaName}",
                            style = MaterialTheme.typography.labelLarge,
                            color = MaterialTheme.colorScheme.onSurface,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis,
                        )
                        val attachedPart = focusItem.suggestedPart
                        if (attachedPart != null) {
                            Text(
                                text = "Đang gắn: ${attachedPart.partCode}",
                                style = MaterialTheme.typography.bodySmall.copy(
                                    fontFamily = FontFamily.Monospace,
                                ),
                                color = MaterialTheme.colorScheme.primary,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                            )
                        }
                    } else if (issueCount > 0) {
                        Text(
                            text = "Đã đồng bộ ngữ cảnh $issueCount hạng mục đang ghi nhận lỗi",
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                }
                if (focusItem != null) {
                    IconButton(
                        onClick = onClearFocusCriteria,
                        modifier = Modifier.size(48.dp),
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.Close,
                            contentDescription = "Chuyển sang hỏi tổng quát",
                            modifier = Modifier.size(18.dp),
                        )
                    }
                }
            }
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun AiWelcomeAndQuickPromptsCard(
    focusCriterionName: String?,
    quickPrompts: List<String>,
    isSending: Boolean,
    onSelectPrompt: (String) -> Unit,
) {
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
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Box(
                    modifier = Modifier
                        .size(36.dp)
                        .clip(CircleShape)
                        .background(MaterialTheme.colorScheme.primaryContainer),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(
                        imageVector = Icons.Outlined.AutoAwesome,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.onPrimaryContainer,
                        modifier = Modifier.size(20.dp),
                    )
                }
                Text(
                    text = if (focusCriterionName != null) {
                        "Chẩn đoán nhanh lỗi $focusCriterionName"
                    } else {
                        "Chẩn đoán lỗi & tìm linh kiện kho"
                    },
                    style = MaterialTheme.typography.titleSmall,
                    color = MaterialTheme.colorScheme.onSurface,
                    modifier = Modifier.weight(1f),
                )
            }

            Text(
                text = "Mô tả triệu chứng đo kiểm hoặc mã IC trên bo mạch để nhận hướng dẫn đo nhanh và danh sách linh kiện tương thích có sẵn trong kho.",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )

            Text(
                text = "Gợi ý triệu chứng thường gặp",
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.onSurface,
            )

            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                quickPrompts.forEach { prompt ->
                    SuggestionChip(
                        onClick = { if (!isSending) onSelectPrompt(prompt) },
                        enabled = !isSending,
                        label = {
                            Text(
                                text = prompt,
                                style = MaterialTheme.typography.bodySmall,
                            )
                        },
                        modifier = Modifier.heightIn(min = 48.dp),
                    )
                }
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun AiCompactQuickPromptStrip(
    quickPrompts: List<String>,
    isSending: Boolean,
    onSelectPrompt: (String) -> Unit,
) {
    FlowRow(
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
        modifier = Modifier.fillMaxWidth(),
    ) {
        quickPrompts.take(2).forEach { prompt ->
            SuggestionChip(
                onClick = { if (!isSending) onSelectPrompt(prompt) },
                enabled = !isSending,
                label = {
                    Text(
                        text = prompt,
                        style = MaterialTheme.typography.labelMedium,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                },
                modifier = Modifier.heightIn(min = 48.dp),
            )
        }
    }
}

@Composable
private fun TechnicianPromptBubble(
    entry: AiChatEntry.TechnicianPrompt,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.End,
    ) {
        Surface(
            color = MaterialTheme.colorScheme.primary,
            contentColor = MaterialTheme.colorScheme.onPrimary,
            shape = RoundedCornerShape(
                topStart = 16.dp,
                topEnd = 4.dp,
                bottomEnd = 16.dp,
                bottomStart = 16.dp,
            ),
            modifier = Modifier.widthIn(max = 304.dp),
        ) {
            Column(
                modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                if (!entry.focusCriterionLabel.isNullOrBlank()) {
                    Text(
                        text = entry.focusCriterionLabel,
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onPrimary.copy(alpha = 0.85f),
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
                Text(
                    text = entry.symptom,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onPrimary,
                )
            }
        }
    }
}

@Composable
private fun AssistantLoadingBubble() {
    Surface(
        color = MaterialTheme.colorScheme.surfaceContainerLow,
        shape = RoundedCornerShape(16.dp),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 14.dp, vertical = 14.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            CircularProgressIndicator(
                modifier = Modifier.size(20.dp),
                strokeWidth = 2.2.dp,
            )
            Text(
                text = "Đang phân tích triệu chứng và đối chiếu kho linh kiện...",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.weight(1f),
            )
        }
    }
}

@Composable
private fun AssistantReplyBlock(
    entry: AiChatEntry.AssistantReply,
    activeFocusCriteriaId: String?,
    checklistItems: List<CriterionAssessmentState>,
    onAttachPart: (AiSuggestedPartDto) -> Unit,
) {
    val semanticColors = LocalSemanticColors.current
    val effectiveFocusId = activeFocusCriteriaId ?: entry.focusCriteriaId
    val focusItem = remember(effectiveFocusId, checklistItems) {
        effectiveFocusId?.let { id ->
            checklistItems.firstOrNull { it.criterion.criteriaId.equals(id, ignoreCase = true) }
        }
    }

    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        // Banner chế độ dự phòng (RDL-04-US-004-TC-02)
        if (entry.isFallback) {
            Surface(
                color = semanticColors.warningContainer,
                shape = RoundedCornerShape(14.dp),
                border = BorderStroke(1.dp, semanticColors.warningAccent),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Row(
                    modifier = Modifier.padding(12.dp),
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                    verticalAlignment = Alignment.Top,
                ) {
                    Icon(
                        imageVector = Icons.Outlined.WarningAmber,
                        contentDescription = null,
                        tint = semanticColors.onWarningContainer,
                        modifier = Modifier
                            .padding(top = 2.dp)
                            .size(20.dp),
                    )
                    Column(
                        modifier = Modifier.weight(1f),
                        verticalArrangement = Arrangement.spacedBy(2.dp),
                    ) {
                        Text(
                            text = "Chế độ dự phòng kho linh kiện",
                            style = MaterialTheme.typography.labelLarge.copy(fontWeight = FontWeight.SemiBold),
                            color = semanticColors.onWarningContainer,
                        )
                        Text(
                            text = entry.fallbackBannerMessage
                                ?: AiAssistantViewModel.DEFAULT_FALLBACK_BANNER,
                            style = MaterialTheme.typography.bodySmall,
                            color = semanticColors.onWarningContainer,
                        )
                    }
                }
            }
        }

        // Hướng dẫn chẩn đoán & đo kiểm
        if (entry.diagnosisText.isNotBlank()) {
            Surface(
                color = MaterialTheme.colorScheme.surface,
                shape = RoundedCornerShape(16.dp),
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(
                    modifier = Modifier.padding(14.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp),
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.AutoAwesome,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.size(16.dp),
                        )
                        Text(
                            text = "Hướng dẫn đo kiểm",
                            style = MaterialTheme.typography.labelLarge,
                            color = MaterialTheme.colorScheme.primary,
                        )
                    }
                    Text(
                        text = entry.diagnosisText,
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                }
            }
        }

        // Danh sách thẻ linh kiện tương thích từ kho (AND-016)
        if (entry.suggestedParts.isEmpty()) {
            Surface(
                color = MaterialTheme.colorScheme.surfaceContainerLow,
                shape = RoundedCornerShape(14.dp),
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Row(
                    modifier = Modifier.padding(14.dp),
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Icon(
                        imageVector = Icons.Outlined.Inventory2,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.size(20.dp),
                    )
                    Text(
                        text = "Không tìm thấy linh kiện tương thích trong kho cho dòng máy này.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.weight(1f),
                    )
                }
            }
        } else {
            Text(
                text = "Linh kiện tương thích trong kho (${entry.suggestedParts.size})",
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(top = 2.dp),
            )
            entry.suggestedParts.forEach { part ->
                val resolvedTargetId = AiAssistantViewModel.resolveAutoTargetCriteriaId(
                    part = part,
                    focusCriteriaId = effectiveFocusId,
                    checklistItems = checklistItems,
                )
                val targetItem = resolvedTargetId?.let { id ->
                    checklistItems.firstOrNull { it.criterion.criteriaId.equals(id, ignoreCase = true) }
                }
                val isAlreadyAttached = if (focusItem != null) {
                    focusItem.suggestedPart?.partId == part.partId
                } else {
                    targetItem?.suggestedPart?.partId == part.partId
                }
                val actionLabel = when {
                    isAlreadyAttached -> "Đã gắn vào hạng mục"
                    focusItem != null && part.isEffectivelyOutOfStock -> "Gắn vào hạng mục (hết hàng)"
                    focusItem != null -> "Gắn vào hạng mục"
                    targetItem != null && part.isEffectivelyOutOfStock ->
                        "Gắn vào ${targetItem.criterion.criteriaName} (hết hàng)"
                    targetItem != null -> "Gắn vào: ${targetItem.criterion.criteriaName}"
                    else -> "Chọn hạng mục để gắn"
                }

                AiSuggestedPartCard(
                    part = part,
                    isAlreadyAttached = isAlreadyAttached,
                    actionLabel = actionLabel,
                    onAttachClick = { onAttachPart(part) },
                )
            }
        }
    }
}

@Composable
fun AiSuggestedPartCard(
    part: AiSuggestedPartDto,
    isAlreadyAttached: Boolean,
    actionLabel: String,
    onAttachClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val isOutOfStock = part.isEffectivelyOutOfStock
    val isLowStock = !isOutOfStock && (part.isLowStock || part.stockQuantity <= part.minStockThreshold)

    val borderColor = when {
        isAlreadyAttached -> MaterialTheme.colorScheme.primary
        isOutOfStock -> MaterialTheme.colorScheme.error.copy(alpha = 0.55f)
        else -> MaterialTheme.colorScheme.outlineVariant
    }

    Surface(
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(16.dp),
        border = BorderStroke(if (isAlreadyAttached) 1.5.dp else 1.dp, borderColor),
        modifier = modifier.fillMaxWidth(),
    ) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text(
                text = part.partName,
                style = MaterialTheme.typography.titleSmall.copy(fontWeight = FontWeight.SemiBold),
                color = MaterialTheme.colorScheme.onSurface,
                maxLines = 3,
                overflow = TextOverflow.Ellipsis,
            )

            Text(
                text = "${part.partCode} · ${DeviceUiFormatters.partCategoryLabel(part.category)}",
                style = MaterialTheme.typography.labelMedium.copy(fontFamily = FontFamily.Monospace),
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Box(modifier = Modifier.weight(1f, fill = false)) {
                    when {
                        isOutOfStock -> SemanticStatusPill(
                            text = "Hết hàng trong kho",
                            tone = SemanticTone.ERROR,
                            icon = Icons.Outlined.WarningAmber,
                        )
                        isLowStock -> SemanticStatusPill(
                            text = "Sắp hết · Còn ${part.stockQuantity} cái",
                            tone = SemanticTone.WARNING,
                            icon = Icons.Outlined.WarningAmber,
                        )
                        else -> SemanticStatusPill(
                            text = "Còn ${part.stockQuantity} cái",
                            tone = SemanticTone.SUCCESS,
                        )
                    }
                }
                Spacer(modifier = Modifier.width(8.dp))
                Text(
                    text = DeviceUiFormatters.formatVnd(part.unitPrice),
                    style = MaterialTheme.typography.bodyMedium.copy(
                        fontWeight = FontWeight.SemiBold,
                        fontFeatureSettings = "tnum",
                    ),
                    color = MaterialTheme.colorScheme.onSurface,
                    maxLines = 1,
                )
            }

            if (isOutOfStock) {
                Surface(
                    color = MaterialTheme.colorScheme.errorContainer.copy(alpha = 0.65f),
                    shape = RoundedCornerShape(10.dp),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Text(
                        text = "Linh kiện đang hết tồn kho — cần báo quản lý nhập bổ sung trước khi xuất kho.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onErrorContainer,
                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                    )
                }
            }

            val cleanedNote = remember(part.technicalNote) {
                AiAssistantViewModel.sanitizeAssistantDisplayText(part.technicalNote.orEmpty())
            }
            if (cleanedNote.isNotBlank()) {
                Text(
                    text = "Lưu ý kỹ thuật: $cleanedNote",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 3,
                    overflow = TextOverflow.Ellipsis,
                )
            }

            when {
                isAlreadyAttached -> {
                    FilledTonalButton(
                        onClick = onAttachClick,
                        shape = RoundedCornerShape(12.dp),
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 48.dp),
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.CheckCircle,
                            contentDescription = null,
                            modifier = Modifier.size(18.dp),
                        )
                        Spacer(modifier = Modifier.width(8.dp))
                        Text(
                            text = actionLabel,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                }
                isOutOfStock -> {
                    OutlinedButton(
                        onClick = onAttachClick,
                        shape = RoundedCornerShape(12.dp),
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.error),
                        colors = ButtonDefaults.outlinedButtonColors(
                            contentColor = MaterialTheme.colorScheme.error,
                        ),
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
                        Text(
                            text = actionLabel,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                }
                else -> {
                    Button(
                        onClick = onAttachClick,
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
                        Text(
                            text = actionLabel,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun AssistantErrorCard(
    entry: AiChatEntry.ErrorNotice,
    isSending: Boolean,
    onRetry: () -> Unit,
    onNavigateBack: () -> Unit,
) {
    Surface(
        color = MaterialTheme.colorScheme.errorContainer,
        shape = RoundedCornerShape(16.dp),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.Top,
            ) {
                Icon(
                    imageVector = Icons.Outlined.ErrorOutline,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onErrorContainer,
                    modifier = Modifier
                        .padding(top = 2.dp)
                        .size(20.dp),
                )
                Text(
                    text = entry.message,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onErrorContainer,
                    modifier = Modifier.weight(1f),
                )
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                OutlinedButton(
                    onClick = onRetry,
                    enabled = !isSending,
                    shape = RoundedCornerShape(10.dp),
                    modifier = Modifier
                        .weight(1f)
                        .heightIn(min = 48.dp),
                ) {
                    Icon(
                        imageVector = Icons.Outlined.Refresh,
                        contentDescription = null,
                        modifier = Modifier.size(16.dp),
                    )
                    Spacer(modifier = Modifier.width(6.dp))
                    Text("Thử lại")
                }
                TextButton(
                    onClick = onNavigateBack,
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Text("Về bảng kiểm định")
                }
            }
        }
    }
}

@Composable
private fun AiComposerBottomBar(
    inputText: String,
    isSending: Boolean,
    canSend: Boolean,
    showMinLengthHint: Boolean,
    onInputTextChange: (String) -> Unit,
    onSendClick: () -> Unit,
) {
    Surface(
        color = MaterialTheme.colorScheme.surface,
        tonalElevation = 3.dp,
        shadowElevation = 6.dp,
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.fillMaxWidth()) {
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .navigationBarsPadding()
                    .imePadding()
                    .padding(horizontal = 12.dp, vertical = 10.dp),
                verticalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.Bottom,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    OutlinedTextField(
                        value = inputText,
                        onValueChange = onInputTextChange,
                        enabled = !isSending,
                        placeholder = {
                            Text(
                                text = "Nhập triệu chứng hoặc mã lỗi IC...",
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                            )
                        },
                        maxLines = 4,
                        shape = RoundedCornerShape(14.dp),
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Send),
                        keyboardActions = KeyboardActions(
                            onSend = {
                                if (canSend) onSendClick()
                            },
                        ),
                        modifier = Modifier.weight(1f),
                    )
                    FilledIconButton(
                        onClick = onSendClick,
                        enabled = canSend,
                        modifier = Modifier.size(48.dp),
                    ) {
                        if (isSending) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(20.dp),
                                strokeWidth = 2.dp,
                                color = MaterialTheme.colorScheme.onPrimary,
                            )
                        } else {
                            Icon(
                                imageVector = Icons.AutoMirrored.Outlined.Send,
                                contentDescription = "Gửi triệu chứng chẩn đoán",
                            )
                        }
                    }
                }
                if (showMinLengthHint) {
                    Text(
                        text = "Nhập tối thiểu ${AiAssistantRepository.MIN_SYMPTOM_LENGTH} ký tự để mô tả triệu chứng.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(start = 4.dp),
                    )
                }
            }
        }
    }
}

@Composable
private fun TargetCriterionPickerDialog(
    part: AiSuggestedPartDto,
    checklistItems: List<CriterionAssessmentState>,
    onSelectCriterion: (String) -> Unit,
    onDismiss: () -> Unit,
) {
    val orderedItems = remember(part, checklistItems) {
        AiAssistantViewModel.sortTargetCriteriaForPart(part, checklistItems)
    }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Chọn hạng mục để gắn linh kiện") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text(
                    text = "${part.partName} (${part.partCode})",
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.primary,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
                LazyColumn(
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(max = 320.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    items(orderedItems, key = { it.criterion.criteriaId }) { item ->
                        val orderLabel = item.criterion.displayOrder.toString().padStart(2, '0')
                        val statusTone = when (item.resultStatus) {
                            InspectionResultStatus.FAIL_REPLACE -> SemanticTone.ERROR
                            InspectionResultStatus.DEGRADED -> SemanticTone.WARNING
                            InspectionResultStatus.PASS -> SemanticTone.SUCCESS
                            null -> SemanticTone.NEUTRAL
                        }
                        Surface(
                            color = MaterialTheme.colorScheme.surfaceContainerLow,
                            shape = RoundedCornerShape(12.dp),
                            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(12.dp))
                                .clickable { onSelectCriterion(item.criterion.criteriaId) },
                        ) {
                            Column(
                                modifier = Modifier.padding(12.dp),
                                verticalArrangement = Arrangement.spacedBy(4.dp),
                            ) {
                                Text(
                                    text = "$orderLabel. ${item.criterion.criteriaName}",
                                    style = MaterialTheme.typography.bodyMedium.copy(fontWeight = FontWeight.Medium),
                                    color = MaterialTheme.colorScheme.onSurface,
                                )
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    verticalAlignment = Alignment.CenterVertically,
                                ) {
                                    Text(
                                        text = item.criterion.groupName,
                                        style = MaterialTheme.typography.labelSmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    )
                                    SemanticStatusPill(
                                        text = DeviceUiFormatters.resultStatusLabel(item.resultStatus?.apiValue),
                                        tone = statusTone,
                                    )
                                }
                            }
                        }
                    }
                }
            }
        },
        confirmButton = {},
        dismissButton = {
            TextButton(
                onClick = onDismiss,
                modifier = Modifier.heightIn(min = 48.dp),
            ) {
                Text("Hủy")
            }
        },
    )
}

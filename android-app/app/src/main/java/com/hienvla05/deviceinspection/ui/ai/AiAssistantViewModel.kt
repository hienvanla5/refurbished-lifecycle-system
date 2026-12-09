package com.hienvla05.deviceinspection.ui.ai

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.hienvla05.deviceinspection.data.remote.ApiException
import com.hienvla05.deviceinspection.data.remote.dto.AiFailedCriterionInputDto
import com.hienvla05.deviceinspection.data.remote.dto.AiSuggestedPartDto
import com.hienvla05.deviceinspection.data.repository.AiAssistantRepository
import com.hienvla05.deviceinspection.domain.scoring.InspectionResultStatus
import com.hienvla05.deviceinspection.domain.scoring.InspectionScoringEngine
import com.hienvla05.deviceinspection.ui.checklist.CriterionAssessmentState
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.util.UUID

sealed interface AiChatEntry {
    val id: String

    data class TechnicianPrompt(
        override val id: String = "u-${UUID.randomUUID()}",
        val symptom: String,
        val focusCriterionLabel: String? = null,
    ) : AiChatEntry

    data class AssistantReply(
        override val id: String = "a-${UUID.randomUUID()}",
        val diagnosisText: String,
        val suggestedParts: List<AiSuggestedPartDto>,
        val isFallback: Boolean,
        val fallbackBannerMessage: String?,
        val hasOutOfStockParts: Boolean,
        val focusCriteriaId: String?,
    ) : AiChatEntry

    data class ErrorNotice(
        override val id: String = "e-${UUID.randomUUID()}",
        val message: String,
        val retrySymptom: String,
        val retryFocusCriteriaId: String?,
    ) : AiChatEntry
}

data class AiAssistantUiState(
    val deviceId: String,
    val modelHeadline: String = "",
    val receiptCode: String = "",
    val focusCriteriaId: String? = null,
    val inputText: String = "",
    val isSending: Boolean = false,
    val messages: List<AiChatEntry> = emptyList(),
    val pendingPartForTargetPicker: AiSuggestedPartDto? = null,
    val snackbarMessage: String? = null,
) {
    val canSend: Boolean
        get() = !isSending && inputText.trim().length >= AiAssistantRepository.MIN_SYMPTOM_LENGTH

    val showMinLengthHint: Boolean
        get() {
            val trimmed = inputText.trim()
            return trimmed.isNotEmpty() && trimmed.length < AiAssistantRepository.MIN_SYMPTOM_LENGTH
        }
}

class AiAssistantViewModel(
    private val deviceId: String,
    private val aiAssistantRepository: AiAssistantRepository,
    initialFocusCriteriaId: String? = null,
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        AiAssistantUiState(
            deviceId = deviceId,
            focusCriteriaId = initialFocusCriteriaId?.trim()?.uppercase()?.ifEmpty { null },
        ),
    )
    val uiState: StateFlow<AiAssistantUiState> = _uiState.asStateFlow()

    fun syncChecklistContext(
        modelHeadline: String,
        receiptCode: String,
        focusCriteriaId: String? = null,
        applyFocusChange: Boolean = false,
    ) {
        _uiState.update { state ->
            val nextFocus = if (applyFocusChange) {
                focusCriteriaId?.trim()?.uppercase()?.ifEmpty { null }
            } else {
                state.focusCriteriaId
            }
            state.copy(
                modelHeadline = modelHeadline.ifBlank { state.modelHeadline },
                receiptCode = receiptCode.ifBlank { state.receiptCode },
                focusCriteriaId = nextFocus,
            )
        }
    }

    fun clearFocusCriteria() {
        _uiState.update { it.copy(focusCriteriaId = null) }
    }

    fun onInputTextChange(value: String) {
        _uiState.update {
            it.copy(inputText = value.take(AiAssistantRepository.MAX_SYMPTOM_LENGTH))
        }
    }

    fun sendCurrentInput(checklistItems: List<CriterionAssessmentState>) {
        val currentText = _uiState.value.inputText
        sendSymptom(
            rawSymptom = currentText,
            checklistItems = checklistItems,
            clearInputOnAccept = true,
        )
    }

    fun sendQuickPrompt(
        prompt: String,
        checklistItems: List<CriterionAssessmentState>,
    ) {
        sendSymptom(
            rawSymptom = prompt,
            checklistItems = checklistItems,
            clearInputOnAccept = false,
        )
    }

    fun retryErrorEntry(
        entry: AiChatEntry.ErrorNotice,
        checklistItems: List<CriterionAssessmentState>,
    ) {
        if (_uiState.value.isSending) return
        _uiState.update { state ->
            state.copy(
                messages = state.messages.filterNot { it.id == entry.id },
                focusCriteriaId = entry.retryFocusCriteriaId ?: state.focusCriteriaId,
            )
        }
        sendSymptom(
            rawSymptom = entry.retrySymptom,
            checklistItems = checklistItems,
            clearInputOnAccept = false,
            explicitFocusCriteriaId = entry.retryFocusCriteriaId,
        )
    }

    fun clearConversation() {
        if (_uiState.value.isSending) return
        _uiState.update {
            it.copy(
                messages = emptyList(),
                pendingPartForTargetPicker = null,
            )
        }
    }

    fun requestSelectTargetCriterion(part: AiSuggestedPartDto) {
        _uiState.update { it.copy(pendingPartForTargetPicker = part) }
    }

    fun dismissTargetCriterionPicker() {
        _uiState.update { it.copy(pendingPartForTargetPicker = null) }
    }

    fun consumeSnackbar() {
        _uiState.update { it.copy(snackbarMessage = null) }
    }

    private fun sendSymptom(
        rawSymptom: String,
        checklistItems: List<CriterionAssessmentState>,
        clearInputOnAccept: Boolean,
        explicitFocusCriteriaId: String? = null,
    ) {
        val stateBefore = _uiState.value
        if (stateBefore.isSending) return

        val cleanedSymptom = rawSymptom.trim().replace(Regex("\\s+"), " ")
        if (cleanedSymptom.length < AiAssistantRepository.MIN_SYMPTOM_LENGTH) {
            _uiState.update {
                it.copy(
                    snackbarMessage = "Vui lòng nhập tối thiểu ${AiAssistantRepository.MIN_SYMPTOM_LENGTH} ký tự để mô tả triệu chứng.",
                )
            }
            return
        }

        val activeFocusId = explicitFocusCriteriaId?.trim()?.uppercase()?.ifEmpty { null }
            ?: stateBefore.focusCriteriaId
        val focusItem = activeFocusId?.let { id ->
            checklistItems.firstOrNull { it.criterion.criteriaId.equals(id, ignoreCase = true) }
        }
        val preferredCategory = activeFocusId?.let {
            InspectionScoringEngine.recommendedPartCategoryFor(it)
        }
        val failedInputs = buildFailedCriteriaInputs(checklistItems)

        val userBubble = AiChatEntry.TechnicianPrompt(
            symptom = cleanedSymptom,
            focusCriterionLabel = focusItem?.criterion?.criteriaName,
        )

        _uiState.update { state ->
            state.copy(
                inputText = if (clearInputOnAccept) "" else state.inputText,
                isSending = true,
                messages = state.messages + userBubble,
            )
        }

        viewModelScope.launch {
            val result = aiAssistantRepository.diagnose(
                deviceId = deviceId,
                symptom = cleanedSymptom,
                failedCriteria = failedInputs,
                focusCriteriaId = activeFocusId,
                preferredCategory = preferredCategory,
            )
            result
                .onSuccess { response ->
                    val fallbackBanner = if (response.isFallback) {
                        sanitizeAssistantDisplayText(
                            response.fallbackMessage?.takeIf { it.isNotBlank() }
                                ?: DEFAULT_FALLBACK_BANNER,
                        )
                    } else {
                        null
                    }
                    val displayDiagnosis = buildDisplayDiagnosisText(
                        rawDiagnosisText = response.diagnosisText,
                        isFallback = response.isFallback,
                        fallbackBanner = fallbackBanner,
                        suggestedParts = response.suggestedParts,
                    )
                    val replyEntry = AiChatEntry.AssistantReply(
                        diagnosisText = displayDiagnosis,
                        suggestedParts = response.suggestedParts,
                        isFallback = response.isFallback,
                        fallbackBannerMessage = fallbackBanner,
                        hasOutOfStockParts = response.hasOutOfStockParts ||
                            response.suggestedParts.any { it.isEffectivelyOutOfStock },
                        focusCriteriaId = response.focusCriteriaId ?: activeFocusId,
                    )
                    _uiState.update { state ->
                        state.copy(
                            isSending = false,
                            messages = state.messages + replyEntry,
                        )
                    }
                }
                .onFailure { error ->
                    val apiErr = error as? ApiException
                    val message = when {
                        apiErr?.isNetworkError == true || apiErr?.statusCode == 0 ->
                            "Không kết nối được máy chủ chẩn đoán. Bạn vẫn có thể chọn linh kiện trực tiếp trong bảng kiểm định."
                        !apiErr?.message.isNullOrBlank() ->
                            sanitizeAssistantDisplayText(apiErr!!.message)
                        else ->
                            "Không thể nhận phản hồi chẩn đoán lúc này. Vui lòng thử lại."
                    }
                    val errorEntry = AiChatEntry.ErrorNotice(
                        message = message,
                        retrySymptom = cleanedSymptom,
                        retryFocusCriteriaId = activeFocusId,
                    )
                    _uiState.update { state ->
                        state.copy(
                            isSending = false,
                            messages = state.messages + errorEntry,
                        )
                    }
                }
        }
    }

    class Factory(
        private val deviceId: String,
        private val aiAssistantRepository: AiAssistantRepository,
        private val initialFocusCriteriaId: String? = null,
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T {
            return AiAssistantViewModel(
                deviceId = deviceId,
                aiAssistantRepository = aiAssistantRepository,
                initialFocusCriteriaId = initialFocusCriteriaId,
            ) as T
        }
    }

    companion object {
        const val DEFAULT_FALLBACK_BANNER =
            "Dịch vụ suy luận AI tạm thời gián đoạn, hiển thị danh sách linh kiện tương thích từ kho"

        private val displaySanitizationRules: List<Pair<Regex, String>> = listOf(
            Regex("\\bFAIL_REPLACE\\b") to "cần thay linh kiện",
            Regex("\\bDEGRADED\\b") to "hao mòn",
            Regex("\\bOUT_OF_STOCK\\b") to "hết hàng trong kho",
            Regex("\\bLOW_STOCK\\b") to "sắp hết hàng",
            Regex("\\bPENDING_INSPECTION\\b") to "chờ kiểm định",
            Regex("\\bINSPECTING\\b") to "đang kiểm định",
            Regex("\\bREFURBISHING\\b") to "đang thay linh kiện",
            Regex("\\bIN_WARRANTY\\b") to "đang bảo hành",
            Regex("\\bTECHNICIAN\\b") to "Kỹ thuật viên",
            Regex("\\bSALESPERSON\\b") to "Nhân viên bán hàng",
            Regex("\\bADMIN\\b") to "Quản trị viên",
            Regex("\\bsuggested_part_id\\b") to "linh kiện đề xuất",
            Regex("\\bclient_offline_id\\b") to "mã đồng bộ",
            Regex("\\bstock_quantity\\s*=\\s*0\\b", RegexOption.IGNORE_CASE) to "tồn kho bằng 0",
            Regex("\\bstock_quantity\\b") to "số lượng tồn kho",
            Regex("\\bPostgreSQL\\b", RegexOption.IGNORE_CASE) to "kho dữ liệu",
            Regex("\\s*\\((?:BR|TR|FR|NFR)-\\d+(?:\\s*,\\s*(?:BR|TR|FR|NFR)-\\d+)*\\)", RegexOption.IGNORE_CASE) to "",
            Regex("\\b(?:BR|TR|FR|NFR)-\\d+\\b", RegexOption.IGNORE_CASE) to "",
            Regex("\\b(?:BM-01|BM-02)\\b", RegexOption.IGNORE_CASE) to "",
            Regex("\\bAND-\\d{3}\\b", RegexOption.IGNORE_CASE) to "",
            Regex("\\bCK\\d{2}\\b") to "hạng mục kiểm tra",
            Regex("\\s*\\(?HTTP\\s*\\d{3}\\)?", RegexOption.IGNORE_CASE) to "",
        )

        fun buildFailedCriteriaInputs(
            checklistItems: List<CriterionAssessmentState>,
        ): List<AiFailedCriterionInputDto> = checklistItems
            .filter {
                it.resultStatus == InspectionResultStatus.DEGRADED ||
                    it.resultStatus == InspectionResultStatus.FAIL_REPLACE
            }
            .map { item ->
                AiFailedCriterionInputDto(
                    criteriaId = item.criterion.criteriaId,
                    resultStatus = item.resultStatus!!.apiValue,
                    note = item.note.trim().take(250).ifEmpty { null },
                )
            }

        /**
         * Làm sạch các mã nội bộ hệ thống (enum, mã tiêu chí CKxx, tên cột API, mã quy tắc)
         * nhưng giữ nguyên cấu trúc xuống dòng và mã linh kiện kho (VD: BAT-IP14P-01, IC-PMIC-PM8550-01).
         */
        fun sanitizeAssistantDisplayText(raw: String): String {
            if (raw.isBlank()) return ""
            return raw
                .replace("\r\n", "\n")
                .split("\n")
                .map { line ->
                    var cleaned = line
                    for ((pattern, replacement) in displaySanitizationRules) {
                        cleaned = pattern.replace(cleaned, replacement)
                    }
                    cleaned.replace(Regex("[ \\t]{2,}"), " ").trim()
                }
                .joinToString("\n")
                .replace(Regex("\\n{3,}"), "\n\n")
                .trim()
        }

        /**
         * Nguyên tắc Single-Occurrence UI:
         * Khi chế độ Fallback kích hoạt, câu thông báo dự phòng đã hiển thị ở Banner vàng
         * và danh sách linh kiện kho đã hiển thị dưới dạng thẻ 1 chạm bên dưới — tránh lặp đôi.
         */
        fun buildDisplayDiagnosisText(
            rawDiagnosisText: String,
            isFallback: Boolean,
            fallbackBanner: String?,
            suggestedParts: List<AiSuggestedPartDto>,
        ): String {
            val cleaned = sanitizeAssistantDisplayText(rawDiagnosisText)
            if (cleaned.isEmpty()) return ""
            if (!isFallback) return cleaned

            val normalizedBanner = fallbackBanner?.trim().orEmpty()
            val partCodes = suggestedParts.map { it.partCode.trim() }.filter { it.isNotEmpty() }
            val extraLines = cleaned
                .split("\n")
                .map { it.trim() }
                .filter { line ->
                    if (line.isEmpty()) return@filter false
                    if (normalizedBanner.isNotEmpty() && line.equals(normalizedBanner, ignoreCase = true)) {
                        return@filter false
                    }
                    val isRepeatedPartBullet = (line.startsWith("-") || line.startsWith("•")) &&
                        partCodes.any { code -> line.contains(code, ignoreCase = true) }
                    !isRepeatedPartBullet
                }
            return extraLines.joinToString("\n").trim()
        }

        fun quickSymptomSuggestionsFor(focusCriteriaId: String?): List<String> {
            val category = focusCriteriaId?.let {
                InspectionScoringEngine.recommendedPartCategoryFor(it)
            }
            return when (category) {
                "PIN" -> listOf(
                    "Pin chai dưới 80%, tụt nhanh khi dùng",
                    "Máy nóng khi sạc, ăn dòng chờ bất thường",
                    "Báo phần trăm pin ảo, tự sập nguồn",
                )
                "MAN_HINH" -> listOf(
                    "Màn hình có sọc xanh, cảm ứng chập chờn",
                    "Màn hình ám màu, lưu ảnh nặng",
                    "Mất đèn nền hoặc chớp nháy ở độ sáng thấp",
                )
                "CONG_SAC" -> listOf(
                    "Sạc chập chờn, không nhận sạc nhanh",
                    "Cổng sạc lỏng, đo dòng vào rất thấp",
                    "Máy báo phụ kiện không hỗ trợ khi cắm sạc",
                )
                "CAMERA" -> listOf(
                    "Camera sau mờ, không lấy nét được",
                    "Mở camera bị đen hoặc rung chống rung quang học",
                    "Ống kính có đốm bụi, nhòe khi chụp ngược sáng",
                )
                "AM_THANH" -> listOf(
                    "Loa ngoài rè khi tăng âm lượng cao",
                    "Micro thu âm nhỏ hoặc mất tiếng khi gọi",
                    "Loa trong nghe nhỏ, lẫn tạp âm",
                )
                "IC_BO_MACH" -> listOf(
                    "Ăn dòng chờ 0.12A, nóng khu vực IC nguồn",
                    "Mất sóng di động, không nhận SIM",
                    "Sập nguồn đột ngột khi tải nặng, nóng bo mạch",
                )
                else -> listOf(
                    "Ăn dòng chờ 0.12A, sạc chập chờn nóng khu vực IC",
                    "Pin chai tụt nhanh, nóng máy khi sạc",
                    "Màn hình có sọc xanh, cảm ứng phản hồi chậm",
                    "Mất sóng di động, kiểm tra mạch nguồn & SIM",
                )
            }
        }

        /**
         * Xác định hạng mục đích tự động nếu không mơ hồ; trả null để mở hộp thoại chọn hạng mục.
         */
        fun resolveAutoTargetCriteriaId(
            part: AiSuggestedPartDto,
            focusCriteriaId: String?,
            checklistItems: List<CriterionAssessmentState>,
        ): String? {
            if (!focusCriteriaId.isNullOrBlank()) {
                val exact = checklistItems.firstOrNull {
                    it.criterion.criteriaId.equals(focusCriteriaId, ignoreCase = true)
                }
                return exact?.criterion?.criteriaId ?: focusCriteriaId.trim().uppercase()
            }
            if (checklistItems.isEmpty()) return null

            val failReplaceItems = checklistItems.filter {
                it.resultStatus == InspectionResultStatus.FAIL_REPLACE
            }
            val matchingFailReplace = failReplaceItems.filter {
                InspectionScoringEngine.recommendedPartCategoryFor(it.criterion.criteriaId)
                    .equals(part.category, ignoreCase = true)
            }
            if (matchingFailReplace.size == 1) {
                return matchingFailReplace.first().criterion.criteriaId
            }
            if (failReplaceItems.size == 1 && matchingFailReplace.isEmpty()) {
                return failReplaceItems.first().criterion.criteriaId
            }

            val matchingCategoryItems = checklistItems.filter {
                InspectionScoringEngine.recommendedPartCategoryFor(it.criterion.criteriaId)
                    .equals(part.category, ignoreCase = true)
            }
            if (matchingCategoryItems.size == 1) {
                return matchingCategoryItems.first().criterion.criteriaId
            }
            return null
        }

        fun sortTargetCriteriaForPart(
            part: AiSuggestedPartDto,
            checklistItems: List<CriterionAssessmentState>,
        ): List<CriterionAssessmentState> = checklistItems.sortedWith(
            compareByDescending<CriterionAssessmentState> {
                it.resultStatus == InspectionResultStatus.FAIL_REPLACE &&
                    InspectionScoringEngine.recommendedPartCategoryFor(it.criterion.criteriaId)
                        .equals(part.category, ignoreCase = true)
            }
                .thenByDescending { it.resultStatus == InspectionResultStatus.FAIL_REPLACE }
                .thenByDescending {
                    InspectionScoringEngine.recommendedPartCategoryFor(it.criterion.criteriaId)
                        .equals(part.category, ignoreCase = true)
                }
                .thenByDescending { it.resultStatus == InspectionResultStatus.DEGRADED }
                .thenBy { it.criterion.displayOrder },
        )
    }
}

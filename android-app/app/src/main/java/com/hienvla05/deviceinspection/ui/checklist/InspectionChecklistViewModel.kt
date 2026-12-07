package com.hienvla05.deviceinspection.ui.checklist

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.hienvla05.deviceinspection.data.remote.ApiException
import com.hienvla05.deviceinspection.data.remote.dto.DeviceDetailDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionCriterionDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionDetailSubmitDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionRecordPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionSubmitRequestDto
import com.hienvla05.deviceinspection.data.remote.dto.SparePartItemDto
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.data.repository.InspectionRepository
import com.hienvla05.deviceinspection.domain.scoring.CriterionRuleBound
import com.hienvla05.deviceinspection.domain.scoring.InspectionResultStatus
import com.hienvla05.deviceinspection.domain.scoring.InspectionScoringEngine
import com.hienvla05.deviceinspection.domain.scoring.InspectionScoringResult
import com.hienvla05.deviceinspection.domain.scoring.ScoringItemInput
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.io.File
import java.math.BigDecimal
import java.util.UUID

sealed interface ChecklistFilter {
    data object All : ChecklistFilter
    data object Missing : ChecklistFilter
    data object Issues : ChecklistFilter
    data class Group(val groupName: String) : ChecklistFilter
}

sealed interface ChecklistListRow {
    val key: String

    data class GroupHeader(
        val groupName: String,
        val assessedInGroup: Int,
        val totalInGroup: Int,
    ) : ChecklistListRow {
        override val key: String = "header_$groupName"
    }

    data class CriterionItem(
        val state: CriterionAssessmentState,
    ) : ChecklistListRow {
        override val key: String = "item_${state.criterion.criteriaId}"
    }
}

data class CriterionAssessmentState(
    val criterion: InspectionCriterionDto,
    val resultStatus: InspectionResultStatus? = null,
    val deductedPoints: Int = 0,
    val suggestedPart: SparePartItemDto? = null,
    val note: String = "",
    val localPhotoPath: String? = null,
    val uploadedImageUrl: String? = null,
    val isUploadingPhoto: Boolean = false,
    val photoUploadError: String? = null,
) {
    val isAssessed: Boolean get() = resultStatus != null
    val hasIssue: Boolean
        get() = resultStatus == InspectionResultStatus.DEGRADED ||
            resultStatus == InspectionResultStatus.FAIL_REPLACE
    val needsPartSuggestion: Boolean get() = resultStatus == InspectionResultStatus.FAIL_REPLACE
}

data class InspectionChecklistUiState(
    val deviceId: String,
    val device: DeviceDetailDto? = null,
    val apiBaseUrl: String = "",
    val isLoading: Boolean = true,
    val errorMessage: String? = null,
    val items: List<CriterionAssessmentState> = emptyList(),
    val activeFilter: ChecklistFilter = ChecklistFilter.All,
    val highlightMissing: Boolean = false,
    val scrollToCriteriaId: String? = null,
    val scrollRequestToken: Long = 0L,
    val liveScoring: InspectionScoringResult? = null,
    val compatibleParts: List<SparePartItemDto> = emptyList(),
    val isLoadingParts: Boolean = false,
    val partsErrorMessage: String? = null,
    val activePartPickerCriteriaId: String? = null,
    val partSearchQuery: String = "",
    val partCategoryFilter: String? = null,
    val partInStockOnly: Boolean = false,
    val showConfirmSubmitDialog: Boolean = false,
    val showFillRemainingPassDialog: Boolean = false,
    val isSubmitting: Boolean = false,
    val submittedRecord: InspectionRecordPayloadDto? = null,
    val snackbarMessage: String? = null,
    val clientOfflineId: String = "and-${UUID.randomUUID()}",
) {
    val totalCount: Int get() = items.size
    val assessedCount: Int get() = items.count { it.isAssessed }
    val missingCount: Int get() = items.count { !it.isAssessed }
    val issueCount: Int get() = items.count { it.hasIssue }
    val failReplaceCount: Int
        get() = items.count { it.resultStatus == InspectionResultStatus.FAIL_REPLACE }
    val failReplaceWithoutPartCount: Int
        get() = items.count {
            it.resultStatus == InspectionResultStatus.FAIL_REPLACE && it.suggestedPart == null
        }
    val uploadingPhotoCount: Int get() = items.count { it.isUploadingPhoto }
    val hasUnsavedProgress: Boolean
        get() = submittedRecord == null && items.any { it.isAssessed }
    val orderedGroups: List<String>
        get() = items.map { it.criterion.groupName }.distinct()

    val activePartPickerItem: CriterionAssessmentState?
        get() = activePartPickerCriteriaId?.let { id ->
            items.firstOrNull { it.criterion.criteriaId == id }
        }
}

class InspectionChecklistViewModel(
    private val deviceId: String,
    private val deviceRepository: DeviceRepository,
    private val inspectionRepository: InspectionRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(InspectionChecklistUiState(deviceId = deviceId))
    val uiState: StateFlow<InspectionChecklistUiState> = _uiState.asStateFlow()

    init {
        loadInitialData()
    }

    fun loadInitialData(forceRefresh: Boolean = false) {
        viewModelScope.launch {
            val baseUrl = deviceRepository.currentBaseUrl()
            _uiState.update {
                it.copy(
                    apiBaseUrl = baseUrl,
                    isLoading = true,
                    errorMessage = null,
                )
            }

            val deviceDeferred = async { deviceRepository.getDeviceDetail(deviceId) }
            val criteriaDeferred = async { inspectionRepository.getCriteria(forceRefresh = forceRefresh) }

            val deviceResult = deviceDeferred.await()
            val criteriaResult = criteriaDeferred.await()

            val device = deviceResult.getOrNull()
            val criteria = criteriaResult.getOrNull()

            if (device == null) {
                val message = (deviceResult.exceptionOrNull() as? ApiException)?.message
                    ?: deviceResult.exceptionOrNull()?.message
                    ?: "Không thể tải thông tin thiết bị."
                _uiState.update { it.copy(isLoading = false, errorMessage = message) }
                return@launch
            }

            if (criteria.isNullOrEmpty()) {
                val message = (criteriaResult.exceptionOrNull() as? ApiException)?.message
                    ?: criteriaResult.exceptionOrNull()?.message
                    ?: "Không thể tải danh mục 25 hạng mục kiểm định."
                _uiState.update {
                    it.copy(
                        device = device,
                        isLoading = false,
                        errorMessage = message,
                    )
                }
                return@launch
            }

            val existingById = _uiState.value.items.associateBy { it.criterion.criteriaId }
            val nextItems = criteria
                .sortedBy { it.displayOrder }
                .map { criterion ->
                    existingById[criterion.criteriaId]?.copy(criterion = criterion)
                        ?: CriterionAssessmentState(criterion = criterion)
                }

            val scoring = computeLiveScoring(device = device, items = nextItems)
            _uiState.update {
                it.copy(
                    device = device,
                    items = nextItems,
                    liveScoring = scoring,
                    isLoading = false,
                    errorMessage = null,
                )
            }

            loadCompatibleParts(modelId = device.modelId, forceRefresh = forceRefresh)
        }
    }

    fun loadCompatibleParts(
        modelId: String? = _uiState.value.device?.modelId,
        forceRefresh: Boolean = false,
    ) {
        val resolvedModelId = modelId?.trim().orEmpty()
        if (resolvedModelId.isEmpty()) return

        viewModelScope.launch {
            _uiState.update { it.copy(isLoadingParts = true, partsErrorMessage = null) }
            val result = inspectionRepository.getCompatibleParts(
                modelId = resolvedModelId,
                forceRefresh = forceRefresh,
            )
            result
                .onSuccess { parts ->
                    _uiState.update { state ->
                        val refreshedCategory = resolveInitialCategoryFilter(
                            criteriaId = state.activePartPickerCriteriaId,
                            currentCategory = state.partCategoryFilter,
                            parts = parts,
                        )
                        state.copy(
                            compatibleParts = parts,
                            isLoadingParts = false,
                            partsErrorMessage = null,
                            partCategoryFilter = refreshedCategory,
                        )
                    }
                }
                .onFailure { error ->
                    val message = (error as? ApiException)?.message
                        ?: error.message
                        ?: "Không thể tải danh sách linh kiện kho tương thích."
                    _uiState.update {
                        it.copy(
                            isLoadingParts = false,
                            partsErrorMessage = message,
                        )
                    }
                }
        }
    }

    fun selectFilter(filter: ChecklistFilter) {
        _uiState.update { it.copy(activeFilter = filter) }
    }

    fun selectResultStatus(
        criteriaId: String,
        status: InspectionResultStatus,
    ) {
        updateItemsAndRecalculate { items ->
            items.map { item ->
                if (item.criterion.criteriaId != criteriaId) return@map item
                val nextPoints = when (status) {
                    InspectionResultStatus.PASS -> 0
                    InspectionResultStatus.DEGRADED -> {
                        if (item.resultStatus == InspectionResultStatus.DEGRADED &&
                            item.deductedPoints in item.criterion.minDeduction..item.criterion.maxDeduction
                        ) {
                            item.deductedPoints
                        } else {
                            item.criterion.minDeduction
                        }
                    }
                    InspectionResultStatus.FAIL_REPLACE -> {
                        if (item.resultStatus == InspectionResultStatus.FAIL_REPLACE &&
                            item.deductedPoints in item.criterion.minDeduction..item.criterion.maxDeduction
                        ) {
                            item.deductedPoints
                        } else {
                            item.criterion.maxDeduction
                        }
                    }
                }
                val nextPart = if (status == InspectionResultStatus.FAIL_REPLACE) {
                    item.suggestedPart
                } else {
                    null
                }
                item.copy(
                    resultStatus = status,
                    deductedPoints = nextPoints,
                    suggestedPart = nextPart,
                )
            }
        }
    }

    fun updateDeductedPoints(criteriaId: String, newPoints: Int) {
        updateItemsAndRecalculate { items ->
            items.map { item ->
                if (item.criterion.criteriaId != criteriaId) return@map item
                if (item.resultStatus == null || item.resultStatus == InspectionResultStatus.PASS) {
                    return@map item
                }
                val clamped = newPoints.coerceIn(
                    item.criterion.minDeduction,
                    item.criterion.maxDeduction,
                )
                item.copy(deductedPoints = clamped)
            }
        }
    }

    fun updateNote(criteriaId: String, note: String) {
        _uiState.update { state ->
            state.copy(
                items = state.items.map { item ->
                    if (item.criterion.criteriaId == criteriaId) {
                        item.copy(note = note.take(500))
                    } else {
                        item
                    }
                },
            )
        }
    }

    fun openPartPicker(criteriaId: String) {
        val state = _uiState.value
        val recommended = InspectionScoringEngine.recommendedPartCategoryFor(criteriaId)
        val initialCategory = if (recommended != null &&
            state.compatibleParts.any { it.category.equals(recommended, ignoreCase = true) }
        ) {
            recommended
        } else {
            null
        }
        _uiState.update {
            it.copy(
                activePartPickerCriteriaId = criteriaId,
                partSearchQuery = "",
                partCategoryFilter = initialCategory,
                partInStockOnly = false,
            )
        }
        if (state.compatibleParts.isEmpty() && !state.isLoadingParts) {
            loadCompatibleParts(forceRefresh = true)
        }
    }

    fun dismissPartPicker() {
        _uiState.update {
            it.copy(
                activePartPickerCriteriaId = null,
                partSearchQuery = "",
            )
        }
    }

    fun onPartSearchChange(query: String) {
        _uiState.update { it.copy(partSearchQuery = query) }
    }

    fun onPartCategorySelect(category: String?) {
        _uiState.update { it.copy(partCategoryFilter = category) }
    }

    fun onTogglePartInStockOnly() {
        _uiState.update { it.copy(partInStockOnly = !it.partInStockOnly) }
    }

    fun selectSuggestedPart(part: SparePartItemDto) {
        val targetCriteriaId = _uiState.value.activePartPickerCriteriaId ?: return
        selectSuggestedPartForCriteria(criteriaId = targetCriteriaId, part = part)
    }

    fun selectSuggestedPartForCriteria(
        criteriaId: String,
        part: SparePartItemDto,
    ) {
        val outOfStockHint = if (part.stockQuantity == 0 || part.isOutOfStock) {
            "Đã chọn linh kiện (hiện hết hàng trong kho — cần nhập bổ sung khi xuất kho)."
        } else {
            null
        }
        updateItemsAndRecalculate(
            extraUpdate = { state ->
                state.copy(
                    activePartPickerCriteriaId = null,
                    partSearchQuery = "",
                    snackbarMessage = outOfStockHint ?: state.snackbarMessage,
                )
            },
        ) { items ->
            items.map { item ->
                if (item.criterion.criteriaId != criteriaId) return@map item
                val nextStatus = item.resultStatus ?: InspectionResultStatus.FAIL_REPLACE
                val nextPoints = if (item.resultStatus == InspectionResultStatus.FAIL_REPLACE) {
                    item.deductedPoints.coerceIn(
                        item.criterion.minDeduction,
                        item.criterion.maxDeduction,
                    )
                } else {
                    item.criterion.maxDeduction
                }
                item.copy(
                    resultStatus = InspectionResultStatus.FAIL_REPLACE,
                    deductedPoints = if (nextStatus == InspectionResultStatus.FAIL_REPLACE) {
                        nextPoints
                    } else {
                        item.criterion.maxDeduction
                    },
                    suggestedPart = part,
                )
            }
        }
    }

    fun clearSuggestedPart(criteriaId: String) {
        updateItemsAndRecalculate { items ->
            items.map { item ->
                if (item.criterion.criteriaId == criteriaId) {
                    item.copy(suggestedPart = null)
                } else {
                    item
                }
            }
        }
    }

    fun attachAndUploadDefectPhoto(
        criteriaId: String,
        compressedFile: File,
    ) {
        _uiState.update { state ->
            state.copy(
                items = state.items.map { item ->
                    if (item.criterion.criteriaId == criteriaId) {
                        item.copy(
                            localPhotoPath = compressedFile.absolutePath,
                            isUploadingPhoto = true,
                            photoUploadError = null,
                        )
                    } else {
                        item
                    }
                },
            )
        }

        viewModelScope.launch {
            val result = inspectionRepository.uploadDefectPhoto(
                deviceId = deviceId,
                imageFile = compressedFile,
            )
            result
                .onSuccess { uploaded ->
                    _uiState.update { state ->
                        state.copy(
                            items = state.items.map { item ->
                                if (item.criterion.criteriaId == criteriaId) {
                                    item.copy(
                                        uploadedImageUrl = uploaded.image.imageUrl,
                                        isUploadingPhoto = false,
                                        photoUploadError = null,
                                    )
                                } else {
                                    item
                                }
                            },
                            snackbarMessage = "Đã tải ảnh minh chứng lỗi thành công.",
                        )
                    }
                }
                .onFailure { error ->
                    val message = (error as? ApiException)?.message
                        ?: error.message
                        ?: "Không thể tải ảnh lỗi lên máy chủ."
                    _uiState.update { state ->
                        state.copy(
                            items = state.items.map { item ->
                                if (item.criterion.criteriaId == criteriaId) {
                                    item.copy(
                                        isUploadingPhoto = false,
                                        photoUploadError = message,
                                    )
                                } else {
                                    item
                                }
                            },
                            snackbarMessage = message,
                        )
                    }
                }
        }
    }

    fun retryPhotoUpload(criteriaId: String) {
        val localPath = _uiState.value.items
            .firstOrNull { it.criterion.criteriaId == criteriaId }
            ?.localPhotoPath
            ?.takeIf { it.isNotBlank() }
            ?: return
        val file = File(localPath)
        if (!file.isFile) {
            _uiState.update {
                it.copy(snackbarMessage = "Tệp ảnh tạm không còn tồn tại, vui lòng chụp lại.")
            }
            return
        }
        attachAndUploadDefectPhoto(criteriaId = criteriaId, compressedFile = file)
    }

    fun removeDefectPhoto(criteriaId: String) {
        _uiState.update { state ->
            state.copy(
                items = state.items.map { item ->
                    if (item.criterion.criteriaId == criteriaId) {
                        item.copy(
                            localPhotoPath = null,
                            uploadedImageUrl = null,
                            isUploadingPhoto = false,
                            photoUploadError = null,
                        )
                    } else {
                        item
                    }
                },
            )
        }
    }

    fun openFillRemainingPassDialog() {
        if (_uiState.value.missingCount == 0) {
            _uiState.update { it.copy(snackbarMessage = "Tất cả 25 hạng mục đã được chấm.") }
            return
        }
        _uiState.update { it.copy(showFillRemainingPassDialog = true) }
    }

    fun dismissFillRemainingPassDialog() {
        _uiState.update { it.copy(showFillRemainingPassDialog = false) }
    }

    fun confirmFillRemainingAsPass() {
        updateItemsAndRecalculate(
            extraUpdate = { state ->
                state.copy(
                    showFillRemainingPassDialog = false,
                    highlightMissing = false,
                    snackbarMessage = "Đã đánh dấu đạt chuẩn cho các hạng mục còn trống.",
                )
            },
        ) { items ->
            items.map { item ->
                if (item.resultStatus == null) {
                    item.copy(
                        resultStatus = InspectionResultStatus.PASS,
                        deductedPoints = 0,
                        suggestedPart = null,
                    )
                } else {
                    item
                }
            }
        }
    }

    /**
     * Kiểm tra đủ 25/25 hạng mục trước khi gửi phiếu (RDL-03-US-002-TC-02).
     * Nếu còn thiếu mục nào: chặn gửi, chuyển bộ lọc về Tất cả, bật highlight lỗi và
     * phát tín hiệu cuộn LazyColumn tới đúng hạng mục thiếu đầu tiên.
     */
    fun requestSubmitInspection() {
        val state = _uiState.value
        if (state.isSubmitting || state.items.isEmpty()) return

        if (state.uploadingPhotoCount > 0) {
            _uiState.update {
                it.copy(snackbarMessage = "Đang tải ảnh lỗi lên máy chủ, vui lòng chờ hoàn tất.")
            }
            return
        }

        val firstMissing = state.items.firstOrNull { !it.isAssessed }
        if (firstMissing != null) {
            val missingCount = state.missingCount
            val orderLabel = firstMissing.criterion.displayOrder.toString().padStart(2, '0')
            _uiState.update {
                it.copy(
                    activeFilter = ChecklistFilter.All,
                    highlightMissing = true,
                    scrollToCriteriaId = firstMissing.criterion.criteriaId,
                    scrollRequestToken = it.scrollRequestToken + 1L,
                    showConfirmSubmitDialog = false,
                    snackbarMessage = "Còn thiếu $missingCount hạng mục chưa chấm. Đã cuộn tới mục $orderLabel.",
                )
            }
            return
        }

        val failedPhotoItem = state.items.firstOrNull {
            it.localPhotoPath != null && it.uploadedImageUrl == null && it.photoUploadError != null
        }
        if (failedPhotoItem != null) {
            val orderLabel = failedPhotoItem.criterion.displayOrder.toString().padStart(2, '0')
            _uiState.update {
                it.copy(
                    activeFilter = ChecklistFilter.All,
                    scrollToCriteriaId = failedPhotoItem.criterion.criteriaId,
                    scrollRequestToken = it.scrollRequestToken + 1L,
                    snackbarMessage = "Ảnh lỗi tại mục $orderLabel chưa tải lên được. Hãy tải lại hoặc xóa ảnh trước khi gửi.",
                )
            }
            return
        }

        _uiState.update {
            it.copy(
                highlightMissing = false,
                showConfirmSubmitDialog = true,
            )
        }
    }

    fun dismissConfirmSubmitDialog() {
        _uiState.update { it.copy(showConfirmSubmitDialog = false) }
    }

    fun confirmSubmitInspection() {
        val state = _uiState.value
        if (state.isSubmitting) return
        if (state.items.any { !it.isAssessed }) {
            requestSubmitInspection()
            return
        }

        val details = state.items.map { item ->
            val status = item.resultStatus ?: InspectionResultStatus.PASS
            InspectionDetailSubmitDto(
                criteriaId = item.criterion.criteriaId,
                resultStatus = status.apiValue,
                deductedPoints = if (status == InspectionResultStatus.PASS) 0 else item.deductedPoints,
                suggestedPartId = if (status == InspectionResultStatus.FAIL_REPLACE) {
                    item.suggestedPart?.partId
                } else {
                    null
                },
                note = item.note.trim().ifEmpty { null },
                evidenceImageUrl = item.uploadedImageUrl,
            )
        }

        val request = InspectionSubmitRequestDto(
            deviceId = deviceId,
            clientOfflineId = state.clientOfflineId,
            details = details,
        )

        viewModelScope.launch {
            _uiState.update {
                it.copy(
                    isSubmitting = true,
                    showConfirmSubmitDialog = false,
                )
            }
            val result = inspectionRepository.submitInspection(request)
            result
                .onSuccess { record ->
                    _uiState.update {
                        it.copy(
                            isSubmitting = false,
                            submittedRecord = record,
                            snackbarMessage = "Đã gửi phiếu kiểm định thành công.",
                        )
                    }
                }
                .onFailure { error ->
                    val message = (error as? ApiException)?.message
                        ?: error.message
                        ?: "Không thể gửi phiếu kiểm định. Vui lòng thử lại."
                    _uiState.update {
                        it.copy(
                            isSubmitting = false,
                            snackbarMessage = message,
                        )
                    }
                }
        }
    }

    fun consumeScrollRequest() {
        _uiState.update { it.copy(scrollToCriteriaId = null) }
    }

    fun consumeSnackbar() {
        _uiState.update { it.copy(snackbarMessage = null) }
    }

    fun showTransientMessage(message: String) {
        _uiState.update { it.copy(snackbarMessage = message) }
    }

    private fun updateItemsAndRecalculate(
        extraUpdate: (InspectionChecklistUiState) -> InspectionChecklistUiState = { it },
        transform: (List<CriterionAssessmentState>) -> List<CriterionAssessmentState>,
    ) {
        _uiState.update { state ->
            val nextItems = transform(state.items)
            val nextScoring = computeLiveScoring(device = state.device, items = nextItems)
            val updated = state.copy(
                items = nextItems,
                liveScoring = nextScoring,
                highlightMissing = if (nextItems.all { it.isAssessed }) false else state.highlightMissing,
            )
            extraUpdate(updated)
        }
    }

    private fun computeLiveScoring(
        device: DeviceDetailDto?,
        items: List<CriterionAssessmentState>,
    ): InspectionScoringResult? {
        if (items.isEmpty()) return null
        val basePrice = InspectionScoringEngine.parseDecimalOrZero(
            device?.deviceModel?.baseMarketPrice,
        )
        val rules = items.associate { item ->
            item.criterion.criteriaId.uppercase() to CriterionRuleBound(
                criteriaId = item.criterion.criteriaId,
                minDeduction = item.criterion.minDeduction,
                maxDeduction = item.criterion.maxDeduction,
                isCritical = item.criterion.isCritical,
            )
        }
        val scoringInputs = items.map { item ->
            val effectiveStatus = item.resultStatus ?: InspectionResultStatus.PASS
            val effectivePoints = if (effectiveStatus == InspectionResultStatus.PASS) {
                0
            } else {
                item.deductedPoints.coerceIn(
                    item.criterion.minDeduction,
                    item.criterion.maxDeduction,
                )
            }
            val partCost = if (effectiveStatus == InspectionResultStatus.FAIL_REPLACE) {
                InspectionScoringEngine.parseDecimalOrZero(item.suggestedPart?.unitPrice)
            } else {
                BigDecimal("0.00")
            }
            ScoringItemInput(
                criteriaId = item.criterion.criteriaId,
                resultStatus = effectiveStatus,
                deductedPoints = effectivePoints,
                isCritical = item.criterion.isCritical,
                partCost = partCost,
            )
        }
        return InspectionScoringEngine.evaluate(
            items = scoringInputs,
            baseMarketPrice = basePrice,
            criteriaRules = rules,
            requireAllCriteria = false,
        )
    }

    private fun resolveInitialCategoryFilter(
        criteriaId: String?,
        currentCategory: String?,
        parts: List<SparePartItemDto>,
    ): String? {
        if (currentCategory != null) return currentCategory
        val recommended = criteriaId?.let { InspectionScoringEngine.recommendedPartCategoryFor(it) }
            ?: return null
        return if (parts.any { it.category.equals(recommended, ignoreCase = true) }) {
            recommended
        } else {
            null
        }
    }

    class Factory(
        private val deviceId: String,
        private val deviceRepository: DeviceRepository,
        private val inspectionRepository: InspectionRepository,
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T {
            return InspectionChecklistViewModel(
                deviceId = deviceId,
                deviceRepository = deviceRepository,
                inspectionRepository = inspectionRepository,
            ) as T
        }
    }

    companion object {
        fun buildVisibleRows(
            items: List<CriterionAssessmentState>,
            filter: ChecklistFilter,
        ): List<ChecklistListRow> {
            val filtered = when (filter) {
                ChecklistFilter.All -> items
                ChecklistFilter.Missing -> items.filter { !it.isAssessed }
                ChecklistFilter.Issues -> items.filter { it.hasIssue }
                is ChecklistFilter.Group -> items.filter { it.criterion.groupName == filter.groupName }
            }
            if (filtered.isEmpty()) return emptyList()

            val groupedTotals = items.groupBy { it.criterion.groupName }
            val rows = mutableListOf<ChecklistListRow>()
            var lastGroup: String? = null
            for (item in filtered) {
                val group = item.criterion.groupName
                if (group != lastGroup) {
                    val allInGroup = groupedTotals[group].orEmpty()
                    rows += ChecklistListRow.GroupHeader(
                        groupName = group,
                        assessedInGroup = allInGroup.count { it.isAssessed },
                        totalInGroup = allInGroup.size,
                    )
                    lastGroup = group
                }
                rows += ChecklistListRow.CriterionItem(item)
            }
            return rows
        }

        fun findRowIndexForCriteria(
            rows: List<ChecklistListRow>,
            criteriaId: String,
        ): Int = rows.indexOfFirst { row ->
            row is ChecklistListRow.CriterionItem &&
                row.state.criterion.criteriaId.equals(criteriaId, ignoreCase = true)
        }

        fun filterCompatibleParts(
            parts: List<SparePartItemDto>,
            recommendedCategory: String?,
            selectedCategory: String?,
            searchQuery: String,
            inStockOnly: Boolean,
        ): List<SparePartItemDto> {
            val cleanedQuery = searchQuery.trim().lowercase()
            return parts
                .filter { part ->
                    val matchesCategory = selectedCategory == null ||
                        part.category.equals(selectedCategory, ignoreCase = true)
                    val matchesStock = !inStockOnly || (part.stockQuantity > 0 && !part.isOutOfStock)
                    val matchesQuery = cleanedQuery.isEmpty() ||
                        part.partName.lowercase().contains(cleanedQuery) ||
                        part.partCode.lowercase().contains(cleanedQuery)
                    matchesCategory && matchesStock && matchesQuery
                }
                .sortedWith(
                    compareByDescending<SparePartItemDto> {
                        recommendedCategory != null &&
                            it.category.equals(recommendedCategory, ignoreCase = true)
                    }
                        .thenByDescending { it.stockQuantity > 0 && !it.isOutOfStock }
                        .thenBy { it.partName.lowercase() },
                )
        }
    }
}

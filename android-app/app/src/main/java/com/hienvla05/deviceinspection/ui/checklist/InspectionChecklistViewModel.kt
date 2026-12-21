package com.hienvla05.deviceinspection.ui.checklist

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.hienvla05.deviceinspection.data.local.db.DraftSyncStatus
import com.hienvla05.deviceinspection.data.local.db.InMemoryInspectionDraftStore
import com.hienvla05.deviceinspection.data.local.db.InspectionDraftStore
import com.hienvla05.deviceinspection.data.local.db.InspectionDraftSummary
import com.hienvla05.deviceinspection.data.local.db.SavedDraftDetail
import com.hienvla05.deviceinspection.data.local.db.SavedInspectionDraft
import com.hienvla05.deviceinspection.data.media.DefectPhotoCompressor
import com.hienvla05.deviceinspection.data.remote.ApiException
import com.hienvla05.deviceinspection.data.remote.dto.AiSuggestedPartDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceDetailDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionCriterionDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionDetailSubmitDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionRecordPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionSubmitRequestDto
import com.hienvla05.deviceinspection.data.remote.dto.SparePartItemDto
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.data.repository.InspectionRepository
import com.hienvla05.deviceinspection.data.sync.InspectionSyncScheduler
import com.hienvla05.deviceinspection.data.sync.NoOpInspectionSyncScheduler
import com.hienvla05.deviceinspection.domain.scoring.CriterionRuleBound
import com.hienvla05.deviceinspection.domain.scoring.InspectionResultStatus
import com.hienvla05.deviceinspection.domain.scoring.InspectionScoringEngine
import com.hienvla05.deviceinspection.domain.scoring.InspectionScoringResult
import com.hienvla05.deviceinspection.domain.scoring.ScoringItemInput
import com.hienvla05.deviceinspection.ui.common.DeviceUiFormatters
import kotlinx.coroutines.Job
import kotlinx.coroutines.async
import kotlinx.coroutines.delay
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
    val queuedOfflineSync: Boolean = false,
    val isOfflineDraftMode: Boolean = false,
    val draftSyncStatus: String? = null,
    val draftSyncError: String? = null,
    val restoredDraftCount: Int = 0,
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
    val pendingOfflinePhotoCount: Int
        get() = items.count {
            !it.localPhotoPath.isNullOrBlank() && it.uploadedImageUrl.isNullOrBlank() && !it.isUploadingPhoto
        }
    val hasUnsavedProgress: Boolean
        get() = submittedRecord == null && !queuedOfflineSync && items.any { it.isAssessed }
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
    private val draftStore: InspectionDraftStore = InMemoryInspectionDraftStore(),
    private val syncScheduler: InspectionSyncScheduler = NoOpInspectionSyncScheduler,
) : ViewModel() {

    private val _uiState = MutableStateFlow(InspectionChecklistUiState(deviceId = deviceId))
    val uiState: StateFlow<InspectionChecklistUiState> = _uiState.asStateFlow()

    private var noteSaveJob: Job? = null

    init {
        observeDraftSummary()
        loadInitialData()
    }

    private fun observeDraftSummary() {
        viewModelScope.launch {
            draftStore.observeDraftSummary(deviceId).collect { summary ->
                if (summary != null) {
                    _uiState.update { state ->
                        if (state.submittedRecord != null) {
                            state
                        } else {
                            state.copy(
                                draftSyncStatus = summary.syncStatus,
                                draftSyncError = summary.syncErrorMessage,
                            )
                        }
                    }
                }
            }
        }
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

            val savedDraft = draftStore.getDraft(deviceId)
            val deviceDeferred = async { deviceRepository.getDeviceDetail(deviceId) }
            val criteriaDeferred = async { inspectionRepository.getCriteria(forceRefresh = forceRefresh) }

            val deviceResult = deviceDeferred.await()
            val criteriaResult = criteriaDeferred.await()

            val remoteDevice = deviceResult.getOrNull()
            val device = remoteDevice ?: savedDraft?.deviceSnapshot
            val isOfflineRestore = remoteDevice == null && savedDraft?.deviceSnapshot != null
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
            val draftById = savedDraft?.details?.associateBy { it.criteriaId }.orEmpty()
            val nextItems = criteria
                .sortedBy { it.displayOrder }
                .map { criterion ->
                    val inMemory = existingById[criterion.criteriaId]
                    val savedDetail = draftById[criterion.criteriaId]
                    when {
                        inMemory != null -> inMemory.copy(criterion = criterion)
                        savedDetail != null -> CriterionAssessmentState(
                            criterion = criterion,
                            resultStatus = savedDetail.resultStatus?.let { parseResultStatus(it) },
                            deductedPoints = savedDetail.deductedPoints,
                            suggestedPart = savedDetail.suggestedPart,
                            note = savedDetail.note,
                            localPhotoPath = savedDetail.localPhotoPath,
                            uploadedImageUrl = savedDetail.uploadedImageUrl,
                        )
                        else -> CriterionAssessmentState(criterion = criterion)
                    }
                }

            val restoredCount = nextItems.count { it.isAssessed }
            val resolvedClientOfflineId = savedDraft?.summary?.clientOfflineId
                ?.takeIf { it.isNotBlank() }
                ?: _uiState.value.clientOfflineId
            val scoring = computeLiveScoring(device = device, items = nextItems)
            _uiState.update {
                it.copy(
                    device = device,
                    items = nextItems,
                    liveScoring = scoring,
                    isLoading = false,
                    errorMessage = null,
                    clientOfflineId = resolvedClientOfflineId,
                    isOfflineDraftMode = isOfflineRestore,
                    draftSyncStatus = savedDraft?.summary?.syncStatus,
                    draftSyncError = savedDraft?.summary?.syncErrorMessage,
                    restoredDraftCount = if (savedDraft != null) restoredCount else 0,
                    snackbarMessage = if (savedDraft != null && restoredCount > 0 && it.items.isEmpty()) {
                        if (isOfflineRestore) {
                            "Đã khôi phục bản nháp ngoại tuyến ($restoredCount/${nextItems.size} mục)."
                        } else {
                            "Đã khôi phục tiến độ lưu nháp ($restoredCount/${nextItems.size} mục)."
                        }
                    } else {
                        it.snackbarMessage
                    },
                )
            }

            // Lưu snapshot thiết bị nếu chưa có bản nháp để sẵn sàng tiếp tục khi mất mạng đột ngột
            if (savedDraft == null) {
                persistCurrentDraft(syncStatusOverride = DraftSyncStatus.DRAFT)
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
        noteSaveJob?.cancel()
        noteSaveJob = viewModelScope.launch {
            delay(250L)
            persistCurrentDraft()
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

    /**
     * Gắn nhanh linh kiện do Trợ lý AI đề xuất vào đúng hạng mục kiểm định (AND-016 / RDL-04-US-004-TC-01).
     * Tự đồng bộ giá/tồn kho mới nhất từ kết quả kho, đặt hạng mục sang FAIL_REPLACE nếu chưa đặt,
     * tính lại điểm/giá live (BR-03), tự lưu nháp Room DB và cuộn checklist tới đúng hạng mục đó.
     */
    fun applyAiSuggestedPart(
        criteriaId: String,
        aiPart: AiSuggestedPartDto,
    ) {
        val normalizedId = criteriaId.trim().uppercase()
        val currentState = _uiState.value
        val targetItem = currentState.items.firstOrNull {
            it.criterion.criteriaId.equals(normalizedId, ignoreCase = true)
        } ?: return

        val deviceModelId = currentState.device?.modelId.orEmpty()
        val convertedPart = aiPart.toSparePartItemDto(deviceModelId)
        val mergedPart = currentState.compatibleParts
            .firstOrNull { it.partId == aiPart.partId }
            ?.copy(
                unitPrice = convertedPart.unitPrice,
                stockQuantity = convertedPart.stockQuantity,
                minStockThreshold = convertedPart.minStockThreshold,
                isLowStock = convertedPart.isLowStock,
                isOutOfStock = convertedPart.isOutOfStock,
                stockWarningLevel = convertedPart.stockWarningLevel,
                stockWarningMessage = convertedPart.stockWarningMessage,
            )
            ?: convertedPart

        val criterionName = targetItem.criterion.criteriaName
        val confirmationMessage = if (aiPart.isEffectivelyOutOfStock) {
            "Đã gắn ${aiPart.partCode} vào $criterionName (hiện hết hàng trong kho — cần báo quản lý nhập bổ sung)."
        } else {
            "Đã gắn ${aiPart.partCode} vào $criterionName."
        }

        updateItemsAndRecalculate(
            extraUpdate = { state ->
                val updatedPartsCache = if (state.compatibleParts.any { it.partId == mergedPart.partId }) {
                    state.compatibleParts.map { existing ->
                        if (existing.partId == mergedPart.partId) mergedPart else existing
                    }
                } else {
                    listOf(mergedPart) + state.compatibleParts
                }
                state.copy(
                    compatibleParts = updatedPartsCache,
                    activePartPickerCriteriaId = null,
                    activeFilter = ChecklistFilter.All,
                    scrollToCriteriaId = targetItem.criterion.criteriaId,
                    scrollRequestToken = state.scrollRequestToken + 1L,
                    snackbarMessage = confirmationMessage,
                )
            },
        ) { items ->
            items.map { item ->
                if (!item.criterion.criteriaId.equals(normalizedId, ignoreCase = true)) {
                    return@map item
                }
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
                    deductedPoints = nextPoints,
                    suggestedPart = mergedPart,
                )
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
            persistCurrentDraft()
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
                    persistCurrentDraft()
                }
                .onFailure { error ->
                    val apiError = error as? ApiException
                    val isOffline = apiError?.isNetworkError == true || apiError?.statusCode == 0
                    val message = apiError?.message
                        ?: error.message
                        ?: "Không thể tải ảnh lỗi lên máy chủ."
                    _uiState.update { state ->
                        state.copy(
                            items = state.items.map { item ->
                                if (item.criterion.criteriaId == criteriaId) {
                                    item.copy(
                                        isUploadingPhoto = false,
                                        // Khi ngoại tuyến giữ ảnh cục bộ không báo lỗi chặn gửi; SyncWorker sẽ tự upload sau
                                        photoUploadError = if (isOffline) null else message,
                                    )
                                } else {
                                    item
                                }
                            },
                            snackbarMessage = if (isOffline) {
                                "Đã lưu ảnh lỗi trên máy — sẽ tự tải lên khi có mạng."
                            } else {
                                message
                            },
                        )
                    }
                    persistCurrentDraft()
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
        val removedPath = _uiState.value.items
            .firstOrNull { it.criterion.criteriaId == criteriaId }
            ?.localPhotoPath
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
        viewModelScope.launch {
            DefectPhotoCompressor.deletePendingPhotoIfManaged(removedPath)
            persistCurrentDraft()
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

        viewModelScope.launch {
            _uiState.update {
                it.copy(
                    isSubmitting = true,
                    showConfirmSubmitDialog = false,
                    queuedOfflineSync = false,
                )
            }

            // Lưu nháp trạng thái PENDING_SYNC trước khi gọi mạng để không bao giờ mất dữ liệu
            persistCurrentDraft(syncStatusOverride = DraftSyncStatus.PENDING_SYNC, syncError = null)

            // Nếu có ảnh lỗi lưu cục bộ khi ngoại tuyến -> ưu tiên upload trước khi nộp phiếu
            var workingItems = _uiState.value.items
            for (item in workingItems) {
                val localPath = item.localPhotoPath?.takeIf { it.isNotBlank() }
                if (localPath != null && item.uploadedImageUrl.isNullOrBlank()) {
                    val file = File(localPath)
                    if (file.isFile) {
                        val uploadRes = inspectionRepository.uploadDefectPhoto(deviceId, file)
                        val uploaded = uploadRes.getOrNull()
                        if (uploaded != null) {
                            val remoteUrl = uploaded.image.imageUrl
                            draftStore.updateDetailUploadedImageUrl(
                                deviceId = deviceId,
                                criteriaId = item.criterion.criteriaId,
                                uploadedImageUrl = remoteUrl,
                            )
                            workingItems = workingItems.map { current ->
                                if (current.criterion.criteriaId == item.criterion.criteriaId) {
                                    current.copy(uploadedImageUrl = remoteUrl, photoUploadError = null)
                                } else {
                                    current
                                }
                            }
                            _uiState.update { it.copy(items = workingItems) }
                        } else {
                            val uploadErr = uploadRes.exceptionOrNull()
                            if (isTransientNetworkError(uploadErr)) {
                                queueOfflineSyncAfterNetworkError()
                                return@launch
                            }
                            val errMsg = (uploadErr as? ApiException)?.message
                                ?: uploadErr?.message
                                ?: "Không thể tải ảnh lỗi lên máy chủ."
                            draftStore.updateSyncState(
                                deviceId = deviceId,
                                syncStatus = DraftSyncStatus.SYNC_FAILED,
                                syncErrorMessage = errMsg,
                            )
                            _uiState.update {
                                it.copy(
                                    isSubmitting = false,
                                    draftSyncStatus = DraftSyncStatus.SYNC_FAILED,
                                    draftSyncError = errMsg,
                                    snackbarMessage = errMsg,
                                )
                            }
                            return@launch
                        }
                    }
                }
            }

            val details = workingItems.map { item ->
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
                clientOfflineId = _uiState.value.clientOfflineId,
                details = details,
            )

            val result = inspectionRepository.submitInspection(request)
            result
                .onSuccess { record ->
                    draftStore.deleteDraft(deviceId)
                    workingItems.forEach { item ->
                        DefectPhotoCompressor.deletePendingPhotoIfManaged(item.localPhotoPath)
                    }
                    _uiState.update {
                        it.copy(
                            isSubmitting = false,
                            submittedRecord = record,
                            queuedOfflineSync = false,
                            draftSyncStatus = DraftSyncStatus.SYNCED,
                            draftSyncError = null,
                            snackbarMessage = "Đã gửi phiếu kiểm định thành công.",
                        )
                    }
                }
                .onFailure { error ->
                    if (isTransientNetworkError(error)) {
                        queueOfflineSyncAfterNetworkError()
                    } else {
                        val message = (error as? ApiException)?.message
                            ?: error.message
                            ?: "Không thể gửi phiếu kiểm định. Vui lòng thử lại."
                        draftStore.updateSyncState(
                            deviceId = deviceId,
                            syncStatus = DraftSyncStatus.SYNC_FAILED,
                            syncErrorMessage = message,
                        )
                        _uiState.update {
                            it.copy(
                                isSubmitting = false,
                                draftSyncStatus = DraftSyncStatus.SYNC_FAILED,
                                draftSyncError = message,
                                snackbarMessage = message,
                            )
                        }
                    }
                }
        }
    }

    private suspend fun queueOfflineSyncAfterNetworkError() {
        val notice = "Đang mất mạng — Phiếu đã lưu an toàn và sẽ tự đồng bộ khi có mạng trở lại."
        persistCurrentDraft(
            syncStatusOverride = DraftSyncStatus.PENDING_SYNC,
            syncError = notice,
        )
        // Luôn yêu cầu đồng bộ toàn bộ hàng đợi bản nháp (không giới hạn theo 1 thiết bị — IMP-12)
        syncScheduler.enqueuePendingSync(null)
        _uiState.update {
            it.copy(
                isSubmitting = false,
                queuedOfflineSync = true,
                draftSyncStatus = DraftSyncStatus.PENDING_SYNC,
                draftSyncError = notice,
                snackbarMessage = "Đã lưu hàng đợi đồng bộ tự động.",
            )
        }
    }

    private fun isTransientNetworkError(error: Throwable?): Boolean {
        val apiError = error as? ApiException ?: return true
        if (apiError.isNetworkError) return true
        return apiError.statusCode == 0 || apiError.statusCode == 408 ||
            apiError.statusCode == 429 || apiError.statusCode >= 500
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
                draftSyncStatus = DraftSyncStatus.DRAFT,
                draftSyncError = null,
            )
            extraUpdate(updated)
        }
        viewModelScope.launch {
            persistCurrentDraft(syncStatusOverride = DraftSyncStatus.DRAFT, syncError = null)
        }
    }

    private suspend fun persistCurrentDraft(
        syncStatusOverride: String? = null,
        syncError: String? = _uiState.value.draftSyncError,
    ) {
        val state = _uiState.value
        val device = state.device ?: return
        if (state.submittedRecord != null || state.items.isEmpty()) return

        val statusToSave = syncStatusOverride
            ?: state.draftSyncStatus?.takeIf { it != DraftSyncStatus.SYNCED }
            ?: DraftSyncStatus.DRAFT
        val headline = DeviceUiFormatters.formatModelHeadline(
            brand = device.deviceModel.brand,
            modelName = device.deviceModel.modelName,
            storageCapacity = device.deviceModel.storageCapacity,
        )
        val draft = SavedInspectionDraft(
            summary = InspectionDraftSummary(
                deviceId = deviceId,
                clientOfflineId = state.clientOfflineId,
                receiptCode = device.receiptCode,
                imei1 = device.imei1,
                modelHeadline = headline,
                syncStatus = statusToSave,
                syncErrorMessage = syncError,
                syncedRecordId = null,
                syncedScore = null,
                syncedGrade = null,
                assessedCount = state.assessedCount,
                totalCount = state.totalCount,
                updatedAtMs = System.currentTimeMillis(),
            ),
            deviceSnapshot = device,
            details = state.items.map { item ->
                SavedDraftDetail(
                    criteriaId = item.criterion.criteriaId,
                    resultStatus = item.resultStatus?.apiValue,
                    deductedPoints = item.deductedPoints,
                    suggestedPartId = item.suggestedPart?.partId,
                    suggestedPart = item.suggestedPart,
                    note = item.note,
                    localPhotoPath = item.localPhotoPath,
                    uploadedImageUrl = item.uploadedImageUrl,
                )
            },
        )
        draftStore.saveDraft(draft)
    }

    private fun parseResultStatus(raw: String): InspectionResultStatus? = when (raw.uppercase()) {
        "PASS" -> InspectionResultStatus.PASS
        "DEGRADED" -> InspectionResultStatus.DEGRADED
        "FAIL_REPLACE" -> InspectionResultStatus.FAIL_REPLACE
        else -> null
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
        private val draftStore: InspectionDraftStore = InMemoryInspectionDraftStore(),
        private val syncScheduler: InspectionSyncScheduler = NoOpInspectionSyncScheduler,
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T {
            return InspectionChecklistViewModel(
                deviceId = deviceId,
                deviceRepository = deviceRepository,
                inspectionRepository = inspectionRepository,
                draftStore = draftStore,
                syncScheduler = syncScheduler,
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

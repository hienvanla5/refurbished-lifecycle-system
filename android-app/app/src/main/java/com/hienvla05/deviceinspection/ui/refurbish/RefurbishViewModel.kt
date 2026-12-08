package com.hienvla05.deviceinspection.ui.refurbish

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.hienvla05.deviceinspection.BuildConfig
import com.hienvla05.deviceinspection.data.remote.ApiException
import com.hienvla05.deviceinspection.data.remote.dto.CompleteRefurbishPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceDetailDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceListItemDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceReplacementSummaryDto
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.data.repository.InspectionRepository
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class RefurbishUiState(
    val searchQuery: String = "",
    val devices: List<DeviceListItemDto> = emptyList(),
    val totalCount: Int = 0,
    val currentPage: Int = 1,
    val totalPages: Int = 0,
    val isLoading: Boolean = false,
    val isRefreshing: Boolean = false,
    val isLoadingMore: Boolean = false,
    val errorMessage: String? = null,
    val snackbarMessage: String? = null,
    val apiBaseUrl: String = BuildConfig.API_BASE_URL,
    // Trạng thái BottomSheet chi tiết & xác nhận hoàn tất thay linh kiện
    val activeDeviceSummary: DeviceListItemDto? = null,
    val activeDeviceDetail: DeviceDetailDto? = null,
    val isLoadingDetail: Boolean = false,
    val detailErrorMessage: String? = null,
    val selectedReplacementIds: Set<String> = emptySet(),
    val completionNote: String = "",
    val isSubmittingCompletion: Boolean = false,
    val completionResult: CompleteRefurbishPayloadDto? = null,
    val showConfirmCompleteDialog: Boolean = false,
) {
    val activeRecordId: String?
        get() = activeDeviceDetail?.latestInspection?.recordId
            ?: activeDeviceDetail?.replacements?.firstOrNull()?.recordId

    val activeReplacements: List<DeviceReplacementSummaryDto>
        get() {
            val detail = activeDeviceDetail ?: return emptyList()
            val latestRecordId = detail.latestInspection?.recordId
            return if (!latestRecordId.isNullOrBlank()) {
                detail.replacements.filter { it.recordId == latestRecordId }
            } else {
                detail.replacements
            }
        }

    val pendingReplacements: List<DeviceReplacementSummaryDto>
        get() = activeReplacements.filter { !it.isCompleted }

    val completedReplacements: List<DeviceReplacementSummaryDto>
        get() = activeReplacements.filter { it.isCompleted }
}

class RefurbishViewModel(
    private val deviceRepository: DeviceRepository,
    private val inspectionRepository: InspectionRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(RefurbishUiState())
    val uiState: StateFlow<RefurbishUiState> = _uiState.asStateFlow()

    private var searchDebounceJob: Job? = null
    private var loadJob: Job? = null
    private var hasInitialized = false

    fun ensureLoaded() {
        val current = _uiState.value
        if (hasInitialized || current.isLoading || current.isRefreshing) return
        hasInitialized = true
        loadDevices(isRefresh = false)
    }

    fun onSearchQueryChange(query: String) {
        _uiState.update { it.copy(searchQuery = query) }
        searchDebounceJob?.cancel()
        searchDebounceJob = viewModelScope.launch {
            delay(300L)
            loadDevices(isRefresh = false)
        }
    }

    fun submitSearch() {
        searchDebounceJob?.cancel()
        loadDevices(isRefresh = false)
    }

    fun clearSearch() {
        searchDebounceJob?.cancel()
        if (_uiState.value.searchQuery.isEmpty()) return
        _uiState.update { it.copy(searchQuery = "") }
        loadDevices(isRefresh = false)
    }

    fun refresh() {
        loadDevices(isRefresh = true)
    }

    fun loadDevices(isRefresh: Boolean = false) {
        loadJob?.cancel()
        loadJob = viewModelScope.launch {
            val query = _uiState.value.searchQuery.trim().ifEmpty { null }
            val resolvedBaseUrl = deviceRepository.currentBaseUrl()
            _uiState.update { state ->
                state.copy(
                    apiBaseUrl = resolvedBaseUrl,
                    isLoading = !isRefresh && state.devices.isEmpty(),
                    isRefreshing = isRefresh,
                    errorMessage = null,
                )
            }
            val result = deviceRepository.getRefurbishingDevices(
                search = query,
                page = 1,
                pageSize = DEFAULT_PAGE_SIZE,
            )
            val updatedBaseUrl = deviceRepository.currentBaseUrl()
            result.fold(
                onSuccess = { payload ->
                    _uiState.update { state ->
                        state.copy(
                            apiBaseUrl = updatedBaseUrl,
                            devices = payload.items,
                            totalCount = payload.total,
                            currentPage = payload.page,
                            totalPages = payload.totalPages,
                            isLoading = false,
                            isRefreshing = false,
                            isLoadingMore = false,
                            errorMessage = null,
                        )
                    }
                },
                onFailure = { exc ->
                    _uiState.update { state ->
                        state.copy(
                            apiBaseUrl = updatedBaseUrl,
                            isLoading = false,
                            isRefreshing = false,
                            isLoadingMore = false,
                            errorMessage = exc.message ?: "Không thể tải danh sách máy cần thay linh kiện.",
                        )
                    }
                },
            )
        }
    }

    fun loadNextPage() {
        val current = _uiState.value
        if (current.isLoading || current.isRefreshing || current.isLoadingMore) return
        if (current.currentPage >= current.totalPages) return

        val nextPage = current.currentPage + 1
        val query = current.searchQuery.trim().ifEmpty { null }

        viewModelScope.launch {
            _uiState.update { it.copy(isLoadingMore = true) }
            val result = deviceRepository.getRefurbishingDevices(
                search = query,
                page = nextPage,
                pageSize = DEFAULT_PAGE_SIZE,
            )
            result.fold(
                onSuccess = { payload ->
                    _uiState.update { state ->
                        val merged = (state.devices + payload.items).distinctBy { it.deviceId }
                        state.copy(
                            devices = merged,
                            totalCount = payload.total,
                            currentPage = payload.page,
                            totalPages = payload.totalPages,
                            isLoadingMore = false,
                        )
                    }
                },
                onFailure = { exc ->
                    _uiState.update { state ->
                        state.copy(
                            isLoadingMore = false,
                            snackbarMessage = exc.message ?: "Không thể tải thêm thiết bị.",
                        )
                    }
                },
            )
        }
    }

    fun openDeviceSheet(device: DeviceListItemDto) {
        _uiState.update {
            it.copy(
                activeDeviceSummary = device,
                activeDeviceDetail = null,
                isLoadingDetail = true,
                detailErrorMessage = null,
                selectedReplacementIds = emptySet(),
                completionNote = "",
                isSubmittingCompletion = false,
                completionResult = null,
                showConfirmCompleteDialog = false,
            )
        }
        loadActiveDeviceDetail(device.deviceId)
    }

    fun retryLoadActiveDetail() {
        val deviceId = _uiState.value.activeDeviceSummary?.deviceId ?: return
        loadActiveDeviceDetail(deviceId)
    }

    private fun loadActiveDeviceDetail(deviceId: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoadingDetail = true, detailErrorMessage = null) }
            val result = deviceRepository.getDeviceDetail(deviceId)
            val updatedBaseUrl = deviceRepository.currentBaseUrl()
            result.fold(
                onSuccess = { detail ->
                    val latestRecordId = detail.latestInspection?.recordId
                    val scopedReplacements = if (!latestRecordId.isNullOrBlank()) {
                        detail.replacements.filter { it.recordId == latestRecordId }
                    } else {
                        detail.replacements
                    }
                    val defaultPendingIds = scopedReplacements
                        .filter { !it.isCompleted }
                        .map { it.replacementId }
                        .toSet()

                    _uiState.update { state ->
                        state.copy(
                            apiBaseUrl = updatedBaseUrl,
                            activeDeviceDetail = detail,
                            isLoadingDetail = false,
                            detailErrorMessage = null,
                            selectedReplacementIds = defaultPendingIds,
                        )
                    }
                },
                onFailure = { exc ->
                    _uiState.update { state ->
                        state.copy(
                            apiBaseUrl = updatedBaseUrl,
                            isLoadingDetail = false,
                            detailErrorMessage = exc.message ?: "Không thể tải danh sách linh kiện đã xuất kho.",
                        )
                    }
                },
            )
        }
    }

    fun dismissDeviceSheet() {
        val completed = _uiState.value.completionResult != null
        _uiState.update {
            it.copy(
                activeDeviceSummary = null,
                activeDeviceDetail = null,
                isLoadingDetail = false,
                detailErrorMessage = null,
                selectedReplacementIds = emptySet(),
                completionNote = "",
                isSubmittingCompletion = false,
                completionResult = null,
                showConfirmCompleteDialog = false,
            )
        }
        if (completed) {
            loadDevices(isRefresh = true)
        }
    }

    fun toggleReplacementSelection(replacementId: String) {
        _uiState.update { state ->
            val next = if (replacementId in state.selectedReplacementIds) {
                state.selectedReplacementIds - replacementId
            } else {
                state.selectedReplacementIds + replacementId
            }
            state.copy(selectedReplacementIds = next)
        }
    }

    fun onCompletionNoteChange(note: String) {
        _uiState.update { it.copy(completionNote = note.take(500)) }
    }

    fun requestConfirmComplete() {
        val state = _uiState.value
        if (state.isSubmittingCompletion) return
        if (state.pendingReplacements.isEmpty()) {
            _uiState.update {
                it.copy(snackbarMessage = "Tất cả linh kiện của thiết bị này đã được xác nhận thay xong.")
            }
            return
        }
        if (state.selectedReplacementIds.isEmpty()) {
            _uiState.update {
                it.copy(snackbarMessage = "Vui lòng chọn ít nhất một linh kiện đã lắp đặt xong.")
            }
            return
        }
        _uiState.update { it.copy(showConfirmCompleteDialog = true) }
    }

    fun dismissConfirmCompleteDialog() {
        _uiState.update { it.copy(showConfirmCompleteDialog = false) }
    }

    fun submitCompleteRefurbish() {
        val state = _uiState.value
        if (state.isSubmittingCompletion) return
        val recordId = state.activeRecordId
        if (recordId.isNullOrBlank()) {
            _uiState.update {
                it.copy(
                    showConfirmCompleteDialog = false,
                    snackbarMessage = "Không tìm thấy hồ sơ kiểm định tương ứng của thiết bị.",
                )
            }
            return
        }

        val allPendingIds = state.pendingReplacements.map { it.replacementId }.toSet()
        val selectedIds = state.selectedReplacementIds.intersect(allPendingIds)
        if (selectedIds.isEmpty()) {
            _uiState.update {
                it.copy(
                    showConfirmCompleteDialog = false,
                    snackbarMessage = "Vui lòng chọn ít nhất một linh kiện đang chờ thay.",
                )
            }
            return
        }
        // Nếu chọn toàn bộ linh kiện chờ -> gửi null để backend xác nhận gọn tất cả, hoặc gửi danh sách chọn từng phần
        val idsPayload = if (selectedIds.size == allPendingIds.size) null else selectedIds.toList()

        viewModelScope.launch {
            _uiState.update {
                it.copy(
                    isSubmittingCompletion = true,
                    showConfirmCompleteDialog = false,
                )
            }
            val result = inspectionRepository.completeRefurbish(
                recordId = recordId,
                replacementIds = idsPayload,
                note = state.completionNote,
            )
            result.fold(
                onSuccess = { payload ->
                    _uiState.update { current ->
                        val updatedDetail = current.activeDeviceDetail?.let { detail ->
                            val itemMap = payload.items.associateBy { it.replacementId }
                            val safeUploaded: List<String> = detail.uploadedRequiredImageTypes ?: emptyList()
                            val safeMissing: List<String> = detail.missingImageTypes ?: emptyList()
                            val safeImages = detail.images ?: emptyList()
                            val safeReplacements = (detail.replacements ?: emptyList()).map { rep ->
                                val refreshed = itemMap[rep.replacementId]
                                if (refreshed != null) {
                                    rep.copy(
                                        replacedBy = refreshed.replacedBy,
                                        replacedByName = refreshed.replacedByName,
                                        replacedAt = refreshed.replacedAt,
                                    )
                                } else {
                                    rep
                                }
                            }
                            detail.copy(
                                uploadedRequiredImageTypes = safeUploaded,
                                missingImageTypes = safeMissing,
                                images = safeImages,
                                latestInspection = detail.latestInspection?.copy(
                                    overallScore = payload.overallScore,
                                    overallGrade = payload.overallGrade,
                                ),
                                replacements = safeReplacements,
                            )
                        }
                        val nextPendingIds = updatedDetail?.replacements
                            ?.filter { it.recordId == recordId && !it.isCompleted }
                            ?.map { it.replacementId }
                            ?.toSet()
                            .orEmpty()
                        current.copy(
                            isSubmittingCompletion = false,
                            activeDeviceDetail = updatedDetail,
                            selectedReplacementIds = nextPendingIds,
                            completionNote = "",
                            completionResult = payload,
                            snackbarMessage = if (payload.readyForLock) {
                                "Đã xác nhận thay xong toàn bộ linh kiện (${payload.previousOverallScore} → ${payload.overallScore} điểm)."
                            } else {
                                "Đã xác nhận ${payload.completedReplacements}/${payload.totalReplacements} linh kiện."
                            },
                        )
                    }
                    loadDevices(isRefresh = true)
                },
                onFailure = { exc ->
                    val apiExc = exc as? ApiException
                    val message = apiExc?.message ?: exc.message ?: "Không thể xác nhận hoàn tất thay linh kiện."
                    _uiState.update { current ->
                        current.copy(
                            isSubmittingCompletion = false,
                            snackbarMessage = message,
                        )
                    }
                    if (apiExc?.statusCode == 409) {
                        state.activeDeviceSummary?.deviceId?.let { loadActiveDeviceDetail(it) }
                        loadDevices(isRefresh = true)
                    }
                },
            )
        }
    }

    fun consumeSnackbar() {
        _uiState.update { it.copy(snackbarMessage = null) }
    }

    fun resetForLogout() {
        searchDebounceJob?.cancel()
        loadJob?.cancel()
        hasInitialized = false
        _uiState.value = RefurbishUiState()
    }

    class Factory(
        private val deviceRepository: DeviceRepository,
        private val inspectionRepository: InspectionRepository,
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T {
            return RefurbishViewModel(
                deviceRepository = deviceRepository,
                inspectionRepository = inspectionRepository,
            ) as T
        }
    }

    companion object {
        private const val DEFAULT_PAGE_SIZE = 20
    }
}

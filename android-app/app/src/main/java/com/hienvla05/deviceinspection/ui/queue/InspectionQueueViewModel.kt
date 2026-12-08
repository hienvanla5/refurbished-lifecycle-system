package com.hienvla05.deviceinspection.ui.queue

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.hienvla05.deviceinspection.BuildConfig
import com.hienvla05.deviceinspection.data.local.db.DraftSyncStatus
import com.hienvla05.deviceinspection.data.local.db.InMemoryInspectionDraftStore
import com.hienvla05.deviceinspection.data.local.db.InspectionDraftStore
import com.hienvla05.deviceinspection.data.local.db.InspectionDraftSummary
import com.hienvla05.deviceinspection.data.remote.ApiException
import com.hienvla05.deviceinspection.data.remote.dto.DeviceListItemDto
import com.hienvla05.deviceinspection.data.remote.dto.StartInspectionPayloadDto
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.data.sync.InspectionSyncScheduler
import com.hienvla05.deviceinspection.data.sync.NoOpInspectionSyncScheduler
import com.hienvla05.deviceinspection.data.sync.OfflineInspectionSyncEngine
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class QueueSegment {
    PENDING,
    INSPECTING,
}

data class InspectionQueueUiState(
    val segment: QueueSegment = QueueSegment.PENDING,
    val searchQuery: String = "",
    val devices: List<DeviceListItemDto> = emptyList(),
    val pendingTotalCount: Int? = null,
    val inspectingTotalCount: Int? = null,
    val currentPage: Int = 1,
    val totalPages: Int = 0,
    val totalCount: Int = 0,
    val isLoading: Boolean = false,
    val isRefreshing: Boolean = false,
    val isLoadingMore: Boolean = false,
    val startingDeviceId: String? = null,
    val errorMessage: String? = null,
    val snackbarMessage: String? = null,
    val apiBaseUrl: String = BuildConfig.API_BASE_URL,
    val startedSession: StartInspectionPayloadDto? = null,
    val knownQueueCodes: Set<String> = emptySet(),
    val activeDrafts: List<InspectionDraftSummary> = emptyList(),
    val isSyncingDrafts: Boolean = false,
) {
    val pendingSyncDraftCount: Int
        get() = activeDrafts.count {
            it.syncStatus == DraftSyncStatus.PENDING_SYNC ||
                it.syncStatus == DraftSyncStatus.SYNCING ||
                it.syncStatus == DraftSyncStatus.SYNC_FAILED
        }
}

class InspectionQueueViewModel(
    private val deviceRepository: DeviceRepository,
    private val draftStore: InspectionDraftStore = InMemoryInspectionDraftStore(),
    private val syncScheduler: InspectionSyncScheduler = NoOpInspectionSyncScheduler,
    private val offlineSyncEngine: OfflineInspectionSyncEngine? = null,
) : ViewModel() {

    private val _uiState = MutableStateFlow(InspectionQueueUiState())
    val uiState: StateFlow<InspectionQueueUiState> = _uiState.asStateFlow()

    private var searchDebounceJob: Job? = null
    private var loadJob: Job? = null

    init {
        observeLocalDrafts()
    }

    private fun observeLocalDrafts() {
        viewModelScope.launch {
            draftStore.observeActiveDrafts().collect { drafts ->
                _uiState.update { it.copy(activeDrafts = drafts) }
            }
        }
    }

    fun ensureLoaded() {
        val current = _uiState.value
        if (current.pendingSyncDraftCount > 0) {
            syncScheduler.enqueuePendingSync()
        }
        if (current.isLoading || current.isRefreshing) return
        if (current.devices.isEmpty() && current.pendingTotalCount == null && current.inspectingTotalCount == null) {
            loadQueue(isRefresh = false)
        }
    }

    fun syncPendingDraftsNow() {
        if (_uiState.value.isSyncingDrafts) return
        val engine = offlineSyncEngine
        if (engine == null) {
            syncScheduler.enqueuePendingSync()
            _uiState.update {
                it.copy(snackbarMessage = "Đã xếp lịch đồng bộ các phiếu chờ khi có mạng.")
            }
            return
        }

        viewModelScope.launch {
            _uiState.update { it.copy(isSyncingDrafts = true) }
            val summary = engine.syncPendingDrafts()
            if (summary.shouldRetryWorker) {
                syncScheduler.enqueuePendingSync()
            }
            val notice = when {
                summary.syncedCount > 0 && summary.retryNeededCount == 0 && summary.permanentFailureCount == 0 ->
                    "Đã đồng bộ thành công ${summary.syncedCount} phiếu kiểm định."
                summary.syncedCount > 0 ->
                    "Đã đồng bộ ${summary.syncedCount} phiếu; còn phiếu đang chờ xử lý."
                summary.retryNeededCount > 0 ->
                    "Chưa kết nối được máy chủ. Ứng dụng sẽ tự đồng bộ lại khi có mạng."
                summary.permanentFailureCount > 0 ->
                    "Một số phiếu đồng bộ chưa thành công. Mở phiếu nháp để kiểm tra lại."
                else -> "Không có phiếu kiểm định nào đang chờ đồng bộ."
            }
            _uiState.update {
                it.copy(
                    isSyncingDrafts = false,
                    snackbarMessage = notice,
                )
            }
            if (summary.syncedCount > 0) {
                loadQueue(isRefresh = true)
            }
        }
    }

    fun selectSegment(segment: QueueSegment) {
        if (_uiState.value.segment == segment) return
        _uiState.update {
            it.copy(
                segment = segment,
                devices = emptyList(),
                currentPage = 1,
                totalPages = 0,
                totalCount = 0,
                errorMessage = null,
            )
        }
        loadQueue(isRefresh = false)
    }

    fun onSearchQueryChange(query: String) {
        _uiState.update { it.copy(searchQuery = query) }
        searchDebounceJob?.cancel()
        searchDebounceJob = viewModelScope.launch {
            delay(300L)
            loadQueue(isRefresh = false)
        }
    }

    fun submitSearch() {
        searchDebounceJob?.cancel()
        loadQueue(isRefresh = false)
    }

    fun applySearchAndRefresh(query: String) {
        searchDebounceJob?.cancel()
        _uiState.update {
            it.copy(
                segment = QueueSegment.PENDING,
                searchQuery = query,
                errorMessage = null,
            )
        }
        loadQueue(isRefresh = false)
    }

    fun clearSearch() {
        searchDebounceJob?.cancel()
        if (_uiState.value.searchQuery.isEmpty()) return
        _uiState.update { it.copy(searchQuery = "") }
        loadQueue(isRefresh = false)
    }

    fun refresh() {
        loadQueue(isRefresh = true)
    }

    fun loadQueue(isRefresh: Boolean = false) {
        loadJob?.cancel()
        loadJob = viewModelScope.launch {
            val activeSegment = _uiState.value.segment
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

            val result = when (activeSegment) {
                QueueSegment.PENDING -> deviceRepository.getInspectionQueue(
                    search = query,
                    page = 1,
                    pageSize = DEFAULT_PAGE_SIZE,
                )
                QueueSegment.INSPECTING -> deviceRepository.getInspectingDevices(
                    search = query,
                    page = 1,
                    pageSize = DEFAULT_PAGE_SIZE,
                )
            }

            val updatedBaseUrl = deviceRepository.currentBaseUrl()
            result.fold(
                onSuccess = { payload ->
                    val queueCodes = if (activeSegment == QueueSegment.PENDING) {
                        extractKnownCodes(payload.items)
                    } else {
                        _uiState.value.knownQueueCodes
                    }
                    _uiState.update { state ->
                        state.copy(
                            apiBaseUrl = updatedBaseUrl,
                            devices = payload.items,
                            currentPage = payload.page,
                            totalPages = payload.totalPages,
                            totalCount = payload.total,
                            pendingTotalCount = if (activeSegment == QueueSegment.PENDING && query == null) {
                                payload.total
                            } else {
                                state.pendingTotalCount
                            },
                            inspectingTotalCount = if (activeSegment == QueueSegment.INSPECTING && query == null) {
                                payload.total
                            } else {
                                state.inspectingTotalCount
                            },
                            isLoading = false,
                            isRefreshing = false,
                            isLoadingMore = false,
                            errorMessage = null,
                            knownQueueCodes = queueCodes,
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
                            errorMessage = exc.message ?: "Không thể tải danh sách thiết bị lúc này.",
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
        val activeSegment = current.segment
        val query = current.searchQuery.trim().ifEmpty { null }

        viewModelScope.launch {
            _uiState.update { it.copy(isLoadingMore = true) }
            val result = when (activeSegment) {
                QueueSegment.PENDING -> deviceRepository.getInspectionQueue(
                    search = query,
                    page = nextPage,
                    pageSize = DEFAULT_PAGE_SIZE,
                )
                QueueSegment.INSPECTING -> deviceRepository.getInspectingDevices(
                    search = query,
                    page = nextPage,
                    pageSize = DEFAULT_PAGE_SIZE,
                )
            }
            result.fold(
                onSuccess = { payload ->
                    _uiState.update { state ->
                        val merged = (state.devices + payload.items).distinctBy { it.deviceId }
                        val updatedCodes = if (activeSegment == QueueSegment.PENDING) {
                            state.knownQueueCodes + extractKnownCodes(payload.items)
                        } else {
                            state.knownQueueCodes
                        }
                        state.copy(
                            devices = merged,
                            currentPage = payload.page,
                            totalPages = payload.totalPages,
                            totalCount = payload.total,
                            isLoadingMore = false,
                            knownQueueCodes = updatedCodes,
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

    fun startInspection(device: DeviceListItemDto) {
        if (_uiState.value.startingDeviceId != null) return

        viewModelScope.launch {
            _uiState.update { it.copy(startingDeviceId = device.deviceId) }
            val result = deviceRepository.startInspection(device.deviceId)
            result.fold(
                onSuccess = { started ->
                    _uiState.update { state ->
                        val remaining = state.devices.filterNot { it.deviceId == device.deviceId }
                        val updatedPendingCount = state.pendingTotalCount?.let { count ->
                            (count - 1).coerceAtLeast(0)
                        }
                        val updatedInspectingCount = state.inspectingTotalCount?.let { count ->
                            count + 1
                        }
                        state.copy(
                            devices = remaining,
                            totalCount = (state.totalCount - 1).coerceAtLeast(0),
                            pendingTotalCount = updatedPendingCount,
                            inspectingTotalCount = updatedInspectingCount,
                            startingDeviceId = null,
                            startedSession = started,
                            knownQueueCodes = extractKnownCodes(remaining),
                        )
                    }
                },
                onFailure = { exc ->
                    val apiExc = exc as? ApiException
                    val message = exc.message ?: "Không thể nhận kiểm định thiết bị này."
                    _uiState.update { state ->
                        state.copy(
                            startingDeviceId = null,
                            snackbarMessage = message,
                        )
                    }
                    // Nếu thiết bị đã bị kỹ thuật viên khác nhận (409) hoặc thay đổi trạng thái -> tự làm mới hàng đợi
                    if (apiExc?.statusCode == 409 || apiExc?.statusCode == 400 || apiExc?.statusCode == 404) {
                        loadQueue(isRefresh = true)
                    }
                },
            )
        }
    }

    fun notifyExternalSessionStarted(deviceId: String) {
        _uiState.update { state ->
            val hadDevice = state.devices.any { it.deviceId == deviceId }
            val remaining = if (state.segment == QueueSegment.PENDING) {
                state.devices.filterNot { it.deviceId == deviceId }
            } else {
                state.devices
            }
            state.copy(
                devices = remaining,
                totalCount = if (hadDevice && state.segment == QueueSegment.PENDING) {
                    (state.totalCount - 1).coerceAtLeast(0)
                } else {
                    state.totalCount
                },
                pendingTotalCount = if (hadDevice) {
                    state.pendingTotalCount?.let { (it - 1).coerceAtLeast(0) }
                } else {
                    state.pendingTotalCount
                },
                inspectingTotalCount = state.inspectingTotalCount?.let { it + 1 },
                knownQueueCodes = if (state.segment == QueueSegment.PENDING) {
                    extractKnownCodes(remaining)
                } else {
                    state.knownQueueCodes
                },
            )
        }
    }

    fun consumeStartedSession() {
        _uiState.update { it.copy(startedSession = null) }
    }

    fun consumeSnackbar() {
        _uiState.update { it.copy(snackbarMessage = null) }
    }

    fun resetForLogout() {
        searchDebounceJob?.cancel()
        loadJob?.cancel()
        _uiState.value = InspectionQueueUiState(activeDrafts = _uiState.value.activeDrafts)
    }

    private fun extractKnownCodes(items: List<DeviceListItemDto>): Set<String> = buildSet {
        items.forEach { item ->
            add(item.imei1)
            item.imei2?.takeIf { it.isNotBlank() }?.let { add(it) }
            add(item.receiptCode)
        }
    }

    class Factory(
        private val deviceRepository: DeviceRepository,
        private val draftStore: InspectionDraftStore = InMemoryInspectionDraftStore(),
        private val syncScheduler: InspectionSyncScheduler = NoOpInspectionSyncScheduler,
        private val offlineSyncEngine: OfflineInspectionSyncEngine? = null,
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T {
            return InspectionQueueViewModel(
                deviceRepository = deviceRepository,
                draftStore = draftStore,
                syncScheduler = syncScheduler,
                offlineSyncEngine = offlineSyncEngine,
            ) as T
        }
    }

    companion object {
        private const val DEFAULT_PAGE_SIZE = 20
    }
}

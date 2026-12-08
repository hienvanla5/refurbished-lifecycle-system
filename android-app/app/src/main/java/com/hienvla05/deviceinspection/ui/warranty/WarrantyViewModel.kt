package com.hienvla05.deviceinspection.ui.warranty

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.hienvla05.deviceinspection.BuildConfig
import com.hienvla05.deviceinspection.data.remote.ApiException
import com.hienvla05.deviceinspection.data.remote.dto.WarrantyTicketItemDto
import com.hienvla05.deviceinspection.data.repository.WarrantyRepository
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

/**
 * Độ dài tối thiểu (số ký tự sau khi trim) bắt buộc cho biên bản đóng phiếu bảo hành
 * (Hoàn tất trả máy / Từ chối bảo hành). Khai báo tập trung để dễ điều chỉnh, tương thích với ngưỡng >= 5 ở Backend.
 */
const val MIN_WARRANTY_CLOSING_NOTE_LENGTH: Int = 15

enum class WarrantyFilterTab(val apiStatus: String?, val openOnly: Boolean) {
    OPEN(apiStatus = null, openOnly = true),
    RECEIVED(apiStatus = "RECEIVED", openOnly = false),
    DIAGNOSING(apiStatus = "DIAGNOSING", openOnly = false),
    REPAIRING(apiStatus = "REPAIRING", openOnly = false),
    COMPLETED(apiStatus = "COMPLETED", openOnly = false),
    REJECTED(apiStatus = "REJECTED", openOnly = false),
    ALL(apiStatus = null, openOnly = false),
}

data class WarrantyUiState(
    val activeFilter: WarrantyFilterTab = WarrantyFilterTab.OPEN,
    val searchQuery: String = "",
    val tickets: List<WarrantyTicketItemDto> = emptyList(),
    val statusCounts: Map<String, Int> = emptyMap(),
    val openCount: Int = 0,
    val unassignedCount: Int = 0,
    val allTotal: Int = 0,
    val totalCount: Int = 0,
    val currentPage: Int = 1,
    val totalPages: Int = 0,
    val isLoading: Boolean = false,
    val isRefreshing: Boolean = false,
    val isLoadingMore: Boolean = false,
    val errorMessage: String? = null,
    val snackbarMessage: String? = null,
    val apiBaseUrl: String = BuildConfig.API_BASE_URL,
    // Trạng thái màn hình xử lý chi tiết phiếu bảo hành
    val activeTicket: WarrantyTicketItemDto? = null,
    val selectedTargetStatus: String? = null,
    val resolutionNote: String = "",
    val noteValidationError: String? = null,
    val isUpdatingStatus: Boolean = false,
    val showCloseConfirmDialog: Boolean = false,
) {
    val requiresResolutionNote: Boolean
        get() = selectedTargetStatus == "COMPLETED" || selectedTargetStatus == "REJECTED"
}

class WarrantyViewModel(
    private val warrantyRepository: WarrantyRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(WarrantyUiState())
    val uiState: StateFlow<WarrantyUiState> = _uiState.asStateFlow()

    private var searchDebounceJob: Job? = null
    private var loadJob: Job? = null
    private var hasInitialized = false

    fun ensureLoaded() {
        val current = _uiState.value
        if (hasInitialized || current.isLoading || current.isRefreshing) return
        hasInitialized = true
        loadTickets(isRefresh = false)
    }

    fun selectFilter(filter: WarrantyFilterTab) {
        if (_uiState.value.activeFilter == filter) return
        _uiState.update {
            it.copy(
                activeFilter = filter,
                tickets = emptyList(),
                currentPage = 1,
                totalPages = 0,
                errorMessage = null,
            )
        }
        loadTickets(isRefresh = false)
    }

    fun onSearchQueryChange(query: String) {
        _uiState.update { it.copy(searchQuery = query) }
        searchDebounceJob?.cancel()
        searchDebounceJob = viewModelScope.launch {
            delay(300L)
            loadTickets(isRefresh = false)
        }
    }

    fun submitSearch() {
        searchDebounceJob?.cancel()
        loadTickets(isRefresh = false)
    }

    fun clearSearch() {
        searchDebounceJob?.cancel()
        if (_uiState.value.searchQuery.isEmpty()) return
        _uiState.update { it.copy(searchQuery = "") }
        loadTickets(isRefresh = false)
    }

    fun refresh() {
        loadTickets(isRefresh = true)
    }

    fun loadTickets(isRefresh: Boolean = false) {
        loadJob?.cancel()
        loadJob = viewModelScope.launch {
            val filter = _uiState.value.activeFilter
            val query = _uiState.value.searchQuery.trim().ifEmpty { null }
            val resolvedBaseUrl = warrantyRepository.currentBaseUrl()
            _uiState.update { state ->
                state.copy(
                    apiBaseUrl = resolvedBaseUrl,
                    isLoading = !isRefresh && state.tickets.isEmpty(),
                    isRefreshing = isRefresh,
                    errorMessage = null,
                )
            }

            val result = warrantyRepository.listTickets(
                ticketStatus = filter.apiStatus,
                openOnly = filter.openOnly,
                mineOrUnassigned = true,
                search = query,
                page = 1,
                pageSize = DEFAULT_PAGE_SIZE,
            )
            val updatedBaseUrl = warrantyRepository.currentBaseUrl()
            result.fold(
                onSuccess = { payload ->
                    _uiState.update { state ->
                        val refreshedActive = state.activeTicket?.let { active ->
                            payload.items.firstOrNull { it.ticketId == active.ticketId } ?: active
                        }
                        state.copy(
                            apiBaseUrl = updatedBaseUrl,
                            tickets = payload.items,
                            statusCounts = payload.statusCounts,
                            openCount = payload.openCount,
                            unassignedCount = payload.unassignedCount,
                            allTotal = payload.allTotal,
                            totalCount = payload.total,
                            currentPage = payload.page,
                            totalPages = payload.totalPages,
                            isLoading = false,
                            isRefreshing = false,
                            isLoadingMore = false,
                            errorMessage = null,
                            activeTicket = refreshedActive,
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
                            errorMessage = exc.message ?: "Không thể tải danh sách phiếu bảo hành.",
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
        val filter = current.activeFilter
        val query = current.searchQuery.trim().ifEmpty { null }

        viewModelScope.launch {
            _uiState.update { it.copy(isLoadingMore = true) }
            val result = warrantyRepository.listTickets(
                ticketStatus = filter.apiStatus,
                openOnly = filter.openOnly,
                mineOrUnassigned = true,
                search = query,
                page = nextPage,
                pageSize = DEFAULT_PAGE_SIZE,
            )
            result.fold(
                onSuccess = { payload ->
                    _uiState.update { state ->
                        val merged = (state.tickets + payload.items).distinctBy { it.ticketId }
                        state.copy(
                            tickets = merged,
                            currentPage = payload.page,
                            totalPages = payload.totalPages,
                            totalCount = payload.total,
                            isLoadingMore = false,
                        )
                    }
                },
                onFailure = { exc ->
                    _uiState.update { state ->
                        state.copy(
                            isLoadingMore = false,
                            snackbarMessage = exc.message ?: "Không thể tải thêm phiếu bảo hành.",
                        )
                    }
                },
            )
        }
    }

    fun openTicketById(ticketId: String) {
        val currentActive = _uiState.value.activeTicket
        if (currentActive != null && currentActive.ticketId == ticketId) return
        val matched = _uiState.value.tickets.firstOrNull { it.ticketId == ticketId }
        if (matched != null) {
            openTicketSheet(matched)
        }
    }

    fun openTicketSheet(ticket: WarrantyTicketItemDto) {
        val defaultTarget = resolvePrimaryNextStatus(ticket)
        _uiState.update {
            it.copy(
                activeTicket = ticket,
                selectedTargetStatus = defaultTarget,
                resolutionNote = ticket.resolutionNote.orEmpty(),
                noteValidationError = null,
                isUpdatingStatus = false,
                showCloseConfirmDialog = false,
            )
        }
    }

    fun dismissTicketSheet() {
        _uiState.update {
            it.copy(
                activeTicket = null,
                selectedTargetStatus = null,
                resolutionNote = "",
                noteValidationError = null,
                isUpdatingStatus = false,
                showCloseConfirmDialog = false,
            )
        }
    }

    fun selectTargetStatus(targetStatus: String) {
        _uiState.update {
            it.copy(
                selectedTargetStatus = targetStatus,
                noteValidationError = null,
            )
        }
    }

    fun onResolutionNoteChange(note: String) {
        _uiState.update {
            it.copy(
                resolutionNote = note.take(1000),
                noteValidationError = null,
            )
        }
    }

    fun requestSubmitStatusUpdate() {
        val state = _uiState.value
        val ticket = state.activeTicket ?: return
        val target = state.selectedTargetStatus ?: run {
            _uiState.update {
                it.copy(
                    noteValidationError = "Vui lòng chọn kết quả xử lý trước khi xác nhận.",
                )
            }
            return
        }
        if (state.isUpdatingStatus || ticket.isClosed) return

        val trimmedNote = state.resolutionNote.trim()
        val isClosing = target == "COMPLETED" || target == "REJECTED"
        if (isClosing && trimmedNote.length < MIN_CLOSING_NOTE_LENGTH) {
            _uiState.update {
                it.copy(
                    noteValidationError = if (target == "REJECTED") {
                        "Vui lòng nêu rõ lý do từ chối bảo hành (tối thiểu $MIN_CLOSING_NOTE_LENGTH ký tự)."
                    } else {
                        "Vui lòng nhập kết quả sửa chữa trước khi trả máy (tối thiểu $MIN_CLOSING_NOTE_LENGTH ký tự)."
                    },
                )
            }
            return
        }

        if (isClosing) {
            _uiState.update { it.copy(showCloseConfirmDialog = true) }
        } else {
            performStatusUpdate(ticket = ticket, targetStatus = target, note = trimmedNote)
        }
    }

    fun dismissCloseConfirmDialog() {
        _uiState.update { it.copy(showCloseConfirmDialog = false) }
    }

    fun confirmCloseTicket() {
        val state = _uiState.value
        val ticket = state.activeTicket ?: return
        val target = state.selectedTargetStatus ?: return
        _uiState.update { it.copy(showCloseConfirmDialog = false) }
        performStatusUpdate(
            ticket = ticket,
            targetStatus = target,
            note = state.resolutionNote.trim(),
        )
    }

    private fun performStatusUpdate(
        ticket: WarrantyTicketItemDto,
        targetStatus: String,
        note: String,
    ) {
        if (_uiState.value.isUpdatingStatus) return

        viewModelScope.launch {
            _uiState.update { it.copy(isUpdatingStatus = true, noteValidationError = null) }
            val result = warrantyRepository.updateTicketStatus(
                ticketId = ticket.ticketId,
                targetStatus = targetStatus,
                resolutionNote = note.ifEmpty { null },
            )
            result.fold(
                onSuccess = { updated ->
                    val notice = when (updated.ticketStatus) {
                        "DIAGNOSING" -> "Đã nhận kiểm tra phiếu ${updated.ticketCode}."
                        "REPAIRING" -> "Đã chuyển phiếu ${updated.ticketCode} sang giai đoạn sửa chữa."
                        "COMPLETED" -> "Đã hoàn tất phiếu ${updated.ticketCode} và trả thiết bị về trạng thái đã bán."
                        "REJECTED" -> "Đã đóng phiếu ${updated.ticketCode} (từ chối bảo hành) và trả máy cho khách."
                        else -> "Đã cập nhật tiến độ phiếu ${updated.ticketCode}."
                    }
                    _uiState.update { state ->
                        val nextTarget = resolvePrimaryNextStatus(updated)
                        state.copy(
                            isUpdatingStatus = false,
                            activeTicket = if (updated.isClosed) null else updated,
                            selectedTargetStatus = if (updated.isClosed) null else nextTarget,
                            resolutionNote = if (updated.isClosed) "" else updated.resolutionNote.orEmpty(),
                            snackbarMessage = notice,
                        )
                    }
                    loadTickets(isRefresh = true)
                },
                onFailure = { exc ->
                    val apiExc = exc as? ApiException
                    val message = apiExc?.message ?: exc.message ?: "Không thể cập nhật tiến độ phiếu bảo hành."
                    _uiState.update { state ->
                        state.copy(
                            isUpdatingStatus = false,
                            snackbarMessage = message,
                        )
                    }
                    if (apiExc?.statusCode == 409) {
                        loadTickets(isRefresh = true)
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
        _uiState.value = WarrantyUiState()
    }

    /**
     * Chỉ chọn sẵn bước trung gian không mang tính kết thúc không thể hoàn tác (DIAGNOSING, REPAIRING).
     * Khi chỉ còn lựa chọn kết thúc (COMPLETED / REJECTED), bắt buộc trả null để kỹ thuật viên chọn chủ động.
     */
    private fun resolvePrimaryNextStatus(ticket: WarrantyTicketItemDto): String? {
        val allowed = ticket.allowedNextStatuses
        if (allowed.isEmpty()) return null
        return when (ticket.ticketStatus) {
            "RECEIVED" -> allowed.firstOrNull { it == "DIAGNOSING" }
            "DIAGNOSING" -> allowed.firstOrNull { it == "REPAIRING" }
            "REPAIRING" -> null
            else -> null
        }
    }

    class Factory(
        private val warrantyRepository: WarrantyRepository,
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T {
            return WarrantyViewModel(warrantyRepository) as T
        }
    }

    companion object {
        private const val DEFAULT_PAGE_SIZE = 20
        const val MIN_CLOSING_NOTE_LENGTH: Int = MIN_WARRANTY_CLOSING_NOTE_LENGTH
    }
}

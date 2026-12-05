package com.hienvla05.deviceinspection.ui.session

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.hienvla05.deviceinspection.BuildConfig
import com.hienvla05.deviceinspection.data.remote.dto.DeviceDetailDto
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class InspectionSessionUiState(
    val deviceId: String,
    val isLoading: Boolean = true,
    val detail: DeviceDetailDto? = null,
    val apiBaseUrl: String = BuildConfig.API_BASE_URL,
    val errorMessage: String? = null,
    val justLockedNow: Boolean = false,
)

class InspectionSessionViewModel(
    private val deviceId: String,
    private val justLockedNow: Boolean,
    private val deviceRepository: DeviceRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        InspectionSessionUiState(
            deviceId = deviceId,
            justLockedNow = justLockedNow,
        ),
    )
    val uiState: StateFlow<InspectionSessionUiState> = _uiState.asStateFlow()

    init {
        loadDetail()
    }

    fun loadDetail() {
        viewModelScope.launch {
            val baseUrl = deviceRepository.currentBaseUrl()
            _uiState.update {
                it.copy(
                    apiBaseUrl = baseUrl,
                    isLoading = true,
                    errorMessage = null,
                )
            }
            val result = deviceRepository.getDeviceDetail(deviceId)
            val resolvedBaseUrl = deviceRepository.currentBaseUrl()
            result.fold(
                onSuccess = { detail ->
                    _uiState.update {
                        it.copy(
                            apiBaseUrl = resolvedBaseUrl,
                            isLoading = false,
                            detail = detail,
                            errorMessage = null,
                        )
                    }
                },
                onFailure = { exc ->
                    _uiState.update {
                        it.copy(
                            apiBaseUrl = resolvedBaseUrl,
                            isLoading = false,
                            errorMessage = exc.message ?: "Không thể tải hồ sơ thiết bị lúc này.",
                        )
                    }
                },
            )
        }
    }

    class Factory(
        private val deviceId: String,
        private val justLockedNow: Boolean,
        private val deviceRepository: DeviceRepository,
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T {
            return InspectionSessionViewModel(deviceId, justLockedNow, deviceRepository) as T
        }
    }
}

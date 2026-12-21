package com.hienvla05.deviceinspection.ui.scanner

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.hienvla05.deviceinspection.BuildConfig
import com.hienvla05.deviceinspection.data.remote.dto.DeviceListItemDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceQrLabelPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.StartInspectionPayloadDto
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.data.repository.ScannedDeviceLookup
import com.hienvla05.deviceinspection.scanner.ImeiScannerParser
import com.hienvla05.deviceinspection.scanner.ScanCandidate
import com.hienvla05.deviceinspection.scanner.ScanCodeKind
import com.hienvla05.deviceinspection.scanner.ScannerMode
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

sealed interface ScannerLookupState {
    data object Idle : ScannerLookupState
    data class Searching(val code: String) : ScannerLookupState
    data class PublicQrDetected(val token: String) : ScannerLookupState
    data class ReadyToInspect(val device: DeviceListItemDto) : ScannerLookupState
    data class MissingCornerImages(val device: DeviceListItemDto) : ScannerLookupState
    data class AlreadyInspecting(val device: DeviceListItemDto) : ScannerLookupState
    data class OtherStatus(val device: DeviceListItemDto) : ScannerLookupState
    data class NotFound(val code: String) : ScannerLookupState
    data class Error(val code: String, val message: String) : ScannerLookupState
}

data class ImeiScannerUiState(
    val mode: ScannerMode = ScannerMode.BARCODE,
    val isTorchEnabled: Boolean = false,
    val isScanningActive: Boolean = true,
    val detectedMode: ScannerMode? = null,
    val decodeLatencyMs: Long? = null,
    val candidates: List<ScanCandidate> = emptyList(),
    val selectedCode: String? = null,
    val lookupState: ScannerLookupState = ScannerLookupState.Idle,
    val isStartingInspection: Boolean = false,
    val startErrorMessage: String? = null,
    val startedSession: StartInspectionPayloadDto? = null,
    val showManualDialog: Boolean = false,
    val manualInput: String = "",
    val manualInputError: String? = null,
    val apiBaseUrl: String = BuildConfig.API_BASE_URL,
    val showQrLabelSheet: Boolean = false,
    val isLoadingQrLabel: Boolean = false,
    val qrLabelDeviceId: String? = null,
    val qrLabelPayload: DeviceQrLabelPayloadDto? = null,
    val qrLabelErrorMessage: String? = null,
)

class ImeiScannerViewModel(
    private val deviceRepository: DeviceRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(ImeiScannerUiState())
    val uiState: StateFlow<ImeiScannerUiState> = _uiState.asStateFlow()

    private var lookupJob: Job? = null

    fun selectMode(mode: ScannerMode) {
        if (_uiState.value.mode == mode) return
        lookupJob?.cancel()
        _uiState.update {
            it.copy(
                mode = mode,
                isScanningActive = true,
                detectedMode = null,
                decodeLatencyMs = null,
                candidates = emptyList(),
                selectedCode = null,
                lookupState = ScannerLookupState.Idle,
                isStartingInspection = false,
                startErrorMessage = null,
            )
        }
    }

    fun toggleTorch() {
        _uiState.update { it.copy(isTorchEnabled = !it.isTorchEnabled) }
    }

    fun setTorchEnabled(enabled: Boolean) {
        _uiState.update { it.copy(isTorchEnabled = enabled) }
    }

    fun onCandidatesDetected(
        candidates: List<ScanCandidate>,
        sourceMode: ScannerMode,
        elapsedMs: Long,
    ) {
        if (candidates.isEmpty()) return
        val primary = candidates.first()
        _uiState.update {
            it.copy(
                isScanningActive = false,
                detectedMode = sourceMode,
                decodeLatencyMs = elapsedMs,
                candidates = candidates,
                selectedCode = primary.code,
                startErrorMessage = null,
            )
        }
        if (primary.kind == ScanCodeKind.QR_TRACE_TOKEN) {
            _uiState.update {
                it.copy(lookupState = ScannerLookupState.PublicQrDetected(primary.code))
            }
        } else {
            lookupScannedCode(primary.code)
        }
    }

    fun selectCandidate(candidate: ScanCandidate) {
        if (_uiState.value.selectedCode == candidate.code &&
            _uiState.value.lookupState !is ScannerLookupState.Error
        ) {
            return
        }
        _uiState.update {
            it.copy(
                selectedCode = candidate.code,
                startErrorMessage = null,
            )
        }
        if (candidate.kind == ScanCodeKind.QR_TRACE_TOKEN) {
            _uiState.update {
                it.copy(lookupState = ScannerLookupState.PublicQrDetected(candidate.code))
            }
        } else {
            lookupScannedCode(candidate.code)
        }
    }

    fun resumeScanning() {
        lookupJob?.cancel()
        _uiState.update {
            it.copy(
                isScanningActive = true,
                detectedMode = null,
                decodeLatencyMs = null,
                candidates = emptyList(),
                selectedCode = null,
                lookupState = ScannerLookupState.Idle,
                isStartingInspection = false,
                startErrorMessage = null,
            )
        }
    }

    fun openManualDialog() {
        _uiState.update {
            it.copy(
                showManualDialog = true,
                isScanningActive = false,
                manualInputError = null,
            )
        }
    }

    fun dismissManualDialog() {
        _uiState.update { state ->
            state.copy(
                showManualDialog = false,
                manualInputError = null,
                isScanningActive = state.lookupState is ScannerLookupState.Idle,
            )
        }
    }

    fun onManualInputChange(value: String) {
        _uiState.update { it.copy(manualInput = value, manualInputError = null) }
    }

    fun submitManualLookup() {
        val normalized = ImeiScannerParser.normalizeManualQuery(_uiState.value.manualInput)
        if (normalized.length < 4) {
            _uiState.update {
                it.copy(manualInputError = "Nhập ít nhất 4 ký tự cuối IMEI, đầy đủ 15 số IMEI hoặc mã phiếu.")
            }
            return
        }
        val manualCandidate = ScanCandidate(
            code = normalized,
            kind = if (normalized.startsWith("REC-", ignoreCase = true)) {
                ScanCodeKind.RECEIPT_CODE
            } else {
                ScanCodeKind.IMEI
            },
            label = if (normalized.startsWith("REC-", ignoreCase = true)) "Mã phiếu" else "Nhập thủ công",
        )
        _uiState.update {
            it.copy(
                showManualDialog = false,
                isScanningActive = false,
                detectedMode = null,
                decodeLatencyMs = null,
                candidates = listOf(manualCandidate),
                selectedCode = normalized,
                manualInputError = null,
                startErrorMessage = null,
            )
        }
        lookupScannedCode(normalized)
    }

    fun retryLookup() {
        val code = _uiState.value.selectedCode ?: return
        lookupScannedCode(code)
    }

    fun startInspectionForMatchedDevice() {
        val device = when (val state = _uiState.value.lookupState) {
            is ScannerLookupState.ReadyToInspect -> state.device
            else -> return
        }
        if (_uiState.value.isStartingInspection) return

        viewModelScope.launch {
            _uiState.update { it.copy(isStartingInspection = true, startErrorMessage = null) }
            val result = deviceRepository.startInspection(device.deviceId)
            result.fold(
                onSuccess = { started ->
                    _uiState.update {
                        it.copy(
                            isStartingInspection = false,
                            startErrorMessage = null,
                            startedSession = started,
                        )
                    }
                },
                onFailure = { exc ->
                    _uiState.update {
                        it.copy(
                            isStartingInspection = false,
                            startErrorMessage = exc.message
                                ?: "Không thể nhận kiểm định thiết bị này lúc này.",
                        )
                    }
                },
            )
        }
    }

    fun consumeStartedSession() {
        _uiState.update { it.copy(startedSession = null) }
    }

    fun openQrLabel(deviceId: String) {
        val cleanedId = deviceId.trim()
        if (cleanedId.isEmpty()) return
        viewModelScope.launch {
            _uiState.update {
                it.copy(
                    showQrLabelSheet = true,
                    isLoadingQrLabel = true,
                    qrLabelDeviceId = cleanedId,
                    qrLabelPayload = null,
                    qrLabelErrorMessage = null,
                )
            }
            val result = deviceRepository.getDeviceQrLabel(cleanedId)
            result.fold(
                onSuccess = { label ->
                    _uiState.update {
                        it.copy(
                            isLoadingQrLabel = false,
                            qrLabelPayload = label,
                            qrLabelErrorMessage = null,
                        )
                    }
                },
                onFailure = { exc ->
                    _uiState.update {
                        it.copy(
                            isLoadingQrLabel = false,
                            qrLabelPayload = null,
                            qrLabelErrorMessage = exc.message
                                ?: "Không thể tải tem kiểm định của thiết bị này.",
                        )
                    }
                },
            )
        }
    }

    fun retryQrLabel() {
        val targetId = _uiState.value.qrLabelDeviceId ?: return
        openQrLabel(targetId)
    }

    fun dismissQrLabelSheet() {
        _uiState.update {
            it.copy(
                showQrLabelSheet = false,
                isLoadingQrLabel = false,
                qrLabelErrorMessage = null,
            )
        }
    }

    private fun lookupScannedCode(code: String) {
        lookupJob?.cancel()
        lookupJob = viewModelScope.launch {
            val baseUrl = deviceRepository.currentBaseUrl()
            _uiState.update {
                it.copy(
                    apiBaseUrl = baseUrl,
                    lookupState = ScannerLookupState.Searching(code),
                    startErrorMessage = null,
                )
            }
            val result = deviceRepository.findDeviceByScannedCode(code)
            val resolvedBaseUrl = deviceRepository.currentBaseUrl()
            result.fold(
                onSuccess = { match ->
                    val nextState = when (match) {
                        is ScannedDeviceLookup.FoundReady -> ScannerLookupState.ReadyToInspect(match.device)
                        is ScannedDeviceLookup.FoundMissingImages -> ScannerLookupState.MissingCornerImages(match.device)
                        is ScannedDeviceLookup.FoundAlreadyInspecting -> ScannerLookupState.AlreadyInspecting(match.device)
                        is ScannedDeviceLookup.FoundOtherStatus -> ScannerLookupState.OtherStatus(match.device)
                        is ScannedDeviceLookup.NotFound -> ScannerLookupState.NotFound(match.scannedCode)
                    }
                    _uiState.update {
                        it.copy(
                            apiBaseUrl = resolvedBaseUrl,
                            lookupState = nextState,
                        )
                    }
                },
                onFailure = { exc ->
                    _uiState.update {
                        it.copy(
                            apiBaseUrl = resolvedBaseUrl,
                            lookupState = ScannerLookupState.Error(
                                code = code,
                                message = exc.message ?: "Không thể tra cứu thiết bị trên máy chủ.",
                            ),
                        )
                    }
                },
            )
        }
    }

    class Factory(
        private val deviceRepository: DeviceRepository,
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T {
            return ImeiScannerViewModel(deviceRepository) as T
        }
    }
}

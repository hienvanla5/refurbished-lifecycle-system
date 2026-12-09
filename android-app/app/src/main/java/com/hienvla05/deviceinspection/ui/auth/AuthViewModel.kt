package com.hienvla05.deviceinspection.ui.auth

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.hienvla05.deviceinspection.BuildConfig
import com.hienvla05.deviceinspection.data.local.DataStoreTokenStorage
import com.hienvla05.deviceinspection.data.remote.ApiException
import com.hienvla05.deviceinspection.data.remote.dto.AuthenticatedUserDto
import com.hienvla05.deviceinspection.data.remote.dto.HealthPayloadDto
import com.hienvla05.deviceinspection.data.repository.AuthRepository
import com.hienvla05.deviceinspection.data.repository.SessionRestoreResult
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class AuthUiState(
    val isBootstrapping: Boolean = true,
    val isSubmitting: Boolean = false,
    val isDebugMode: Boolean = BuildConfig.DEBUG,
    val isPhysicalDevice: Boolean = false,
    val devLanApiUrl: String = "",
    val recentServerUrls: List<String> = emptyList(),
    val username: String = "",
    val password: String = "",
    val apiBaseUrl: String = BuildConfig.API_BASE_URL,
    val authenticatedUser: AuthenticatedUserDto? = null,
    val isOfflineSession: Boolean = false,
    val errorMessage: String? = null,
    val isNetworkError: Boolean = false,
    val snackbarMessage: String? = null,
    val healthStatus: HealthPayloadDto? = null,
    val healthError: String? = null,
    val isCheckingHealth: Boolean = false,
    val isTestingConnection: Boolean = false,
    val isDiscoveringServer: Boolean = false,
    val connectionTestSuccess: Boolean? = null,
    val connectionTestNotice: String? = null,
)

class AuthViewModel(
    private val authRepository: AuthRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        AuthUiState(
            isDebugMode = authRepository.isDebugBuild(),
            isPhysicalDevice = authRepository.isPhysicalDevice(),
            devLanApiUrl = authRepository.devLanUrl(),
        ),
    )
    val uiState: StateFlow<AuthUiState> = _uiState.asStateFlow()

    init {
        observeUnauthorizedEvents()
        bootstrapSession()
    }

    private fun observeUnauthorizedEvents() {
        viewModelScope.launch {
            authRepository.sessionExpiredEvents.collect { notice ->
                _uiState.update { state ->
                    state.copy(
                        isBootstrapping = false,
                        authenticatedUser = null,
                        isOfflineSession = false,
                        errorMessage = notice,
                        isNetworkError = false,
                        snackbarMessage = notice,
                    )
                }
            }
        }
    }

    private fun bootstrapSession() {
        viewModelScope.launch {
            val result = authRepository.restoreAndVerifySession()
            val resolvedBaseUrl = authRepository.currentBaseUrl()
            val recentUrls = authRepository.recentServerUrls()
            when (result) {
                is SessionRestoreResult.Authenticated -> {
                    _uiState.update {
                        it.copy(
                            isBootstrapping = false,
                            apiBaseUrl = resolvedBaseUrl,
                            recentServerUrls = recentUrls,
                            authenticatedUser = result.user,
                            isOfflineSession = false,
                            errorMessage = null,
                            isNetworkError = false,
                        )
                    }
                    refreshHealth()
                }
                is SessionRestoreResult.AuthenticatedOffline -> {
                    _uiState.update {
                        it.copy(
                            isBootstrapping = false,
                            apiBaseUrl = resolvedBaseUrl,
                            recentServerUrls = recentUrls,
                            authenticatedUser = result.user,
                            isOfflineSession = true,
                            errorMessage = null,
                            isNetworkError = false,
                        )
                    }
                }
                is SessionRestoreResult.Rejected -> {
                    _uiState.update {
                        it.copy(
                            isBootstrapping = false,
                            apiBaseUrl = resolvedBaseUrl,
                            recentServerUrls = recentUrls,
                            authenticatedUser = null,
                            errorMessage = result.message,
                            isNetworkError = false,
                        )
                    }
                }
                SessionRestoreResult.Unauthenticated -> {
                    _uiState.update {
                        it.copy(
                            isBootstrapping = false,
                            apiBaseUrl = resolvedBaseUrl,
                            recentServerUrls = recentUrls,
                            authenticatedUser = null,
                        )
                    }
                }
            }
        }
    }

    fun onUsernameChange(value: String) {
        _uiState.update { it.copy(username = value, errorMessage = null, isNetworkError = false) }
    }

    fun onPasswordChange(value: String) {
        _uiState.update { it.copy(password = value, errorMessage = null, isNetworkError = false) }
    }

    fun onApiBaseUrlSave(rawUrl: String) {
        viewModelScope.launch {
            val updated = authRepository.updateBaseUrl(rawUrl)
            val recentUrls = authRepository.recentServerUrls()
            _uiState.update {
                it.copy(
                    apiBaseUrl = updated,
                    recentServerUrls = recentUrls,
                    errorMessage = null,
                    isNetworkError = false,
                    connectionTestSuccess = null,
                    connectionTestNotice = null,
                    snackbarMessage = "Đã lưu địa chỉ máy chủ.",
                )
            }
        }
    }

    fun autoDiscoverServer() {
        if (_uiState.value.isDiscoveringServer || _uiState.value.isTestingConnection) return

        viewModelScope.launch {
            _uiState.update {
                it.copy(
                    isDiscoveringServer = true,
                    connectionTestSuccess = null,
                    connectionTestNotice = null,
                )
            }
            val discoveryResult = authRepository.discoverBackendServer()
            val resolvedUrl = authRepository.currentBaseUrl()
            val recentUrls = authRepository.recentServerUrls()
            discoveryResult.fold(
                onSuccess = { foundUrl ->
                    _uiState.update {
                        it.copy(
                            apiBaseUrl = foundUrl,
                            recentServerUrls = recentUrls,
                            isDiscoveringServer = false,
                            isNetworkError = false,
                            errorMessage = null,
                            connectionTestSuccess = true,
                            connectionTestNotice = "Đã tự tìm thấy và kết nối máy chủ ($foundUrl).",
                            snackbarMessage = "Đã kết nối máy chủ mới.",
                        )
                    }
                },
                onFailure = { exc ->
                    _uiState.update {
                        it.copy(
                            apiBaseUrl = resolvedUrl,
                            recentServerUrls = recentUrls,
                            isDiscoveringServer = false,
                            isNetworkError = true,
                            connectionTestSuccess = false,
                            connectionTestNotice = exc.message
                                ?: "Không tự tìm thấy máy chủ trong mạng Wi-Fi hiện tại.",
                        )
                    }
                },
            )
        }
    }

    fun testServerConnection(overrideBaseUrl: String? = null) {
        if (_uiState.value.isTestingConnection || _uiState.value.isDiscoveringServer) return

        viewModelScope.launch {
            val effectiveUrl = syncBaseUrlIfNeeded(overrideBaseUrl)
            _uiState.update {
                it.copy(
                    apiBaseUrl = effectiveUrl,
                    isTestingConnection = true,
                    connectionTestSuccess = null,
                    connectionTestNotice = null,
                )
            }
            val healthResult = authRepository.checkBackendHealth()
            val resolvedUrl = authRepository.currentBaseUrl()
            val recentUrls = authRepository.recentServerUrls()
            healthResult.fold(
                onSuccess = {
                    val notice = if (authRepository.isDebugBuild()) {
                        "Kết nối máy chủ thành công ($resolvedUrl)."
                    } else {
                        "Kết nối máy chủ thành công."
                    }
                    _uiState.update {
                        it.copy(
                            apiBaseUrl = resolvedUrl,
                            recentServerUrls = recentUrls,
                            isTestingConnection = false,
                            isNetworkError = false,
                            errorMessage = null,
                            connectionTestSuccess = true,
                            connectionTestNotice = notice,
                        )
                    }
                },
                onFailure = { exc ->
                    _uiState.update {
                        it.copy(
                            apiBaseUrl = resolvedUrl,
                            recentServerUrls = recentUrls,
                            isTestingConnection = false,
                            isNetworkError = (exc as? ApiException)?.isNetworkError ?: true,
                            connectionTestSuccess = false,
                            connectionTestNotice = exc.message ?: "Không thể kết nối tới máy chủ.",
                        )
                    }
                },
            )
        }
    }

    fun submitLogin(overrideBaseUrl: String? = null) {
        val current = _uiState.value
        if (current.isSubmitting) return

        viewModelScope.launch {
            val effectiveUrl = syncBaseUrlIfNeeded(overrideBaseUrl)
            _uiState.update {
                it.copy(
                    apiBaseUrl = effectiveUrl,
                    isSubmitting = true,
                    errorMessage = null,
                    isNetworkError = false,
                )
            }
            val result = authRepository.login(current.username, current.password)
            val resolvedUrl = authRepository.currentBaseUrl()
            val recentUrls = authRepository.recentServerUrls()
            result.fold(
                onSuccess = { user ->
                    _uiState.update {
                        it.copy(
                            apiBaseUrl = resolvedUrl,
                            recentServerUrls = recentUrls,
                            isSubmitting = false,
                            password = "",
                            authenticatedUser = user,
                            isOfflineSession = false,
                            errorMessage = null,
                            isNetworkError = false,
                            connectionTestSuccess = null,
                            connectionTestNotice = null,
                        )
                    }
                    refreshHealth()
                },
                onFailure = { exc ->
                    _uiState.update {
                        it.copy(
                            apiBaseUrl = resolvedUrl,
                            recentServerUrls = recentUrls,
                            isSubmitting = false,
                            isNetworkError = (exc as? ApiException)?.isNetworkError ?: false,
                            errorMessage = exc.message ?: "Đăng nhập không thành công.",
                        )
                    }
                },
            )
        }
    }

    private suspend fun syncBaseUrlIfNeeded(overrideBaseUrl: String?): String {
        val candidate = overrideBaseUrl?.trim()
        if (candidate.isNullOrEmpty()) {
            return authRepository.currentBaseUrl()
        }
        val current = _uiState.value.apiBaseUrl
        val normalizedCandidate = DataStoreTokenStorage.normalizeBaseUrl(candidate, current)
        return if (normalizedCandidate != current) {
            authRepository.updateBaseUrl(normalizedCandidate)
        } else {
            current
        }
    }

    fun refreshHealth() {
        viewModelScope.launch {
            _uiState.update { it.copy(isCheckingHealth = true, healthError = null) }
            val result = authRepository.checkBackendHealth()
            val resolvedUrl = authRepository.currentBaseUrl()
            result.fold(
                onSuccess = { payload ->
                    _uiState.update {
                        it.copy(
                            apiBaseUrl = resolvedUrl,
                            isCheckingHealth = false,
                            healthStatus = payload,
                            healthError = null,
                            isOfflineSession = false,
                        )
                    }
                },
                onFailure = { exc ->
                    _uiState.update {
                        it.copy(
                            apiBaseUrl = resolvedUrl,
                            isCheckingHealth = false,
                            healthError = exc.message,
                        )
                    }
                },
            )
        }
    }

    fun logout() {
        viewModelScope.launch {
            authRepository.logout()
            _uiState.update {
                it.copy(
                    authenticatedUser = null,
                    isOfflineSession = false,
                    password = "",
                    healthStatus = null,
                    healthError = null,
                    errorMessage = null,
                    isNetworkError = false,
                    connectionTestSuccess = null,
                    connectionTestNotice = null,
                    snackbarMessage = "Đã đăng xuất tài khoản.",
                )
            }
        }
    }

    fun consumeSnackbar() {
        _uiState.update { it.copy(snackbarMessage = null) }
    }

    class Factory(private val authRepository: AuthRepository) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T {
            return AuthViewModel(authRepository) as T
        }
    }
}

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
    val isPhysicalDevice: Boolean = false,
    val devLanApiUrl: String = "",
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
    val connectionTestSuccess: Boolean? = null,
    val connectionTestNotice: String? = null,
)

class AuthViewModel(
    private val authRepository: AuthRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        AuthUiState(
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
            val savedBaseUrl = authRepository.currentBaseUrl()
            when (val result = authRepository.restoreAndVerifySession()) {
                is SessionRestoreResult.Authenticated -> {
                    _uiState.update {
                        it.copy(
                            isBootstrapping = false,
                            apiBaseUrl = savedBaseUrl,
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
                            apiBaseUrl = savedBaseUrl,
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
                            apiBaseUrl = savedBaseUrl,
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
                            apiBaseUrl = savedBaseUrl,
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
            _uiState.update {
                it.copy(
                    apiBaseUrl = updated,
                    errorMessage = null,
                    isNetworkError = false,
                    connectionTestSuccess = null,
                    connectionTestNotice = null,
                    snackbarMessage = "Đã lưu địa chỉ máy chủ: $updated",
                )
            }
        }
    }

    fun testServerConnection(overrideBaseUrl: String? = null) {
        if (_uiState.value.isTestingConnection) return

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
            healthResult.fold(
                onSuccess = { payload ->
                    _uiState.update {
                        it.copy(
                            apiBaseUrl = resolvedUrl,
                            isTestingConnection = false,
                            isNetworkError = false,
                            errorMessage = null,
                            connectionTestSuccess = true,
                            connectionTestNotice =
                                "Kết nối OK tới $resolvedUrl (${payload.environment}, DB: ${payload.database})",
                        )
                    }
                },
                onFailure = { exc ->
                    _uiState.update {
                        it.copy(
                            apiBaseUrl = resolvedUrl,
                            isTestingConnection = false,
                            isNetworkError = (exc as? ApiException)?.isNetworkError ?: true,
                            connectionTestSuccess = false,
                            connectionTestNotice = exc.message ?: "Không kết nối được tới $resolvedUrl",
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
            result.fold(
                onSuccess = { user ->
                    _uiState.update {
                        it.copy(
                            apiBaseUrl = resolvedUrl,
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
                            isSubmitting = false,
                            isNetworkError = (exc as? ApiException)?.isNetworkError ?: false,
                            errorMessage = exc.message ?: "Đăng nhập thất bại.",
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
            authRepository.checkBackendHealth().fold(
                onSuccess = { payload ->
                    _uiState.update {
                        it.copy(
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
                    snackbarMessage = "Đã đăng xuất khỏi tài khoản Kỹ thuật viên.",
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

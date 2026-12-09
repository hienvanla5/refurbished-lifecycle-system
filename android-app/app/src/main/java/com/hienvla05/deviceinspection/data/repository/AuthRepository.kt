package com.hienvla05.deviceinspection.data.repository

import com.google.gson.Gson
import com.hienvla05.deviceinspection.BuildConfig
import com.hienvla05.deviceinspection.data.local.DataStoreTokenStorage
import com.hienvla05.deviceinspection.data.local.DeviceEnvironment
import com.hienvla05.deviceinspection.data.local.TokenStorage
import com.hienvla05.deviceinspection.data.remote.ApiException
import com.hienvla05.deviceinspection.data.remote.EnvelopeParser
import com.hienvla05.deviceinspection.data.remote.InspectionApiService
import com.hienvla05.deviceinspection.data.remote.NetworkFailoverExecutor
import com.hienvla05.deviceinspection.data.remote.NoOpServerDiscoveryProvider
import com.hienvla05.deviceinspection.data.remote.RetrofitClientFactory
import com.hienvla05.deviceinspection.data.remote.ServerDiscoveryProvider
import com.hienvla05.deviceinspection.data.remote.dto.AuthenticatedUserDto
import com.hienvla05.deviceinspection.data.remote.dto.HealthPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.LoginRequestDto
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.asSharedFlow

sealed interface SessionRestoreResult {
    data object Unauthenticated : SessionRestoreResult
    data class Authenticated(val user: AuthenticatedUserDto) : SessionRestoreResult
    data class AuthenticatedOffline(val user: AuthenticatedUserDto) : SessionRestoreResult
    data class Rejected(val message: String) : SessionRestoreResult
}

class AuthRepository(
    private val tokenStorage: TokenStorage,
    apiServiceFactory: (String) -> InspectionApiService,
    private val gson: Gson = RetrofitClientFactory.sharedGson,
    isPhysicalDeviceProvider: () -> Boolean = { !DeviceEnvironment.isEmulator() },
    devLanUrlProvider: () -> String = { DataStoreTokenStorage.buildDevLanUrl() },
    isDebugBuildProvider: () -> Boolean = { BuildConfig.DEBUG },
    extraDevLanUrlsProvider: () -> List<String> = { emptyList() },
    serverDiscovery: ServerDiscoveryProvider = NoOpServerDiscoveryProvider,
) {
    private val networkExecutor = NetworkFailoverExecutor(
        tokenStorage = tokenStorage,
        apiServiceFactory = apiServiceFactory,
        isPhysicalDeviceProvider = isPhysicalDeviceProvider,
        devLanUrlProvider = devLanUrlProvider,
        isDebugBuildProvider = isDebugBuildProvider,
        extraDevLanUrlsProvider = extraDevLanUrlsProvider,
        serverDiscovery = serverDiscovery,
    )

    private val _sessionExpiredEvents = MutableSharedFlow<String>(extraBufferCapacity = 1)
    val sessionExpiredEvents: SharedFlow<String> = _sessionExpiredEvents.asSharedFlow()

    fun isPhysicalDevice(): Boolean = networkExecutor.isPhysicalDevice()

    fun devLanUrl(): String = networkExecutor.devLanUrl()

    fun isDebugBuild(): Boolean = networkExecutor.isDebugBuild()

    suspend fun notifyUnauthorized() {
        tokenStorage.clearSession()
        _sessionExpiredEvents.tryEmit("Phiên đăng nhập đã hết hạn, vui lòng đăng nhập lại.")
    }

    suspend fun currentBaseUrl(): String = tokenStorage.getBaseUrl()

    suspend fun recentServerUrls(): List<String> = networkExecutor.recentServerUrls()

    suspend fun discoverBackendServer(): Result<String> = networkExecutor.discoverAndSaveBackendUrl()

    suspend fun updateBaseUrl(newBaseUrl: String): String {
        val normalized = DataStoreTokenStorage.normalizeBaseUrl(newBaseUrl)
        val autoLan = devLanUrl()
        val isCustomOverride = autoLan.isBlank() || normalized != autoLan
        tokenStorage.saveBaseUrl(normalized, isCustomOverride = isCustomOverride)
        return tokenStorage.getBaseUrl()
    }

    suspend fun login(username: String, password: String): Result<AuthenticatedUserDto> {
        val trimmedUser = username.trim()
        if (trimmedUser.isEmpty() || password.isEmpty()) {
            return Result.failure(ApiException(400, "Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu."))
        }

        return networkExecutor.execute { api ->
            val response = api.login(
                LoginRequestDto(
                    username = trimmedUser,
                    password = password,
                    clientPlatform = CLIENT_PLATFORM_ANDROID,
                ),
            )
            val payload = EnvelopeParser.unwrapSuccess(response, gson)
            if (payload.user.role != ALLOWED_ANDROID_ROLE) {
                tokenStorage.clearSession()
                throw ApiException(statusCode = 403, message = ROLE_DENIED_MESSAGE)
            }
            tokenStorage.saveSession(payload.accessToken, payload.user)
            payload.user
        }
    }

    suspend fun restoreAndVerifySession(): SessionRestoreResult {
        val token = tokenStorage.getAccessToken()
        val storedUser = tokenStorage.getStoredUser()
        if (token.isNullOrBlank()) {
            return SessionRestoreResult.Unauthenticated
        }

        val verifyResult = networkExecutor.execute { api ->
            val response = api.getCurrentUser()
            val verifiedUser = EnvelopeParser.unwrapSuccess(response, gson)
            if (verifiedUser.role != ALLOWED_ANDROID_ROLE) {
                tokenStorage.clearSession()
                throw ApiException(statusCode = 403, message = ROLE_DENIED_MESSAGE)
            }
            tokenStorage.saveSession(token, verifiedUser)
            verifiedUser
        }

        return verifyResult.fold(
            onSuccess = { verifiedUser ->
                SessionRestoreResult.Authenticated(verifiedUser)
            },
            onFailure = { exc ->
                val apiExc = exc as? ApiException
                if (apiExc?.isNetworkError == true) {
                    if (storedUser != null && storedUser.role == ALLOWED_ANDROID_ROLE) {
                        SessionRestoreResult.AuthenticatedOffline(storedUser)
                    } else {
                        SessionRestoreResult.Unauthenticated
                    }
                } else {
                    tokenStorage.clearSession()
                    SessionRestoreResult.Rejected(
                        apiExc?.message ?: "Phiên đăng nhập không hợp lệ, vui lòng đăng nhập lại.",
                    )
                }
            },
        )
    }

    suspend fun checkBackendHealth(): Result<HealthPayloadDto> {
        return networkExecutor.execute { api ->
            val response = api.checkHealth(checkDb = true)
            EnvelopeParser.unwrapSuccess(response, gson)
        }
    }

    suspend fun logout() {
        tokenStorage.clearSession()
    }

    companion object {
        const val CLIENT_PLATFORM_ANDROID = "ANDROID"
        const val ALLOWED_ANDROID_ROLE = "TECHNICIAN"
        const val ROLE_DENIED_MESSAGE =
            "Ứng dụng chỉ dành cho Kỹ thuật viên. Quản trị viên và Nhân viên kinh doanh vui lòng đăng nhập trên trang quản trị."
    }
}

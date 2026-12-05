package com.hienvla05.deviceinspection.data.repository

import com.google.gson.Gson
import com.hienvla05.deviceinspection.BuildConfig
import com.hienvla05.deviceinspection.data.local.DataStoreTokenStorage
import com.hienvla05.deviceinspection.data.local.DeviceEnvironment
import com.hienvla05.deviceinspection.data.local.TokenStorage
import com.hienvla05.deviceinspection.data.remote.ApiException
import com.hienvla05.deviceinspection.data.remote.EnvelopeParser
import com.hienvla05.deviceinspection.data.remote.InspectionApiService
import com.hienvla05.deviceinspection.data.remote.RetrofitClientFactory
import com.hienvla05.deviceinspection.data.remote.dto.AuthenticatedUserDto
import com.hienvla05.deviceinspection.data.remote.dto.HealthPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.LoginRequestDto
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.asSharedFlow
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import java.net.UnknownServiceException
import javax.net.ssl.SSLException

sealed interface SessionRestoreResult {
    data object Unauthenticated : SessionRestoreResult
    data class Authenticated(val user: AuthenticatedUserDto) : SessionRestoreResult
    data class AuthenticatedOffline(val user: AuthenticatedUserDto) : SessionRestoreResult
    data class Rejected(val message: String) : SessionRestoreResult
}

class AuthRepository(
    private val tokenStorage: TokenStorage,
    private val apiServiceFactory: (String) -> InspectionApiService,
    private val gson: Gson = RetrofitClientFactory.sharedGson,
    private val isPhysicalDeviceProvider: () -> Boolean = { !DeviceEnvironment.isEmulator() },
    private val devLanUrlProvider: () -> String = { DataStoreTokenStorage.buildDevLanUrl() },
    private val isDebugBuildProvider: () -> Boolean = { BuildConfig.DEBUG },
) {
    private val _sessionExpiredEvents = MutableSharedFlow<String>(extraBufferCapacity = 1)
    val sessionExpiredEvents: SharedFlow<String> = _sessionExpiredEvents.asSharedFlow()

    fun isPhysicalDevice(): Boolean = isPhysicalDeviceProvider()

    fun devLanUrl(): String = devLanUrlProvider()

    fun isDebugBuild(): Boolean = isDebugBuildProvider()

    suspend fun notifyUnauthorized() {
        tokenStorage.clearSession()
        _sessionExpiredEvents.tryEmit("Phiên đăng nhập đã hết hạn, vui lòng đăng nhập lại.")
    }

    suspend fun currentBaseUrl(): String = tokenStorage.getBaseUrl()

    suspend fun updateBaseUrl(newBaseUrl: String): String {
        tokenStorage.saveBaseUrl(newBaseUrl)
        return tokenStorage.getBaseUrl()
    }

    suspend fun login(username: String, password: String): Result<AuthenticatedUserDto> {
        val trimmedUser = username.trim()
        if (trimmedUser.isEmpty() || password.isEmpty()) {
            return Result.failure(ApiException(400, "Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu."))
        }

        val activeBaseUrl = tokenStorage.getBaseUrl()
        return executeNetworkCall(activeBaseUrl) { api ->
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

        val activeBaseUrl = tokenStorage.getBaseUrl()
        val verifyResult = executeNetworkCall(activeBaseUrl) { api ->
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
        val activeBaseUrl = tokenStorage.getBaseUrl()
        return executeNetworkCall(activeBaseUrl) { api ->
            val response = api.checkHealth(checkDb = true)
            EnvelopeParser.unwrapSuccess(response, gson)
        }
    }

    suspend fun logout() {
        tokenStorage.clearSession()
    }

    private fun resolveCandidateUrls(primaryUrl: String): List<String> {
        val normalizedPrimary = DataStoreTokenStorage.normalizeBaseUrl(primaryUrl)
        val devLan = devLanUrlProvider().let {
            if (it.isBlank()) "" else DataStoreTokenStorage.normalizeBaseUrl(it)
        }
        val autoKnownUrls = buildSet {
            add(DataStoreTokenStorage.EMULATOR_LOOPBACK_URL)
            add(DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL)
            if (devLan.isNotBlank()) add(devLan)
        }
        if (normalizedPrimary !in autoKnownUrls) {
            return listOf(normalizedPrimary)
        }

        if (!isPhysicalDeviceProvider()) {
            if (!isDebugBuildProvider()) {
                return listOf(normalizedPrimary)
            }
            return buildList {
                add(normalizedPrimary)
                if (DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL !in this) {
                    add(DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL)
                }
                if (devLan.isNotBlank() && devLan !in this) {
                    add(devLan)
                }
            }
        }

        return buildList {
            if (normalizedPrimary != DataStoreTokenStorage.EMULATOR_LOOPBACK_URL) {
                add(normalizedPrimary)
            }
            if (devLan.isNotBlank() && devLan !in this) {
                add(devLan)
            }
            if (DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL !in this) {
                add(DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL)
            }
            if (isEmpty()) {
                add(normalizedPrimary)
            }
        }
    }

    private suspend fun <T> executeNetworkCall(
        baseUrl: String,
        block: suspend (InspectionApiService) -> T,
    ): Result<T> {
        val normalizedPrimary = DataStoreTokenStorage.normalizeBaseUrl(baseUrl)
        val candidates = resolveCandidateUrls(normalizedPrimary)
        var lastIoException: IOException? = null
        var lastAttemptedUrl = normalizedPrimary

        for (candidate in candidates) {
            lastAttemptedUrl = candidate
            try {
                val api = apiServiceFactory(candidate)
                val result = block(api)
                if (candidate != normalizedPrimary) {
                    tokenStorage.saveBaseUrl(candidate)
                }
                return Result.success(result)
            } catch (exc: ApiException) {
                if (candidate != normalizedPrimary) {
                    tokenStorage.saveBaseUrl(candidate)
                }
                return Result.failure(exc)
            } catch (exc: IllegalArgumentException) {
                return Result.failure(
                    ApiException(
                        statusCode = 0,
                        message = exc.message ?: "Địa chỉ máy chủ không hợp lệ.",
                        isNetworkError = true,
                    ),
                )
            } catch (exc: IOException) {
                lastIoException = exc
            } catch (exc: Exception) {
                return Result.failure(
                    ApiException(
                        statusCode = 0,
                        message = EnvelopeParser.humanizeApiMessage(exc.message)
                            .ifBlank { "Không thể kết nối tới máy chủ lúc này." },
                    ),
                )
            }
        }

        val ioErr = lastIoException
            ?: IOException("Không thể kết nối tới ${candidates.joinToString(", ")}")
        return Result.failure(
            classifyConnectionException(
                exc = ioErr,
                primaryUrl = normalizedPrimary,
                lastAttemptedUrl = lastAttemptedUrl,
                attemptedUrls = candidates,
            ),
        )
    }

    private fun classifyConnectionException(
        exc: IOException,
        primaryUrl: String,
        lastAttemptedUrl: String,
        attemptedUrls: List<String>,
    ): ApiException {
        if (!isDebugBuildProvider()) {
            val releaseMessage = when (exc) {
                is SocketTimeoutException ->
                    "Máy chủ phản hồi quá chậm. Vui lòng kiểm tra kết nối Wi-Fi và thử lại."
                is UnknownHostException ->
                    "Không tìm thấy máy chủ. Vui lòng kiểm tra kết nối mạng."
                else ->
                    "Không thể kết nối tới máy chủ. Vui lòng kiểm tra kết nối Wi-Fi và thử lại."
            }
            return ApiException(statusCode = 0, message = releaseMessage, isNetworkError = true)
        }

        val isPhysical = isPhysicalDeviceProvider()
        val usesEmulatorHost = primaryUrl.contains("10.0.2.2")
        val usesLoopback = lastAttemptedUrl.contains("127.0.0.1") || lastAttemptedUrl.contains("localhost")
        val triedSummary = attemptedUrls.joinToString(" -> ")

        val detailMessage = when {
            isPhysical && usesEmulatorHost && attemptedUrls.size == 1 ->
                "Đang chạy trên máy thật nên không dùng được 10.0.2.2 (chỉ dành cho máy ảo). Hãy chọn IP LAN Wi-Fi hoặc http://127.0.0.1:8000/ kèm 'adb reverse tcp:8000 tcp:8000'."
            exc is UnknownServiceException || (exc.message?.contains("CLEARTEXT", ignoreCase = true) == true) ->
                "Thiết bị đang chặn kết nối HTTP chưa mã hóa tới $lastAttemptedUrl (chính sách CLEARTEXT). Hãy dùng bản debug mới nhất hoặc cấu hình HTTPS."
            exc is SSLException ->
                "Lỗi kết nối bảo mật HTTPS tới $lastAttemptedUrl. Nếu máy chủ thử nghiệm chạy HTTP, hãy đổi sang http://."
            exc is UnknownHostException ->
                "Không tìm thấy địa chỉ máy chủ: $lastAttemptedUrl. Kiểm tra lại IP và kết nối Wi-Fi."
            exc is ConnectException && usesLoopback ->
                "Không kết nối được tới $triedSummary. Hãy đảm bảo máy chủ chạy '--host 0.0.0.0 --port 8000' hoặc chọn IP LAN Wi-Fi của máy tính."
            exc is ConnectException ->
                "Kết nối tới $triedSummary bị từ chối. Hãy kiểm tra máy chủ đã bật '--host 0.0.0.0 --port 8000' và tường lửa chưa chặn cổng 8000."
            exc is SocketTimeoutException ->
                "Quá thời gian chờ phản hồi từ $triedSummary. Kiểm tra 2 thiết bị cùng mạng Wi-Fi và cổng 8000."
            else ->
                "Không kết nối được tới máy chủ ($triedSummary). Kiểm tra lại địa chỉ máy chủ hoặc mạng Wi-Fi."
        }
        return ApiException(statusCode = 0, message = detailMessage, isNetworkError = true)
    }

    companion object {
        const val CLIENT_PLATFORM_ANDROID = "ANDROID"
        const val ALLOWED_ANDROID_ROLE = "TECHNICIAN"
        const val ROLE_DENIED_MESSAGE =
            "Ứng dụng chỉ dành cho Kỹ thuật viên. Quản trị viên và Nhân viên kinh doanh vui lòng đăng nhập trên trang quản trị."
    }
}

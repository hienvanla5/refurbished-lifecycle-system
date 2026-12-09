package com.hienvla05.deviceinspection.data.remote

import com.hienvla05.deviceinspection.BuildConfig
import com.hienvla05.deviceinspection.data.local.DataStoreTokenStorage
import com.hienvla05.deviceinspection.data.local.DeviceEnvironment
import com.hienvla05.deviceinspection.data.local.TokenStorage
import java.io.IOException
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import java.net.UnknownServiceException
import javax.net.ssl.SSLException

class NetworkFailoverExecutor(
    private val tokenStorage: TokenStorage,
    private val apiServiceFactory: (String) -> InspectionApiService,
    private val isPhysicalDeviceProvider: () -> Boolean = { !DeviceEnvironment.isEmulator() },
    private val devLanUrlProvider: () -> String = { DataStoreTokenStorage.buildDevLanUrl() },
    private val isDebugBuildProvider: () -> Boolean = { BuildConfig.DEBUG },
    private val extraDevLanUrlsProvider: () -> List<String> = { emptyList() },
    private val serverDiscovery: ServerDiscoveryProvider = NoOpServerDiscoveryProvider,
) {
    fun isPhysicalDevice(): Boolean = isPhysicalDeviceProvider()

    fun devLanUrl(): String = devLanUrlProvider()

    fun isDebugBuild(): Boolean = isDebugBuildProvider()

    suspend fun currentBaseUrl(): String = tokenStorage.getBaseUrl()

    suspend fun recentServerUrls(): List<String> = tokenStorage.getRecentServerUrls()

    suspend fun discoverAndSaveBackendUrl(): Result<String> {
        val current = tokenStorage.getBaseUrl()
        val recent = tokenStorage.getRecentServerUrls()
        val priorityCandidates = buildList {
            devLanUrlProvider()
                .takeIf { it.isNotBlank() }
                ?.let { DataStoreTokenStorage.normalizeBaseUrl(it) }
                ?.let { add(it) }
            extraDevLanUrlsProvider().forEach { url ->
                val norm = DataStoreTokenStorage.normalizeBaseUrl(url, "")
                if (norm.isNotBlank() && norm !in this) add(norm)
            }
            recent.forEach { url ->
                val norm = DataStoreTokenStorage.normalizeBaseUrl(url, "")
                if (norm.isNotBlank() && norm !in this) add(norm)
            }
            if (current.isNotBlank() &&
                current != DataStoreTokenStorage.EMULATOR_LOOPBACK_URL &&
                current !in this
            ) {
                add(current)
            }
            if (DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL !in this) {
                add(DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL)
            }
        }

        val discovered = serverDiscovery.discoverBackendUrl(
            excludeUrls = emptySet(),
            priorityUrls = priorityCandidates,
        )
        return if (!discovered.isNullOrBlank()) {
            tokenStorage.saveBaseUrl(discovered, isCustomOverride = false)
            Result.success(tokenStorage.getBaseUrl())
        } else {
            Result.failure(
                ApiException(
                    statusCode = 0,
                    message = "Không tự tìm thấy máy chủ trong mạng Wi-Fi hiện tại. " +
                        "Hãy kiểm tra máy tính đang bật Backend cổng 8000 cùng Wi-Fi, hoặc nhập trực tiếp địa chỉ IP của máy tính.",
                    isNetworkError = true,
                ),
            )
        }
    }

    suspend fun <T> execute(
        block: suspend (InspectionApiService) -> T,
    ): Result<T> {
        val activeBaseUrl = tokenStorage.getBaseUrl()
        return executeWithBaseUrl(activeBaseUrl, block)
    }

    suspend fun <T> executeWithBaseUrl(
        baseUrl: String,
        block: suspend (InspectionApiService) -> T,
    ): Result<T> {
        val normalizedPrimary = DataStoreTokenStorage.normalizeBaseUrl(baseUrl)
        val recentUrls = tokenStorage.getRecentServerUrls()
        val candidates = resolveCandidateUrls(normalizedPrimary, recentUrls)
        val attemptedUrls = mutableListOf<String>()
        var lastIoException: IOException? = null
        var lastAttemptedUrl = normalizedPrimary

        for (candidate in candidates) {
            attemptedUrls += candidate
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

        // Nếu mọi địa chỉ đã biết đều không phản hồi trên máy thật (bản debug),
        // tự động dò tìm máy chủ Backend mới trong mạng Wi-Fi hiện tại.
        if (shouldRunRuntimeLanDiscovery(normalizedPrimary)) {
            val discoveredUrl = serverDiscovery.discoverBackendUrl(
                excludeUrls = attemptedUrls.toSet(),
                priorityUrls = emptyList(),
            )
            if (!discoveredUrl.isNullOrBlank()) {
                val normalizedDiscovered = DataStoreTokenStorage.normalizeBaseUrl(discoveredUrl)
                attemptedUrls += normalizedDiscovered
                lastAttemptedUrl = normalizedDiscovered
                try {
                    val api = apiServiceFactory(normalizedDiscovered)
                    val result = block(api)
                    tokenStorage.saveBaseUrl(normalizedDiscovered, isCustomOverride = false)
                    return Result.success(result)
                } catch (exc: ApiException) {
                    tokenStorage.saveBaseUrl(normalizedDiscovered, isCustomOverride = false)
                    return Result.failure(exc)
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
        }

        val ioErr = lastIoException
            ?: IOException("Không thể kết nối tới ${attemptedUrls.joinToString(", ")}")
        return Result.failure(
            classifyConnectionException(
                exc = ioErr,
                primaryUrl = normalizedPrimary,
                lastAttemptedUrl = lastAttemptedUrl,
                attemptedUrls = attemptedUrls,
            ),
        )
    }

    private fun shouldRunRuntimeLanDiscovery(normalizedPrimary: String): Boolean {
        if (!isDebugBuildProvider() || !isPhysicalDeviceProvider()) return false
        return DataStoreTokenStorage.isAutoManagedDevServerUrl(normalizedPrimary)
    }

    private fun resolveCandidateUrls(
        primaryUrl: String,
        recentUrls: List<String> = emptyList(),
    ): List<String> {
        val normalizedPrimary = DataStoreTokenStorage.normalizeBaseUrl(primaryUrl)
        val devLan = devLanUrlProvider().let {
            if (it.isBlank()) "" else DataStoreTokenStorage.normalizeBaseUrl(it)
        }
        val extraDevUrls = extraDevLanUrlsProvider()
            .map { DataStoreTokenStorage.normalizeBaseUrl(it, "") }
            .filter { it.isNotBlank() }
        val autoKnownUrls = buildSet {
            add(DataStoreTokenStorage.EMULATOR_LOOPBACK_URL)
            add(DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL)
            if (devLan.isNotBlank()) add(devLan)
            addAll(extraDevUrls)
        }
        val allowDebugLocalLanFailover = isDebugBuildProvider() &&
            isPhysicalDeviceProvider() &&
            DataStoreTokenStorage.isAutoManagedDevServerUrl(normalizedPrimary)

        if (normalizedPrimary !in autoKnownUrls && !allowDebugLocalLanFailover) {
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

        if (!isDebugBuildProvider()) {
            return listOf(normalizedPrimary)
        }

        return buildList {
            if (normalizedPrimary != DataStoreTokenStorage.EMULATOR_LOOPBACK_URL) {
                add(normalizedPrimary)
            }
            if (devLan.isNotBlank() && devLan !in this) {
                add(devLan)
            }
            extraDevUrls.forEach { candidate ->
                if (candidate !in this) add(candidate)
            }
            recentUrls
                .map { DataStoreTokenStorage.normalizeBaseUrl(it, "") }
                .filter {
                    it.isNotBlank() &&
                        it != DataStoreTokenStorage.EMULATOR_LOOPBACK_URL &&
                        DataStoreTokenStorage.isAutoManagedDevServerUrl(it) &&
                        it !in this
                }
                .forEach { add(it) }
            if (DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL !in this) {
                add(DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL)
            }
            if (isEmpty()) {
                add(normalizedPrimary)
            }
        }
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
                "Không kết nối được tới $triedSummary. Hãy đảm bảo máy chủ chạy '--host 0.0.0.0 --port 8000' trên PC (hoặc chạy 'make adb-reverse' nếu kết nối qua 127.0.0.1:8000)."
            exc is ConnectException ->
                "Kết nối tới $triedSummary bị từ chối. Hãy kiểm tra máy chủ đã bật '--host 0.0.0.0 --port 8000' và tường lửa chưa chặn cổng 8000."
            exc is SocketTimeoutException ->
                "Quá thời gian chờ phản hồi từ $triedSummary. Kiểm tra 2 thiết bị cùng mạng Wi-Fi và cổng 8000."
            else ->
                "Không kết nối được tới máy chủ ($triedSummary). Kiểm tra lại địa chỉ máy chủ hoặc mạng Wi-Fi."
        }
        return ApiException(statusCode = 0, message = detailMessage, isNetworkError = true)
    }
}

package com.hienvla05.deviceinspection

import com.hienvla05.deviceinspection.data.local.DataStoreTokenStorage
import com.hienvla05.deviceinspection.data.local.TokenStorage
import com.hienvla05.deviceinspection.data.remote.ApiException
import com.hienvla05.deviceinspection.data.remote.EnvelopeParser
import com.hienvla05.deviceinspection.data.remote.InspectionApiService
import com.hienvla05.deviceinspection.data.remote.RetrofitClientFactory
import com.hienvla05.deviceinspection.data.remote.dto.ApiResponse
import com.hienvla05.deviceinspection.data.remote.dto.AuthenticatedUserDto
import com.hienvla05.deviceinspection.data.remote.dto.CompleteRefurbishPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.CompleteRefurbishRequestDto
import com.hienvla05.deviceinspection.data.remote.dto.CriteriaListPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceDetailDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceImageUploadPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceListPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.HealthPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionRecordPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionSubmitRequestDto
import com.hienvla05.deviceinspection.data.remote.dto.LoginRequestDto
import com.hienvla05.deviceinspection.data.remote.dto.LoginTokenPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.SparePartListPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.StartInspectionPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.WarrantyTicketItemDto
import com.hienvla05.deviceinspection.data.remote.dto.WarrantyTicketListPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.WarrantyTicketStatusUpdateRequestDto
import com.hienvla05.deviceinspection.data.repository.AuthRepository
import com.hienvla05.deviceinspection.data.repository.SessionRestoreResult
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.test.runTest
import okhttp3.MultipartBody
import okhttp3.RequestBody
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import retrofit2.Response
import java.net.ConnectException
import java.net.SocketTimeoutException
import java.net.UnknownServiceException

private open class StubInspectionApiService : InspectionApiService {
    override suspend fun login(request: LoginRequestDto): Response<ApiResponse<LoginTokenPayloadDto>> {
        throw UnsupportedOperationException()
    }

    override suspend fun getCurrentUser(): Response<ApiResponse<AuthenticatedUserDto>> {
        throw UnsupportedOperationException()
    }

    override suspend fun checkHealth(checkDb: Boolean): Response<ApiResponse<HealthPayloadDto>> {
        throw UnsupportedOperationException()
    }

    override suspend fun listDevices(
        status: String?,
        search: String?,
        readyForInspectionQueue: Boolean,
        page: Int,
        pageSize: Int,
    ): Response<ApiResponse<DeviceListPayloadDto>> {
        throw UnsupportedOperationException()
    }

    override suspend fun getDeviceDetail(deviceId: String): Response<ApiResponse<DeviceDetailDto>> {
        throw UnsupportedOperationException()
    }

    override suspend fun startInspection(deviceId: String): Response<ApiResponse<StartInspectionPayloadDto>> {
        throw UnsupportedOperationException()
    }

    override suspend fun listCriteria(): Response<ApiResponse<CriteriaListPayloadDto>> {
        throw UnsupportedOperationException()
    }

    override suspend fun listParts(
        modelId: String?,
        category: String?,
        search: String?,
        inStockOnly: Boolean,
        page: Int,
        pageSize: Int,
    ): Response<ApiResponse<SparePartListPayloadDto>> {
        throw UnsupportedOperationException()
    }

    override suspend fun uploadDeviceImage(
        deviceId: String,
        imageType: RequestBody,
        file: MultipartBody.Part,
        confirmQueue: RequestBody,
    ): Response<ApiResponse<DeviceImageUploadPayloadDto>> {
        throw UnsupportedOperationException()
    }

    override suspend fun submitInspection(
        request: InspectionSubmitRequestDto,
    ): Response<ApiResponse<InspectionRecordPayloadDto>> {
        throw UnsupportedOperationException()
    }

    override suspend fun getInspectionDetail(
        recordId: String,
    ): Response<ApiResponse<InspectionRecordPayloadDto>> {
        throw UnsupportedOperationException()
    }

    override suspend fun completeRefurbish(
        recordId: String,
        request: CompleteRefurbishRequestDto,
    ): Response<ApiResponse<CompleteRefurbishPayloadDto>> {
        throw UnsupportedOperationException()
    }

    override suspend fun listWarrantyTickets(
        ticketStatus: String?,
        openOnly: Boolean,
        mineOrUnassigned: Boolean,
        search: String?,
        page: Int,
        pageSize: Int,
    ): Response<ApiResponse<WarrantyTicketListPayloadDto>> {
        throw UnsupportedOperationException()
    }

    override suspend fun updateWarrantyTicketStatus(
        ticketId: String,
        request: WarrantyTicketStatusUpdateRequestDto,
    ): Response<ApiResponse<WarrantyTicketItemDto>> {
        throw UnsupportedOperationException()
    }
}

private class InMemoryTokenStorage(
    initialBaseUrl: String = "http://127.0.0.1:8000/",
) : TokenStorage {
    private val tokenState = MutableStateFlow<String?>(null)
    private val userState = MutableStateFlow<AuthenticatedUserDto?>(null)
    private val baseUrlState = MutableStateFlow(initialBaseUrl)

    override val accessTokenFlow: Flow<String?> = tokenState.asStateFlow()
    override val currentUserFlow: Flow<AuthenticatedUserDto?> = userState.asStateFlow()
    override val baseUrlFlow: Flow<String> = baseUrlState.asStateFlow()

    override suspend fun getAccessToken(): String? = tokenState.value
    override suspend fun getStoredUser(): AuthenticatedUserDto? = userState.value
    override suspend fun getBaseUrl(): String = baseUrlState.value

    override suspend fun saveSession(token: String, user: AuthenticatedUserDto) {
        tokenState.value = token
        userState.value = user
    }

    override suspend fun saveBaseUrl(baseUrl: String, isCustomOverride: Boolean) {
        baseUrlState.value = DataStoreTokenStorage.normalizeBaseUrl(baseUrl)
    }

    override suspend fun clearSession() {
        tokenState.value = null
        userState.value = null
    }
}

class NetworkAuthUnitTest {

    private lateinit var server: MockWebServer
    private lateinit var tokenStorage: InMemoryTokenStorage
    private lateinit var authRepository: AuthRepository

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
        val serverUrl = server.url("/").toString()
        tokenStorage = InMemoryTokenStorage(initialBaseUrl = serverUrl)
        authRepository = AuthRepository(
            tokenStorage = tokenStorage,
            apiServiceFactory = { url ->
                RetrofitClientFactory.createApiService(
                    baseUrl = url,
                    tokenProvider = { tokenStorage.getAccessToken() },
                    onUnauthorized = { authRepository.notifyUnauthorized() },
                    enableLogging = false,
                )
            },
            isPhysicalDeviceProvider = { false },
            devLanUrlProvider = { "" },
        )
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    @Test
    fun test_rdl_01_us_005_tc_01_technician_login_and_bearer_interceptor() = runTest {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "success": true,
                      "code": 200,
                      "message": "Đăng nhập thành công",
                      "data": {
                        "access_token": "jwt.tech.token.123",
                        "token_type": "bearer",
                        "expires_in": 28800,
                        "user": {
                          "user_id": "usr-seed-tech-01",
                          "username": "technician",
                          "full_name": "Kỹ thuật viên Kiểm định",
                          "role": "TECHNICIAN",
                          "is_active": true
                        }
                      }
                    }
                    """.trimIndent(),
                ),
        )
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "success": true,
                      "code": 200,
                      "message": "Lấy thông tin tài khoản thành công",
                      "data": {
                        "user_id": "usr-seed-tech-01",
                        "username": "technician",
                        "full_name": "Kỹ thuật viên Kiểm định",
                        "role": "TECHNICIAN",
                        "is_active": true
                      }
                    }
                    """.trimIndent(),
                ),
        )

        val loginResult = authRepository.login("technician", "Tech@123")
        assertTrue(loginResult.isSuccess)
        assertEquals("TECHNICIAN", loginResult.getOrThrow().role)
        assertEquals("jwt.tech.token.123", tokenStorage.getAccessToken())

        val loginReq = server.takeRequest()
        assertEquals("/api/v1/auth/login", loginReq.path)
        assertNull(loginReq.getHeader("Authorization"))
        assertNull(loginReq.getHeader("No-Auth"))
        assertTrue(loginReq.body.readUtf8().contains("\"client_platform\":\"ANDROID\""))

        val restoreResult = authRepository.restoreAndVerifySession()
        assertTrue(restoreResult is SessionRestoreResult.Authenticated)

        val meReq = server.takeRequest()
        assertEquals("/api/v1/auth/me", meReq.path)
        assertEquals("Bearer jwt.tech.token.123", meReq.getHeader("Authorization"))
    }

    @Test
    fun test_rdl_01_us_005_tc_02_non_technician_blocked_on_android() = runTest {
        // Trường hợp 1: Backend trả HTTP 403 khi SALESPERSON đăng nhập platform ANDROID
        server.enqueue(
            MockResponse()
                .setResponseCode(403)
                .setBody(
                    """
                    {
                      "success": false,
                      "code": 403,
                      "message": "Ứng dụng Android chỉ dành riêng cho vai trò TECHNICIAN",
                      "errors": []
                    }
                    """.trimIndent(),
                ),
        )

        val rejectedByServer = authRepository.login("salesperson", "Sales@123")
        assertTrue(rejectedByServer.isFailure)
        val serverErr = rejectedByServer.exceptionOrNull() as ApiException
        assertEquals(403, serverErr.statusCode)
        assertTrue(serverErr.message.contains("Kỹ thuật viên"))
        assertTrue(!serverErr.message.contains("TECHNICIAN"))
        assertNull(tokenStorage.getAccessToken())

        // Trường hợp 2: Bảo vệ tầng Client nếu payload trả về ADMIN
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "success": true,
                      "code": 200,
                      "message": "OK",
                      "data": {
                        "access_token": "jwt.admin.leak",
                        "token_type": "bearer",
                        "expires_in": 28800,
                        "user": {
                          "user_id": "usr-seed-admin-01",
                          "username": "admin",
                          "full_name": "Admin",
                          "role": "ADMIN",
                          "is_active": true
                        }
                      }
                    }
                    """.trimIndent(),
                ),
        )

        val blockedByClient = authRepository.login("admin", "Admin@123")
        assertTrue(blockedByClient.isFailure)
        val clientErr = blockedByClient.exceptionOrNull() as ApiException
        assertEquals(403, clientErr.statusCode)
        assertTrue(clientErr.message.contains("Kỹ thuật viên"))
        assertTrue(!clientErr.message.contains("TECHNICIAN"))
        assertTrue(!clientErr.message.contains("Admin"))
        assertTrue(!clientErr.message.contains("Salesperson"))
        assertNull(tokenStorage.getAccessToken())
    }

    @Test
    fun test_and_005_envelope_health_and_401_clears_session() = runTest {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "success": true,
                      "code": 200,
                      "message": "Backend API và PostgreSQL đang hoạt động",
                      "data": {
                        "status": "ok",
                        "app_name": "Refurbished Device Lifecycle & Inspection API",
                        "environment": "development",
                        "version": "1.0.0",
                        "database": "connected"
                      }
                    }
                    """.trimIndent(),
                ),
        )

        val healthResult = authRepository.checkBackendHealth()
        assertTrue(healthResult.isSuccess)
        assertEquals("connected", healthResult.getOrThrow().database)

        // Khi gọi /auth/me bị HTTP 401 -> Interceptor tự xóa token
        tokenStorage.saveSession(
            token = "expired.token",
            user = AuthenticatedUserDto(
                userId = "u-1",
                username = "technician",
                fullName = "Tech",
                role = "TECHNICIAN",
                isActive = true,
            ),
        )
        server.enqueue(
            MockResponse()
                .setResponseCode(401)
                .setBody(
                    """
                    {
                      "success": false,
                      "code": 401,
                      "message": "Token xác thực không hợp lệ hoặc đã hết hạn",
                      "errors": []
                    }
                    """.trimIndent(),
                ),
        )

        val restore = authRepository.restoreAndVerifySession()
        assertTrue(restore is SessionRestoreResult.Rejected)
        assertNull(tokenStorage.getAccessToken())
    }

    @Test
    fun test_and_005_parse_error_fallback_message() {
        val parsed = EnvelopeParser.parseError(
            gson = RetrofitClientFactory.sharedGson,
            httpCode = 409,
            rawErrorBody = "not-json",
        )
        assertEquals(409, parsed.statusCode)
        assertTrue(parsed.message.contains("thay đổi trạng thái"))
        assertTrue(!parsed.message.contains("HTTP"))

        val unknownCode = EnvelopeParser.parseError(
            gson = RetrofitClientFactory.sharedGson,
            httpCode = 502,
            rawErrorBody = "not-json",
        )
        assertEquals(502, unknownCode.statusCode)
        assertTrue(!unknownCode.message.contains("HTTP"))
    }

    @Test
    fun test_and_005_humanize_api_message_strips_internal_codes() {
        val raw = "Thiết bị PENDING_INSPECTION cần TECHNICIAN xử lý BM-02 theo (TR-02) với suggested_part_id (HTTP 409)"
        val cleaned = EnvelopeParser.humanizeApiMessage(raw)
        assertTrue(cleaned.contains("Chờ kiểm định"))
        assertTrue(cleaned.contains("Kỹ thuật viên"))
        assertTrue(cleaned.contains("linh kiện đề xuất"))
        assertTrue(!cleaned.contains("PENDING_INSPECTION"))
        assertTrue(!cleaned.contains("TECHNICIAN"))
        assertTrue(!cleaned.contains("BM-02"))
        assertTrue(!cleaned.contains("TR-02"))
        assertTrue(!cleaned.contains("suggested_part_id"))
        assertTrue(!cleaned.contains("HTTP 409"))
    }

    @Test
    fun test_and_005_normalize_base_url_adds_scheme_and_trailing_slash() {
        assertEquals(
            "http://192.168.1.127:8000/",
            DataStoreTokenStorage.normalizeBaseUrl("192.168.1.127:8000"),
        )
        assertEquals(
            "https://api.example.com/v1/",
            DataStoreTokenStorage.normalizeBaseUrl("https://api.example.com/v1"),
        )
        assertEquals(
            "http://127.0.0.1:8000/",
            DataStoreTokenStorage.normalizeBaseUrl("   ", fallbackUrl = "http://127.0.0.1:8000/"),
        )
    }

    @Test
    fun test_and_005_physical_device_10_0_2_2_error_is_actionable() = runTest {
        val storage = InMemoryTokenStorage(initialBaseUrl = "http://10.0.2.2:8000/")
        val repo = AuthRepository(
            tokenStorage = storage,
            apiServiceFactory = {
                object : StubInspectionApiService() {
                    override suspend fun login(
                        request: LoginRequestDto,
                    ): Response<ApiResponse<LoginTokenPayloadDto>> {
                        throw SocketTimeoutException("connect timed out")
                    }

                    override suspend fun getCurrentUser(): Response<ApiResponse<AuthenticatedUserDto>> {
                        throw SocketTimeoutException("connect timed out")
                    }

                    override suspend fun checkHealth(checkDb: Boolean): Response<ApiResponse<HealthPayloadDto>> {
                        throw SocketTimeoutException("connect timed out")
                    }
                }
            },
            isPhysicalDeviceProvider = { true },
            devLanUrlProvider = { "" },
            isDebugBuildProvider = { true },
        )

        val result = repo.login("technician", "Tech@123")
        assertTrue(result.isFailure)
        val err = result.exceptionOrNull() as ApiException
        assertTrue(err.isNetworkError)
        assertTrue(err.message.contains("10.0.2.2"))
        assertTrue(err.message.contains("127.0.0.1:8000"))
    }

    @Test
    fun test_and_005_release_build_hides_debug_network_jargon() = runTest {
        val storage = InMemoryTokenStorage(initialBaseUrl = "http://192.168.1.127:8000/")
        val releaseRepo = AuthRepository(
            tokenStorage = storage,
            apiServiceFactory = {
                object : StubInspectionApiService() {
                    override suspend fun login(
                        request: LoginRequestDto,
                    ): Response<ApiResponse<LoginTokenPayloadDto>> {
                        throw ConnectException("Failed to connect to /192.168.1.127:8000")
                    }

                    override suspend fun getCurrentUser(): Response<ApiResponse<AuthenticatedUserDto>> {
                        throw UnsupportedOperationException()
                    }

                    override suspend fun checkHealth(checkDb: Boolean): Response<ApiResponse<HealthPayloadDto>> {
                        throw UnsupportedOperationException()
                    }
                }
            },
            isPhysicalDeviceProvider = { true },
            devLanUrlProvider = { "" },
            isDebugBuildProvider = { false },
        )

        val err = releaseRepo.login("technician", "Tech@123").exceptionOrNull() as ApiException
        assertTrue(err.isNetworkError)
        assertTrue(!err.message.contains("--host"))
        assertTrue(!err.message.contains("CLEARTEXT"))
        assertTrue(!err.message.contains("adb reverse"))
        assertTrue(!err.message.contains("192.168.1.127"))
    }

    @Test
    fun test_and_005_cleartext_and_connection_refused_error_classification() = runTest {
        val cleartextStorage = InMemoryTokenStorage(initialBaseUrl = "http://192.168.1.127:8000/")
        val cleartextRepo = AuthRepository(
            tokenStorage = cleartextStorage,
            apiServiceFactory = {
                object : StubInspectionApiService() {
                    override suspend fun login(
                        request: LoginRequestDto,
                    ): Response<ApiResponse<LoginTokenPayloadDto>> {
                        throw UnknownServiceException(
                            "CLEARTEXT communication to 192.168.1.127 not permitted by network security policy",
                        )
                    }

                    override suspend fun getCurrentUser(): Response<ApiResponse<AuthenticatedUserDto>> {
                        throw UnsupportedOperationException()
                    }

                    override suspend fun checkHealth(checkDb: Boolean): Response<ApiResponse<HealthPayloadDto>> {
                        throw UnsupportedOperationException()
                    }
                }
            },
            isPhysicalDeviceProvider = { true },
            devLanUrlProvider = { "" },
            isDebugBuildProvider = { true },
        )

        val cleartextErr = cleartextRepo.login("technician", "Tech@123").exceptionOrNull() as ApiException
        assertTrue(cleartextErr.isNetworkError)
        assertTrue(cleartextErr.message.contains("CLEARTEXT"))

        val refusedRepo = AuthRepository(
            tokenStorage = cleartextStorage,
            apiServiceFactory = {
                object : StubInspectionApiService() {
                    override suspend fun login(
                        request: LoginRequestDto,
                    ): Response<ApiResponse<LoginTokenPayloadDto>> {
                        throw ConnectException("Failed to connect to /192.168.1.127:8000")
                    }

                    override suspend fun getCurrentUser(): Response<ApiResponse<AuthenticatedUserDto>> {
                        throw UnsupportedOperationException()
                    }

                    override suspend fun checkHealth(checkDb: Boolean): Response<ApiResponse<HealthPayloadDto>> {
                        throw UnsupportedOperationException()
                    }
                }
            },
            isPhysicalDeviceProvider = { true },
            devLanUrlProvider = { "" },
            isDebugBuildProvider = { true },
        )

        val refusedErr = refusedRepo.login("technician", "Tech@123").exceptionOrNull() as ApiException
        assertTrue(refusedErr.isNetworkError)
        assertTrue(refusedErr.message.contains("--host 0.0.0.0"))
    }

    @Test
    fun test_and_005_physical_device_failover_switches_from_127_to_lan_ip() = runTest {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "success": true,
                      "code": 200,
                      "message": "Backend API đang hoạt động",
                      "data": {
                        "status": "ok",
                        "app_name": "Refurbished Device Lifecycle & Inspection API",
                        "environment": "development",
                        "version": "1.0.0",
                        "database": "connected"
                      }
                    }
                    """.trimIndent(),
                ),
        )

        val lanUrl = DataStoreTokenStorage.normalizeBaseUrl(server.url("/").toString())
        val failoverStorage = InMemoryTokenStorage(initialBaseUrl = DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL)
        val failoverRepo = AuthRepository(
            tokenStorage = failoverStorage,
            apiServiceFactory = { targetUrl ->
                if (targetUrl == DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL) {
                    object : StubInspectionApiService() {
                        override suspend fun login(
                            request: LoginRequestDto,
                        ): Response<ApiResponse<LoginTokenPayloadDto>> {
                            throw ConnectException("Failed to connect to /127.0.0.1:8000")
                        }

                        override suspend fun getCurrentUser(): Response<ApiResponse<AuthenticatedUserDto>> {
                            throw ConnectException("Failed to connect to /127.0.0.1:8000")
                        }

                        override suspend fun checkHealth(checkDb: Boolean): Response<ApiResponse<HealthPayloadDto>> {
                            throw ConnectException("Failed to connect to /127.0.0.1:8000")
                        }
                    }
                } else {
                    RetrofitClientFactory.createApiService(
                        baseUrl = targetUrl,
                        tokenProvider = { failoverStorage.getAccessToken() },
                        enableLogging = false,
                    )
                }
            },
            isPhysicalDeviceProvider = { true },
            devLanUrlProvider = { lanUrl },
        )

        val healthResult = failoverRepo.checkBackendHealth()
        assertTrue(healthResult.isSuccess)
        assertEquals("connected", healthResult.getOrThrow().database)
        assertEquals(lanUrl, failoverStorage.getBaseUrl())
    }

    @Test
    fun test_and_005_restore_session_failover_switches_from_127_to_lan_ip() = runTest {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "success": true,
                      "code": 200,
                      "message": "OK",
                      "data": {
                        "user_id": "usr-seed-tech-01",
                        "username": "technician",
                        "full_name": "Kỹ thuật viên Kiểm định",
                        "role": "TECHNICIAN",
                        "is_active": true
                      }
                    }
                    """.trimIndent(),
                ),
        )

        val lanUrl = DataStoreTokenStorage.normalizeBaseUrl(server.url("/").toString())
        val failoverStorage = InMemoryTokenStorage(initialBaseUrl = DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL)
        failoverStorage.saveSession(
            token = "valid.tech.token",
            user = AuthenticatedUserDto(
                userId = "usr-seed-tech-01",
                username = "technician",
                fullName = "Kỹ thuật viên Kiểm định",
                role = "TECHNICIAN",
                isActive = true,
            ),
        )

        val failoverRepo = AuthRepository(
            tokenStorage = failoverStorage,
            apiServiceFactory = { targetUrl ->
                if (targetUrl == DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL) {
                    object : StubInspectionApiService() {
                        override suspend fun login(
                            request: LoginRequestDto,
                        ): Response<ApiResponse<LoginTokenPayloadDto>> {
                            throw ConnectException("Failed to connect to /127.0.0.1:8000")
                        }

                        override suspend fun getCurrentUser(): Response<ApiResponse<AuthenticatedUserDto>> {
                            throw ConnectException("Failed to connect to /127.0.0.1:8000")
                        }

                        override suspend fun checkHealth(checkDb: Boolean): Response<ApiResponse<HealthPayloadDto>> {
                            throw ConnectException("Failed to connect to /127.0.0.1:8000")
                        }
                    }
                } else {
                    RetrofitClientFactory.createApiService(
                        baseUrl = targetUrl,
                        tokenProvider = { failoverStorage.getAccessToken() },
                        enableLogging = false,
                    )
                }
            },
            isPhysicalDeviceProvider = { true },
            devLanUrlProvider = { lanUrl },
            isDebugBuildProvider = { true },
        )

        val restoreResult = failoverRepo.restoreAndVerifySession()
        assertTrue(restoreResult is SessionRestoreResult.Authenticated)
        assertEquals(lanUrl, failoverStorage.getBaseUrl())
    }

    @Test
    fun test_and_005_debug_emulator_failover_from_10_0_2_2_to_127_0_0_1() = runTest {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "success": true,
                      "code": 200,
                      "message": "OK",
                      "data": {
                        "status": "ok",
                        "app_name": "RefurbCheck",
                        "environment": "development",
                        "version": "1.0.0",
                        "database": "connected"
                      }
                    }
                    """.trimIndent(),
                ),
        )

        val storage = InMemoryTokenStorage(initialBaseUrl = DataStoreTokenStorage.EMULATOR_LOOPBACK_URL)
        val emulatorRepo = AuthRepository(
            tokenStorage = storage,
            apiServiceFactory = { targetUrl ->
                if (targetUrl == DataStoreTokenStorage.EMULATOR_LOOPBACK_URL) {
                    object : StubInspectionApiService() {
                        override suspend fun login(
                            request: LoginRequestDto,
                        ): Response<ApiResponse<LoginTokenPayloadDto>> {
                            throw SocketTimeoutException("connect timed out")
                        }

                        override suspend fun getCurrentUser(): Response<ApiResponse<AuthenticatedUserDto>> {
                            throw SocketTimeoutException("connect timed out")
                        }

                        override suspend fun checkHealth(checkDb: Boolean): Response<ApiResponse<HealthPayloadDto>> {
                            throw SocketTimeoutException("connect timed out")
                        }
                    }
                } else {
                    RetrofitClientFactory.createApiService(
                        baseUrl = server.url("/").toString(),
                        tokenProvider = { storage.getAccessToken() },
                        enableLogging = false,
                    )
                }
            },
            isPhysicalDeviceProvider = { false },
            devLanUrlProvider = { "" },
            isDebugBuildProvider = { true },
        )

        val health = emulatorRepo.checkBackendHealth()
        assertTrue(health.isSuccess)
        assertEquals(DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL, storage.getBaseUrl())
    }

    @Test
    fun test_stale_saved_lan_ip_fails_over_to_current_dev_lan_and_heals_storage() = runTest {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "success": true,
                      "code": 200,
                      "message": "Đăng nhập thành công",
                      "data": {
                        "access_token": "jwt.tech.healed",
                        "token_type": "bearer",
                        "expires_in": 28800,
                        "user": {
                          "user_id": "usr-seed-tech-01",
                          "username": "technician",
                          "full_name": "Kỹ thuật viên Kiểm định",
                          "role": "TECHNICIAN",
                          "is_active": true
                        }
                      }
                    }
                    """.trimIndent(),
                ),
        )

        val staleLanUrl = "http://192.168.1.8:8000/"
        val freshLanUrl = "http://192.168.1.127:8000/"
        val attemptedUrls = mutableListOf<String>()
        val storage = InMemoryTokenStorage(initialBaseUrl = staleLanUrl)
        val repo = AuthRepository(
            tokenStorage = storage,
            apiServiceFactory = { targetUrl ->
                attemptedUrls += targetUrl
                if (targetUrl == staleLanUrl) {
                    object : StubInspectionApiService() {
                        override suspend fun login(
                            request: LoginRequestDto,
                        ): Response<ApiResponse<LoginTokenPayloadDto>> {
                            throw ConnectException("Failed to connect to /192.168.1.8:8000")
                        }
                    }
                } else {
                    RetrofitClientFactory.createApiService(
                        baseUrl = server.url("/").toString(),
                        tokenProvider = { storage.getAccessToken() },
                        enableLogging = false,
                    )
                }
            },
            isPhysicalDeviceProvider = { true },
            devLanUrlProvider = { freshLanUrl },
            isDebugBuildProvider = { true },
        )

        val loginResult = repo.login("technician", "Tech@123")
        assertTrue(loginResult.isSuccess)
        assertEquals(listOf(staleLanUrl, freshLanUrl), attemptedUrls)
        assertEquals(freshLanUrl, storage.getBaseUrl())
        assertEquals("jwt.tech.healed", storage.getAccessToken())
    }

    @Test
    fun test_non_local_custom_url_does_not_fail_over_to_dev_lan() = runTest {
        val customUrl = "https://api.example.com/"
        val attemptedUrls = mutableListOf<String>()
        val storage = InMemoryTokenStorage(initialBaseUrl = customUrl)
        val repo = AuthRepository(
            tokenStorage = storage,
            apiServiceFactory = { targetUrl ->
                attemptedUrls += targetUrl
                object : StubInspectionApiService() {
                    override suspend fun login(
                        request: LoginRequestDto,
                    ): Response<ApiResponse<LoginTokenPayloadDto>> {
                        throw ConnectException("Failed to connect to api.example.com")
                    }
                }
            },
            isPhysicalDeviceProvider = { true },
            devLanUrlProvider = { "http://192.168.1.127:8000/" },
            isDebugBuildProvider = { true },
        )

        val loginResult = repo.login("technician", "Tech@123")
        assertTrue(loginResult.isFailure)
        assertEquals(listOf(customUrl), attemptedUrls)
        assertEquals(customUrl, storage.getBaseUrl())
    }

    @Test
    fun test_resolve_effective_base_url_upgrades_stale_auto_lan_and_checks_private_ips() {
        // Khi IP LAN cũ bị lưu tự động (hoặc từ phiên bản trước) và bản build mới phát hiện IP mới -> tự nâng cấp ngay
        assertEquals(
            "http://192.168.1.127:8000/",
            DataStoreTokenStorage.resolveEffectiveBaseUrl(
                savedUrl = "http://192.168.1.8:8000/",
                isUserCustomUrl = false,
                isPhysicalDevice = true,
                isDebugBuild = true,
                currentAutoLanUrl = "http://192.168.1.127:8000/",
                fallbackUrl = "http://192.168.1.127:8000/",
            ),
        )
        // Khi người dùng nhập tay một IP tùy chỉnh (isUserCustomUrl = true) -> tôn trọng địa chỉ đã lưu
        assertEquals(
            "http://192.168.1.200:8000/",
            DataStoreTokenStorage.resolveEffectiveBaseUrl(
                savedUrl = "http://192.168.1.200:8000/",
                isUserCustomUrl = true,
                isPhysicalDevice = true,
                isDebugBuild = true,
                currentAutoLanUrl = "http://192.168.1.127:8000/",
                fallbackUrl = "http://192.168.1.127:8000/",
            ),
        )
        // Kiểm tra bộ lọc URL dev nội bộ (RFC1918 + loopback, chỉ HTTP)
        assertTrue(DataStoreTokenStorage.isLocalDevServerUrl("http://192.168.1.8:8000/"))
        assertTrue(DataStoreTokenStorage.isLocalDevServerUrl("http://10.0.5.12:8000/"))
        assertTrue(DataStoreTokenStorage.isLocalDevServerUrl("http://172.16.0.9:8000/"))
        assertTrue(DataStoreTokenStorage.isLocalDevServerUrl("http://127.0.0.1:8000/"))
        assertTrue(!DataStoreTokenStorage.isLocalDevServerUrl("http://172.32.0.1:8000/"))
        assertTrue(!DataStoreTokenStorage.isLocalDevServerUrl("https://192.168.1.8:8000/"))
        assertTrue(!DataStoreTokenStorage.isLocalDevServerUrl("https://api.example.com/"))
    }
}

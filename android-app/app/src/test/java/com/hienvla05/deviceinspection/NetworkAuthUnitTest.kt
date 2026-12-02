package com.hienvla05.deviceinspection

import com.hienvla05.deviceinspection.data.local.DataStoreTokenStorage
import com.hienvla05.deviceinspection.data.local.TokenStorage
import com.hienvla05.deviceinspection.data.remote.ApiException
import com.hienvla05.deviceinspection.data.remote.EnvelopeParser
import com.hienvla05.deviceinspection.data.remote.InspectionApiService
import com.hienvla05.deviceinspection.data.remote.RetrofitClientFactory
import com.hienvla05.deviceinspection.data.remote.dto.ApiResponse
import com.hienvla05.deviceinspection.data.remote.dto.AuthenticatedUserDto
import com.hienvla05.deviceinspection.data.remote.dto.HealthPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.LoginRequestDto
import com.hienvla05.deviceinspection.data.remote.dto.LoginTokenPayloadDto
import com.hienvla05.deviceinspection.data.repository.AuthRepository
import com.hienvla05.deviceinspection.data.repository.SessionRestoreResult
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.test.runTest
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

    override suspend fun saveBaseUrl(baseUrl: String) {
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
        assertTrue(parsed.message.contains("Xung đột"))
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
                object : InspectionApiService {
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
        )

        val result = repo.login("technician", "Tech@123")
        assertTrue(result.isFailure)
        val err = result.exceptionOrNull() as ApiException
        assertTrue(err.isNetworkError)
        assertTrue(err.message.contains("10.0.2.2"))
        assertTrue(err.message.contains("127.0.0.1:8000"))
    }

    @Test
    fun test_and_005_cleartext_and_connection_refused_error_classification() = runTest {
        val cleartextStorage = InMemoryTokenStorage(initialBaseUrl = "http://192.168.1.127:8000/")
        val cleartextRepo = AuthRepository(
            tokenStorage = cleartextStorage,
            apiServiceFactory = {
                object : InspectionApiService {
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
        )

        val cleartextErr = cleartextRepo.login("technician", "Tech@123").exceptionOrNull() as ApiException
        assertTrue(cleartextErr.isNetworkError)
        assertTrue(cleartextErr.message.contains("CLEARTEXT"))

        val refusedRepo = AuthRepository(
            tokenStorage = cleartextStorage,
            apiServiceFactory = {
                object : InspectionApiService {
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
                    object : InspectionApiService {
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
}

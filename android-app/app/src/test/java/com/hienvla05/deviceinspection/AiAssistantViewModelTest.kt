package com.hienvla05.deviceinspection

import com.google.gson.JsonParser
import com.hienvla05.deviceinspection.data.local.TokenStorage
import com.hienvla05.deviceinspection.data.local.db.InMemoryInspectionDraftStore
import com.hienvla05.deviceinspection.data.remote.RetrofitClientFactory
import com.hienvla05.deviceinspection.data.remote.dto.AiSuggestedPartDto
import com.hienvla05.deviceinspection.data.remote.dto.AuthenticatedUserDto
import com.hienvla05.deviceinspection.data.repository.AiAssistantRepository
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.data.repository.InMemoryInspectionCatalogCache
import com.hienvla05.deviceinspection.data.repository.InspectionRepository
import com.hienvla05.deviceinspection.domain.scoring.InspectionResultStatus
import com.hienvla05.deviceinspection.domain.scoring.OverallGrade
import com.hienvla05.deviceinspection.ui.ai.AiAssistantViewModel
import com.hienvla05.deviceinspection.ui.ai.AiChatEntry
import com.hienvla05.deviceinspection.ui.checklist.InspectionChecklistViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.RecordedRequest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.io.File
import java.math.BigDecimal
import java.util.concurrent.CopyOnWriteArrayList
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

@OptIn(ExperimentalCoroutinesApi::class)
class AiAssistantViewModelTest {

    private lateinit var server: MockWebServer
    private val mainDispatcher = UnconfinedTestDispatcher()
    private val capturedBodies = CopyOnWriteArrayList<Pair<String, String>>()
    private val capturedAuthHeaders = CopyOnWriteArrayList<String>()

    @Before
    fun setUp() {
        Dispatchers.setMain(mainDispatcher)
        capturedBodies.clear()
        capturedAuthHeaders.clear()
        server = MockWebServer()
        server.start()
    }

    @After
    fun tearDown() {
        server.shutdown()
        Dispatchers.resetMain()
    }

    private suspend fun awaitCondition(timeoutMs: Long = 4_000L, predicate: suspend () -> Boolean) {
        val deadline = System.currentTimeMillis() + timeoutMs
        while (System.currentTimeMillis() < deadline) {
            if (predicate()) return
            Thread.sleep(10L)
        }
        assertTrue("Condition timed out after ${timeoutMs}ms", predicate())
    }

    private fun resolveSpecFile(relativePath: String): File {
        val candidates = listOf(
            File(relativePath),
            File("..", relativePath),
            File("../..", relativePath),
            File("../../..", relativePath),
        )
        return candidates.firstOrNull { it.isFile }
            ?: error("Không tìm thấy '$relativePath'")
    }

    private fun criteriaEnvelopeJson(): String {
        val raw = resolveSpecFile("docs/specs/05-checklist-bm02.json").readText(Charsets.UTF_8)
        val root = JsonParser.parseString(raw).asJsonObject
        val criteriaArray = root.getAsJsonArray("criteria")
        return """
        {
          "success": true,
          "code": 200,
          "message": "OK",
          "data": {
            "form_code": "BM-02",
            "total": ${criteriaArray.size()},
            "items": $criteriaArray
          }
        }
        """.trimIndent()
    }

    private fun deviceDetailEnvelopeJson(): String = """
        {
          "success": true,
          "code": 200,
          "message": "OK",
          "data": {
            "device_id": "dev-ip14p-01",
            "receipt_code": "REC-20261209-0001",
            "model_id": "mdl-apple-ip14pro-256",
            "imei_1": "353912345678901",
            "status": "INSPECTING",
            "has_required_images": true,
            "ready_for_inspection_queue": false,
            "total_images": 4,
            "created_at": "2026-12-09T08:00:00Z",
            "updated_at": "2026-12-09T08:10:00Z",
            "device_model": {
              "model_id": "mdl-apple-ip14pro-256",
              "device_type": "SMARTPHONE",
              "brand": "Apple",
              "model_name": "iPhone 14 Pro",
              "storage_capacity": "256GB",
              "base_market_price": "15000000.00"
            },
            "images": []
          }
        }
    """.trimIndent()

    private fun emptyPartsEnvelopeJson(): String = """
        {
          "success": true,
          "code": 200,
          "message": "OK",
          "data": {
            "items": [],
            "total": 0,
            "page": 1,
            "page_size": 100,
            "total_pages": 1
          }
        }
    """.trimIndent()

    private fun aiSuccessResponseJson(): String = """
        {
          "success": true,
          "code": 200,
          "message": "Chẩn đoán kỹ thuật thành công",
          "data": {
            "device": {
              "device_id": "dev-ip14p-01",
              "receipt_code": "REC-20261209-0001",
              "model_id": "mdl-apple-ip14pro-256",
              "full_model_name": "Apple iPhone 14 Pro 256GB",
              "failed_criteria_ids": ["CK01", "CK08"]
            },
            "diagnosis_text": "1. Đo dòng chờ khi kẹp nguồn bằng máy cấp dòng.\n2. Kiểm tra áp đường VBAT và nội trở cell pin.\n3. Đề xuất thay mã BAT-IP14P-01 nếu pin chai dưới 80%.",
            "suggested_parts": [
              {
                "part_id": "part-bat-ip14p-01",
                "part_code": "BAT-IP14P-01",
                "part_name": "Pin iPhone 14 Pro chính hãng (3200mAh)",
                "category": "PIN",
                "unit_price": "650000.00",
                "stock_quantity": 7,
                "min_stock_threshold": 5,
                "is_low_stock": false,
                "is_out_of_stock": false,
                "out_of_stock_warning": false,
                "stock_warning_message": null,
                "technical_note": "Sang cổ cáp BMS để giữ hiển thị phần trăm pin."
              },
              {
                "part_id": "part-ic-u2-01",
                "part_code": "IC-U2-1614A1",
                "part_name": "IC Sạc Hydra 1614A1 iPhone 14 Pro",
                "category": "IC_BO_MACH",
                "unit_price": "450000.00",
                "stock_quantity": 0,
                "min_stock_threshold": 3,
                "is_low_stock": true,
                "is_out_of_stock": true,
                "out_of_stock_warning": true,
                "stock_warning_message": "Hết hàng (tồn kho = 0) — cần báo quản lý nhập bổ sung",
                "technical_note": "Đo tổng trở chân USB trước khi khò IC."
              }
            ],
            "is_fallback": false,
            "fallback_message": null,
            "fallback_reason": null,
            "has_out_of_stock_parts": true,
            "out_of_stock_part_codes": ["IC-U2-1614A1"],
            "provider": "openai",
            "model": "deepseek-v4.1-flash-1017",
            "tool_calls_count": 1,
            "latency_ms": 2840.5,
            "prompt_word_count": 128,
            "response_word_count": 32,
            "unverified_codes_stripped": [],
            "focus_criteria_id": "CK08"
          }
        }
    """.trimIndent()

    private fun aiFallbackResponseJson(): String = """
        {
          "success": true,
          "code": 200,
          "message": "Dịch vụ suy luận AI tạm thời gián đoạn, hiển thị danh sách linh kiện tương thích từ kho",
          "data": {
            "device": {
              "device_id": "dev-ip14p-01",
              "receipt_code": "REC-20261209-0001",
              "model_id": "mdl-apple-ip14pro-256",
              "full_model_name": "Apple iPhone 14 Pro 256GB",
              "failed_criteria_ids": ["CK25"]
            },
            "diagnosis_text": "Dịch vụ suy luận AI tạm thời gián đoạn, hiển thị danh sách linh kiện tương thích từ kho\n- IC-PMIC-PM8550-01: IC Nguồn Qualcomm PM8550 (620,000đ, HẾT HÀNG (tồn kho = 0) — báo quản lý nhập bổ sung)",
            "suggested_parts": [
              {
                "part_id": "part-ic-pm8550-01",
                "part_code": "IC-PMIC-PM8550-01",
                "part_name": "IC Nguồn Qualcomm PM8550",
                "category": "IC_BO_MACH",
                "unit_price": "620000.00",
                "stock_quantity": 0,
                "min_stock_threshold": 4,
                "is_low_stock": true,
                "is_out_of_stock": true,
                "out_of_stock_warning": true,
                "stock_warning_message": "Hết hàng (tồn kho = 0) — cần báo quản lý nhập bổ sung",
                "technical_note": "Thay khi máy sập nguồn nóng IC hoặc ăn dòng chờ."
              }
            ],
            "is_fallback": true,
            "fallback_message": "Dịch vụ suy luận AI tạm thời gián đoạn, hiển thị danh sách linh kiện tương thích từ kho",
            "fallback_reason": "timeout_fallback",
            "has_out_of_stock_parts": true,
            "out_of_stock_part_codes": ["IC-PMIC-PM8550-01"],
            "provider": "fallback_db",
            "model": "postgresql-part-compatibilities",
            "tool_calls_count": 1,
            "latency_ms": 5012.3,
            "prompt_word_count": 124,
            "response_word_count": 38,
            "unverified_codes_stripped": [],
            "focus_criteria_id": "CK25"
          }
        }
    """.trimIndent()

    private fun createStorage(): AiFakeTokenStorage = AiFakeTokenStorage(
        initialBaseUrl = server.url("/").toString(),
        initialToken = "jwt-tech-ai-token",
    )

    private fun createRepos(
        storage: AiFakeTokenStorage,
    ): Triple<DeviceRepository, InspectionRepository, AiAssistantRepository> {
        val factory = { baseUrl: String ->
            RetrofitClientFactory.createApiService(
                baseUrl = baseUrl,
                tokenProvider = { storage.getAccessToken() },
                onUnauthorized = {},
                enableLogging = false,
            )
        }
        val deviceRepo = DeviceRepository(
            tokenStorage = storage,
            apiServiceFactory = factory,
            isPhysicalDeviceProvider = { false },
            devLanUrlProvider = { "" },
            isDebugBuildProvider = { false },
        )
        val inspectionRepo = InspectionRepository(
            tokenStorage = storage,
            apiServiceFactory = factory,
            catalogCache = InMemoryInspectionCatalogCache(),
            isPhysicalDeviceProvider = { false },
            devLanUrlProvider = { "" },
            isDebugBuildProvider = { false },
        )
        val aiRepo = AiAssistantRepository(
            tokenStorage = storage,
            apiServiceFactory = factory,
            isPhysicalDeviceProvider = { false },
            devLanUrlProvider = { "" },
            isDebugBuildProvider = { false },
        )
        return Triple(deviceRepo, inspectionRepo, aiRepo)
    }

    @Test
    fun rdl_04_us_004_tc_01_diagnoseSendsContextAndOneTapAttachUpdatesChecklistAndLiveScore() = runBlocking {
        val criteriaBody = criteriaEnvelopeJson()
        val deviceBody = deviceDetailEnvelopeJson()
        val partsBody = emptyPartsEnvelopeJson()
        val aiBody = aiSuccessResponseJson()

        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                val path = request.path.orEmpty()
                val body = request.body.clone().readUtf8()
                capturedBodies += ("${request.method} $path" to body)
                request.getHeader("Authorization")?.let { capturedAuthHeaders += it }
                return when {
                    path == "/api/v1/devices/dev-ip14p-01" -> MockResponse().setResponseCode(200).setBody(deviceBody)
                    path.startsWith("/api/v1/criteria") -> MockResponse().setResponseCode(200).setBody(criteriaBody)
                    path.startsWith("/api/v1/parts") -> MockResponse().setResponseCode(200).setBody(partsBody)
                    path == "/api/v1/ai/diagnose" && request.method == "POST" ->
                        MockResponse().setResponseCode(200).setBody(aiBody)
                    else -> MockResponse().setResponseCode(404)
                }
            }
        }

        val storage = createStorage()
        val (deviceRepo, inspectionRepo, aiRepo) = createRepos(storage)
        val draftStore = InMemoryInspectionDraftStore()
        val checklistVm = InspectionChecklistViewModel(
            deviceId = "dev-ip14p-01",
            deviceRepository = deviceRepo,
            inspectionRepository = inspectionRepo,
            draftStore = draftStore,
        )
        awaitCondition { checklistVm.uiState.value.items.size == 25 }

        // Kỹ thuật viên chấm CK01 (-4đ) và CK08 (FAIL_REPLACE -8đ)
        checklistVm.selectResultStatus("CK01", InspectionResultStatus.DEGRADED)
        checklistVm.updateDeductedPoints("CK01", 4)
        checklistVm.selectResultStatus("CK08", InspectionResultStatus.FAIL_REPLACE)
        checklistVm.updateNote("CK08", "Pin chai 76%, nóng khi sạc")

        // Mở Trợ lý AI tập trung vào CK08 và gửi triệu chứng
        val aiVm = AiAssistantViewModel(
            deviceId = "dev-ip14p-01",
            aiAssistantRepository = aiRepo,
            initialFocusCriteriaId = "CK08",
        )
        aiVm.onInputTextChange("Pin sụt nhanh, nóng khu vực sạc khi cắm dòng 2A")
        assertTrue(aiVm.uiState.value.canSend)
        aiVm.sendCurrentInput(checklistVm.uiState.value.items)

        awaitCondition {
            !aiVm.uiState.value.isSending &&
                aiVm.uiState.value.messages.any { it is AiChatEntry.AssistantReply }
        }

        // Xác nhận request POST /api/v1/ai/diagnose mang JWT Bearer + ngữ cảnh lỗi chính xác
        assertTrue(capturedAuthHeaders.any { it == "Bearer jwt-tech-ai-token" })
        val aiReqBody = capturedBodies.first { it.first == "POST /api/v1/ai/diagnose" }.second
        val reqJson = JsonParser.parseString(aiReqBody).asJsonObject
        assertEquals("dev-ip14p-01", reqJson.get("device_id").asString)
        assertEquals("CK08", reqJson.get("focus_criteria_id").asString)
        assertEquals("PIN", reqJson.get("preferred_category").asString)
        val failedArr = reqJson.getAsJsonArray("failed_criteria")
        assertEquals(2, failedArr.size())

        // Xác nhận phản hồi có hướng dẫn và 2 thẻ linh kiện kho
        val reply = aiVm.uiState.value.messages.filterIsInstance<AiChatEntry.AssistantReply>().first()
        assertFalse(reply.isFallback)
        assertNull(reply.fallbackBannerMessage)
        assertTrue(reply.diagnosisText.contains("BAT-IP14P-01"))
        assertEquals(2, reply.suggestedParts.size)
        assertTrue(reply.hasOutOfStockParts)

        // RDL-04-US-004-TC-01: Bấm 1 chạm gắn thẻ Pin gợi ý vào hạng mục CK08 trên Checklist
        val batteryPart = reply.suggestedParts.first { it.partId == "part-bat-ip14p-01" }
        val targetId = AiAssistantViewModel.resolveAutoTargetCriteriaId(
            part = batteryPart,
            focusCriteriaId = aiVm.uiState.value.focusCriteriaId,
            checklistItems = checklistVm.uiState.value.items,
        )
        assertEquals("CK08", targetId)

        checklistVm.applyAiSuggestedPart(criteriaId = targetId!!, aiPart = batteryPart)

        val ck08 = checklistVm.uiState.value.items.first { it.criterion.criteriaId == "CK08" }
        assertEquals(InspectionResultStatus.FAIL_REPLACE, ck08.resultStatus)
        assertEquals("part-bat-ip14p-01", ck08.suggestedPart?.partId)
        assertEquals("BAT-IP14P-01", ck08.suggestedPart?.partCode)

        // Điểm & giá thu mua live (BR-03) cập nhật ngay lập tức: Score=88, Grade=B, Price=12.550.000
        val live = checklistVm.uiState.value.liveScoring
        assertNotNull(live)
        assertEquals(88, live!!.overallScore)
        assertEquals(OverallGrade.B, live.overallGrade)
        assertEquals(BigDecimal("650000.00"), live.totalReplacementCost)
        assertEquals(BigDecimal("12550000.00"), live.suggestedPrice)
        assertEquals("CK08", checklistVm.uiState.value.scrollToCriteriaId)

        val snackbar = checklistVm.uiState.value.snackbarMessage.orEmpty()
        assertTrue(snackbar.contains("BAT-IP14P-01"))
        assertFalse(snackbar.contains("CK08"))
        assertFalse(snackbar.contains("suggested_part_id"))

        // Tự động lưu nháp offline kèm suggestedPartId mới gắn
        awaitCondition {
            draftStore.getDraft("dev-ip14p-01")
                ?.details
                ?.firstOrNull { it.criteriaId == "CK08" }
                ?.suggestedPartId == "part-bat-ip14p-01"
        }
    }

    @Test
    fun rdl_04_us_004_tc_02_fallbackResponseDisplaysBannerAndRealPartsWithoutDuplicateText() = runBlocking {
        val criteriaBody = criteriaEnvelopeJson()
        val deviceBody = deviceDetailEnvelopeJson()
        val partsBody = emptyPartsEnvelopeJson()
        val fallbackBody = aiFallbackResponseJson()

        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                val path = request.path.orEmpty()
                return when {
                    path == "/api/v1/devices/dev-ip14p-01" -> MockResponse().setResponseCode(200).setBody(deviceBody)
                    path.startsWith("/api/v1/criteria") -> MockResponse().setResponseCode(200).setBody(criteriaBody)
                    path.startsWith("/api/v1/parts") -> MockResponse().setResponseCode(200).setBody(partsBody)
                    path == "/api/v1/ai/diagnose" && request.method == "POST" ->
                        MockResponse().setResponseCode(200).setBody(fallbackBody)
                    else -> MockResponse().setResponseCode(404)
                }
            }
        }

        val storage = createStorage()
        val (deviceRepo, inspectionRepo, aiRepo) = createRepos(storage)
        val checklistVm = InspectionChecklistViewModel(
            deviceId = "dev-ip14p-01",
            deviceRepository = deviceRepo,
            inspectionRepository = inspectionRepo,
        )
        awaitCondition { checklistVm.uiState.value.items.size == 25 }

        val aiVm = AiAssistantViewModel(
            deviceId = "dev-ip14p-01",
            aiAssistantRepository = aiRepo,
            initialFocusCriteriaId = "CK25",
        )
        aiVm.sendQuickPrompt("Máy ăn dòng chờ 0.12A, sập nguồn nóng IC nguồn", checklistVm.uiState.value.items)

        awaitCondition {
            !aiVm.uiState.value.isSending &&
                aiVm.uiState.value.messages.any { it is AiChatEntry.AssistantReply }
        }

        val reply = aiVm.uiState.value.messages.filterIsInstance<AiChatEntry.AssistantReply>().first()
        assertTrue(reply.isFallback)
        assertEquals(AiAssistantViewModel.DEFAULT_FALLBACK_BANNER, reply.fallbackBannerMessage)
        // Không lặp lại câu banner hay danh sách linh kiện ở diagnosisText khi đã hiển thị trên Banner + Thẻ
        assertEquals("", reply.diagnosisText)
        assertEquals(1, reply.suggestedParts.size)
        val pmicPart = reply.suggestedParts.first()
        assertEquals("IC-PMIC-PM8550-01", pmicPart.partCode)
        assertTrue(pmicPart.isEffectivelyOutOfStock)

        // Gắn linh kiện hết hàng vẫn hoạt động và hiện cảnh báo tiếng Việt rõ ràng
        checklistVm.applyAiSuggestedPart("CK25", pmicPart)
        val ck25 = checklistVm.uiState.value.items.first { it.criterion.criteriaId == "CK25" }
        assertEquals("part-ic-pm8550-01", ck25.suggestedPart?.partId)
        val snackbar = checklistVm.uiState.value.snackbarMessage.orEmpty()
        assertTrue(snackbar.contains("hết hàng trong kho"))
        assertFalse(snackbar.contains("CK25"))
        assertFalse(snackbar.contains("OUT_OF_STOCK"))
        assertFalse(snackbar.contains("stock_quantity"))
    }

    @Test
    fun and_015_antiDoubleTapValidationAndErrorRetryAndDisplaySanitization() = runBlocking {
        val diagnoseCalls = AtomicInteger(0)
        val aiBody = aiSuccessResponseJson()

        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                if (request.path == "/api/v1/ai/diagnose") {
                    val callNum = diagnoseCalls.incrementAndGet()
                    return if (callNum == 1) {
                        MockResponse()
                            .setResponseCode(503)
                            .setBodyDelay(250, TimeUnit.MILLISECONDS)
                            .setBody("""{"success":false,"code":503,"message":"Dịch vụ tạm gián đoạn (HTTP 503)"}""")
                    } else {
                        MockResponse().setResponseCode(200).setBody(aiBody)
                    }
                }
                return MockResponse().setResponseCode(404)
            }
        }

        val storage = createStorage()
        val (_, _, aiRepo) = createRepos(storage)
        val aiVm = AiAssistantViewModel(
            deviceId = "dev-ip14p-01",
            aiAssistantRepository = aiRepo,
        )

        // Chặn nhập quá ngắn (< 3 ký tự)
        aiVm.onInputTextChange("IC")
        assertFalse(aiVm.uiState.value.canSend)
        assertTrue(aiVm.uiState.value.showMinLengthHint)
        aiVm.sendCurrentInput(emptyList())
        assertEquals(0, diagnoseCalls.get())
        assertNotNull(aiVm.uiState.value.snackbarMessage)

        // Chống bấm đúp khi đang gửi request
        aiVm.onInputTextChange("Máy mất nguồn, nóng khu vực IC sạc")
        assertTrue(aiVm.uiState.value.canSend)
        aiVm.sendCurrentInput(emptyList())
        aiVm.sendQuickPrompt("Gửi đúp trong lúc đang xử lý", emptyList())

        awaitCondition {
            !aiVm.uiState.value.isSending &&
                aiVm.uiState.value.messages.any { it is AiChatEntry.ErrorNotice }
        }
        assertEquals(1, diagnoseCalls.get())

        val errorEntry = aiVm.uiState.value.messages.filterIsInstance<AiChatEntry.ErrorNotice>().first()
        assertFalse(errorEntry.message.contains("HTTP 503"))

        // Thử lại từ thẻ lỗi -> lần 2 thành công
        aiVm.retryErrorEntry(errorEntry, emptyList())
        awaitCondition {
            !aiVm.uiState.value.isSending &&
                aiVm.uiState.value.messages.any { it is AiChatEntry.AssistantReply }
        }
        assertEquals(2, diagnoseCalls.get())
        assertTrue(aiVm.uiState.value.messages.none { it is AiChatEntry.ErrorNotice })

        // Kiểm tra hàm lọc mã nội bộ bảo toàn mã linh kiện & xuống dòng
        val sanitized = AiAssistantViewModel.sanitizeAssistantDisplayText(
            "Hạng mục CK08 ở trạng thái FAIL_REPLACE (BM-02, BR-03)\nThay mã IC-PMIC-PM8550-01 dù stock_quantity = 0 (OUT_OF_STOCK, HTTP 503).",
        )
        assertTrue(sanitized.contains("IC-PMIC-PM8550-01"))
        assertTrue(sanitized.contains("\n"))
        assertFalse(sanitized.contains("CK08"))
        assertFalse(sanitized.contains("FAIL_REPLACE"))
        assertFalse(sanitized.contains("OUT_OF_STOCK"))
        assertFalse(sanitized.contains("stock_quantity"))
        assertFalse(sanitized.contains("BM-02"))
        assertFalse(sanitized.contains("BR-03"))
        assertFalse(sanitized.contains("HTTP 503"))
    }

    @Test
    fun and_016_resolveAutoTargetCriteriaIdHandlesUniqueAndAmbiguousCases() = runBlocking {
        val criteriaBody = criteriaEnvelopeJson()
        val deviceBody = deviceDetailEnvelopeJson()
        val partsBody = emptyPartsEnvelopeJson()

        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                val path = request.path.orEmpty()
                return when {
                    path == "/api/v1/devices/dev-ip14p-01" -> MockResponse().setResponseCode(200).setBody(deviceBody)
                    path.startsWith("/api/v1/criteria") -> MockResponse().setResponseCode(200).setBody(criteriaBody)
                    path.startsWith("/api/v1/parts") -> MockResponse().setResponseCode(200).setBody(partsBody)
                    else -> MockResponse().setResponseCode(404)
                }
            }
        }

        val storage = createStorage()
        val (deviceRepo, inspectionRepo, _) = createRepos(storage)
        val checklistVm = InspectionChecklistViewModel(
            deviceId = "dev-ip14p-01",
            deviceRepository = deviceRepo,
            inspectionRepository = inspectionRepo,
        )
        awaitCondition { checklistVm.uiState.value.items.size == 25 }

        val pinPart = AiSuggestedPartDto(
            partId = "p-pin",
            partCode = "BAT-IP14P-01",
            partName = "Pin iPhone 14 Pro",
            category = "PIN",
            unitPrice = "650000.00",
            stockQuantity = 5,
        )
        val screenPart = AiSuggestedPartDto(
            partId = "p-scr",
            partCode = "SCR-IP14P-01",
            partName = "Màn hình OLED iPhone 14 Pro",
            category = "MAN_HINH",
            unitPrice = "6800000.00",
            stockQuantity = 2,
        )

        // Khi chưa chấm mục nào và không có focusCriteriaId: cả PIN (CK08/CK09) lẫn MAN_HINH (CK04..CK07)
        // đều có nhiều hơn 1 hạng mục phù hợp -> trả null để mở hộp thoại chọn, tránh gắn nhầm mục.
        assertNull(
            AiAssistantViewModel.resolveAutoTargetCriteriaId(pinPart, null, checklistVm.uiState.value.items),
        )
        assertNull(
            AiAssistantViewModel.resolveAutoTargetCriteriaId(screenPart, null, checklistVm.uiState.value.items),
        )

        // Khi mở từ một hạng mục cụ thể (focusCriteriaId = CK08) -> gắn trực tiếp 1 chạm vào CK08
        assertEquals(
            "CK08",
            AiAssistantViewModel.resolveAutoTargetCriteriaId(pinPart, "CK08", checklistVm.uiState.value.items),
        )

        // Khi đánh dấu CK04 là FAIL_REPLACE duy nhất thuộc nhóm MAN_HINH -> tự nhận CK04
        checklistVm.selectResultStatus("CK04", InspectionResultStatus.FAIL_REPLACE)
        assertEquals(
            "CK04",
            AiAssistantViewModel.resolveAutoTargetCriteriaId(screenPart, null, checklistVm.uiState.value.items),
        )

        // Khi có 2 mục MAN_HINH đều FAIL_REPLACE (CK04 & CK06) -> trả null để mở dialog chọn, và sort đưa 2 mục này lên đầu
        checklistVm.selectResultStatus("CK06", InspectionResultStatus.FAIL_REPLACE)
        assertNull(
            AiAssistantViewModel.resolveAutoTargetCriteriaId(screenPart, null, checklistVm.uiState.value.items),
        )
        val sorted = AiAssistantViewModel.sortTargetCriteriaForPart(screenPart, checklistVm.uiState.value.items)
        assertEquals(listOf("CK04", "CK06"), sorted.take(2).map { it.criterion.criteriaId })
    }
}

private class AiFakeTokenStorage(
    initialBaseUrl: String,
    initialToken: String?,
) : TokenStorage {
    private val tokenState = MutableStateFlow(initialToken)
    private val userState = MutableStateFlow<AuthenticatedUserDto?>(null)
    private val baseUrlState = MutableStateFlow(initialBaseUrl)

    override val accessTokenFlow: Flow<String?> = tokenState
    override val currentUserFlow: Flow<AuthenticatedUserDto?> = userState
    override val baseUrlFlow: Flow<String> = baseUrlState

    override suspend fun getAccessToken(): String? = tokenState.value
    override suspend fun getStoredUser(): AuthenticatedUserDto? = userState.value
    override suspend fun getBaseUrl(): String = baseUrlState.value
    override suspend fun saveSession(token: String, user: AuthenticatedUserDto) {
        tokenState.value = token
        userState.value = user
    }
    override suspend fun saveBaseUrl(baseUrl: String, isCustomOverride: Boolean) {
        baseUrlState.value = baseUrl
    }
    override suspend fun clearSession() {
        tokenState.value = null
        userState.value = null
    }
}

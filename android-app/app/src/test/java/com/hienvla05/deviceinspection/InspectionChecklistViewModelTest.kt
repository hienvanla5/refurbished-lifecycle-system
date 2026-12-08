package com.hienvla05.deviceinspection

import com.google.gson.Gson
import com.google.gson.JsonParser
import com.hienvla05.deviceinspection.data.local.TokenStorage
import com.hienvla05.deviceinspection.data.remote.EnvelopeParser
import com.hienvla05.deviceinspection.data.remote.RetrofitClientFactory
import com.hienvla05.deviceinspection.data.remote.dto.AuthenticatedUserDto
import com.hienvla05.deviceinspection.data.remote.dto.SparePartItemDto
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.data.repository.InMemoryInspectionCatalogCache
import com.hienvla05.deviceinspection.data.repository.InspectionRepository
import com.hienvla05.deviceinspection.domain.scoring.InspectionResultStatus
import com.hienvla05.deviceinspection.domain.scoring.OverallGrade
import com.hienvla05.deviceinspection.ui.checklist.ChecklistFilter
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

@OptIn(ExperimentalCoroutinesApi::class)
class InspectionChecklistViewModelTest {

    private lateinit var server: MockWebServer
    private val mainDispatcher = UnconfinedTestDispatcher()
    private val recordedRequests = CopyOnWriteArrayList<RecordedRequest>()
    private val capturedRequestBodies = CopyOnWriteArrayList<Pair<String, String>>()

    @Before
    fun setUp() {
        Dispatchers.setMain(mainDispatcher)
        recordedRequests.clear()
        capturedRequestBodies.clear()
        server = MockWebServer()
        server.start()
    }

    @After
    fun tearDown() {
        server.shutdown()
        Dispatchers.resetMain()
    }

    private fun awaitCondition(timeoutMs: Long = 3_000L, predicate: () -> Boolean) {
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
            "receipt_code": "REC-20261205-0001",
            "model_id": "mdl-apple-ip14pro-256",
            "imei_1": "353912345678901",
            "status": "INSPECTING",
            "has_required_images": true,
            "ready_for_inspection_queue": false,
            "total_images": 4,
            "created_at": "2026-12-05T08:00:00Z",
            "updated_at": "2026-12-05T08:10:00Z",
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

    private fun compatiblePartsEnvelopeJson(): String = """
        {
          "success": true,
          "code": 200,
          "message": "OK",
          "data": {
            "items": [
              {
                "part_id": "part-bat-ip14p-01",
                "part_code": "BAT-IP14P-01",
                "part_name": "Pin iPhone 14 Pro chính hãng (3200mAh)",
                "category": "PIN",
                "unit_price": "650000.00",
                "stock_quantity": 5,
                "min_stock_threshold": 5,
                "is_low_stock": true,
                "is_out_of_stock": false,
                "stock_warning_level": "LOW_STOCK",
                "compatibilities": [
                  {
                    "compatibility_id": "comp-1",
                    "part_id": "part-bat-ip14p-01",
                    "model_id": "mdl-apple-ip14pro-256",
                    "technical_note": "Sang cổ cáp BMS trước khi đóng ron áp suất."
                  }
                ]
              },
              {
                "part_id": "part-scr-ip14p-01",
                "part_code": "SCR-IP14P-OLED-01",
                "part_name": "Màn hình OLED iPhone 14 Pro 120Hz",
                "category": "MAN_HINH",
                "unit_price": "6800000.00",
                "stock_quantity": 0,
                "min_stock_threshold": 2,
                "is_low_stock": true,
                "is_out_of_stock": true,
                "stock_warning_level": "OUT_OF_STOCK",
                "compatibilities": []
              }
            ],
            "total": 2,
            "page": 1,
            "page_size": 100,
            "total_pages": 1,
            "low_stock_count": 2,
            "out_of_stock_count": 1
          }
        }
    """.trimIndent()

    private fun imageUploadEnvelopeJson(): String = """
        {
          "success": true,
          "code": 201,
          "message": "Tải ảnh thiết bị thành công",
          "data": {
            "image": {
              "image_id": "img-defect-01",
              "device_id": "dev-ip14p-01",
              "image_type": "INSPECTION_DEFECT",
              "image_url": "/uploads/defects/dev-ip14p-01-ck08.jpg",
              "uploaded_by": "usr-tech-01",
              "created_at": "2026-12-05T09:00:00Z"
            },
            "device_id": "dev-ip14p-01",
            "status": "INSPECTING",
            "has_required_images": true,
            "ready_for_inspection_queue": false,
            "total_images": 5
          }
        }
    """.trimIndent()

    private fun submitInspectionEnvelopeJson(): String = """
        {
          "success": true,
          "code": 201,
          "message": "Lưu phiếu kiểm định thành công",
          "data": {
            "record_id": "rec-insp-001",
            "device_id": "dev-ip14p-01",
            "receipt_code": "REC-20261205-0001",
            "imei_1": "353912345678901",
            "device_status": "INSPECTING",
            "device_model": {
              "model_id": "mdl-apple-ip14pro-256",
              "device_type": "SMARTPHONE",
              "brand": "Apple",
              "model_name": "iPhone 14 Pro",
              "storage_capacity": "256GB",
              "base_market_price": "15000000.00"
            },
            "technician_id": "usr-tech-01",
            "overall_score": 88,
            "overall_grade": "B",
            "total_replacement_cost": "650000.00",
            "suggested_price": "12550000.00",
            "is_locked": false,
            "is_rejected": false,
            "requires_refurbish": true,
            "recommended_warranty_months": 6,
            "details": []
          }
        }
    """.trimIndent()

    private fun installDefaultDispatcher() {
        val criteriaBody = criteriaEnvelopeJson()
        val deviceBody = deviceDetailEnvelopeJson()
        val partsBody = compatiblePartsEnvelopeJson()
        val imageBody = imageUploadEnvelopeJson()
        val submitBody = submitInspectionEnvelopeJson()

        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                recordedRequests += request
                val path = request.path.orEmpty()
                val bodyText = request.body.clone().readUtf8()
                capturedRequestBodies += ("${request.method} $path" to bodyText)
                return when {
                    path.startsWith("/api/v1/devices/dev-ip14p-01/images") && request.method == "POST" ->
                        MockResponse().setResponseCode(201).setBody(imageBody)
                    path == "/api/v1/devices/dev-ip14p-01" && request.method == "GET" ->
                        MockResponse().setResponseCode(200).setBody(deviceBody)
                    path.startsWith("/api/v1/criteria") && request.method == "GET" ->
                        MockResponse().setResponseCode(200).setBody(criteriaBody)
                    path.startsWith("/api/v1/parts") && request.method == "GET" ->
                        MockResponse().setResponseCode(200).setBody(partsBody)
                    path == "/api/v1/inspections" && request.method == "POST" ->
                        MockResponse().setResponseCode(201).setBody(submitBody)
                    else -> MockResponse().setResponseCode(404).setBody("""{"success":false,"code":404,"message":"Not found"}""")
                }
            }
        }
    }

    private fun createViewModel(): InspectionChecklistViewModel {
        val storage = ChecklistFakeTokenStorage(
            initialBaseUrl = server.url("/").toString(),
            initialToken = "jwt-tech-checklist",
        )
        val serviceFactory = { baseUrl: String ->
            RetrofitClientFactory.createApiService(
                baseUrl = baseUrl,
                tokenProvider = { storage.getAccessToken() },
                onUnauthorized = {},
                enableLogging = false,
            )
        }
        val deviceRepo = DeviceRepository(
            tokenStorage = storage,
            apiServiceFactory = serviceFactory,
            isPhysicalDeviceProvider = { false },
            devLanUrlProvider = { "" },
            isDebugBuildProvider = { false },
        )
        val inspectionRepo = InspectionRepository(
            tokenStorage = storage,
            apiServiceFactory = serviceFactory,
            catalogCache = InMemoryInspectionCatalogCache(),
            isPhysicalDeviceProvider = { false },
            devLanUrlProvider = { "" },
            isDebugBuildProvider = { false },
        )
        return InspectionChecklistViewModel(
            deviceId = "dev-ip14p-01",
            deviceRepository = deviceRepo,
            inspectionRepository = inspectionRepo,
        )
    }

    @Test
    fun rdl_03_us_002_tc_01_standalonePartPickerOnFailReplaceUpdatesLiveScoreAndPrice() = runBlocking {
        installDefaultDispatcher()
        val viewModel = createViewModel()

        awaitCondition {
            viewModel.uiState.value.items.size == 25 &&
                viewModel.uiState.value.compatibleParts.size == 2
        }

        // Chấm CK01 = DEGRADED (-4đ) và CK08 = FAIL_REPLACE (-8đ) không cần dùng AI
        viewModel.selectResultStatus("CK01", InspectionResultStatus.DEGRADED)
        viewModel.updateDeductedPoints("CK01", 4)
        viewModel.selectResultStatus("CK08", InspectionResultStatus.FAIL_REPLACE)
        assertEquals(8, viewModel.uiState.value.items.first { it.criterion.criteriaId == "CK08" }.deductedPoints)

        // Mở bộ chọn linh kiện kho ngay trên CK08 -> tự động ưu tiên nhóm PIN
        viewModel.openPartPicker("CK08")
        assertEquals("CK08", viewModel.uiState.value.activePartPickerCriteriaId)
        assertEquals("PIN", viewModel.uiState.value.partCategoryFilter)

        val batteryPart = viewModel.uiState.value.compatibleParts.first { it.partId == "part-bat-ip14p-01" }
        viewModel.selectSuggestedPart(batteryPart)

        val stateAfterPick = viewModel.uiState.value
        assertNull(stateAfterPick.activePartPickerCriteriaId)
        val ck08 = stateAfterPick.items.first { it.criterion.criteriaId == "CK08" }
        assertEquals("part-bat-ip14p-01", ck08.suggestedPart?.partId)

        // Live scoring khớp tuyệt đối AC RDL-05-US-001-TC-01: Score=88, Grade=B, Price=12.550.000
        val live = stateAfterPick.liveScoring
        assertNotNull(live)
        assertEquals(88, live!!.overallScore)
        assertEquals(OverallGrade.B, live.overallGrade)
        assertEquals(BigDecimal("650000.00"), live.totalReplacementCost)
        assertEquals(BigDecimal("12550000.00"), live.suggestedPrice)

        // Khi đổi CK08 từ FAIL_REPLACE sang DEGRADED phải tự xóa suggestedPart (tránh lỗi 400 Backend)
        viewModel.selectResultStatus("CK08", InspectionResultStatus.DEGRADED)
        assertNull(viewModel.uiState.value.items.first { it.criterion.criteriaId == "CK08" }.suggestedPart)
        assertEquals(BigDecimal("0.00"), viewModel.uiState.value.liveScoring!!.totalReplacementCost)
    }

    @Test
    fun rdl_03_us_002_tc_02_missing24Of25BlocksSubmitAndComputesScrollIndexToMissingItem() = runBlocking {
        installDefaultDispatcher()
        val viewModel = createViewModel()

        awaitCondition { viewModel.uiState.value.items.size == 25 }

        // Chấm 24/25 mục, cố tình bỏ sót CK17
        for (item in viewModel.uiState.value.items) {
            if (item.criterion.criteriaId != "CK17") {
                viewModel.selectResultStatus(item.criterion.criteriaId, InspectionResultStatus.PASS)
            }
        }
        assertEquals(24, viewModel.uiState.value.assessedCount)
        assertEquals(1, viewModel.uiState.value.missingCount)

        // Đang đứng ở bộ lọc nhóm khác ("Pin & Sạc") rồi bấm Gửi phiếu
        viewModel.selectFilter(ChecklistFilter.Group("Pin & Sạc"))
        viewModel.requestSubmitInspection()

        val state = viewModel.uiState.value
        assertFalse(state.showConfirmSubmitDialog)
        assertEquals(ChecklistFilter.All, state.activeFilter)
        assertTrue(state.highlightMissing)
        assertEquals("CK17", state.scrollToCriteriaId)
        assertTrue(state.scrollRequestToken > 0L)
        assertTrue(state.snackbarMessage.orEmpty().contains("17"))
        assertTrue(recordedRequests.none { it.path == "/api/v1/inspections" })

        val rows = InspectionChecklistViewModel.buildVisibleRows(state.items, state.activeFilter)
        val scrollIndex = InspectionChecklistViewModel.findRowIndexForCriteria(rows, "CK17")
        assertTrue("Expected positive LazyColumn index for CK17, got $scrollIndex", scrollIndex > 0)
    }

    @Test
    fun and_011_defectPhotoUploadAnd25ItemSubmitSendsSuggestedPartAndEvidenceImageUrl() = runBlocking {
        installDefaultDispatcher()
        val viewModel = createViewModel()

        awaitCondition {
            viewModel.uiState.value.items.size == 25 &&
                viewModel.uiState.value.compatibleParts.size == 2
        }

        // Chấm CK01 (-4) và CK08 FAIL_REPLACE (-8) + gắn Pin + tải ảnh lỗi
        viewModel.selectResultStatus("CK01", InspectionResultStatus.DEGRADED)
        viewModel.updateDeductedPoints("CK01", 4)
        viewModel.selectResultStatus("CK08", InspectionResultStatus.FAIL_REPLACE)
        val battery = viewModel.uiState.value.compatibleParts.first { it.partId == "part-bat-ip14p-01" }
        viewModel.selectSuggestedPartForCriteria("CK08", battery)
        viewModel.updateNote("CK08", "Pin chai còn 78%")

        val tempJpeg = File.createTempFile("defect_ck08_", ".jpg")
        tempJpeg.writeBytes(byteArrayOf(0xFF.toByte(), 0xD8.toByte(), 0xFF.toByte(), 0xD9.toByte()))
        try {
            viewModel.attachAndUploadDefectPhoto("CK08", tempJpeg)
            awaitCondition {
                val ck08 = viewModel.uiState.value.items.first { it.criterion.criteriaId == "CK08" }
                !ck08.isUploadingPhoto && ck08.uploadedImageUrl != null
            }

            val ck08AfterUpload = viewModel.uiState.value.items.first { it.criterion.criteriaId == "CK08" }
            assertEquals("/uploads/defects/dev-ip14p-01-ck08.jpg", ck08AfterUpload.uploadedImageUrl)

            // Đánh dấu đạt 23 mục còn lại -> đủ 25/25 -> gửi phiếu
            viewModel.confirmFillRemainingAsPass()
            assertEquals(25, viewModel.uiState.value.assessedCount)

            viewModel.requestSubmitInspection()
            assertTrue(viewModel.uiState.value.showConfirmSubmitDialog)

            viewModel.confirmSubmitInspection()
            awaitCondition { viewModel.uiState.value.submittedRecord != null }

            val submitted = viewModel.uiState.value.submittedRecord!!
            assertEquals("rec-insp-001", submitted.recordId)
            assertEquals(88, submitted.overallScore)
            assertEquals("B", submitted.overallGrade)

            val submitBody = capturedRequestBodies
                .first { it.first == "POST /api/v1/inspections" }
                .second
            val json = JsonParser.parseString(submitBody).asJsonObject
            assertEquals("dev-ip14p-01", json.get("device_id").asString)
            assertTrue(json.get("client_offline_id").asString.startsWith("and-"))
            val details = json.getAsJsonArray("details")
            assertEquals(25, details.size())

            val ck08Payload = details
                .map { it.asJsonObject }
                .first { it.get("criteria_id").asString == "CK08" }
            assertEquals("FAIL_REPLACE", ck08Payload.get("result_status").asString)
            assertEquals(8, ck08Payload.get("deducted_points").asInt)
            assertEquals("part-bat-ip14p-01", ck08Payload.get("suggested_part_id").asString)
            assertEquals("/uploads/defects/dev-ip14p-01-ck08.jpg", ck08Payload.get("evidence_image_url").asString)
            assertEquals("Pin chai còn 78%", ck08Payload.get("note").asString)
        } finally {
            tempJpeg.delete()
        }
    }

    @Test
    fun and_011_outOfStockPartShowsPureVietnameseWarning_andInStockFilterHidesZeroStock() = runBlocking {
        installDefaultDispatcher()
        val viewModel = createViewModel()

        awaitCondition { viewModel.uiState.value.compatibleParts.size == 2 }

        val parts = viewModel.uiState.value.compatibleParts
        val inStockOnlyList = InspectionChecklistViewModel.filterCompatibleParts(
            parts = parts,
            recommendedCategory = "MAN_HINH",
            selectedCategory = null,
            searchQuery = "",
            inStockOnly = true,
        )
        assertEquals(1, inStockOnlyList.size)
        assertEquals("part-bat-ip14p-01", inStockOnlyList.first().partId)

        // Chọn linh kiện hết hàng vẫn hiển thị cảnh báo tiếng Việt sạch mã nội bộ
        val outOfStockScreen: SparePartItemDto = parts.first { it.partId == "part-scr-ip14p-01" }
        viewModel.selectResultStatus("CK04", InspectionResultStatus.FAIL_REPLACE)
        viewModel.selectSuggestedPartForCriteria("CK04", outOfStockScreen)

        val snackbar = viewModel.uiState.value.snackbarMessage.orEmpty()
        assertTrue(snackbar.contains("hết hàng trong kho"))
        assertFalse(snackbar.contains("OUT_OF_STOCK"))
        assertFalse(snackbar.contains("stock_quantity"))

        // Kiểm tra EnvelopeParser lọc sạch mã nội bộ mới
        val cleaned = EnvelopeParser.humanizeApiMessage(
            "Hạng mục CK08 ở trạng thái FAIL_REPLACE thiếu suggested_part_id hoặc OUT_OF_STOCK (BR-03, HTTP 400)",
        )
        assertFalse(cleaned.contains("CK08"))
        assertFalse(cleaned.contains("FAIL_REPLACE"))
        assertFalse(cleaned.contains("suggested_part_id"))
        assertFalse(cleaned.contains("OUT_OF_STOCK"))
        assertFalse(cleaned.contains("BR-03"))
        assertFalse(cleaned.contains("HTTP 400"))
    }
}

private class ChecklistFakeTokenStorage(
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

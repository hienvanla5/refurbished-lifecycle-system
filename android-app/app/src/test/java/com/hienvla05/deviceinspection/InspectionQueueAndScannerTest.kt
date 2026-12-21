package com.hienvla05.deviceinspection

import com.hienvla05.deviceinspection.data.local.TokenStorage
import com.hienvla05.deviceinspection.data.remote.EnvelopeParser
import com.hienvla05.deviceinspection.data.remote.RetrofitClientFactory
import com.hienvla05.deviceinspection.data.remote.dto.AuthenticatedUserDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceListItemDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceModelSummaryDto
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.data.repository.ScannedDeviceLookup
import com.hienvla05.deviceinspection.scanner.ScanCandidate
import com.hienvla05.deviceinspection.scanner.ScanCodeKind
import com.hienvla05.deviceinspection.scanner.ScannerMode
import com.hienvla05.deviceinspection.ui.common.DeviceUiFormatters
import com.hienvla05.deviceinspection.ui.common.buildQrPrintJobName
import com.hienvla05.deviceinspection.ui.common.buildQrStickerDisplayData
import com.hienvla05.deviceinspection.ui.common.computeQrStickerLayoutMetrics
import com.hienvla05.deviceinspection.ui.queue.InspectionQueueViewModel
import com.hienvla05.deviceinspection.ui.queue.QueueSegment
import com.hienvla05.deviceinspection.ui.scanner.ImeiScannerViewModel
import com.hienvla05.deviceinspection.ui.scanner.ScannerLookupState
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class InspectionQueueAndScannerTest {

    private lateinit var server: MockWebServer
    private val mainDispatcher = UnconfinedTestDispatcher()

    @Before
    fun setUp() {
        Dispatchers.setMain(mainDispatcher)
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

    private fun createRepository(token: String = "jwt-tech-valid"): DeviceRepository {
        val storage = FakeQueueTokenStorage(
            initialBaseUrl = server.url("/").toString(),
            initialToken = token,
        )
        return DeviceRepository(
            tokenStorage = storage,
            apiServiceFactory = { baseUrl ->
                RetrofitClientFactory.createApiService(
                    baseUrl = baseUrl,
                    tokenProvider = { storage.getAccessToken() },
                    onUnauthorized = {},
                    enableLogging = false,
                )
            },
            isPhysicalDeviceProvider = { false },
            devLanUrlProvider = { "" },
            isDebugBuildProvider = { false },
        )
    }

    @Test
    fun rdl_03_us_001_tc_01_queueLoadsReadyDevices_andStartInspectionTransitionsToInspecting() = runBlocking {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(sampleQueueJson()),
        )
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(sampleStartInspectionJson()),
        )

        val repository = createRepository("jwt-tech-and007")
        val viewModel = InspectionQueueViewModel(repository)

        viewModel.loadQueue()
        awaitCondition { viewModel.uiState.value.devices.isNotEmpty() && !viewModel.uiState.value.isLoading }

        val listReq = server.takeRequest()
        assertEquals("GET", listReq.method)
        assertEquals("Bearer jwt-tech-and007", listReq.getHeader("Authorization"))
        assertTrue(listReq.path!!.contains("ready_for_inspection_queue=true"))

        val loadedState = viewModel.uiState.value
        assertEquals(1, loadedState.devices.size)
        assertEquals("dev-001", loadedState.devices.first().deviceId)
        assertEquals(1, loadedState.pendingTotalCount)
        assertTrue(loadedState.knownQueueCodes.contains("353912345678901"))

        viewModel.startInspection(loadedState.devices.first())
        awaitCondition { viewModel.uiState.value.startedSession != null }

        val startReq = server.takeRequest()
        assertEquals("POST", startReq.method)
        assertEquals("/api/v1/devices/dev-001/start-inspection", startReq.path)
        assertEquals("Bearer jwt-tech-and007", startReq.getHeader("Authorization"))

        val afterStart = viewModel.uiState.value
        assertTrue(afterStart.devices.isEmpty())
        assertEquals(0, afterStart.pendingTotalCount)
        assertNotNull(afterStart.startedSession)
        assertEquals("INSPECTING", afterStart.startedSession!!.status)
    }

    @Test
    fun rdl_03_us_001_tc_02_startInspectionConflict409_humanizesErrorAndRefreshesQueue() = runBlocking {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(sampleQueueJson()),
        )
        server.enqueue(
            MockResponse()
                .setResponseCode(409)
                .setBody(
                    """
                    {
                      "success": false,
                      "code": 409,
                      "message": "Thiết bị 'REC-20261205-0001' đã ở trạng thái INSPECTING (đang được Kỹ thuật viên Trần Văn A kiểm định) (TR-02)",
                      "errors": []
                    }
                    """.trimIndent(),
                ),
        )
        // Sau 409, ViewModel tự động làm mới hàng đợi -> máy đã biến mất
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "success": true,
                      "code": 200,
                      "message": "OK",
                      "data": { "items": [], "total": 0, "page": 1, "page_size": 20, "total_pages": 0 }
                    }
                    """.trimIndent(),
                ),
        )

        val viewModel = InspectionQueueViewModel(createRepository())
        viewModel.loadQueue()
        awaitCondition { viewModel.uiState.value.devices.isNotEmpty() }

        val target = viewModel.uiState.value.devices.first()
        viewModel.startInspection(target)
        awaitCondition {
            viewModel.uiState.value.snackbarMessage != null &&
                viewModel.uiState.value.devices.isEmpty() &&
                !viewModel.uiState.value.isRefreshing
        }

        val state = viewModel.uiState.value
        val snackbar = state.snackbarMessage.orEmpty()
        assertTrue("Expected conflict notice with holder name, got: $snackbar", snackbar.contains("Trần Văn A"))
        assertFalse("Must not leak raw enum INSPECTING", snackbar.contains("INSPECTING"))
        assertFalse("Must not leak internal rule TR-02", snackbar.contains("TR-02"))
        assertFalse("Must not leak raw HTTP code", snackbar.contains("HTTP 409"))
        assertTrue("Queue should refresh and drop claimed device", state.devices.isEmpty())
        assertEquals(3, server.requestCount)
    }

    @Test
    fun scannerLookup_prioritizesActivePendingDeviceOverHistoricalSoldRecord_br01() {
        val model = DeviceModelSummaryDto(
            modelId = "mdl-ip14p",
            deviceType = "SMARTPHONE",
            brand = "Apple",
            modelName = "iPhone 14 Pro",
            storageCapacity = "256GB",
            baseMarketPrice = "15000000.00",
        )
        val soldOld = DeviceListItemDto(
            deviceId = "dev-old-sold",
            receiptCode = "REC-20250101-0001",
            modelId = model.modelId,
            imei1 = "353912345678901",
            status = "SOLD",
            hasRequiredImages = true,
            readyForInspectionQueue = false,
            createdAt = "2025-01-01T08:00:00Z",
            updatedAt = "2025-02-01T08:00:00Z",
            deviceModel = model,
        )
        val activePending = soldOld.copy(
            deviceId = "dev-new-pending",
            receiptCode = "REC-20261205-0009",
            status = "PENDING_INSPECTION",
            hasRequiredImages = true,
            readyForInspectionQueue = true,
            createdAt = "2026-12-05T09:00:00Z",
        )

        val lookupReady = DeviceRepository.classifyLookupMatch(
            scannedCode = "353912345678901",
            items = listOf(soldOld, activePending),
        )
        assertTrue(lookupReady is ScannedDeviceLookup.FoundReady)
        assertEquals("dev-new-pending", (lookupReady as ScannedDeviceLookup.FoundReady).device.deviceId)

        val missingPhotos = activePending.copy(
            hasRequiredImages = false,
            readyForInspectionQueue = false,
            missingImageTypes = listOf("RIGHT_EDGE"),
        )
        assertTrue(
            DeviceRepository.classifyLookupMatch("353912345678901", listOf(missingPhotos))
                is ScannedDeviceLookup.FoundMissingImages,
        )

        val alreadyInspecting = activePending.copy(status = "INSPECTING")
        assertTrue(
            DeviceRepository.classifyLookupMatch("353912345678901", listOf(alreadyInspecting))
                is ScannedDeviceLookup.FoundAlreadyInspecting,
        )

        assertTrue(
            DeviceRepository.classifyLookupMatch("999999999999999", listOf(activePending))
                is ScannedDeviceLookup.NotFound,
        )
    }

    @Test
    fun scannerViewModel_barcodeAndOcrWorkflow_handlesDualImeiAndStartInspection() = runBlocking {
        // 1. IMEI 1 không tìm thấy -> 2. Chọn chip IMEI 2 -> FoundReady -> 3. start-inspection 200 OK
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "success": true,
                      "code": 200,
                      "message": "OK",
                      "data": { "items": [], "total": 0, "page": 1, "page_size": 20, "total_pages": 0 }
                    }
                    """.trimIndent(),
                ),
        )
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(sampleQueueJson(imei1 = "353912345678902")),
        )
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(sampleStartInspectionJson(imei1 = "353912345678902")),
        )

        val scannerVm = ImeiScannerViewModel(createRepository())
        scannerVm.selectMode(ScannerMode.OCR)

        val imei1 = ScanCandidate("353912345678901", ScanCodeKind.IMEI, "IMEI 1", priorityScore = 110)
        val imei2 = ScanCandidate("353912345678902", ScanCodeKind.IMEI, "IMEI 2", priorityScore = 100)

        scannerVm.onCandidatesDetected(listOf(imei1, imei2), ScannerMode.OCR, elapsedMs = 142L)
        awaitCondition { scannerVm.uiState.value.lookupState is ScannerLookupState.NotFound }

        assertFalse(scannerVm.uiState.value.isScanningActive)
        assertEquals(142L, scannerVm.uiState.value.decodeLatencyMs)

        // Chuyển sang IMEI 2 từ chip
        scannerVm.selectCandidate(imei2)
        awaitCondition { scannerVm.uiState.value.lookupState is ScannerLookupState.ReadyToInspect }

        val matched = scannerVm.uiState.value.lookupState as ScannerLookupState.ReadyToInspect
        assertEquals("dev-001", matched.device.deviceId)

        scannerVm.startInspectionForMatchedDevice()
        awaitCondition { scannerVm.uiState.value.startedSession != null }

        assertEquals("INSPECTING", scannerVm.uiState.value.startedSession!!.status)
    }

    @Test
    fun queueViewModel_switchesSegmentToInspecting_andFormattersStayPureVietnamese() = runBlocking {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(sampleQueueJson(status = "INSPECTING")),
        )
        val vm = InspectionQueueViewModel(createRepository())
        vm.selectSegment(QueueSegment.INSPECTING)
        awaitCondition { vm.uiState.value.devices.isNotEmpty() }

        val req = server.takeRequest()
        assertTrue(req.path!!.contains("status=INSPECTING"))
        assertEquals(1, vm.uiState.value.devices.size)

        // Kiểm tra ánh xạ góc ảnh và thông báo lỗi thiếu ảnh sạch mã nội bộ
        assertEquals("Mặt trước, Cạnh phải", DeviceUiFormatters.formatMissingAngles(listOf("FRONT", "RIGHT_EDGE")))
        val humanized = EnvelopeParser.humanizeApiMessage(
            "Chưa đủ 4 ảnh góc bắt buộc BM-01 (còn thiếu: FRONT, RIGHT_EDGE) (TR-01)",
        )
        assertTrue(humanized.contains("Mặt trước"))
        assertTrue(humanized.contains("Cạnh phải"))
        assertFalse(humanized.contains("FRONT"))
        assertFalse(humanized.contains("RIGHT_EDGE"))
        assertFalse(humanized.contains("BM-01"))
        assertFalse(humanized.contains("TR-01"))

        assertEquals(
            "http://192.168.1.8:8000/uploads/devices/dev-001/front.jpg",
            DeviceRepository.resolveMediaUrl("http://192.168.1.8:8000/", "/uploads/devices/dev-001/front.jpg"),
        )
        assertEquals(
            "Apple iPad Air 5 Wi-Fi + 5G (64GB)",
            DeviceUiFormatters.formatModelHeadline("Apple", "iPad Air 5 Wi-Fi + 5G", "64GB"),
        )
        assertTrue(DeviceUiFormatters.formatTimestamp("2026-12-03T10:25:14.123456").isNotEmpty())
        assertTrue(DeviceUiFormatters.formatTimestamp("2026-12-03T10:25:14Z").isNotEmpty())
    }

    @Test
    fun test_imp_14_scanner_opens_readonly_qr_label_for_locked_and_ready_devices() = runBlocking {
        assertTrue(DeviceRepository.canViewQrLabel("LOCKED"))
        assertTrue(DeviceRepository.canViewQrLabel("READY_FOR_SALE"))
        assertTrue(DeviceRepository.canViewQrLabel("SOLD"))
        assertTrue(DeviceRepository.canViewQrLabel("IN_WARRANTY"))
        assertFalse(DeviceRepository.canViewQrLabel("PENDING_INSPECTION"))
        assertFalse(DeviceRepository.canViewQrLabel("INSPECTING"))
        assertFalse(DeviceRepository.canViewQrLabel("WAITING_APPROVAL"))
        assertFalse(DeviceRepository.canViewQrLabel("REFURBISHING"))
        assertFalse(DeviceRepository.canViewQrLabel("RETURNED_TO_SELLER"))

        val rawToken = "a1b2c3d4".repeat(8)
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(sampleQueueJson(status = "LOCKED")),
        )
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "success": true,
                  "code": 200,
                  "message": "OK",
                  "data": {
                    "device_id": "dev-001",
                    "receipt_code": "REC-20261205-0001",
                    "status": "LOCKED",
                    "device_type": "SMARTPHONE",
                    "brand": "Apple",
                    "model_name": "iPhone 14 Pro",
                    "storage_capacity": "256GB",
                    "color": "Deep Purple",
                    "masked_imei": "***********8901",
                    "overall_score": 96,
                    "overall_grade": "B",
                    "final_retail_price": "13800000.00",
                    "recommended_warranty_months": 6,
                    "locked_at": "2026-12-21T09:15:00Z",
                    "qr_code": "$rawToken",
                    "public_trace_url": "https://refurbcheck.example/trace/$rawToken",
                    "qr_image_mime_type": "image/png",
                    "qr_image_base64": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
                    "qr_image_data_url": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
                    "can_mark_ready": false,
                    "is_reprint": false
                  }
                }
                """.trimIndent(),
            ),
        )

        val scannerVm = ImeiScannerViewModel(createRepository("jwt-tech-qr"))
        scannerVm.onCandidatesDetected(
            candidates = listOf(ScanCandidate("353912345678901", ScanCodeKind.IMEI, "IMEI 1")),
            sourceMode = ScannerMode.BARCODE,
            elapsedMs = 45L,
        )
        awaitCondition { scannerVm.uiState.value.lookupState is ScannerLookupState.OtherStatus }

        scannerVm.openQrLabel("dev-001")
        awaitCondition {
            !scannerVm.uiState.value.isLoadingQrLabel &&
                scannerVm.uiState.value.qrLabelPayload != null
        }

        val listReq = server.takeRequest()
        val labelReq = server.takeRequest()
        assertEquals("GET", listReq.method)
        assertEquals("GET", labelReq.method)
        assertEquals("/api/v1/devices/dev-001/qr-label", labelReq.path)
        assertEquals("Bearer jwt-tech-qr", labelReq.getHeader("Authorization"))
        assertEquals(2, server.requestCount)

        val payload = scannerVm.uiState.value.qrLabelPayload!!
        assertFalse(payload.canMarkReady)

        val display = buildQrStickerDisplayData(payload)
        assertEquals("Apple iPhone 14 Pro (256GB)", display.modelHeadline)
        assertEquals("Tím đậm", display.colorLabel)
        assertEquals("REC-20261205-0001", display.receiptCode)
        assertEquals("***********8901", display.maskedImei)
        assertEquals("96/100 · Hạng B", display.scoreGradeLabel)
        assertEquals("Đã khóa hồ sơ", display.statusLabel)
        assertEquals("Bảo hành 6 tháng", display.warrantyLabel)
        assertTrue(display.retailPriceLabel!!.contains("13.800.000"))

        val combinedUiText = listOfNotNull(
            display.modelHeadline,
            display.colorLabel,
            display.receiptCode,
            display.maskedImei,
            display.scoreGradeLabel,
            display.statusLabel,
            display.warrantyLabel,
            display.retailPriceLabel,
            display.lockedAtLabel,
        ).joinToString(" | ")
        assertFalse(combinedUiText.contains(rawToken))
        assertFalse(combinedUiText.contains("LOCKED"))
        assertFalse(combinedUiText.contains("TECHNICIAN"))
        assertFalse(combinedUiText.contains("BR-04"))
        assertFalse(combinedUiText.contains("H01"))

        assertEquals("Tem_Kiem_Dinh_REC-20261205-0001", buildQrPrintJobName(payload.receiptCode))

        // Kiểm tra bố cục tự co giãn đầy trang trên khổ tem A6, khổ A4 và ảnh PNG chia sẻ
        val a6 = computeQrStickerLayoutMetrics(pageWidth = 298f, pageHeight = 420f, rowCount = 5, hasColorLine = true)
        assertTrue("Thẻ tem A6 phải phủ >= 80% chiều rộng trang", a6.cardWidth / 298f >= 0.80f)
        assertTrue("QR A6 phải đủ lớn để quét nhanh", a6.qrSize >= 130f)

        val a4 = computeQrStickerLayoutMetrics(pageWidth = 595f, pageHeight = 842f, rowCount = 5, hasColorLine = true)
        assertTrue("Thẻ tem trên A4 phải phóng lớn >= 80% chiều rộng trang", a4.cardWidth / 595f >= 0.80f)
        assertTrue("Cỡ chữ thông tin trên A4 phải >= 18pt cho dễ đọc", a4.infoTextSize >= 18f)

        val png = computeQrStickerLayoutMetrics(pageWidth = 1080f, pageHeight = 1500f, rowCount = 5, hasColorLine = true)
        assertTrue("Ảnh PNG chia sẻ phải phủ >= 80% bề ngang", png.cardWidth / 1080f >= 0.80f)
        assertTrue("QR trên ảnh PNG phải sắc nét >= 480px", png.qrSize >= 480f)

        scannerVm.dismissQrLabelSheet()
        assertFalse(scannerVm.uiState.value.showQrLabelSheet)
    }

    private fun sampleQueueJson(
        imei1: String = "353912345678901",
        status: String = "PENDING_INSPECTION",
    ): String = """
        {
          "success": true,
          "code": 200,
          "message": "Lấy danh sách thiết bị thành công",
          "data": {
            "items": [
              {
                "device_id": "dev-001",
                "receipt_code": "REC-20261205-0001",
                "model_id": "mdl-apple-ip14pro-256",
                "imei_1": "$imei1",
                "imei_2": "353912345678999",
                "serial_number": "F2LX9876Q1MN",
                "color": "Deep Purple",
                "status": "$status",
                "has_required_images": true,
                "ready_for_inspection_queue": ${status == "PENDING_INSPECTION"},
                "uploaded_required_image_types": ["FRONT", "BACK", "LEFT_EDGE", "RIGHT_EDGE"],
                "missing_image_types": [],
                "total_images": 4,
                "thumbnail_url": "/uploads/devices/dev-001/front.jpg",
                "created_at": "2026-12-05T08:15:00Z",
                "updated_at": "2026-12-05T08:16:00Z",
                "device_model": {
                  "model_id": "mdl-apple-ip14pro-256",
                  "device_type": "SMARTPHONE",
                  "brand": "Apple",
                  "model_name": "iPhone 14 Pro",
                  "storage_capacity": "256GB",
                  "base_market_price": "15000000.00"
                }
              }
            ],
            "total": 1,
            "page": 1,
            "page_size": 20,
            "total_pages": 1
          }
        }
    """.trimIndent()

    private fun sampleStartInspectionJson(
        imei1: String = "353912345678901",
    ): String = """
        {
          "success": true,
          "code": 200,
          "message": "Đã khóa nhận máy và bắt đầu kiểm định kỹ thuật",
          "data": {
            "device_id": "dev-001",
            "receipt_code": "REC-20261205-0001",
            "model_id": "mdl-apple-ip14pro-256",
            "imei_1": "$imei1",
            "imei_2": "353912345678999",
            "serial_number": "F2LX9876Q1MN",
            "color": "Deep Purple",
            "previous_status": "PENDING_INSPECTION",
            "status": "INSPECTING",
            "started_by": "usr-tech-01",
            "started_by_name": "Kỹ thuật viên Mẫu",
            "started_at": "2026-12-05T08:20:00Z",
            "has_required_images": true,
            "device_model": {
              "model_id": "mdl-apple-ip14pro-256",
              "device_type": "SMARTPHONE",
              "brand": "Apple",
              "model_name": "iPhone 14 Pro",
              "storage_capacity": "256GB",
              "base_market_price": "15000000.00"
            }
          }
        }
    """.trimIndent()

    private class FakeQueueTokenStorage(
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
}

package com.hienvla05.deviceinspection

import com.hienvla05.deviceinspection.data.local.TokenStorage
import com.hienvla05.deviceinspection.data.remote.RetrofitClientFactory
import com.hienvla05.deviceinspection.data.remote.dto.AuthenticatedUserDto
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.data.repository.InspectionRepository
import com.hienvla05.deviceinspection.data.repository.WarrantyRepository
import com.hienvla05.deviceinspection.ui.refurbish.RefurbishViewModel
import com.hienvla05.deviceinspection.ui.warranty.MIN_WARRANTY_CLOSING_NOTE_LENGTH
import com.hienvla05.deviceinspection.ui.warranty.WarrantyViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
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
import java.util.concurrent.CopyOnWriteArrayList

@OptIn(ExperimentalCoroutinesApi::class)
class RefurbishAndWarrantyViewModelTest {

    private val mainDispatcher = UnconfinedTestDispatcher()
    private lateinit var server: MockWebServer
    private lateinit var tokenStorage: RefurbishWarrantyTestTokenStorage
    private lateinit var deviceRepository: DeviceRepository
    private lateinit var inspectionRepository: InspectionRepository
    private lateinit var warrantyRepository: WarrantyRepository

    @Before
    fun setUp() {
        Dispatchers.setMain(mainDispatcher)
        server = MockWebServer()
        server.start()
        tokenStorage = RefurbishWarrantyTestTokenStorage(server.url("/").toString())

        val apiFactory = { url: String ->
            RetrofitClientFactory.createApiService(
                baseUrl = url,
                tokenProvider = { tokenStorage.getAccessToken() },
                enableLogging = false,
            )
        }
        deviceRepository = DeviceRepository(
            tokenStorage = tokenStorage,
            apiServiceFactory = apiFactory,
            isPhysicalDeviceProvider = { false },
            devLanUrlProvider = { "" },
            isDebugBuildProvider = { false },
        )
        inspectionRepository = InspectionRepository(
            tokenStorage = tokenStorage,
            apiServiceFactory = apiFactory,
            isPhysicalDeviceProvider = { false },
            devLanUrlProvider = { "" },
            isDebugBuildProvider = { false },
        )
        warrantyRepository = WarrantyRepository(
            tokenStorage = tokenStorage,
            apiServiceFactory = apiFactory,
            isPhysicalDeviceProvider = { false },
            devLanUrlProvider = { "" },
            isDebugBuildProvider = { false },
        )
    }

    @After
    fun tearDown() {
        server.shutdown()
        Dispatchers.resetMain()
    }

    private fun awaitCondition(timeoutMs: Long = 4_000L, predicate: () -> Boolean) {
        val deadline = System.currentTimeMillis() + timeoutMs
        while (System.currentTimeMillis() < deadline) {
            if (predicate()) return
            Thread.sleep(15L)
        }
        assertTrue("Condition timed out after ${timeoutMs}ms", predicate())
    }

    @Test
    fun test_rdl_06_us_003_tc_01_refurbish_list_detail_and_complete_recalculates_score() {
        val completeBodies = CopyOnWriteArrayList<String>()
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                return when {
                    request.path?.startsWith("/api/v1/devices?") == true &&
                        request.path?.contains("status=REFURBISHING") == true -> MockResponse()
                        .setResponseCode(200)
                        .setBody(
                            """
                            {
                              "success": true,
                              "code": 200,
                              "message": "OK",
                              "data": {
                                "items": [
                                  {
                                    "device_id": "dev-ref-01",
                                    "receipt_code": "REC-20261208-0010",
                                    "model_id": "mdl-ip14p",
                                    "imei_1": "353912345678910",
                                    "status": "REFURBISHING",
                                    "has_required_images": true,
                                    "ready_for_inspection_queue": false,
                                    "latest_grade": "B",
                                    "latest_score": 88,
                                    "replacement_count": 1,
                                    "created_at": "2026-12-08T07:00:00Z",
                                    "updated_at": "2026-12-08T08:00:00Z",
                                    "device_model": {
                                      "model_id": "mdl-ip14p",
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
                            """.trimIndent(),
                        )
                    request.path == "/api/v1/devices/dev-ref-01" -> MockResponse()
                        .setResponseCode(200)
                        .setBody(
                            """
                            {
                              "success": true,
                              "code": 200,
                              "message": "OK",
                              "data": {
                                "device_id": "dev-ref-01",
                                "receipt_code": "REC-20261208-0010",
                                "model_id": "mdl-ip14p",
                                "imei_1": "353912345678910",
                                "status": "REFURBISHING",
                                "has_required_images": true,
                                "ready_for_inspection_queue": false,
                                "uploaded_required_image_types": ["FRONT", "BACK", "LEFT_EDGE", "RIGHT_EDGE"],
                                "missing_image_types": [],
                                "total_images": 4,
                                "created_at": "2026-12-08T07:00:00Z",
                                "updated_at": "2026-12-08T08:00:00Z",
                                "device_model": {
                                  "model_id": "mdl-ip14p",
                                  "device_type": "SMARTPHONE",
                                  "brand": "Apple",
                                  "model_name": "iPhone 14 Pro",
                                  "storage_capacity": "256GB",
                                  "base_market_price": "15000000.00"
                                },
                                "images": [],
                                "latest_inspection": {
                                  "record_id": "rec-ref-01",
                                  "technician_id": "usr-tech-01",
                                  "overall_score": 88,
                                  "overall_grade": "B",
                                  "total_replacement_cost": "650000.00",
                                  "suggested_price": "12550000.00",
                                  "is_locked": false,
                                  "created_at": "2026-12-08T07:30:00Z"
                                },
                                "replacements": [
                                  {
                                    "replacement_id": "rep-01",
                                    "record_id": "rec-ref-01",
                                    "part_id": "part-bat-01",
                                    "part_code": "BAT-IP14P-OEM",
                                    "part_name": "Pin iPhone 14 Pro OEM",
                                    "criteria_id": "CK08",
                                    "quantity": 1,
                                    "unit_cost_snapshot": "650000.00",
                                    "approved_by": "usr-admin-01",
                                    "replaced_by": null,
                                    "replaced_at": "2026-12-08T08:00:00Z"
                                  }
                                ]
                              }
                            }
                            """.trimIndent(),
                        )
                    request.path == "/api/v1/inspections/rec-ref-01/complete-refurbish" -> {
                        completeBodies += request.body.readUtf8()
                        MockResponse()
                            .setResponseCode(200)
                            .setBody(
                                """
                                {
                                  "success": true,
                                  "code": 200,
                                  "message": "Đã xác nhận hoàn tất thay linh kiện",
                                  "data": {
                                    "record_id": "rec-ref-01",
                                    "device_id": "dev-ref-01",
                                    "receipt_code": "REC-20261208-0010",
                                    "imei_1": "353912345678910",
                                    "device_status": "REFURBISHING",
                                    "previous_overall_score": 88,
                                    "overall_score": 96,
                                    "restored_points": 8,
                                    "previous_overall_grade": "B",
                                    "overall_grade": "B",
                                    "total_replacements": 1,
                                    "completed_replacements": 1,
                                    "pending_replacements": 0,
                                    "is_refurbish_completed": true,
                                    "ready_for_lock": true,
                                    "restored_criteria_ids": ["CK08"],
                                    "items": [
                                      {
                                        "replacement_id": "rep-01",
                                        "criteria_id": "CK08",
                                        "part_id": "part-bat-01",
                                        "part_code": "BAT-IP14P-OEM",
                                        "part_name": "Pin iPhone 14 Pro OEM",
                                        "category": "PIN",
                                        "quantity": 1,
                                        "unit_cost_snapshot": "650000.00",
                                        "approved_by": "usr-admin-01",
                                        "replaced_by": "usr-tech-01",
                                        "replaced_by_name": "Kỹ thuật viên Kiểm định",
                                        "replaced_at": "2026-12-08T08:15:00Z",
                                        "is_completed": true,
                                        "completed_in_this_request": true
                                      }
                                    ],
                                    "next_step_hint": "Sẵn sàng khóa hồ sơ"
                                  }
                                }
                                """.trimIndent(),
                            )
                    }
                    else -> MockResponse().setResponseCode(404)
                }
            }
        }

        val vm = RefurbishViewModel(
            deviceRepository = deviceRepository,
            inspectionRepository = inspectionRepository,
        )
        vm.ensureLoaded()
        awaitCondition { vm.uiState.value.devices.size == 1 && !vm.uiState.value.isLoading }

        vm.openDeviceSheet(vm.uiState.value.devices.first())
        awaitCondition { !vm.uiState.value.isLoadingDetail && vm.uiState.value.activeDeviceDetail != null }

        assertEquals(1, vm.uiState.value.pendingReplacements.size)
        assertTrue("rep-01" in vm.uiState.value.selectedReplacementIds)

        vm.onCompletionNoteChange("Đã thay pin mới, đo sạc đạt 100%")
        vm.requestConfirmComplete()
        assertTrue(vm.uiState.value.showConfirmCompleteDialog)

        vm.submitCompleteRefurbish()
        awaitCondition { vm.uiState.value.completionResult != null && !vm.uiState.value.isSubmittingCompletion }

        val result = vm.uiState.value.completionResult
        assertNotNull(result)
        assertEquals(88, result?.previousOverallScore)
        assertEquals(96, result?.overallScore)
        assertEquals(8, result?.restoredPoints)
        assertEquals("B", result?.overallGrade)
        assertTrue(result?.readyForLock == true)
        assertTrue(vm.uiState.value.pendingReplacements.isEmpty())
        assertEquals(0, vm.uiState.value.actionableCount)
        assertTrue(vm.uiState.value.progressByDeviceId["dev-ref-01"]?.isAllCompleted == true)
        assertTrue(completeBodies.firstOrNull().orEmpty().contains("Đã thay pin mới, đo sạc đạt 100%"))
    }

    @Test
    fun test_refurbish_progressCache_isolatesSingleDeviceFailure_andReusesCacheSignature() {
        val detailRequestCounts = java.util.concurrent.ConcurrentHashMap<String, Int>()
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                val path = request.path.orEmpty()
                return when {
                    path.startsWith("/api/v1/devices?") && path.contains("status=REFURBISHING") -> MockResponse()
                        .setResponseCode(200)
                        .setBody(
                            """
                            {
                              "success": true,
                              "code": 200,
                              "message": "OK",
                              "data": {
                                "items": [
                                  {
                                    "device_id": "dev-done-01",
                                    "receipt_code": "REC-20261208-0101",
                                    "model_id": "mdl-ip14p",
                                    "imei_1": "353912345678101",
                                    "status": "REFURBISHING",
                                    "has_required_images": true,
                                    "ready_for_inspection_queue": false,
                                    "latest_grade": "B",
                                    "latest_score": 97,
                                    "replacement_count": 1,
                                    "created_at": "2026-12-08T07:00:00Z",
                                    "updated_at": "2026-12-08T08:00:00Z",
                                    "device_model": {
                                      "model_id": "mdl-ip14p",
                                      "device_type": "SMARTPHONE",
                                      "brand": "Apple",
                                      "model_name": "iPhone 14 Pro",
                                      "storage_capacity": "256GB",
                                      "base_market_price": "15000000.00"
                                    }
                                  },
                                  {
                                    "device_id": "dev-pending-02",
                                    "receipt_code": "REC-20261208-0102",
                                    "model_id": "mdl-ip14p",
                                    "imei_1": "353912345678102",
                                    "status": "REFURBISHING",
                                    "has_required_images": true,
                                    "ready_for_inspection_queue": false,
                                    "latest_grade": "B",
                                    "latest_score": 88,
                                    "replacement_count": 2,
                                    "created_at": "2026-12-08T07:10:00Z",
                                    "updated_at": "2026-12-08T08:10:00Z",
                                    "device_model": {
                                      "model_id": "mdl-ip14p",
                                      "device_type": "SMARTPHONE",
                                      "brand": "Apple",
                                      "model_name": "iPhone 14 Pro",
                                      "storage_capacity": "256GB",
                                      "base_market_price": "15000000.00"
                                    }
                                  },
                                  {
                                    "device_id": "dev-broken-03",
                                    "receipt_code": "REC-20261208-0103",
                                    "model_id": "mdl-ip14p",
                                    "imei_1": "353912345678103",
                                    "status": "REFURBISHING",
                                    "has_required_images": true,
                                    "ready_for_inspection_queue": false,
                                    "latest_grade": "C",
                                    "latest_score": 76,
                                    "replacement_count": 1,
                                    "created_at": "2026-12-08T07:20:00Z",
                                    "updated_at": "2026-12-08T08:20:00Z",
                                    "device_model": {
                                      "model_id": "mdl-ip14p",
                                      "device_type": "SMARTPHONE",
                                      "brand": "Apple",
                                      "model_name": "iPhone 14 Pro",
                                      "storage_capacity": "256GB",
                                      "base_market_price": "15000000.00"
                                    }
                                  }
                                ],
                                "total": 3,
                                "page": 1,
                                "page_size": 20,
                                "total_pages": 1
                              }
                            }
                            """.trimIndent(),
                        )
                    path == "/api/v1/devices/dev-done-01" -> {
                        detailRequestCounts.merge("dev-done-01", 1, Int::plus)
                        MockResponse()
                            .setResponseCode(200)
                            .setBody(
                                """
                                {
                                  "success": true,
                                  "code": 200,
                                  "message": "OK",
                                  "data": {
                                    "device_id": "dev-done-01",
                                    "receipt_code": "REC-20261208-0101",
                                    "model_id": "mdl-ip14p",
                                    "imei_1": "353912345678101",
                                    "status": "REFURBISHING",
                                    "has_required_images": true,
                                    "ready_for_inspection_queue": false,
                                    "uploaded_required_image_types": ["FRONT", "BACK", "LEFT_EDGE", "RIGHT_EDGE"],
                                    "missing_image_types": [],
                                    "total_images": 4,
                                    "created_at": "2026-12-08T07:00:00Z",
                                    "updated_at": "2026-12-08T08:00:00Z",
                                    "device_model": {
                                      "model_id": "mdl-ip14p",
                                      "device_type": "SMARTPHONE",
                                      "brand": "Apple",
                                      "model_name": "iPhone 14 Pro",
                                      "storage_capacity": "256GB",
                                      "base_market_price": "15000000.00"
                                    },
                                    "images": [],
                                    "latest_inspection": {
                                      "record_id": "rec-done-01",
                                      "technician_id": "usr-tech-01",
                                      "overall_score": 97,
                                      "overall_grade": "B",
                                      "total_replacement_cost": "650000.00",
                                      "suggested_price": "13900000.00",
                                      "is_locked": false,
                                      "created_at": "2026-12-08T07:30:00Z"
                                    },
                                    "replacements": [
                                      {
                                        "replacement_id": "rep-done-01",
                                        "record_id": "rec-done-01",
                                        "part_id": "part-bat-01",
                                        "part_code": "BAT-IP14P-OEM",
                                        "part_name": "Pin iPhone 14 Pro OEM",
                                        "criteria_id": "CK08",
                                        "quantity": 1,
                                        "unit_cost_snapshot": "650000.00",
                                        "approved_by": "usr-admin-01",
                                        "replaced_by": "usr-tech-01",
                                        "replaced_by_name": "Kỹ thuật viên Kiểm định",
                                        "replaced_at": "2026-12-08T08:00:00Z"
                                      }
                                    ]
                                  }
                                }
                                """.trimIndent(),
                            )
                    }
                    path == "/api/v1/devices/dev-pending-02" -> {
                        detailRequestCounts.merge("dev-pending-02", 1, Int::plus)
                        MockResponse()
                            .setResponseCode(200)
                            .setBody(
                                """
                                {
                                  "success": true,
                                  "code": 200,
                                  "message": "OK",
                                  "data": {
                                    "device_id": "dev-pending-02",
                                    "receipt_code": "REC-20261208-0102",
                                    "model_id": "mdl-ip14p",
                                    "imei_1": "353912345678102",
                                    "status": "REFURBISHING",
                                    "has_required_images": true,
                                    "ready_for_inspection_queue": false,
                                    "uploaded_required_image_types": ["FRONT", "BACK", "LEFT_EDGE", "RIGHT_EDGE"],
                                    "missing_image_types": [],
                                    "total_images": 4,
                                    "created_at": "2026-12-08T07:10:00Z",
                                    "updated_at": "2026-12-08T08:10:00Z",
                                    "device_model": {
                                      "model_id": "mdl-ip14p",
                                      "device_type": "SMARTPHONE",
                                      "brand": "Apple",
                                      "model_name": "iPhone 14 Pro",
                                      "storage_capacity": "256GB",
                                      "base_market_price": "15000000.00"
                                    },
                                    "images": [],
                                    "latest_inspection": {
                                      "record_id": "rec-pending-02",
                                      "technician_id": "usr-tech-01",
                                      "overall_score": 88,
                                      "overall_grade": "B",
                                      "total_replacement_cost": "1300000.00",
                                      "suggested_price": "11900000.00",
                                      "is_locked": false,
                                      "created_at": "2026-12-08T07:40:00Z"
                                    },
                                    "replacements": [
                                      {
                                        "replacement_id": "rep-pend-01",
                                        "record_id": "rec-pending-02",
                                        "part_id": "part-bat-01",
                                        "part_code": "BAT-IP14P-OEM",
                                        "part_name": "Pin iPhone 14 Pro OEM",
                                        "criteria_id": "CK08",
                                        "quantity": 2,
                                        "unit_cost_snapshot": "650000.00",
                                        "approved_by": "usr-admin-01",
                                        "replaced_by": null,
                                        "replaced_at": "2026-12-08T08:10:00Z"
                                      }
                                    ]
                                  }
                                }
                                """.trimIndent(),
                            )
                    }
                    path == "/api/v1/devices/dev-broken-03" -> {
                        detailRequestCounts.merge("dev-broken-03", 1, Int::plus)
                        MockResponse().setResponseCode(500).setBody("""{"success":false,"code":500,"message":"Internal Error"}""")
                    }
                    else -> MockResponse().setResponseCode(404)
                }
            }
        }

        val vm = RefurbishViewModel(
            deviceRepository = deviceRepository,
            inspectionRepository = inspectionRepository,
        )
        vm.ensureLoaded()
        awaitCondition {
            vm.uiState.value.devices.size == 3 &&
                vm.uiState.value.progressByDeviceId.containsKey("dev-done-01") &&
                vm.uiState.value.progressByDeviceId.containsKey("dev-pending-02")
        }

        // Lỗi 500 của dev-broken-03 không làm hỏng danh sách hoặc tạo errorMessage
        assertNull(vm.uiState.value.errorMessage)
        assertEquals(3, vm.uiState.value.devices.size)
        assertTrue(vm.uiState.value.progressByDeviceId["dev-done-01"]?.isAllCompleted == true)
        assertEquals(2, vm.uiState.value.progressByDeviceId["dev-pending-02"]?.pendingReplacements)
        assertFalse(vm.uiState.value.progressByDeviceId.containsKey("dev-broken-03"))
        // 3 thiết bị tổng cộng trừ 1 thiết bị đã xong (dev-done-01) -> badge actionableCount = 2
        assertEquals(2, vm.uiState.value.actionableCount)

        // Tải lại không forceRefresh với cùng updated_at -> tái sử dụng cache, không gọi lại 2 máy đã có
        vm.loadDevices(isRefresh = false)
        awaitCondition { !vm.uiState.value.isLoading }
        assertEquals(1, detailRequestCounts["dev-done-01"])
        assertEquals(1, detailRequestCounts["dev-pending-02"])
    }

    @Test
    fun test_warranty_repairingTicket_requiresExplicitSelection_andEnforcesMinNoteLengthConstant() {
        val vm = WarrantyViewModel(warrantyRepository)
        val repairingTicket = com.hienvla05.deviceinspection.data.remote.dto.WarrantyTicketItemDto(
            ticketId = "wt-rep-const-01",
            ticketCode = "WAR-20261208-0500",
            deviceId = "dev-w-500",
            receiptCode = "REC-20261208-0500",
            imei1 = "353912345678500",
            deviceStatus = "IN_WARRANTY",
            deviceModel = com.hienvla05.deviceinspection.data.remote.dto.DeviceModelSummaryDto(
                modelId = "mdl-ip14p",
                deviceType = "SMARTPHONE",
                brand = "Apple",
                modelName = "iPhone 14 Pro",
                storageCapacity = "256GB",
                baseMarketPrice = "15000000.00",
            ),
            invoiceId = "inv-500",
            invoiceCode = "INV-20261208-0500",
            warrantyMonths = 6,
            warrantyStartDate = "2026-12-08",
            warrantyEndDate = "2027-06-08",
            isWithinWarranty = true,
            buyer = com.hienvla05.deviceinspection.data.remote.dto.MaskedSellerDto(
                customerId = "cus-500",
                fullName = "Vũ Hoàng Nam",
                customerType = "BUYER",
                maskedPhoneNumber = "******5500",
            ),
            receivedBy = "usr-sales-01",
            technicianId = "usr-tech-01",
            issueDescription = "Mất rung khi có cuộc gọi đến",
            ticketStatus = "REPAIRING",
            createdAt = "2026-12-08T08:00:00Z",
            allowedNextStatuses = listOf("COMPLETED", "REJECTED"),
        )

        vm.openTicketSheet(repairingTicket)
        assertNull(vm.uiState.value.selectedTargetStatus)

        // Bấm xác nhận khi chưa chọn kết quả -> báo lỗi yêu cầu chọn
        vm.requestSubmitStatusUpdate()
        assertNotNull(vm.uiState.value.noteValidationError)
        assertFalse(vm.uiState.value.showCloseConfirmDialog)

        // Chọn COMPLETED nhưng nhập chuỗi ngắn hơn MIN_WARRANTY_CLOSING_NOTE_LENGTH đúng 1 ký tự
        vm.selectTargetStatus("COMPLETED")
        val tooShort = "a".repeat(MIN_WARRANTY_CLOSING_NOTE_LENGTH - 1)
        vm.onResolutionNoteChange(tooShort)
        vm.requestSubmitStatusUpdate()
        assertNotNull(vm.uiState.value.noteValidationError)
        assertFalse(vm.uiState.value.showCloseConfirmDialog)

        // Nhập đúng bằng MIN_WARRANTY_CLOSING_NOTE_LENGTH ký tự -> hợp lệ, mở dialog xác nhận 2 bước
        val exactMin = "a".repeat(MIN_WARRANTY_CLOSING_NOTE_LENGTH)
        vm.onResolutionNoteChange(exactMin)
        vm.requestSubmitStatusUpdate()
        assertNull(vm.uiState.value.noteValidationError)
        assertTrue(vm.uiState.value.showCloseConfirmDialog)
    }

    @Test
    fun test_rdl_08_us_003_tc_01_warranty_claim_diagnosing_repairing_completed() {
        var currentStatus = "RECEIVED"
        var assignedTechId: String? = null
        var assignedTechName: String? = null
        var currentNote: String? = null
        val patchBodies = CopyOnWriteArrayList<String>()

        fun ticketJson(): String {
            val allowed = when (currentStatus) {
                "RECEIVED" -> """["DIAGNOSING","REJECTED"]"""
                "DIAGNOSING" -> """["REPAIRING","COMPLETED","REJECTED"]"""
                "REPAIRING" -> """["COMPLETED","REJECTED"]"""
                else -> "[]"
            }
            val techIdJson = assignedTechId?.let { "\"$it\"" } ?: "null"
            val techNameJson = assignedTechName?.let { "\"$it\"" } ?: "null"
            val noteJson = currentNote?.let { "\"$it\"" } ?: "null"
            val closedAtJson = if (currentStatus == "COMPLETED" || currentStatus == "REJECTED") {
                "\"2026-12-08T09:00:00Z\""
            } else {
                "null"
            }
            val devStatus = if (currentStatus == "COMPLETED" || currentStatus == "REJECTED") {
                "SOLD"
            } else {
                "IN_WARRANTY"
            }
            return """
                {
                  "ticket_id": "wt-01",
                  "ticket_code": "WAR-20261208-0001",
                  "device_id": "dev-w-01",
                  "receipt_code": "REC-20261208-0020",
                  "imei_1": "353912345678920",
                  "device_status": "$devStatus",
                  "device_model": {
                    "model_id": "mdl-ip14p",
                    "device_type": "SMARTPHONE",
                    "brand": "Apple",
                    "model_name": "iPhone 14 Pro",
                    "storage_capacity": "256GB",
                    "base_market_price": "15000000.00"
                  },
                  "invoice_id": "inv-01",
                  "invoice_code": "INV-20261208-0001",
                  "warranty_months": 6,
                  "warranty_start_date": "2026-12-08",
                  "warranty_end_date": "2027-06-08",
                  "is_within_warranty": true,
                  "buyer": {
                    "customer_id": "cus-01",
                    "full_name": "Trần Minh Quân",
                    "customer_type": "BUYER",
                    "masked_phone_number": "******4567"
                  },
                  "received_by": "usr-sales-01",
                  "technician_id": $techIdJson,
                  "technician_name": $techNameJson,
                  "issue_description": "Loa ngoài bị rè khi gọi điện",
                  "ticket_status": "$currentStatus",
                  "resolution_note": $noteJson,
                  "created_at": "2026-12-08T08:00:00Z",
                  "closed_at": $closedAtJson,
                  "allowed_next_statuses": $allowed
                }
            """.trimIndent()
        }

        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                return when {
                    request.path?.startsWith("/api/v1/warranties/tickets?") == true -> {
                        val itemsJson = if (currentStatus == "COMPLETED") "[]" else "[${ticketJson()}]"
                        val openCount = if (currentStatus == "COMPLETED") 0 else 1
                        val unassigned = if (assignedTechId == null && currentStatus != "COMPLETED") 1 else 0
                        MockResponse()
                            .setResponseCode(200)
                            .setBody(
                                """
                                {
                                  "success": true,
                                  "code": 200,
                                  "message": "OK",
                                  "data": {
                                    "total": $openCount,
                                    "all_total": 1,
                                    "status_counts": {"$currentStatus": 1},
                                    "open_count": $openCount,
                                    "unassigned_count": $unassigned,
                                    "page": 1,
                                    "page_size": 20,
                                    "total_pages": 1,
                                    "items": $itemsJson
                                  }
                                }
                                """.trimIndent(),
                            )
                    }
                    request.path == "/api/v1/warranties/tickets/wt-01/status" && request.method == "PATCH" -> {
                        val body = request.body.readUtf8()
                        patchBodies += body
                        when {
                            body.contains("\"DIAGNOSING\"") -> {
                                currentStatus = "DIAGNOSING"
                                assignedTechId = "usr-tech-01"
                                assignedTechName = "Kỹ thuật viên Kiểm định"
                            }
                            body.contains("\"REPAIRING\"") -> {
                                currentStatus = "REPAIRING"
                            }
                            body.contains("\"COMPLETED\"") -> {
                                currentStatus = "COMPLETED"
                                currentNote = "Đã thay loa ngoài bảo hành miễn phí đạt chuẩn"
                            }
                        }
                        MockResponse()
                            .setResponseCode(200)
                            .setBody("""{"success":true,"code":200,"message":"OK","data":${ticketJson()}}""")
                    }
                    else -> MockResponse().setResponseCode(404)
                }
            }
        }

        val vm = WarrantyViewModel(warrantyRepository)
        vm.ensureLoaded()
        awaitCondition { vm.uiState.value.tickets.size == 1 && !vm.uiState.value.isLoading }

        assertEquals(1, vm.uiState.value.unassignedCount)

        // Mở phiếu RECEIVED chưa phân công -> tự chọn bước tiếp theo là DIAGNOSING
        vm.openTicketSheet(vm.uiState.value.tickets.first())
        assertEquals("DIAGNOSING", vm.uiState.value.selectedTargetStatus)

        // Bấm nhận kiểm tra -> tự gán technician_id
        vm.requestSubmitStatusUpdate()
        awaitCondition {
            vm.uiState.value.activeTicket?.ticketStatus == "DIAGNOSING" &&
                !vm.uiState.value.isUpdatingStatus
        }
        assertEquals("usr-tech-01", vm.uiState.value.activeTicket?.technicianId)
        assertEquals("REPAIRING", vm.uiState.value.selectedTargetStatus)

        // Chuyển sang REPAIRING -> KHÔNG tự chọn sẵn COMPLETED (bắt buộc KTV chọn chủ động)
        vm.requestSubmitStatusUpdate()
        awaitCondition {
            vm.uiState.value.activeTicket?.ticketStatus == "REPAIRING" &&
                !vm.uiState.value.isUpdatingStatus
        }
        assertNull(vm.uiState.value.selectedTargetStatus)

        // KTV chủ động chọn COMPLETED; biên bản dưới ngưỡng MIN_WARRANTY_CLOSING_NOTE_LENGTH (15 ký tự) bị chặn
        vm.selectTargetStatus("COMPLETED")
        vm.onResolutionNoteChange("Đã thay loa")
        vm.requestSubmitStatusUpdate()
        assertNotNull(vm.uiState.value.noteValidationError)
        assertFalse(vm.uiState.value.showCloseConfirmDialog)

        // Nhập đủ ghi chú -> hiện hộp thoại xác nhận -> hoàn tất trả máy về SOLD
        vm.onResolutionNoteChange("Đã thay loa ngoài bảo hành miễn phí đạt chuẩn")
        vm.requestSubmitStatusUpdate()
        assertTrue(vm.uiState.value.showCloseConfirmDialog)

        vm.confirmCloseTicket()
        awaitCondition {
            vm.uiState.value.activeTicket == null &&
                vm.uiState.value.openCount == 0 &&
                !vm.uiState.value.isUpdatingStatus
        }

        assertEquals(3, patchBodies.size)
        assertTrue(vm.uiState.value.snackbarMessage.orEmpty().contains("trạng thái đã bán"))
    }

    @Test
    fun test_rdl_08_us_003_tc_02_warranty_reject_user_damage_requires_note_and_closes() {
        val patchBodies = CopyOnWriteArrayList<String>()
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                return when {
                    request.path?.startsWith("/api/v1/warranties/tickets?") == true -> MockResponse()
                        .setResponseCode(200)
                        .setBody(
                            """
                            {
                              "success": true,
                              "code": 200,
                              "message": "OK",
                              "data": {
                                "total": 1,
                                "all_total": 1,
                                "status_counts": {"DIAGNOSING": 1},
                                "open_count": 1,
                                "unassigned_count": 0,
                                "page": 1,
                                "page_size": 20,
                                "total_pages": 1,
                                "items": [
                                  {
                                    "ticket_id": "wt-rej-01",
                                    "ticket_code": "WAR-20261208-0002",
                                    "device_id": "dev-w-02",
                                    "receipt_code": "REC-20261208-0021",
                                    "imei_1": "353912345678921",
                                    "device_status": "IN_WARRANTY",
                                    "device_model": {
                                      "model_id": "mdl-s23u",
                                      "device_type": "SMARTPHONE",
                                      "brand": "Samsung",
                                      "model_name": "Galaxy S23 Ultra",
                                      "storage_capacity": "256GB",
                                      "base_market_price": "16000000.00"
                                    },
                                    "invoice_id": "inv-02",
                                    "invoice_code": "INV-20261208-0002",
                                    "warranty_months": 12,
                                    "warranty_start_date": "2026-12-08",
                                    "warranty_end_date": "2027-12-08",
                                    "is_within_warranty": true,
                                    "buyer": {
                                      "customer_id": "cus-02",
                                      "full_name": "Lê Thu Hà",
                                      "customer_type": "BUYER",
                                      "masked_phone_number": "******8899"
                                    },
                                    "received_by": "usr-sales-01",
                                    "technician_id": "usr-tech-01",
                                    "technician_name": "Kỹ thuật viên Kiểm định",
                                    "issue_description": "Máy sập nguồn đột ngột",
                                    "ticket_status": "DIAGNOSING",
                                    "created_at": "2026-12-08T08:30:00Z",
                                    "allowed_next_statuses": ["REPAIRING", "COMPLETED", "REJECTED"]
                                  }
                                ]
                              }
                            }
                            """.trimIndent(),
                        )
                    request.path == "/api/v1/warranties/tickets/wt-rej-01/status" -> {
                        patchBodies += request.body.readUtf8()
                        MockResponse()
                            .setResponseCode(200)
                            .setBody(
                                """
                                {
                                  "success": true,
                                  "code": 200,
                                  "message": "OK",
                                  "data": {
                                    "ticket_id": "wt-rej-01",
                                    "ticket_code": "WAR-20261208-0002",
                                    "device_id": "dev-w-02",
                                    "receipt_code": "REC-20261208-0021",
                                    "imei_1": "353912345678921",
                                    "device_status": "SOLD",
                                    "device_model": {
                                      "model_id": "mdl-s23u",
                                      "device_type": "SMARTPHONE",
                                      "brand": "Samsung",
                                      "model_name": "Galaxy S23 Ultra",
                                      "storage_capacity": "256GB",
                                      "base_market_price": "16000000.00"
                                    },
                                    "invoice_id": "inv-02",
                                    "invoice_code": "INV-20261208-0002",
                                    "warranty_months": 12,
                                    "warranty_start_date": "2026-12-08",
                                    "warranty_end_date": "2027-12-08",
                                    "is_within_warranty": true,
                                    "buyer": {
                                      "customer_id": "cus-02",
                                      "full_name": "Lê Thu Hà",
                                      "customer_type": "BUYER",
                                      "masked_phone_number": "******8899"
                                    },
                                    "received_by": "usr-sales-01",
                                    "technician_id": "usr-tech-01",
                                    "technician_name": "Kỹ thuật viên Kiểm định",
                                    "issue_description": "Máy sập nguồn đột ngột",
                                    "ticket_status": "REJECTED",
                                    "resolution_note": "Máy có dấu hiệu vào nước làm oxy hóa bo mạch",
                                    "created_at": "2026-12-08T08:30:00Z",
                                    "closed_at": "2026-12-08T09:15:00Z",
                                    "allowed_next_statuses": []
                                  }
                                }
                                """.trimIndent(),
                            )
                    }
                    else -> MockResponse().setResponseCode(404)
                }
            }
        }

        val vm = WarrantyViewModel(warrantyRepository)
        vm.ensureLoaded()
        awaitCondition { vm.uiState.value.tickets.size == 1 && !vm.uiState.value.isLoading }

        vm.openTicketSheet(vm.uiState.value.tickets.first())
        vm.selectTargetStatus("REJECTED")
        vm.onResolutionNoteChange("")
        vm.requestSubmitStatusUpdate()
        assertNotNull(vm.uiState.value.noteValidationError)

        vm.onResolutionNoteChange("Máy có dấu hiệu vào nước làm oxy hóa bo mạch")
        vm.requestSubmitStatusUpdate()
        assertTrue(vm.uiState.value.showCloseConfirmDialog)

        vm.confirmCloseTicket()
        awaitCondition { vm.uiState.value.activeTicket == null && !vm.uiState.value.isUpdatingStatus }

        val sent = patchBodies.firstOrNull().orEmpty()
        assertTrue(sent.contains("\"ticket_status\":\"REJECTED\""))
        assertTrue(sent.contains("vào nước"))
        assertTrue(vm.uiState.value.snackbarMessage.orEmpty().contains("từ chối bảo hành"))
    }

    @Test
    fun test_and_017_warranty_409_conflict_humanized_without_internal_codes() {
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                return when {
                    request.path?.startsWith("/api/v1/warranties/tickets?") == true -> MockResponse()
                        .setResponseCode(200)
                        .setBody(
                            """
                            {
                              "success": true,
                              "code": 200,
                              "message": "OK",
                              "data": {
                                "total": 1,
                                "all_total": 1,
                                "status_counts": {"RECEIVED": 1},
                                "open_count": 1,
                                "unassigned_count": 1,
                                "page": 1,
                                "page_size": 20,
                                "total_pages": 1,
                                "items": [
                                  {
                                    "ticket_id": "wt-race-01",
                                    "ticket_code": "WAR-20261208-0099",
                                    "device_id": "dev-w-99",
                                    "receipt_code": "REC-20261208-0099",
                                    "imei_1": "353912345678999",
                                    "device_status": "IN_WARRANTY",
                                    "device_model": {
                                      "model_id": "mdl-ip14p",
                                      "device_type": "SMARTPHONE",
                                      "brand": "Apple",
                                      "model_name": "iPhone 14 Pro",
                                      "storage_capacity": "256GB",
                                      "base_market_price": "15000000.00"
                                    },
                                    "invoice_id": "inv-99",
                                    "invoice_code": "INV-20261208-0099",
                                    "warranty_months": 6,
                                    "warranty_start_date": "2026-12-08",
                                    "warranty_end_date": "2027-06-08",
                                    "is_within_warranty": true,
                                    "buyer": {
                                      "customer_id": "cus-99",
                                      "full_name": "Phạm Đức Anh",
                                      "customer_type": "BUYER",
                                      "masked_phone_number": "******1122"
                                    },
                                    "received_by": "usr-sales-01",
                                    "technician_id": null,
                                    "issue_description": "Cổng sạc chập chờn",
                                    "ticket_status": "RECEIVED",
                                    "created_at": "2026-12-08T08:40:00Z",
                                    "allowed_next_statuses": ["DIAGNOSING", "REJECTED"]
                                  }
                                ]
                              }
                            }
                            """.trimIndent(),
                        )
                    request.path == "/api/v1/warranties/tickets/wt-race-01/status" -> MockResponse()
                        .setResponseCode(409)
                        .setBody(
                            """
                            {
                              "success": false,
                              "code": 409,
                              "message": "Phiếu đã được TECHNICIAN khác chuyển sang DIAGNOSING (TR-08, HTTP 409)",
                              "errors": []
                            }
                            """.trimIndent(),
                        )
                    else -> MockResponse().setResponseCode(404)
                }
            }
        }

        val vm = WarrantyViewModel(warrantyRepository)
        vm.ensureLoaded()
        awaitCondition { vm.uiState.value.tickets.size == 1 && !vm.uiState.value.isLoading }

        vm.openTicketSheet(vm.uiState.value.tickets.first())
        vm.requestSubmitStatusUpdate()
        awaitCondition { !vm.uiState.value.isUpdatingStatus && !vm.uiState.value.snackbarMessage.isNullOrBlank() }

        val msg = vm.uiState.value.snackbarMessage.orEmpty()
        assertTrue(msg.contains("Kỹ thuật viên"))
        assertTrue(msg.contains("Đang kiểm tra lỗi"))
        assertFalse(msg.contains("TECHNICIAN"))
        assertFalse(msg.contains("DIAGNOSING"))
        assertFalse(msg.contains("TR-08"))
        assertFalse(msg.contains("HTTP 409"))
    }
}

private class RefurbishWarrantyTestTokenStorage(
    initialBaseUrl: String,
) : TokenStorage {
    private val tokenState = MutableStateFlow<String?>("jwt.tech.rw.test")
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
        baseUrlState.value = baseUrl
    }
    override suspend fun clearSession() {
        tokenState.value = null
        userState.value = null
    }
}

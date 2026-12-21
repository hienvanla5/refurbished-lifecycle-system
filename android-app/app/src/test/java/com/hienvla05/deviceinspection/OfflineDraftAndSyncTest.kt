package com.hienvla05.deviceinspection

import com.hienvla05.deviceinspection.data.local.TokenStorage
import com.hienvla05.deviceinspection.data.local.db.DraftSyncStatus
import com.hienvla05.deviceinspection.data.local.db.InMemoryInspectionDraftStore
import com.hienvla05.deviceinspection.data.media.DefectPhotoCompressor
import com.hienvla05.deviceinspection.data.remote.RetrofitClientFactory
import com.hienvla05.deviceinspection.data.remote.dto.AuthenticatedUserDto
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.data.repository.InMemoryInspectionCatalogCache
import com.hienvla05.deviceinspection.data.repository.InspectionRepository
import com.hienvla05.deviceinspection.data.sync.InspectionSyncScheduler
import com.hienvla05.deviceinspection.data.sync.OfflineInspectionSyncEngine
import com.hienvla05.deviceinspection.domain.scoring.InspectionResultStatus
import com.hienvla05.deviceinspection.domain.scoring.OverallGrade
import com.hienvla05.deviceinspection.ui.checklist.InspectionChecklistViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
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
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicInteger

@OptIn(ExperimentalCoroutinesApi::class)
class OfflineDraftAndSyncTest {

    private val mainDispatcher = UnconfinedTestDispatcher()
    private lateinit var server: MockWebServer
    private lateinit var tokenStorage: OfflineTestTokenStorage
    private lateinit var catalogCache: InMemoryInspectionCatalogCache
    private lateinit var draftStore: InMemoryInspectionDraftStore
    private lateinit var deviceRepository: DeviceRepository
    private lateinit var inspectionRepository: InspectionRepository
    private lateinit var fakeScheduler: RecordingSyncScheduler

    @Before
    fun setUp() {
        Dispatchers.setMain(mainDispatcher)
        server = MockWebServer()
        server.start()
        tokenStorage = OfflineTestTokenStorage(server.url("/").toString())
        catalogCache = InMemoryInspectionCatalogCache()
        draftStore = InMemoryInspectionDraftStore()
        fakeScheduler = RecordingSyncScheduler()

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
            catalogCache = catalogCache,
            isPhysicalDeviceProvider = { false },
            devLanUrlProvider = { "" },
            isDebugBuildProvider = { false },
        )
    }

    @After
    fun tearDown() {
        runCatching { server.shutdown() }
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
    fun test_rdl_03_us_003_tc_01_offline_draft_preserves_16_items_suggested_part_and_defect_photo() =
        runBlocking {
            server.dispatcher = buildCatalogOnlineDispatcher()

            val firstVm = InspectionChecklistViewModel(
                deviceId = "dev-offline-01",
                deviceRepository = deviceRepository,
                inspectionRepository = inspectionRepository,
                draftStore = draftStore,
                syncScheduler = fakeScheduler,
            )
            awaitCondition {
                firstVm.uiState.value.totalCount == 25 &&
                    firstVm.uiState.value.compatibleParts.isNotEmpty()
            }

            val originalClientOfflineId = firstVm.uiState.value.clientOfflineId
            val batteryPart = firstVm.uiState.value.compatibleParts.first()

            // Chấm 16 hạng mục (CK01..CK16) trong đó CK01=DEGRADED(4), CK08=FAIL_REPLACE(8) kèm linh kiện đề xuất
            firstVm.selectResultStatus("CK01", InspectionResultStatus.DEGRADED)
            firstVm.updateDeductedPoints("CK01", 4)
            for (idx in 2..16) {
                val code = "CK${idx.toString().padStart(2, '0')}"
                if (code == "CK08") {
                    firstVm.selectResultStatus("CK08", InspectionResultStatus.FAIL_REPLACE)
                    firstVm.updateDeductedPoints("CK08", 8)
                    firstVm.selectSuggestedPartForCriteria("CK08", batteryPart)
                    firstVm.updateNote("CK08", "Pin còn 78%, cần thay mới")
                } else {
                    firstVm.selectResultStatus(code, InspectionResultStatus.PASS)
                }
            }
            // Đợi debounce lưu ghi chú (250ms) ghi xuống draftStore
            awaitCondition {
                runBlocking {
                    val saved = draftStore.getDraft("dev-offline-01")
                    saved != null &&
                        saved.summary.assessedCount == 16 &&
                        saved.details.firstOrNull { it.criteriaId == "CK08" }?.note == "Pin còn 78%, cần thay mới"
                }
            }

            // Giả lập mất mạng đột ngột (chế độ máy bay) và chụp ảnh lỗi
            server.shutdown()
            val tempPhoto = File.createTempFile("offline_ck08_", ".jpg").apply {
                writeBytes(byteArrayOf(0xFF.toByte(), 0xD8.toByte(), 0xFF.toByte(), 0xD9.toByte()))
                deleteOnExit()
            }
            firstVm.attachAndUploadDefectPhoto("CK08", tempPhoto)
            awaitCondition {
                val ck08 = firstVm.uiState.value.items.first { it.criterion.criteriaId == "CK08" }
                !ck08.isUploadingPhoto && ck08.localPhotoPath == tempPhoto.absolutePath
            }
            awaitCondition {
                runBlocking {
                    draftStore.getDraft("dev-offline-01")
                        ?.details
                        ?.firstOrNull { it.criteriaId == "CK08" }
                        ?.localPhotoPath == tempPhoto.absolutePath
                }
            }

            // Ảnh lỗi giữ cục bộ không báo lỗi chặn gửi
            val ck08BeforeClose = firstVm.uiState.value.items.first { it.criterion.criteriaId == "CK08" }
            assertNull(ck08BeforeClose.uploadedImageUrl)
            assertNull(ck08BeforeClose.photoUploadError)

            // Giả lập thoát ứng dụng và mở lại hoàn toàn ngoại tuyến (ViewModel mới, dùng chung draftStore & catalogCache)
            val reopenedVm = InspectionChecklistViewModel(
                deviceId = "dev-offline-01",
                deviceRepository = deviceRepository,
                inspectionRepository = inspectionRepository,
                draftStore = draftStore,
                syncScheduler = fakeScheduler,
            )
            awaitCondition { !reopenedVm.uiState.value.isLoading && reopenedVm.uiState.value.totalCount == 25 }

            val restored = reopenedVm.uiState.value
            assertTrue(restored.isOfflineDraftMode)
            assertEquals(16, restored.assessedCount)
            assertEquals(originalClientOfflineId, restored.clientOfflineId)

            val restoredCk01 = restored.items.first { it.criterion.criteriaId == "CK01" }
            assertEquals(InspectionResultStatus.DEGRADED, restoredCk01.resultStatus)
            assertEquals(4, restoredCk01.deductedPoints)

            val restoredCk08 = restored.items.first { it.criterion.criteriaId == "CK08" }
            assertEquals(InspectionResultStatus.FAIL_REPLACE, restoredCk08.resultStatus)
            assertEquals(8, restoredCk08.deductedPoints)
            assertEquals("part-bat-01", restoredCk08.suggestedPart?.partId)
            assertEquals("Pin còn 78%, cần thay mới", restoredCk08.note)
            assertEquals(tempPhoto.absolutePath, restoredCk08.localPhotoPath)

            // Điểm tạm tính & giá đề xuất vẫn khớp công thức BR-03 (15tr * 0.88 - 650k = 12.550.000)
            assertEquals(88, restored.liveScoring?.overallScore)
            assertEquals(OverallGrade.B, restored.liveScoring?.overallGrade)
            assertEquals(BigDecimal("12550000.00"), restored.liveScoring?.suggestedPrice)
        }

    @Test
    fun test_rdl_03_us_003_tc_02_sync_engine_uploads_photo_then_submits_idempotently_with_same_client_offline_id() =
        runBlocking {
            server.dispatcher = buildCatalogOnlineDispatcher()

            val vm = InspectionChecklistViewModel(
                deviceId = "dev-offline-01",
                deviceRepository = deviceRepository,
                inspectionRepository = inspectionRepository,
                draftStore = draftStore,
                syncScheduler = fakeScheduler,
            )
            awaitCondition {
                vm.uiState.value.totalCount == 25 &&
                    vm.uiState.value.compatibleParts.isNotEmpty()
            }

            val batteryPart = vm.uiState.value.compatibleParts.first()
            vm.selectResultStatus("CK08", InspectionResultStatus.FAIL_REPLACE)
            vm.updateDeductedPoints("CK08", 8)
            vm.selectSuggestedPartForCriteria("CK08", batteryPart)
            vm.confirmFillRemainingAsPass()
            awaitCondition { vm.uiState.value.assessedCount == 25 }

            val expectedOfflineId = vm.uiState.value.clientOfflineId

            // Chuyển sang mất mạng -> chụp ảnh lỗi + bấm gửi phiếu
            server.shutdown()
            val tempPhoto = File.createTempFile("sync_ck08_", ".jpg").apply {
                writeBytes(byteArrayOf(0xFF.toByte(), 0xD8.toByte(), 0xFF.toByte(), 0xD9.toByte()))
                deleteOnExit()
            }
            vm.attachAndUploadDefectPhoto("CK08", tempPhoto)
            awaitCondition {
                val ck08 = vm.uiState.value.items.first { it.criterion.criteriaId == "CK08" }
                !ck08.isUploadingPhoto && ck08.localPhotoPath == tempPhoto.absolutePath
            }

            vm.requestSubmitInspection()
            assertTrue(vm.uiState.value.showConfirmSubmitDialog)
            vm.confirmSubmitInspection()
            awaitCondition { vm.uiState.value.queuedOfflineSync && !vm.uiState.value.isSubmitting }

            // Đưa vào hàng đợi đồng bộ toàn cục (targetDeviceId = null) & giữ nguyên bản nháp PENDING_SYNC (IMP-12)
            assertEquals(1, fakeScheduler.enqueuedDeviceIds.size)
            assertNull(fakeScheduler.enqueuedDeviceIds.first())
            val pendingDraft = draftStore.getDraft("dev-offline-01")
            assertNotNull(pendingDraft)
            assertEquals(DraftSyncStatus.PENDING_SYNC, pendingDraft?.summary?.syncStatus)
            assertEquals(expectedOfflineId, pendingDraft?.summary?.clientOfflineId)

            // Khởi động lại máy chủ (có mạng trở lại) với mạng chập chờn:
            // Lần đồng bộ 1: upload ảnh thành công -> gửi /inspections trả HTTP 503 (lỗi tạm thời)
            // Lần đồng bộ 2: không upload lại ảnh -> gửi /inspections cùng client_offline_id -> 201 idempotent replay!
            val uploadCalls = AtomicInteger(0)
            val submitBodies = mutableListOf<String>()
            val failFirstSubmit = AtomicBoolean(true)

            val onlineServer = MockWebServer()
            onlineServer.dispatcher = object : Dispatcher() {
                override fun dispatch(request: RecordedRequest): MockResponse {
                    return when {
                        request.path?.contains("/devices/dev-offline-01/images") == true -> {
                            uploadCalls.incrementAndGet()
                            MockResponse()
                                .setResponseCode(201)
                                .setBody(
                                    """
                                    {
                                      "success": true,
                                      "code": 201,
                                      "message": "OK",
                                      "data": {
                                        "image": {
                                          "image_id": "img-sync-01",
                                          "device_id": "dev-offline-01",
                                          "image_type": "INSPECTION_DEFECT",
                                          "image_url": "/uploads/defects/dev-offline-01-ck08.jpg",
                                          "uploaded_by": "usr-tech-01",
                                          "created_at": "2026-12-08T08:00:00Z"
                                        },
                                        "device_id": "dev-offline-01",
                                        "status": "INSPECTING",
                                        "has_required_images": true,
                                        "ready_for_inspection_queue": false,
                                        "total_images": 5
                                      }
                                    }
                                    """.trimIndent(),
                                )
                        }
                        request.path == "/api/v1/inspections" && request.method == "POST" -> {
                            submitBodies += request.body.readUtf8()
                            if (failFirstSubmit.compareAndSet(true, false)) {
                                MockResponse()
                                    .setResponseCode(503)
                                    .setBody("""{"success":false,"code":503,"message":"Mạng tạm gián đoạn"}""")
                            } else {
                                MockResponse()
                                    .setResponseCode(201)
                                    .setBody(
                                        """
                                        {
                                          "success": true,
                                          "code": 201,
                                          "message": "Đồng bộ thành công",
                                          "data": {
                                            "record_id": "rec-synced-01",
                                            "device_id": "dev-offline-01",
                                            "receipt_code": "REC-20261208-0001",
                                            "imei_1": "353912345678901",
                                            "device_status": "INSPECTING",
                                            "device_model": {
                                              "model_id": "mdl-ip14p",
                                              "device_type": "SMARTPHONE",
                                              "brand": "Apple",
                                              "model_name": "iPhone 14 Pro",
                                              "storage_capacity": "256GB",
                                              "base_market_price": "15000000.00"
                                            },
                                            "technician_id": "usr-tech-01",
                                            "client_offline_id": "$expectedOfflineId",
                                            "overall_score": 92,
                                            "overall_grade": "B",
                                            "total_replacement_cost": "650000.00",
                                            "suggested_price": "13150000.00",
                                            "is_locked": false,
                                            "is_rejected": false,
                                            "requires_refurbish": true,
                                            "is_idempotent_replay": true,
                                            "details": []
                                          }
                                        }
                                        """.trimIndent(),
                                    )
                            }
                        }
                        else -> MockResponse().setResponseCode(404)
                    }
                }
            }
            onlineServer.start()
            try {
                tokenStorage.saveBaseUrl(onlineServer.url("/").toString())
                val syncEngine = OfflineInspectionSyncEngine(
                    draftStore = draftStore,
                    inspectionRepository = inspectionRepository,
                )

                // Lần chạy 1: upload ảnh thành công & lưu URL, nhưng nộp phiếu gặp 503 -> phải yêu cầu retry
                val firstRun = syncEngine.syncPendingDrafts()
                assertEquals(0, firstRun.syncedCount)
                assertEquals(1, firstRun.retryNeededCount)
                assertTrue(firstRun.shouldRetryWorker)
                assertEquals(1, uploadCalls.get())
                val afterFirstRun = draftStore.getDraft("dev-offline-01")
                assertEquals(DraftSyncStatus.PENDING_SYNC, afterFirstRun?.summary?.syncStatus)
                assertEquals(
                    "/uploads/defects/dev-offline-01-ck08.jpg",
                    afterFirstRun?.details?.first { it.criteriaId == "CK08" }?.uploadedImageUrl,
                )

                // Lần chạy 2: không upload trùng ảnh, gửi cùng client_offline_id -> đồng bộ xong & xóa nháp
                val secondRun = syncEngine.syncPendingDrafts()
                assertEquals(1, secondRun.syncedCount)
                assertFalse(secondRun.shouldRetryWorker)
                assertEquals(1, uploadCalls.get())
                assertEquals(2, submitBodies.size)
                assertTrue(submitBodies[0].contains("\"client_offline_id\":\"$expectedOfflineId\""))
                assertTrue(submitBodies[1].contains("\"client_offline_id\":\"$expectedOfflineId\""))
                assertTrue(submitBodies[1].contains("\"suggested_part_id\":\"part-bat-01\""))
                assertTrue(submitBodies[1].contains("\"evidence_image_url\":\"/uploads/defects/dev-offline-01-ck08.jpg\""))
                assertNull(draftStore.getDraft("dev-offline-01"))
            } finally {
                onlineServer.shutdown()
            }
        }

    @Test
    fun test_and_013_permanent_409_marks_sync_failed_without_infinite_retry() =
        runBlocking {
            server.dispatcher = buildCatalogOnlineDispatcher()
            val vm = InspectionChecklistViewModel(
                deviceId = "dev-offline-01",
                deviceRepository = deviceRepository,
                inspectionRepository = inspectionRepository,
                draftStore = draftStore,
                syncScheduler = fakeScheduler,
            )
            awaitCondition { vm.uiState.value.totalCount == 25 }
            vm.confirmFillRemainingAsPass()
            awaitCondition {
                runBlocking { draftStore.getDraft("dev-offline-01")?.summary?.assessedCount == 25 }
            }

            // Giả lập nháp đang PENDING_SYNC nhưng máy đã chuyển trạng thái trên server (HTTP 409)
            draftStore.updateSyncState(
                deviceId = "dev-offline-01",
                syncStatus = DraftSyncStatus.PENDING_SYNC,
            )
            server.dispatcher = object : Dispatcher() {
                override fun dispatch(request: RecordedRequest): MockResponse {
                    return MockResponse()
                        .setResponseCode(409)
                        .setBody(
                            """
                            {
                              "success": false,
                              "code": 409,
                              "message": "Thiết bị không còn ở trạng thái INSPECTING (HTTP 409)",
                              "errors": []
                            }
                            """.trimIndent(),
                        )
                }
            }

            val syncEngine = OfflineInspectionSyncEngine(
                draftStore = draftStore,
                inspectionRepository = inspectionRepository,
            )
            val summary = syncEngine.syncPendingDrafts()
            assertEquals(0, summary.syncedCount)
            assertEquals(1, summary.permanentFailureCount)
            assertFalse(summary.shouldRetryWorker)

            val failedDraft = draftStore.getDraft("dev-offline-01")
            assertEquals(DraftSyncStatus.SYNC_FAILED, failedDraft?.summary?.syncStatus)
            val errMsg = failedDraft?.summary?.syncErrorMessage.orEmpty()
            assertTrue(errMsg.contains("Đang kiểm định"))
            assertFalse(errMsg.contains("INSPECTING"))
            assertFalse(errMsg.contains("HTTP 409"))
        }

    private fun resolveAppModuleDir(): File {
        val cwd = File(System.getProperty("user.dir") ?: ".").canonicalFile
        val candidates = listOf(cwd, File(cwd, "app"), File(cwd, "android-app/app"))
        return candidates.firstOrNull { dir ->
            File(dir, "build.gradle.kts").isFile && File(dir, "src/main/AndroidManifest.xml").isFile
        } ?: error("Không tìm thấy module android-app/app từ ${cwd.absolutePath}")
    }

    @Test
    fun test_imp_12_two_consecutive_offline_devices_both_sync_without_dropping_first() =
        runBlocking {
            val deviceIds = listOf("dev-offline-a", "dev-offline-b")
            server.dispatcher = object : Dispatcher() {
                override fun dispatch(request: RecordedRequest): MockResponse {
                    val path = request.path.orEmpty()
                    return when {
                        path.startsWith("/api/v1/devices/dev-offline-") -> {
                            val id = path.substringAfter("/api/v1/devices/")
                            MockResponse().setResponseCode(200).setBody(buildDeviceDetailJson(id))
                        }
                        path == "/api/v1/criteria" -> MockResponse().setResponseCode(200).setBody(build25CriteriaJson())
                        path.startsWith("/api/v1/parts") -> MockResponse().setResponseCode(200).setBody(
                            """{"success":true,"code":200,"message":"OK","data":{"items":[],"total":0}}""",
                        )
                        else -> MockResponse().setResponseCode(404)
                    }
                }
            }

            // Lưu offline liên tiếp 2 máy khác nhau
            val vmA = InspectionChecklistViewModel(
                deviceId = deviceIds[0],
                deviceRepository = deviceRepository,
                inspectionRepository = inspectionRepository,
                draftStore = draftStore,
                syncScheduler = fakeScheduler,
            )
            awaitCondition { vmA.uiState.value.totalCount == 25 }
            vmA.confirmFillRemainingAsPass()
            awaitCondition { vmA.uiState.value.assessedCount == 25 }
            val offlineIdA = vmA.uiState.value.clientOfflineId

            val vmB = InspectionChecklistViewModel(
                deviceId = deviceIds[1],
                deviceRepository = deviceRepository,
                inspectionRepository = inspectionRepository,
                draftStore = draftStore,
                syncScheduler = fakeScheduler,
            )
            awaitCondition { vmB.uiState.value.totalCount == 25 }
            vmB.confirmFillRemainingAsPass()
            awaitCondition { vmB.uiState.value.assessedCount == 25 }
            val offlineIdB = vmB.uiState.value.clientOfflineId

            // Ngắt mạng và nộp cả 2 phiếu
            server.shutdown()
            vmA.requestSubmitInspection()
            vmA.confirmSubmitInspection()
            awaitCondition { vmA.uiState.value.queuedOfflineSync && !vmA.uiState.value.isSubmitting }

            vmB.requestSubmitInspection()
            vmB.confirmSubmitInspection()
            awaitCondition { vmB.uiState.value.queuedOfflineSync && !vmB.uiState.value.isSubmitting }

            // Cả 2 lần enqueue đều yêu cầu đồng bộ toàn bộ hàng đợi (null), không khóa vào riêng 1 thiết bị
            assertEquals(listOf<String?>(null, null), fakeScheduler.enqueuedDeviceIds)
            assertEquals(2, draftStore.getDraftsPendingSync().size)

            // Kiểm tra mã nguồn InspectionSyncWorker luôn gọi syncPendingDrafts(targetDeviceId = null)
            val workerSource = File(
                resolveAppModuleDir(),
                "src/main/java/com/hienvla05/deviceinspection/data/sync/InspectionSyncWorker.kt",
            ).readText()
            assertTrue(workerSource.contains("syncPendingDrafts(targetDeviceId = null)"))
            assertTrue(workerSource.contains(".setInputData(workDataOf())"))
            assertFalse(workerSource.contains("KEY_DEVICE_ID to deviceId"))

            // Có mạng trở lại -> đồng bộ 1 lần phải gửi đủ cả 2 máy
            val submittedPayloads = mutableListOf<String>()
            val onlineServer = MockWebServer()
            onlineServer.dispatcher = object : Dispatcher() {
                override fun dispatch(request: RecordedRequest): MockResponse {
                    if (request.path == "/api/v1/inspections" && request.method == "POST") {
                        val body = request.body.readUtf8()
                        submittedPayloads += body
                        val devId = if (body.contains("dev-offline-a")) "dev-offline-a" else "dev-offline-b"
                        val offId = if (body.contains(offlineIdA)) offlineIdA else offlineIdB
                        return MockResponse().setResponseCode(201).setBody(
                            buildInspectionSuccessJson(deviceId = devId, clientOfflineId = offId),
                        )
                    }
                    return MockResponse().setResponseCode(404)
                }
            }
            onlineServer.start()
            try {
                tokenStorage.saveBaseUrl(onlineServer.url("/").toString())
                val syncEngine = OfflineInspectionSyncEngine(
                    draftStore = draftStore,
                    inspectionRepository = inspectionRepository,
                )
                val summary = syncEngine.syncPendingDrafts(targetDeviceId = null)
                assertEquals(2, summary.syncedCount)
                assertEquals(0, summary.retryNeededCount)
                assertEquals(0, summary.permanentFailureCount)
                assertEquals(2, submittedPayloads.size)
                assertTrue(submittedPayloads.any { it.contains("dev-offline-a") && it.contains(offlineIdA) })
                assertTrue(submittedPayloads.any { it.contains("dev-offline-b") && it.contains(offlineIdB) })
                assertNull(draftStore.getDraft("dev-offline-a"))
                assertNull(draftStore.getDraft("dev-offline-b"))
            } finally {
                onlineServer.shutdown()
            }
        }

    @Test
    fun test_imp_13_pending_defect_photos_use_files_dir_and_delete_only_after_submit_success() =
        runBlocking {
            val appDir = resolveAppModuleDir()
            val compressorSource = File(
                appDir,
                "src/main/java/com/hienvla05/deviceinspection/data/media/DefectPhotoCompressor.kt",
            ).readText()
            val filePathsXml = File(appDir, "src/main/res/xml/file_paths.xml").readText()

            assertEquals("pending_defect_photos", DefectPhotoCompressor.PHOTO_DIR_NAME)
            assertTrue(compressorSource.contains("context.filesDir"))
            assertFalse(compressorSource.contains("context.cacheDir"))
            assertTrue(filePathsXml.contains("<files-path"))
            assertTrue(filePathsXml.contains("path=\"pending_defect_photos/\""))
            assertFalse(filePathsXml.contains("<cache-path"))

            // Tạo ảnh lỗi giả lập đúng thư mục files/pending_defect_photos và 1 file ngoài thư mục quản lý
            val tempRoot = java.nio.file.Files.createTempDirectory("imp13_files_").toFile().apply { deleteOnExit() }
            val pendingDir = File(tempRoot, "files/${DefectPhotoCompressor.PHOTO_DIR_NAME}").apply { mkdirs() }
            val managedPhoto = File(pendingDir, "cmp_CK08_imp13.jpg").apply {
                writeBytes(byteArrayOf(0xFF.toByte(), 0xD8.toByte(), 0xFF.toByte(), 0xD9.toByte()))
            }
            val unrelatedPhoto = File(tempRoot, "keep_me.jpg").apply {
                writeBytes(byteArrayOf(1, 2, 3, 4))
            }
            try {
                // Guard không bao giờ xóa file ngoài pending_defect_photos
                assertFalse(DefectPhotoCompressor.deletePendingPhotoIfManaged(unrelatedPhoto.absolutePath))
                assertTrue(unrelatedPhoto.isFile)

                server.dispatcher = buildCatalogOnlineDispatcher()
                val vm = InspectionChecklistViewModel(
                    deviceId = "dev-offline-01",
                    deviceRepository = deviceRepository,
                    inspectionRepository = inspectionRepository,
                    draftStore = draftStore,
                    syncScheduler = fakeScheduler,
                )
                awaitCondition { vm.uiState.value.totalCount == 25 }
                vm.confirmFillRemainingAsPass()
                awaitCondition { vm.uiState.value.assessedCount == 25 }

                server.shutdown()
                vm.attachAndUploadDefectPhoto("CK08", managedPhoto)
                awaitCondition {
                    val item = vm.uiState.value.items.first { it.criterion.criteriaId == "CK08" }
                    !item.isUploadingPhoto && item.localPhotoPath == managedPhoto.absolutePath
                }
                vm.requestSubmitInspection()
                vm.confirmSubmitInspection()
                awaitCondition { vm.uiState.value.queuedOfflineSync && !vm.uiState.value.isSubmitting }

                val failFirstSubmit = AtomicBoolean(true)
                val onlineServer = MockWebServer()
                onlineServer.dispatcher = object : Dispatcher() {
                    override fun dispatch(request: RecordedRequest): MockResponse = when {
                        request.path?.contains("/devices/dev-offline-01/images") == true -> MockResponse()
                            .setResponseCode(201)
                            .setBody(
                                """{"success":true,"code":201,"message":"OK","data":{"image":{"image_id":"img-13","device_id":"dev-offline-01","image_type":"INSPECTION_DEFECT","image_url":"/uploads/defects/ck08.jpg","uploaded_by":"u1","created_at":"2026-12-21T10:00:00Z"},"device_id":"dev-offline-01","status":"INSPECTING","has_required_images":true,"ready_for_inspection_queue":false,"total_images":5}}""",
                            )
                        request.path == "/api/v1/inspections" && request.method == "POST" -> {
                            if (failFirstSubmit.compareAndSet(true, false)) {
                                MockResponse().setResponseCode(503).setBody("""{"success":false,"code":503,"message":"Lỗi tạm"}""")
                            } else {
                                MockResponse().setResponseCode(201).setBody(
                                    buildInspectionSuccessJson("dev-offline-01", vm.uiState.value.clientOfflineId),
                                )
                            }
                        }
                        else -> MockResponse().setResponseCode(404)
                    }
                }
                onlineServer.start()
                try {
                    tokenStorage.saveBaseUrl(onlineServer.url("/").toString())
                    val syncEngine = OfflineInspectionSyncEngine(draftStore, inspectionRepository)

                    // Lần 1: ảnh upload xong nhưng /inspections lỗi 503 -> KHÔNG được xóa ảnh cục bộ
                    val first = syncEngine.syncPendingDrafts(targetDeviceId = null)
                    assertEquals(1, first.retryNeededCount)
                    assertTrue("Phải giữ ảnh cục bộ cho tới khi nộp phiếu thành công", managedPhoto.isFile)

                    // Lần 2: nộp phiếu 201 thành công -> dọn sạch ảnh chờ trong pending_defect_photos
                    val second = syncEngine.syncPendingDrafts(targetDeviceId = null)
                    assertEquals(1, second.syncedCount)
                    assertFalse("Phải xóa ảnh pending sau khi đồng bộ xong", managedPhoto.isFile)
                    assertTrue("Không được chạm file ngoài pending_defect_photos", unrelatedPhoto.isFile)
                } finally {
                    onlineServer.shutdown()
                }
            } finally {
                tempRoot.deleteRecursively()
            }
        }

    private fun buildDeviceDetailJson(deviceId: String): String = """
        {
          "success": true,
          "code": 200,
          "message": "OK",
          "data": {
            "device_id": "$deviceId",
            "receipt_code": "REC-20261221-${if (deviceId.endsWith("-a")) "0001" else "0002"}",
            "model_id": "mdl-ip14p",
            "imei_1": "${if (deviceId.endsWith("-a")) "353912345678901" else "353912345678902"}",
            "status": "INSPECTING",
            "has_required_images": true,
            "ready_for_inspection_queue": false,
            "created_at": "2026-12-21T07:00:00Z",
            "updated_at": "2026-12-21T07:05:00Z",
            "device_model": {
              "model_id": "mdl-ip14p",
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

    private fun buildInspectionSuccessJson(deviceId: String, clientOfflineId: String): String = """
        {
          "success": true,
          "code": 201,
          "message": "OK",
          "data": {
            "record_id": "rec-$deviceId",
            "device_id": "$deviceId",
            "receipt_code": "REC-20261221-0001",
            "imei_1": "353912345678901",
            "device_status": "INSPECTING",
            "device_model": {
              "model_id": "mdl-ip14p",
              "device_type": "SMARTPHONE",
              "brand": "Apple",
              "model_name": "iPhone 14 Pro",
              "storage_capacity": "256GB",
              "base_market_price": "15000000.00"
            },
            "technician_id": "usr-tech-01",
            "client_offline_id": "$clientOfflineId",
            "overall_score": 100,
            "overall_grade": "A",
            "total_replacement_cost": "0.00",
            "suggested_price": "15000000.00",
            "is_locked": false,
            "is_rejected": false,
            "requires_refurbish": false,
            "is_idempotent_replay": false,
            "details": []
          }
        }
    """.trimIndent()

    private fun buildCatalogOnlineDispatcher(): Dispatcher = object : Dispatcher() {
        override fun dispatch(request: RecordedRequest): MockResponse {
            return when {
                request.path == "/api/v1/devices/dev-offline-01" -> MockResponse()
                    .setResponseCode(200)
                    .setBody(
                        """
                        {
                          "success": true,
                          "code": 200,
                          "message": "OK",
                          "data": {
                            "device_id": "dev-offline-01",
                            "receipt_code": "REC-20261208-0001",
                            "model_id": "mdl-ip14p",
                            "imei_1": "353912345678901",
                            "status": "INSPECTING",
                            "has_required_images": true,
                            "ready_for_inspection_queue": false,
                            "created_at": "2026-12-08T07:00:00Z",
                            "updated_at": "2026-12-08T07:05:00Z",
                            "device_model": {
                              "model_id": "mdl-ip14p",
                              "device_type": "SMARTPHONE",
                              "brand": "Apple",
                              "model_name": "iPhone 14 Pro",
                              "storage_capacity": "256GB",
                              "base_market_price": "15000000.00"
                            },
                            "images": []
                          }
                        }
                        """.trimIndent(),
                    )
                request.path == "/api/v1/criteria" -> MockResponse()
                    .setResponseCode(200)
                    .setBody(build25CriteriaJson())
                request.path?.startsWith("/api/v1/parts") == true -> MockResponse()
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
                                "part_id": "part-bat-01",
                                "part_code": "BAT-IP14P-OEM",
                                "part_name": "Pin iPhone 14 Pro OEM",
                                "category": "PIN",
                                "unit_price": "650000.00",
                                "stock_quantity": 8,
                                "min_stock_threshold": 5,
                                "is_low_stock": false,
                                "is_out_of_stock": false
                              }
                            ],
                            "total": 1
                          }
                        }
                        """.trimIndent(),
                    )
                else -> MockResponse().setResponseCode(404)
            }
        }
    }

    private fun build25CriteriaJson(): String {
        val items = (1..25).joinToString(",") { idx ->
            val id = "CK${idx.toString().padStart(2, '0')}"
            val group = when (idx) {
                in 1..3 -> "Ngoại quan"
                in 4..7 -> "Màn hình"
                in 8..10 -> "Pin & Sạc"
                in 11..14 -> "Camera"
                in 15..18 -> "Âm thanh"
                in 19..22 -> "Kết nối & SIM"
                else -> "Cảm biến & Bo mạch"
            }
            val isCritical = idx == 25
            """
            {
              "criteria_id": "$id",
              "group_name": "$group",
              "criteria_name": "Hạng mục $idx",
              "pass_standard": "Hoạt động ổn định",
              "min_deduction": 2,
              "max_deduction": 8,
              "is_critical": $isCritical,
              "display_order": $idx
            }
            """.trimIndent()
        }
        return """{"success":true,"code":200,"message":"OK","data":{"form_code":"BM-02","total":25,"items":[$items]}}"""
    }
}

private class RecordingSyncScheduler : InspectionSyncScheduler {
    val enqueuedDeviceIds = mutableListOf<String?>()
    override fun enqueuePendingSync(deviceId: String?) {
        enqueuedDeviceIds += deviceId
    }
}

private class OfflineTestTokenStorage(
    initialBaseUrl: String,
) : TokenStorage {
    private val tokenState = MutableStateFlow<String?>("jwt.tech.offline.test")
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

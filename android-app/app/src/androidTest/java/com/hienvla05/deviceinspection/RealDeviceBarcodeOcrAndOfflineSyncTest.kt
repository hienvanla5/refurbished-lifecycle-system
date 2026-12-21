package com.hienvla05.deviceinspection

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Typeface
import android.os.Build
import android.os.SystemClock
import android.util.Log
import androidx.core.content.FileProvider
import androidx.room.Room
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.work.WorkInfo
import androidx.work.WorkManager
import com.google.android.gms.tasks.Tasks
import com.google.mlkit.vision.barcode.BarcodeScannerOptions
import com.google.mlkit.vision.barcode.BarcodeScanning
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import com.hienvla05.deviceinspection.data.local.TokenStorage
import com.hienvla05.deviceinspection.data.local.db.DraftSyncStatus
import com.hienvla05.deviceinspection.data.local.db.InspectionDraftSummary
import com.hienvla05.deviceinspection.data.local.db.RefurbCheckDatabase
import com.hienvla05.deviceinspection.data.local.db.RoomInspectionCatalogCache
import com.hienvla05.deviceinspection.data.local.db.RoomInspectionDraftStore
import com.hienvla05.deviceinspection.data.local.db.SavedDraftDetail
import com.hienvla05.deviceinspection.data.local.db.SavedInspectionDraft
import com.hienvla05.deviceinspection.data.media.DefectPhotoCompressor
import com.hienvla05.deviceinspection.data.remote.RetrofitClientFactory
import com.hienvla05.deviceinspection.data.remote.dto.AuthenticatedUserDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceDetailDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceModelSummaryDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionCriterionDto
import com.hienvla05.deviceinspection.data.remote.dto.SparePartItemDto
import com.hienvla05.deviceinspection.data.repository.InspectionRepository
import com.hienvla05.deviceinspection.data.sync.InspectionSyncWorker
import com.hienvla05.deviceinspection.data.sync.OfflineInspectionSyncEngine
import com.hienvla05.deviceinspection.data.sync.WorkManagerInspectionSyncScheduler
import com.hienvla05.deviceinspection.domain.scoring.InspectionResultStatus
import com.hienvla05.deviceinspection.scanner.ImeiScannerParser
import com.hienvla05.deviceinspection.scanner.OcrConsensusStabilizer
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.RecordedRequest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import java.io.FileOutputStream
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicInteger
import kotlin.math.ceil

/**
 * AND-019 (RDL-10-US-004-TC-01 / TC-02):
 * Bộ kiểm thử thực thi trực tiếp trên phần cứng Android thật (API 26+):
 * 1. Đo tốc độ giải mã Google ML Kit Barcode (Code-128 & Code-39) trên khung hình 1280x720 (< 1.0s).
 * 2. Đo tốc độ nhận dạng Google ML Kit OCR (*#06#, Dual-SIM, nền sáng/tối, phân nhóm) + ổn định 2 khung (< 1.0s).
 * 3. Xác minh bền vững Room SQLite thật khi đóng/mở lại CSDL ngoại tuyến, nén ảnh JPEG lỗi,
 *    lập lịch WorkManager NetworkType.CONNECTED và đồng bộ chống trùng bằng client_offline_id.
 */
@RunWith(AndroidJUnit4::class)
class RealDeviceBarcodeOcrAndOfflineSyncTest {

    companion object {
        private const val TAG = "AND019_QA"
        private const val FRAME_WIDTH = 1280
        private const val FRAME_HEIGHT = 720
        private const val LATENCY_BUDGET_MS = 1_000L
        private const val TEST_DB_NAME = "and019_real_device_offline_qa.db"

        // ISO/IEC 15417 Code-128 bar/space module widths (values 0..106)
        private val CODE128_PATTERNS = arrayOf(
            "212222", "222122", "222221", "121223", "121322", "131222", "122213", "122312",
            "132212", "221213", "221312", "231212", "112232", "122132", "122231", "113222",
            "123122", "123221", "223211", "221132", "221231", "213212", "223112", "312131",
            "311222", "321122", "321221", "312212", "322112", "322211", "212123", "212321",
            "232121", "111323", "131123", "131321", "112313", "132113", "132311", "211313",
            "231113", "231311", "112133", "112331", "132131", "113123", "113321", "133121",
            "313121", "211331", "231131", "213113", "213311", "213131", "311123", "311321",
            "331121", "312113", "312311", "332111", "314111", "221411", "431111", "111224",
            "111422", "121124", "121421", "141122", "141221", "112214", "112412", "122114",
            "122411", "142112", "142211", "241211", "221114", "413111", "241112", "134111",
            "111242", "121142", "121241", "114212", "124112", "124211", "411212", "421112",
            "421211", "212141", "214121", "412121", "111143", "111341", "131141", "114113",
            "114311", "411113", "411311", "113141", "114131", "311141", "411131", "211412",
            "211214", "211232", "2331112",
        )

        private val CODE39_PATTERNS = mapOf(
            '0' to "nnnwwnwnn", '1' to "wnnwnnnnw", '2' to "nnwwnnnnw", '3' to "wnwwnnnnn",
            '4' to "nnnwwnnnw", '5' to "wnnwwnnnn", '6' to "nnwwwnnnn", '7' to "nnnwnnwnw",
            '8' to "wnnwnnwnn", '9' to "nnwwnnwnn", 'A' to "wnnnnwnnw", 'B' to "nnwnnwnnw",
            'C' to "wnwnnwnnn", 'D' to "nnnnwwnnw", 'E' to "wnnnwwnnn", 'F' to "nnwnwwnnn",
            'G' to "nnnnnwwnw", 'H' to "wnnnnwwnn", 'I' to "nnwnnwwnn", 'J' to "nnnnwwwnn",
            'K' to "wnnnnnnww", 'L' to "nnwnnnnww", 'M' to "wnwnnnnwn", 'N' to "nnnnwnnww",
            'O' to "wnnnwnnwn", 'P' to "nnwnwnnwn", 'Q' to "nnnnnnwww", 'R' to "wnnnnnwwn",
            'S' to "nnwnnnwwn", 'T' to "nnnnwnwwn", 'U' to "wwnnnnnnw", 'V' to "nwwnnnnnw",
            'W' to "wwwnnnnnn", 'X' to "nwnnwnnnw", 'Y' to "wwnnwnnnn", 'Z' to "nwwnwnnnn",
            '-' to "nwnnnnwnw", '.' to "wwnnnnwnn", ' ' to "nwwnnnwnn", '*' to "nwnnwnwnn",
        )
    }

    @Test
    fun rdl_10_us_004_tc_01_mlkit_barcode_code128_and_code39_under_1s_on_device() {
        assertTrue("Thiết bị phải chạy Android 8.0+ (API 26+)", Build.VERSION.SDK_INT >= Build.VERSION_CODES.O)
        Log.i(
            TAG,
            "DEVICE_INFO manufacturer=${Build.MANUFACTURER} model=${Build.MODEL} " +
                "android=${Build.VERSION.RELEASE} sdk=${Build.VERSION.SDK_INT}",
        )

        val scanner = BarcodeScanning.getClient(
            BarcodeScannerOptions.Builder()
                .setBarcodeFormats(
                    Barcode.FORMAT_CODE_128,
                    Barcode.FORMAT_CODE_39,
                    Barcode.FORMAT_CODE_93,
                    Barcode.FORMAT_ITF,
                    Barcode.FORMAT_EAN_13,
                    Barcode.FORMAT_UPC_A,
                    Barcode.FORMAT_CODABAR,
                    Barcode.FORMAT_QR_CODE,
                    Barcode.FORMAT_DATA_MATRIX,
                    Barcode.FORMAT_PDF417,
                )
                .build(),
        )

        val cases = listOf(
            BarcodeBenchmarkCase("CODE128_IMEI_01", "359200010000101", "CODE128"),
            BarcodeBenchmarkCase("CODE128_IMEI_02", "359200010000102", "CODE128"),
            BarcodeBenchmarkCase("CODE128_IMEI_03", "359200010000103", "CODE128"),
            BarcodeBenchmarkCase("CODE128_IMEI_04", "353912345678901", "CODE128"),
            BarcodeBenchmarkCase("CODE128_IMEI_05", "353912345678902", "CODE128"),
            BarcodeBenchmarkCase("CODE128_REC_06", "REC-20261210-0001", "CODE128"),
            BarcodeBenchmarkCase("CODE128_REC_07", "REC-20261210-0002", "CODE128"),
            BarcodeBenchmarkCase("CODE39_IMEI_08", "359200010000108", "CODE39"),
            BarcodeBenchmarkCase("CODE39_IMEI_09", "359200010000109", "CODE39"),
            BarcodeBenchmarkCase("CODE39_REC_10", "REC-20261210-0010", "CODE39"),
        )

        try {
            // 1. Đo cold-start frame đầu tiên trên thiết bị thật
            val coldBitmap = renderCode128Frame("359200010000100")
            val coldStart = SystemClock.elapsedRealtime()
            val coldBarcodes = Tasks.await(
                scanner.process(InputImage.fromBitmap(coldBitmap, 0)),
                10,
                TimeUnit.SECONDS,
            )
            val coldElapsedMs = (SystemClock.elapsedRealtime() - coldStart).coerceAtLeast(1L)
            coldBitmap.recycle()
            val coldParsed = coldBarcodes.flatMap { ImeiScannerParser.extractFromBarcode(it.rawValue) }
            assertEquals("Cold-start barcode phải giải mã đúng", "359200010000100", coldParsed.firstOrNull()?.code)
            Log.i(TAG, "BARCODE_COLD_MS=$coldElapsedMs code=359200010000100")

            // 2. Đo 10 khung hình thực tế liên tiếp (7 Code-128 + 3 Code-39)
            val latencies = mutableListOf<Long>()
            cases.forEach { tc ->
                val frame = if (tc.format == "CODE128") {
                    renderCode128Frame(tc.payload)
                } else {
                    renderCode39Frame(tc.payload)
                }
                val startMs = SystemClock.elapsedRealtime()
                val barcodes = Tasks.await(
                    scanner.process(InputImage.fromBitmap(frame, 0)),
                    10,
                    TimeUnit.SECONDS,
                )
                val extracted = barcodes
                    .flatMap { ImeiScannerParser.extractFromBarcode(it.rawValue ?: it.displayValue) }
                    .sortedByDescending { it.priorityScore }
                val elapsedMs = (SystemClock.elapsedRealtime() - startMs).coerceAtLeast(1L)
                frame.recycle()

                val matched = extracted.firstOrNull()?.code
                assertEquals(
                    "Case ${tc.id} (${tc.format}) phải đọc đúng ${tc.payload}, raw=${barcodes.map { it.format to it.rawValue }}",
                    tc.payload,
                    matched,
                )
                assertTrue(
                    "Case ${tc.id} giải mã mất ${elapsedMs}ms >= ${LATENCY_BUDGET_MS}ms",
                    elapsedMs < LATENCY_BUDGET_MS,
                )
                latencies += elapsedMs
                Log.i(TAG, "BARCODE_CASE id=${tc.id} format=${tc.format} payload=${tc.payload} ms=$elapsedMs")
            }

            val stats = computeLatencyStats(latencies)
            Log.i(
                TAG,
                "BARCODE_SUMMARY count=${latencies.size} cold_ms=$coldElapsedMs " +
                    "min_ms=${stats.min} avg_ms=${stats.avg} p50_ms=${stats.p50} " +
                    "p95_ms=${stats.p95} max_ms=${stats.max} pass_under_1s=${latencies.count { it < LATENCY_BUDGET_MS }}",
            )
            assertTrue("Barcode p95 (${stats.p95}ms) phải < 1000ms", stats.p95 < LATENCY_BUDGET_MS)
        } finally {
            scanner.close()
        }
    }

    @Test
    fun rdl_10_us_004_tc_01_mlkit_ocr_imei_under_1s_on_device() {
        val recognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)

        val cases = listOf(
            OcrBenchmarkCase(
                id = "OCR_DIAL_LIGHT_01",
                expectedCode = "359200010000101",
                lines = listOf("Device Info (*#06#)", "IMEI 1", "359200010000101", "Serial: F2LX9876Q1MN"),
                darkTheme = false,
                lowContrast = false,
            ),
            OcrBenchmarkCase(
                id = "OCR_DIAL_DARK_02",
                expectedCode = "359200010000102",
                lines = listOf("IMEI & MEID", "IMEI 1: 359200010000102", "IMEI 2: 359200010000202"),
                darkTheme = true,
                lowContrast = false,
            ),
            OcrBenchmarkCase(
                id = "OCR_GROUPED_03",
                expectedCode = "359200010000103",
                lines = listOf("Settings > About phone", "IMEI (SIM slot 1)", "35 920001 000010 3"),
                darkTheme = false,
                lowContrast = false,
            ),
            OcrBenchmarkCase(
                id = "OCR_HYPHEN_04",
                expectedCode = "359200010000104",
                lines = listOf("BOX LABEL", "IMEI 1: 359200-01-000010-4", "Model: SM-S918B"),
                darkTheme = false,
                lowContrast = true,
            ),
            OcrBenchmarkCase(
                id = "OCR_SLASH_SV_05",
                expectedCode = "353912345678901",
                lines = listOf("IMEI 1", "353912345678901 / 01", "EID: 89049032005008882600012345678901"),
                darkTheme = true,
                lowContrast = false,
            ),
            OcrBenchmarkCase(
                id = "OCR_DUAL_SIM_06",
                expectedCode = "353912345678902",
                lines = listOf("IMEI 1", "353912345678902", "IMEI 2", "353912345678999"),
                darkTheme = false,
                lowContrast = false,
            ),
            OcrBenchmarkCase(
                id = "OCR_FADED_STICKER_07",
                expectedCode = "359200010000107",
                lines = listOf("APPLE IPHONE 15 PRO MAX", "IMEI: 359200010000107"),
                darkTheme = false,
                lowContrast = true,
            ),
            OcrBenchmarkCase(
                id = "OCR_TABLET_SIM_08",
                expectedCode = "359200010000108",
                lines = listOf("iPad Air 5 Wi-Fi + 5G", "IMEI 1", "359200010000108"),
                darkTheme = true,
                lowContrast = false,
            ),
            OcrBenchmarkCase(
                id = "OCR_RECEIPT_09",
                expectedCode = "REC-20261210-0009",
                lines = listOf("PHIEU TIEP NHAN", "Ma phieu: REC-20261210-0009", "Galaxy S23 Ultra"),
                darkTheme = false,
                lowContrast = false,
            ),
            OcrBenchmarkCase(
                id = "OCR_CLEAN_10",
                expectedCode = "359200010000110",
                lines = listOf("IMEI 1", "359200010000110", "Storage 256GB"),
                darkTheme = false,
                lowContrast = false,
            ),
        )

        try {
            // Warm-up + đo cold frame đầu tiên
            val coldBitmap = renderOcrFrame(
                lines = listOf("IMEI 1", "359200010000100"),
                darkTheme = false,
                lowContrast = false,
            )
            val coldStart = SystemClock.elapsedRealtime()
            val coldVision = Tasks.await(
                recognizer.process(InputImage.fromBitmap(coldBitmap, 0)),
                10,
                TimeUnit.SECONDS,
            )
            val coldElapsedMs = (SystemClock.elapsedRealtime() - coldStart).coerceAtLeast(1L)
            coldBitmap.recycle()
            val coldExtracted = ImeiScannerParser.extractFromOcrText(coldVision.text)
            assertEquals("359200010000100", coldExtracted.firstOrNull()?.code)
            Log.i(TAG, "OCR_COLD_MS=$coldElapsedMs code=359200010000100")

            val singleFrameLatencies = mutableListOf<Long>()
            val consensus2FrameLatencies = mutableListOf<Long>()

            cases.forEach { tc ->
                val frame = renderOcrFrame(tc.lines, tc.darkTheme, tc.lowContrast)
                val stabilizer = OcrConsensusStabilizer(
                    windowMs = 1_500L,
                    requiredHits = 2,
                    clockMs = { SystemClock.elapsedRealtime() },
                )

                // Lượt 1: đo 1 khung hình + xác minh chế độ chốt tức thì theo knownQueueCodes
                val frame1Start = SystemClock.elapsedRealtime()
                val text1 = Tasks.await(
                    recognizer.process(InputImage.fromBitmap(frame, 0)),
                    10,
                    TimeUnit.SECONDS,
                )
                val candidates1 = ImeiScannerParser.extractFromOcrText(text1.text)
                val instantStabilizer = OcrConsensusStabilizer(
                    windowMs = 1_500L,
                    requiredHits = 2,
                    clockMs = { SystemClock.elapsedRealtime() },
                )
                val instantLock = instantStabilizer.submit(
                    candidates = candidates1,
                    knownPriorityCodes = setOf(tc.expectedCode),
                )
                val singleFrameMs = (SystemClock.elapsedRealtime() - frame1Start).coerceAtLeast(1L)

                // Đưa khung 1 vào bộ ổn định 2 khung (trường hợp không khớp sẵn hàng đợi)
                stabilizer.submit(candidates1, knownPriorityCodes = emptySet())

                // Lượt 2: khung thứ 2 chốt đồng thuận 2/2
                val text2 = Tasks.await(
                    recognizer.process(InputImage.fromBitmap(frame, 0)),
                    10,
                    TimeUnit.SECONDS,
                )
                val candidates2 = ImeiScannerParser.extractFromOcrText(text2.text)
                val consensusLock = stabilizer.submit(candidates2, knownPriorityCodes = emptySet())
                val twoFrameMs = (SystemClock.elapsedRealtime() - frame1Start).coerceAtLeast(1L)
                frame.recycle()

                assertEquals(
                    "Case ${tc.id} (instant lock) phải đọc đúng ${tc.expectedCode}, raw='${text1.text}'",
                    tc.expectedCode,
                    instantLock?.firstOrNull()?.code,
                )
                assertEquals(
                    "Case ${tc.id} (2-frame consensus) phải đọc đúng ${tc.expectedCode}",
                    tc.expectedCode,
                    consensusLock?.firstOrNull()?.code,
                )
                assertTrue("OCR 1-frame ${tc.id} (${singleFrameMs}ms) phải < 1000ms", singleFrameMs < LATENCY_BUDGET_MS)
                assertTrue("OCR 2-frame ${tc.id} (${twoFrameMs}ms) phải < 1000ms", twoFrameMs < LATENCY_BUDGET_MS)

                singleFrameLatencies += singleFrameMs
                consensus2FrameLatencies += twoFrameMs
                Log.i(
                    TAG,
                    "OCR_CASE id=${tc.id} expected=${tc.expectedCode} single_ms=$singleFrameMs two_frame_ms=$twoFrameMs",
                )
            }

            val singleStats = computeLatencyStats(singleFrameLatencies)
            val consensusStats = computeLatencyStats(consensus2FrameLatencies)
            Log.i(
                TAG,
                "OCR_SUMMARY count=${cases.size} cold_ms=$coldElapsedMs " +
                    "single_min_ms=${singleStats.min} single_avg_ms=${singleStats.avg} " +
                    "single_p50_ms=${singleStats.p50} single_p95_ms=${singleStats.p95} single_max_ms=${singleStats.max} " +
                    "consensus_avg_ms=${consensusStats.avg} consensus_p95_ms=${consensusStats.p95} consensus_max_ms=${consensusStats.max}",
            )
            assertTrue("OCR single-frame p95 (${singleStats.p95}ms) phải < 1000ms", singleStats.p95 < LATENCY_BUDGET_MS)
            assertTrue("OCR 2-frame consensus p95 (${consensusStats.p95}ms) phải < 1000ms", consensusStats.p95 < LATENCY_BUDGET_MS)
        } finally {
            recognizer.close()
        }
    }

    @Test
    fun rdl_10_us_004_tc_02_room_db_offline_draft_survives_reopen_and_syncs_idempotently(): Unit =
        runBlocking {
            val context: Context = InstrumentationRegistry.getInstrumentation().targetContext
            context.deleteDatabase(TEST_DB_NAME)

            val rawPhotoFile = File(context.filesDir, "pending_defect_photos/qa_raw_ck08.jpg").apply {
                parentFile?.mkdirs()
                val highRes = Bitmap.createBitmap(2400, 1800, Bitmap.Config.ARGB_8888)
                Canvas(highRes).apply {
                    drawColor(Color.rgb(24, 32, 46))
                    val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                        color = Color.rgb(239, 68, 68)
                        textSize = 96f
                    }
                    drawText("CK08 PIN PHONG 74%", 140f, 920f, paint)
                }
                FileOutputStream(this).use { out ->
                    highRes.compress(Bitmap.CompressFormat.JPEG, 95, out)
                }
                highRes.recycle()
            }

            var compressedPhoto: File? = null
            var firstDb: RefurbCheckDatabase? = null
            var reopenedDb: RefurbCheckDatabase? = null
            var onlineServer: MockWebServer? = null

            try {
                // 1. Nén ảnh lỗi thật trên thiết bị Android bằng DefectPhotoCompressor
                val rawUri = FileProvider.getUriForFile(
                    context,
                    "${context.packageName}.fileprovider",
                    rawPhotoFile,
                )
                val compressStart = SystemClock.elapsedRealtime()
                compressedPhoto = DefectPhotoCompressor.compressFromUri(
                    context = context,
                    sourceUri = rawUri,
                    criteriaKey = "CK08",
                ).getOrThrow()
                val compressMs = (SystemClock.elapsedRealtime() - compressStart).coerceAtLeast(1L)
                assertTrue("Ảnh nén phải tồn tại", compressedPhoto.isFile)
                assertTrue("Ảnh nén phải <= 1.5MB", compressedPhoto.length() <= 1_500_000L)
                Log.i(TAG, "PHOTO_COMPRESS_MS=$compressMs size_bytes=${compressedPhoto.length()}")

                // 2. Mở Room SQLite thật trên bộ nhớ máy -> lưu cache 25 tiêu chí + linh kiện + nháp 25 mục PENDING_SYNC
                firstDb = Room.databaseBuilder(context, RefurbCheckDatabase::class.java, TEST_DB_NAME)
                    .fallbackToDestructiveMigration(dropAllTables = true)
                    .build()
                val catalogCache1 = RoomInspectionCatalogCache(firstDb.catalogDao())
                val draftStore1 = RoomInspectionDraftStore(firstDb.inspectionDraftDao())

                val criteria25 = build25Criteria()
                val batteryPart = SparePartItemDto(
                    partId = "part-bat-ip14p-qa",
                    partCode = "BAT-IP14P-01",
                    partName = "Pin iPhone 14 Pro Cell Chuẩn 3200mAh",
                    category = "PIN",
                    unitPrice = "650000.00",
                    stockQuantity = 12,
                    minStockThreshold = 5,
                )
                catalogCache1.saveCriteria(criteria25)
                catalogCache1.saveCompatibleParts("mdl-apple-ip14pro-256", listOf(batteryPart))

                val offlineId = "and019-offline-real-device-001"
                val deviceId = "dev-and019-offline-01"
                val draftDetails = criteria25.map { c ->
                    when (c.criteriaId) {
                        "CK01" -> SavedDraftDetail(
                            criteriaId = c.criteriaId,
                            resultStatus = InspectionResultStatus.DEGRADED.apiValue,
                            deductedPoints = 4,
                            suggestedPartId = null,
                            suggestedPart = null,
                            note = "Xước nhẹ cạnh dưới",
                            localPhotoPath = null,
                            uploadedImageUrl = null,
                        )
                        "CK08" -> SavedDraftDetail(
                            criteriaId = c.criteriaId,
                            resultStatus = InspectionResultStatus.FAIL_REPLACE.apiValue,
                            deductedPoints = 8,
                            suggestedPartId = batteryPart.partId,
                            suggestedPart = batteryPart,
                            note = "Pin còn 74%, phồng nhẹ khi đo dòng",
                            localPhotoPath = compressedPhoto.absolutePath,
                            uploadedImageUrl = null,
                        )
                        else -> SavedDraftDetail(
                            criteriaId = c.criteriaId,
                            resultStatus = InspectionResultStatus.PASS.apiValue,
                            deductedPoints = 0,
                            suggestedPartId = null,
                            suggestedPart = null,
                            note = "",
                            localPhotoPath = null,
                            uploadedImageUrl = null,
                        )
                    }
                }
                val deviceSnapshot = DeviceDetailDto(
                    deviceId = deviceId,
                    receiptCode = "REC-AND019-0001",
                    modelId = "mdl-apple-ip14pro-256",
                    imei1 = "359200010000101",
                    status = "INSPECTING",
                    hasRequiredImages = true,
                    readyForInspectionQueue = false,
                    createdAt = "2026-12-10T08:00:00Z",
                    updatedAt = "2026-12-10T08:05:00Z",
                    deviceModel = DeviceModelSummaryDto(
                        modelId = "mdl-apple-ip14pro-256",
                        deviceType = "SMARTPHONE",
                        brand = "Apple",
                        modelName = "iPhone 14 Pro",
                        storageCapacity = "256GB",
                        baseMarketPrice = "15000000.00",
                    ),
                )
                draftStore1.saveDraft(
                    SavedInspectionDraft(
                        summary = InspectionDraftSummary(
                            deviceId = deviceId,
                            clientOfflineId = offlineId,
                            receiptCode = "REC-AND019-0001",
                            imei1 = "359200010000101",
                            modelHeadline = "Apple iPhone 14 Pro (256GB)",
                            syncStatus = DraftSyncStatus.PENDING_SYNC,
                            syncErrorMessage = null,
                            syncedRecordId = null,
                            syncedScore = null,
                            syncedGrade = null,
                            assessedCount = 25,
                            totalCount = 25,
                            updatedAtMs = System.currentTimeMillis(),
                        ),
                        deviceSnapshot = deviceSnapshot,
                        details = draftDetails,
                    ),
                )

                // 3. Đóng hẳn SQLite DB (mô phỏng tắt app / khởi động lại máy lúc đang chế độ máy bay)
                firstDb.close()
                firstDb = null

                // 4. Mở lại SQLite DB hoàn toàn mới -> kiểm chứng 0 mất dữ liệu
                reopenedDb = Room.databaseBuilder(context, RefurbCheckDatabase::class.java, TEST_DB_NAME)
                    .fallbackToDestructiveMigration(dropAllTables = true)
                    .build()
                val catalogCache2 = RoomInspectionCatalogCache(reopenedDb.catalogDao())
                val draftStore2 = RoomInspectionDraftStore(reopenedDb.inspectionDraftDao())

                assertEquals(25, catalogCache2.getCriteria()?.size)
                assertEquals("BAT-IP14P-01", catalogCache2.getCompatibleParts("mdl-apple-ip14pro-256")?.firstOrNull()?.partCode)
                val restored = draftStore2.getDraft(deviceId)
                assertNotNull("Bản nháp Room DB phải còn nguyên sau khi đóng/mở lại app", restored)
                assertEquals(25, restored!!.details.size)
                assertEquals(offlineId, restored.summary.clientOfflineId)
                assertEquals(DraftSyncStatus.PENDING_SYNC, restored.summary.syncStatus)
                val restoredCk08 = restored.details.first { it.criteriaId == "CK08" }
                assertEquals(batteryPart.partId, restoredCk08.suggestedPartId)
                assertEquals(batteryPart.partCode, restoredCk08.suggestedPart?.partCode)
                assertEquals(compressedPhoto.absolutePath, restoredCk08.localPhotoPath)

                // 5. Xác minh lập lịch WorkManager với ràng buộc NetworkType.CONNECTED
                val scheduler = WorkManagerInspectionSyncScheduler(context)
                scheduler.enqueuePendingSync(deviceId)
                val workInfos = WorkManager.getInstance(context)
                    .getWorkInfosForUniqueWork(InspectionSyncWorker.UNIQUE_WORK_NAME)
                    .get(5, TimeUnit.SECONDS)
                assertTrue(
                    "WorkManager phải tạo job đồng bộ InspectionSyncWorker",
                    workInfos.any {
                        it.state == WorkInfo.State.ENQUEUED ||
                            it.state == WorkInfo.State.RUNNING ||
                            it.state == WorkInfo.State.SUCCEEDED
                    },
                )
                WorkManager.getInstance(context).cancelUniqueWork(InspectionSyncWorker.UNIQUE_WORK_NAME).result.get(5, TimeUnit.SECONDS)

                // 6. Kiểm tra giai đoạn mất mạng (cổng đóng) -> giữ nguyên PENDING_SYNC và báo retry
                val closedServer = MockWebServer().apply { start() }
                val unreachableUrl = closedServer.url("/").toString()
                closedServer.shutdown()

                val tokenStorage = DeviceQaTokenStorage(unreachableUrl)
                val apiFactory = { url: String ->
                    RetrofitClientFactory.createApiService(
                        baseUrl = url,
                        tokenProvider = { tokenStorage.getAccessToken() },
                        enableLogging = false,
                    )
                }
                val inspectionRepo = InspectionRepository(
                    tokenStorage = tokenStorage,
                    apiServiceFactory = apiFactory,
                    catalogCache = catalogCache2,
                    isPhysicalDeviceProvider = { false },
                    devLanUrlProvider = { "" },
                    isDebugBuildProvider = { false },
                )
                val syncEngine = OfflineInspectionSyncEngine(
                    draftStore = draftStore2,
                    inspectionRepository = inspectionRepo,
                )

                val offlineAttempt = syncEngine.syncPendingDrafts(targetDeviceId = deviceId)
                assertEquals(0, offlineAttempt.syncedCount)
                assertEquals(1, offlineAttempt.retryNeededCount)
                assertTrue(offlineAttempt.shouldRetryWorker)
                assertEquals(DraftSyncStatus.PENDING_SYNC, draftStore2.getDraft(deviceId)?.summary?.syncStatus)

                // 7. Có mạng trở lại: thử lần 1 upload ảnh OK + submit gặp 503 -> lần 2 không upload lại ảnh & gửi lại đúng client_offline_id -> 201!
                val uploadCount = AtomicInteger(0)
                val submitPayloads = mutableListOf<String>()
                val failFirstSubmit = AtomicBoolean(true)

                onlineServer = MockWebServer().apply {
                    dispatcher = object : Dispatcher() {
                        override fun dispatch(request: RecordedRequest): MockResponse = when {
                            request.path?.contains("/devices/$deviceId/images") == true -> {
                                uploadCount.incrementAndGet()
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
                                              "image_id": "img-and019-01",
                                              "device_id": "$deviceId",
                                              "image_type": "INSPECTION_DEFECT",
                                              "image_url": "/uploads/defects/$deviceId-ck08.jpg",
                                              "uploaded_by": "usr-tech-01",
                                              "created_at": "2026-12-10T08:10:00Z"
                                            },
                                            "device_id": "$deviceId",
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
                                submitPayloads += request.body.readUtf8()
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
                                              "message": "OK",
                                              "data": {
                                                "record_id": "rec-and019-synced",
                                                "device_id": "$deviceId",
                                                "receipt_code": "REC-AND019-0001",
                                                "imei_1": "359200010000101",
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
                                                "client_offline_id": "$offlineId",
                                                "overall_score": 88,
                                                "overall_grade": "B",
                                                "total_replacement_cost": "650000.00",
                                                "suggested_price": "12550000.00",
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
                    start()
                }

                tokenStorage.saveBaseUrl(onlineServer.url("/").toString())

                val syncStart = SystemClock.elapsedRealtime()
                val run1 = syncEngine.syncPendingDrafts(targetDeviceId = deviceId)
                assertEquals(0, run1.syncedCount)
                assertEquals(1, run1.retryNeededCount)
                assertEquals(1, uploadCount.get())
                assertEquals(
                    "/uploads/defects/$deviceId-ck08.jpg",
                    draftStore2.getDraft(deviceId)?.details?.first { it.criteriaId == "CK08" }?.uploadedImageUrl,
                )

                val run2 = syncEngine.syncPendingDrafts(targetDeviceId = deviceId)
                val syncElapsedMs = (SystemClock.elapsedRealtime() - syncStart).coerceAtLeast(1L)
                assertEquals(1, run2.syncedCount)
                assertFalse(run2.shouldRetryWorker)
                assertEquals("Không được upload lại ảnh đã có URL trong Room", 1, uploadCount.get())
                assertEquals(2, submitPayloads.size)
                assertTrue(submitPayloads[0].contains("\"client_offline_id\":\"$offlineId\""))
                assertTrue(submitPayloads[1].contains("\"client_offline_id\":\"$offlineId\""))
                assertTrue(submitPayloads[1].contains("\"suggested_part_id\":\"part-bat-ip14p-qa\""))
                assertTrue(submitPayloads[1].contains("\"evidence_image_url\":\"/uploads/defects/$deviceId-ck08.jpg\""))
                assertNull("Bản nháp phải được xóa sau khi đồng bộ thành công", draftStore2.getDraft(deviceId))

                Log.i(
                    TAG,
                    "OFFLINE_ROOM_SYNC_PASS reopen_lossless=true upload_calls=${uploadCount.get()} " +
                        "idempotent_replays=${submitPayloads.size} sync_ms=$syncElapsedMs",
                )
            } finally {
                runCatching { onlineServer?.shutdown() }
                runCatching { firstDb?.close() }
                runCatching { reopenedDb?.close() }
                context.deleteDatabase(TEST_DB_NAME)
                runCatching { rawPhotoFile.delete() }
                runCatching { compressedPhoto?.delete() }
            }
            Unit
        }

    private fun renderCode128Frame(payload: String): Bitmap {
        val codes = mutableListOf(104) // Start Code B
        var checksum = 104
        payload.forEachIndexed { index, ch ->
            val value = ch.code - 32
            require(value in 0..94) { "Unsupported Code-128B char: $ch" }
            codes += value
            checksum += value * (index + 1)
        }
        codes += checksum % 103
        codes += 106 // Stop pattern

        val bars = buildString {
            codes.forEach { append(CODE128_PATTERNS[it]) }
        }
        val totalModules = bars.sumOf { it - '0' }
        val quietModules = 14
        val moduleWidth = ((FRAME_WIDTH - 240) / (totalModules + 2 * quietModules)).coerceIn(3, 6)
        val barcodeWidth = totalModules * moduleWidth
        val startX = (FRAME_WIDTH - barcodeWidth) / 2f
        val topY = 200f
        val barHeight = 220f

        val bitmap = Bitmap.createBitmap(FRAME_WIDTH, FRAME_HEIGHT, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(bitmap)
        canvas.drawColor(Color.WHITE)

        val barPaint = Paint().apply {
            color = Color.BLACK
            style = Paint.Style.FILL
        }
        var cursorX = startX
        bars.forEachIndexed { idx, widthChar ->
            val widthPx = (widthChar - '0') * moduleWidth.toFloat()
            if (idx % 2 == 0) {
                canvas.drawRect(cursorX, topY, cursorX + widthPx, topY + barHeight, barPaint)
            }
            cursorX += widthPx
        }

        val labelPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = Color.rgb(30, 41, 59)
            textSize = 42f
            typeface = Typeface.MONOSPACE
            textAlign = Paint.Align.CENTER
        }
        canvas.drawText(payload, FRAME_WIDTH / 2f, topY + barHeight + 64f, labelPaint)
        return bitmap
    }

    private fun renderCode39Frame(payload: String): Bitmap {
        val encoded = "*${payload.uppercase()}*"
        val narrowPx = 3
        val widePx = 7
        val modules = mutableListOf<Pair<Boolean, Int>>()
        encoded.forEachIndexed { charIndex, ch ->
            val pattern = CODE39_PATTERNS[ch] ?: error("Unsupported Code-39 char: $ch")
            pattern.forEachIndexed { elemIdx, sym ->
                val isBar = elemIdx % 2 == 0
                val widthPx = if (sym == 'w') widePx else narrowPx
                modules += isBar to widthPx
            }
            if (charIndex != encoded.lastIndex) {
                modules += false to narrowPx // narrow inter-character gap
            }
        }

        val totalWidth = modules.sumOf { it.second }
        val frameW = maxOf(FRAME_WIDTH, totalWidth + 160)
        val startX = (frameW - totalWidth) / 2
        val topY = 200
        val barHeight = 230

        val bitmap = Bitmap.createBitmap(frameW, FRAME_HEIGHT, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(bitmap)
        canvas.drawColor(Color.WHITE)

        val barPaint = Paint().apply {
            color = Color.BLACK
            style = Paint.Style.FILL
            isAntiAlias = false
        }
        var cursorX = startX
        modules.forEach { (isBar, widthPx) ->
            if (isBar) {
                canvas.drawRect(
                    cursorX.toFloat(),
                    topY.toFloat(),
                    (cursorX + widthPx).toFloat(),
                    (topY + barHeight).toFloat(),
                    barPaint,
                )
            }
            cursorX += widthPx
        }
        return bitmap
    }

    private fun renderOcrFrame(
        lines: List<String>,
        darkTheme: Boolean,
        lowContrast: Boolean,
    ): Bitmap {
        val bitmap = Bitmap.createBitmap(FRAME_WIDTH, FRAME_HEIGHT, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(bitmap)
        val bgColor = when {
            darkTheme -> Color.rgb(15, 23, 42)
            lowContrast -> Color.rgb(236, 234, 228)
            else -> Color.rgb(248, 250, 252)
        }
        val cardColor = when {
            darkTheme -> Color.rgb(30, 41, 59)
            lowContrast -> Color.rgb(244, 242, 236)
            else -> Color.WHITE
        }
        val textColor = when {
            darkTheme -> Color.rgb(241, 245, 249)
            lowContrast -> Color.rgb(71, 85, 105)
            else -> Color.rgb(15, 23, 42)
        }

        canvas.drawColor(bgColor)
        val cardPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = cardColor }
        canvas.drawRoundRect(RectF(140f, 110f, FRAME_WIDTH - 140f, FRAME_HEIGHT - 110f), 28f, 28f, cardPaint)

        val textPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = textColor
            textSize = 54f
            typeface = Typeface.create(Typeface.MONOSPACE, Typeface.BOLD)
        }
        val titlePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = if (darkTheme) Color.rgb(148, 163, 184) else Color.rgb(100, 116, 139)
            textSize = 38f
            typeface = Typeface.SANS_SERIF
        }

        var y = 220f
        lines.forEachIndexed { idx, line ->
            val paint = if (idx == 0) titlePaint else textPaint
            canvas.drawText(line, 200f, y, paint)
            y += if (idx == 0) 86f else 92f
        }
        return bitmap
    }

    private fun computeLatencyStats(samples: List<Long>): LatencyStats {
        val sorted = samples.sorted()
        val p50Index = (ceil(0.50 * sorted.size).toInt() - 1).coerceIn(0, sorted.lastIndex)
        val p95Index = (ceil(0.95 * sorted.size).toInt() - 1).coerceIn(0, sorted.lastIndex)
        return LatencyStats(
            min = sorted.first(),
            avg = sorted.average().toLong(),
            p50 = sorted[p50Index],
            p95 = sorted[p95Index],
            max = sorted.last(),
        )
    }

    private fun build25Criteria(): List<InspectionCriterionDto> = (1..25).map { idx ->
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
        InspectionCriterionDto(
            criteriaId = id,
            groupName = group,
            criteriaName = "Hạng mục $idx",
            passStandard = "Hoạt động ổn định",
            minDeduction = 2,
            maxDeduction = 8,
            isCritical = idx == 25,
            displayOrder = idx,
        )
    }

    private data class BarcodeBenchmarkCase(
        val id: String,
        val payload: String,
        val format: String,
    )

    private data class OcrBenchmarkCase(
        val id: String,
        val expectedCode: String,
        val lines: List<String>,
        val darkTheme: Boolean,
        val lowContrast: Boolean,
    )

    private data class LatencyStats(
        val min: Long,
        val avg: Long,
        val p50: Long,
        val p95: Long,
        val max: Long,
    )
}

private class DeviceQaTokenStorage(
    initialBaseUrl: String,
) : TokenStorage {
    private val tokenState = MutableStateFlow<String?>("jwt.real.device.qa")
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

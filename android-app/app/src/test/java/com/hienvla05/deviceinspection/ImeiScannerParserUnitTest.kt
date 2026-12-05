package com.hienvla05.deviceinspection

import com.hienvla05.deviceinspection.scanner.ImeiScannerParser
import com.hienvla05.deviceinspection.scanner.OcrConsensusStabilizer
import com.hienvla05.deviceinspection.scanner.ScanCandidate
import com.hienvla05.deviceinspection.scanner.ScanCodeKind
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ImeiScannerParserUnitTest {

    @Test
    fun rdl_03_us_001_tc_01_barcodeDecodes15DigitImei_receiptCode_andQrJson_underOneSecond() {
        val startNs = System.nanoTime()

        val exact = ImeiScannerParser.extractFromBarcode("353912345678901\r\n")
        assertEquals(1, exact.size)
        assertEquals("353912345678901", exact.first().code)
        assertEquals(ScanCodeKind.IMEI, exact.first().kind)

        val receipt = ImeiScannerParser.extractFromBarcode("rec-20261205-0012")
        assertEquals(1, receipt.size)
        assertEquals("REC-20261205-0012", receipt.first().code)
        assertEquals(ScanCodeKind.RECEIPT_CODE, receipt.first().kind)

        val jsonQr = ImeiScannerParser.extractFromBarcode(
            """{"receipt_code":"REC-20261205-0042","imei_1":"356938035643809"}""",
        )
        assertTrue(jsonQr.any { it.code == "356938035643809" && it.kind == ScanCodeKind.IMEI && it.isLuhnValid })
        assertTrue(jsonQr.any { it.code == "REC-20261205-0042" && it.kind == ScanCodeKind.RECEIPT_CODE })

        val publicTraceToken = "a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90"
        val publicQr = ImeiScannerParser.extractFromBarcode("https://refurb.example.com/trace/$publicTraceToken")
        assertEquals(1, publicQr.size)
        assertEquals(ScanCodeKind.QR_TRACE_TOKEN, publicQr.first().kind)
        assertEquals(publicTraceToken, publicQr.first().code)

        // Không được cắt nhầm 15 số đầu của ICCID (20 số) hoặc EID (32 số)
        assertTrue(ImeiScannerParser.extractFromBarcode("89840100123456789012").isEmpty())
        assertTrue(ImeiScannerParser.extractFromBarcode("89049032005008882600012345678901").isEmpty())

        val elapsedMs = (System.nanoTime() - startNs) / 1_000_000L
        assertTrue("Barcode parsing should take well under 1000ms, actual=${elapsedMs}ms", elapsedMs < 1000L)
    }

    @Test
    fun rdl_03_us_001_tc_02_ocrExtracts15DigitImei_fromNoisyPhoneSettingsAndBlurredLabels() {
        val iosSettingsScreen = """
            Giới thiệu
            Kiểu máy: iPhone 14 Pro
            Số sê-ri: F2LX9876Q1MN
            EID
            89049032005008882600012345678901
            IMEI
            35 391234 567890 1
            MEID
            35391234567890
            ICCID
            8984 0100 1234 5678 9012
        """.trimIndent()

        val iosResults = ImeiScannerParser.extractFromOcrText(iosSettingsScreen)
        assertEquals(1, iosResults.size)
        assertEquals("353912345678901", iosResults.first().code)
        assertEquals(ScanCodeKind.IMEI, iosResults.first().kind)

        // Màn hình *#06# Android 2 SIM có hậu tố "/ 01" (SV)
        val androidDialerScreen = """
            Thông tin thiết bị
            IMEI1
            356938035643809 / 01
            IMEI2
            353912345678902 / 01
            SN
            RF8M912345X
        """.trimIndent()

        val dualSimResults = ImeiScannerParser.extractFromOcrText(androidDialerScreen)
        assertEquals(2, dualSimResults.size)
        assertEquals("356938035643809", dualSimResults[0].code)
        assertEquals("IMEI 1", dualSimResults[0].label)
        assertEquals("353912345678902", dualSimResults[1].code)
        assertEquals("IMEI 2", dualSimResults[1].label)

        // Sửa lỗi ký tự OCR trên tem mờ (O -> 0, l -> 1, S -> 5)
        val blurrySticker = "IMEI 1: 3539123456789O1\nCài đặt thiết bị không phải IMEI"
        val repaired = ImeiScannerParser.extractFromOcrText(blurrySticker)
        assertEquals(1, repaired.size)
        assertEquals("353912345678901", repaired.first().code)

        // Định dạng gạch ngang hoặc gạch chéo
        val dashed = ImeiScannerParser.extractFromOcrText("IMEI: 353912-34-567890-1")
        assertEquals("353912345678901", dashed.first().code)
    }

    @Test
    fun luhnChecksum_validatesKnownImei_andManualNormalizationCleansSpaces() {
        assertTrue(ImeiScannerParser.isValidLuhnImei("356938035643809"))
        assertFalse(ImeiScannerParser.isValidLuhnImei("356938035643800"))
        assertFalse(ImeiScannerParser.isValidLuhnImei("12345"))

        assertEquals("353912345678901", ImeiScannerParser.normalizeManualQuery(" 35 391234-567890-1 "))
        assertEquals("REC-20261205-0001", ImeiScannerParser.normalizeManualQuery(" rec-20261205-0001 "))
    }

    @Test
    fun ocrConsensusStabilizer_instantMatchesKnownQueueImei_andRequiresTwoFramesForUnknown() {
        var fakeClock = 1_000L
        val stabilizer = OcrConsensusStabilizer(
            windowMs = 800L,
            requiredHits = 2,
            clockMs = { fakeClock },
        )
        val knownCandidate = ScanCandidate(
            code = "353912345678901",
            kind = ScanCodeKind.IMEI,
            label = "IMEI",
            priorityScore = 100,
        )

        // Khớp ngay khung hình đầu tiên nếu IMEI có trong hàng đợi hiện tại
        val instant = stabilizer.submit(
            candidates = listOf(knownCandidate),
            knownPriorityCodes = setOf("353912345678901"),
        )
        assertNotNull(instant)
        assertEquals("353912345678901", instant!!.first().code)

        // IMEI chưa có trong tập cache: cần 2 khung hình đồng thuận trong cửa sổ 800ms
        val unknownCandidate = ScanCandidate(
            code = "353912345678999",
            kind = ScanCodeKind.IMEI,
            label = "IMEI",
            priorityScore = 80,
        )
        assertNull(stabilizer.submit(listOf(unknownCandidate)))

        // Quá cửa sổ 800ms -> reset đếm cũ, chưa khóa vội
        fakeClock += 900L
        assertNull(stabilizer.submit(listOf(unknownCandidate)))

        // Khung hình thứ 2 sau 120ms -> chốt thành công
        fakeClock += 120L
        val locked = stabilizer.submit(listOf(unknownCandidate))
        assertNotNull(locked)
        assertEquals("353912345678999", locked!!.first().code)
    }
}

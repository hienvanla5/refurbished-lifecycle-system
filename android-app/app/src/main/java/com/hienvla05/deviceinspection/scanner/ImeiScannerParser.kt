package com.hienvla05.deviceinspection.scanner

enum class ScannerMode {
    BARCODE,
    OCR,
}

enum class ScanCodeKind {
    IMEI,
    RECEIPT_CODE,
    QR_TRACE_TOKEN,
}

data class ScanCandidate(
    val code: String,
    val kind: ScanCodeKind,
    val label: String,
    val isLuhnValid: Boolean = false,
    val priorityScore: Int = 0,
)

object ImeiScannerParser {

    private val EXACT_IMEI_REGEX = Regex("^[0-9]{15}$")
    private val CONTIGUOUS_IMEI_REGEX = Regex("(?<![0-9])([0-9]{15})(?![0-9])")
    private val GROUPED_IMEI_REGEX = Regex("(?<![0-9A-Za-z])([0-9][0-9\\s\\-./]{14,22}[0-9])(?![0-9A-Za-z])")
    private val RECEIPT_CODE_REGEX = Regex("\\bREC-\\d{8}-\\d{4}\\b", RegexOption.IGNORE_CASE)
    private val TRACE_TOKEN_REGEX = Regex("/trace/([0-9a-fA-F]{64})(?:[/?#]|$)")
    private val OCR_FUZZY_TOKEN_REGEX = Regex("(?<![0-9A-Za-z])([0-9OoIl|SsBZ\\-\\s.]{15,21})(?![0-9A-Za-z])")
    private val IMEI_1_HINT_REGEX = Regex("\\bIMEI\\s*1\\b|\\bSIM\\s*1\\b", RegexOption.IGNORE_CASE)
    private val IMEI_2_HINT_REGEX = Regex("\\bIMEI\\s*2\\b|\\bSIM\\s*2\\b", RegexOption.IGNORE_CASE)
    private val IMEI_GENERIC_HINT_REGEX = Regex("\\bIMEI\\b", RegexOption.IGNORE_CASE)
    private val NON_IMEI_ID_HINT_REGEX = Regex("\\b(?:EID|ICCID|MEID|SERIAL|S/N|SN)\\b", RegexOption.IGNORE_CASE)

    fun isValidLuhnImei(imei: String): Boolean {
        if (!EXACT_IMEI_REGEX.matches(imei)) return false
        var sum = 0
        for (index in imei.indices) {
            var digit = imei[index] - '0'
            if (index % 2 == 1) {
                digit *= 2
                if (digit > 9) digit -= 9
            }
            sum += digit
        }
        return sum % 10 == 0
    }

    fun normalizeManualQuery(raw: String): String {
        val trimmed = raw.trim()
        val exactReceipt = RECEIPT_CODE_REGEX.find(trimmed)?.value?.uppercase()
        if (exactReceipt != null) return exactReceipt

        val digitsOnly = trimmed.filter { it.isDigit() }
        if (digitsOnly.length == 15 && trimmed.all { it.isDigit() || it.isWhitespace() || it == '-' || it == '/' }) {
            return digitsOnly
        }
        return trimmed
    }

    fun extractFromBarcode(rawValue: String?): List<ScanCandidate> {
        val trimmed = rawValue?.trim().orEmpty()
        if (trimmed.isEmpty()) return emptyList()

        val found = linkedMapOf<String, ScanCandidate>()

        // 1. Mã vạch chuẩn 15 chữ số IMEI (nhanh nhất)
        if (EXACT_IMEI_REGEX.matches(trimmed)) {
            val luhn = isValidLuhnImei(trimmed)
            addOrUpgrade(
                found,
                ScanCandidate(
                    code = trimmed,
                    kind = ScanCodeKind.IMEI,
                    label = "IMEI",
                    isLuhnValid = luhn,
                    priorityScore = 100 + if (luhn) 15 else 0,
                ),
            )
            return found.values.toList()
        }

        // 2. Mã phiếu tiếp nhận REC-YYYYMMDD-XXXX
        RECEIPT_CODE_REGEX.findAll(trimmed).forEach { match ->
            val receiptCode = match.value.uppercase()
            addOrUpgrade(
                found,
                ScanCandidate(
                    code = receiptCode,
                    kind = ScanCodeKind.RECEIPT_CODE,
                    label = "Mã phiếu",
                    priorityScore = 95,
                ),
            )
        }

        // 3. IMEI nằm trong chuỗi QR có cấu trúc (JSON, key-value, URL query, nhiều dòng)
        extractImeisFromTextBlock(
            text = trimmed,
            allowFuzzyOcrRepair = false,
            output = found,
        )

        // 4. Mã QR tem truy xuất công khai /trace/<64-hex>
        if (found.isEmpty()) {
            TRACE_TOKEN_REGEX.find(trimmed)?.groupValues?.getOrNull(1)?.let { token ->
                addOrUpgrade(
                    found,
                    ScanCandidate(
                        code = token.lowercase(),
                        kind = ScanCodeKind.QR_TRACE_TOKEN,
                        label = "Tem QR truy xuất",
                        priorityScore = 40,
                    ),
                )
            }
        }

        return found.values.sortedByDescending { it.priorityScore }
    }

    fun extractFromOcrText(ocrText: String?): List<ScanCandidate> {
        val raw = ocrText?.trim().orEmpty()
        if (raw.isEmpty()) return emptyList()

        val found = linkedMapOf<String, ScanCandidate>()

        RECEIPT_CODE_REGEX.findAll(raw).forEach { match ->
            val receiptCode = match.value.uppercase()
            addOrUpgrade(
                found,
                ScanCandidate(
                    code = receiptCode,
                    kind = ScanCodeKind.RECEIPT_CODE,
                    label = "Mã phiếu",
                    priorityScore = 88,
                ),
            )
        }

        extractImeisFromTextBlock(
            text = raw,
            allowFuzzyOcrRepair = true,
            output = found,
        )

        return found.values.sortedByDescending { it.priorityScore }
    }

    private fun extractImeisFromTextBlock(
        text: String,
        allowFuzzyOcrRepair: Boolean,
        output: LinkedHashMap<String, ScanCandidate>,
    ) {
        val lines = text
            .lines()
            .map { it.trim() }
            .filter { it.isNotEmpty() }

        lines.forEachIndexed { index, line ->
            val previousLine = lines.getOrNull(index - 1).orEmpty()
            val combinedContext = "$previousLine $line"
            val hasImeiHint = IMEI_GENERIC_HINT_REGEX.containsMatchIn(line) ||
                IMEI_GENERIC_HINT_REGEX.containsMatchIn(previousLine)
            val isNonImeiContext = !hasImeiHint && NON_IMEI_ID_HINT_REGEX.containsMatchIn(combinedContext)

            val (label, contextBonus) = when {
                IMEI_1_HINT_REGEX.containsMatchIn(line) -> "IMEI 1" to 35
                IMEI_2_HINT_REGEX.containsMatchIn(line) -> "IMEI 2" to 25
                IMEI_GENERIC_HINT_REGEX.containsMatchIn(line) -> "IMEI" to 30
                IMEI_1_HINT_REGEX.containsMatchIn(previousLine) -> "IMEI 1" to 30
                IMEI_2_HINT_REGEX.containsMatchIn(previousLine) -> "IMEI 2" to 20
                IMEI_GENERIC_HINT_REGEX.containsMatchIn(previousLine) -> "IMEI" to 25
                isNonImeiContext -> "IMEI" to -25
                else -> "IMEI" to 0
            }

            // Pass 1: Chuỗi 15 chữ số liền nhau (hỗ trợ cả dạng Android *#06# "353912345678901 / 01")
            CONTIGUOUS_IMEI_REGEX.findAll(line).forEach { match ->
                val code = match.groupValues[1]
                val luhn = isValidLuhnImei(code)
                addOrUpgrade(
                    output,
                    ScanCandidate(
                        code = code,
                        kind = ScanCodeKind.IMEI,
                        label = label,
                        isLuhnValid = luhn,
                        priorityScore = 80 + contextBonus + if (luhn) 15 else 0,
                    ),
                )
            }

            // Pass 2: Chuỗi 15 chữ số phân nhóm (vd: "35 391234 567890 1" hoặc "353912-34-567890-1")
            GROUPED_IMEI_REGEX.findAll(line).forEach { match ->
                val digits = match.groupValues[1].filter { it.isDigit() }
                if (digits.length == 15) {
                    val luhn = isValidLuhnImei(digits)
                    addOrUpgrade(
                        output,
                        ScanCandidate(
                            code = digits,
                            kind = ScanCodeKind.IMEI,
                            label = label,
                            isLuhnValid = luhn,
                            priorityScore = 76 + contextBonus + if (luhn) 15 else 0,
                        ),
                    )
                }
            }

            // Pass 3: Sửa ký tự dễ nhầm của OCR (chỉ áp dụng cho token giàu chữ số >= 12 số)
            if (allowFuzzyOcrRepair && !isNonImeiContext) {
                OCR_FUZZY_TOKEN_REGEX.findAll(line).forEach { match ->
                    val rawToken = match.groupValues[1]
                    val repaired = repairFuzzyOcrImei(rawToken, hasImeiHint)
                    if (repaired != null) {
                        val luhn = isValidLuhnImei(repaired)
                        addOrUpgrade(
                            output,
                            ScanCandidate(
                                code = repaired,
                                kind = ScanCodeKind.IMEI,
                                label = label,
                                isLuhnValid = luhn,
                                priorityScore = 65 + contextBonus + if (luhn) 15 else 0,
                            ),
                        )
                    }
                }
            }
        }
    }

    private fun repairFuzzyOcrImei(token: String, hasImeiHint: Boolean): String? {
        val compact = token.filterNot { it.isWhitespace() || it == '-' || it == '.' }
        if (compact.length != 15) return null

        var realDigits = 0
        var repairedChars = 0
        val builder = StringBuilder(15)

        for (ch in compact) {
            when (ch) {
                in '0'..'9' -> {
                    realDigits++
                    builder.append(ch)
                }
                'O', 'o' -> {
                    repairedChars++
                    builder.append('0')
                }
                'I', 'l', '|' -> {
                    repairedChars++
                    builder.append('1')
                }
                'S', 's' -> {
                    repairedChars++
                    builder.append('5')
                }
                'B' -> {
                    repairedChars++
                    builder.append('8')
                }
                'Z' -> {
                    repairedChars++
                    builder.append('2')
                }
                else -> return null
            }
        }

        if (repairedChars == 0) return null
        val minDigitsRequired = if (hasImeiHint) 12 else 13
        if (realDigits < minDigitsRequired || repairedChars > 3) return null
        return builder.toString()
    }

    private fun addOrUpgrade(
        map: LinkedHashMap<String, ScanCandidate>,
        candidate: ScanCandidate,
    ) {
        val existing = map[candidate.code]
        if (existing == null || candidate.priorityScore > existing.priorityScore) {
            map[candidate.code] = candidate
        }
    }
}

class OcrConsensusStabilizer(
    private val windowMs: Long = 800L,
    private val requiredHits: Int = 2,
    private val clockMs: () -> Long = { System.currentTimeMillis() },
) {
    private val hitHistory = linkedMapOf<String, MutableList<Long>>()

    fun submit(
        candidates: List<ScanCandidate>,
        knownPriorityCodes: Set<String> = emptySet(),
    ): List<ScanCandidate>? {
        if (candidates.isEmpty()) return null

        // Chốt ngay lập tức (< 150ms) nếu IMEI/mã phiếu trùng với máy đang chờ trong hàng đợi
        if (knownPriorityCodes.isNotEmpty()) {
            val instantMatch = candidates.firstOrNull { candidate ->
                candidate.kind != ScanCodeKind.QR_TRACE_TOKEN &&
                    knownPriorityCodes.any { it.equals(candidate.code, ignoreCase = true) }
            }
            if (instantMatch != null) {
                val prioritized = listOf(instantMatch) + candidates.filterNot { it.code == instantMatch.code }
                reset()
                return prioritized
            }
        }

        val now = clockMs()
        val cutoff = now - windowMs
        pruneExpired(cutoff)

        for (candidate in candidates) {
            val timestamps = hitHistory.getOrPut(candidate.code) { mutableListOf() }
            timestamps.add(now)
            if (timestamps.size >= requiredHits) {
                val prioritized = listOf(candidate) + candidates.filterNot { it.code == candidate.code }
                reset()
                return prioritized
            }
        }
        return null
    }

    fun reset() {
        hitHistory.clear()
    }

    private fun pruneExpired(cutoff: Long) {
        val iterator = hitHistory.entries.iterator()
        while (iterator.hasNext()) {
            val entry = iterator.next()
            entry.value.removeAll { it < cutoff }
            if (entry.value.isEmpty()) {
                iterator.remove()
            }
        }
    }
}

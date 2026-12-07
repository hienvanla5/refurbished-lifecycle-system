package com.hienvla05.deviceinspection.domain.scoring

import java.math.BigDecimal
import java.math.RoundingMode

enum class InspectionResultStatus(val apiValue: String) {
    PASS("PASS"),
    DEGRADED("DEGRADED"),
    FAIL_REPLACE("FAIL_REPLACE");

    companion object {
        fun fromApiValue(raw: String): InspectionResultStatus =
            entries.firstOrNull { it.apiValue.equals(raw.trim(), ignoreCase = true) }
                ?: throw IllegalArgumentException("Trạng thái đánh giá không hợp lệ: $raw")
    }
}

enum class OverallGrade(val apiValue: String) {
    A("A"),
    B("B"),
    C("C"),
    REJECTED("REJECTED");

    companion object {
        fun fromApiValue(raw: String): OverallGrade =
            entries.firstOrNull { it.apiValue.equals(raw.trim(), ignoreCase = true) }
                ?: throw IllegalArgumentException("Phân hạng không hợp lệ: $raw")
    }
}

data class ScoringItemInput(
    val criteriaId: String,
    val resultStatus: InspectionResultStatus,
    val deductedPoints: Int,
    val isCritical: Boolean = false,
    val partCost: BigDecimal = ZERO_AMOUNT,
)

data class CriterionRuleBound(
    val criteriaId: String,
    val minDeduction: Int,
    val maxDeduction: Int,
    val isCritical: Boolean = false,
)

data class InspectionScoringResult(
    val overallScore: Int,
    val overallGrade: OverallGrade,
    val rawDeductedPoints: Int,
    val restoredPoints: Int,
    val effectiveDeductedPoints: Int,
    val totalReplacementCost: BigDecimal,
    val suggestedPrice: BigDecimal,
    val isRejected: Boolean,
    val requiresRefurbish: Boolean,
    val recommendedWarrantyMonths: Int?,
    val effectiveReplacementCriteriaIds: List<String>,
    val hasMajorModuleReplacement: Boolean,
    val rejectedReasons: List<String>,
)

private val ZERO_AMOUNT = BigDecimal("0.00")

/**
 * Động cơ chấm điểm, phân hạng ưu tiên (REJECTED -> A -> B -> C) & định giá thu mua trên Android.
 * Triển khai đồng nhất 100% với backend/app/services/inspection_pricing_service.py
 * và docs/specs/scoring_test_vectors.json (BR-03).
 */
object InspectionScoringEngine {

    const val BASE_SCORE = 100
    const val MIN_SCORE = 0
    const val REJECTED_BELOW_SCORE = 60
    const val GRADE_A_MIN_SCORE = 90
    const val GRADE_B_MIN_SCORE = 75
    const val GRADE_C_MIN_SCORE = 60
    const val EXPECTED_CRITERIA_COUNT = 25

    val CRITICAL_CRITERIA_IDS: Set<String> = setOf("CK25")

    val MAJOR_MODULE_CRITERIA_IDS: Set<String> = setOf(
        "CK04",
        "CK05",
        "CK06",
        "CK07",
        "CK12",
        "CK13",
        "CK19",
        "CK20",
        "CK22",
        "CK23",
    )

    val WARRANTY_MONTHS_BY_GRADE: Map<OverallGrade, Int> = mapOf(
        OverallGrade.A to 12,
        OverallGrade.B to 6,
        OverallGrade.C to 3,
    )

    fun parseDecimalOrZero(raw: String?): BigDecimal {
        val cleaned = raw?.trim().orEmpty()
        if (cleaned.isEmpty()) return ZERO_AMOUNT
        return runCatching { BigDecimal(cleaned) }.getOrDefault(ZERO_AMOUNT)
    }

    fun recommendedWarrantyMonths(grade: OverallGrade): Int? = WARRANTY_MONTHS_BY_GRADE[grade]

    fun validateItems(
        items: List<ScoringItemInput>,
        criteriaRules: Map<String, CriterionRuleBound>? = null,
        requireAllCriteria: Boolean = false,
    ) {
        val seenIds = mutableSetOf<String>()
        for (item in items) {
            val cleanedId = item.criteriaId.trim().uppercase()
            require(cleanedId.isNotEmpty()) { "Mã hạng mục kiểm định không được để trống" }
            require(seenIds.add(cleanedId)) { "Hạng mục kiểm định bị trùng lặp" }
            require(item.deductedPoints >= 0) { "Điểm trừ không được âm" }
            require(item.partCost >= BigDecimal.ZERO) { "Chi phí linh kiện không được âm" }

            if (item.resultStatus == InspectionResultStatus.PASS) {
                require(item.deductedPoints == 0) {
                    "Hạng mục đạt chuẩn phải có điểm trừ bằng 0"
                }
            }

            if (criteriaRules != null) {
                val rule = criteriaRules[cleanedId]
                    ?: throw IllegalArgumentException("Không tìm thấy hạng mục trong danh mục kiểm định")
                if (item.resultStatus == InspectionResultStatus.DEGRADED ||
                    item.resultStatus == InspectionResultStatus.FAIL_REPLACE
                ) {
                    require(item.deductedPoints in rule.minDeduction..rule.maxDeduction) {
                        "Điểm trừ phải nằm trong khoảng ${rule.minDeduction} đến ${rule.maxDeduction}"
                    }
                }
            }
        }

        if (requireAllCriteria) {
            if (criteriaRules != null) {
                val missingCount = criteriaRules.keys.count { it !in seenIds }
                require(missingCount == 0) {
                    "Phiếu kiểm định chưa đủ ${criteriaRules.size} hạng mục (còn thiếu $missingCount mục)"
                }
            } else {
                require(seenIds.size == EXPECTED_CRITERIA_COUNT) {
                    "Phiếu kiểm định bắt buộc đủ $EXPECTED_CRITERIA_COUNT hạng mục"
                }
            }
        }
    }

    data class ScoreBreakdown(
        val overallScore: Int,
        val rawDeductedPoints: Int,
        val restoredPoints: Int,
        val effectiveDeductedPoints: Int,
    )

    fun computeOverallScore(
        items: List<ScoringItemInput>,
        replacedCriteriaIds: Set<String> = emptySet(),
    ): ScoreBreakdown {
        val normalizedReplaced = replacedCriteriaIds.map { it.trim().uppercase() }.toSet()
        var rawDeducted = 0
        var restoredPoints = 0

        for (item in items) {
            if (item.resultStatus == InspectionResultStatus.PASS) continue
            val cleanedId = item.criteriaId.trim().uppercase()
            rawDeducted += item.deductedPoints
            if (cleanedId in normalizedReplaced) {
                restoredPoints += item.deductedPoints
            }
        }

        val effectiveDeducted = maxOf(0, rawDeducted - restoredPoints)
        val overallScore = maxOf(MIN_SCORE, BASE_SCORE - effectiveDeducted)
        return ScoreBreakdown(
            overallScore = overallScore,
            rawDeductedPoints = rawDeducted,
            restoredPoints = restoredPoints,
            effectiveDeductedPoints = effectiveDeducted,
        )
    }

    data class GradeDecision(
        val overallGrade: OverallGrade,
        val effectiveReplacementCriteriaIds: List<String>,
        val hasMajorModuleReplacement: Boolean,
        val rejectedReasons: List<String>,
    )

    fun determineOverallGrade(
        overallScore: Int,
        items: List<ScoringItemInput>,
        replacedCriteriaIds: Set<String> = emptySet(),
        criteriaRules: Map<String, CriterionRuleBound>? = null,
    ): GradeDecision {
        val normalizedReplaced = replacedCriteriaIds.map { it.trim().uppercase() }.toSet()
        val failReplaceIds = items
            .filter { it.resultStatus == InspectionResultStatus.FAIL_REPLACE }
            .map { it.criteriaId.trim().uppercase() }
            .toSet()

        val effectiveReplacements = (failReplaceIds + normalizedReplaced).sorted()
        val hasMajorModuleReplacement = effectiveReplacements.any { it in MAJOR_MODULE_CRITERIA_IDS }

        val criticalFailedIds = items
            .filter { it.resultStatus == InspectionResultStatus.FAIL_REPLACE }
            .mapNotNull { item ->
                val cleanedId = item.criteriaId.trim().uppercase()
                val ruleCritical = criteriaRules?.get(cleanedId)?.isCritical ?: false
                if (item.isCritical || ruleCritical || cleanedId in CRITICAL_CRITERIA_IDS) {
                    cleanedId
                } else {
                    null
                }
            }
            .distinct()
            .sorted()

        val rejectedReasons = mutableListOf<String>()
        if (overallScore < REJECTED_BELOW_SCORE) {
            rejectedReasons += "Tổng điểm kiểm định ($overallScore) thấp hơn ngưỡng $REJECTED_BELOW_SCORE"
        }
        if (criticalFailedIds.isNotEmpty()) {
            rejectedReasons += "Bo mạch chính hư hỏng nặng cần thay thế"
        }

        if (rejectedReasons.isNotEmpty()) {
            return GradeDecision(
                overallGrade = OverallGrade.REJECTED,
                effectiveReplacementCriteriaIds = effectiveReplacements,
                hasMajorModuleReplacement = hasMajorModuleReplacement,
                rejectedReasons = rejectedReasons,
            )
        }

        if (overallScore >= GRADE_A_MIN_SCORE && effectiveReplacements.isEmpty()) {
            return GradeDecision(
                overallGrade = OverallGrade.A,
                effectiveReplacementCriteriaIds = effectiveReplacements,
                hasMajorModuleReplacement = hasMajorModuleReplacement,
                rejectedReasons = emptyList(),
            )
        }

        if (hasMajorModuleReplacement) {
            return GradeDecision(
                overallGrade = OverallGrade.C,
                effectiveReplacementCriteriaIds = effectiveReplacements,
                hasMajorModuleReplacement = hasMajorModuleReplacement,
                rejectedReasons = emptyList(),
            )
        }

        if (overallScore >= GRADE_B_MIN_SCORE) {
            return GradeDecision(
                overallGrade = OverallGrade.B,
                effectiveReplacementCriteriaIds = effectiveReplacements,
                hasMajorModuleReplacement = hasMajorModuleReplacement,
                rejectedReasons = emptyList(),
            )
        }

        return GradeDecision(
            overallGrade = OverallGrade.C,
            effectiveReplacementCriteriaIds = effectiveReplacements,
            hasMajorModuleReplacement = hasMajorModuleReplacement,
            rejectedReasons = emptyList(),
        )
    }

    fun computeSuggestedPrice(
        baseMarketPrice: BigDecimal,
        overallScore: Int,
        totalReplacementCost: BigDecimal,
    ): BigDecimal {
        require(baseMarketPrice >= BigDecimal.ZERO) { "Giá tham chiếu không được âm" }
        require(totalReplacementCost >= BigDecimal.ZERO) { "Chi phí linh kiện không được âm" }

        // Dịch dấu thập phân sang trái 2 chữ số (chia đúng cho 100 không mất độ chính xác)
        val grossValue = baseMarketPrice
            .multiply(BigDecimal.valueOf(overallScore.toLong()))
            .movePointLeft(2)
        val netValue = grossValue.subtract(totalReplacementCost)
        val clamped = if (netValue < BigDecimal.ZERO) ZERO_AMOUNT else netValue
        return clamped.setScale(2, RoundingMode.HALF_UP)
    }

    fun evaluate(
        items: List<ScoringItemInput>,
        baseMarketPrice: BigDecimal,
        totalReplacementCost: BigDecimal? = null,
        replacedCriteriaIds: Set<String> = emptySet(),
        criteriaRules: Map<String, CriterionRuleBound>? = null,
        requireAllCriteria: Boolean = false,
    ): InspectionScoringResult {
        validateItems(
            items = items,
            criteriaRules = criteriaRules,
            requireAllCriteria = requireAllCriteria,
        )

        val resolvedCost = if (totalReplacementCost == null) {
            items
                .filter { it.resultStatus == InspectionResultStatus.FAIL_REPLACE }
                .fold(ZERO_AMOUNT) { acc, item -> acc.add(item.partCost) }
                .setScale(2, RoundingMode.HALF_UP)
        } else {
            require(totalReplacementCost >= BigDecimal.ZERO) { "Chi phí linh kiện không được âm" }
            totalReplacementCost.setScale(2, RoundingMode.HALF_UP)
        }

        val scoreBreakdown = computeOverallScore(
            items = items,
            replacedCriteriaIds = replacedCriteriaIds,
        )
        val gradeDecision = determineOverallGrade(
            overallScore = scoreBreakdown.overallScore,
            items = items,
            replacedCriteriaIds = replacedCriteriaIds,
            criteriaRules = criteriaRules,
        )
        val suggestedPrice = computeSuggestedPrice(
            baseMarketPrice = baseMarketPrice,
            overallScore = scoreBreakdown.overallScore,
            totalReplacementCost = resolvedCost,
        )

        val normalizedReplaced = replacedCriteriaIds.map { it.trim().uppercase() }.toSet()
        val pendingFailReplace = items
            .filter { it.resultStatus == InspectionResultStatus.FAIL_REPLACE }
            .map { it.criteriaId.trim().uppercase() }
            .toSet() - normalizedReplaced
        val isRejected = gradeDecision.overallGrade == OverallGrade.REJECTED
        val requiresRefurbish = !isRejected && pendingFailReplace.isNotEmpty()

        return InspectionScoringResult(
            overallScore = scoreBreakdown.overallScore,
            overallGrade = gradeDecision.overallGrade,
            rawDeductedPoints = scoreBreakdown.rawDeductedPoints,
            restoredPoints = scoreBreakdown.restoredPoints,
            effectiveDeductedPoints = scoreBreakdown.effectiveDeductedPoints,
            totalReplacementCost = resolvedCost,
            suggestedPrice = suggestedPrice,
            isRejected = isRejected,
            requiresRefurbish = requiresRefurbish,
            recommendedWarrantyMonths = recommendedWarrantyMonths(gradeDecision.overallGrade),
            effectiveReplacementCriteriaIds = gradeDecision.effectiveReplacementCriteriaIds,
            hasMajorModuleReplacement = gradeDecision.hasMajorModuleReplacement,
            rejectedReasons = gradeDecision.rejectedReasons,
        )
    }

    /**
     * Gợi ý nhóm linh kiện kho phù hợp nhất cho từng hạng mục kiểm định (AND-011),
     * giúp kỹ thuật viên tìm nhanh linh kiện tương thích mà không phụ thuộc AI.
     */
    fun recommendedPartCategoryFor(criteriaId: String): String? = when (criteriaId.trim().uppercase()) {
        "CK04", "CK05", "CK06", "CK07" -> "MAN_HINH"
        "CK08", "CK09" -> "PIN"
        "CK10", "CK11", "CK24" -> "CONG_SAC"
        "CK12", "CK13", "CK14" -> "CAMERA"
        "CK15", "CK16", "CK17" -> "AM_THANH"
        "CK18", "CK19", "CK20", "CK21", "CK22", "CK23", "CK25" -> "IC_BO_MACH"
        else -> null
    }
}

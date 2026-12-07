package com.hienvla05.deviceinspection

import com.google.gson.Gson
import com.google.gson.annotations.SerializedName
import com.hienvla05.deviceinspection.data.media.DefectPhotoCompressor
import com.hienvla05.deviceinspection.domain.scoring.CriterionRuleBound
import com.hienvla05.deviceinspection.domain.scoring.InspectionResultStatus
import com.hienvla05.deviceinspection.domain.scoring.InspectionScoringEngine
import com.hienvla05.deviceinspection.domain.scoring.OverallGrade
import com.hienvla05.deviceinspection.domain.scoring.ScoringItemInput
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.math.BigDecimal

class InspectionScoringEngineTest {

    private data class VectorFile(
        @SerializedName("vectors") val vectors: List<ScoringVector>,
    )

    private data class ScoringVector(
        @SerializedName("vector_id") val vectorId: String,
        @SerializedName("ac_ref") val acRef: String,
        @SerializedName("base_market_price") val baseMarketPrice: String,
        @SerializedName("total_replacement_cost") val totalReplacementCost: String,
        @SerializedName("replaced_criteria_ids") val replacedCriteriaIds: List<String>,
        @SerializedName("non_pass_items") val nonPassItems: List<VectorNonPassItem>,
        @SerializedName("expected") val expected: VectorExpected,
    )

    private data class VectorNonPassItem(
        @SerializedName("criteria_id") val criteriaId: String,
        @SerializedName("result_status") val resultStatus: String,
        @SerializedName("deducted_points") val deductedPoints: Int,
    )

    private data class VectorExpected(
        @SerializedName("overall_score") val overallScore: Int,
        @SerializedName("overall_grade") val overallGrade: String,
        @SerializedName("total_replacement_cost") val totalReplacementCost: String,
        @SerializedName("suggested_price") val suggestedPrice: String,
        @SerializedName("is_rejected") val isRejected: Boolean,
        @SerializedName("recommended_warranty_months") val recommendedWarrantyMonths: Int?,
    )

    private data class Bm02CriteriaFile(
        @SerializedName("criteria") val criteria: List<Bm02Criterion>,
    )

    private data class Bm02Criterion(
        @SerializedName("criteria_id") val criteriaId: String,
        @SerializedName("min_deduction") val minDeduction: Int,
        @SerializedName("max_deduction") val maxDeduction: Int,
        @SerializedName("is_critical") val isCritical: Boolean,
    )

    private fun resolveSpecFile(relativePath: String): File {
        val candidates = listOf(
            File(relativePath),
            File("..", relativePath),
            File("../..", relativePath),
            File("../../..", relativePath),
        )
        return candidates.firstOrNull { it.isFile }
            ?: error("Không tìm thấy tệp đặc tả '$relativePath' từ user.dir=${System.getProperty("user.dir")}")
    }

    private fun loadAll25CriteriaRules(): Map<String, CriterionRuleBound> {
        val file = resolveSpecFile("docs/specs/05-checklist-bm02.json")
        val parsed = Gson().fromJson(file.readText(Charsets.UTF_8), Bm02CriteriaFile::class.java)
        assertEquals(25, parsed.criteria.size)
        return parsed.criteria.associate { row ->
            row.criteriaId.uppercase() to CriterionRuleBound(
                criteriaId = row.criteriaId.uppercase(),
                minDeduction = row.minDeduction,
                maxDeduction = row.maxDeduction,
                isCritical = row.isCritical,
            )
        }
    }

    private fun buildFull25Items(
        rules: Map<String, CriterionRuleBound>,
        nonPassItems: List<VectorNonPassItem>,
    ): List<ScoringItemInput> {
        val overrideById = nonPassItems.associateBy { it.criteriaId.trim().uppercase() }
        return rules.values.map { rule ->
            val override = overrideById[rule.criteriaId]
            if (override != null) {
                ScoringItemInput(
                    criteriaId = rule.criteriaId,
                    resultStatus = InspectionResultStatus.fromApiValue(override.resultStatus),
                    deductedPoints = override.deductedPoints,
                    isCritical = rule.isCritical,
                )
            } else {
                ScoringItemInput(
                    criteriaId = rule.criteriaId,
                    resultStatus = InspectionResultStatus.PASS,
                    deductedPoints = 0,
                    isCritical = rule.isCritical,
                )
            }
        }
    }

    @Test
    fun rdl_05_us_001_tc_01_all16SharedScoringVectorsMatchPythonBackend100Percent() {
        val rules = loadAll25CriteriaRules()
        val vectorFile = resolveSpecFile("docs/specs/scoring_test_vectors.json")
        val parsed = Gson().fromJson(vectorFile.readText(Charsets.UTF_8), VectorFile::class.java)

        assertTrue(
            "Expected at least 16 shared scoring vectors",
            parsed.vectors.size >= 16,
        )

        for (vector in parsed.vectors) {
            val items = buildFull25Items(rules = rules, nonPassItems = vector.nonPassItems)
            val actual = InspectionScoringEngine.evaluate(
                items = items,
                baseMarketPrice = BigDecimal(vector.baseMarketPrice),
                totalReplacementCost = BigDecimal(vector.totalReplacementCost),
                replacedCriteriaIds = vector.replacedCriteriaIds.toSet(),
                criteriaRules = rules,
                requireAllCriteria = true,
            )

            assertEquals(
                "[${vector.vectorId}] overall_score mismatch",
                vector.expected.overallScore,
                actual.overallScore,
            )
            assertEquals(
                "[${vector.vectorId}] overall_grade mismatch",
                vector.expected.overallGrade,
                actual.overallGrade.apiValue,
            )
            assertEquals(
                "[${vector.vectorId}] total_replacement_cost mismatch",
                BigDecimal(vector.expected.totalReplacementCost),
                actual.totalReplacementCost,
            )
            assertEquals(
                "[${vector.vectorId}] suggested_price mismatch",
                BigDecimal(vector.expected.suggestedPrice),
                actual.suggestedPrice,
            )
            assertEquals(
                "[${vector.vectorId}] is_rejected mismatch",
                vector.expected.isRejected,
                actual.isRejected,
            )
            assertEquals(
                "[${vector.vectorId}] recommended_warranty_months mismatch",
                vector.expected.recommendedWarrantyMonths,
                actual.recommendedWarrantyMonths,
            )
        }
    }

    @Test
    fun rdl_05_us_001_tc_02_priorityOrderRejectedThenAThenBThenC() {
        val rules = loadAll25CriteriaRules()

        // Ca 1: Score=92 nhưng có thay pin CK08 -> Hạng B (không phải A)
        val batteryCase = InspectionScoringEngine.evaluate(
            items = buildFull25Items(
                rules,
                listOf(
                    VectorNonPassItem("CK01", "DEGRADED", 8),
                    VectorNonPassItem("CK08", "FAIL_REPLACE", 4),
                ),
            ),
            baseMarketPrice = BigDecimal("15000000.00"),
            totalReplacementCost = BigDecimal("650000.00"),
            replacedCriteriaIds = setOf("CK08"),
            criteriaRules = rules,
            requireAllCriteria = true,
        )
        assertEquals(92, batteryCase.overallScore)
        assertEquals(OverallGrade.B, batteryCase.overallGrade)
        assertFalse(batteryCase.isRejected)

        // Ca 2a: Score=58 (< 60) -> REJECTED
        val lowScoreCase = InspectionScoringEngine.evaluate(
            items = buildFull25Items(
                rules,
                listOf(
                    VectorNonPassItem("CK04", "DEGRADED", 22),
                    VectorNonPassItem("CK06", "DEGRADED", 20),
                ),
            ),
            baseMarketPrice = BigDecimal("17000000.00"),
            criteriaRules = rules,
            requireAllCriteria = true,
        )
        assertEquals(58, lowScoreCase.overallScore)
        assertEquals(OverallGrade.REJECTED, lowScoreCase.overallGrade)
        assertTrue(lowScoreCase.isRejected)
        assertTrue(lowScoreCase.rejectedReasons.isNotEmpty())

        // Ca 2b: CK25 FAIL_REPLACE với Score=85 -> REJECTED
        val criticalCase = InspectionScoringEngine.evaluate(
            items = buildFull25Items(
                rules,
                listOf(VectorNonPassItem("CK25", "FAIL_REPLACE", 15)),
            ),
            baseMarketPrice = BigDecimal("24500000.00"),
            criteriaRules = rules,
            requireAllCriteria = true,
        )
        assertEquals(85, criticalCase.overallScore)
        assertEquals(OverallGrade.REJECTED, criticalCase.overallGrade)
        assertTrue(criticalCase.isRejected)
    }

    @Test
    fun validateItems_rejectsOutOfRangeDeductionAndMissingCriteria_andSumsPartCosts() {
        val rules = loadAll25CriteriaRules()

        // Tổng hợp tự động chi phí linh kiện từ FAIL_REPLACE items
        val autoCostResult = InspectionScoringEngine.evaluate(
            items = listOf(
                ScoringItemInput("CK01", InspectionResultStatus.DEGRADED, 4),
                ScoringItemInput(
                    criteriaId = "CK08",
                    resultStatus = InspectionResultStatus.FAIL_REPLACE,
                    deductedPoints = 8,
                    partCost = BigDecimal("650000.00"),
                ),
            ),
            baseMarketPrice = BigDecimal("15000000.00"),
            criteriaRules = rules,
            requireAllCriteria = false,
        )
        assertEquals(88, autoCostResult.overallScore)
        assertEquals(OverallGrade.B, autoCostResult.overallGrade)
        assertEquals(BigDecimal("650000.00"), autoCostResult.totalReplacementCost)
        assertEquals(BigDecimal("12550000.00"), autoCostResult.suggestedPrice)

        // Lỗi khi thiếu 24/25 với requireAllCriteria = true
        val incomplete24 = rules.values.take(24).map {
            ScoringItemInput(it.criteriaId, InspectionResultStatus.PASS, 0, it.isCritical)
        }
        val incompleteError = runCatching {
            InspectionScoringEngine.validateItems(
                items = incomplete24,
                criteriaRules = rules,
                requireAllCriteria = true,
            )
        }.exceptionOrNull()
        assertNotNull(incompleteError)

        // Lỗi khi điểm trừ vượt khung [min..max] (CK08 chỉ [3..8])
        val outOfRangeError = runCatching {
            InspectionScoringEngine.validateItems(
                items = listOf(ScoringItemInput("CK08", InspectionResultStatus.FAIL_REPLACE, 12)),
                criteriaRules = rules,
                requireAllCriteria = false,
            )
        }.exceptionOrNull()
        assertNotNull(outOfRangeError)
    }

    @Test
    fun defectPhotoCompressor_dimensionAndSampleSizeCalculationsStayWithin1600Px() {
        val (w1, h1) = DefectPhotoCompressor.calculateTargetDimensions(4000, 3000, 1600)
        assertEquals(1600, w1)
        assertEquals(1200, h1)

        val (w2, h2) = DefectPhotoCompressor.calculateTargetDimensions(1200, 900, 1600)
        assertEquals(1200, w2)
        assertEquals(900, h2)

        assertEquals(2, DefectPhotoCompressor.calculateInSampleSize(4000, 3000, 1600))
        assertEquals(1, DefectPhotoCompressor.calculateInSampleSize(1200, 900, 1600))
    }
}

package com.hienvla05.deviceinspection.data.remote.dto

import com.google.gson.annotations.SerializedName

data class AiFailedCriterionInputDto(
    @SerializedName("criteria_id") val criteriaId: String,
    @SerializedName("result_status") val resultStatus: String,
    @SerializedName("note") val note: String? = null,
)

data class AiDiagnoseRequestDto(
    @SerializedName("device_id") val deviceId: String,
    @SerializedName("symptom") val symptom: String,
    @SerializedName("failed_criteria") val failedCriteria: List<AiFailedCriterionInputDto>? = null,
    @SerializedName("focus_criteria_id") val focusCriteriaId: String? = null,
    @SerializedName("preferred_category") val preferredCategory: String? = null,
)

data class AiDiagnoseDeviceSummaryDto(
    @SerializedName("device_id") val deviceId: String,
    @SerializedName("receipt_code") val receiptCode: String = "",
    @SerializedName("model_id") val modelId: String = "",
    @SerializedName("full_model_name") val fullModelName: String = "",
    @SerializedName("failed_criteria_ids") val failedCriteriaIds: List<String> = emptyList(),
)

data class AiSuggestedPartDto(
    @SerializedName("part_id") val partId: String,
    @SerializedName("part_code") val partCode: String,
    @SerializedName("part_name") val partName: String,
    @SerializedName("category") val category: String,
    @SerializedName("unit_price") val unitPrice: String,
    @SerializedName("stock_quantity") val stockQuantity: Int,
    @SerializedName("min_stock_threshold") val minStockThreshold: Int = 5,
    @SerializedName("is_low_stock") val isLowStock: Boolean = false,
    @SerializedName("is_out_of_stock") val isOutOfStock: Boolean = false,
    @SerializedName("out_of_stock_warning") val outOfStockWarning: Boolean = false,
    @SerializedName("stock_warning_message") val stockWarningMessage: String? = null,
    @SerializedName("technical_note") val technicalNote: String? = null,
) {
    val isEffectivelyOutOfStock: Boolean
        get() = stockQuantity <= 0 || isOutOfStock || outOfStockWarning

    fun toSparePartItemDto(deviceModelId: String = ""): SparePartItemDto {
        val outOfStock = isEffectivelyOutOfStock
        val lowStock = !outOfStock && (isLowStock || stockQuantity <= minStockThreshold)
        val warningLevel = when {
            outOfStock -> "OUT_OF_STOCK"
            lowStock -> "LOW_STOCK"
            else -> "OK"
        }
        val compatList = if (deviceModelId.isNotBlank() && !technicalNote.isNullOrBlank()) {
            listOf(
                PartCompatibilityModelDto(
                    compatibilityId = "ai-$partId-$deviceModelId",
                    partId = partId,
                    modelId = deviceModelId,
                    technicalNote = technicalNote,
                ),
            )
        } else {
            emptyList()
        }
        return SparePartItemDto(
            partId = partId,
            partCode = partCode,
            partName = partName,
            category = category,
            unitPrice = unitPrice,
            stockQuantity = stockQuantity,
            minStockThreshold = minStockThreshold,
            isLowStock = isLowStock || lowStock,
            isOutOfStock = outOfStock,
            stockWarningLevel = warningLevel,
            stockWarningMessage = stockWarningMessage,
            compatibilities = compatList,
        )
    }
}

data class AiDiagnoseResponseDto(
    @SerializedName("device") val device: AiDiagnoseDeviceSummaryDto,
    @SerializedName("diagnosis_text") val diagnosisText: String = "",
    @SerializedName("suggested_parts") val suggestedParts: List<AiSuggestedPartDto> = emptyList(),
    @SerializedName("is_fallback") val isFallback: Boolean = false,
    @SerializedName("fallback_message") val fallbackMessage: String? = null,
    @SerializedName("fallback_reason") val fallbackReason: String? = null,
    @SerializedName("has_out_of_stock_parts") val hasOutOfStockParts: Boolean = false,
    @SerializedName("out_of_stock_part_codes") val outOfStockPartCodes: List<String> = emptyList(),
    @SerializedName("provider") val provider: String = "",
    @SerializedName("model") val model: String = "",
    @SerializedName("tool_calls_count") val toolCallsCount: Int = 0,
    @SerializedName("latency_ms") val latencyMs: Double = 0.0,
    @SerializedName("prompt_word_count") val promptWordCount: Int = 0,
    @SerializedName("response_word_count") val responseWordCount: Int = 0,
    @SerializedName("unverified_codes_stripped") val unverifiedCodesStripped: List<String> = emptyList(),
    @SerializedName("focus_criteria_id") val focusCriteriaId: String? = null,
)

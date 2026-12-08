package com.hienvla05.deviceinspection.data.remote.dto

import com.google.gson.annotations.SerializedName

data class InspectionCriterionDto(
    @SerializedName("criteria_id") val criteriaId: String,
    @SerializedName("group_name") val groupName: String,
    @SerializedName("criteria_name") val criteriaName: String,
    @SerializedName("pass_standard") val passStandard: String,
    @SerializedName("min_deduction") val minDeduction: Int,
    @SerializedName("max_deduction") val maxDeduction: Int,
    @SerializedName("is_critical") val isCritical: Boolean = false,
    @SerializedName("display_order") val displayOrder: Int,
)

data class CriteriaListPayloadDto(
    @SerializedName("form_code") val formCode: String = "BM-02",
    @SerializedName("total") val total: Int,
    @SerializedName("items") val items: List<InspectionCriterionDto>,
)

data class PartCompatibilityModelDto(
    @SerializedName("compatibility_id") val compatibilityId: String,
    @SerializedName("part_id") val partId: String,
    @SerializedName("model_id") val modelId: String,
    @SerializedName("technical_note") val technicalNote: String? = null,
    @SerializedName("device_model") val deviceModel: DeviceModelSummaryDto? = null,
)

data class SparePartItemDto(
    @SerializedName("part_id") val partId: String,
    @SerializedName("part_code") val partCode: String,
    @SerializedName("part_name") val partName: String,
    @SerializedName("category") val category: String,
    @SerializedName("unit_price") val unitPrice: String,
    @SerializedName("stock_quantity") val stockQuantity: Int,
    @SerializedName("min_stock_threshold") val minStockThreshold: Int = 5,
    @SerializedName("is_low_stock") val isLowStock: Boolean = false,
    @SerializedName("is_out_of_stock") val isOutOfStock: Boolean = false,
    @SerializedName("stock_warning_level") val stockWarningLevel: String = "OK",
    @SerializedName("stock_warning_message") val stockWarningMessage: String? = null,
    @SerializedName("updated_at") val updatedAt: String = "",
    @SerializedName("compatibilities") val compatibilities: List<PartCompatibilityModelDto> = emptyList(),
)

data class SparePartListPayloadDto(
    @SerializedName("items") val items: List<SparePartItemDto>,
    @SerializedName("total") val total: Int,
    @SerializedName("page") val page: Int = 1,
    @SerializedName("page_size") val pageSize: Int = 100,
    @SerializedName("total_pages") val totalPages: Int = 1,
    @SerializedName("low_stock_count") val lowStockCount: Int = 0,
    @SerializedName("out_of_stock_count") val outOfStockCount: Int = 0,
)

data class DeviceImageUploadPayloadDto(
    @SerializedName("image") val image: DeviceImageItemDto,
    @SerializedName("device_id") val deviceId: String,
    @SerializedName("status") val status: String,
    @SerializedName("has_required_images") val hasRequiredImages: Boolean = false,
    @SerializedName("ready_for_inspection_queue") val readyForInspectionQueue: Boolean = false,
    @SerializedName("total_images") val totalImages: Int = 0,
)

data class InspectionDetailSubmitDto(
    @SerializedName("criteria_id") val criteriaId: String,
    @SerializedName("result_status") val resultStatus: String,
    @SerializedName("deducted_points") val deductedPoints: Int,
    @SerializedName("suggested_part_id") val suggestedPartId: String? = null,
    @SerializedName("note") val note: String? = null,
    @SerializedName("evidence_image_url") val evidenceImageUrl: String? = null,
)

data class InspectionSubmitRequestDto(
    @SerializedName("device_id") val deviceId: String,
    @SerializedName("client_offline_id") val clientOfflineId: String? = null,
    @SerializedName("details") val details: List<InspectionDetailSubmitDto>,
)

data class SuggestedPartSummaryDto(
    @SerializedName("part_id") val partId: String,
    @SerializedName("part_code") val partCode: String,
    @SerializedName("part_name") val partName: String,
    @SerializedName("category") val category: String,
    @SerializedName("unit_price") val unitPrice: String,
    @SerializedName("stock_quantity") val stockQuantity: Int,
    @SerializedName("is_out_of_stock") val isOutOfStock: Boolean,
)

data class InspectionDetailItemDto(
    @SerializedName("detail_id") val detailId: String,
    @SerializedName("criteria_id") val criteriaId: String,
    @SerializedName("group_name") val groupName: String,
    @SerializedName("criteria_name") val criteriaName: String,
    @SerializedName("pass_standard") val passStandard: String,
    @SerializedName("min_deduction") val minDeduction: Int,
    @SerializedName("max_deduction") val maxDeduction: Int,
    @SerializedName("is_critical") val isCritical: Boolean = false,
    @SerializedName("display_order") val displayOrder: Int,
    @SerializedName("result_status") val resultStatus: String,
    @SerializedName("deducted_points") val deductedPoints: Int,
    @SerializedName("suggested_part_id") val suggestedPartId: String? = null,
    @SerializedName("suggested_part") val suggestedPart: SuggestedPartSummaryDto? = null,
    @SerializedName("note") val note: String? = null,
    @SerializedName("evidence_image_url") val evidenceImageUrl: String? = null,
)

data class InspectionRecordPayloadDto(
    @SerializedName("record_id") val recordId: String,
    @SerializedName("device_id") val deviceId: String,
    @SerializedName("receipt_code") val receiptCode: String,
    @SerializedName("imei_1") val imei1: String,
    @SerializedName("device_status") val deviceStatus: String,
    @SerializedName("device_model") val deviceModel: DeviceModelSummaryDto,
    @SerializedName("technician_id") val technicianId: String,
    @SerializedName("technician_name") val technicianName: String? = null,
    @SerializedName("client_offline_id") val clientOfflineId: String? = null,
    @SerializedName("overall_score") val overallScore: Int,
    @SerializedName("overall_grade") val overallGrade: String,
    @SerializedName("total_replacement_cost") val totalReplacementCost: String,
    @SerializedName("suggested_price") val suggestedPrice: String? = null,
    @SerializedName("final_retail_price") val finalRetailPrice: String? = null,
    @SerializedName("seller_agreed") val sellerAgreed: Boolean? = null,
    @SerializedName("is_locked") val isLocked: Boolean = false,
    @SerializedName("created_at") val createdAt: String = "",
    @SerializedName("is_rejected") val isRejected: Boolean = false,
    @SerializedName("requires_refurbish") val requiresRefurbish: Boolean = false,
    @SerializedName("total_replacements") val totalReplacements: Int = 0,
    @SerializedName("completed_replacements") val completedReplacements: Int = 0,
    @SerializedName("pending_replacements") val pendingReplacements: Int = 0,
    @SerializedName("is_refurbish_completed") val isRefurbishCompleted: Boolean = false,
    @SerializedName("ready_for_lock") val readyForLock: Boolean = false,
    @SerializedName("recommended_warranty_months") val recommendedWarrantyMonths: Int? = null,
    @SerializedName("rejected_reasons") val rejectedReasons: List<String> = emptyList(),
    @SerializedName("is_idempotent_replay") val isIdempotentReplay: Boolean = false,
    @SerializedName("details") val details: List<InspectionDetailItemDto> = emptyList(),
)

data class DeviceInspectionSummaryDto(
    @SerializedName("record_id") val recordId: String,
    @SerializedName("technician_id") val technicianId: String,
    @SerializedName("technician_name") val technicianName: String? = null,
    @SerializedName("overall_score") val overallScore: Int,
    @SerializedName("overall_grade") val overallGrade: String,
    @SerializedName("total_replacement_cost") val totalReplacementCost: String,
    @SerializedName("suggested_price") val suggestedPrice: String? = null,
    @SerializedName("seller_agreed") val sellerAgreed: Boolean? = null,
    @SerializedName("is_locked") val isLocked: Boolean = false,
    @SerializedName("created_at") val createdAt: String? = null,
)

data class DeviceReplacementSummaryDto(
    @SerializedName("replacement_id") val replacementId: String,
    @SerializedName("record_id") val recordId: String,
    @SerializedName("part_id") val partId: String,
    @SerializedName("part_code") val partCode: String,
    @SerializedName("part_name") val partName: String,
    @SerializedName("criteria_id") val criteriaId: String? = null,
    @SerializedName("quantity") val quantity: Int = 1,
    @SerializedName("unit_cost_snapshot") val unitCostSnapshot: String? = "0.00",
    @SerializedName("approved_by") val approvedBy: String? = null,
    @SerializedName("approved_by_name") val approvedByName: String? = null,
    @SerializedName("replaced_by") val replacedBy: String? = null,
    @SerializedName("replaced_by_name") val replacedByName: String? = null,
    @SerializedName("replaced_at") val replacedAt: String? = null,
) {
    val isCompleted: Boolean get() = !replacedBy.isNullOrBlank()
}

data class CompleteRefurbishRequestDto(
    @SerializedName("replacement_ids") val replacementIds: List<String>? = null,
    @SerializedName("note") val note: String? = null,
)

data class RefurbishedReplacementItemDto(
    @SerializedName("replacement_id") val replacementId: String,
    @SerializedName("criteria_id") val criteriaId: String? = null,
    @SerializedName("part_id") val partId: String,
    @SerializedName("part_code") val partCode: String,
    @SerializedName("part_name") val partName: String,
    @SerializedName("category") val category: String? = null,
    @SerializedName("quantity") val quantity: Int = 1,
    @SerializedName("unit_cost_snapshot") val unitCostSnapshot: String? = "0.00",
    @SerializedName("approved_by") val approvedBy: String? = null,
    @SerializedName("approved_by_name") val approvedByName: String? = null,
    @SerializedName("replaced_by") val replacedBy: String? = null,
    @SerializedName("replaced_by_name") val replacedByName: String? = null,
    @SerializedName("replaced_at") val replacedAt: String? = null,
    @SerializedName("is_completed") val isCompleted: Boolean = false,
    @SerializedName("completed_in_this_request") val completedInThisRequest: Boolean = false,
)

data class CompleteRefurbishPayloadDto(
    @SerializedName("record_id") val recordId: String,
    @SerializedName("device_id") val deviceId: String,
    @SerializedName("receipt_code") val receiptCode: String,
    @SerializedName("imei_1") val imei1: String,
    @SerializedName("device_status") val deviceStatus: String,
    @SerializedName("previous_overall_score") val previousOverallScore: Int,
    @SerializedName("overall_score") val overallScore: Int,
    @SerializedName("restored_points") val restoredPoints: Int,
    @SerializedName("previous_overall_grade") val previousOverallGrade: String,
    @SerializedName("overall_grade") val overallGrade: String,
    @SerializedName("has_major_module_replacement") val hasMajorModuleReplacement: Boolean = false,
    @SerializedName("recommended_warranty_months") val recommendedWarrantyMonths: Int? = null,
    @SerializedName("total_replacement_cost") val totalReplacementCost: String? = "0.00",
    @SerializedName("suggested_price") val suggestedPrice: String? = null,
    @SerializedName("completed_by") val completedBy: String? = null,
    @SerializedName("completed_by_name") val completedByName: String? = null,
    @SerializedName("completed_at") val completedAt: String? = null,
    @SerializedName("total_replacements") val totalReplacements: Int = 0,
    @SerializedName("completed_replacements") val completedReplacements: Int = 0,
    @SerializedName("pending_replacements") val pendingReplacements: Int = 0,
    @SerializedName("is_refurbish_completed") val isRefurbishCompleted: Boolean = false,
    @SerializedName("ready_for_lock") val readyForLock: Boolean = false,
    @SerializedName("restored_criteria_ids") val restoredCriteriaIds: List<String> = emptyList(),
    @SerializedName("items") val items: List<RefurbishedReplacementItemDto> = emptyList(),
    @SerializedName("next_step_hint") val nextStepHint: String? = null,
)

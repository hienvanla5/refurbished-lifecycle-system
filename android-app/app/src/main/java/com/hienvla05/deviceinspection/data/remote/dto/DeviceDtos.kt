package com.hienvla05.deviceinspection.data.remote.dto

import com.google.gson.annotations.SerializedName

data class DeviceModelSummaryDto(
    @SerializedName("model_id") val modelId: String,
    @SerializedName("device_type") val deviceType: String,
    @SerializedName("brand") val brand: String,
    @SerializedName("model_name") val modelName: String,
    @SerializedName("storage_capacity") val storageCapacity: String,
    @SerializedName("base_market_price") val baseMarketPrice: String,
)

data class MaskedSellerDto(
    @SerializedName("customer_id") val customerId: String,
    @SerializedName("full_name") val fullName: String,
    @SerializedName("customer_type") val customerType: String,
    @SerializedName("masked_phone_number") val maskedPhoneNumber: String,
    @SerializedName("masked_cccd_number") val maskedCccdNumber: String? = null,
)

data class DeviceListItemDto(
    @SerializedName("device_id") val deviceId: String,
    @SerializedName("receipt_code") val receiptCode: String,
    @SerializedName("model_id") val modelId: String,
    @SerializedName("imei_1") val imei1: String,
    @SerializedName("imei_2") val imei2: String? = null,
    @SerializedName("serial_number") val serialNumber: String? = null,
    @SerializedName("color") val color: String? = null,
    @SerializedName("status") val status: String,
    @SerializedName("has_required_images") val hasRequiredImages: Boolean = false,
    @SerializedName("ready_for_inspection_queue") val readyForInspectionQueue: Boolean = false,
    @SerializedName("uploaded_required_image_types") val uploadedRequiredImageTypes: List<String> = emptyList(),
    @SerializedName("missing_image_types") val missingImageTypes: List<String> = emptyList(),
    @SerializedName("total_images") val totalImages: Int = 0,
    @SerializedName("thumbnail_url") val thumbnailUrl: String? = null,
    @SerializedName("latest_grade") val latestGrade: String? = null,
    @SerializedName("latest_score") val latestScore: Int? = null,
    @SerializedName("replacement_count") val replacementCount: Int = 0,
    @SerializedName("created_at") val createdAt: String,
    @SerializedName("updated_at") val updatedAt: String,
    @SerializedName("device_model") val deviceModel: DeviceModelSummaryDto,
    @SerializedName("seller") val seller: MaskedSellerDto? = null,
)

data class DeviceListPayloadDto(
    @SerializedName("items") val items: List<DeviceListItemDto>,
    @SerializedName("total") val total: Int,
    @SerializedName("page") val page: Int,
    @SerializedName("page_size") val pageSize: Int,
    @SerializedName("total_pages") val totalPages: Int,
)

data class DeviceImageItemDto(
    @SerializedName("image_id") val imageId: String,
    @SerializedName("device_id") val deviceId: String,
    @SerializedName("image_type") val imageType: String,
    @SerializedName("image_url") val imageUrl: String,
    @SerializedName("uploaded_by") val uploadedBy: String,
    @SerializedName("created_at") val createdAt: String,
)

data class DeviceDetailDto(
    @SerializedName("device_id") val deviceId: String,
    @SerializedName("receipt_code") val receiptCode: String,
    @SerializedName("model_id") val modelId: String,
    @SerializedName("received_by_name") val receivedByName: String? = null,
    @SerializedName("imei_1") val imei1: String,
    @SerializedName("imei_2") val imei2: String? = null,
    @SerializedName("serial_number") val serialNumber: String? = null,
    @SerializedName("color") val color: String? = null,
    @SerializedName("accessories_note") val accessoriesNote: String? = null,
    @SerializedName("initial_condition_note") val initialConditionNote: String? = null,
    @SerializedName("status") val status: String,
    @SerializedName("has_required_images") val hasRequiredImages: Boolean = false,
    @SerializedName("ready_for_inspection_queue") val readyForInspectionQueue: Boolean = false,
    @SerializedName("uploaded_required_image_types") val uploadedRequiredImageTypes: List<String> = emptyList(),
    @SerializedName("missing_image_types") val missingImageTypes: List<String> = emptyList(),
    @SerializedName("total_images") val totalImages: Int = 0,
    @SerializedName("created_at") val createdAt: String,
    @SerializedName("updated_at") val updatedAt: String,
    @SerializedName("device_model") val deviceModel: DeviceModelSummaryDto,
    @SerializedName("images") val images: List<DeviceImageItemDto> = emptyList(),
    @SerializedName("latest_inspection") val latestInspection: DeviceInspectionSummaryDto? = null,
    @SerializedName("replacements") val replacements: List<DeviceReplacementSummaryDto> = emptyList(),
)

data class StartInspectionPayloadDto(
    @SerializedName("device_id") val deviceId: String,
    @SerializedName("receipt_code") val receiptCode: String,
    @SerializedName("model_id") val modelId: String,
    @SerializedName("imei_1") val imei1: String,
    @SerializedName("imei_2") val imei2: String? = null,
    @SerializedName("serial_number") val serialNumber: String? = null,
    @SerializedName("color") val color: String? = null,
    @SerializedName("previous_status") val previousStatus: String,
    @SerializedName("status") val status: String,
    @SerializedName("started_by") val startedBy: String,
    @SerializedName("started_by_name") val startedByName: String,
    @SerializedName("started_at") val startedAt: String,
    @SerializedName("has_required_images") val hasRequiredImages: Boolean,
    @SerializedName("device_model") val deviceModel: DeviceModelSummaryDto,
)

data class DeviceQrLabelPayloadDto(
    @SerializedName("device_id") val deviceId: String,
    @SerializedName("receipt_code") val receiptCode: String,
    @SerializedName("status") val status: String,
    @SerializedName("device_type") val deviceType: String,
    @SerializedName("brand") val brand: String,
    @SerializedName("model_name") val modelName: String,
    @SerializedName("storage_capacity") val storageCapacity: String,
    @SerializedName("color") val color: String? = null,
    @SerializedName("masked_imei") val maskedImei: String,
    @SerializedName("overall_score") val overallScore: Int,
    @SerializedName("overall_grade") val overallGrade: String,
    @SerializedName("final_retail_price") val finalRetailPrice: String? = null,
    @SerializedName("recommended_warranty_months") val recommendedWarrantyMonths: Int? = null,
    @SerializedName("locked_at") val lockedAt: String,
    @SerializedName("qr_code") val qrCode: String,
    @SerializedName("public_trace_url") val publicTraceUrl: String,
    @SerializedName("qr_image_mime_type") val qrImageMimeType: String = "image/png",
    @SerializedName("qr_image_base64") val qrImageBase64: String,
    @SerializedName("qr_image_data_url") val qrImageDataUrl: String,
    @SerializedName("can_mark_ready") val canMarkReady: Boolean = false,
    @SerializedName("is_reprint") val isReprint: Boolean = false,
)

package com.hienvla05.deviceinspection.ui.common

import java.time.Instant
import java.time.LocalDateTime
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

object DeviceUiFormatters {

    private val shortDateTimeFormatter = DateTimeFormatter.ofPattern("HH:mm · dd/MM", Locale.forLanguageTag("vi-VN"))

    fun statusLabel(status: String?): String = when (status) {
        "PENDING_INSPECTION" -> "Chờ kiểm định"
        "INSPECTING" -> "Đang kiểm định"
        "WAITING_APPROVAL" -> "Chờ duyệt xuất kho"
        "REFURBISHING" -> "Đang thay linh kiện"
        "LOCKED" -> "Đã khóa hồ sơ"
        "READY_FOR_SALE" -> "Sẵn sàng bán"
        "SOLD" -> "Đã bán lẻ"
        "IN_WARRANTY" -> "Đang bảo hành"
        "RETURNED_TO_SELLER" -> "Đã hoàn trả khách"
        else -> "Đang xử lý"
    }

    fun deviceTypeLabel(deviceType: String?): String = when (deviceType) {
        "TABLET" -> "Máy tính bảng"
        else -> "Điện thoại"
    }

    fun imageAngleLabel(imageType: String?): String = when (imageType) {
        "FRONT" -> "Mặt trước"
        "BACK" -> "Mặt sau"
        "LEFT_EDGE" -> "Cạnh trái"
        "RIGHT_EDGE" -> "Cạnh phải"
        "INSPECTION_DEFECT" -> "Ảnh lỗi kiểm định"
        "WARRANTY_INTAKE" -> "Ảnh tiếp nhận bảo hành"
        else -> "Ảnh thiết bị"
    }

    fun formatMissingAngles(missingTypes: List<String>): String {
        if (missingTypes.isEmpty()) return ""
        return missingTypes.joinToString(", ") { imageAngleLabel(it) }
    }

    fun formatModelHeadline(brand: String, modelName: String, storageCapacity: String): String {
        val cleanedBrand = brand.trim()
        val cleanedModel = modelName.trim()
        val baseTitle = if (cleanedBrand.isNotEmpty() &&
            !cleanedModel.startsWith(cleanedBrand, ignoreCase = true)
        ) {
            "$cleanedBrand $cleanedModel"
        } else {
            cleanedModel.ifEmpty { cleanedBrand }
        }
        val storage = storageCapacity.trim()
        return if (storage.isNotEmpty() && !baseTitle.contains(storage, ignoreCase = true)) {
            "$baseTitle ($storage)"
        } else {
            baseTitle
        }
    }

    fun formatTimestamp(isoString: String?): String {
        val raw = isoString?.trim().orEmpty()
        if (raw.isEmpty()) return ""
        return runCatching {
            val instant = runCatching { OffsetDateTime.parse(raw).toInstant() }
                .recoverCatching { Instant.parse(raw) }
                .recoverCatching {
                    LocalDateTime.parse(raw).atZone(ZoneId.of("UTC")).toInstant()
                }
                .getOrThrow()
            instant.atZone(ZoneId.systemDefault()).format(shortDateTimeFormatter)
        }.getOrElse { "" }
    }
}

package com.hienvla05.deviceinspection.ui.common

import java.math.BigDecimal
import java.math.RoundingMode
import java.text.DecimalFormat
import java.text.DecimalFormatSymbols
import java.time.Instant
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

object DeviceUiFormatters {

    private val vietnamLocale = Locale.forLanguageTag("vi-VN")
    private val shortDateTimeFormatter = DateTimeFormatter.ofPattern("HH:mm · dd/MM", vietnamLocale)
    private val shortDateFormatter = DateTimeFormatter.ofPattern("dd/MM/yyyy", vietnamLocale)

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

    fun gradeLabel(grade: String?): String = when (grade?.uppercase()) {
        "A" -> "Hạng A"
        "B" -> "Hạng B"
        "C" -> "Hạng C"
        "REJECTED" -> "Không đạt thu mua"
        else -> "Chưa phân hạng"
    }

    fun gradeShortLabel(grade: String?): String = when (grade?.uppercase()) {
        "A" -> "Hạng A"
        "B" -> "Hạng B"
        "C" -> "Hạng C"
        "REJECTED" -> "Không đạt"
        else -> "—"
    }

    fun partCategoryLabel(category: String?): String = when (category?.uppercase()) {
        "PIN" -> "Pin"
        "MAN_HINH" -> "Màn hình"
        "CAMERA" -> "Camera"
        "IC_BO_MACH" -> "Bo mạch & IC"
        "CONG_SAC" -> "Cổng sạc"
        "AM_THANH" -> "Âm thanh"
        else -> "Linh kiện khác"
    }

    fun resultStatusLabel(resultStatus: String?): String = when (resultStatus?.uppercase()) {
        "PASS" -> "Đạt chuẩn"
        "DEGRADED" -> "Hao mòn"
        "FAIL_REPLACE" -> "Cần thay"
        else -> "Chưa chấm"
    }

    fun warrantyTicketStatusLabel(ticketStatus: String?): String = when (ticketStatus?.uppercase()) {
        "RECEIVED" -> "Chờ tiếp nhận"
        "DIAGNOSING" -> "Đang kiểm tra"
        "REPAIRING" -> "Đang sửa chữa"
        "COMPLETED" -> "Hoàn tất trả máy"
        "REJECTED" -> "Từ chối bảo hành"
        else -> "Đang xử lý"
    }

    fun draftSyncStatusLabel(syncStatus: String?): String = when (syncStatus?.uppercase()) {
        "DRAFT" -> "Đã lưu nháp ngoại tuyến"
        "PENDING_SYNC" -> "Chờ có mạng để đồng bộ"
        "SYNCING" -> "Đang đồng bộ phiếu..."
        "SYNC_FAILED" -> "Đồng bộ chưa thành công"
        "SYNCED" -> "Đã đồng bộ máy chủ"
        else -> "Đang lưu nháp"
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

    fun formatVnd(rawAmount: String?): String {
        val parsed = rawAmount?.trim()?.takeIf { it.isNotEmpty() }?.let {
            runCatching { BigDecimal(it) }.getOrNull()
        } ?: return "0 ₫"
        return formatVnd(parsed)
    }

    fun formatVnd(amount: BigDecimal): String {
        val normalized = amount.setScale(2, RoundingMode.HALF_UP)
        val symbols = DecimalFormatSymbols(vietnamLocale).apply {
            groupingSeparator = '.'
            decimalSeparator = ','
        }
        val hasFraction = normalized.remainder(BigDecimal.ONE).compareTo(BigDecimal.ZERO) != 0
        val pattern = if (hasFraction) "#,##0.00" else "#,##0"
        val formatter = DecimalFormat(pattern, symbols)
        return "${formatter.format(normalized)} ₫"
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

    fun formatIsoDate(isoDate: String?): String {
        val raw = isoDate?.trim().orEmpty()
        if (raw.isEmpty()) return ""
        return runCatching {
            LocalDate.parse(raw.take(10)).format(shortDateFormatter)
        }.getOrElse { raw }
    }
}

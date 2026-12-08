package com.hienvla05.deviceinspection.data.remote.dto

import com.google.gson.annotations.SerializedName

data class WarrantyTicketItemDto(
    @SerializedName("ticket_id") val ticketId: String,
    @SerializedName("ticket_code") val ticketCode: String,
    @SerializedName("device_id") val deviceId: String,
    @SerializedName("receipt_code") val receiptCode: String,
    @SerializedName("imei_1") val imei1: String,
    @SerializedName("imei_2") val imei2: String? = null,
    @SerializedName("color") val color: String? = null,
    @SerializedName("device_status") val deviceStatus: String,
    @SerializedName("device_model") val deviceModel: DeviceModelSummaryDto,
    @SerializedName("invoice_id") val invoiceId: String,
    @SerializedName("invoice_code") val invoiceCode: String,
    @SerializedName("warranty_months") val warrantyMonths: Int,
    @SerializedName("warranty_start_date") val warrantyStartDate: String,
    @SerializedName("warranty_end_date") val warrantyEndDate: String,
    @SerializedName("is_within_warranty") val isWithinWarranty: Boolean = true,
    @SerializedName("buyer") val buyer: MaskedSellerDto,
    @SerializedName("received_by") val receivedBy: String,
    @SerializedName("received_by_name") val receivedByName: String? = null,
    @SerializedName("technician_id") val technicianId: String? = null,
    @SerializedName("technician_name") val technicianName: String? = null,
    @SerializedName("issue_description") val issueDescription: String,
    @SerializedName("intake_image_url") val intakeImageUrl: String? = null,
    @SerializedName("ticket_status") val ticketStatus: String,
    @SerializedName("previous_status") val previousStatus: String? = null,
    @SerializedName("resolution_note") val resolutionNote: String? = null,
    @SerializedName("created_at") val createdAt: String,
    @SerializedName("closed_at") val closedAt: String? = null,
    @SerializedName("allowed_next_statuses") val allowedNextStatuses: List<String> = emptyList(),
    @SerializedName("qr_code") val qrCode: String? = null,
    @SerializedName("public_trace_url") val publicTraceUrl: String? = null,
) {
    val isClosed: Boolean
        get() = ticketStatus == "COMPLETED" || ticketStatus == "REJECTED"
}

data class WarrantyTicketListPayloadDto(
    @SerializedName("total") val total: Int,
    @SerializedName("all_total") val allTotal: Int = 0,
    @SerializedName("status_counts") val statusCounts: Map<String, Int> = emptyMap(),
    @SerializedName("open_count") val openCount: Int = 0,
    @SerializedName("unassigned_count") val unassignedCount: Int = 0,
    @SerializedName("page") val page: Int = 1,
    @SerializedName("page_size") val pageSize: Int = 20,
    @SerializedName("total_pages") val totalPages: Int = 1,
    @SerializedName("items") val items: List<WarrantyTicketItemDto> = emptyList(),
)

data class WarrantyTicketStatusUpdateRequestDto(
    @SerializedName("ticket_status") val ticketStatus: String,
    @SerializedName("technician_id") val technicianId: String? = null,
    @SerializedName("resolution_note") val resolutionNote: String? = null,
)

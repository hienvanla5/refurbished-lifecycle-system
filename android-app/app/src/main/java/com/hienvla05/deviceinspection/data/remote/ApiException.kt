package com.hienvla05.deviceinspection.data.remote

import com.google.gson.Gson
import com.hienvla05.deviceinspection.data.remote.dto.ApiResponse
import com.hienvla05.deviceinspection.data.remote.dto.ErrorResponseDto
import retrofit2.Response

class ApiException(
    val statusCode: Int,
    override val message: String,
    val isNetworkError: Boolean = false,
) : Exception(message)

object EnvelopeParser {

    private val defaultHttpMessages: Map<Int, String> = mapOf(
        400 to "Yêu cầu không hợp lệ.",
        401 to "Phiên đăng nhập hết hạn hoặc thông tin đăng nhập không đúng.",
        403 to "Bạn không có quyền truy cập chức năng này.",
        404 to "Không tìm thấy dữ liệu yêu cầu.",
        409 to "Thiết bị hoặc dữ liệu đã thay đổi trạng thái. Vui lòng tải lại.",
        422 to "Thông tin nhập vào chưa đúng định dạng.",
        503 to "Hệ thống máy chủ tạm thời gián đoạn. Vui lòng thử lại sau.",
    )

    private val replacementRules: List<Pair<Regex, String>> = listOf(
        Regex("\\bPENDING_INSPECTION\\b") to "Chờ kiểm định",
        Regex("\\bINSPECTING\\b") to "Đang kiểm định",
        Regex("\\bWAITING_APPROVAL\\b") to "Chờ duyệt xuất kho",
        Regex("\\bREFURBISHING\\b") to "Đang thay linh kiện",
        Regex("\\bLOCKED\\b") to "Đã khóa phiếu",
        Regex("\\bREADY_FOR_SALE\\b") to "Sẵn sàng bán",
        Regex("\\bSOLD\\b") to "Đã bán lẻ",
        Regex("\\bIN_WARRANTY\\b") to "Đang bảo hành",
        Regex("\\bRETURNED_TO_SELLER\\b") to "Đã hoàn trả khách",
        Regex("\\bFAIL_REPLACE\\b") to "cần thay linh kiện",
        Regex("\\bDEGRADED\\b") to "có hao mòn",
        Regex("\\bPASS\\b") to "đạt chuẩn",
        Regex("\\bRECEIVED\\b") to "Đã tiếp nhận",
        Regex("\\bDIAGNOSING\\b") to "Đang kiểm tra lỗi",
        Regex("\\bREPAIRING\\b") to "Đang sửa chữa",
        Regex("\\bCOMPLETED\\b") to "Đã hoàn tất",
        Regex("\\bREJECTED\\b") to "từ chối",
        Regex("\\bOUT_OF_STOCK\\b") to "hết hàng trong kho",
        Regex("\\bLOW_STOCK\\b") to "sắp hết hàng",
        Regex("\\bTECHNICIAN\\b") to "Kỹ thuật viên",
        Regex("\\bSALESPERSON\\b") to "Nhân viên kinh doanh",
        Regex("\\bADMIN\\b") to "Quản trị viên",
        Regex("\\bFRONT\\b") to "Mặt trước",
        Regex("\\bBACK\\b") to "Mặt sau",
        Regex("\\bLEFT_EDGE\\b") to "Cạnh trái",
        Regex("\\bRIGHT_EDGE\\b") to "Cạnh phải",
        Regex("\\bINSPECTION_DEFECT\\b") to "Ảnh lỗi kiểm định",
        Regex("\\bWARRANTY_INTAKE\\b") to "Ảnh tiếp nhận bảo hành",
        Regex("\\s*\\((?:BR|TR|FR|NFR)-\\d+(?:\\s*,\\s*(?:BR|TR|FR|NFR)-\\d+)*\\)", RegexOption.IGNORE_CASE) to "",
        Regex("\\b(?:BR|TR|FR|NFR)-\\d+\\b", RegexOption.IGNORE_CASE) to "",
        Regex("\\b(?:BM-01|BM-02)\\b", RegexOption.IGNORE_CASE) to "",
        Regex("\\bAND-\\d{3}\\b", RegexOption.IGNORE_CASE) to "",
        Regex("\\bCK\\d{2}\\b") to "hạng mục kỹ thuật",
        Regex("\\bsuggested_part_id\\b") to "linh kiện đề xuất",
        Regex("\\bclient_offline_id\\b") to "mã đồng bộ ngoại tuyến",
        Regex("\\breplacement_ids\\b") to "danh sách linh kiện thay thế",
        Regex("\\breplaced_by\\b") to "kỹ thuật viên thực hiện",
        Regex("\\bticket_status\\b") to "trạng thái phiếu bảo hành",
        Regex("\\bresolution_note\\b") to "ghi chú kết quả xử lý",
        Regex("\\btechnician_id\\b") to "kỹ thuật viên phụ trách",
        Regex("\\bstock_quantity\\b") to "tồn kho",
        Regex("\\bdevice_id\\b") to "mã thiết bị",
        Regex("\\brecord_id\\b") to "hồ sơ kiểm định",
        Regex("\\bcriteria_id\\b") to "hạng mục kiểm tra",
        Regex("\\bdeducted_points\\b") to "điểm trừ",
        Regex("\\bevidence_image_url\\b") to "ảnh lỗi minh chứng",
        Regex("\\bpart_id\\b") to "linh kiện kho",
        Regex("\\s*\\(?HTTP\\s*\\d{3}\\)?", RegexOption.IGNORE_CASE) to "",
        Regex("\\s{2,}") to " ",
    )

    fun humanizeApiMessage(rawMessage: String?): String {
        var text = rawMessage?.takeIf { it.isNotBlank() } ?: return ""
        for ((pattern, replacement) in replacementRules) {
            text = pattern.replace(text, replacement)
        }
        return text.trim()
    }

    fun parseError(gson: Gson, httpCode: Int, rawErrorBody: String?): ApiException {
        val parsedMessage = try {
            if (!rawErrorBody.isNullOrBlank()) {
                gson.fromJson(rawErrorBody, ErrorResponseDto::class.java)?.message
            } else {
                null
            }
        } catch (_: Exception) {
            null
        }
        val cleanedServerMessage = humanizeApiMessage(parsedMessage)
        val finalMessage = cleanedServerMessage
            .takeIf { it.isNotBlank() }
            ?: defaultHttpMessages[httpCode]
            ?: "Không thể xử lý yêu cầu từ máy chủ. Vui lòng thử lại sau."
        return ApiException(statusCode = httpCode, message = finalMessage)
    }

    fun <T> unwrapSuccess(response: Response<ApiResponse<T>>, gson: Gson): T {
        if (!response.isSuccessful) {
            val rawError = response.errorBody()?.string()
            throw parseError(gson = gson, httpCode = response.code(), rawErrorBody = rawError)
        }
        val envelope = response.body()
            ?: throw ApiException(response.code(), "Máy chủ không trả về dữ liệu phản hồi.")
        if (!envelope.success) {
            val cleaned = humanizeApiMessage(envelope.message)
            throw ApiException(
                statusCode = envelope.code,
                message = cleaned.ifBlank { "Yêu cầu xử lý không thành công." },
            )
        }
        return envelope.data
            ?: throw ApiException(envelope.code, "Dữ liệu phản hồi từ máy chủ không đầy đủ.")
    }
}

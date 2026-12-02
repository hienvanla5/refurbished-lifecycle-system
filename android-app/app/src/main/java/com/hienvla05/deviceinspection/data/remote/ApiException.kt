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
        401 to "Phiên đăng nhập hết hạn hoặc thông tin xác thực không đúng.",
        403 to "Bạn không có quyền truy cập chức năng này.",
        404 to "Không tìm thấy tài nguyên yêu cầu.",
        409 to "Xung đột dữ liệu hoặc thiết bị đã được tiếp nhận.",
        422 to "Dữ liệu đầu vào chưa đúng định dạng.",
        503 to "Hệ thống máy chủ tạm thời gián đoạn.",
    )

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
        val finalMessage = parsedMessage
            ?.takeIf { it.isNotBlank() }
            ?: defaultHttpMessages[httpCode]
            ?: "Đã xảy ra lỗi kết nối máy chủ (HTTP $httpCode)."
        return ApiException(statusCode = httpCode, message = finalMessage)
    }

    fun <T> unwrapSuccess(response: Response<ApiResponse<T>>, gson: Gson): T {
        if (!response.isSuccessful) {
            val rawError = response.errorBody()?.string()
            throw parseError(gson = gson, httpCode = response.code(), rawErrorBody = rawError)
        }
        val envelope = response.body()
            ?: throw ApiException(response.code(), "Máy chủ trả về phản hồi rỗng.")
        if (!envelope.success) {
            throw ApiException(
                statusCode = envelope.code,
                message = envelope.message.ifBlank { "Yêu cầu xử lý thất bại." },
            )
        }
        return envelope.data
            ?: throw ApiException(envelope.code, "Thiếu trường dữ liệu từ máy chủ.")
    }
}

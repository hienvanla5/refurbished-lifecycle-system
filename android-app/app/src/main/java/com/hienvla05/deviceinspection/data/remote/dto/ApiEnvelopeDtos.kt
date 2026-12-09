package com.hienvla05.deviceinspection.data.remote.dto

import com.google.gson.annotations.SerializedName

data class ApiResponse<T>(
    @SerializedName("success") val success: Boolean,
    @SerializedName("code") val code: Int,
    @SerializedName("message") val message: String,
    @SerializedName("data") val data: T?,
)

data class ErrorDetailDto(
    @SerializedName("field") val field: String?,
    @SerializedName("message") val message: String,
    @SerializedName("type") val type: String?,
)

data class ErrorResponseDto(
    @SerializedName("success") val success: Boolean = false,
    @SerializedName("code") val code: Int = 500,
    @SerializedName("message") val message: String? = null,
    @SerializedName("errors") val errors: List<ErrorDetailDto>? = null,
)

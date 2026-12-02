package com.hienvla05.deviceinspection.data.remote.dto

data class ApiResponse<T>(
    val success: Boolean,
    val code: Int,
    val message: String,
    val data: T?,
)

data class ErrorDetailDto(
    val field: String?,
    val message: String,
    val type: String?,
)

data class ErrorResponseDto(
    val success: Boolean = false,
    val code: Int = 500,
    val message: String? = null,
    val errors: List<ErrorDetailDto>? = null,
)

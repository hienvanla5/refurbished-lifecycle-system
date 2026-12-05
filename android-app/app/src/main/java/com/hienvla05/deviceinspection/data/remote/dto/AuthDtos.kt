package com.hienvla05.deviceinspection.data.remote.dto

import com.google.gson.annotations.SerializedName

data class LoginRequestDto(
    val username: String,
    val password: String,
    @SerializedName("client_platform")
    val clientPlatform: String = "ANDROID",
)

data class AuthenticatedUserDto(
    @SerializedName("user_id")
    val userId: String,
    val username: String,
    @SerializedName("full_name")
    val fullName: String,
    val role: String,
    @SerializedName("is_active")
    val isActive: Boolean,
)

data class LoginTokenPayloadDto(
    @SerializedName("access_token")
    val accessToken: String,
    @SerializedName("token_type")
    val tokenType: String,
    @SerializedName("expires_in")
    val expiresIn: Int,
    val user: AuthenticatedUserDto,
)

data class HealthPayloadDto(
    val status: String,
    @SerializedName("app_name")
    val appName: String,
    val environment: String,
    val version: String,
    val database: String,
)

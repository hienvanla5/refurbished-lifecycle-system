package com.hienvla05.deviceinspection.data.remote.dto

import com.google.gson.annotations.SerializedName

data class LoginRequestDto(
    @SerializedName("username")
    val username: String,
    @SerializedName("password")
    val password: String,
    @SerializedName("client_platform")
    val clientPlatform: String = "ANDROID",
)

data class AuthenticatedUserDto(
    @SerializedName("user_id")
    val userId: String,
    @SerializedName("username")
    val username: String,
    @SerializedName("full_name")
    val fullName: String,
    @SerializedName("role")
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
    @SerializedName("user")
    val user: AuthenticatedUserDto,
)

data class HealthPayloadDto(
    @SerializedName("status")
    val status: String,
    @SerializedName("app_name")
    val appName: String,
    @SerializedName("environment")
    val environment: String,
    @SerializedName("version")
    val version: String,
    @SerializedName("database")
    val database: String,
)

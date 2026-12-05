package com.hienvla05.deviceinspection.data.remote

import com.hienvla05.deviceinspection.data.remote.dto.ApiResponse
import com.hienvla05.deviceinspection.data.remote.dto.AuthenticatedUserDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceDetailDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceListPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.HealthPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.LoginRequestDto
import com.hienvla05.deviceinspection.data.remote.dto.LoginTokenPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.StartInspectionPayloadDto
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Headers
import retrofit2.http.POST
import retrofit2.http.Path
import retrofit2.http.Query

interface InspectionApiService {

    @Headers("No-Auth: true")
    @POST("api/v1/auth/login")
    suspend fun login(
        @Body request: LoginRequestDto,
    ): Response<ApiResponse<LoginTokenPayloadDto>>

    @GET("api/v1/auth/me")
    suspend fun getCurrentUser(): Response<ApiResponse<AuthenticatedUserDto>>

    @Headers("No-Auth: true")
    @GET("api/v1/health")
    suspend fun checkHealth(
        @Query("check_db") checkDb: Boolean = true,
    ): Response<ApiResponse<HealthPayloadDto>>

    @GET("api/v1/devices")
    suspend fun listDevices(
        @Query("status") status: String? = null,
        @Query("search") search: String? = null,
        @Query("ready_for_inspection_queue") readyForInspectionQueue: Boolean = false,
        @Query("page") page: Int = 1,
        @Query("page_size") pageSize: Int = 20,
    ): Response<ApiResponse<DeviceListPayloadDto>>

    @GET("api/v1/devices/{device_id}")
    suspend fun getDeviceDetail(
        @Path("device_id") deviceId: String,
    ): Response<ApiResponse<DeviceDetailDto>>

    @POST("api/v1/devices/{device_id}/start-inspection")
    suspend fun startInspection(
        @Path("device_id") deviceId: String,
    ): Response<ApiResponse<StartInspectionPayloadDto>>
}

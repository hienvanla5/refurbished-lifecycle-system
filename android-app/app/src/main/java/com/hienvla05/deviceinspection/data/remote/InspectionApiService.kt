package com.hienvla05.deviceinspection.data.remote

import com.hienvla05.deviceinspection.data.remote.dto.AiDiagnoseRequestDto
import com.hienvla05.deviceinspection.data.remote.dto.AiDiagnoseResponseDto
import com.hienvla05.deviceinspection.data.remote.dto.ApiResponse
import com.hienvla05.deviceinspection.data.remote.dto.AuthenticatedUserDto
import com.hienvla05.deviceinspection.data.remote.dto.CompleteRefurbishPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.CompleteRefurbishRequestDto
import com.hienvla05.deviceinspection.data.remote.dto.CriteriaListPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceDetailDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceImageUploadPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceListPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceQrLabelPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.HealthPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionRecordPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionSubmitRequestDto
import com.hienvla05.deviceinspection.data.remote.dto.LoginRequestDto
import com.hienvla05.deviceinspection.data.remote.dto.LoginTokenPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.SparePartListPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.StartInspectionPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.WarrantyTicketItemDto
import com.hienvla05.deviceinspection.data.remote.dto.WarrantyTicketListPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.WarrantyTicketStatusUpdateRequestDto
import okhttp3.MultipartBody
import okhttp3.RequestBody
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.Headers
import retrofit2.http.Multipart
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.Part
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

    @GET("api/v1/devices/{device_id}/qr-label")
    suspend fun getDeviceQrLabel(
        @Path("device_id") deviceId: String,
    ): Response<ApiResponse<DeviceQrLabelPayloadDto>>

    @GET("api/v1/criteria")
    suspend fun listCriteria(): Response<ApiResponse<CriteriaListPayloadDto>>

    @GET("api/v1/parts")
    suspend fun listParts(
        @Query("model_id") modelId: String? = null,
        @Query("category") category: String? = null,
        @Query("search") search: String? = null,
        @Query("in_stock_only") inStockOnly: Boolean = false,
        @Query("page") page: Int = 1,
        @Query("page_size") pageSize: Int = 100,
    ): Response<ApiResponse<SparePartListPayloadDto>>

    @Multipart
    @POST("api/v1/devices/{device_id}/images")
    suspend fun uploadDeviceImage(
        @Path("device_id") deviceId: String,
        @Part("image_type") imageType: RequestBody,
        @Part file: MultipartBody.Part,
        @Part("confirm_queue") confirmQueue: RequestBody,
    ): Response<ApiResponse<DeviceImageUploadPayloadDto>>

    @POST("api/v1/inspections")
    suspend fun submitInspection(
        @Body request: InspectionSubmitRequestDto,
    ): Response<ApiResponse<InspectionRecordPayloadDto>>

    @GET("api/v1/inspections/{record_id}")
    suspend fun getInspectionDetail(
        @Path("record_id") recordId: String,
    ): Response<ApiResponse<InspectionRecordPayloadDto>>

    @POST("api/v1/inspections/{record_id}/complete-refurbish")
    suspend fun completeRefurbish(
        @Path("record_id") recordId: String,
        @Body request: CompleteRefurbishRequestDto = CompleteRefurbishRequestDto(),
    ): Response<ApiResponse<CompleteRefurbishPayloadDto>>

    @GET("api/v1/warranties/tickets")
    suspend fun listWarrantyTickets(
        @Query("ticket_status") ticketStatus: String? = null,
        @Query("open_only") openOnly: Boolean = false,
        @Query("mine_or_unassigned") mineOrUnassigned: Boolean = true,
        @Query("search") search: String? = null,
        @Query("page") page: Int = 1,
        @Query("page_size") pageSize: Int = 20,
    ): Response<ApiResponse<WarrantyTicketListPayloadDto>>

    @PATCH("api/v1/warranties/tickets/{ticket_id}/status")
    suspend fun updateWarrantyTicketStatus(
        @Path("ticket_id") ticketId: String,
        @Body request: WarrantyTicketStatusUpdateRequestDto,
    ): Response<ApiResponse<WarrantyTicketItemDto>>

    @POST("api/v1/ai/diagnose")
    suspend fun diagnoseWithAi(
        @Body request: AiDiagnoseRequestDto,
    ): Response<ApiResponse<AiDiagnoseResponseDto>>
}

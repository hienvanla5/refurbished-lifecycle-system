package com.hienvla05.deviceinspection.data.repository

import com.google.gson.Gson
import com.hienvla05.deviceinspection.BuildConfig
import com.hienvla05.deviceinspection.data.local.DataStoreTokenStorage
import com.hienvla05.deviceinspection.data.local.DeviceEnvironment
import com.hienvla05.deviceinspection.data.local.TokenStorage
import com.hienvla05.deviceinspection.data.remote.EnvelopeParser
import com.hienvla05.deviceinspection.data.remote.InspectionApiService
import com.hienvla05.deviceinspection.data.remote.NetworkFailoverExecutor
import com.hienvla05.deviceinspection.data.remote.NoOpServerDiscoveryProvider
import com.hienvla05.deviceinspection.data.remote.RetrofitClientFactory
import com.hienvla05.deviceinspection.data.remote.ServerDiscoveryProvider
import com.hienvla05.deviceinspection.data.remote.dto.WarrantyTicketItemDto
import com.hienvla05.deviceinspection.data.remote.dto.WarrantyTicketListPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.WarrantyTicketStatusUpdateRequestDto

class WarrantyRepository(
    private val tokenStorage: TokenStorage,
    apiServiceFactory: (String) -> InspectionApiService,
    private val gson: Gson = RetrofitClientFactory.sharedGson,
    isPhysicalDeviceProvider: () -> Boolean = { !DeviceEnvironment.isEmulator() },
    devLanUrlProvider: () -> String = { DataStoreTokenStorage.buildDevLanUrl() },
    isDebugBuildProvider: () -> Boolean = { BuildConfig.DEBUG },
    extraDevLanUrlsProvider: () -> List<String> = { emptyList() },
    serverDiscovery: ServerDiscoveryProvider = NoOpServerDiscoveryProvider,
) {
    private val networkExecutor = NetworkFailoverExecutor(
        tokenStorage = tokenStorage,
        apiServiceFactory = apiServiceFactory,
        isPhysicalDeviceProvider = isPhysicalDeviceProvider,
        devLanUrlProvider = devLanUrlProvider,
        isDebugBuildProvider = isDebugBuildProvider,
        extraDevLanUrlsProvider = extraDevLanUrlsProvider,
        serverDiscovery = serverDiscovery,
    )

    suspend fun currentBaseUrl(): String = tokenStorage.getBaseUrl()

    suspend fun listTickets(
        ticketStatus: String? = null,
        openOnly: Boolean = false,
        mineOrUnassigned: Boolean = true,
        search: String? = null,
        page: Int = 1,
        pageSize: Int = 20,
    ): Result<WarrantyTicketListPayloadDto> {
        val cleanedSearch = search?.trim()?.ifEmpty { null }
        val cleanedStatus = ticketStatus?.trim()?.ifEmpty { null }
        return networkExecutor.execute { api ->
            val response = api.listWarrantyTickets(
                ticketStatus = cleanedStatus,
                openOnly = openOnly,
                mineOrUnassigned = mineOrUnassigned,
                search = cleanedSearch,
                page = page,
                pageSize = pageSize,
            )
            EnvelopeParser.unwrapSuccess(response, gson)
        }
    }

    suspend fun updateTicketStatus(
        ticketId: String,
        targetStatus: String,
        resolutionNote: String? = null,
        technicianId: String? = null,
    ): Result<WarrantyTicketItemDto> {
        val cleanedNote = resolutionNote?.trim()?.ifEmpty { null }
        val cleanedTechId = technicianId?.trim()?.ifEmpty { null }
        return networkExecutor.execute { api ->
            val response = api.updateWarrantyTicketStatus(
                ticketId = ticketId,
                request = WarrantyTicketStatusUpdateRequestDto(
                    ticketStatus = targetStatus,
                    technicianId = cleanedTechId,
                    resolutionNote = cleanedNote,
                ),
            )
            EnvelopeParser.unwrapSuccess(response, gson)
        }
    }
}

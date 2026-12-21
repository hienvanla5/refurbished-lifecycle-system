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
import com.hienvla05.deviceinspection.data.remote.dto.DeviceDetailDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceListItemDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceListPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceQrLabelPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.StartInspectionPayloadDto

sealed interface ScannedDeviceLookup {
    data class FoundReady(val device: DeviceListItemDto) : ScannedDeviceLookup
    data class FoundMissingImages(val device: DeviceListItemDto) : ScannedDeviceLookup
    data class FoundAlreadyInspecting(val device: DeviceListItemDto) : ScannedDeviceLookup
    data class FoundOtherStatus(val device: DeviceListItemDto) : ScannedDeviceLookup
    data class NotFound(val scannedCode: String) : ScannedDeviceLookup
}

class DeviceRepository(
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

    suspend fun getInspectionQueue(
        search: String? = null,
        page: Int = 1,
        pageSize: Int = 20,
    ): Result<DeviceListPayloadDto> {
        val cleanedSearch = search?.trim()?.ifEmpty { null }
        return networkExecutor.execute { api ->
            val response = api.listDevices(
                status = null,
                search = cleanedSearch,
                readyForInspectionQueue = true,
                page = page,
                pageSize = pageSize,
            )
            EnvelopeParser.unwrapSuccess(response, gson)
        }
    }

    suspend fun getInspectingDevices(
        search: String? = null,
        page: Int = 1,
        pageSize: Int = 20,
    ): Result<DeviceListPayloadDto> {
        val cleanedSearch = search?.trim()?.ifEmpty { null }
        return networkExecutor.execute { api ->
            val response = api.listDevices(
                status = STATUS_INSPECTING,
                search = cleanedSearch,
                readyForInspectionQueue = false,
                page = page,
                pageSize = pageSize,
            )
            EnvelopeParser.unwrapSuccess(response, gson)
        }
    }

    suspend fun getRefurbishingDevices(
        search: String? = null,
        page: Int = 1,
        pageSize: Int = 20,
    ): Result<DeviceListPayloadDto> {
        val cleanedSearch = search?.trim()?.ifEmpty { null }
        return networkExecutor.execute { api ->
            val response = api.listDevices(
                status = STATUS_REFURBISHING,
                search = cleanedSearch,
                readyForInspectionQueue = false,
                page = page,
                pageSize = pageSize,
            )
            EnvelopeParser.unwrapSuccess(response, gson)
        }
    }

    suspend fun getDeviceDetail(deviceId: String): Result<DeviceDetailDto> {
        return networkExecutor.execute { api ->
            val response = api.getDeviceDetail(deviceId = deviceId)
            EnvelopeParser.unwrapSuccess(response, gson)
        }
    }

    suspend fun startInspection(deviceId: String): Result<StartInspectionPayloadDto> {
        return networkExecutor.execute { api ->
            val response = api.startInspection(deviceId = deviceId)
            EnvelopeParser.unwrapSuccess(response, gson)
        }
    }

    suspend fun getDeviceQrLabel(deviceId: String): Result<DeviceQrLabelPayloadDto> {
        return networkExecutor.execute { api ->
            val response = api.getDeviceQrLabel(deviceId = deviceId)
            EnvelopeParser.unwrapSuccess(response, gson)
        }
    }

    suspend fun findDeviceByScannedCode(scannedCode: String): Result<ScannedDeviceLookup> {
        val cleaned = scannedCode.trim()
        if (cleaned.isEmpty()) {
            return Result.success(ScannedDeviceLookup.NotFound(scannedCode))
        }

        return networkExecutor.execute { api ->
            val response = api.listDevices(
                status = null,
                search = cleaned,
                readyForInspectionQueue = false,
                page = 1,
                pageSize = 20,
            )
            val payload = EnvelopeParser.unwrapSuccess(response, gson)
            classifyLookupMatch(cleaned, payload.items)
        }
    }

    companion object {
        const val STATUS_PENDING_INSPECTION = "PENDING_INSPECTION"
        const val STATUS_INSPECTING = "INSPECTING"
        const val STATUS_REFURBISHING = "REFURBISHING"
        const val STATUS_LOCKED = "LOCKED"
        const val STATUS_READY_FOR_SALE = "READY_FOR_SALE"
        const val STATUS_SOLD = "SOLD"
        const val STATUS_IN_WARRANTY = "IN_WARRANTY"
        const val STATUS_RETURNED_TO_SELLER = "RETURNED_TO_SELLER"

        val POST_LOCK_QR_STATUSES: Set<String> = setOf(
            STATUS_LOCKED,
            STATUS_READY_FOR_SALE,
            STATUS_SOLD,
            STATUS_IN_WARRANTY,
        )

        fun canViewQrLabel(status: String?): Boolean {
            return status?.uppercase() in POST_LOCK_QR_STATUSES
        }

        fun resolveMediaUrl(baseUrl: String, relativeOrAbsolute: String?): String? {
            val raw = relativeOrAbsolute?.trim()?.ifEmpty { return null } ?: return null
            if (raw.startsWith("http://", ignoreCase = true) ||
                raw.startsWith("https://", ignoreCase = true)
            ) {
                return raw
            }
            val cleanBase = baseUrl.trim().trimEnd('/')
            if (cleanBase.isEmpty()) return raw
            val cleanPath = if (raw.startsWith("/")) raw else "/$raw"
            return "$cleanBase$cleanPath"
        }

        fun classifyLookupMatch(
            scannedCode: String,
            items: List<DeviceListItemDto>,
        ): ScannedDeviceLookup {
            val normalized = scannedCode.trim()
            val exactMatches = items.filter { item ->
                item.imei1.equals(normalized, ignoreCase = true) ||
                    item.imei2?.equals(normalized, ignoreCase = true) == true ||
                    item.receiptCode.equals(normalized, ignoreCase = true) ||
                    item.serialNumber?.equals(normalized, ignoreCase = true) == true
            }
            val isFullImeiOrReceipt = Regex("^[0-9]{15}$").matches(normalized) ||
                normalized.startsWith("REC-", ignoreCase = true)
            val candidates = exactMatches.ifEmpty {
                if (isFullImeiOrReceipt) {
                    emptyList()
                } else {
                    items.filter { item ->
                        item.imei1.contains(normalized, ignoreCase = true) ||
                            item.imei2?.contains(normalized, ignoreCase = true) == true ||
                            item.receiptCode.contains(normalized, ignoreCase = true) ||
                            item.serialNumber?.contains(normalized, ignoreCase = true) == true
                    }
                }
            }
            if (candidates.isEmpty()) {
                return ScannedDeviceLookup.NotFound(normalized)
            }

            // Ưu tiên hồ sơ đang xử lý hơn hồ sơ vòng đời cũ đã bán/hoàn trả (BR-01)
            val bestMatch = candidates.minBy { lifecyclePriority(it) }
            return when {
                bestMatch.status == STATUS_PENDING_INSPECTION && bestMatch.hasRequiredImages ->
                    ScannedDeviceLookup.FoundReady(bestMatch)
                bestMatch.status == STATUS_PENDING_INSPECTION ->
                    ScannedDeviceLookup.FoundMissingImages(bestMatch)
                bestMatch.status == STATUS_INSPECTING ->
                    ScannedDeviceLookup.FoundAlreadyInspecting(bestMatch)
                else ->
                    ScannedDeviceLookup.FoundOtherStatus(bestMatch)
            }
        }

        private fun lifecyclePriority(device: DeviceListItemDto): Int = when {
            device.status == STATUS_PENDING_INSPECTION && device.hasRequiredImages -> 0
            device.status == STATUS_PENDING_INSPECTION -> 1
            device.status == STATUS_INSPECTING -> 2
            device.status != STATUS_SOLD && device.status != STATUS_RETURNED_TO_SELLER -> 3
            else -> 4
        }
    }
}

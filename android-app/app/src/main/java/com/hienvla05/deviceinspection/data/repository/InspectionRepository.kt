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
import com.hienvla05.deviceinspection.data.remote.dto.CompleteRefurbishPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.CompleteRefurbishRequestDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceImageUploadPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionCriterionDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionRecordPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionSubmitRequestDto
import com.hienvla05.deviceinspection.data.remote.dto.SparePartItemDto
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.File
import java.util.concurrent.ConcurrentHashMap

/**
 * Bộ nhớ đệm danh mục 25 tiêu chí và linh kiện tương thích theo dòng máy (Room DB ở AND-012).
 */
interface InspectionCatalogCache {
    suspend fun getCriteria(): List<InspectionCriterionDto>?
    suspend fun saveCriteria(items: List<InspectionCriterionDto>)
    suspend fun getCompatibleParts(modelId: String): List<SparePartItemDto>?
    suspend fun saveCompatibleParts(modelId: String, items: List<SparePartItemDto>)
    suspend fun clear()
}

class InMemoryInspectionCatalogCache : InspectionCatalogCache {
    @Volatile
    private var cachedCriteria: List<InspectionCriterionDto>? = null
    private val partsByModel = ConcurrentHashMap<String, List<SparePartItemDto>>()

    override suspend fun getCriteria(): List<InspectionCriterionDto>? = cachedCriteria

    override suspend fun saveCriteria(items: List<InspectionCriterionDto>) {
        cachedCriteria = items
    }

    override suspend fun getCompatibleParts(modelId: String): List<SparePartItemDto>? = partsByModel[modelId]

    override suspend fun saveCompatibleParts(modelId: String, items: List<SparePartItemDto>) {
        partsByModel[modelId] = items
    }

    override suspend fun clear() {
        cachedCriteria = null
        partsByModel.clear()
    }
}

class InspectionRepository(
    private val tokenStorage: TokenStorage,
    apiServiceFactory: (String) -> InspectionApiService,
    private val catalogCache: InspectionCatalogCache = InMemoryInspectionCatalogCache(),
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

    suspend fun getCriteria(forceRefresh: Boolean = false): Result<List<InspectionCriterionDto>> {
        val cached = catalogCache.getCriteria()?.takeIf { it.isNotEmpty() }
        if (!forceRefresh && cached != null) {
            return Result.success(cached)
        }
        val remoteResult = networkExecutor.execute { api ->
            val response = api.listCriteria()
            val payload = EnvelopeParser.unwrapSuccess(response, gson)
            val sorted = payload.items.sortedBy { it.displayOrder }
            catalogCache.saveCriteria(sorted)
            sorted
        }
        if (remoteResult.isFailure && cached != null) {
            return Result.success(cached)
        }
        return remoteResult
    }

    suspend fun getCompatibleParts(
        modelId: String,
        forceRefresh: Boolean = false,
    ): Result<List<SparePartItemDto>> {
        val cleanedModelId = modelId.trim()
        val cached = if (cleanedModelId.isNotEmpty()) {
            catalogCache.getCompatibleParts(cleanedModelId)
        } else {
            null
        }
        if (!forceRefresh && cached != null) {
            return Result.success(cached)
        }
        val remoteResult = networkExecutor.execute { api ->
            val response = api.listParts(
                modelId = cleanedModelId.ifEmpty { null },
                category = null,
                search = null,
                inStockOnly = false,
                page = 1,
                pageSize = 100,
            )
            val payload = EnvelopeParser.unwrapSuccess(response, gson)
            val sorted = payload.items.sortedWith(
                compareByDescending<SparePartItemDto> { it.stockQuantity > 0 }
                    .thenBy { it.category }
                    .thenBy { it.partName.lowercase() },
            )
            if (cleanedModelId.isNotEmpty()) {
                catalogCache.saveCompatibleParts(cleanedModelId, sorted)
            }
            sorted
        }
        if (remoteResult.isFailure && cached != null) {
            return Result.success(cached)
        }
        return remoteResult
    }

    suspend fun uploadDefectPhoto(
        deviceId: String,
        imageFile: File,
    ): Result<DeviceImageUploadPayloadDto> {
        return networkExecutor.execute { api ->
            val imageTypeBody = IMAGE_TYPE_INSPECTION_DEFECT.toRequestBody(TEXT_PLAIN_MEDIA_TYPE)
            val confirmQueueBody = "false".toRequestBody(TEXT_PLAIN_MEDIA_TYPE)
            val fileRequestBody = imageFile.asRequestBody(IMAGE_JPEG_MEDIA_TYPE)
            val filePart = MultipartBody.Part.createFormData(
                name = "file",
                filename = imageFile.name.ifBlank { "defect.jpg" },
                body = fileRequestBody,
            )
            val response = api.uploadDeviceImage(
                deviceId = deviceId,
                imageType = imageTypeBody,
                file = filePart,
                confirmQueue = confirmQueueBody,
            )
            EnvelopeParser.unwrapSuccess(response, gson)
        }
    }

    suspend fun submitInspection(
        request: InspectionSubmitRequestDto,
    ): Result<InspectionRecordPayloadDto> {
        return networkExecutor.execute { api ->
            val response = api.submitInspection(request)
            EnvelopeParser.unwrapSuccess(response, gson)
        }
    }

    suspend fun getInspectionDetail(recordId: String): Result<InspectionRecordPayloadDto> {
        return networkExecutor.execute { api ->
            val response = api.getInspectionDetail(recordId)
            EnvelopeParser.unwrapSuccess(response, gson)
        }
    }

    suspend fun completeRefurbish(
        recordId: String,
        replacementIds: List<String>? = null,
        note: String? = null,
    ): Result<CompleteRefurbishPayloadDto> {
        val cleanedIds = replacementIds?.map { it.trim() }?.filter { it.isNotEmpty() }?.takeIf { it.isNotEmpty() }
        val cleanedNote = note?.trim()?.takeIf { it.isNotEmpty() }
        return networkExecutor.execute { api ->
            val response = api.completeRefurbish(
                recordId = recordId,
                request = CompleteRefurbishRequestDto(
                    replacementIds = cleanedIds,
                    note = cleanedNote,
                ),
            )
            EnvelopeParser.unwrapSuccess(response, gson)
        }
    }

    suspend fun clearCatalogCache() {
        catalogCache.clear()
    }

    companion object {
        const val IMAGE_TYPE_INSPECTION_DEFECT = "INSPECTION_DEFECT"
        private val TEXT_PLAIN_MEDIA_TYPE = "text/plain".toMediaType()
        private val IMAGE_JPEG_MEDIA_TYPE = "image/jpeg".toMediaType()
    }
}

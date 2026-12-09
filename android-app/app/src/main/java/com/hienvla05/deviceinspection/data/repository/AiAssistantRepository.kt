package com.hienvla05.deviceinspection.data.repository

import com.google.gson.Gson
import com.hienvla05.deviceinspection.BuildConfig
import com.hienvla05.deviceinspection.data.local.DataStoreTokenStorage
import com.hienvla05.deviceinspection.data.local.DeviceEnvironment
import com.hienvla05.deviceinspection.data.local.TokenStorage
import com.hienvla05.deviceinspection.data.remote.ApiException
import com.hienvla05.deviceinspection.data.remote.EnvelopeParser
import com.hienvla05.deviceinspection.data.remote.InspectionApiService
import com.hienvla05.deviceinspection.data.remote.NetworkFailoverExecutor
import com.hienvla05.deviceinspection.data.remote.NoOpServerDiscoveryProvider
import com.hienvla05.deviceinspection.data.remote.RetrofitClientFactory
import com.hienvla05.deviceinspection.data.remote.ServerDiscoveryProvider
import com.hienvla05.deviceinspection.data.remote.dto.AiDiagnoseRequestDto
import com.hienvla05.deviceinspection.data.remote.dto.AiDiagnoseResponseDto
import com.hienvla05.deviceinspection.data.remote.dto.AiFailedCriterionInputDto

class AiAssistantRepository(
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

    suspend fun diagnose(
        deviceId: String,
        symptom: String,
        failedCriteria: List<AiFailedCriterionInputDto> = emptyList(),
        focusCriteriaId: String? = null,
        preferredCategory: String? = null,
    ): Result<AiDiagnoseResponseDto> {
        val cleanedDeviceId = deviceId.trim()
        val cleanedSymptom = symptom.trim().replace(Regex("\\s+"), " ")
        if (cleanedDeviceId.isEmpty()) {
            return Result.failure(
                ApiException(
                    statusCode = 422,
                    message = "Không xác định được thiết bị đang kiểm định.",
                ),
            )
        }
        if (cleanedSymptom.length < MIN_SYMPTOM_LENGTH) {
            return Result.failure(
                ApiException(
                    statusCode = 422,
                    message = "Vui lòng mô tả triệu chứng tối thiểu $MIN_SYMPTOM_LENGTH ký tự.",
                ),
            )
        }

        val normalizedFailed = failedCriteria
            .filter { item ->
                item.criteriaId.isNotBlank() &&
                    (item.resultStatus == "DEGRADED" || item.resultStatus == "FAIL_REPLACE")
            }
            .take(MAX_FAILED_CRITERIA_ITEMS)
            .map { item ->
                AiFailedCriterionInputDto(
                    criteriaId = item.criteriaId.trim().uppercase(),
                    resultStatus = item.resultStatus,
                    note = item.note?.trim()?.take(250)?.ifEmpty { null },
                )
            }
            .ifEmpty { null }

        val request = AiDiagnoseRequestDto(
            deviceId = cleanedDeviceId,
            symptom = cleanedSymptom.take(MAX_SYMPTOM_LENGTH),
            failedCriteria = normalizedFailed,
            focusCriteriaId = focusCriteriaId?.trim()?.uppercase()?.ifEmpty { null },
            preferredCategory = preferredCategory?.trim()?.uppercase()?.ifEmpty { null },
        )

        return networkExecutor.execute { api ->
            val response = api.diagnoseWithAi(request)
            EnvelopeParser.unwrapSuccess(response, gson)
        }
    }

    companion object {
        const val MIN_SYMPTOM_LENGTH = 3
        const val MAX_SYMPTOM_LENGTH = 1000
        const val MAX_FAILED_CRITERIA_ITEMS = 25
    }
}

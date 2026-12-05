package com.hienvla05.deviceinspection.ui

import android.content.Context
import com.hienvla05.deviceinspection.data.local.DataStoreTokenStorage
import com.hienvla05.deviceinspection.data.local.TokenStorage
import com.hienvla05.deviceinspection.data.remote.InspectionApiService
import com.hienvla05.deviceinspection.data.remote.RetrofitClientFactory
import com.hienvla05.deviceinspection.data.repository.AuthRepository
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.data.repository.InspectionRepository
import java.util.concurrent.ConcurrentHashMap

class AppContainer(context: Context) {

    private val appContext = context.applicationContext
    val tokenStorage: TokenStorage = DataStoreTokenStorage(appContext)
    private val serviceCache = ConcurrentHashMap<String, InspectionApiService>()

    lateinit var authRepository: AuthRepository
        private set

    lateinit var deviceRepository: DeviceRepository
        private set

    lateinit var inspectionRepository: InspectionRepository
        private set

    init {
        val apiServiceFactory: (String) -> InspectionApiService = { baseUrl ->
            val normalized = DataStoreTokenStorage.normalizeBaseUrl(baseUrl)
            serviceCache.getOrPut(normalized) {
                RetrofitClientFactory.createApiService(
                    baseUrl = normalized,
                    tokenProvider = { tokenStorage.getAccessToken() },
                    onUnauthorized = { authRepository.notifyUnauthorized() },
                )
            }
        }
        authRepository = AuthRepository(
            tokenStorage = tokenStorage,
            apiServiceFactory = apiServiceFactory,
        )
        deviceRepository = DeviceRepository(
            tokenStorage = tokenStorage,
            apiServiceFactory = apiServiceFactory,
        )
        inspectionRepository = InspectionRepository(
            tokenStorage = tokenStorage,
            apiServiceFactory = apiServiceFactory,
        )
    }
}

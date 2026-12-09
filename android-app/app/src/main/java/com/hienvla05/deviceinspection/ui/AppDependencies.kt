package com.hienvla05.deviceinspection.ui

import android.content.Context
import com.hienvla05.deviceinspection.data.local.DataStoreTokenStorage
import com.hienvla05.deviceinspection.data.local.TokenStorage
import com.hienvla05.deviceinspection.data.local.db.InspectionDraftStore
import com.hienvla05.deviceinspection.data.local.db.RefurbCheckDatabase
import com.hienvla05.deviceinspection.data.local.db.RoomInspectionCatalogCache
import com.hienvla05.deviceinspection.data.local.db.RoomInspectionDraftStore
import com.hienvla05.deviceinspection.data.remote.InspectionApiService
import com.hienvla05.deviceinspection.data.remote.LanServerDiscovery
import com.hienvla05.deviceinspection.data.remote.RetrofitClientFactory
import com.hienvla05.deviceinspection.data.repository.AiAssistantRepository
import com.hienvla05.deviceinspection.data.repository.AuthRepository
import com.hienvla05.deviceinspection.data.repository.DeviceRepository
import com.hienvla05.deviceinspection.data.repository.InspectionCatalogCache
import com.hienvla05.deviceinspection.data.repository.InspectionRepository
import com.hienvla05.deviceinspection.data.repository.WarrantyRepository
import com.hienvla05.deviceinspection.data.sync.InspectionSyncScheduler
import com.hienvla05.deviceinspection.data.sync.OfflineInspectionSyncEngine
import com.hienvla05.deviceinspection.data.sync.WorkManagerInspectionSyncScheduler
import java.util.concurrent.ConcurrentHashMap

class AppContainer private constructor(context: Context) {

    private val appContext = context.applicationContext
    val tokenStorage: TokenStorage = DataStoreTokenStorage(appContext)
    val database: RefurbCheckDatabase = RefurbCheckDatabase.getInstance(appContext)
    val catalogCache: InspectionCatalogCache = RoomInspectionCatalogCache(database.catalogDao())
    val draftStore: InspectionDraftStore = RoomInspectionDraftStore(database.inspectionDraftDao())
    val syncScheduler: InspectionSyncScheduler = WorkManagerInspectionSyncScheduler(appContext)

    private val serviceCache = ConcurrentHashMap<String, InspectionApiService>()

    lateinit var authRepository: AuthRepository
        private set

    lateinit var deviceRepository: DeviceRepository
        private set

    lateinit var inspectionRepository: InspectionRepository
        private set

    lateinit var warrantyRepository: WarrantyRepository
        private set

    lateinit var aiAssistantRepository: AiAssistantRepository
        private set

    lateinit var offlineSyncEngine: OfflineInspectionSyncEngine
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
        val lanDiscovery = LanServerDiscovery()
        val devLanCandidatesProvider = { DataStoreTokenStorage.buildDevLanCandidateUrls() }
        authRepository = AuthRepository(
            tokenStorage = tokenStorage,
            apiServiceFactory = apiServiceFactory,
            extraDevLanUrlsProvider = devLanCandidatesProvider,
            serverDiscovery = lanDiscovery,
        )
        deviceRepository = DeviceRepository(
            tokenStorage = tokenStorage,
            apiServiceFactory = apiServiceFactory,
            extraDevLanUrlsProvider = devLanCandidatesProvider,
            serverDiscovery = lanDiscovery,
        )
        inspectionRepository = InspectionRepository(
            tokenStorage = tokenStorage,
            apiServiceFactory = apiServiceFactory,
            catalogCache = catalogCache,
            extraDevLanUrlsProvider = devLanCandidatesProvider,
            serverDiscovery = lanDiscovery,
        )
        warrantyRepository = WarrantyRepository(
            tokenStorage = tokenStorage,
            apiServiceFactory = apiServiceFactory,
            extraDevLanUrlsProvider = devLanCandidatesProvider,
            serverDiscovery = lanDiscovery,
        )
        aiAssistantRepository = AiAssistantRepository(
            tokenStorage = tokenStorage,
            apiServiceFactory = apiServiceFactory,
            extraDevLanUrlsProvider = devLanCandidatesProvider,
            serverDiscovery = lanDiscovery,
        )
        offlineSyncEngine = OfflineInspectionSyncEngine(
            draftStore = draftStore,
            inspectionRepository = inspectionRepository,
        )
    }

    companion object {
        @Volatile
        private var instance: AppContainer? = null

        fun getInstance(context: Context): AppContainer {
            return instance ?: synchronized(this) {
                instance ?: AppContainer(context.applicationContext).also { instance = it }
            }
        }
    }
}

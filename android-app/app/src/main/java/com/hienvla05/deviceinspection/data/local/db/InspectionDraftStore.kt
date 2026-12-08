package com.hienvla05.deviceinspection.data.local.db

import com.google.gson.Gson
import com.hienvla05.deviceinspection.data.remote.RetrofitClientFactory
import com.hienvla05.deviceinspection.data.remote.dto.DeviceDetailDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionCriterionDto
import com.hienvla05.deviceinspection.data.remote.dto.SparePartItemDto
import com.hienvla05.deviceinspection.data.repository.InspectionCatalogCache
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

data class SavedDraftDetail(
    val criteriaId: String,
    val resultStatus: String?,
    val deductedPoints: Int,
    val suggestedPartId: String?,
    val suggestedPart: SparePartItemDto?,
    val note: String,
    val localPhotoPath: String?,
    val uploadedImageUrl: String?,
)

data class InspectionDraftSummary(
    val deviceId: String,
    val clientOfflineId: String,
    val receiptCode: String,
    val imei1: String,
    val modelHeadline: String,
    val syncStatus: String,
    val syncErrorMessage: String?,
    val syncedRecordId: String?,
    val syncedScore: Int?,
    val syncedGrade: String?,
    val assessedCount: Int,
    val totalCount: Int,
    val updatedAtMs: Long,
) {
    val isPendingSync: Boolean
        get() = syncStatus == DraftSyncStatus.PENDING_SYNC || syncStatus == DraftSyncStatus.SYNCING

    val isSyncFailed: Boolean
        get() = syncStatus == DraftSyncStatus.SYNC_FAILED
}

data class SavedInspectionDraft(
    val summary: InspectionDraftSummary,
    val deviceSnapshot: DeviceDetailDto?,
    val details: List<SavedDraftDetail>,
)

interface InspectionDraftStore {
    fun observeActiveDrafts(): Flow<List<InspectionDraftSummary>>
    fun observeDraftSummary(deviceId: String): Flow<InspectionDraftSummary?>
    suspend fun getDraft(deviceId: String): SavedInspectionDraft?
    suspend fun getDraftsPendingSync(): List<SavedInspectionDraft>
    suspend fun saveDraft(draft: SavedInspectionDraft)
    suspend fun updateDetailUploadedImageUrl(
        deviceId: String,
        criteriaId: String,
        uploadedImageUrl: String,
    )
    suspend fun updateSyncState(
        deviceId: String,
        syncStatus: String,
        syncErrorMessage: String? = null,
        syncedRecordId: String? = null,
        syncedScore: Int? = null,
        syncedGrade: String? = null,
    )
    suspend fun deleteDraft(deviceId: String)
    suspend fun clearAllDrafts()
}

class RoomInspectionCatalogCache(
    private val catalogDao: CatalogDao,
) : InspectionCatalogCache {

    override suspend fun getCriteria(): List<InspectionCriterionDto>? {
        val cached = catalogDao.getAllCriteria()
        if (cached.isEmpty()) return null
        return cached.map { entity ->
            InspectionCriterionDto(
                criteriaId = entity.criteriaId,
                groupName = entity.groupName,
                criteriaName = entity.criteriaName,
                passStandard = entity.passStandard,
                minDeduction = entity.minDeduction,
                maxDeduction = entity.maxDeduction,
                isCritical = entity.isCritical,
                displayOrder = entity.displayOrder,
            )
        }
    }

    override suspend fun saveCriteria(items: List<InspectionCriterionDto>) {
        val now = System.currentTimeMillis()
        val entities = items.map { dto ->
            CachedCriteriaEntity(
                criteriaId = dto.criteriaId,
                groupName = dto.groupName,
                criteriaName = dto.criteriaName,
                passStandard = dto.passStandard,
                minDeduction = dto.minDeduction,
                maxDeduction = dto.maxDeduction,
                isCritical = dto.isCritical,
                displayOrder = dto.displayOrder,
                cachedAtMs = now,
            )
        }
        catalogDao.replaceAllCriteria(entities)
    }

    override suspend fun getCompatibleParts(modelId: String): List<SparePartItemDto>? {
        val cached = catalogDao.getPartsByModel(modelId)
        if (cached.isEmpty()) return null
        return cached.map { entity ->
            SparePartItemDto(
                partId = entity.partId,
                partCode = entity.partCode,
                partName = entity.partName,
                category = entity.category,
                unitPrice = entity.unitPrice,
                stockQuantity = entity.stockQuantity,
                minStockThreshold = entity.minStockThreshold,
                isLowStock = entity.isLowStock,
                isOutOfStock = entity.isOutOfStock,
                stockWarningLevel = entity.stockWarningLevel,
                stockWarningMessage = entity.stockWarningMessage,
                updatedAt = entity.updatedAt,
            )
        }
    }

    override suspend fun saveCompatibleParts(modelId: String, items: List<SparePartItemDto>) {
        val now = System.currentTimeMillis()
        val entities = items.map { dto ->
            CachedPartEntity(
                modelId = modelId,
                partId = dto.partId,
                partCode = dto.partCode,
                partName = dto.partName,
                category = dto.category,
                unitPrice = dto.unitPrice,
                stockQuantity = dto.stockQuantity,
                minStockThreshold = dto.minStockThreshold,
                isLowStock = dto.isLowStock,
                isOutOfStock = dto.isOutOfStock,
                stockWarningLevel = dto.stockWarningLevel,
                stockWarningMessage = dto.stockWarningMessage,
                updatedAt = dto.updatedAt,
                cachedAtMs = now,
            )
        }
        catalogDao.replacePartsForModel(modelId, entities)
    }

    override suspend fun clear() {
        catalogDao.clearAll()
    }
}

class RoomInspectionDraftStore(
    private val draftDao: InspectionDraftDao,
    private val gson: Gson = RetrofitClientFactory.sharedGson,
) : InspectionDraftStore {

    override fun observeActiveDrafts(): Flow<List<InspectionDraftSummary>> =
        draftDao.observeActiveDrafts().map { list -> list.map { it.toSummary() } }

    override fun observeDraftSummary(deviceId: String): Flow<InspectionDraftSummary?> =
        draftDao.observeDraftByDeviceId(deviceId).map { it?.toSummary() }

    override suspend fun getDraft(deviceId: String): SavedInspectionDraft? {
        val entity = draftDao.getDraftByDeviceId(deviceId) ?: return null
        val details = draftDao.getDetailsByDeviceId(deviceId)
        return entity.toSavedDraft(details, gson)
    }

    override suspend fun getDraftsPendingSync(): List<SavedInspectionDraft> {
        val pending = draftDao.getDraftsByStatuses(
            listOf(DraftSyncStatus.PENDING_SYNC, DraftSyncStatus.SYNCING),
        )
        return pending.map { entity ->
            val details = draftDao.getDetailsByDeviceId(entity.deviceId)
            entity.toSavedDraft(details, gson)
        }
    }

    override suspend fun saveDraft(draft: SavedInspectionDraft) {
        val now = System.currentTimeMillis()
        val deviceJson = draft.deviceSnapshot?.let { gson.toJson(it) }.orEmpty()
        val draftEntity = InspectionDraftEntity(
            deviceId = draft.summary.deviceId,
            clientOfflineId = draft.summary.clientOfflineId,
            receiptCode = draft.summary.receiptCode,
            imei1 = draft.summary.imei1,
            modelHeadline = draft.summary.modelHeadline,
            deviceJson = deviceJson,
            syncStatus = draft.summary.syncStatus,
            syncErrorMessage = draft.summary.syncErrorMessage,
            syncedRecordId = draft.summary.syncedRecordId,
            syncedScore = draft.summary.syncedScore,
            syncedGrade = draft.summary.syncedGrade,
            assessedCount = draft.summary.assessedCount,
            totalCount = draft.summary.totalCount,
            updatedAtMs = now,
        )
        val detailEntities = draft.details.map { detail ->
            DraftDetailEntity(
                deviceId = draft.summary.deviceId,
                criteriaId = detail.criteriaId,
                resultStatus = detail.resultStatus,
                deductedPoints = detail.deductedPoints,
                suggestedPartId = detail.suggestedPartId,
                suggestedPartJson = detail.suggestedPart?.let { gson.toJson(it) },
                note = detail.note,
                localPhotoPath = detail.localPhotoPath,
                uploadedImageUrl = detail.uploadedImageUrl,
                updatedAtMs = now,
            )
        }
        draftDao.upsertDraftWithDetails(draftEntity, detailEntities)
    }

    override suspend fun updateDetailUploadedImageUrl(
        deviceId: String,
        criteriaId: String,
        uploadedImageUrl: String,
    ) {
        draftDao.updateDetailUploadedImageUrl(
            deviceId = deviceId,
            criteriaId = criteriaId,
            uploadedImageUrl = uploadedImageUrl,
            updatedAtMs = System.currentTimeMillis(),
        )
    }

    override suspend fun updateSyncState(
        deviceId: String,
        syncStatus: String,
        syncErrorMessage: String?,
        syncedRecordId: String?,
        syncedScore: Int?,
        syncedGrade: String?,
    ) {
        draftDao.updateDraftSyncState(
            deviceId = deviceId,
            syncStatus = syncStatus,
            syncErrorMessage = syncErrorMessage,
            syncedRecordId = syncedRecordId,
            syncedScore = syncedScore,
            syncedGrade = syncedGrade,
            updatedAtMs = System.currentTimeMillis(),
        )
    }

    override suspend fun deleteDraft(deviceId: String) {
        draftDao.deleteDraft(deviceId)
    }

    override suspend fun clearAllDrafts() {
        draftDao.clearAllDrafts()
    }

    private fun InspectionDraftEntity.toSummary(): InspectionDraftSummary =
        InspectionDraftSummary(
            deviceId = deviceId,
            clientOfflineId = clientOfflineId,
            receiptCode = receiptCode,
            imei1 = imei1,
            modelHeadline = modelHeadline,
            syncStatus = syncStatus,
            syncErrorMessage = syncErrorMessage,
            syncedRecordId = syncedRecordId,
            syncedScore = syncedScore,
            syncedGrade = syncedGrade,
            assessedCount = assessedCount,
            totalCount = totalCount,
            updatedAtMs = updatedAtMs,
        )

    private fun InspectionDraftEntity.toSavedDraft(
        details: List<DraftDetailEntity>,
        gson: Gson,
    ): SavedInspectionDraft {
        val deviceSnapshot = deviceJson.takeIf { it.isNotBlank() }?.let { raw ->
            runCatching { gson.fromJson(raw, DeviceDetailDto::class.java) }.getOrNull()
        }
        val mappedDetails = details.map { item ->
            val part = item.suggestedPartJson?.takeIf { it.isNotBlank() }?.let { raw ->
                runCatching { gson.fromJson(raw, SparePartItemDto::class.java) }.getOrNull()
            }
            SavedDraftDetail(
                criteriaId = item.criteriaId,
                resultStatus = item.resultStatus,
                deductedPoints = item.deductedPoints,
                suggestedPartId = item.suggestedPartId,
                suggestedPart = part,
                note = item.note,
                localPhotoPath = item.localPhotoPath,
                uploadedImageUrl = item.uploadedImageUrl,
            )
        }
        return SavedInspectionDraft(
            summary = toSummary(),
            deviceSnapshot = deviceSnapshot,
            details = mappedDetails,
        )
    }
}

class InMemoryInspectionDraftStore : InspectionDraftStore {

    private val mutex = Mutex()
    private val draftsState = MutableStateFlow<Map<String, SavedInspectionDraft>>(emptyMap())

    override fun observeActiveDrafts(): Flow<List<InspectionDraftSummary>> =
        draftsState.map { map ->
            map.values
                .map { it.summary }
                .filter { it.syncStatus != DraftSyncStatus.SYNCED }
                .sortedByDescending { it.updatedAtMs }
        }

    override fun observeDraftSummary(deviceId: String): Flow<InspectionDraftSummary?> =
        draftsState.map { map -> map[deviceId]?.summary }

    override suspend fun getDraft(deviceId: String): SavedInspectionDraft? =
        mutex.withLock { draftsState.value[deviceId] }

    override suspend fun getDraftsPendingSync(): List<SavedInspectionDraft> =
        mutex.withLock {
            draftsState.value.values
                .filter {
                    it.summary.syncStatus == DraftSyncStatus.PENDING_SYNC ||
                        it.summary.syncStatus == DraftSyncStatus.SYNCING
                }
                .sortedBy { it.summary.updatedAtMs }
        }

    override suspend fun saveDraft(draft: SavedInspectionDraft) {
        mutex.withLock {
            val stamped = draft.copy(
                summary = draft.summary.copy(updatedAtMs = System.currentTimeMillis()),
            )
            draftsState.value = draftsState.value + (draft.summary.deviceId to stamped)
        }
    }

    override suspend fun updateDetailUploadedImageUrl(
        deviceId: String,
        criteriaId: String,
        uploadedImageUrl: String,
    ) {
        mutex.withLock {
            val current = draftsState.value[deviceId] ?: return
            val updated = current.copy(
                details = current.details.map { detail ->
                    if (detail.criteriaId == criteriaId) {
                        detail.copy(uploadedImageUrl = uploadedImageUrl)
                    } else {
                        detail
                    }
                },
            )
            draftsState.value = draftsState.value + (deviceId to updated)
        }
    }

    override suspend fun updateSyncState(
        deviceId: String,
        syncStatus: String,
        syncErrorMessage: String?,
        syncedRecordId: String?,
        syncedScore: Int?,
        syncedGrade: String?,
    ) {
        mutex.withLock {
            val current = draftsState.value[deviceId] ?: return
            val updated = current.copy(
                summary = current.summary.copy(
                    syncStatus = syncStatus,
                    syncErrorMessage = syncErrorMessage,
                    syncedRecordId = syncedRecordId,
                    syncedScore = syncedScore,
                    syncedGrade = syncedGrade,
                    updatedAtMs = System.currentTimeMillis(),
                ),
            )
            draftsState.value = draftsState.value + (deviceId to updated)
        }
    }

    override suspend fun deleteDraft(deviceId: String) {
        mutex.withLock {
            draftsState.value = draftsState.value - deviceId
        }
    }

    override suspend fun clearAllDrafts() {
        mutex.withLock {
            draftsState.value = emptyMap()
        }
    }
}

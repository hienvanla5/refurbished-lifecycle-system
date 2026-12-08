package com.hienvla05.deviceinspection.data.local.db

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Transaction
import kotlinx.coroutines.flow.Flow

@Dao
interface CatalogDao {

    @Query("SELECT * FROM cached_criteria ORDER BY display_order ASC")
    suspend fun getAllCriteria(): List<CachedCriteriaEntity>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertCriteria(items: List<CachedCriteriaEntity>)

    @Query("DELETE FROM cached_criteria")
    suspend fun deleteAllCriteria()

    @Transaction
    suspend fun replaceAllCriteria(items: List<CachedCriteriaEntity>) {
        deleteAllCriteria()
        if (items.isNotEmpty()) {
            insertCriteria(items)
        }
    }

    @Query(
        """
        SELECT * FROM cached_parts
        WHERE model_id = :modelId
        ORDER BY CASE WHEN stock_quantity > 0 THEN 0 ELSE 1 END, category ASC, part_name ASC
        """,
    )
    suspend fun getPartsByModel(modelId: String): List<CachedPartEntity>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertParts(items: List<CachedPartEntity>)

    @Query("DELETE FROM cached_parts WHERE model_id = :modelId")
    suspend fun deletePartsByModel(modelId: String)

    @Query("DELETE FROM cached_parts")
    suspend fun deleteAllParts()

    @Transaction
    suspend fun replacePartsForModel(modelId: String, items: List<CachedPartEntity>) {
        deletePartsByModel(modelId)
        if (items.isNotEmpty()) {
            insertParts(items)
        }
    }

    @Transaction
    suspend fun clearAll() {
        deleteAllCriteria()
        deleteAllParts()
    }
}

@Dao
interface InspectionDraftDao {

    @Query("SELECT * FROM inspection_drafts WHERE sync_status != 'SYNCED' ORDER BY updated_at_ms DESC")
    fun observeActiveDrafts(): Flow<List<InspectionDraftEntity>>

    @Query("SELECT * FROM inspection_drafts WHERE device_id = :deviceId LIMIT 1")
    fun observeDraftByDeviceId(deviceId: String): Flow<InspectionDraftEntity?>

    @Query("SELECT * FROM inspection_drafts WHERE device_id = :deviceId LIMIT 1")
    suspend fun getDraftByDeviceId(deviceId: String): InspectionDraftEntity?

    @Query("SELECT * FROM draft_details WHERE device_id = :deviceId ORDER BY criteria_id ASC")
    suspend fun getDetailsByDeviceId(deviceId: String): List<DraftDetailEntity>

    @Query("SELECT * FROM inspection_drafts WHERE sync_status IN (:statuses) ORDER BY updated_at_ms ASC")
    suspend fun getDraftsByStatuses(statuses: List<String>): List<InspectionDraftEntity>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertDraft(draft: InspectionDraftEntity)

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertDetails(details: List<DraftDetailEntity>)

    @Query("DELETE FROM draft_details WHERE device_id = :deviceId")
    suspend fun deleteDetailsForDevice(deviceId: String)

    @Transaction
    suspend fun upsertDraftWithDetails(
        draft: InspectionDraftEntity,
        details: List<DraftDetailEntity>,
    ) {
        upsertDraft(draft)
        deleteDetailsForDevice(draft.deviceId)
        if (details.isNotEmpty()) {
            upsertDetails(details)
        }
    }

    @Query(
        """
        UPDATE draft_details
        SET uploaded_image_url = :uploadedImageUrl, updated_at_ms = :updatedAtMs
        WHERE device_id = :deviceId AND criteria_id = :criteriaId
        """,
    )
    suspend fun updateDetailUploadedImageUrl(
        deviceId: String,
        criteriaId: String,
        uploadedImageUrl: String,
        updatedAtMs: Long,
    )

    @Query(
        """
        UPDATE inspection_drafts
        SET sync_status = :syncStatus,
            sync_error_message = :syncErrorMessage,
            synced_record_id = :syncedRecordId,
            synced_score = :syncedScore,
            synced_grade = :syncedGrade,
            updated_at_ms = :updatedAtMs
        WHERE device_id = :deviceId
        """,
    )
    suspend fun updateDraftSyncState(
        deviceId: String,
        syncStatus: String,
        syncErrorMessage: String?,
        syncedRecordId: String?,
        syncedScore: Int?,
        syncedGrade: String?,
        updatedAtMs: Long,
    )

    @Query("DELETE FROM inspection_drafts WHERE device_id = :deviceId")
    suspend fun deleteDraft(deviceId: String)

    @Query("DELETE FROM inspection_drafts")
    suspend fun clearAllDrafts()
}

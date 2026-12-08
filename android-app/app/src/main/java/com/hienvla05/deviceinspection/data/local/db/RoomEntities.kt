package com.hienvla05.deviceinspection.data.local.db

import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index
import androidx.room.PrimaryKey

object DraftSyncStatus {
    const val DRAFT = "DRAFT"
    const val PENDING_SYNC = "PENDING_SYNC"
    const val SYNCING = "SYNCING"
    const val SYNC_FAILED = "SYNC_FAILED"
    const val SYNCED = "SYNCED"
}

@Entity(tableName = "cached_criteria")
data class CachedCriteriaEntity(
    @PrimaryKey
    @ColumnInfo(name = "criteria_id")
    val criteriaId: String,
    @ColumnInfo(name = "group_name")
    val groupName: String,
    @ColumnInfo(name = "criteria_name")
    val criteriaName: String,
    @ColumnInfo(name = "pass_standard")
    val passStandard: String,
    @ColumnInfo(name = "min_deduction")
    val minDeduction: Int,
    @ColumnInfo(name = "max_deduction")
    val maxDeduction: Int,
    @ColumnInfo(name = "is_critical")
    val isCritical: Boolean,
    @ColumnInfo(name = "display_order")
    val displayOrder: Int,
    @ColumnInfo(name = "cached_at_ms")
    val cachedAtMs: Long,
)

@Entity(
    tableName = "cached_parts",
    primaryKeys = ["model_id", "part_id"],
    indices = [Index(value = ["model_id"])],
)
data class CachedPartEntity(
    @ColumnInfo(name = "model_id")
    val modelId: String,
    @ColumnInfo(name = "part_id")
    val partId: String,
    @ColumnInfo(name = "part_code")
    val partCode: String,
    @ColumnInfo(name = "part_name")
    val partName: String,
    @ColumnInfo(name = "category")
    val category: String,
    @ColumnInfo(name = "unit_price")
    val unitPrice: String,
    @ColumnInfo(name = "stock_quantity")
    val stockQuantity: Int,
    @ColumnInfo(name = "min_stock_threshold")
    val minStockThreshold: Int,
    @ColumnInfo(name = "is_low_stock")
    val isLowStock: Boolean,
    @ColumnInfo(name = "is_out_of_stock")
    val isOutOfStock: Boolean,
    @ColumnInfo(name = "stock_warning_level")
    val stockWarningLevel: String,
    @ColumnInfo(name = "stock_warning_message")
    val stockWarningMessage: String?,
    @ColumnInfo(name = "updated_at")
    val updatedAt: String,
    @ColumnInfo(name = "cached_at_ms")
    val cachedAtMs: Long,
)

@Entity(
    tableName = "inspection_drafts",
    indices = [Index(value = ["client_offline_id"], unique = true)],
)
data class InspectionDraftEntity(
    @PrimaryKey
    @ColumnInfo(name = "device_id")
    val deviceId: String,
    @ColumnInfo(name = "client_offline_id")
    val clientOfflineId: String,
    @ColumnInfo(name = "receipt_code")
    val receiptCode: String,
    @ColumnInfo(name = "imei_1")
    val imei1: String,
    @ColumnInfo(name = "model_headline")
    val modelHeadline: String,
    @ColumnInfo(name = "device_json")
    val deviceJson: String,
    @ColumnInfo(name = "sync_status")
    val syncStatus: String,
    @ColumnInfo(name = "sync_error_message")
    val syncErrorMessage: String?,
    @ColumnInfo(name = "synced_record_id")
    val syncedRecordId: String?,
    @ColumnInfo(name = "synced_score")
    val syncedScore: Int?,
    @ColumnInfo(name = "synced_grade")
    val syncedGrade: String?,
    @ColumnInfo(name = "assessed_count")
    val assessedCount: Int,
    @ColumnInfo(name = "total_count")
    val totalCount: Int,
    @ColumnInfo(name = "updated_at_ms")
    val updatedAtMs: Long,
)

@Entity(
    tableName = "draft_details",
    primaryKeys = ["device_id", "criteria_id"],
    foreignKeys = [
        ForeignKey(
            entity = InspectionDraftEntity::class,
            parentColumns = ["device_id"],
            childColumns = ["device_id"],
            onDelete = ForeignKey.CASCADE,
        ),
    ],
    indices = [Index(value = ["device_id"])],
)
data class DraftDetailEntity(
    @ColumnInfo(name = "device_id")
    val deviceId: String,
    @ColumnInfo(name = "criteria_id")
    val criteriaId: String,
    @ColumnInfo(name = "result_status")
    val resultStatus: String?,
    @ColumnInfo(name = "deducted_points")
    val deductedPoints: Int,
    @ColumnInfo(name = "suggested_part_id")
    val suggestedPartId: String?,
    @ColumnInfo(name = "suggested_part_json")
    val suggestedPartJson: String?,
    @ColumnInfo(name = "note")
    val note: String,
    @ColumnInfo(name = "local_photo_path")
    val localPhotoPath: String?,
    @ColumnInfo(name = "uploaded_image_url")
    val uploadedImageUrl: String?,
    @ColumnInfo(name = "updated_at_ms")
    val updatedAtMs: Long,
)

package com.hienvla05.deviceinspection.data.sync

import com.hienvla05.deviceinspection.data.local.db.DraftSyncStatus
import com.hienvla05.deviceinspection.data.local.db.InspectionDraftStore
import com.hienvla05.deviceinspection.data.local.db.SavedInspectionDraft
import com.hienvla05.deviceinspection.data.media.DefectPhotoCompressor
import com.hienvla05.deviceinspection.data.remote.ApiException
import com.hienvla05.deviceinspection.data.remote.dto.InspectionDetailSubmitDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionSubmitRequestDto
import com.hienvla05.deviceinspection.data.repository.InspectionRepository
import com.hienvla05.deviceinspection.domain.scoring.InspectionResultStatus
import java.io.File

data class OfflineSyncSummary(
    val syncedCount: Int = 0,
    val retryNeededCount: Int = 0,
    val permanentFailureCount: Int = 0,
) {
    val shouldRetryWorker: Boolean get() = retryNeededCount > 0
}

/**
 * Động cơ đồng bộ ngoại tuyến dùng chung cho WorkManager (SyncWorker) và nút "Đồng bộ ngay".
 * Quy trình bắt buộc theo NFR-06 / TR-03:
 * 1) Tải từng ảnh lỗi cục bộ chưa upload lên POST /devices/{id}/images và lưu ngay URL vào Room
 *    để lần thử lại không upload trùng.
 * 2) Gửi POST /inspections kèm client_offline_id cố định của bản nháp để chống nhân bản phiếu.
 * 3) Nếu lỗi mạng -> giữ PENDING_SYNC để WorkManager tự thử lại khi có mạng.
 * 4) Nếu lỗi nghiệp vụ cố định (400/403/404/409/422) -> đánh dấu SYNC_FAILED kèm thông báo rõ ràng.
 */
class OfflineInspectionSyncEngine(
    private val draftStore: InspectionDraftStore,
    private val inspectionRepository: InspectionRepository,
) {

    suspend fun syncPendingDrafts(targetDeviceId: String? = null): OfflineSyncSummary {
        val candidates = if (!targetDeviceId.isNullOrBlank()) {
            listOfNotNull(draftStore.getDraft(targetDeviceId))
                .filter {
                    it.summary.syncStatus == DraftSyncStatus.PENDING_SYNC ||
                        it.summary.syncStatus == DraftSyncStatus.SYNCING ||
                        it.summary.syncStatus == DraftSyncStatus.SYNC_FAILED
                }
        } else {
            draftStore.getDraftsPendingSync()
        }

        var synced = 0
        var retryNeeded = 0
        var permanentFailures = 0

        for (draft in candidates) {
            when (syncSingleDraft(draft)) {
                SingleDraftSyncOutcome.SYNCED -> synced += 1
                SingleDraftSyncOutcome.RETRY_LATER -> retryNeeded += 1
                SingleDraftSyncOutcome.PERMANENT_FAILURE -> permanentFailures += 1
            }
        }

        return OfflineSyncSummary(
            syncedCount = synced,
            retryNeededCount = retryNeeded,
            permanentFailureCount = permanentFailures,
        )
    }

    private suspend fun syncSingleDraft(draft: SavedInspectionDraft): SingleDraftSyncOutcome {
        val deviceId = draft.summary.deviceId
        if (draft.details.isEmpty() || draft.details.any { it.resultStatus.isNullOrBlank() }) {
            draftStore.updateSyncState(
                deviceId = deviceId,
                syncStatus = DraftSyncStatus.DRAFT,
                syncErrorMessage = "Phiếu nháp chưa chấm đủ 25 hạng mục nên chưa thể đồng bộ.",
            )
            return SingleDraftSyncOutcome.PERMANENT_FAILURE
        }

        draftStore.updateSyncState(
            deviceId = deviceId,
            syncStatus = DraftSyncStatus.SYNCING,
            syncErrorMessage = null,
        )

        // Bước 1: Upload các ảnh lỗi cục bộ chưa có uploadedImageUrl
        val resolvedUrlsByCriteria = mutableMapOf<String, String?>()
        for (detail in draft.details) {
            val existingRemoteUrl = detail.uploadedImageUrl?.takeIf { it.isNotBlank() }
            if (existingRemoteUrl != null) {
                resolvedUrlsByCriteria[detail.criteriaId] = existingRemoteUrl
                continue
            }

            val localPath = detail.localPhotoPath?.takeIf { it.isNotBlank() }
            if (localPath == null) {
                resolvedUrlsByCriteria[detail.criteriaId] = null
                continue
            }

            val imageFile = File(localPath)
            if (!imageFile.isFile) {
                // Tệp tạm đã bị dọn khỏi bộ nhớ máy — vẫn cho phép đồng bộ phiếu chính
                resolvedUrlsByCriteria[detail.criteriaId] = null
                continue
            }

            val uploadResult = inspectionRepository.uploadDefectPhoto(
                deviceId = deviceId,
                imageFile = imageFile,
            )
            val uploaded = uploadResult.getOrNull()
            if (uploaded != null) {
                val remoteUrl = uploaded.image.imageUrl
                resolvedUrlsByCriteria[detail.criteriaId] = remoteUrl
                draftStore.updateDetailUploadedImageUrl(
                    deviceId = deviceId,
                    criteriaId = detail.criteriaId,
                    uploadedImageUrl = remoteUrl,
                )
            } else {
                val error = uploadResult.exceptionOrNull()
                if (isTransientError(error)) {
                    draftStore.updateSyncState(
                        deviceId = deviceId,
                        syncStatus = DraftSyncStatus.PENDING_SYNC,
                        syncErrorMessage = "Đang chờ kết nối mạng để tải ảnh lỗi và gửi phiếu.",
                    )
                    return SingleDraftSyncOutcome.RETRY_LATER
                }
                val message = (error as? ApiException)?.message
                    ?: error?.message
                    ?: "Không thể tải ảnh lỗi lên máy chủ."
                draftStore.updateSyncState(
                    deviceId = deviceId,
                    syncStatus = DraftSyncStatus.SYNC_FAILED,
                    syncErrorMessage = message,
                )
                return SingleDraftSyncOutcome.PERMANENT_FAILURE
            }
        }

        // Bước 2: Gửi POST /api/v1/inspections kèm client_offline_id duy nhất
        val submitItems = draft.details.map { detail ->
            val status = detail.resultStatus?.uppercase() ?: InspectionResultStatus.PASS.apiValue
            val isPass = status == InspectionResultStatus.PASS.apiValue
            val isFailReplace = status == InspectionResultStatus.FAIL_REPLACE.apiValue
            InspectionDetailSubmitDto(
                criteriaId = detail.criteriaId,
                resultStatus = status,
                deductedPoints = if (isPass) 0 else detail.deductedPoints,
                suggestedPartId = if (isFailReplace) detail.suggestedPartId else null,
                note = detail.note.trim().ifEmpty { null },
                evidenceImageUrl = resolvedUrlsByCriteria[detail.criteriaId],
            )
        }

        val request = InspectionSubmitRequestDto(
            deviceId = deviceId,
            clientOfflineId = draft.summary.clientOfflineId,
            details = submitItems,
        )

        val submitResult = inspectionRepository.submitInspection(request)
        val record = submitResult.getOrNull()
        if (record != null) {
            // Đồng bộ hoàn tất (cả tạo mới lẫn replay chống trùng cùng client_offline_id) -> xóa nháp chờ và dọn ảnh lỗi bền vững (IMP-13)
            draftStore.deleteDraft(deviceId)
            draft.details.forEach { detail ->
                DefectPhotoCompressor.deletePendingPhotoIfManaged(detail.localPhotoPath)
            }
            return SingleDraftSyncOutcome.SYNCED
        }

        val submitError = submitResult.exceptionOrNull()
        if (isTransientError(submitError)) {
            draftStore.updateSyncState(
                deviceId = deviceId,
                syncStatus = DraftSyncStatus.PENDING_SYNC,
                syncErrorMessage = "Chờ có mạng để tự động gửi phiếu lên máy chủ.",
            )
            return SingleDraftSyncOutcome.RETRY_LATER
        }

        val failureMessage = (submitError as? ApiException)?.message
            ?: submitError?.message
            ?: "Không thể đồng bộ phiếu kiểm định. Vui lòng mở lại để kiểm tra."
        draftStore.updateSyncState(
            deviceId = deviceId,
            syncStatus = DraftSyncStatus.SYNC_FAILED,
            syncErrorMessage = failureMessage,
        )
        return SingleDraftSyncOutcome.PERMANENT_FAILURE
    }

    private fun isTransientError(error: Throwable?): Boolean {
        val apiError = error as? ApiException ?: return true
        if (apiError.isNetworkError) return true
        return apiError.statusCode == 0 || apiError.statusCode == 408 ||
            apiError.statusCode == 429 || apiError.statusCode >= 500
    }

    private enum class SingleDraftSyncOutcome {
        SYNCED,
        RETRY_LATER,
        PERMANENT_FAILURE,
    }
}

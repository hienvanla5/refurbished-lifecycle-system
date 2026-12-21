package com.hienvla05.deviceinspection.data.sync

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import com.hienvla05.deviceinspection.ui.AppContainer
import java.util.concurrent.TimeUnit

interface InspectionSyncScheduler {
    fun enqueuePendingSync(deviceId: String? = null)
}

object NoOpInspectionSyncScheduler : InspectionSyncScheduler {
    override fun enqueuePendingSync(deviceId: String?) = Unit
}

class WorkManagerInspectionSyncScheduler(
    private val context: Context,
) : InspectionSyncScheduler {

    override fun enqueuePendingSync(deviceId: String?) {
        val constraints = Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()

        // Luôn đồng bộ toàn bộ hàng đợi bản nháp PENDING_SYNC (targetDeviceId = null)
        // để tránh ExistingWorkPolicy.REPLACE làm rơi thiết bị kiểm định trước đó (IMP-12).
        val request = OneTimeWorkRequestBuilder<InspectionSyncWorker>()
            .setConstraints(constraints)
            .setInputData(workDataOf())
            .setBackoffCriteria(
                BackoffPolicy.EXPONENTIAL,
                15L,
                TimeUnit.SECONDS,
            )
            .addTag(InspectionSyncWorker.WORK_TAG)
            .build()

        WorkManager.getInstance(context.applicationContext).enqueueUniqueWork(
            InspectionSyncWorker.UNIQUE_WORK_NAME,
            ExistingWorkPolicy.REPLACE,
            request,
        )
    }
}

class InspectionSyncWorker(
    appContext: Context,
    params: WorkerParameters,
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val container = AppContainer.getInstance(applicationContext)
        val token = container.tokenStorage.getAccessToken()
        if (token.isNullOrBlank()) {
            // Chưa đăng nhập -> không chạy lặp nền
            return Result.success()
        }

        // Bỏ qua KEY_DEVICE_ID cũ (nếu còn sót sau nâng cấp) để luôn đồng bộ trọn bộ hàng đợi (IMP-12)
        val summary = container.offlineSyncEngine.syncPendingDrafts(targetDeviceId = null)
        return if (summary.shouldRetryWorker) {
            Result.retry()
        } else {
            Result.success()
        }
    }

    companion object {
        const val UNIQUE_WORK_NAME = "refurbcheck_offline_inspection_sync"
        const val WORK_TAG = "refurbcheck_inspection_sync"
        const val KEY_DEVICE_ID = "target_device_id"
    }
}

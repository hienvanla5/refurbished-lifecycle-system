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

        val inputData = if (!deviceId.isNullOrBlank()) {
            workDataOf(InspectionSyncWorker.KEY_DEVICE_ID to deviceId)
        } else {
            workDataOf()
        }

        val request = OneTimeWorkRequestBuilder<InspectionSyncWorker>()
            .setConstraints(constraints)
            .setInputData(inputData)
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

        val targetDeviceId = inputData.getString(KEY_DEVICE_ID)
        val summary = container.offlineSyncEngine.syncPendingDrafts(targetDeviceId = targetDeviceId)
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

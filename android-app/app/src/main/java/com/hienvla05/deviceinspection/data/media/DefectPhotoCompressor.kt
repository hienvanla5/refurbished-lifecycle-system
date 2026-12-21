package com.hienvla05.deviceinspection.data.media

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.ImageDecoder
import android.net.Uri
import android.os.Build
import androidx.core.content.FileProvider
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.FileOutputStream
import kotlin.math.max
import kotlin.math.roundToInt

/**
 * Chuẩn bị tệp chụp ảnh lỗi và nén ảnh JPEG xuống <= 1600px / <= 1.5MB
 * trước khi gửi lên Backend (`POST /api/v1/devices/{id}/images`, giới hạn 10MB).
 */
object DefectPhotoCompressor {

    const val PHOTO_DIR_NAME = "pending_defect_photos"
    private const val MAX_EDGE_PX = 1600
    private const val TARGET_MAX_BYTES = 1_500_000
    private val QUALITY_STEPS = intArrayOf(82, 72, 60)

    fun resolvePhotoDir(context: Context): File = File(context.filesDir, PHOTO_DIR_NAME)

    fun deletePendingPhotoIfManaged(path: String?): Boolean {
        val cleaned = path?.trim()?.takeIf { it.isNotEmpty() } ?: return false
        val file = File(cleaned)
        if (!file.isFile) return false
        if (file.parentFile?.name != PHOTO_DIR_NAME) return false
        return runCatching { file.delete() }.getOrDefault(false)
    }

    data class CaptureFileHandle(
        val file: File,
        val contentUri: Uri,
    )

    fun createCaptureFile(context: Context, criteriaKey: String): CaptureFileHandle {
        val dir = ensurePhotoDir(context)
        val safeKey = criteriaKey.replace(Regex("[^A-Za-z0-9_-]"), "").ifEmpty { "defect" }
        val file = File(dir, "raw_${safeKey}_${System.currentTimeMillis()}.jpg")
        val uri = FileProvider.getUriForFile(
            context,
            "${context.packageName}.fileprovider",
            file,
        )
        return CaptureFileHandle(file = file, contentUri = uri)
    }

    suspend fun compressFromUri(
        context: Context,
        sourceUri: Uri,
        criteriaKey: String,
    ): Result<File> = withContext(Dispatchers.IO) {
        runCatching {
            val bitmap = decodeScaledBitmap(context, sourceUri)
                ?: throw IllegalStateException("Không thể đọc dữ liệu ảnh vừa chọn.")
            try {
                val compressedBytes = compressBitmapToJpeg(bitmap)
                val dir = ensurePhotoDir(context)
                val safeKey = criteriaKey.replace(Regex("[^A-Za-z0-9_-]"), "").ifEmpty { "defect" }
                val outFile = File(dir, "cmp_${safeKey}_${System.currentTimeMillis()}.jpg")
                FileOutputStream(outFile).use { stream ->
                    stream.write(compressedBytes)
                    stream.flush()
                }
                outFile
            } finally {
                if (!bitmap.isRecycled) {
                    bitmap.recycle()
                }
            }
        }
    }

    fun calculateTargetDimensions(
        width: Int,
        height: Int,
        maxEdgePx: Int = MAX_EDGE_PX,
    ): Pair<Int, Int> {
        if (width <= 0 || height <= 0) return Pair(maxEdgePx, maxEdgePx)
        val longest = max(width, height)
        if (longest <= maxEdgePx) return Pair(width, height)
        val scale = maxEdgePx.toFloat() / longest.toFloat()
        val targetW = max(1, (width * scale).roundToInt())
        val targetH = max(1, (height * scale).roundToInt())
        return Pair(targetW, targetH)
    }

    fun calculateInSampleSize(
        width: Int,
        height: Int,
        maxEdgePx: Int = MAX_EDGE_PX,
    ): Int {
        var inSampleSize = 1
        var longest = max(width, height)
        while (longest / 2 >= maxEdgePx) {
            longest /= 2
            inSampleSize *= 2
        }
        return inSampleSize
    }

    private fun ensurePhotoDir(context: Context): File {
        // Lưu bền vững trong filesDir thay vì cacheDir để tránh OS tự xóa ảnh chờ đồng bộ (IMP-13)
        val dir = resolvePhotoDir(context)
        if (!dir.exists()) {
            dir.mkdirs()
        }
        return dir
    }

    private fun decodeScaledBitmap(context: Context, uri: Uri): Bitmap? {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            val source = ImageDecoder.createSource(context.contentResolver, uri)
            return ImageDecoder.decodeBitmap(source) { decoder, info, _ ->
                val (targetW, targetH) = calculateTargetDimensions(
                    width = info.size.width,
                    height = info.size.height,
                )
                decoder.setTargetSize(targetW, targetH)
                decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
            }
        }

        val boundsOptions = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        context.contentResolver.openInputStream(uri)?.use { stream ->
            BitmapFactory.decodeStream(stream, null, boundsOptions)
        }
        val sampleSize = calculateInSampleSize(boundsOptions.outWidth, boundsOptions.outHeight)
        val decodeOptions = BitmapFactory.Options().apply {
            inSampleSize = sampleSize
            inPreferredConfig = Bitmap.Config.ARGB_8888
        }
        val decoded = context.contentResolver.openInputStream(uri)?.use { stream ->
            BitmapFactory.decodeStream(stream, null, decodeOptions)
        } ?: return null

        val (targetW, targetH) = calculateTargetDimensions(decoded.width, decoded.height)
        if (decoded.width == targetW && decoded.height == targetH) {
            return decoded
        }
        val scaled = Bitmap.createScaledBitmap(decoded, targetW, targetH, true)
        if (scaled !== decoded) {
            decoded.recycle()
        }
        return scaled
    }

    private fun compressBitmapToJpeg(bitmap: Bitmap): ByteArray {
        var lastBytes = ByteArray(0)
        for (quality in QUALITY_STEPS) {
            val out = ByteArrayOutputStream()
            bitmap.compress(Bitmap.CompressFormat.JPEG, quality, out)
            lastBytes = out.toByteArray()
            if (lastBytes.size <= TARGET_MAX_BYTES) {
                return lastBytes
            }
        }
        return lastBytes
    }
}

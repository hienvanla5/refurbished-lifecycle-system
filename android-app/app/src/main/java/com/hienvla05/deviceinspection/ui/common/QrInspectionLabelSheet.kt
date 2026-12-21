package com.hienvla05.deviceinspection.ui.common

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.Typeface
import android.graphics.pdf.PdfDocument
import android.os.Bundle
import android.os.CancellationSignal
import android.os.ParcelFileDescriptor
import android.print.PageRange
import android.print.PrintAttributes
import android.print.PrintDocumentAdapter
import android.print.PrintDocumentInfo
import android.print.PrintManager
import android.print.pdf.PrintedPdfDocument
import android.text.Layout
import android.text.StaticLayout
import android.text.TextPaint
import android.util.Base64
import androidx.core.content.FileProvider
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.BrokenImage
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Print
import androidx.compose.material.icons.outlined.QrCode2
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material.icons.outlined.Share
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.hienvla05.deviceinspection.R
import com.hienvla05.deviceinspection.data.remote.dto.DeviceQrLabelPayloadDto
import java.io.File
import java.io.FileOutputStream
import kotlin.math.min

/**
 * Dữ liệu hiển thị đã chuẩn hóa thuần tiếng Việt cho tem kiểm định QR (chỉ đọc).
 * Tuyệt đối không chứa token 64 hex thô, PII, mã trạng thái/vai trò nội bộ hay mã quy tắc.
 */
data class QrStickerDisplayData(
    val modelHeadline: String,
    val colorLabel: String?,
    val receiptCode: String,
    val maskedImei: String,
    val scoreGradeLabel: String,
    val statusLabel: String,
    val warrantyLabel: String?,
    val retailPriceLabel: String?,
    val lockedAtLabel: String?,
    val isReprint: Boolean,
)

fun buildQrStickerDisplayData(payload: DeviceQrLabelPayloadDto): QrStickerDisplayData {
    val modelHeadline = DeviceUiFormatters.formatModelHeadline(
        brand = payload.brand,
        modelName = payload.modelName,
        storageCapacity = payload.storageCapacity,
    )
    val localizedColor = DeviceUiFormatters.localizeColorName(payload.color).ifEmpty { null }
    val warrantyLabel = payload.recommendedWarrantyMonths
        ?.takeIf { it > 0 }
        ?.let { "Bảo hành $it tháng" }
    val retailPriceLabel = payload.finalRetailPrice
        ?.trim()
        ?.takeIf { it.isNotEmpty() }
        ?.let { DeviceUiFormatters.formatVnd(it) }
    val lockedAtLabel = DeviceUiFormatters.formatTimestamp(payload.lockedAt).ifEmpty { null }

    return QrStickerDisplayData(
        modelHeadline = modelHeadline,
        colorLabel = localizedColor,
        receiptCode = payload.receiptCode.trim(),
        maskedImei = payload.maskedImei.trim(),
        scoreGradeLabel = "${payload.overallScore}/100 · ${DeviceUiFormatters.gradeLabel(payload.overallGrade)}",
        statusLabel = DeviceUiFormatters.statusLabel(payload.status),
        warrantyLabel = warrantyLabel,
        retailPriceLabel = retailPriceLabel,
        lockedAtLabel = lockedAtLabel,
        isReprint = payload.isReprint,
    )
}

fun buildQrPrintJobName(receiptCode: String): String {
    val safeCode = receiptCode
        .trim()
        .replace(Regex("[^A-Za-z0-9_-]"), "_")
        .ifEmpty { "thiet_bi" }
    return "Tem_Kiem_Dinh_$safeCode"
}

data class QrStickerLayoutMetrics(
    val scaleUnit: Float,
    val cardWidth: Float,
    val cardLeft: Float,
    val qrSize: Float,
    val titleTextSize: Float,
    val modelTextSize: Float,
    val infoTextSize: Float,
    val badgeTextSize: Float,
    val footerTextSize: Float,
)

/**
 * Tính tỷ lệ co giãn đồng bộ cho thẻ tem theo kích thước trang in (A6 / A4 / tem nhiệt / PNG),
 * bảo đảm thẻ tem phủ rộng ~85–90% trang, chữ và mã QR to rõ và không tràn biên.
 */
fun computeQrStickerLayoutMetrics(
    pageWidth: Float,
    pageHeight: Float,
    rowCount: Int,
    hasColorLine: Boolean,
): QrStickerLayoutMetrics {
    val safeW = pageWidth.coerceAtLeast(140f)
    val safeH = pageHeight.coerceAtLeast(180f)
    val margin = min(safeW, safeH) * 0.05f
    val availW = (safeW - margin * 2f).coerceAtLeast(120f)
    val availH = (safeH - margin * 2f).coerceAtLeast(160f)

    // Tổng chiều cao ước tính theo hệ đơn vị chuẩn (cardWidth = 300u):
    // padTop(18) + header(18) + gap(10) + qr(162) + gap(12) + model2Lines(36) +
    // optionalColor(16) + badge(34) + divider(14) + rows(rowCount * 20) + footer(20) + padBottom(14)
    val estimatedUnitsH = 338f + (if (hasColorLine) 16f else 0f) + (rowCount.coerceIn(2, 6) * 20f)
    val u = min(availW / 300f, availH / estimatedUnitsH)
    val cardW = 300f * u
    val cardLeft = (safeW - cardW) / 2f

    return QrStickerLayoutMetrics(
        scaleUnit = u,
        cardWidth = cardW,
        cardLeft = cardLeft,
        qrSize = 162f * u,
        titleTextSize = 13.5f * u,
        modelTextSize = 15.0f * u,
        infoTextSize = 11.2f * u,
        badgeTextSize = 12.2f * u,
        footerTextSize = 9.5f * u,
    )
}

private fun decodeQrPngBitmap(payload: DeviceQrLabelPayloadDto): Bitmap? {
    val rawBase64 = payload.qrImageBase64
        .trim()
        .ifEmpty {
            payload.qrImageDataUrl.substringAfter("base64,", "").trim()
        }
    if (rawBase64.isEmpty()) return null
    return runCatching {
        val bytes = Base64.decode(rawBase64, Base64.DEFAULT)
        BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
    }.getOrNull()
}

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun QrInspectionLabelSheet(
    isLoading: Boolean,
    payload: DeviceQrLabelPayloadDto?,
    errorMessage: String?,
    onRetry: () -> Unit,
    onDismiss: () -> Unit,
) {
    val context = LocalContext.current
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    var printErrorMessage by remember(payload?.deviceId) { mutableStateOf<String?>(null) }

    val displayData = remember(payload) { payload?.let(::buildQrStickerDisplayData) }
    val qrBitmap = remember(payload?.qrImageBase64, payload?.qrImageDataUrl) {
        payload?.let(::decodeQrPngBitmap)
    }

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = sheetState,
        containerColor = MaterialTheme.colorScheme.surface,
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .navigationBarsPadding()
                .padding(horizontal = 20.dp)
                .padding(bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Icon(
                    imageVector = Icons.Outlined.QrCode2,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(24.dp),
                )
                Text(
                    text = "Tem kiểm định",
                    style = MaterialTheme.typography.titleLarge,
                    color = MaterialTheme.colorScheme.onSurface,
                    modifier = Modifier.weight(1f),
                )
            }

            when {
                isLoading -> {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(vertical = 40.dp),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        CircularProgressIndicator()
                        Text(
                            text = "Đang tải tem kiểm định...",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }

                !errorMessage.isNullOrBlank() || payload == null || displayData == null -> {
                    Surface(
                        color = MaterialTheme.colorScheme.errorContainer,
                        shape = RoundedCornerShape(14.dp),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Row(
                            modifier = Modifier.padding(14.dp),
                            horizontalArrangement = Arrangement.spacedBy(10.dp),
                            verticalAlignment = Alignment.Top,
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.ErrorOutline,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.onErrorContainer,
                                modifier = Modifier.size(20.dp),
                            )
                            Text(
                                text = errorMessage ?: "Chưa tải được dữ liệu tem kiểm định.",
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onErrorContainer,
                            )
                        }
                    }

                    Button(
                        onClick = onRetry,
                        shape = RoundedCornerShape(12.dp),
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 48.dp),
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.Refresh,
                            contentDescription = null,
                            modifier = Modifier.size(18.dp),
                        )
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("Thử tải lại")
                    }
                }

                else -> {
                    // Khung xem trước tem giấy luôn dùng nền trắng tinh khiết + mực đen đậm
                    // để giữ tương phản quang học tối đa khi quét mã QR kể cả ở chế độ tối.
                    QrStickerPreviewCard(
                        displayData = displayData,
                        qrBitmap = qrBitmap,
                    )

                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp),
                    ) {
                        SemanticStatusPill(
                            text = displayData.statusLabel,
                            tone = SemanticTone.INFO,
                        )
                        if (displayData.isReprint) {
                            SemanticStatusPill(
                                text = "Bản in lại",
                                tone = SemanticTone.NEUTRAL,
                            )
                        }
                    }

                    Surface(
                        color = MaterialTheme.colorScheme.surfaceContainerLow,
                        shape = RoundedCornerShape(12.dp),
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.Info,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.onSurfaceVariant,
                                modifier = Modifier.size(18.dp),
                            )
                            Text(
                                text = "Chế độ chỉ đọc — in tem không làm thay đổi trạng thái thiết bị.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }

                    if (!printErrorMessage.isNullOrBlank()) {
                        Surface(
                            color = MaterialTheme.colorScheme.errorContainer,
                            shape = RoundedCornerShape(12.dp),
                            modifier = Modifier.fillMaxWidth(),
                        ) {
                            Text(
                                text = printErrorMessage.orEmpty(),
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onErrorContainer,
                                modifier = Modifier.padding(12.dp),
                            )
                        }
                    }

                    Button(
                        onClick = {
                            if (qrBitmap == null) {
                                printErrorMessage = "Ảnh mã QR chưa hợp lệ để gửi tới dịch vụ in."
                                return@Button
                            }
                            printErrorMessage = null
                            printInspectionSticker(
                                context = context,
                                displayData = displayData,
                                qrBitmap = qrBitmap,
                            ).onFailure {
                                printErrorMessage = "Không thể mở dịch vụ in trên thiết bị này."
                            }
                        },
                        enabled = qrBitmap != null,
                        shape = RoundedCornerShape(12.dp),
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 50.dp),
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.Print,
                            contentDescription = null,
                            modifier = Modifier.size(20.dp),
                        )
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("In / Lưu PDF tem kiểm định")
                    }

                    FilledTonalButton(
                        onClick = {
                            if (qrBitmap == null) {
                                printErrorMessage = "Ảnh mã QR chưa hợp lệ để xuất tệp PNG."
                                return@FilledTonalButton
                            }
                            printErrorMessage = null
                            shareInspectionStickerPng(
                                context = context,
                                displayData = displayData,
                                qrBitmap = qrBitmap,
                            ).onFailure {
                                printErrorMessage = "Không thể tạo hoặc chia sẻ ảnh tem PNG lúc này."
                            }
                        },
                        enabled = qrBitmap != null,
                        shape = RoundedCornerShape(12.dp),
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 48.dp),
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.Share,
                            contentDescription = null,
                            modifier = Modifier.size(19.dp),
                        )
                        Spacer(modifier = Modifier.width(8.dp))
                        Text("Chia sẻ / Lưu ảnh tem (PNG)")
                    }
                }
            }

            OutlinedButton(
                onClick = onDismiss,
                shape = RoundedCornerShape(12.dp),
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(min = 48.dp),
            ) {
                Text("Đóng")
            }
        }
    }
}

@Composable
private fun QrStickerPreviewCard(
    displayData: QrStickerDisplayData,
    qrBitmap: Bitmap?,
) {
    val stickerInk = androidx.compose.ui.graphics.Color(0xFF0F172A)
    val stickerMutedInk = androidx.compose.ui.graphics.Color(0xFF475569)
    val stickerBorder = androidx.compose.ui.graphics.Color(0xFFCBD5E1)
    val stickerBadgeBg = androidx.compose.ui.graphics.Color(0xFFCCFBF1)
    val stickerBadgeInk = androidx.compose.ui.graphics.Color(0xFF042F2E)

    Surface(
        color = androidx.compose.ui.graphics.Color.White,
        shape = RoundedCornerShape(16.dp),
        border = BorderStroke(1.5.dp, stickerBorder),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 16.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                Image(
                    painter = painterResource(id = R.drawable.ic_brand_refurbcheck_color),
                    contentDescription = null,
                    modifier = Modifier.size(16.dp),
                )
                Text(
                    text = "RefurbCheck · Tem kiểm định",
                    style = MaterialTheme.typography.labelLarge.copy(fontWeight = FontWeight.Bold),
                    color = stickerInk,
                    textAlign = TextAlign.Center,
                )
            }

            Box(
                modifier = Modifier
                    .widthIn(max = 188.dp)
                    .fillMaxWidth(0.58f)
                    .aspectRatio(1f)
                    .background(
                        color = androidx.compose.ui.graphics.Color.White,
                        shape = RoundedCornerShape(8.dp),
                    ),
                contentAlignment = Alignment.Center,
            ) {
                if (qrBitmap != null) {
                    Image(
                        bitmap = qrBitmap.asImageBitmap(),
                        contentDescription = "Mã QR kiểm định",
                        contentScale = ContentScale.Fit,
                        filterQuality = FilterQuality.None,
                        modifier = Modifier
                            .fillMaxWidth()
                            .aspectRatio(1f),
                    )
                } else {
                    Column(
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(6.dp),
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.BrokenImage,
                            contentDescription = null,
                            tint = stickerMutedInk,
                            modifier = Modifier.size(32.dp),
                        )
                        Text(
                            text = "Không hiển thị được mã QR",
                            style = MaterialTheme.typography.bodySmall,
                            color = stickerMutedInk,
                            textAlign = TextAlign.Center,
                        )
                    }
                }
            }

            Column(
                modifier = Modifier.fillMaxWidth(),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(2.dp),
            ) {
                Text(
                    text = displayData.modelHeadline,
                    style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.Bold),
                    color = stickerInk,
                    textAlign = TextAlign.Center,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
                if (!displayData.colorLabel.isNullOrBlank()) {
                    Text(
                        text = displayData.colorLabel,
                        style = MaterialTheme.typography.bodySmall,
                        color = stickerMutedInk,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }

            Surface(
                color = stickerBadgeBg,
                shape = RoundedCornerShape(8.dp),
            ) {
                Text(
                    text = displayData.scoreGradeLabel,
                    style = MaterialTheme.typography.labelLarge.copy(
                        fontWeight = FontWeight.Bold,
                        fontFeatureSettings = "tnum",
                    ),
                    color = stickerBadgeInk,
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 5.dp),
                )
            }

            HorizontalDivider(color = stickerBorder)

            Column(
                modifier = Modifier.fillMaxWidth(),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                StickerInfoRow(label = "Mã phiếu", value = displayData.receiptCode, isMono = true, ink = stickerInk, mutedInk = stickerMutedInk)
                StickerInfoRow(label = "IMEI", value = displayData.maskedImei, isMono = true, ink = stickerInk, mutedInk = stickerMutedInk)
                displayData.warrantyLabel?.let { warranty ->
                    StickerInfoRow(label = "Bảo hành", value = warranty, isMono = false, ink = stickerInk, mutedInk = stickerMutedInk)
                }
                displayData.retailPriceLabel?.let { price ->
                    StickerInfoRow(label = "Giá niêm yết", value = price, isMono = true, ink = stickerInk, mutedInk = stickerMutedInk)
                }
                displayData.lockedAtLabel?.let { lockedAt ->
                    StickerInfoRow(label = "Khóa lúc", value = lockedAt, isMono = false, ink = stickerInk, mutedInk = stickerMutedInk)
                }
            }

            Spacer(modifier = Modifier.height(2.dp))
            Text(
                text = "Quét mã QR để tra cứu hồ sơ kiểm định",
                style = MaterialTheme.typography.labelSmall,
                color = stickerMutedInk,
                textAlign = TextAlign.Center,
            )
        }
    }
}

@Composable
private fun StickerInfoRow(
    label: String,
    value: String,
    isMono: Boolean,
    ink: androidx.compose.ui.graphics.Color,
    mutedInk: androidx.compose.ui.graphics.Color,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.Top,
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodySmall,
            color = mutedInk,
        )
        Spacer(modifier = Modifier.width(12.dp))
        Text(
            text = value,
            style = if (isMono) {
                MaterialTheme.typography.bodySmall.copy(
                    fontFamily = FontFamily.Monospace,
                    fontWeight = FontWeight.SemiBold,
                    fontFeatureSettings = "tnum",
                )
            } else {
                MaterialTheme.typography.bodySmall.copy(fontWeight = FontWeight.SemiBold)
            },
            color = ink,
            textAlign = TextAlign.End,
            modifier = Modifier.weight(1f, fill = false),
        )
    }
}

private const val SHARED_QR_DIR_NAME = "shared_qr_labels"

/**
 * In hoặc lưu PDF tem kiểm định qua Android PrintManager gốc (mặc định khổ tem A6,
 * tự co giãn đầy trang khi đổi sang A4 hoặc khổ tem nhiệt khác).
 */
private fun printInspectionSticker(
    context: Context,
    displayData: QrStickerDisplayData,
    qrBitmap: Bitmap,
): Result<Unit> = runCatching {
    val printManager = context.getSystemService(Context.PRINT_SERVICE) as? PrintManager
        ?: throw IllegalStateException("Thiết bị không hỗ trợ dịch vụ in.")
    val jobName = buildQrPrintJobName(displayData.receiptCode)
    val attributes = PrintAttributes.Builder()
        .setMediaSize(PrintAttributes.MediaSize.ISO_A6)
        .setMinMargins(PrintAttributes.Margins.NO_MARGINS)
        .setColorMode(PrintAttributes.COLOR_MODE_COLOR)
        .build()

    printManager.print(
        jobName,
        QrStickerPrintDocumentAdapter(
            context = context.applicationContext,
            jobName = jobName,
            displayData = displayData,
            qrBitmap = qrBitmap,
        ),
        attributes,
    )
}

/**
 * Xuất riêng thẻ tem kiểm định thành ảnh PNG sắc nét (1080x1500px) và mở Share Sheet hệ thống
 * để lưu về máy, gửi Zalo hoặc in qua ứng dụng máy in nhiệt Bluetooth (0 quyền Storage).
 */
private fun shareInspectionStickerPng(
    context: Context,
    displayData: QrStickerDisplayData,
    qrBitmap: Bitmap,
): Result<Unit> = runCatching {
    val pngWidth = 1080
    val pngHeight = 1500
    val outputBitmap = Bitmap.createBitmap(pngWidth, pngHeight, Bitmap.Config.ARGB_8888)
    try {
        val canvas = Canvas(outputBitmap)
        drawStickerPage(canvas, displayData, qrBitmap)

        val shareDir = File(context.filesDir, SHARED_QR_DIR_NAME).apply { mkdirs() }
        // Dọn các ảnh chia sẻ cũ để không tích tụ dung lượng bộ nhớ
        shareDir.listFiles()?.forEach { existing ->
            if (existing.isFile) runCatching { existing.delete() }
        }
        val fileName = "${buildQrPrintJobName(displayData.receiptCode)}.png"
        val outFile = File(shareDir, fileName)
        FileOutputStream(outFile).use { stream ->
            outputBitmap.compress(Bitmap.CompressFormat.PNG, 100, stream)
            stream.flush()
        }

        val contentUri = FileProvider.getUriForFile(
            context,
            "${context.packageName}.fileprovider",
            outFile,
        )
        val shareIntent = Intent(Intent.ACTION_SEND).apply {
            type = "image/png"
            putExtra(Intent.EXTRA_STREAM, contentUri)
            putExtra(Intent.EXTRA_SUBJECT, "Tem kiểm định ${displayData.receiptCode}")
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
        val chooser = Intent.createChooser(shareIntent, "Chia sẻ hoặc lưu ảnh tem kiểm định")
        context.startActivity(chooser)
    } finally {
        if (!outputBitmap.isRecycled) {
            outputBitmap.recycle()
        }
    }
}

private class QrStickerPrintDocumentAdapter(
    private val context: Context,
    private val jobName: String,
    private val displayData: QrStickerDisplayData,
    private val qrBitmap: Bitmap,
) : PrintDocumentAdapter() {

    private var pdfDocument: PrintedPdfDocument? = null

    override fun onLayout(
        oldAttributes: PrintAttributes?,
        newAttributes: PrintAttributes,
        cancellationSignal: CancellationSignal?,
        callback: LayoutResultCallback,
        extras: Bundle?,
    ) {
        pdfDocument = PrintedPdfDocument(context, newAttributes)
        if (cancellationSignal?.isCanceled == true) {
            callback.onLayoutCancelled()
            return
        }
        val info = PrintDocumentInfo.Builder("$jobName.pdf")
            .setContentType(PrintDocumentInfo.CONTENT_TYPE_DOCUMENT)
            .setPageCount(1)
            .build()
        callback.onLayoutFinished(info, true)
    }

    override fun onWrite(
        pages: Array<out PageRange>?,
        destination: ParcelFileDescriptor,
        cancellationSignal: CancellationSignal?,
        callback: WriteResultCallback,
    ) {
        val doc = pdfDocument ?: run {
            callback.onWriteFailed("Không thể khởi tạo tài liệu in.")
            return
        }
        val page: PdfDocument.Page = doc.startPage(0)
        try {
            if (cancellationSignal?.isCanceled == true) {
                doc.finishPage(page)
                callback.onWriteCancelled()
                return
            }
            drawStickerPage(page.canvas, displayData, qrBitmap)
            doc.finishPage(page)
            FileOutputStream(destination.fileDescriptor).use { out ->
                doc.writeTo(out)
            }
            callback.onWriteFinished(arrayOf(PageRange.ALL_PAGES))
        } catch (exc: Exception) {
            callback.onWriteFailed(exc.message)
        } finally {
            doc.close()
            pdfDocument = null
        }
    }

    override fun onFinish() {
        pdfDocument?.close()
        pdfDocument = null
    }
}

private fun drawStickerPage(
    canvas: Canvas,
    displayData: QrStickerDisplayData,
    qrBitmap: Bitmap,
) {
    val pageW = canvas.width.toFloat()
    val pageH = canvas.height.toFloat()
    canvas.drawColor(Color.WHITE)

    val rows = buildList {
        add("Mã phiếu" to displayData.receiptCode)
        add("IMEI" to displayData.maskedImei)
        displayData.warrantyLabel?.let { add("Bảo hành" to it) }
        displayData.retailPriceLabel?.let { add("Giá niêm yết" to it) }
        displayData.lockedAtLabel?.let { add("Khóa lúc" to it) }
    }
    val hasColor = !displayData.colorLabel.isNullOrBlank()
    val metrics = computeQrStickerLayoutMetrics(
        pageWidth = pageW,
        pageHeight = pageH,
        rowCount = rows.size,
        hasColorLine = hasColor,
    )

    val u = metrics.scaleUnit
    val cardW = metrics.cardWidth
    val left = metrics.cardLeft
    val padX = 18f * u
    val innerW = (cardW - padX * 2f).toInt().coerceAtLeast(80)

    val titlePaint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#0F172A")
        textSize = metrics.titleTextSize
        typeface = Typeface.create(Typeface.SANS_SERIF, Typeface.BOLD)
        textAlign = Paint.Align.CENTER
    }
    val modelPaint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#0F172A")
        textSize = metrics.modelTextSize
        typeface = Typeface.create(Typeface.SANS_SERIF, Typeface.BOLD)
    }
    val mutedPaint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#475569")
        textSize = metrics.infoTextSize
        typeface = Typeface.create(Typeface.SANS_SERIF, Typeface.NORMAL)
    }
    val valuePaint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#0F172A")
        textSize = metrics.infoTextSize
        typeface = Typeface.create(Typeface.MONOSPACE, Typeface.BOLD)
        textAlign = Paint.Align.RIGHT
    }
    val badgeTextPaint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#042F2E")
        textSize = metrics.badgeTextSize
        typeface = Typeface.create(Typeface.SANS_SERIF, Typeface.BOLD)
        textAlign = Paint.Align.CENTER
    }
    val borderPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = (1.6f * u).coerceAtLeast(1.2f)
        color = Color.parseColor("#0F172A")
    }
    val dividerPaint = Paint().apply {
        style = Paint.Style.STROKE
        strokeWidth = (0.9f * u).coerceAtLeast(0.75f)
        color = Color.parseColor("#CBD5E1")
    }
    val badgeFillPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.FILL
        color = Color.parseColor("#CCFBF1")
    }
    val qrPaint = Paint().apply {
        isFilterBitmap = false
    }

    val modelLayout = StaticLayout.Builder
        .obtain(displayData.modelHeadline, 0, displayData.modelHeadline.length, modelPaint, innerW)
        .setAlignment(Layout.Alignment.ALIGN_CENTER)
        .setLineSpacing(1.5f * u, 1.0f)
        .setMaxLines(2)
        .build()

    // Đo chính xác tổng chiều cao nội dung để căn giữa thẻ tem cân đối theo chiều dọc
    val topPad = 24f * u
    val headerStep = 14f * u
    val qrSize = metrics.qrSize
    val qrBottomGap = 14f * u
    val modelBottomGap = 6f * u
    val colorStep = if (hasColor) 16f * u else 0f
    val badgeBlockH = 34f * u
    val dividerStep = 16f * u
    val rowStep = 19.5f * u
    val footerStep = 22f * u
    val contentH = topPad + headerStep + qrSize + qrBottomGap +
        modelLayout.height + modelBottomGap + colorStep +
        badgeBlockH + dividerStep + (rows.size * rowStep) + footerStep
    val top = ((pageH - contentH) / 2f).coerceAtLeast(min(pageW, pageH) * 0.04f)

    var cursorY = top + topPad
    canvas.drawText("RefurbCheck · Tem kiểm định", left + cardW / 2f, cursorY, titlePaint)
    cursorY += headerStep

    val qrLeft = left + (cardW - qrSize) / 2f
    val srcRect = Rect(0, 0, qrBitmap.width, qrBitmap.height)
    val dstRect = RectF(qrLeft, cursorY, qrLeft + qrSize, cursorY + qrSize)
    canvas.drawBitmap(qrBitmap, srcRect, dstRect, qrPaint)
    cursorY += qrSize + qrBottomGap

    canvas.save()
    canvas.translate(left + padX, cursorY)
    modelLayout.draw(canvas)
    canvas.restore()
    cursorY += modelLayout.height + modelBottomGap

    if (hasColor) {
        val colorPaint = TextPaint(mutedPaint).apply { textAlign = Paint.Align.CENTER }
        canvas.drawText(displayData.colorLabel.orEmpty(), left + cardW / 2f, cursorY + 10f * u, colorPaint)
        cursorY += colorStep
    }

    val badgeW = (badgeTextPaint.measureText(displayData.scoreGradeLabel) + 28f * u).coerceAtMost(innerW.toFloat())
    val badgeRect = RectF(
        left + (cardW - badgeW) / 2f,
        cursorY + 3f * u,
        left + (cardW + badgeW) / 2f,
        cursorY + 27f * u,
    )
    canvas.drawRoundRect(badgeRect, 7f * u, 7f * u, badgeFillPaint)
    canvas.drawText(displayData.scoreGradeLabel, left + cardW / 2f, cursorY + 19.5f * u, badgeTextPaint)
    cursorY += badgeBlockH

    canvas.drawLine(left + padX, cursorY, left + cardW - padX, cursorY, dividerPaint)
    cursorY += dividerStep

    rows.forEach { (label, value) ->
        canvas.drawText(label, left + padX, cursorY, mutedPaint)
        canvas.drawText(value, left + cardW - padX, cursorY, valuePaint)
        cursorY += rowStep
    }

    val footerPaint = TextPaint(mutedPaint).apply {
        textSize = metrics.footerTextSize
        textAlign = Paint.Align.CENTER
    }
    canvas.drawText("Quét mã QR để tra cứu hồ sơ kiểm định", left + cardW / 2f, cursorY + 4f * u, footerPaint)
    val cardBottom = min(top + contentH, pageH - min(pageW, pageH) * 0.04f)
    canvas.drawRoundRect(RectF(left, top, left + cardW, cardBottom), 10f * u, 10f * u, borderPaint)
}

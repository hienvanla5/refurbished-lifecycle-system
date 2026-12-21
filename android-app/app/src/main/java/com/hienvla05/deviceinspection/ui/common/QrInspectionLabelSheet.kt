package com.hienvla05.deviceinspection.ui.common

import android.content.Context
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
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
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
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.hienvla05.deviceinspection.data.remote.dto.DeviceQrLabelPayloadDto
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
            Text(
                text = "RefurbCheck · Tem kiểm định",
                style = MaterialTheme.typography.labelLarge.copy(fontWeight = FontWeight.Bold),
                color = stickerInk,
                textAlign = TextAlign.Center,
            )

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

/**
 * In hoặc lưu PDF tem kiểm định qua Android PrintManager gốc (không cần WebView).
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
        .setMediaSize(PrintAttributes.MediaSize.ISO_A4)
        .setColorMode(PrintAttributes.COLOR_MODE_MONOCHROME)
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

    val cardW = min(pageW * 0.62f, 270f).coerceAtLeast(min(pageW - 24f, 180f))
    val padX = 16f
    val innerW = (cardW - padX * 2f).toInt().coerceAtLeast(100)
    val left = (pageW - cardW) / 2f
    val top = 36f

    val titlePaint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#0F172A")
        textSize = 11.5f
        typeface = Typeface.create(Typeface.SANS_SERIF, Typeface.BOLD)
        textAlign = Paint.Align.CENTER
    }
    val modelPaint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#0F172A")
        textSize = 12f
        typeface = Typeface.create(Typeface.SANS_SERIF, Typeface.BOLD)
    }
    val mutedPaint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#475569")
        textSize = 8.8f
        typeface = Typeface.create(Typeface.SANS_SERIF, Typeface.NORMAL)
    }
    val valuePaint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#0F172A")
        textSize = 8.8f
        typeface = Typeface.create(Typeface.MONOSPACE, Typeface.BOLD)
        textAlign = Paint.Align.RIGHT
    }
    val badgeTextPaint = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Color.parseColor("#042F2E")
        textSize = 10f
        typeface = Typeface.create(Typeface.SANS_SERIF, Typeface.BOLD)
        textAlign = Paint.Align.CENTER
    }
    val borderPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = 1.2f
        color = Color.parseColor("#0F172A")
    }
    val dividerPaint = Paint().apply {
        style = Paint.Style.STROKE
        strokeWidth = 0.7f
        color = Color.parseColor("#CBD5E1")
    }
    val badgeFillPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.FILL
        color = Color.parseColor("#CCFBF1")
    }
    val qrPaint = Paint().apply {
        isFilterBitmap = false
    }

    var cursorY = top + 20f
    canvas.drawText("RefurbCheck · Tem kiểm định", left + cardW / 2f, cursorY, titlePaint)
    cursorY += 12f

    val qrSize = min(innerW * 0.76f, 148f)
    val qrLeft = left + (cardW - qrSize) / 2f
    val srcRect = Rect(0, 0, qrBitmap.width, qrBitmap.height)
    val dstRect = RectF(qrLeft, cursorY, qrLeft + qrSize, cursorY + qrSize)
    canvas.drawBitmap(qrBitmap, srcRect, dstRect, qrPaint)
    cursorY += qrSize + 12f

    val modelLayout = StaticLayout.Builder
        .obtain(displayData.modelHeadline, 0, displayData.modelHeadline.length, modelPaint, innerW)
        .setAlignment(Layout.Alignment.ALIGN_CENTER)
        .setLineSpacing(1.1f, 1.0f)
        .setMaxLines(2)
        .build()
    canvas.save()
    canvas.translate(left + padX, cursorY)
    modelLayout.draw(canvas)
    canvas.restore()
    cursorY += modelLayout.height + 6f

    if (!displayData.colorLabel.isNullOrBlank()) {
        val colorPaint = TextPaint(mutedPaint).apply { textAlign = Paint.Align.CENTER }
        canvas.drawText(displayData.colorLabel, left + cardW / 2f, cursorY + 8f, colorPaint)
        cursorY += 14f
    }

    val badgeW = (badgeTextPaint.measureText(displayData.scoreGradeLabel) + 22f).coerceAtMost(innerW.toFloat())
    val badgeRect = RectF(
        left + (cardW - badgeW) / 2f,
        cursorY + 2f,
        left + (cardW + badgeW) / 2f,
        cursorY + 22f,
    )
    canvas.drawRoundRect(badgeRect, 5f, 5f, badgeFillPaint)
    canvas.drawText(displayData.scoreGradeLabel, left + cardW / 2f, cursorY + 15.5f, badgeTextPaint)
    cursorY += 32f

    canvas.drawLine(left + padX, cursorY, left + cardW - padX, cursorY, dividerPaint)
    cursorY += 13f

    val rows = buildList {
        add("Mã phiếu" to displayData.receiptCode)
        add("IMEI" to displayData.maskedImei)
        displayData.warrantyLabel?.let { add("Bảo hành" to it) }
        displayData.retailPriceLabel?.let { add("Giá niêm yết" to it) }
        displayData.lockedAtLabel?.let { add("Khóa lúc" to it) }
    }
    rows.forEach { (label, value) ->
        canvas.drawText(label, left + padX, cursorY, mutedPaint)
        canvas.drawText(value, left + cardW - padX, cursorY, valuePaint)
        cursorY += 14f
    }

    cursorY += 4f
    val footerPaint = TextPaint(mutedPaint).apply {
        textSize = 7.8f
        textAlign = Paint.Align.CENTER
    }
    canvas.drawText("Quét mã QR để tra cứu hồ sơ kiểm định", left + cardW / 2f, cursorY, footerPaint)
    cursorY += 14f

    val cardBottom = min(cursorY, pageH - 20f)
    canvas.drawRoundRect(RectF(left, top, left + cardW, cardBottom), 8f, 8f, borderPaint)
}

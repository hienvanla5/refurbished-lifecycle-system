package com.hienvla05.deviceinspection.ui.scanner

import android.os.SystemClock
import androidx.annotation.OptIn
import androidx.camera.core.ExperimentalGetImage
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import com.google.mlkit.vision.barcode.BarcodeScannerOptions
import com.google.mlkit.vision.barcode.BarcodeScanning
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import com.hienvla05.deviceinspection.scanner.ImeiScannerParser
import com.hienvla05.deviceinspection.scanner.OcrConsensusStabilizer
import com.hienvla05.deviceinspection.scanner.ScanCandidate
import com.hienvla05.deviceinspection.scanner.ScannerMode
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicReference

class ImeiCameraAnalyzer(
    initialMode: ScannerMode,
    private val onCandidatesLocked: (
        candidates: List<ScanCandidate>,
        mode: ScannerMode,
        elapsedMs: Long,
    ) -> Unit,
) : ImageAnalysis.Analyzer {

    private val modeRef = AtomicReference(initialMode)
    private val pausedRef = AtomicBoolean(false)
    private val knownCodesRef = AtomicReference<Set<String>>(emptySet())
    private val ocrStabilizer = OcrConsensusStabilizer(
        windowMs = 800L,
        requiredHits = 2,
        clockMs = { SystemClock.elapsedRealtime() },
    )

    private val barcodeScanner = BarcodeScanning.getClient(
        BarcodeScannerOptions.Builder()
            .setBarcodeFormats(
                Barcode.FORMAT_CODE_128,
                Barcode.FORMAT_CODE_39,
                Barcode.FORMAT_CODE_93,
                Barcode.FORMAT_ITF,
                Barcode.FORMAT_EAN_13,
                Barcode.FORMAT_UPC_A,
                Barcode.FORMAT_CODABAR,
                Barcode.FORMAT_QR_CODE,
                Barcode.FORMAT_DATA_MATRIX,
                Barcode.FORMAT_PDF417,
            )
            .build(),
    )

    private val textRecognizer = TextRecognition.getClient(
        TextRecognizerOptions.DEFAULT_OPTIONS,
    )

    fun setMode(mode: ScannerMode) {
        val previous = modeRef.getAndSet(mode)
        if (previous != mode) {
            ocrStabilizer.reset()
        }
    }

    fun setPaused(paused: Boolean) {
        val previous = pausedRef.getAndSet(paused)
        if (previous && !paused) {
            ocrStabilizer.reset()
        }
    }

    fun setKnownQueueCodes(codes: Set<String>) {
        knownCodesRef.set(codes)
    }

    fun release() {
        pausedRef.set(true)
        runCatching { barcodeScanner.close() }
        runCatching { textRecognizer.close() }
    }

    @OptIn(ExperimentalGetImage::class)
    override fun analyze(imageProxy: ImageProxy) {
        if (pausedRef.get()) {
            imageProxy.close()
            return
        }

        val mediaImage = imageProxy.image
        if (mediaImage == null) {
            imageProxy.close()
            return
        }

        val activeMode = modeRef.get()
        val startMs = SystemClock.elapsedRealtime()
        val inputImage = InputImage.fromMediaImage(mediaImage, imageProxy.imageInfo.rotationDegrees)

        when (activeMode) {
            ScannerMode.BARCODE -> {
                barcodeScanner.process(inputImage)
                    .addOnSuccessListener { barcodes ->
                        if (pausedRef.get() || modeRef.get() != ScannerMode.BARCODE) return@addOnSuccessListener
                        val extracted = linkedMapOf<String, ScanCandidate>()
                        barcodes.forEach { barcode ->
                            val raw = barcode.rawValue ?: barcode.displayValue
                            ImeiScannerParser.extractFromBarcode(raw).forEach { candidate ->
                                val prev = extracted[candidate.code]
                                if (prev == null || candidate.priorityScore > prev.priorityScore) {
                                    extracted[candidate.code] = candidate
                                }
                            }
                        }
                        val sorted = extracted.values.sortedByDescending { it.priorityScore }
                        if (sorted.isNotEmpty() && pausedRef.compareAndSet(false, true)) {
                            val elapsedMs = (SystemClock.elapsedRealtime() - startMs).coerceAtLeast(1L)
                            onCandidatesLocked(sorted, ScannerMode.BARCODE, elapsedMs)
                        }
                    }
                    .addOnCompleteListener {
                        imageProxy.close()
                    }
            }

            ScannerMode.OCR -> {
                textRecognizer.process(inputImage)
                    .addOnSuccessListener { visionText ->
                        if (pausedRef.get() || modeRef.get() != ScannerMode.OCR) return@addOnSuccessListener
                        val rawCandidates = ImeiScannerParser.extractFromOcrText(visionText.text)
                        val lockedCandidates = ocrStabilizer.submit(
                            candidates = rawCandidates,
                            knownPriorityCodes = knownCodesRef.get(),
                        )
                        if (!lockedCandidates.isNullOrEmpty() && pausedRef.compareAndSet(false, true)) {
                            val elapsedMs = (SystemClock.elapsedRealtime() - startMs).coerceAtLeast(1L)
                            onCandidatesLocked(lockedCandidates, ScannerMode.OCR, elapsedMs)
                        }
                    }
                    .addOnCompleteListener {
                        imageProxy.close()
                    }
            }
        }
    }
}

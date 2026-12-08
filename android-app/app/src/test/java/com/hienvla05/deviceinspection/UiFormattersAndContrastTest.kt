package com.hienvla05.deviceinspection

import androidx.compose.ui.graphics.Color
import com.hienvla05.deviceinspection.ui.common.DeviceUiFormatters
import com.hienvla05.deviceinspection.ui.theme.BackgroundDark
import com.hienvla05.deviceinspection.ui.theme.BackgroundLight
import com.hienvla05.deviceinspection.ui.theme.ErrorContainerDark
import com.hienvla05.deviceinspection.ui.theme.ErrorContainerLight
import com.hienvla05.deviceinspection.ui.theme.InfoContainerDark
import com.hienvla05.deviceinspection.ui.theme.InfoContainerLight
import com.hienvla05.deviceinspection.ui.theme.OnBackgroundDark
import com.hienvla05.deviceinspection.ui.theme.OnBackgroundLight
import com.hienvla05.deviceinspection.ui.theme.OnErrorContainerDark
import com.hienvla05.deviceinspection.ui.theme.OnErrorContainerLight
import com.hienvla05.deviceinspection.ui.theme.OnInfoContainerDark
import com.hienvla05.deviceinspection.ui.theme.OnInfoContainerLight
import com.hienvla05.deviceinspection.ui.theme.OnSuccessContainerDark
import com.hienvla05.deviceinspection.ui.theme.OnSuccessContainerLight
import com.hienvla05.deviceinspection.ui.theme.OnSurfaceDark
import com.hienvla05.deviceinspection.ui.theme.OnSurfaceLight
import com.hienvla05.deviceinspection.ui.theme.OnSurfaceVariantDark
import com.hienvla05.deviceinspection.ui.theme.OnSurfaceVariantLight
import com.hienvla05.deviceinspection.ui.theme.OnWarningContainerDark
import com.hienvla05.deviceinspection.ui.theme.OnWarningContainerLight
import com.hienvla05.deviceinspection.ui.theme.SuccessContainerDark
import com.hienvla05.deviceinspection.ui.theme.SuccessContainerLight
import com.hienvla05.deviceinspection.ui.theme.SurfaceDark
import com.hienvla05.deviceinspection.ui.theme.SurfaceLight
import com.hienvla05.deviceinspection.ui.theme.SurfaceVariantDark
import com.hienvla05.deviceinspection.ui.theme.SurfaceVariantLight
import com.hienvla05.deviceinspection.ui.theme.TealOnPrimaryContainerDark
import com.hienvla05.deviceinspection.ui.theme.TealOnPrimaryContainerLight
import com.hienvla05.deviceinspection.ui.theme.TealOnPrimaryDark
import com.hienvla05.deviceinspection.ui.theme.TealOnPrimaryLight
import com.hienvla05.deviceinspection.ui.theme.TealPrimaryContainerDark
import com.hienvla05.deviceinspection.ui.theme.TealPrimaryContainerLight
import com.hienvla05.deviceinspection.ui.theme.TealPrimaryDark
import com.hienvla05.deviceinspection.ui.theme.TealPrimaryLight
import com.hienvla05.deviceinspection.ui.theme.WarningContainerDark
import com.hienvla05.deviceinspection.ui.theme.WarningContainerLight
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow

class UiFormattersAndContrastTest {

    @Test
    fun test_formatRelativeTimeVi_minutes_hours_days_fullDateWithYear_and_longWaitThreshold() {
        val now = Instant.parse("2026-12-08T10:00:00Z")

        val justNow = DeviceUiFormatters.formatRelativeTimeVi("2026-12-08T09:59:35Z", now)
        assertEquals("Vừa xong", justNow.label)
        assertFalse(justNow.isLongWait)

        val mins25 = DeviceUiFormatters.formatRelativeTimeVi("2026-12-08T09:35:00Z", now)
        assertEquals("25 phút trước", mins25.label)
        assertFalse(mins25.isLongWait)

        val hours5 = DeviceUiFormatters.formatRelativeTimeVi("2026-12-08T05:00:00Z", now)
        assertEquals("5 giờ trước", hours5.label)
        assertFalse(hours5.isLongWait)

        val hours26 = DeviceUiFormatters.formatRelativeTimeVi("2026-12-07T08:00:00Z", now)
        assertEquals("1 ngày trước", hours26.label)
        assertTrue(hours26.isLongWait)

        val days5 = DeviceUiFormatters.formatRelativeTimeVi("2026-12-03T10:00:00Z", now)
        assertEquals("5 ngày trước", days5.label)
        assertTrue(days5.isLongWait)

        val over30Days = DeviceUiFormatters.formatRelativeTimeVi("2026-10-15T10:00:00Z", now)
        assertTrue(
            "Expected 4-digit year in date '${over30Days.label}'",
            over30Days.label.endsWith("/2026"),
        )
        assertTrue(over30Days.isLongWait)
    }

    @Test
    fun test_localizeColorName_translatesCommercialEnglishAndPreservesVietnamese() {
        assertEquals("Tím đậm", DeviceUiFormatters.localizeColorName("Deep Purple"))
        assertEquals("Titan tự nhiên", DeviceUiFormatters.localizeColorName("  natural titanium "))
        assertEquals("Đen", DeviceUiFormatters.localizeColorName("Phantom Black"))
        assertEquals("Xanh rêu chính hãng", DeviceUiFormatters.localizeColorName("Xanh rêu chính hãng"))
        assertEquals("", DeviceUiFormatters.localizeColorName(null))
    }

    @Test
    fun test_gradeCapExplanationVi_explainsBr03GradeBAndGradeCCaps() {
        assertEquals(
            "Tối đa Hạng B do đã thay linh kiện (Hạng A cần nguyên bản)",
            DeviceUiFormatters.gradeCapExplanationVi(score = 97, grade = "B", hasReplacements = true),
        )
        assertEquals(
            "Tối đa Hạng C do đã thay cụm linh kiện chính",
            DeviceUiFormatters.gradeCapExplanationVi(score = 92, grade = "C", hasReplacements = true),
        )
        assertNull(DeviceUiFormatters.gradeCapExplanationVi(score = 96, grade = "A", hasReplacements = false))
        assertNull(DeviceUiFormatters.gradeCapExplanationVi(score = 88, grade = "B", hasReplacements = true))
        assertNull(DeviceUiFormatters.gradeCapExplanationVi(score = 97, grade = "B", hasReplacements = false))
    }

    @Test
    fun test_wcagAaContrastRatios_lightAndDarkSemanticAndSurfacePairs() {
        val pairs = listOf(
            // Light theme text & surface pairs
            Triple("Light OnSurface/Surface", OnSurfaceLight, SurfaceLight),
            Triple("Light OnBackground/Background", OnBackgroundLight, BackgroundLight),
            Triple("Light OnSurfaceVariant/Surface", OnSurfaceVariantLight, SurfaceLight),
            Triple("Light OnSurfaceVariant/Background", OnSurfaceVariantLight, BackgroundLight),
            Triple("Light OnSurfaceVariant/SurfaceVariant", OnSurfaceVariantLight, SurfaceVariantLight),
            Triple("Light OnPrimary/Primary", TealOnPrimaryLight, TealPrimaryLight),
            Triple("Light OnPrimaryContainer/PrimaryContainer", TealOnPrimaryContainerLight, TealPrimaryContainerLight),
            Triple("Light Warning", OnWarningContainerLight, WarningContainerLight),
            Triple("Light Success", OnSuccessContainerLight, SuccessContainerLight),
            Triple("Light Info", OnInfoContainerLight, InfoContainerLight),
            Triple("Light Error", OnErrorContainerLight, ErrorContainerLight),
            // Dark theme text & surface pairs
            Triple("Dark OnSurface/Surface", OnSurfaceDark, SurfaceDark),
            Triple("Dark OnBackground/Background", OnBackgroundDark, BackgroundDark),
            Triple("Dark OnSurfaceVariant/Surface", OnSurfaceVariantDark, SurfaceDark),
            Triple("Dark OnSurfaceVariant/Background", OnSurfaceVariantDark, BackgroundDark),
            Triple("Dark OnSurfaceVariant/SurfaceVariant", OnSurfaceVariantDark, SurfaceVariantDark),
            Triple("Dark OnPrimary/Primary", TealOnPrimaryDark, TealPrimaryDark),
            Triple("Dark OnPrimaryContainer/PrimaryContainer", TealOnPrimaryContainerDark, TealPrimaryContainerDark),
            Triple("Dark Warning", OnWarningContainerDark, WarningContainerDark),
            Triple("Dark Success", OnSuccessContainerDark, SuccessContainerDark),
            Triple("Dark Info", OnInfoContainerDark, InfoContainerDark),
            Triple("Dark Error", OnErrorContainerDark, ErrorContainerDark),
        )

        for ((name, fg, bg) in pairs) {
            val ratio = wcagContrastRatio(fg, bg)
            assertTrue(
                "Pair '$name' contrast ratio $ratio is below WCAG AA 4.5:1",
                ratio >= 4.5,
            )
        }
    }

    private fun wcagContrastRatio(fg: Color, bg: Color): Double {
        val l1 = relativeLuminance(fg)
        val l2 = relativeLuminance(bg)
        val lighter = max(l1, l2)
        val darker = min(l1, l2)
        return (lighter + 0.05) / (darker + 0.05)
    }

    private fun relativeLuminance(color: Color): Double {
        fun channel(c: Float): Double {
            val v = c.toDouble()
            return if (v <= 0.03928) v / 12.92 else ((v + 0.055) / 1.055).pow(2.4)
        }
        return 0.2126 * channel(color.red) +
            0.7152 * channel(color.green) +
            0.0722 * channel(color.blue)
    }
}

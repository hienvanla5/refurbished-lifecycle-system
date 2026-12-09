package com.hienvla05.deviceinspection.ui.navigation

import android.net.Uri

object AppRoutes {
    const val LOGIN = "auth/login"
    const val TECHNICIAN_HOME = "tech/home"
    const val IMEI_SCANNER = "tech/scanner"
    const val INSPECTION_SESSION = "tech/inspection/{deviceId}?lockedNow={lockedNow}"
    const val INSPECTION_CHECKLIST = "tech/inspection/{deviceId}/checklist"
    const val AI_ASSISTANT = "tech/inspection/{deviceId}/ai?focusCriteriaId={focusCriteriaId}"
    const val REFURBISH_DETAIL = "tech/refurbish/{deviceId}"
    const val WARRANTY_DETAIL = "tech/warranty/{ticketId}"

    const val ARG_DEVICE_ID = "deviceId"
    const val ARG_TICKET_ID = "ticketId"
    const val ARG_LOCKED_NOW = "lockedNow"
    const val ARG_FOCUS_CRITERIA_ID = "focusCriteriaId"

    fun inspectionSession(deviceId: String, lockedNow: Boolean = false): String {
        val encodedId = Uri.encode(deviceId)
        return "tech/inspection/$encodedId?lockedNow=$lockedNow"
    }

    fun inspectionChecklist(deviceId: String): String {
        val encodedId = Uri.encode(deviceId)
        return "tech/inspection/$encodedId/checklist"
    }

    fun aiAssistant(deviceId: String, focusCriteriaId: String? = null): String {
        val encodedId = Uri.encode(deviceId)
        val encodedFocus = Uri.encode(focusCriteriaId?.trim().orEmpty())
        return "tech/inspection/$encodedId/ai?focusCriteriaId=$encodedFocus"
    }

    fun refurbishDetail(deviceId: String): String {
        val encodedId = Uri.encode(deviceId)
        return "tech/refurbish/$encodedId"
    }

    fun warrantyDetail(ticketId: String): String {
        val encodedId = Uri.encode(ticketId)
        return "tech/warranty/$encodedId"
    }
}

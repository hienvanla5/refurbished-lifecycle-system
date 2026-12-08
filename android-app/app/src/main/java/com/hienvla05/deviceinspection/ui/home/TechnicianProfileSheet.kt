package com.hienvla05.deviceinspection.ui.home

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.Logout
import androidx.compose.material.icons.outlined.CheckCircleOutline
import androidx.compose.material.icons.outlined.CloudOff
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.hienvla05.deviceinspection.data.remote.dto.AuthenticatedUserDto
import com.hienvla05.deviceinspection.ui.common.KeyValueMetaRow
import com.hienvla05.deviceinspection.ui.common.SemanticStatusPill
import com.hienvla05.deviceinspection.ui.common.SemanticTone
import java.util.Locale

internal fun buildAvatarInitials(user: AuthenticatedUserDto?): String {
    val source = user?.fullName?.trim()?.takeIf { it.isNotEmpty() }
        ?: user?.username?.trim()?.takeIf { it.isNotEmpty() }
        ?: "KT"
    val parts = source.split(Regex("\\s+")).filter { it.isNotBlank() }
    val raw = when {
        parts.size >= 2 -> "${parts.first().first()}${parts.last().first()}"
        source.length >= 2 -> source.take(2)
        else -> source
    }
    return raw.uppercase(Locale.forLanguageTag("vi-VN"))
}

internal fun formatTechnicianRoleVi(role: String?): String = when (role) {
    "TECHNICIAN" -> "Kỹ thuật viên"
    "ADMIN" -> "Quản trị viên"
    "SALESPERSON" -> "Nhân viên kinh doanh"
    else -> "Kỹ thuật viên"
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TechnicianProfileSheet(
    user: AuthenticatedUserDto?,
    isOfflineSession: Boolean,
    showLogoutConfirmDialog: Boolean,
    onDismissSheet: () -> Unit,
    onRequestLogout: () -> Unit,
    onDismissLogoutConfirm: () -> Unit,
    onConfirmLogout: () -> Unit,
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val displayName = user?.fullName?.trim()?.takeIf { it.isNotEmpty() }
        ?: user?.username?.trim()?.takeIf { it.isNotEmpty() }
        ?: "Kỹ thuật viên"
    val usernameText = user?.username?.trim()?.takeIf { it.isNotEmpty() }?.let { "@$it" } ?: "—"
    val roleLabel = formatTechnicianRoleVi(user?.role)

    ModalBottomSheet(
        onDismissRequest = onDismissSheet,
        sheetState = sheetState,
        containerColor = MaterialTheme.colorScheme.surface,
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .navigationBarsPadding()
                .padding(horizontal = 20.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(14.dp),
            ) {
                Box(
                    modifier = Modifier
                        .size(52.dp)
                        .clip(CircleShape)
                        .background(MaterialTheme.colorScheme.primaryContainer),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(
                        text = buildAvatarInitials(user),
                        style = MaterialTheme.typography.titleMedium.copy(fontWeight = FontWeight.Bold),
                        color = MaterialTheme.colorScheme.onPrimaryContainer,
                    )
                }
                Column(
                    modifier = Modifier.weight(1f),
                    verticalArrangement = Arrangement.spacedBy(4.dp),
                ) {
                    Text(
                        text = displayName,
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                    SemanticStatusPill(
                        text = if (isOfflineSession) "Đang ngoại tuyến" else "Đang trực tuyến",
                        tone = if (isOfflineSession) SemanticTone.WARNING else SemanticTone.SUCCESS,
                        icon = if (isOfflineSession) {
                            Icons.Outlined.CloudOff
                        } else {
                            Icons.Outlined.CheckCircleOutline
                        },
                    )
                }
            }

            Surface(
                color = MaterialTheme.colorScheme.surfaceContainerLow,
                shape = RoundedCornerShape(14.dp),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Column(
                    modifier = Modifier.padding(14.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    KeyValueMetaRow(
                        label = "Tài khoản",
                        value = usernameText,
                        isMono = true,
                    )
                    if (!displayName.contains(roleLabel, ignoreCase = true)) {
                        KeyValueMetaRow(
                            label = "Vai trò",
                            value = roleLabel,
                        )
                    }
                    KeyValueMetaRow(
                        label = "Ứng dụng",
                        value = "RefurbCheck",
                    )
                }
            }

            HorizontalDivider()

            OutlinedButton(
                onClick = onRequestLogout,
                shape = RoundedCornerShape(12.dp),
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.error),
                colors = ButtonDefaults.outlinedButtonColors(
                    contentColor = MaterialTheme.colorScheme.error,
                ),
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(min = 48.dp),
            ) {
                Icon(
                    imageVector = Icons.AutoMirrored.Outlined.Logout,
                    contentDescription = null,
                    modifier = Modifier.size(18.dp),
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text("Đăng xuất khỏi thiết bị")
            }

            Spacer(modifier = Modifier.height(8.dp))
        }
    }

    if (showLogoutConfirmDialog) {
        AlertDialog(
            onDismissRequest = onDismissLogoutConfirm,
            title = { Text("Đăng xuất khỏi tài khoản?") },
            text = {
                Text(
                    "Bạn cần đăng nhập lại để tiếp tục nhận máy và đồng bộ. Các phiếu nháp ngoại tuyến đang lưu trên thiết bị vẫn được giữ an toàn.",
                )
            },
            confirmButton = {
                Button(
                    onClick = onConfirmLogout,
                    colors = ButtonDefaults.buttonColors(
                        containerColor = MaterialTheme.colorScheme.error,
                        contentColor = MaterialTheme.colorScheme.onError,
                    ),
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Text("Đăng xuất")
                }
            },
            dismissButton = {
                TextButton(
                    onClick = onDismissLogoutConfirm,
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Text("Hủy")
                }
            },
        )
    }
}

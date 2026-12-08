package com.hienvla05.deviceinspection.ui.home

import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.Logout
import androidx.compose.material.icons.automirrored.outlined.ViewList
import androidx.compose.material.icons.outlined.Build
import androidx.compose.material.icons.outlined.Handyman
import androidx.compose.material.icons.outlined.QrCodeScanner
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationRail
import androidx.compose.material3.NavigationRailItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.hienvla05.deviceinspection.data.remote.dto.DeviceListItemDto
import com.hienvla05.deviceinspection.data.remote.dto.WarrantyTicketItemDto
import com.hienvla05.deviceinspection.ui.auth.AuthUiState
import com.hienvla05.deviceinspection.ui.queue.InspectionQueueContent
import com.hienvla05.deviceinspection.ui.queue.InspectionQueueUiState
import com.hienvla05.deviceinspection.ui.queue.QueueSegment
import com.hienvla05.deviceinspection.ui.refurbish.RefurbishTabContent
import com.hienvla05.deviceinspection.ui.refurbish.RefurbishUiState
import com.hienvla05.deviceinspection.ui.warranty.WarrantyFilterTab
import com.hienvla05.deviceinspection.ui.warranty.WarrantyTabContent
import com.hienvla05.deviceinspection.ui.warranty.WarrantyUiState

private val TECH_TAB_LABELS = listOf(
    "Hàng đợi",
    "Thay linh kiện",
    "Bảo hành",
)

private fun formatRoleLabel(role: String?): String = when (role) {
    "TECHNICIAN" -> "Kỹ thuật viên"
    "ADMIN" -> "Quản trị viên"
    "SALESPERSON" -> "Nhân viên kinh doanh"
    else -> "Kỹ thuật viên"
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TechnicianHomeScreen(
    uiState: AuthUiState,
    queueUiState: InspectionQueueUiState = InspectionQueueUiState(),
    refurbishUiState: RefurbishUiState = RefurbishUiState(),
    warrantyUiState: WarrantyUiState = WarrantyUiState(),
    onRefreshHealth: () -> Unit,
    onLogout: () -> Unit,
    onSnackbarShown: () -> Unit,
    onTabSelected: (Int) -> Unit = {},
    // Hàng đợi kiểm định & Nháp ngoại tuyến (AND-007..013)
    onSelectQueueSegment: (QueueSegment) -> Unit = {},
    onQueueSearchChange: (String) -> Unit = {},
    onQueueSubmitSearch: () -> Unit = {},
    onQueueClearSearch: () -> Unit = {},
    onQueueRefresh: () -> Unit = {},
    onQueueLoadMore: () -> Unit = {},
    onStartInspection: (DeviceListItemDto) -> Unit = {},
    onOpenInspectingDevice: (DeviceListItemDto) -> Unit = {},
    onOpenOfflineDraft: (String) -> Unit = {},
    onSyncPendingDrafts: () -> Unit = {},
    onOpenScanner: () -> Unit = {},
    onQueueSnackbarShown: () -> Unit = {},
    // Thay thế linh kiện REFURBISHING (AND-014)
    onRefurbishSearchChange: (String) -> Unit = {},
    onRefurbishSubmitSearch: () -> Unit = {},
    onRefurbishClearSearch: () -> Unit = {},
    onRefurbishRefresh: () -> Unit = {},
    onRefurbishLoadMore: () -> Unit = {},
    onOpenRefurbishDevice: (DeviceListItemDto) -> Unit = {},
    onDismissRefurbishSheet: () -> Unit = {},
    onRetryRefurbishDetail: () -> Unit = {},
    onToggleRefurbishReplacement: (String) -> Unit = {},
    onRefurbishNoteChange: (String) -> Unit = {},
    onRequestConfirmRefurbish: () -> Unit = {},
    onDismissRefurbishConfirmDialog: () -> Unit = {},
    onConfirmRefurbishComplete: () -> Unit = {},
    onRefurbishSnackbarShown: () -> Unit = {},
    // Phiếu bảo hành điện tử (AND-017)
    onSelectWarrantyFilter: (WarrantyFilterTab) -> Unit = {},
    onWarrantySearchChange: (String) -> Unit = {},
    onWarrantySubmitSearch: () -> Unit = {},
    onWarrantyClearSearch: () -> Unit = {},
    onWarrantyRefresh: () -> Unit = {},
    onWarrantyLoadMore: () -> Unit = {},
    onOpenWarrantyTicket: (WarrantyTicketItemDto) -> Unit = {},
    onDismissWarrantySheet: () -> Unit = {},
    onSelectWarrantyTargetStatus: (String) -> Unit = {},
    onWarrantyResolutionNoteChange: (String) -> Unit = {},
    onRequestSubmitWarrantyStatus: () -> Unit = {},
    onDismissWarrantyCloseDialog: () -> Unit = {},
    onConfirmCloseWarrantyTicket: () -> Unit = {},
    onWarrantySnackbarShown: () -> Unit = {},
) {
    val snackbarHostState = remember { SnackbarHostState() }
    var selectedTab by rememberSaveable { mutableIntStateOf(0) }
    val user = uiState.authenticatedUser
    val displayName = user?.fullName?.takeIf { it.isNotBlank() }
        ?: user?.username?.takeIf { it.isNotBlank() }
        ?: "Kỹ thuật viên"
    val roleSummary = if (!user?.username.isNullOrBlank()) {
        "${formatRoleLabel(user?.role)} · @${user?.username}"
    } else {
        formatRoleLabel(user?.role)
    }

    LaunchedEffect(selectedTab) {
        onTabSelected(selectedTab)
    }

    LaunchedEffect(uiState.snackbarMessage) {
        val msg = uiState.snackbarMessage
        if (!msg.isNullOrBlank()) {
            snackbarHostState.showSnackbar(msg)
            onSnackbarShown()
        }
    }

    LaunchedEffect(queueUiState.snackbarMessage) {
        val msg = queueUiState.snackbarMessage
        if (!msg.isNullOrBlank()) {
            snackbarHostState.showSnackbar(msg)
            onQueueSnackbarShown()
        }
    }

    LaunchedEffect(refurbishUiState.snackbarMessage) {
        val msg = refurbishUiState.snackbarMessage
        if (!msg.isNullOrBlank()) {
            snackbarHostState.showSnackbar(msg)
            onRefurbishSnackbarShown()
        }
    }

    LaunchedEffect(warrantyUiState.snackbarMessage) {
        val msg = warrantyUiState.snackbarMessage
        if (!msg.isNullOrBlank()) {
            snackbarHostState.showSnackbar(msg)
            onWarrantySnackbarShown()
        }
    }

    BoxWithConstraints(modifier = Modifier.fillMaxSize()) {
        val useNavigationRail = maxWidth >= 600.dp

        Scaffold(
            snackbarHost = { SnackbarHost(hostState = snackbarHostState) },
            containerColor = MaterialTheme.colorScheme.background,
            topBar = {
                TopAppBar(
                    colors = TopAppBarDefaults.topAppBarColors(
                        containerColor = MaterialTheme.colorScheme.surface,
                    ),
                    title = {
                        Column {
                            Text(
                                text = displayName,
                                style = MaterialTheme.typography.titleMedium,
                                color = MaterialTheme.colorScheme.onSurface,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                            )
                            Text(
                                text = roleSummary,
                                style = MaterialTheme.typography.labelMedium,
                                color = MaterialTheme.colorScheme.primary,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                            )
                        }
                    },
                    actions = {
                        IconButton(
                            onClick = {
                                onRefreshHealth()
                                when (selectedTab) {
                                    0 -> onQueueRefresh()
                                    1 -> onRefurbishRefresh()
                                    else -> onWarrantyRefresh()
                                }
                            },
                            modifier = Modifier.size(48.dp),
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.Refresh,
                                contentDescription = when (selectedTab) {
                                    0 -> "Làm mới hàng đợi"
                                    1 -> "Làm mới danh sách thay linh kiện"
                                    else -> "Làm mới phiếu bảo hành"
                                },
                            )
                        }
                        IconButton(
                            onClick = onLogout,
                            modifier = Modifier.size(48.dp),
                        ) {
                            Icon(
                                imageVector = Icons.AutoMirrored.Outlined.Logout,
                                contentDescription = "Đăng xuất",
                            )
                        }
                    },
                )
            },
            bottomBar = {
                if (!useNavigationRail) {
                    NavigationBar {
                        TECH_TAB_LABELS.forEachIndexed { index, label ->
                            val badgeCount = tabBadgeCount(
                                index = index,
                                queueUiState = queueUiState,
                                refurbishUiState = refurbishUiState,
                                warrantyUiState = warrantyUiState,
                            )
                            NavigationBarItem(
                                selected = selectedTab == index,
                                onClick = { selectedTab = index },
                                icon = { TabIconWithBadge(index = index, badgeCount = badgeCount) },
                                label = {
                                    Text(
                                        text = label,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis,
                                    )
                                },
                            )
                        }
                    }
                }
            },
            floatingActionButton = {
                if (selectedTab == 0) {
                    FloatingActionButton(
                        onClick = onOpenScanner,
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.QrCodeScanner,
                            contentDescription = "Quét IMEI",
                        )
                    }
                }
            },
        ) { innerPadding ->
            Row(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(innerPadding)
                    .consumeWindowInsets(innerPadding),
            ) {
                if (useNavigationRail) {
                    NavigationRail(modifier = Modifier.fillMaxHeight()) {
                        TECH_TAB_LABELS.forEachIndexed { index, label ->
                            val badgeCount = tabBadgeCount(
                                index = index,
                                queueUiState = queueUiState,
                                refurbishUiState = refurbishUiState,
                                warrantyUiState = warrantyUiState,
                            )
                            NavigationRailItem(
                                selected = selectedTab == index,
                                onClick = { selectedTab = index },
                                icon = { TabIconWithBadge(index = index, badgeCount = badgeCount) },
                                label = {
                                    Text(
                                        text = label,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis,
                                    )
                                },
                            )
                        }
                    }
                }

                when (selectedTab) {
                    0 -> InspectionQueueContent(
                        uiState = queueUiState,
                        isOfflineSession = uiState.isOfflineSession,
                        onSegmentSelect = onSelectQueueSegment,
                        onSearchQueryChange = onQueueSearchChange,
                        onSubmitSearch = onQueueSubmitSearch,
                        onClearSearch = onQueueClearSearch,
                        onRefresh = onQueueRefresh,
                        onLoadMore = onQueueLoadMore,
                        onOpenScanner = onOpenScanner,
                        onStartInspection = onStartInspection,
                        onOpenInspectingDevice = onOpenInspectingDevice,
                        onOpenOfflineDraft = onOpenOfflineDraft,
                        onSyncPendingDrafts = onSyncPendingDrafts,
                        modifier = Modifier
                            .weight(1f)
                            .fillMaxHeight(),
                    )
                    1 -> RefurbishTabContent(
                        uiState = refurbishUiState,
                        onSearchQueryChange = onRefurbishSearchChange,
                        onSubmitSearch = onRefurbishSubmitSearch,
                        onClearSearch = onRefurbishClearSearch,
                        onRefresh = onRefurbishRefresh,
                        onLoadMore = onRefurbishLoadMore,
                        onOpenDevice = onOpenRefurbishDevice,
                        onDismissSheet = onDismissRefurbishSheet,
                        onRetryDetail = onRetryRefurbishDetail,
                        onToggleReplacement = onToggleRefurbishReplacement,
                        onCompletionNoteChange = onRefurbishNoteChange,
                        onRequestConfirmComplete = onRequestConfirmRefurbish,
                        onDismissConfirmDialog = onDismissRefurbishConfirmDialog,
                        onConfirmComplete = onConfirmRefurbishComplete,
                        modifier = Modifier
                            .weight(1f)
                            .fillMaxHeight(),
                    )
                    else -> WarrantyTabContent(
                        uiState = warrantyUiState,
                        currentUserId = user?.userId,
                        onSelectFilter = onSelectWarrantyFilter,
                        onSearchQueryChange = onWarrantySearchChange,
                        onSubmitSearch = onWarrantySubmitSearch,
                        onClearSearch = onWarrantyClearSearch,
                        onRefresh = onWarrantyRefresh,
                        onLoadMore = onWarrantyLoadMore,
                        onOpenTicket = onOpenWarrantyTicket,
                        onDismissSheet = onDismissWarrantySheet,
                        onSelectTargetStatus = onSelectWarrantyTargetStatus,
                        onResolutionNoteChange = onWarrantyResolutionNoteChange,
                        onRequestSubmitStatus = onRequestSubmitWarrantyStatus,
                        onDismissCloseDialog = onDismissWarrantyCloseDialog,
                        onConfirmCloseTicket = onConfirmCloseWarrantyTicket,
                        modifier = Modifier
                            .weight(1f)
                            .fillMaxHeight(),
                    )
                }
            }
        }
    }
}

private fun tabBadgeCount(
    index: Int,
    queueUiState: InspectionQueueUiState,
    refurbishUiState: RefurbishUiState,
    warrantyUiState: WarrantyUiState,
): Int = when (index) {
    0 -> queueUiState.pendingSyncDraftCount
    1 -> refurbishUiState.totalCount
    else -> warrantyUiState.openCount
}

@Composable
private fun TabIconWithBadge(index: Int, badgeCount: Int) {
    val icon = when (index) {
        0 -> Icons.AutoMirrored.Outlined.ViewList
        1 -> Icons.Outlined.Build
        else -> Icons.Outlined.Handyman
    }
    if (badgeCount > 0) {
        BadgedBox(
            badge = {
                Badge {
                    Text(if (badgeCount > 99) "99+" else badgeCount.toString())
                }
            },
        ) {
            Icon(imageVector = icon, contentDescription = null)
        }
    } else {
        Icon(imageVector = icon, contentDescription = null)
    }
}

package com.hienvla05.deviceinspection.ui.home

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.FactCheck
import androidx.compose.material.icons.automirrored.outlined.FactCheck
import androidx.compose.material.icons.filled.Build
import androidx.compose.material.icons.filled.VerifiedUser
import androidx.compose.material.icons.outlined.Build
import androidx.compose.material.icons.outlined.QrCodeScanner
import androidx.compose.material.icons.outlined.VerifiedUser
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
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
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

private val TECH_TOP_BAR_TITLES = listOf(
    "Hàng đợi kiểm định",
    "Thay linh kiện",
    "Bảo hành",
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TechnicianHomeScreen(
    uiState: AuthUiState,
    queueUiState: InspectionQueueUiState = InspectionQueueUiState(),
    refurbishUiState: RefurbishUiState = RefurbishUiState(),
    warrantyUiState: WarrantyUiState = WarrantyUiState(),
    onRefreshHealth: () -> Unit = {},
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
    var showProfileSheet by rememberSaveable { mutableStateOf(false) }
    var showLogoutConfirmDialog by rememberSaveable { mutableStateOf(false) }
    var localNotice by remember { mutableStateOf<String?>(null) }
    val user = uiState.authenticatedUser

    LaunchedEffect(selectedTab) {
        onTabSelected(selectedTab)
    }

    LaunchedEffect(localNotice) {
        val msg = localNotice
        if (!msg.isNullOrBlank()) {
            snackbarHostState.showSnackbar(msg)
            localNotice = null
        }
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
                        Text(
                            text = TECH_TOP_BAR_TITLES.getOrElse(selectedTab) { "Hàng đợi kiểm định" },
                            style = MaterialTheme.typography.titleLarge,
                            color = MaterialTheme.colorScheme.onSurface,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    },
                    actions = {
                        IconButton(
                            onClick = {
                                onRefreshHealth()
                                showProfileSheet = true
                            },
                            modifier = Modifier
                                .padding(end = 4.dp)
                                .size(48.dp)
                                .semantics { contentDescription = "Hồ sơ tài khoản" },
                        ) {
                            Box(
                                modifier = Modifier
                                    .size(36.dp)
                                    .clip(CircleShape)
                                    .background(MaterialTheme.colorScheme.primaryContainer),
                                contentAlignment = Alignment.Center,
                            ) {
                                Text(
                                    text = buildAvatarInitials(user),
                                    style = MaterialTheme.typography.labelLarge.copy(
                                        fontWeight = FontWeight.Bold,
                                    ),
                                    color = MaterialTheme.colorScheme.onPrimaryContainer,
                                    maxLines = 1,
                                )
                            }
                        }
                    },
                )
            },
            bottomBar = {
                if (!useNavigationRail) {
                    NavigationBar {
                        TECH_TAB_LABELS.forEachIndexed { index, label ->
                            val isSelected = selectedTab == index
                            val badgeCount = tabBadgeCount(
                                index = index,
                                queueUiState = queueUiState,
                                refurbishUiState = refurbishUiState,
                                warrantyUiState = warrantyUiState,
                            )
                            NavigationBarItem(
                                selected = isSelected,
                                onClick = { selectedTab = index },
                                icon = {
                                    TabIconWithBadge(
                                        index = index,
                                        selected = isSelected,
                                        badgeCount = badgeCount,
                                    )
                                },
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
                        containerColor = MaterialTheme.colorScheme.primary,
                        contentColor = MaterialTheme.colorScheme.onPrimary,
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
                            val isSelected = selectedTab == index
                            val badgeCount = tabBadgeCount(
                                index = index,
                                queueUiState = queueUiState,
                                refurbishUiState = refurbishUiState,
                                warrantyUiState = warrantyUiState,
                            )
                            NavigationRailItem(
                                selected = isSelected,
                                onClick = { selectedTab = index },
                                icon = {
                                    TabIconWithBadge(
                                        index = index,
                                        selected = isSelected,
                                        badgeCount = badgeCount,
                                    )
                                },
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
                        onCopiedNotice = { localNotice = it },
                        modifier = Modifier
                            .weight(1f)
                            .fillMaxHeight(),
                    )
                    1 -> RefurbishTabContent(
                        uiState = refurbishUiState,
                        isOfflineSession = uiState.isOfflineSession,
                        onSearchQueryChange = onRefurbishSearchChange,
                        onSubmitSearch = onRefurbishSubmitSearch,
                        onClearSearch = onRefurbishClearSearch,
                        onRefresh = onRefurbishRefresh,
                        onLoadMore = onRefurbishLoadMore,
                        onOpenDevice = onOpenRefurbishDevice,
                        onCopiedNotice = { localNotice = it },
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
                        isOfflineSession = uiState.isOfflineSession,
                        onSelectFilter = onSelectWarrantyFilter,
                        onSearchQueryChange = onWarrantySearchChange,
                        onSubmitSearch = onWarrantySubmitSearch,
                        onClearSearch = onWarrantyClearSearch,
                        onRefresh = onWarrantyRefresh,
                        onLoadMore = onWarrantyLoadMore,
                        onOpenTicket = onOpenWarrantyTicket,
                        onCopiedNotice = { localNotice = it },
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

    if (showProfileSheet) {
        TechnicianProfileSheet(
            user = user,
            isOfflineSession = uiState.isOfflineSession,
            showLogoutConfirmDialog = showLogoutConfirmDialog,
            onDismissSheet = {
                showLogoutConfirmDialog = false
                showProfileSheet = false
            },
            onRequestLogout = { showLogoutConfirmDialog = true },
            onDismissLogoutConfirm = { showLogoutConfirmDialog = false },
            onConfirmLogout = {
                showLogoutConfirmDialog = false
                showProfileSheet = false
                onLogout()
            },
        )
    }
}

private fun tabBadgeCount(
    index: Int,
    queueUiState: InspectionQueueUiState,
    refurbishUiState: RefurbishUiState,
    warrantyUiState: WarrantyUiState,
): Int = when (index) {
    0 -> queueUiState.pendingSyncDraftCount
    1 -> refurbishUiState.actionableCount
    else -> warrantyUiState.openCount
}

@Composable
private fun TabIconWithBadge(
    index: Int,
    selected: Boolean,
    badgeCount: Int,
) {
    val icon = when (index) {
        0 -> if (selected) Icons.AutoMirrored.Filled.FactCheck else Icons.AutoMirrored.Outlined.FactCheck
        1 -> if (selected) Icons.Filled.Build else Icons.Outlined.Build
        else -> if (selected) Icons.Filled.VerifiedUser else Icons.Outlined.VerifiedUser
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

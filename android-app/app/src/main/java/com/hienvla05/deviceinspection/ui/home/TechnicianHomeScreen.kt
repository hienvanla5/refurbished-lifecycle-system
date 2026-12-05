package com.hienvla05.deviceinspection.ui.home

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.Logout
import androidx.compose.material.icons.automirrored.outlined.ViewList
import androidx.compose.material.icons.outlined.Build
import androidx.compose.material.icons.outlined.CheckCircleOutline
import androidx.compose.material.icons.outlined.CloudOff
import androidx.compose.material.icons.outlined.Handyman
import androidx.compose.material.icons.outlined.QrCodeScanner
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material.icons.outlined.Sync
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationRail
import androidx.compose.material3.NavigationRailItem
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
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
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.hienvla05.deviceinspection.data.remote.dto.DeviceListItemDto
import com.hienvla05.deviceinspection.ui.auth.AuthUiState
import com.hienvla05.deviceinspection.ui.queue.InspectionQueueContent
import com.hienvla05.deviceinspection.ui.queue.InspectionQueueUiState
import com.hienvla05.deviceinspection.ui.queue.QueueSegment

private data class TechTab(
    val navLabel: String,
    val title: String,
    val description: String,
    val emptyHint: String,
)

private val TECH_TABS = listOf(
    TechTab(
        navLabel = "Hàng đợi",
        title = "Hàng đợi kiểm định",
        description = "Nhận thiết bị đang chờ kiểm tra, quét IMEI bằng máy ảnh và chấm 25 hạng mục phần cứng.",
        emptyHint = "Quét mã IMEI trên máy hoặc chọn thiết bị trong hàng đợi để bắt đầu kiểm định.",
    ),
    TechTab(
        navLabel = "Thay linh kiện",
        title = "Thay thế linh kiện",
        description = "Theo dõi thiết bị đã duyệt xuất linh kiện từ kho và xác nhận hoàn tất lắp đặt.",
        emptyHint = "Danh sách máy cần lắp đặt linh kiện sau khi được duyệt xuất kho sẽ hiển thị tại đây.",
    ),
    TechTab(
        navLabel = "Bảo hành",
        title = "Xử lý bảo hành",
        description = "Nhận phiếu bảo hành điện tử, cập nhật tiến độ sửa chữa và hoàn tất trả máy cho khách.",
        emptyHint = "Các phiếu bảo hành được giao hoặc chờ nhận xử lý sẽ hiển thị tại đây.",
    ),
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
    onRefreshHealth: () -> Unit,
    onLogout: () -> Unit,
    onSnackbarShown: () -> Unit,
    onSelectQueueSegment: (QueueSegment) -> Unit = {},
    onQueueSearchChange: (String) -> Unit = {},
    onQueueSubmitSearch: () -> Unit = {},
    onQueueClearSearch: () -> Unit = {},
    onQueueRefresh: () -> Unit = {},
    onQueueLoadMore: () -> Unit = {},
    onStartInspection: (DeviceListItemDto) -> Unit = {},
    onOpenInspectingDevice: (DeviceListItemDto) -> Unit = {},
    onOpenScanner: () -> Unit = {},
    onQueueSnackbarShown: () -> Unit = {},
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
                        if (selectedTab == 0) {
                            IconButton(
                                onClick = {
                                    onRefreshHealth()
                                    onQueueRefresh()
                                },
                                modifier = Modifier.size(48.dp),
                            ) {
                                Icon(
                                    imageVector = Icons.Outlined.Refresh,
                                    contentDescription = "Làm mới hàng đợi",
                                )
                            }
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
                        TECH_TABS.forEachIndexed { index, tab ->
                            NavigationBarItem(
                                selected = selectedTab == index,
                                onClick = { selectedTab = index },
                                icon = { TabIcon(index) },
                                label = {
                                    Text(
                                        text = tab.navLabel,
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
                        TECH_TABS.forEachIndexed { index, tab ->
                            NavigationRailItem(
                                selected = selectedTab == index,
                                onClick = { selectedTab = index },
                                icon = { TabIcon(index) },
                                label = {
                                    Text(
                                        text = tab.navLabel,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis,
                                    )
                                },
                            )
                        }
                    }
                }

                if (selectedTab == 0) {
                    InspectionQueueContent(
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
                        modifier = Modifier
                            .weight(1f)
                            .fillMaxHeight(),
                    )
                } else {
                    SecondaryTabWorkspace(
                        activeTab = TECH_TABS[selectedTab],
                        uiState = uiState,
                        onRefreshHealth = onRefreshHealth,
                        modifier = Modifier
                            .weight(1f)
                            .fillMaxHeight(),
                    )
                }
            }
        }
    }
}

@Composable
private fun SecondaryTabWorkspace(
    activeTab: TechTab,
    uiState: AuthUiState,
    onRefreshHealth: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Surface(
            color = MaterialTheme.colorScheme.surface,
            shape = MaterialTheme.shapes.large,
            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                SessionStatusBadge(uiState = uiState)

                Text(
                    text = activeTab.title,
                    style = MaterialTheme.typography.titleLarge,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                Text(
                    text = activeTab.description,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Surface(
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    shape = MaterialTheme.shapes.small,
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Text(
                        text = activeTab.emptyHint,
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                    )
                }
            }
        }

        Surface(
            color = MaterialTheme.colorScheme.surface,
            shape = MaterialTheme.shapes.large,
            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
            modifier = Modifier.fillMaxWidth(),
        ) {
            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Text(
                    text = "Trạng thái kết nối",
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                val statusText = when {
                    uiState.isCheckingHealth -> "Đang kiểm tra kết nối máy chủ..."
                    uiState.healthStatus != null ->
                        "Kết nối ổn định · Sẵn sàng đồng bộ dữ liệu kiểm định."
                    uiState.isOfflineSession ->
                        "Đang làm việc ngoại tuyến · Dữ liệu sẽ tự đồng bộ khi có mạng."
                    else -> uiState.healthError ?: "Chưa kiểm tra kết nối máy chủ."
                }
                Text(
                    text = statusText,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                if (uiState.isDebugMode) {
                    Text(
                        text = "Máy chủ thử nghiệm: ${uiState.apiBaseUrl}",
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
                Spacer(modifier = Modifier.size(2.dp))
                OutlinedButton(
                    onClick = onRefreshHealth,
                    enabled = !uiState.isCheckingHealth,
                    modifier = Modifier.heightIn(min = 48.dp),
                ) {
                    Icon(
                        imageVector = Icons.Outlined.Refresh,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp),
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                    Text("Kiểm tra kết nối")
                }
            }
        }
    }
}

@Composable
private fun SessionStatusBadge(uiState: AuthUiState) {
    val (bgColor, fgColor, icon, label) = when {
        uiState.isCheckingHealth -> Quad(
            MaterialTheme.colorScheme.surfaceVariant,
            MaterialTheme.colorScheme.onSurfaceVariant,
            Icons.Outlined.Sync,
            "Đang kiểm tra kết nối",
        )
        uiState.isOfflineSession || uiState.healthError != null -> Quad(
            MaterialTheme.colorScheme.errorContainer,
            MaterialTheme.colorScheme.onErrorContainer,
            Icons.Outlined.CloudOff,
            if (uiState.isOfflineSession) "Chế độ ngoại tuyến" else "Mất kết nối máy chủ",
        )
        else -> Quad(
            MaterialTheme.colorScheme.primaryContainer,
            MaterialTheme.colorScheme.onPrimaryContainer,
            Icons.Outlined.CheckCircleOutline,
            "Đã sẵn sàng làm việc",
        )
    }

    Surface(
        color = bgColor,
        shape = MaterialTheme.shapes.small,
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Icon(
                imageVector = icon,
                contentDescription = null,
                tint = fgColor,
                modifier = Modifier.size(16.dp),
            )
            Text(
                text = label,
                style = MaterialTheme.typography.labelMedium,
                color = fgColor,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
    }
}

private data class Quad<A, B, C, D>(
    val first: A,
    val second: B,
    val third: C,
    val fourth: D,
)

@Composable
private fun TabIcon(index: Int) {
    val icon = when (index) {
        0 -> Icons.AutoMirrored.Outlined.ViewList
        1 -> Icons.Outlined.Build
        else -> Icons.Outlined.Handyman
    }
    Icon(imageVector = icon, contentDescription = null)
}

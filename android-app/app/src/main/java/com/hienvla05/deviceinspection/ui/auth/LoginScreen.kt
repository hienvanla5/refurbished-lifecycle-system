package com.hienvla05.deviceinspection.ui.auth

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.CheckCircleOutline
import androidx.compose.material.icons.outlined.Dns
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.ExpandLess
import androidx.compose.material.icons.outlined.ExpandMore
import androidx.compose.material.icons.outlined.Lock
import androidx.compose.material.icons.outlined.Person
import androidx.compose.material.icons.outlined.Visibility
import androidx.compose.material.icons.outlined.VisibilityOff
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusDirection
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import com.hienvla05.deviceinspection.R
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.hienvla05.deviceinspection.data.local.DataStoreTokenStorage

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun LoginScreen(
    uiState: AuthUiState,
    onUsernameChange: (String) -> Unit,
    onPasswordChange: (String) -> Unit,
    onSaveApiBaseUrl: (String) -> Unit,
    onTestConnection: (String) -> Unit,
    onSubmitLogin: (String) -> Unit,
    onSnackbarShown: () -> Unit,
    onAutoDiscoverServer: () -> Unit = {},
) {
    val snackbarHostState = remember { SnackbarHostState() }
    val focusManager = LocalFocusManager.current

    var passwordVisible by rememberSaveable { mutableStateOf(false) }
    var serverPanelExpanded by rememberSaveable { mutableStateOf(false) }
    var editableBaseUrl by rememberSaveable(uiState.apiBaseUrl) {
        mutableStateOf(uiState.apiBaseUrl)
    }

    LaunchedEffect(uiState.snackbarMessage) {
        val msg = uiState.snackbarMessage
        if (!msg.isNullOrBlank()) {
            snackbarHostState.showSnackbar(msg)
            onSnackbarShown()
        }
    }

    LaunchedEffect(uiState.isNetworkError, uiState.isDebugMode) {
        if (uiState.isDebugMode && uiState.isNetworkError) {
            serverPanelExpanded = true
        }
    }

    Scaffold(
        snackbarHost = { SnackbarHost(hostState = snackbarHostState) },
        containerColor = MaterialTheme.colorScheme.background,
    ) { innerPadding ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .consumeWindowInsets(innerPadding)
                .imePadding(),
            contentAlignment = Alignment.Center,
        ) {
            Column(
                modifier = Modifier
                    .widthIn(max = 480.dp)
                    .fillMaxWidth()
                    .verticalScroll(rememberScrollState())
                    .padding(horizontal = 20.dp, vertical = 24.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Surface(
                        color = Color(0xFF0F172A),
                        shape = MaterialTheme.shapes.medium,
                        border = BorderStroke(1.dp, Color(0x3D5EEAD4)),
                        modifier = Modifier.size(48.dp),
                    ) {
                        Box(contentAlignment = Alignment.Center) {
                            Image(
                                painter = painterResource(id = R.drawable.ic_brand_refurbcheck_dark),
                                contentDescription = null,
                                modifier = Modifier.size(30.dp),
                            )
                        }
                    }
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = "RefurbCheck",
                            style = MaterialTheme.typography.headlineMedium,
                            color = MaterialTheme.colorScheme.onBackground,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                        Text(
                            text = "Ứng dụng kiểm định kỹ thuật thiết bị",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }

                Surface(
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    shape = MaterialTheme.shapes.medium,
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Column(
                        modifier = Modifier.padding(14.dp),
                        verticalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        Text(
                            text = "Dành riêng cho Kỹ thuật viên",
                            style = MaterialTheme.typography.labelLarge,
                            color = MaterialTheme.colorScheme.onSurface,
                        )
                        Text(
                            text = "Quản trị viên và Nhân viên kinh doanh vui lòng đăng nhập trên trang quản trị.",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }

                if (!uiState.errorMessage.isNullOrBlank()) {
                    Card(
                        colors = CardDefaults.cardColors(
                            containerColor = MaterialTheme.colorScheme.errorContainer,
                        ),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Row(
                            modifier = Modifier.padding(14.dp),
                            horizontalArrangement = Arrangement.spacedBy(10.dp),
                            verticalAlignment = Alignment.Top,
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.ErrorOutline,
                                contentDescription = "Lỗi đăng nhập",
                                tint = MaterialTheme.colorScheme.onErrorContainer,
                            )
                            Text(
                                text = uiState.errorMessage,
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onErrorContainer,
                                modifier = Modifier.weight(1f),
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
                        modifier = Modifier.padding(20.dp),
                        verticalArrangement = Arrangement.spacedBy(14.dp),
                    ) {
                        Text(
                            text = "Đăng nhập",
                            style = MaterialTheme.typography.titleLarge,
                            color = MaterialTheme.colorScheme.onSurface,
                        )

                        OutlinedTextField(
                            value = uiState.username,
                            onValueChange = onUsernameChange,
                            label = { Text("Tên đăng nhập") },
                            placeholder = { Text("Nhập tên tài khoản") },
                            leadingIcon = {
                                Icon(
                                    imageVector = Icons.Outlined.Person,
                                    contentDescription = null,
                                )
                            },
                            singleLine = true,
                            enabled = !uiState.isSubmitting,
                            keyboardOptions = KeyboardOptions(
                                keyboardType = KeyboardType.Ascii,
                                imeAction = ImeAction.Next,
                            ),
                            keyboardActions = KeyboardActions(
                                onNext = { focusManager.moveFocus(FocusDirection.Down) },
                            ),
                            modifier = Modifier.fillMaxWidth(),
                        )

                        OutlinedTextField(
                            value = uiState.password,
                            onValueChange = onPasswordChange,
                            label = { Text("Mật khẩu") },
                            placeholder = { Text("Nhập mật khẩu") },
                            leadingIcon = {
                                Icon(
                                    imageVector = Icons.Outlined.Lock,
                                    contentDescription = null,
                                )
                            },
                            trailingIcon = {
                                IconButton(
                                    onClick = { passwordVisible = !passwordVisible },
                                    modifier = Modifier.size(48.dp),
                                ) {
                                    Icon(
                                        imageVector = if (passwordVisible) {
                                            Icons.Outlined.VisibilityOff
                                        } else {
                                            Icons.Outlined.Visibility
                                        },
                                        contentDescription = if (passwordVisible) {
                                            "Ẩn mật khẩu"
                                        } else {
                                            "Hiện mật khẩu"
                                        },
                                    )
                                }
                            },
                            singleLine = true,
                            enabled = !uiState.isSubmitting,
                            visualTransformation = if (passwordVisible) {
                                VisualTransformation.None
                            } else {
                                PasswordVisualTransformation()
                            },
                            keyboardOptions = KeyboardOptions(
                                keyboardType = KeyboardType.Password,
                                imeAction = ImeAction.Done,
                            ),
                            keyboardActions = KeyboardActions(
                                onDone = {
                                    focusManager.clearFocus()
                                    onSubmitLogin(editableBaseUrl)
                                },
                            ),
                            modifier = Modifier.fillMaxWidth(),
                        )

                        Spacer(modifier = Modifier.height(2.dp))

                        Button(
                            onClick = {
                                focusManager.clearFocus()
                                onSubmitLogin(editableBaseUrl)
                            },
                            enabled = !uiState.isSubmitting &&
                                uiState.username.isNotBlank() &&
                                uiState.password.isNotBlank(),
                            modifier = Modifier
                                .fillMaxWidth()
                                .heightIn(min = 52.dp),
                        ) {
                            if (uiState.isSubmitting) {
                                CircularProgressIndicator(
                                    modifier = Modifier.size(18.dp),
                                    strokeWidth = 2.dp,
                                    color = MaterialTheme.colorScheme.onPrimary,
                                )
                                Spacer(modifier = Modifier.width(10.dp))
                                Text(
                                    text = "Đang đăng nhập...",
                                    style = MaterialTheme.typography.labelLarge,
                                )
                            } else {
                                Text(
                                    text = "Đăng nhập",
                                    style = MaterialTheme.typography.labelLarge,
                                )
                            }
                        }
                    }
                }

                if (uiState.isDebugMode) {
                    DebugServerConfigSection(
                        uiState = uiState,
                        expanded = serverPanelExpanded,
                        editableBaseUrl = editableBaseUrl,
                        onToggleExpanded = { serverPanelExpanded = !serverPanelExpanded },
                        onEditableBaseUrlChange = { editableBaseUrl = it },
                        onSaveApiBaseUrl = { url ->
                            focusManager.clearFocus()
                            editableBaseUrl = url
                            onSaveApiBaseUrl(url)
                        },
                        onTestConnection = { url ->
                            focusManager.clearFocus()
                            onTestConnection(url)
                        },
                        onAutoDiscoverServer = {
                            focusManager.clearFocus()
                            onAutoDiscoverServer()
                        },
                    )
                }
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun DebugServerConfigSection(
    uiState: AuthUiState,
    expanded: Boolean,
    editableBaseUrl: String,
    onToggleExpanded: () -> Unit,
    onEditableBaseUrlChange: (String) -> Unit,
    onSaveApiBaseUrl: (String) -> Unit,
    onTestConnection: (String) -> Unit,
    onAutoDiscoverServer: () -> Unit,
) {
    val compactCurrentHost = uiState.apiBaseUrl
        .removePrefix("http://")
        .removePrefix("https://")
        .removeSuffix("/")

    Column(modifier = Modifier.fillMaxWidth()) {
        TextButton(
            onClick = onToggleExpanded,
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 48.dp),
        ) {
            Icon(
                imageVector = Icons.Outlined.Dns,
                contentDescription = null,
                modifier = Modifier.size(18.dp),
            )
            Spacer(modifier = Modifier.width(8.dp))
            Text(
                text = "Máy chủ thử nghiệm: $compactCurrentHost",
                style = MaterialTheme.typography.bodyMedium,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f),
            )
            Spacer(modifier = Modifier.width(8.dp))
            Icon(
                imageVector = if (expanded) {
                    Icons.Outlined.ExpandLess
                } else {
                    Icons.Outlined.ExpandMore
                },
                contentDescription = if (expanded) {
                    "Thu gọn cấu hình máy chủ"
                } else {
                    "Mở rộng cấu hình máy chủ"
                },
            )
        }

        AnimatedVisibility(visible = expanded) {
            Surface(
                color = MaterialTheme.colorScheme.surface,
                shape = MaterialTheme.shapes.medium,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = 4.dp),
            ) {
                Column(
                    modifier = Modifier.padding(14.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    Text(
                        text = if (uiState.isPhysicalDevice) {
                            "Thiết bị: Điện thoại thật"
                        } else {
                            "Thiết bị: Máy ảo Android"
                        },
                        style = MaterialTheme.typography.labelLarge,
                        color = MaterialTheme.colorScheme.primary,
                    )
                    Text(
                        text = "Chọn nhanh địa chỉ máy chủ nội bộ theo kiểu kết nối khi kiểm thử.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )

                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        if (uiState.devLanApiUrl.isNotBlank()) {
                            val shortHost = uiState.devLanApiUrl
                                .removePrefix("http://")
                                .removePrefix("https://")
                                .removeSuffix("/")
                            AssistChip(
                                onClick = { onSaveApiBaseUrl(uiState.devLanApiUrl) },
                                label = { Text("Wi-Fi LAN: $shortHost") },
                                modifier = Modifier.heightIn(min = 48.dp),
                            )
                        }
                        uiState.recentServerUrls
                            .filter {
                                it != uiState.devLanApiUrl &&
                                    it != DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL &&
                                    it != DataStoreTokenStorage.EMULATOR_LOOPBACK_URL
                            }
                            .take(3)
                            .forEach { recentUrl ->
                                val shortRecent = recentUrl
                                    .removePrefix("http://")
                                    .removePrefix("https://")
                                    .removeSuffix("/")
                                AssistChip(
                                    onClick = { onSaveApiBaseUrl(recentUrl) },
                                    label = { Text("Gần đây: $shortRecent") },
                                    modifier = Modifier.heightIn(min = 48.dp),
                                )
                            }
                        AssistChip(
                            onClick = { onSaveApiBaseUrl(DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL) },
                            label = { Text("Cáp USB (127.0.0.1:8000)") },
                            modifier = Modifier.heightIn(min = 48.dp),
                        )
                        AssistChip(
                            onClick = { onSaveApiBaseUrl(DataStoreTokenStorage.EMULATOR_LOOPBACK_URL) },
                            label = { Text("Máy ảo (10.0.2.2:8000)") },
                            modifier = Modifier.heightIn(min = 48.dp),
                        )
                    }

                    OutlinedTextField(
                        value = editableBaseUrl,
                        onValueChange = onEditableBaseUrlChange,
                        label = { Text("Địa chỉ máy chủ") },
                        placeholder = { Text("http://192.168.x.x:8000/") },
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(
                            keyboardType = KeyboardType.Uri,
                            imeAction = ImeAction.Done,
                        ),
                        keyboardActions = KeyboardActions(
                            onDone = { onTestConnection(editableBaseUrl) },
                        ),
                        modifier = Modifier.fillMaxWidth(),
                    )

                    if (!uiState.connectionTestNotice.isNullOrBlank()) {
                        val isOk = uiState.connectionTestSuccess == true
                        Card(
                            colors = CardDefaults.cardColors(
                                containerColor = if (isOk) {
                                    MaterialTheme.colorScheme.primaryContainer
                                } else {
                                    MaterialTheme.colorScheme.errorContainer
                                },
                            ),
                            modifier = Modifier.fillMaxWidth(),
                        ) {
                            Row(
                                modifier = Modifier.padding(12.dp),
                                horizontalArrangement = Arrangement.spacedBy(8.dp),
                                verticalAlignment = Alignment.Top,
                            ) {
                                Icon(
                                    imageVector = if (isOk) {
                                        Icons.Outlined.CheckCircleOutline
                                    } else {
                                        Icons.Outlined.ErrorOutline
                                    },
                                    contentDescription = null,
                                    tint = if (isOk) {
                                        MaterialTheme.colorScheme.onPrimaryContainer
                                    } else {
                                        MaterialTheme.colorScheme.onErrorContainer
                                    },
                                )
                                Text(
                                    text = uiState.connectionTestNotice,
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = if (isOk) {
                                        MaterialTheme.colorScheme.onPrimaryContainer
                                    } else {
                                        MaterialTheme.colorScheme.onErrorContainer
                                    },
                                    modifier = Modifier.weight(1f),
                                )
                            }
                        }
                    }

                    FlowRow(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.End),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        OutlinedButton(
                            onClick = onAutoDiscoverServer,
                            enabled = !uiState.isDiscoveringServer && !uiState.isTestingConnection,
                            modifier = Modifier.heightIn(min = 48.dp),
                        ) {
                            if (uiState.isDiscoveringServer) {
                                CircularProgressIndicator(
                                    modifier = Modifier.size(16.dp),
                                    strokeWidth = 2.dp,
                                )
                                Spacer(modifier = Modifier.width(8.dp))
                                Text("Đang dò Wi-Fi...")
                            } else {
                                Text("Tự tìm máy chủ")
                            }
                        }
                        OutlinedButton(
                            onClick = { onTestConnection(editableBaseUrl) },
                            enabled = !uiState.isTestingConnection && !uiState.isDiscoveringServer,
                            modifier = Modifier.heightIn(min = 48.dp),
                        ) {
                            if (uiState.isTestingConnection) {
                                CircularProgressIndicator(
                                    modifier = Modifier.size(16.dp),
                                    strokeWidth = 2.dp,
                                )
                                Spacer(modifier = Modifier.width(8.dp))
                                Text("Đang kiểm tra...")
                            } else {
                                Text("Kiểm tra kết nối")
                            }
                        }
                        OutlinedButton(
                            onClick = { onSaveApiBaseUrl(editableBaseUrl) },
                            enabled = !uiState.isDiscoveringServer,
                            modifier = Modifier.heightIn(min = 48.dp),
                        ) {
                            Text("Lưu địa chỉ")
                        }
                    }
                }
            }
        }
    }
}

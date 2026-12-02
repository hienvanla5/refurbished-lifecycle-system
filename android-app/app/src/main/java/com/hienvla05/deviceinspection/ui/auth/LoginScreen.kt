package com.hienvla05.deviceinspection.ui.auth

import androidx.compose.animation.AnimatedVisibility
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
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.BuildCircle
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
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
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

    LaunchedEffect(uiState.isNetworkError) {
        if (uiState.isNetworkError) {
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
                        color = MaterialTheme.colorScheme.primary,
                        shape = MaterialTheme.shapes.medium,
                        modifier = Modifier.size(48.dp),
                    ) {
                        Box(contentAlignment = Alignment.Center) {
                            Icon(
                                imageVector = Icons.Outlined.BuildCircle,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.onPrimary,
                                modifier = Modifier.size(28.dp),
                            )
                        }
                    }
                    Column {
                        Text(
                            text = "RefurbCheck Tech",
                            style = MaterialTheme.typography.headlineMedium,
                            color = MaterialTheme.colorScheme.onBackground,
                        )
                        Text(
                            text = "Kiểm định thiết bị 25 hạng mục BM-02",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }

                Card(
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.surfaceVariant,
                    ),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Column(
                        modifier = Modifier.padding(14.dp),
                        verticalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        Text(
                            text = "Chỉ dành riêng cho Kỹ thuật viên (TECHNICIAN)",
                            style = MaterialTheme.typography.labelLarge,
                            color = MaterialTheme.colorScheme.onSurface,
                        )
                        Text(
                            text = "Tài khoản ADMIN và SALESPERSON vui lòng sử dụng cổng Web Dashboard.",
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
                                contentDescription = "Thông báo lỗi đăng nhập",
                                tint = MaterialTheme.colorScheme.onErrorContainer,
                            )
                            Text(
                                text = uiState.errorMessage,
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onErrorContainer,
                            )
                        }
                    }
                }

                Card(
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.surface,
                    ),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Column(
                        modifier = Modifier.padding(20.dp),
                        verticalArrangement = Arrangement.spacedBy(14.dp),
                    ) {
                        Text(
                            text = "Đăng nhập tài khoản kỹ thuật",
                            style = MaterialTheme.typography.titleLarge,
                            color = MaterialTheme.colorScheme.onSurface,
                        )

                        OutlinedTextField(
                            value = uiState.username,
                            onValueChange = onUsernameChange,
                            label = { Text("Tên đăng nhập") },
                            placeholder = { Text("Ví dụ: technician") },
                            leadingIcon = {
                                Icon(
                                    imageVector = Icons.Outlined.Person,
                                    contentDescription = null,
                                )
                            },
                            singleLine = true,
                            enabled = !uiState.isSubmitting,
                            keyboardOptions = KeyboardOptions(
                                keyboardType = KeyboardType.Text,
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
                                    modifier = Modifier.size(20.dp),
                                    strokeWidth = 2.dp,
                                    color = MaterialTheme.colorScheme.onPrimary,
                                )
                            } else {
                                Text(
                                    text = "Đăng nhập Kỹ thuật viên",
                                    style = MaterialTheme.typography.labelLarge,
                                )
                            }
                        }
                    }
                }

                Column(modifier = Modifier.fillMaxWidth()) {
                    TextButton(
                        onClick = { serverPanelExpanded = !serverPanelExpanded },
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 48.dp),
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.Dns,
                            contentDescription = null,
                            modifier = Modifier.size(18.dp),
                        )
                        Spacer(modifier = Modifier.size(8.dp))
                        Text(
                            text = "API: ${uiState.apiBaseUrl}",
                            style = MaterialTheme.typography.bodyMedium,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f),
                        )
                        Spacer(modifier = Modifier.size(8.dp))
                        Icon(
                            imageVector = if (serverPanelExpanded) {
                                Icons.Outlined.ExpandLess
                            } else {
                                Icons.Outlined.ExpandMore
                            },
                            contentDescription = if (serverPanelExpanded) {
                                "Thu gọn cấu hình máy chủ"
                            } else {
                                "Mở rộng cấu hình máy chủ"
                            },
                        )
                    }

                    AnimatedVisibility(visible = serverPanelExpanded) {
                        Card(
                            colors = CardDefaults.cardColors(
                                containerColor = MaterialTheme.colorScheme.surface,
                            ),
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
                                        "Thiết bị phát hiện: Máy thật Android"
                                    } else {
                                        "Thiết bị phát hiện: Android Emulator"
                                    },
                                    style = MaterialTheme.typography.labelLarge,
                                    color = MaterialTheme.colorScheme.primary,
                                )
                                Text(
                                    text = buildString {
                                        append("• Wireless Debugging / Wi-Fi LAN: dùng IP LAN máy tính")
                                        if (uiState.devLanApiUrl.isNotBlank()) {
                                            append(" (${uiState.devLanApiUrl})")
                                        }
                                        append(" kèm Backend `--host 0.0.0.0`.\n")
                                        append("• USB / `adb reverse`: dùng http://127.0.0.1:8000/.\n")
                                        append("• Emulator: dùng http://10.0.2.2:8000/.")
                                    },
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
                                            onClick = {
                                                editableBaseUrl = uiState.devLanApiUrl
                                                onSaveApiBaseUrl(uiState.devLanApiUrl)
                                            },
                                            label = { Text("Wi-Fi LAN: $shortHost") },
                                            modifier = Modifier.heightIn(min = 48.dp),
                                        )
                                    }
                                    AssistChip(
                                        onClick = {
                                            editableBaseUrl = DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL
                                            onSaveApiBaseUrl(DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL)
                                        },
                                        label = { Text("127.0.0.1:8000 (adb reverse)") },
                                        modifier = Modifier.heightIn(min = 48.dp),
                                    )
                                    AssistChip(
                                        onClick = {
                                            editableBaseUrl = DataStoreTokenStorage.EMULATOR_LOOPBACK_URL
                                            onSaveApiBaseUrl(DataStoreTokenStorage.EMULATOR_LOOPBACK_URL)
                                        },
                                        label = { Text("10.0.2.2:8000 (Emulator)") },
                                        modifier = Modifier.heightIn(min = 48.dp),
                                    )
                                }

                                OutlinedTextField(
                                    value = editableBaseUrl,
                                    onValueChange = { editableBaseUrl = it },
                                    label = { Text("API Base URL") },
                                    placeholder = { Text("http://127.0.0.1:8000/ hoặc http://192.168.x.x:8000/") },
                                    singleLine = true,
                                    keyboardOptions = KeyboardOptions(
                                        keyboardType = KeyboardType.Uri,
                                        imeAction = ImeAction.Done,
                                    ),
                                    keyboardActions = KeyboardActions(
                                        onDone = {
                                            focusManager.clearFocus()
                                            onTestConnection(editableBaseUrl)
                                        },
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
                                            )
                                        }
                                    }
                                }

                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.End),
                                ) {
                                    OutlinedButton(
                                        onClick = {
                                            focusManager.clearFocus()
                                            onTestConnection(editableBaseUrl)
                                        },
                                        enabled = !uiState.isTestingConnection,
                                        modifier = Modifier.heightIn(min = 48.dp),
                                    ) {
                                        if (uiState.isTestingConnection) {
                                            CircularProgressIndicator(
                                                modifier = Modifier.size(16.dp),
                                                strokeWidth = 2.dp,
                                            )
                                        } else {
                                            Text("Kiểm tra kết nối")
                                        }
                                    }
                                    OutlinedButton(
                                        onClick = {
                                            focusManager.clearFocus()
                                            onSaveApiBaseUrl(editableBaseUrl)
                                        },
                                        modifier = Modifier.heightIn(min = 48.dp),
                                    ) {
                                        Text("Lưu địa chỉ API")
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

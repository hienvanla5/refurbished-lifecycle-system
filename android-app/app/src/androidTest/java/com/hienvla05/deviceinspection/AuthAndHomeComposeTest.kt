package com.hienvla05.deviceinspection

import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.unit.Density
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.hienvla05.deviceinspection.data.remote.dto.AuthenticatedUserDto
import com.hienvla05.deviceinspection.data.remote.dto.HealthPayloadDto
import com.hienvla05.deviceinspection.data.repository.AuthRepository
import com.hienvla05.deviceinspection.ui.auth.AuthUiState
import com.hienvla05.deviceinspection.ui.auth.LoginScreen
import com.hienvla05.deviceinspection.ui.home.TechnicianHomeScreen
import com.hienvla05.deviceinspection.ui.theme.DeviceInspectionTheme
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class AuthAndHomeComposeTest {

    @get:Rule
    val composeRule = createComposeRule()

    private val forbiddenInternalStrings = listOf(
        "TECHNICIAN",
        "SALESPERSON",
        "ADMIN",
        "PENDING_INSPECTION",
        "REFURBISHING",
        "BM-02",
        "AND-007",
        "AND-008",
        "TR-05",
        "TR-08",
        "JWT DataStore",
        "PostgreSQL",
        "/api/v1/health",
    )

    private fun assertNoInternalCodesVisible() {
        for (token in forbiddenInternalStrings) {
            val count = composeRule.onAllNodesWithText(token, substring = true).fetchSemanticsNodes().size
            assertEquals("UI leaked internal code '$token'", 0, count)
        }
    }

    @Test
    fun loginScreen_releaseMode_hidesDebugPanel_andValidatesSubmitState() {
        var submitted = false
        composeRule.setContent {
            DeviceInspectionTheme(darkTheme = false) {
                var state by remember {
                    mutableStateOf(
                        AuthUiState(
                            isBootstrapping = false,
                            isDebugMode = false,
                            apiBaseUrl = "https://api.example.com/",
                        ),
                    )
                }
                LoginScreen(
                    uiState = state,
                    onUsernameChange = { state = state.copy(username = it) },
                    onPasswordChange = { state = state.copy(password = it) },
                    onSaveApiBaseUrl = {},
                    onTestConnection = {},
                    onSubmitLogin = { submitted = true },
                    onSnackbarShown = {},
                )
            }
        }

        composeRule.onNodeWithText("Dành riêng cho Kỹ thuật viên").assertIsDisplayed()
        composeRule.onNodeWithText("Đăng nhập", useUnmergedTree = false)
        assertEquals(
            0,
            composeRule.onAllNodesWithText("Máy chủ thử nghiệm", substring = true).fetchSemanticsNodes().size,
        )
        assertNoInternalCodesVisible()

        val loginButtons = composeRule.onAllNodesWithText("Đăng nhập")
        loginButtons[1].assertIsNotEnabled()

        composeRule.onNodeWithText("Tên đăng nhập").performTextInput("technician")
        composeRule.onNodeWithText("Mật khẩu").performTextInput("Tech@123")
        loginButtons[1].assertIsEnabled()
        loginButtons[1].performClick()
        assertEquals(true, submitted)
    }

    @Test
    fun loginScreen_darkMode_fontScale13_showsCleanRoleError_andDebugServerPanel() {
        composeRule.setContent {
            val baseDensity = LocalDensity.current
            CompositionLocalProvider(
                LocalDensity provides Density(baseDensity.density, fontScale = 1.3f),
            ) {
                DeviceInspectionTheme(darkTheme = true) {
                    LoginScreen(
                        uiState = AuthUiState(
                            isBootstrapping = false,
                            isDebugMode = true,
                            isPhysicalDevice = true,
                            devLanApiUrl = "http://192.168.1.8:8000/",
                            apiBaseUrl = "http://192.168.1.8:8000/",
                            errorMessage = AuthRepository.ROLE_DENIED_MESSAGE,
                        ),
                        onUsernameChange = {},
                        onPasswordChange = {},
                        onSaveApiBaseUrl = {},
                        onTestConnection = {},
                        onSubmitLogin = {},
                        onSnackbarShown = {},
                    )
                }
            }
        }

        composeRule.onNodeWithText("chỉ dành cho Kỹ thuật viên", substring = true).assertIsDisplayed()
        assertNoInternalCodesVisible()

        composeRule.onNodeWithText("Máy chủ thử nghiệm: 192.168.1.8:8000").performScrollTo().performClick()
        composeRule.onNodeWithText("Kiểm tra kết nối").performScrollTo().assertIsDisplayed()
        composeRule.onNodeWithText("Lưu địa chỉ").performScrollTo().assertIsDisplayed()
        assertNoInternalCodesVisible()
    }

    @Test
    fun technicianHomeScreen_breakUi_longName_darkFontScale13_tabsAndFab() {
        val longNameUser = AuthenticatedUserDto(
            userId = "usr-tech-worst-01",
            username = "nguyen_hoang_minh_quan_tech04",
            fullName = "Nguyễn Hoàng Minh Quân — Kỹ thuật viên trưởng bàn kiểm định số 04",
            role = "TECHNICIAN",
            isActive = true,
        )
        composeRule.setContent {
            val baseDensity = LocalDensity.current
            CompositionLocalProvider(
                LocalDensity provides Density(baseDensity.density, fontScale = 1.3f),
            ) {
                DeviceInspectionTheme(darkTheme = true) {
                    TechnicianHomeScreen(
                        uiState = AuthUiState(
                            isBootstrapping = false,
                            isDebugMode = false,
                            authenticatedUser = longNameUser,
                            healthStatus = HealthPayloadDto(
                                status = "ok",
                                appName = "RefurbCheck",
                                environment = "production",
                                version = "1.0.0",
                                database = "connected",
                            ),
                        ),
                        onRefreshHealth = {},
                        onLogout = {},
                        onSnackbarShown = {},
                    )
                }
            }
        }

        composeRule.onNodeWithText("Hàng đợi kiểm định").assertIsDisplayed()
        composeRule.onNodeWithText("Đã sẵn sàng làm việc").assertIsDisplayed()
        composeRule.onNodeWithText("Kết nối ổn định", substring = true).assertIsDisplayed()
        assertNoInternalCodesVisible()

        composeRule.onNodeWithContentDescription("Quét IMEI").performClick()
        composeRule.onNodeWithText("Tính năng quét IMEI bằng camera đang được hoàn thiện.").assertIsDisplayed()
        assertNoInternalCodesVisible()

        composeRule.onNodeWithText("Thay linh kiện").performClick()
        composeRule.onNodeWithText("Thay thế linh kiện").assertIsDisplayed()
        assertNoInternalCodesVisible()

        composeRule.onNodeWithText("Bảo hành").performClick()
        composeRule.onNodeWithText("Xử lý bảo hành").assertIsDisplayed()
        assertNoInternalCodesVisible()
    }
}

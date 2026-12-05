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
import com.hienvla05.deviceinspection.data.remote.dto.DeviceDetailDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceImageItemDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceListItemDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceModelSummaryDto
import com.hienvla05.deviceinspection.data.remote.dto.HealthPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionCriterionDto
import com.hienvla05.deviceinspection.data.remote.dto.SparePartItemDto
import com.hienvla05.deviceinspection.data.repository.AuthRepository
import com.hienvla05.deviceinspection.domain.scoring.InspectionResultStatus
import com.hienvla05.deviceinspection.domain.scoring.InspectionScoringEngine
import com.hienvla05.deviceinspection.domain.scoring.ScoringItemInput
import com.hienvla05.deviceinspection.ui.auth.AuthUiState
import com.hienvla05.deviceinspection.ui.auth.LoginScreen
import com.hienvla05.deviceinspection.ui.checklist.CriterionAssessmentState
import com.hienvla05.deviceinspection.ui.checklist.InspectionChecklistScreen
import com.hienvla05.deviceinspection.ui.checklist.InspectionChecklistUiState
import com.hienvla05.deviceinspection.ui.home.TechnicianHomeScreen
import com.hienvla05.deviceinspection.ui.queue.InspectionQueueUiState
import com.hienvla05.deviceinspection.ui.session.InspectionSessionScreen
import com.hienvla05.deviceinspection.ui.session.InspectionSessionUiState
import com.hienvla05.deviceinspection.ui.theme.DeviceInspectionTheme
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.math.BigDecimal

@RunWith(AndroidJUnit4::class)
class AuthAndHomeComposeTest {

    @get:Rule
    val composeRule = createComposeRule()

    private val forbiddenInternalStrings = listOf(
        "TECHNICIAN",
        "SALESPERSON",
        "ADMIN",
        "PENDING_INSPECTION",
        "INSPECTING",
        "REFURBISHING",
        "FAIL_REPLACE",
        "DEGRADED",
        "REJECTED",
        "OUT_OF_STOCK",
        "LOW_STOCK",
        "suggested_part_id",
        "CK01",
        "CK08",
        "CK25",
        "FRONT",
        "LEFT_EDGE",
        "RIGHT_EDGE",
        "BM-01",
        "BM-02",
        "BR-03",
        "AND-007",
        "AND-008",
        "AND-009",
        "AND-010",
        "AND-011",
        "TR-01",
        "TR-02",
        "TR-05",
        "TR-08",
        "HTTP 409",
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
    fun technicianHomeScreen_breakUi_queueLongModel_darkFontScale13_tabsAndScannerFab() {
        val longNameUser = AuthenticatedUserDto(
            userId = "usr-tech-worst-01",
            username = "nguyen_hoang_minh_quan_tech04",
            fullName = "Nguyễn Hoàng Minh Quân — Kỹ thuật viên trưởng bàn kiểm định số 04",
            role = "TECHNICIAN",
            isActive = true,
        )
        val worstCaseDevice = DeviceListItemDto(
            deviceId = "dev-worst-01",
            receiptCode = "REC-20261205-0999",
            modelId = "mdl-worst",
            imei1 = "353912345678901",
            imei2 = null,
            serialNumber = null,
            color = null,
            status = "PENDING_INSPECTION",
            hasRequiredImages = true,
            readyForInspectionQueue = true,
            createdAt = "2026-12-05T08:15:00Z",
            updatedAt = "2026-12-05T08:15:00Z",
            deviceModel = DeviceModelSummaryDto(
                modelId = "mdl-worst",
                deviceType = "TABLET",
                brand = "Samsung",
                modelName = "Galaxy Tab S9 Ultra 5G Enterprise Edition Phiên Bản Giới Hạn",
                storageCapacity = "1TB",
                baseMarketPrice = "25000000.00",
            ),
        )
        var scannerOpened = false
        var startedId: String? = null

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
                        queueUiState = InspectionQueueUiState(
                            devices = listOf(worstCaseDevice),
                            pendingTotalCount = 1,
                            totalCount = 1,
                            currentPage = 1,
                            totalPages = 1,
                        ),
                        onRefreshHealth = {},
                        onLogout = {},
                        onSnackbarShown = {},
                        onStartInspection = { startedId = it.deviceId },
                        onOpenScanner = { scannerOpened = true },
                    )
                }
            }
        }

        composeRule.onNodeWithText("IMEI: 353912345678901").assertIsDisplayed()
        composeRule.onNodeWithText("Đủ 4 ảnh góc").assertIsDisplayed()
        composeRule.onNodeWithText("Nhận kiểm định").performClick()
        assertEquals("dev-worst-01", startedId)
        assertNoInternalCodesVisible()

        composeRule.onNodeWithContentDescription("Quét IMEI").performClick()
        assertEquals(true, scannerOpened)

        composeRule.onNodeWithText("Thay linh kiện").performClick()
        composeRule.onNodeWithText("Thay thế linh kiện").assertIsDisplayed()
        composeRule.onNodeWithText("Kết nối ổn định", substring = true).assertIsDisplayed()
        assertNoInternalCodesVisible()

        composeRule.onNodeWithText("Bảo hành").performClick()
        composeRule.onNodeWithText("Xử lý bảo hành").assertIsDisplayed()
        assertNoInternalCodesVisible()
    }

    @Test
    fun inspectionSessionScreen_showsPureVietnameseFourAngles_zeroInternalCodes() {
        val detail = DeviceDetailDto(
            deviceId = "dev-session-01",
            receiptCode = "REC-20261205-0007",
            modelId = "mdl-ip14p",
            imei1 = "353912345678901",
            imei2 = "353912345678902",
            serialNumber = "F2LX9876Q1MN",
            color = "Tím đậm",
            accessoriesNote = "Thân máy trần kèm hộp",
            initialConditionNote = "Xước nhẹ cạnh viền dưới",
            status = "INSPECTING",
            hasRequiredImages = true,
            readyForInspectionQueue = false,
            createdAt = "2026-12-05T08:00:00Z",
            updatedAt = "2026-12-05T08:05:00Z",
            deviceModel = DeviceModelSummaryDto(
                modelId = "mdl-ip14p",
                deviceType = "SMARTPHONE",
                brand = "Apple",
                modelName = "iPhone 14 Pro",
                storageCapacity = "256GB",
                baseMarketPrice = "15000000.00",
            ),
            images = listOf(
                DeviceImageItemDto("img-1", "dev-session-01", "FRONT", "/uploads/1.jpg", "u1", "2026-12-05T08:01:00Z"),
                DeviceImageItemDto("img-2", "dev-session-01", "BACK", "/uploads/2.jpg", "u1", "2026-12-05T08:01:00Z"),
                DeviceImageItemDto("img-3", "dev-session-01", "LEFT_EDGE", "/uploads/3.jpg", "u1", "2026-12-05T08:01:00Z"),
                DeviceImageItemDto("img-4", "dev-session-01", "RIGHT_EDGE", "/uploads/4.jpg", "u1", "2026-12-05T08:01:00Z"),
            ),
        )

        var openedChecklistId: String? = null
        composeRule.setContent {
            DeviceInspectionTheme(darkTheme = false) {
                InspectionSessionScreen(
                    uiState = InspectionSessionUiState(
                        deviceId = detail.deviceId,
                        isLoading = false,
                        detail = detail,
                        justLockedNow = true,
                    ),
                    onNavigateBack = {},
                    onOpenChecklist = { openedChecklistId = it },
                    onRetry = {},
                )
            }
        }

        composeRule.onNodeWithText("Đã khóa nhận kiểm định thành công").assertIsDisplayed()
        composeRule.onNodeWithText("353912345678901").assertIsDisplayed()
        composeRule.onNodeWithText("Mặt trước").performScrollTo().assertIsDisplayed()
        composeRule.onNodeWithText("Cạnh phải").performScrollTo().assertIsDisplayed()
        composeRule.onNodeWithText("Bắt đầu chấm 25 hạng mục").performScrollTo().performClick()
        assertEquals("dev-session-01", openedChecklistId)
        assertNoInternalCodesVisible()
    }

    @Test
    fun inspectionChecklistScreen_breakUi_darkFontScale13_partPickerAndLiveBar_zeroInternalCodes() {
        val device = DeviceDetailDto(
            deviceId = "dev-chk-01",
            receiptCode = "REC-20261205-0888",
            modelId = "mdl-ip14p",
            imei1 = "353912345678901",
            status = "INSPECTING",
            hasRequiredImages = true,
            readyForInspectionQueue = false,
            createdAt = "2026-12-05T08:00:00Z",
            updatedAt = "2026-12-05T08:05:00Z",
            deviceModel = DeviceModelSummaryDto(
                modelId = "mdl-ip14p",
                deviceType = "SMARTPHONE",
                brand = "Apple",
                modelName = "iPhone 14 Pro Max Phiên Bản Doanh Nghiệp Siêu Dài",
                storageCapacity = "1TB",
                baseMarketPrice = "15000000.00",
            ),
        )
        val batteryPart = SparePartItemDto(
            partId = "part-bat-01",
            partCode = "BAT-IP14P-OEM-HIGHCAP-01",
            partName = "Pin Cell Dung Lượng Cao Chính Hãng Kèm Cáp BMS Chuẩn Apple 3200mAh",
            category = "PIN",
            unitPrice = "650000.00",
            stockQuantity = 0,
            minStockThreshold = 5,
            isLowStock = true,
            isOutOfStock = true,
        )
        val items = listOf(
            CriterionAssessmentState(
                criterion = InspectionCriterionDto(
                    criteriaId = "CK01",
                    groupName = "Ngoại quan",
                    criteriaName = "Khung viền & Vỏ máy",
                    passStandard = "Không cong vênh, không móp sâu ảnh hưởng kết cấu",
                    minDeduction = 2,
                    maxDeduction = 8,
                    isCritical = false,
                    displayOrder = 1,
                ),
                resultStatus = InspectionResultStatus.DEGRADED,
                deductedPoints = 4,
            ),
            CriterionAssessmentState(
                criterion = InspectionCriterionDto(
                    criteriaId = "CK08",
                    groupName = "Pin & Sạc",
                    criteriaName = "Dung lượng pin tối đa",
                    passStandard = "Dung lượng thực tế >= 85% so với thiết kế",
                    minDeduction = 3,
                    maxDeduction = 8,
                    isCritical = false,
                    displayOrder = 8,
                ),
                resultStatus = InspectionResultStatus.FAIL_REPLACE,
                deductedPoints = 8,
                suggestedPart = batteryPart,
            ),
        )
        val liveScoring = InspectionScoringEngine.evaluate(
            items = listOf(
                ScoringItemInput("CK01", InspectionResultStatus.DEGRADED, 4),
                ScoringItemInput("CK08", InspectionResultStatus.FAIL_REPLACE, 8, partCost = BigDecimal("650000.00")),
            ),
            baseMarketPrice = BigDecimal("15000000.00"),
        )

        composeRule.setContent {
            val baseDensity = LocalDensity.current
            CompositionLocalProvider(
                LocalDensity provides Density(baseDensity.density, fontScale = 1.3f),
            ) {
                DeviceInspectionTheme(darkTheme = true) {
                    InspectionChecklistScreen(
                        uiState = InspectionChecklistUiState(
                            deviceId = device.deviceId,
                            device = device,
                            isLoading = false,
                            items = items,
                            liveScoring = liveScoring,
                            compatibleParts = listOf(batteryPart),
                        ),
                        onNavigateBack = {},
                        onFinishToQueue = {},
                        onRetryLoad = {},
                        onSelectFilter = {},
                        onSelectResultStatus = { _, _ -> },
                        onUpdateDeductedPoints = { _, _ -> },
                        onUpdateNote = { _, _ -> },
                        onOpenPartPicker = {},
                        onDismissPartPicker = {},
                        onPartSearchChange = {},
                        onPartCategorySelect = {},
                        onTogglePartInStockOnly = {},
                        onSelectSuggestedPart = {},
                        onClearSuggestedPart = {},
                        onRetryLoadParts = {},
                        onAttachDefectPhoto = { _, _ -> },
                        onRetryPhotoUpload = {},
                        onRemoveDefectPhoto = {},
                        onOpenFillRemainingPassDialog = {},
                        onDismissFillRemainingPassDialog = {},
                        onConfirmFillRemainingAsPass = {},
                        onRequestSubmit = {},
                        onDismissConfirmSubmitDialog = {},
                        onConfirmSubmit = {},
                        onScrollHandled = {},
                        onSnackbarShown = {},
                        onTransientMessage = {},
                    )
                }
            }
        }

        composeRule.onNodeWithText("88/100").assertIsDisplayed()
        composeRule.onNodeWithText("Hạng B").assertIsDisplayed()
        composeRule.onNodeWithText("12.550.000 ₫").assertIsDisplayed()
        composeRule.onNodeWithText("Gửi phiếu kiểm định (2/2)").assertIsDisplayed()
        assertNoInternalCodesVisible()
    }
}

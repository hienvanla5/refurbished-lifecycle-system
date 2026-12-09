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
import com.hienvla05.deviceinspection.data.local.db.DraftSyncStatus
import com.hienvla05.deviceinspection.data.local.db.InspectionDraftSummary
import com.hienvla05.deviceinspection.data.remote.dto.AiSuggestedPartDto
import com.hienvla05.deviceinspection.data.remote.dto.AuthenticatedUserDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceDetailDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceImageItemDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceInspectionSummaryDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceListItemDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceModelSummaryDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceReplacementSummaryDto
import com.hienvla05.deviceinspection.data.remote.dto.HealthPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionCriterionDto
import com.hienvla05.deviceinspection.data.remote.dto.MaskedSellerDto
import com.hienvla05.deviceinspection.data.remote.dto.SparePartItemDto
import com.hienvla05.deviceinspection.data.remote.dto.WarrantyTicketItemDto
import com.hienvla05.deviceinspection.data.repository.AuthRepository
import com.hienvla05.deviceinspection.domain.scoring.InspectionResultStatus
import com.hienvla05.deviceinspection.domain.scoring.InspectionScoringEngine
import com.hienvla05.deviceinspection.domain.scoring.ScoringItemInput
import com.hienvla05.deviceinspection.ui.ai.AiAssistantScreen
import com.hienvla05.deviceinspection.ui.ai.AiAssistantUiState
import com.hienvla05.deviceinspection.ui.ai.AiAssistantViewModel
import com.hienvla05.deviceinspection.ui.ai.AiChatEntry
import com.hienvla05.deviceinspection.ui.auth.AuthUiState
import com.hienvla05.deviceinspection.ui.auth.LoginScreen
import com.hienvla05.deviceinspection.ui.checklist.CriterionAssessmentState
import com.hienvla05.deviceinspection.ui.checklist.InspectionChecklistScreen
import com.hienvla05.deviceinspection.ui.checklist.InspectionChecklistUiState
import com.hienvla05.deviceinspection.ui.home.TechnicianHomeScreen
import com.hienvla05.deviceinspection.ui.queue.InspectionQueueUiState
import com.hienvla05.deviceinspection.ui.refurbish.RefurbishDetailScreen
import com.hienvla05.deviceinspection.ui.refurbish.RefurbishDeviceProgress
import com.hienvla05.deviceinspection.ui.refurbish.RefurbishUiState
import com.hienvla05.deviceinspection.ui.session.InspectionSessionScreen
import com.hienvla05.deviceinspection.ui.session.InspectionSessionUiState
import com.hienvla05.deviceinspection.ui.theme.DeviceInspectionTheme
import com.hienvla05.deviceinspection.ui.warranty.WarrantyTicketDetailScreen
import com.hienvla05.deviceinspection.ui.warranty.WarrantyUiState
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
        "IN_WARRANTY",
        "RECEIVED",
        "DIAGNOSING",
        "REPAIRING",
        "COMPLETED",
        "FAIL_REPLACE",
        "DEGRADED",
        "REJECTED",
        "OUT_OF_STOCK",
        "LOW_STOCK",
        "suggested_part_id",
        "client_offline_id",
        "replaced_by",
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
        val worstCaseRefurbish = worstCaseDevice.copy(
            deviceId = "dev-ref-worst-01",
            receiptCode = "REC-20261208-0888",
            status = "REFURBISHING",
            latestGrade = "B",
            latestScore = 88,
            replacementCount = 2,
        )
        val worstCaseWarranty = WarrantyTicketItemDto(
            ticketId = "wt-worst-01",
            ticketCode = "WAR-20261208-0099",
            deviceId = "dev-war-worst-01",
            receiptCode = "REC-20261208-0777",
            imei1 = "353912345678999",
            deviceStatus = "IN_WARRANTY",
            deviceModel = worstCaseDevice.deviceModel,
            invoiceId = "inv-worst-01",
            invoiceCode = "INV-20261208-0099",
            warrantyMonths = 6,
            warrantyStartDate = "2026-12-08",
            warrantyEndDate = "2027-06-08",
            isWithinWarranty = true,
            buyer = MaskedSellerDto(
                customerId = "cus-worst-01",
                fullName = "Nguyễn Trần Hoàng Minh Quân",
                customerType = "BUYER",
                maskedPhoneNumber = "******8910",
            ),
            receivedBy = "usr-sales-01",
            technicianId = null,
            issueDescription = "Loa ngoài rè khi tăng âm lượng tối đa và cổng sạc lỏng sau 2 tuần sử dụng",
            ticketStatus = "RECEIVED",
            createdAt = "2026-12-08T08:00:00Z",
            allowedNextStatuses = listOf("DIAGNOSING", "REJECTED"),
        )
        val offlineDraft = InspectionDraftSummary(
            deviceId = "dev-draft-01",
            clientOfflineId = "and-offline-01",
            receiptCode = "REC-20261208-0555",
            imei1 = "353912345678555",
            modelHeadline = "Apple iPhone 15 Pro Max (512GB)",
            syncStatus = DraftSyncStatus.PENDING_SYNC,
            syncErrorMessage = null,
            syncedRecordId = null,
            syncedScore = null,
            syncedGrade = null,
            assessedCount = 25,
            totalCount = 25,
            updatedAtMs = 1_796_700_000_000L,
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
                            activeDrafts = listOf(offlineDraft),
                        ),
                        refurbishUiState = RefurbishUiState(
                            devices = listOf(worstCaseRefurbish),
                            totalCount = 1,
                            currentPage = 1,
                            totalPages = 1,
                        ),
                        warrantyUiState = WarrantyUiState(
                            tickets = listOf(worstCaseWarranty),
                            openCount = 1,
                            unassignedCount = 1,
                            allTotal = 1,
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

        composeRule.onNodeWithText("Phiếu đang lưu trên máy (1)").assertIsDisplayed()
        composeRule.onNodeWithText("IMEI: 353912345678901").assertIsDisplayed()
        composeRule.onNodeWithText("Đủ 4 ảnh góc").assertIsDisplayed()
        composeRule.onNodeWithText("Nhận kiểm định").performClick()
        assertEquals("dev-worst-01", startedId)
        assertNoInternalCodesVisible()

        composeRule.onNodeWithContentDescription("Quét IMEI").performClick()
        assertEquals(true, scannerOpened)

        composeRule.onNodeWithText("Thay linh kiện").performClick()
        composeRule.onNodeWithText("Cần thay 2 linh kiện").assertIsDisplayed()
        composeRule.onNodeWithText("Xác nhận thay linh kiện").assertIsDisplayed()
        assertNoInternalCodesVisible()

        composeRule.onNodeWithText("Bảo hành").performClick()
        composeRule.onNodeWithText("WAR-20261208-0099").assertIsDisplayed()
        composeRule.onNodeWithText("Nhận xử lý").assertIsDisplayed()
        assertNoInternalCodesVisible()

        // Mở Hồ sơ tài khoản -> kiểm tra hộp thoại xác nhận đăng xuất 2 bước
        composeRule.onNodeWithContentDescription("Hồ sơ tài khoản").performClick()
        composeRule.onNodeWithText("Đăng xuất khỏi thiết bị").assertIsDisplayed().performClick()
        composeRule.onNodeWithText("Đăng xuất khỏi tài khoản?").assertIsDisplayed()
        composeRule.onNodeWithText("Hủy").performClick()
        assertNoInternalCodesVisible()
    }

    @Test
    fun refurbishAndWarrantyDetailScreens_breakUi_darkFontScale13_hidesUnitCost_andShowsBr03Hint() {
        val refurbishDetail = DeviceDetailDto(
            deviceId = "dev-ref-detail-01",
            receiptCode = "REC-20261208-0900",
            modelId = "mdl-ip14p",
            imei1 = "353912345678900",
            color = "Deep Purple",
            status = "REFURBISHING",
            hasRequiredImages = true,
            readyForInspectionQueue = false,
            createdAt = "2026-12-08T07:00:00Z",
            updatedAt = "2026-12-08T08:00:00Z",
            deviceModel = DeviceModelSummaryDto(
                modelId = "mdl-ip14p",
                deviceType = "SMARTPHONE",
                brand = "Apple",
                modelName = "iPhone 14 Pro",
                storageCapacity = "256GB",
                baseMarketPrice = "15000000.00",
            ),
            latestInspection = DeviceInspectionSummaryDto(
                recordId = "rec-ref-900",
                technicianId = "usr-tech-01",
                overallScore = 97,
                overallGrade = "B",
                totalReplacementCost = "1150000.00",
                suggestedPrice = "13400000.00",
                isLocked = false,
                createdAt = "2026-12-08T07:30:00Z",
            ),
            replacements = listOf(
                DeviceReplacementSummaryDto(
                    replacementId = "rep-900",
                    recordId = "rec-ref-900",
                    partId = "part-bat-01",
                    partCode = "BAT-IP14P-OEM",
                    partName = "Pin iPhone 14 Pro Dung Lượng Chuẩn",
                    criteriaId = "CK08",
                    quantity = 1,
                    unitCostSnapshot = "1150000.00",
                    approvedBy = "usr-admin-01",
                    replacedBy = "usr-tech-01",
                    replacedByName = "Kỹ thuật viên Kiểm định",
                    replacedAt = "2026-12-08T08:00:00Z",
                ),
            ),
        )

        composeRule.setContent {
            val baseDensity = LocalDensity.current
            CompositionLocalProvider(
                LocalDensity provides Density(baseDensity.density, fontScale = 1.3f),
            ) {
                DeviceInspectionTheme(darkTheme = true) {
                    RefurbishDetailScreen(
                        uiState = RefurbishUiState(
                            activeDeviceDetail = refurbishDetail,
                            progressByDeviceId = mapOf(
                                "dev-ref-detail-01" to RefurbishDeviceProgress(
                                    totalReplacements = 1,
                                    completedReplacements = 1,
                                    pendingReplacements = 0,
                                    latestScore = 97,
                                    latestGrade = "B",
                                    updatedAtSignature = "2026-12-08T08:00:00Z",
                                ),
                            ),
                        ),
                        onNavigateBack = {},
                        onRetry = {},
                        onToggleReplacement = {},
                        onCompletionNoteChange = {},
                        onRequestConfirmComplete = {},
                        onDismissConfirmDialog = {},
                        onConfirmComplete = {},
                        onSnackbarShown = {},
                    )
                }
            }
        }

        composeRule.onNodeWithText("Tím đậm").assertIsDisplayed()
        composeRule.onNodeWithText("Tối đa Hạng B do đã thay linh kiện", substring = true).assertIsDisplayed()
        composeRule.onNodeWithText("BAT-IP14P-OEM · Số lượng: 1").performScrollTo().assertIsDisplayed()
        // Xác nhận đơn giá vốn unit_cost_snapshot (1.150.000 ₫) đã ẩn trên giao diện lắp ráp của KTV
        assertEquals(
            0,
            composeRule.onAllNodesWithText("1.150.000", substring = true).fetchSemanticsNodes().size,
        )
        assertNoInternalCodesVisible()
    }

    @Test
    fun warrantyTicketDetailScreen_breakUi_darkFontScale13_stepperEmptyPhoto_andExplicitChoice() {
        val repairingTicket = WarrantyTicketItemDto(
            ticketId = "wt-detail-01",
            ticketCode = "WAR-20261208-0123",
            deviceId = "dev-war-0123",
            receiptCode = "REC-20261208-0123",
            imei1 = "353912345678123",
            color = "Natural Titanium",
            deviceStatus = "IN_WARRANTY",
            deviceModel = DeviceModelSummaryDto(
                modelId = "mdl-ip15pm",
                deviceType = "SMARTPHONE",
                brand = "Apple",
                modelName = "iPhone 15 Pro Max",
                storageCapacity = "256GB",
                baseMarketPrice = "24000000.00",
            ),
            invoiceId = "inv-0123",
            invoiceCode = "INV-20261208-0123",
            warrantyMonths = 6,
            warrantyStartDate = "2026-12-08",
            warrantyEndDate = "2027-06-08",
            isWithinWarranty = true,
            buyer = MaskedSellerDto(
                customerId = "cus-0123",
                fullName = "Phạm Thị Minh Châu",
                customerType = "BUYER",
                maskedPhoneNumber = "******0123",
            ),
            receivedBy = "usr-sales-01",
            technicianId = null,
            issueDescription = "Màn hình thỉnh thoảng nháy nhẹ ở độ sáng thấp",
            intakeImageUrl = null,
            ticketStatus = "REPAIRING",
            createdAt = "2026-12-08T08:00:00Z",
            allowedNextStatuses = listOf("COMPLETED", "REJECTED"),
        )

        composeRule.setContent {
            val baseDensity = LocalDensity.current
            CompositionLocalProvider(
                LocalDensity provides Density(baseDensity.density, fontScale = 1.3f),
            ) {
                DeviceInspectionTheme(darkTheme = true) {
                    WarrantyTicketDetailScreen(
                        uiState = WarrantyUiState(
                            activeTicket = repairingTicket,
                            selectedTargetStatus = null,
                        ),
                        currentUserId = "usr-tech-01",
                        onNavigateBack = {},
                        onSelectTargetStatus = {},
                        onResolutionNoteChange = {},
                        onRequestSubmitStatus = {},
                        onDismissCloseDialog = {},
                        onConfirmCloseTicket = {},
                        onSnackbarShown = {},
                    )
                }
            }
        }

        composeRule.onNodeWithText("Titan tự nhiên").assertIsDisplayed()
        composeRule.onNodeWithText("Không đính kèm ảnh ngoại quan lúc tiếp nhận").performScrollTo().assertIsDisplayed()
        composeRule.onNodeWithText("Chọn bước xử lý bên trên để tiếp tục").assertIsNotEnabled()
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

        composeRule.onNodeWithText("Đã nhận máy kiểm định").assertIsDisplayed()
        composeRule.onNodeWithText("353912345678901").assertIsDisplayed()
        composeRule.onNodeWithText("Mặt trước").performScrollTo().assertIsDisplayed()
        composeRule.onNodeWithText("Cạnh phải").performScrollTo().assertIsDisplayed()
        composeRule.onNodeWithText("Bắt đầu chấm 25 hạng mục").assertIsDisplayed().performClick()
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

    @Test
    fun aiAssistantScreen_breakUi_darkFontScale13_fallbackBannerOutOfStockAndOneTapAttach_zeroInternalCodes() {
        val longInStockPart = AiSuggestedPartDto(
            partId = "part-bat-worst-01",
            partCode = "BAT-IP14PM-OEM-HIGHCAP-01",
            partName = "Pin Cell Dung Lượng Cao Chính Hãng Kèm Cáp BMS Nguyên Bản 4323mAh Dành Cho Máy Đời Cao",
            category = "PIN",
            unitPrice = "850000.00",
            stockQuantity = 12,
            minStockThreshold = 5,
            isLowStock = false,
            isOutOfStock = false,
            outOfStockWarning = false,
            technicalNote = "Sang cổ cáp BMS zin trước khi dán keo chống nước.",
        )
        val outOfStockIcPart = AiSuggestedPartDto(
            partId = "part-ic-pm8550-01",
            partCode = "IC-PMIC-PM8550-01",
            partName = "IC Nguồn Qualcomm PM8550 (Snapdragon 8 Gen 2/3) Chính Hãng",
            category = "IC_BO_MACH",
            unitPrice = "620000.00",
            stockQuantity = 0,
            minStockThreshold = 4,
            isLowStock = true,
            isOutOfStock = true,
            outOfStockWarning = true,
            stockWarningMessage = "Hết hàng (tồn kho = 0) — cần báo quản lý nhập bổ sung",
            technicalNote = "Đo tổng trở đường nguồn chính trước khi đóng IC.",
        )
        val checklistItems = listOf(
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
            ),
        )
        var attachedCriteriaId: String? = null
        var attachedPartId: String? = null

        composeRule.setContent {
            val baseDensity = LocalDensity.current
            CompositionLocalProvider(
                LocalDensity provides Density(baseDensity.density, fontScale = 1.3f),
            ) {
                DeviceInspectionTheme(darkTheme = true) {
                    AiAssistantScreen(
                        uiState = AiAssistantUiState(
                            deviceId = "dev-ai-01",
                            modelHeadline = "Samsung Galaxy S23 Ultra Phiên Bản Doanh Nghiệp (512GB)",
                            receiptCode = "REC-20261209-0999",
                            focusCriteriaId = "CK08",
                            messages = listOf(
                                AiChatEntry.TechnicianPrompt(
                                    id = "u-1",
                                    symptom = "Máy ăn dòng chờ 0.12A, pin tụt nhanh và nóng khu vực IC nguồn.",
                                    focusCriterionLabel = "Dung lượng pin tối đa",
                                ),
                                AiChatEntry.AssistantReply(
                                    id = "a-1",
                                    diagnosisText = "",
                                    suggestedParts = listOf(longInStockPart, outOfStockIcPart),
                                    isFallback = true,
                                    fallbackBannerMessage = AiAssistantViewModel.DEFAULT_FALLBACK_BANNER,
                                    hasOutOfStockParts = true,
                                    focusCriteriaId = "CK08",
                                ),
                            ),
                        ),
                        checklistItems = checklistItems,
                        onNavigateBack = {},
                        onInputTextChange = {},
                        onSendCurrentInput = {},
                        onSendQuickPrompt = {},
                        onRetryErrorEntry = {},
                        onClearFocusCriteria = {},
                        onClearConversation = {},
                        onAttachSuggestedPart = { criteriaId, part ->
                            attachedCriteriaId = criteriaId
                            attachedPartId = part.partId
                        },
                        onRequestPickTargetCriterion = {},
                        onDismissTargetCriterionPicker = {},
                        onSnackbarShown = {},
                    )
                }
            }
        }

        // Xác nhận banner Fallback (RDL-04-US-004-TC-02) và cảnh báo stock=0 hiển thị rõ
        composeRule.onNodeWithText("Chế độ dự phòng kho linh kiện").assertIsDisplayed()
        composeRule.onNodeWithText(AiAssistantViewModel.DEFAULT_FALLBACK_BANNER).assertIsDisplayed()
        composeRule.onNodeWithText("Còn 12 cái").performScrollTo().assertIsDisplayed()
        composeRule.onNodeWithText("Gắn vào hạng mục").performScrollTo().performClick()
        assertEquals("CK08", attachedCriteriaId)
        assertEquals("part-bat-worst-01", attachedPartId)

        composeRule.onNodeWithText("Hết hàng trong kho").performScrollTo().assertIsDisplayed()
        composeRule.onNodeWithText("báo quản lý nhập bổ sung", substring = true).performScrollTo().assertIsDisplayed()
        assertNoInternalCodesVisible()
    }

    @Test
    fun aiAssistantScreen_welcomeQuickPromptsAndMinLengthValidation_zeroInternalCodes() {
        var clickedPrompt: String? = null
        composeRule.setContent {
            DeviceInspectionTheme(darkTheme = false) {
                AiAssistantScreen(
                    uiState = AiAssistantUiState(
                        deviceId = "dev-ai-02",
                        modelHeadline = "Apple iPhone 15 Pro Max (256GB)",
                        receiptCode = "REC-20261209-0002",
                        focusCriteriaId = null,
                        inputText = "IC",
                        messages = emptyList(),
                    ),
                    checklistItems = emptyList(),
                    onNavigateBack = {},
                    onInputTextChange = {},
                    onSendCurrentInput = {},
                    onSendQuickPrompt = { clickedPrompt = it },
                    onRetryErrorEntry = {},
                    onClearFocusCriteria = {},
                    onClearConversation = {},
                    onAttachSuggestedPart = { _, _ -> },
                    onRequestPickTargetCriterion = {},
                    onDismissTargetCriterionPicker = {},
                    onSnackbarShown = {},
                )
            }
        }

        composeRule.onNodeWithText("Chẩn đoán lỗi & tìm linh kiện kho").assertIsDisplayed()
        composeRule.onNodeWithText("Nhập tối thiểu 3 ký tự", substring = true).assertIsDisplayed()
        composeRule.onNodeWithContentDescription("Gửi triệu chứng chẩn đoán").assertIsNotEnabled()
        composeRule.onNodeWithText("Pin chai tụt nhanh, nóng máy khi sạc").performClick()
        assertEquals("Pin chai tụt nhanh, nóng máy khi sạc", clickedPrompt)
        assertNoInternalCodesVisible()
    }
}

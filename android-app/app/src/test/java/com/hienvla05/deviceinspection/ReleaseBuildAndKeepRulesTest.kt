package com.hienvla05.deviceinspection

import android.content.Context
import androidx.work.WorkerParameters
import com.google.gson.annotations.SerializedName
import com.google.gson.reflect.TypeToken
import com.hienvla05.deviceinspection.data.local.db.RefurbCheckDatabase
import com.hienvla05.deviceinspection.data.remote.InspectionApiService
import com.hienvla05.deviceinspection.data.remote.RetrofitClientFactory
import com.hienvla05.deviceinspection.data.remote.dto.AiDiagnoseDeviceSummaryDto
import com.hienvla05.deviceinspection.data.remote.dto.AiDiagnoseRequestDto
import com.hienvla05.deviceinspection.data.remote.dto.AiDiagnoseResponseDto
import com.hienvla05.deviceinspection.data.remote.dto.AiFailedCriterionInputDto
import com.hienvla05.deviceinspection.data.remote.dto.AiSuggestedPartDto
import com.hienvla05.deviceinspection.data.remote.dto.ApiResponse
import com.hienvla05.deviceinspection.data.remote.dto.AuthenticatedUserDto
import com.hienvla05.deviceinspection.data.remote.dto.CompleteRefurbishPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.CompleteRefurbishRequestDto
import com.hienvla05.deviceinspection.data.remote.dto.CriteriaListPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceDetailDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceImageItemDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceImageUploadPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceInspectionSummaryDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceListItemDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceListPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceModelSummaryDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceQrLabelPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.DeviceReplacementSummaryDto
import com.hienvla05.deviceinspection.data.remote.dto.ErrorDetailDto
import com.hienvla05.deviceinspection.data.remote.dto.ErrorResponseDto
import com.hienvla05.deviceinspection.data.remote.dto.HealthPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionCriterionDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionDetailItemDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionDetailSubmitDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionRecordPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.InspectionSubmitRequestDto
import com.hienvla05.deviceinspection.data.remote.dto.LoginRequestDto
import com.hienvla05.deviceinspection.data.remote.dto.LoginTokenPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.MaskedSellerDto
import com.hienvla05.deviceinspection.data.remote.dto.PartCompatibilityModelDto
import com.hienvla05.deviceinspection.data.remote.dto.RefurbishedReplacementItemDto
import com.hienvla05.deviceinspection.data.remote.dto.SparePartItemDto
import com.hienvla05.deviceinspection.data.remote.dto.SparePartListPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.StartInspectionPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.SuggestedPartSummaryDto
import com.hienvla05.deviceinspection.data.remote.dto.WarrantyTicketItemDto
import com.hienvla05.deviceinspection.data.remote.dto.WarrantyTicketListPayloadDto
import com.hienvla05.deviceinspection.data.remote.dto.WarrantyTicketStatusUpdateRequestDto
import com.hienvla05.deviceinspection.data.sync.InspectionSyncWorker
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.lang.reflect.Modifier

/**
 * Kiểm thử hợp đồng đóng gói Release (AND-018 / RDL-10-US-004-TC-01 & TC-02):
 * - Xác minh cấu hình R8 toàn ứng dụng, tệp keepRules/rules.keep, Manifest quyền tối thiểu,
 *   HTTPS mặc định, và chặn sao lưu JWT/Room cục bộ.
 * - Xác minh 100% DTO mạng/offline có @SerializedName tường minh, round-trip Gson an toàn
 *   trước obfuscation, và giữ nguyên điểm vào reflection cho Room DB + WorkManager + Retrofit.
 */
class ReleaseBuildAndKeepRulesTest {

    private fun resolveAppModuleDir(): File {
        val cwd = File(System.getProperty("user.dir") ?: ".").canonicalFile
        val candidates = listOf(
            cwd,
            File(cwd, "app"),
            File(cwd, "android-app/app"),
        )
        return candidates.firstOrNull { dir ->
            File(dir, "build.gradle.kts").isFile && File(dir, "src/main/AndroidManifest.xml").isFile
        } ?: error("Không tìm thấy thư mục module android-app/app từ user.dir=${cwd.absolutePath}")
    }

    @Test
    fun test_rdl_10_us_004_tc_01_manifest_permissions_security_and_keep_rules_cover_release_stack() {
        val appDir = resolveAppModuleDir()

        // 1. AndroidManifest.xml: quyền tối thiểu (INTERNET, ACCESS_NETWORK_STATE, CAMERA),
        // FileProvider cho ảnh lỗi, tắt allowBackup để không rò rỉ JWT/Room DB.
        val manifest = File(appDir, "src/main/AndroidManifest.xml").readText()
        assertTrue(manifest.contains("android.permission.INTERNET"))
        assertTrue(manifest.contains("android.permission.ACCESS_NETWORK_STATE"))
        assertTrue(manifest.contains("android.permission.CAMERA"))
        assertTrue(manifest.contains("androidx.core.content.FileProvider"))
        assertTrue(manifest.contains("android:allowBackup=\"false\""))
        assertTrue(manifest.contains("android:networkSecurityConfig=\"@xml/network_security_config\""))
        val manifestNoComments = manifest.replace(Regex("<!--[\\s\\S]*?-->"), "")
        assertFalse(
            "Không yêu cầu quyền bộ nhớ ngoài diện rộng (dùng filesDir/pending_defect_photos FileProvider + Photo Picker)",
            manifestNoComments.contains("READ_EXTERNAL_STORAGE") ||
                manifestNoComments.contains("WRITE_EXTERNAL_STORAGE"),
        )

        // 2. Network security config bản Release: mặc định chặn HTTP cleartext kể cả trên Android 8.0+
        val releaseNetConfig = File(appDir, "src/main/res/xml/network_security_config.xml").readText()
        assertTrue(releaseNetConfig.contains("cleartextTrafficPermitted=\"false\""))
        assertTrue(releaseNetConfig.contains("<domain includeSubdomains=\"false\">127.0.0.1</domain>"))

        // 3. Backup & Data extraction rules: chặn rõ DataStore JWT & Room DB
        val backupRules = File(appDir, "src/main/res/xml/backup_rules.xml").readText()
        val extractionRules = File(appDir, "src/main/res/xml/data_extraction_rules.xml").readText()
        assertTrue(backupRules.contains("refurbcheck_auth_prefs.preferences_pb"))
        assertTrue(backupRules.contains("refurbcheck_local.db"))
        assertTrue(extractionRules.contains("refurbcheck_auth_prefs.preferences_pb"))
        assertTrue(extractionRules.contains("refurbcheck_local.db"))

        // 4. keepRules/rules.keep: bao phủ đầy đủ Retrofit, Gson/DTO, Room, WorkManager, CameraX & ML Kit
        val keepRulesFile = File(appDir, "src/main/keepRules/rules.keep")
        assertTrue("Thiếu tệp app/src/main/keepRules/rules.keep", keepRulesFile.isFile)
        val rules = keepRulesFile.readText()
        assertTrue(rules.contains("-keepattributes Signature"))
        assertTrue(rules.contains("@com.google.gson.annotations.SerializedName"))
        assertTrue(rules.contains("com.hienvla05.deviceinspection.data.remote.dto.**"))
        assertTrue(rules.contains("com.hienvla05.deviceinspection.data.remote.InspectionApiService"))
        assertTrue(rules.contains("com.hienvla05.deviceinspection.data.local.db.RefurbCheckDatabase"))
        assertTrue(rules.contains("com.hienvla05.deviceinspection.data.local.db.RefurbCheckDatabase_Impl"))
        assertTrue(rules.contains("com.hienvla05.deviceinspection.data.sync.InspectionSyncWorker"))
        assertTrue(rules.contains("androidx.camera.core.CameraXConfig\$Provider"))
        assertTrue(rules.contains("com.google.firebase.components.ComponentRegistrar"))
        assertTrue(rules.contains("com.google.mlkit.**"))

        // 5. build.gradle.kts: bật R8 toàn ứng dụng (không giới hạn packageScope) & không chứa khóa AI
        val buildGradle = File(appDir, "build.gradle.kts").readText()
        assertTrue(buildGradle.contains("optimization {"))
        assertTrue(buildGradle.contains("enable = true"))
        assertFalse(
            "Release build không được giới hạn packageScope để R8 tối ưu toàn bộ ứng dụng",
            buildGradle.contains("packageScope"),
        )
        val forbiddenLlmEnvKeys = listOf(
            listOf("GEMINI", "API", "KEY").joinToString("_"),
            listOf("OPENAI", "API", "KEY").joinToString("_"),
        )
        assertFalse(
            "Không được nhúng API Key LLM trong cấu hình Android (RDL-04-US-001-TC-02)",
            forbiddenLlmEnvKeys.any { buildGradle.contains(it) },
        )
    }

    @Test
    fun test_rdl_10_us_004_tc_02_all_network_dtos_have_serialized_name_and_offline_roundtrip_safe() {
        val allDtoClasses = listOf(
            ApiResponse::class.java,
            ErrorDetailDto::class.java,
            ErrorResponseDto::class.java,
            LoginRequestDto::class.java,
            AuthenticatedUserDto::class.java,
            LoginTokenPayloadDto::class.java,
            HealthPayloadDto::class.java,
            DeviceModelSummaryDto::class.java,
            MaskedSellerDto::class.java,
            DeviceListItemDto::class.java,
            DeviceListPayloadDto::class.java,
            DeviceImageItemDto::class.java,
            DeviceDetailDto::class.java,
            DeviceQrLabelPayloadDto::class.java,
            StartInspectionPayloadDto::class.java,
            InspectionCriterionDto::class.java,
            CriteriaListPayloadDto::class.java,
            PartCompatibilityModelDto::class.java,
            SparePartItemDto::class.java,
            SparePartListPayloadDto::class.java,
            DeviceImageUploadPayloadDto::class.java,
            InspectionDetailSubmitDto::class.java,
            InspectionSubmitRequestDto::class.java,
            SuggestedPartSummaryDto::class.java,
            InspectionDetailItemDto::class.java,
            InspectionRecordPayloadDto::class.java,
            DeviceInspectionSummaryDto::class.java,
            DeviceReplacementSummaryDto::class.java,
            CompleteRefurbishRequestDto::class.java,
            RefurbishedReplacementItemDto::class.java,
            CompleteRefurbishPayloadDto::class.java,
            WarrantyTicketItemDto::class.java,
            WarrantyTicketListPayloadDto::class.java,
            WarrantyTicketStatusUpdateRequestDto::class.java,
            AiFailedCriterionInputDto::class.java,
            AiDiagnoseRequestDto::class.java,
            AiDiagnoseDeviceSummaryDto::class.java,
            AiSuggestedPartDto::class.java,
            AiDiagnoseResponseDto::class.java,
        )

        val missingSerializedName = mutableListOf<String>()
        for (dtoClass in allDtoClasses) {
            dtoClass.declaredFields
                .filterNot { Modifier.isStatic(it.modifiers) || Modifier.isTransient(it.modifiers) || it.isSynthetic }
                .forEach { field ->
                    val annotation = field.getAnnotation(SerializedName::class.java)
                    if (annotation == null || annotation.value.isBlank()) {
                        missingSerializedName += "${dtoClass.simpleName}.${field.name}"
                    }
                }
        }
        assertEquals(
            "Mọi trường dữ liệu DTO phải có @SerializedName để an toàn dưới R8 obfuscation",
            emptyList<String>(),
            missingSerializedName,
        )

        // Kiểm tra round-trip Gson cho các kiểu generic Envelope + offline Room snapshot + AI/Sync
        val gson = RetrofitClientFactory.sharedGson

        val envelopeType = object : TypeToken<ApiResponse<LoginTokenPayloadDto>>() {}.type
        val rawLoginEnvelope = """
            {
              "success": true,
              "code": 200,
              "message": "Đăng nhập thành công",
              "data": {
                "access_token": "jwt.release.token",
                "token_type": "bearer",
                "expires_in": 28800,
                "user": {
                  "user_id": "usr-tech-01",
                  "username": "technician",
                  "full_name": "Kỹ thuật viên Kiểm định",
                  "role": "TECHNICIAN",
                  "is_active": true
                }
              }
            }
        """.trimIndent()
        val parsedEnvelope: ApiResponse<LoginTokenPayloadDto> = gson.fromJson(rawLoginEnvelope, envelopeType)
        assertTrue(parsedEnvelope.success)
        assertEquals(200, parsedEnvelope.code)
        assertEquals("jwt.release.token", parsedEnvelope.data?.accessToken)
        assertEquals("TECHNICIAN", parsedEnvelope.data?.user?.role)

        // Offline Room JSON snapshot round-trip (DeviceDetailDto & SparePartItemDto)
        val deviceSnapshot = DeviceDetailDto(
            deviceId = "dev-release-01",
            receiptCode = "REC-20261209-0001",
            modelId = "mdl-ip14p-256",
            imei1 = "359212345678901",
            status = "INSPECTING",
            hasRequiredImages = true,
            readyForInspectionQueue = false,
            createdAt = "2026-12-09T10:00:00Z",
            updatedAt = "2026-12-09T10:05:00Z",
            deviceModel = DeviceModelSummaryDto(
                modelId = "mdl-ip14p-256",
                deviceType = "SMARTPHONE",
                brand = "Apple",
                modelName = "iPhone 14 Pro",
                storageCapacity = "256GB",
                baseMarketPrice = "15000000.00",
            ),
        )
        val restoredDevice = gson.fromJson(gson.toJson(deviceSnapshot), DeviceDetailDto::class.java)
        assertEquals(deviceSnapshot, restoredDevice)

        val partSnapshot = SparePartItemDto(
            partId = "part-bat-ip14p",
            partCode = "BAT-IP14P-01",
            partName = "Pin iPhone 14 Pro dung lượng chuẩn",
            category = "PIN",
            unitPrice = "650000.00",
            stockQuantity = 5,
        )
        val restoredPart = gson.fromJson(gson.toJson(partSnapshot), SparePartItemDto::class.java)
        assertEquals(partSnapshot, restoredPart)

        // Submit request giữ đúng snake_case client_offline_id & suggested_part_id
        val submitRequest = InspectionSubmitRequestDto(
            deviceId = "dev-release-01",
            clientOfflineId = "offline-uuid-release-01",
            details = listOf(
                InspectionDetailSubmitDto(
                    criteriaId = "CK08",
                    resultStatus = "FAIL_REPLACE",
                    deductedPoints = 8,
                    suggestedPartId = "part-bat-ip14p",
                    note = "Pin chai 74%",
                    evidenceImageUrl = "/uploads/devices/defect.jpg",
                ),
            ),
        )
        val submitJson = gson.toJson(submitRequest)
        assertTrue(submitJson.contains("\"client_offline_id\":\"offline-uuid-release-01\""))
        assertTrue(submitJson.contains("\"suggested_part_id\":\"part-bat-ip14p\""))
        assertTrue(submitJson.contains("\"evidence_image_url\":\"/uploads/devices/defect.jpg\""))

        // Xác minh điểm vào reflection cho WorkManager, Room Database & Retrofit
        val workerCtor = InspectionSyncWorker::class.java.getConstructor(
            Context::class.java,
            WorkerParameters::class.java,
        )
        assertNotNull(workerCtor)

        // Xác minh lớp Room KSP sinh ra tồn tại để Room.databaseBuilder gọi Class.forName an toàn
        val roomImplClass = Class.forName(
            "com.hienvla05.deviceinspection.data.local.db.RefurbCheckDatabase_Impl",
        )
        assertTrue(RefurbCheckDatabase::class.java.isAssignableFrom(roomImplClass))
        assertNotNull(roomImplClass.getDeclaredConstructor())

        val roomSource = File(
            resolveAppModuleDir(),
            "src/main/java/com/hienvla05/deviceinspection/data/local/db/RefurbCheckDatabase.kt",
        ).readText()
        listOf(
            "CachedCriteriaEntity::class",
            "CachedPartEntity::class",
            "InspectionDraftEntity::class",
            "DraftDetailEntity::class",
        ).forEach { entityDecl ->
            assertTrue("RefurbCheckDatabase phải khai báo $entityDecl", roomSource.contains(entityDecl))
        }

        assertTrue(InspectionApiService::class.java.isInterface)
        assertTrue(InspectionApiService::class.java.declaredMethods.any { it.name == "submitInspection" })
        assertTrue(InspectionApiService::class.java.declaredMethods.any { it.name == "diagnoseWithAi" })
    }

    @Test
    fun test_and_020_release_signing_template_gitignore_and_v2_v3_signing_config() {
        val appDir = resolveAppModuleDir()
        val androidRoot = appDir.parentFile ?: error("Không tìm thấy thư mục android-app")

        val templateFile = File(androidRoot, "keystore.properties.example")
        assertTrue("Thiếu tệp mẫu android-app/keystore.properties.example", templateFile.isFile)
        val templateText = templateFile.readText()
        assertTrue(templateText.contains("storeFile="))
        assertTrue(templateText.contains("storePassword="))
        assertTrue(templateText.contains("keyAlias="))
        assertTrue(templateText.contains("keyPassword="))

        val gitignoreText = File(androidRoot, ".gitignore").readText()
        assertTrue(gitignoreText.contains("keystore.properties"))
        assertTrue(gitignoreText.contains("*.jks"))
        assertTrue(gitignoreText.contains("*.keystore"))
        assertTrue(gitignoreText.contains("*.p12"))

        val buildGradle = File(appDir, "build.gradle.kts").readText()
        assertTrue(buildGradle.contains("enableV2Signing = true"))
        assertTrue(buildGradle.contains("enableV3Signing = true"))
        assertTrue(buildGradle.contains("keystore.properties"))
        assertFalse(
            "Không được ghi cứng mật khẩu debug keystore trong build.gradle.kts",
            buildGradle.contains("androiddebugkey"),
        )
    }

    @Test
    fun test_imp_15_okhttp_connect_timeout_and_release_url_guard_configured() {
        val client = RetrofitClientFactory.createOkHttpClient(
            tokenProvider = { null },
            enableLogging = false,
        )
        assertTrue(
            "OkHttp connectTimeout phải >= 12s cho mạng 4G/5G gọi tới Cloud (IMP-15)",
            client.connectTimeoutMillis >= 12_000,
        )

        val buildGradle = File(resolveAppModuleDir(), "build.gradle.kts").readText()
        assertTrue(buildGradle.contains("validateReleaseApiBaseUrl"))
        assertTrue(buildGradle.contains("allowLocalRelease"))
        assertTrue(buildGradle.contains("preReleaseBuild"))
        assertTrue(buildGradle.contains("defaultScheme = \"https\""))
        assertTrue(buildGradle.contains("10.0.2.2"))
        assertTrue(buildGradle.contains("scheme != \"https\""))
    }
}

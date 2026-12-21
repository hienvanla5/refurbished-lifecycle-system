import org.gradle.api.DefaultTask
import org.gradle.api.GradleException
import org.gradle.api.provider.Property
import org.gradle.api.provider.ValueSource
import org.gradle.api.provider.ValueSourceParameters
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction
import java.net.Inet4Address
import java.net.InetAddress
import java.net.NetworkInterface
import java.net.URI
import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.ksp)
}

/**
 * Dùng Gradle ValueSource để danh sách IP LAN của máy tính luôn được làm mới mỗi lần build,
 * chấp nhận mọi IPv4 unicast trên card vật lý (kể cả dải mạng trường/cơ quan như 172.172.x.x
 * hoặc CGNAT 100.64.x.x vốn bị `InetAddress.isSiteLocalAddress` bỏ qua).
 */
abstract class DevLanNetworkInfoValueSource : ValueSource<String, ValueSourceParameters.None> {
    override fun obtain(): String {
        val virtualKeywords = listOf(
            "vmware", "vmnet", "virtual", "vethernet", "hyper-v",
            "wsl", "docker", "vbox", "loopback", "tap-", "tap ", "tun",
            "openvpn", "zerotier", "tailscale", "wireguard", "nordlynx",
            "bluetooth", "radmin", "hamachi", "npcap", "meta",
        )
        data class Candidate(val priority: Int, val ipPriority: Int, val ip: String)
        val candidates = mutableListOf<Candidate>()

        val interfaces = runCatching { NetworkInterface.getNetworkInterfaces() }.getOrNull()
        if (interfaces != null) {
            while (interfaces.hasMoreElements()) {
                val nic = interfaces.nextElement()
                val isUsable = runCatching {
                    nic.isUp && !nic.isLoopback && !nic.isVirtual && !nic.isPointToPoint
                }.getOrDefault(false)
                if (!isUsable) continue
                val label = "${nic.name.orEmpty()} ${nic.displayName.orEmpty()}".lowercase()
                if (virtualKeywords.any { label.contains(it) }) continue

                val nicPriority = when {
                    label.contains("wlan") || label.contains("wi-fi") || label.contains("wifi") -> 0
                    label.contains("eth") || label.contains("en") || label.contains("ethernet") -> 1
                    else -> 2
                }

                val addrs = nic.inetAddresses
                while (addrs.hasMoreElements()) {
                    val addr = addrs.nextElement()
                    if (
                        addr is Inet4Address &&
                        !addr.isLoopbackAddress &&
                        !addr.isLinkLocalAddress &&
                        !addr.isMulticastAddress &&
                        !addr.isAnyLocalAddress
                    ) {
                        val host = addr.hostAddress ?: continue
                        val octets = host.split('.').mapNotNull { it.toIntOrNull() }
                        if (octets.size != 4) continue
                        val ipPriority = when {
                            octets[0] == 192 && octets[1] == 168 -> 0
                            octets[0] == 10 -> 1
                            octets[0] == 172 && octets[1] in 16..31 -> 2
                            octets[0] == 100 && octets[1] in 64..127 -> 3
                            else -> 4
                        }
                        candidates += Candidate(nicPriority, ipPriority, host)
                    }
                }
            }
        }

        val orderedUrls = candidates
            .sortedWith(compareBy<Candidate> { it.priority }.thenBy { it.ipPriority }.thenBy { it.ip })
            .map { "http://${it.ip}:8000/" }
            .distinct()
            .take(4)

        val hostName = runCatching { InetAddress.getLocalHost().hostName }
            .getOrNull()
            ?.trim()
            ?.takeIf { it.isNotEmpty() && !it.equals("localhost", ignoreCase = true) }
            .orEmpty()

        return "${orderedUrls.joinToString(",")}|$hostName"
    }
}

fun resolveConfiguredApiBaseUrl(
    defaultScheme: String = "http",
    fallbackUrl: String = "http://10.0.2.2:8000/",
): String {
    val localPropsText = providers.fileContents(
        rootProject.layout.projectDirectory.file("local.properties"),
    ).asText.orNull
    val localProps = Properties().apply {
        if (!localPropsText.isNullOrBlank()) {
            load(localPropsText.reader())
        }
    }
    val raw = providers.gradleProperty("apiBaseUrl").orNull
        ?: localProps.getProperty("apiBaseUrl")
        ?: fallbackUrl
    val trimmed = raw.trim().ifEmpty { fallbackUrl }
    val withScheme = if (trimmed.startsWith("http://", ignoreCase = true) ||
        trimmed.startsWith("https://", ignoreCase = true)
    ) {
        trimmed
    } else {
        "$defaultScheme://$trimmed"
    }
    return if (withScheme.endsWith("/")) withScheme else "$withScheme/"
}

abstract class VerifyReleaseApiUrlTask : DefaultTask() {
    @get:Input
    abstract val apiBaseUrl: Property<String>

    @get:Input
    abstract val allowLocalRelease: Property<Boolean>

    @TaskAction
    fun verify() {
        validateReleaseApiBaseUrl(
            url = apiBaseUrl.get(),
            allowLocalRelease = allowLocalRelease.get(),
        )
    }

    companion object {
        fun validateReleaseApiBaseUrl(url: String, allowLocalRelease: Boolean) {
            val parsed = runCatching { URI(url.trim()) }.getOrNull()
                ?: throw GradleException(
                    "apiBaseUrl không hợp lệ cho bản Release: '$url'. Ví dụ đúng: -PapiBaseUrl=https://api.ten-mien.com/",
                )
            val scheme = parsed.scheme?.lowercase().orEmpty()
            val host = parsed.host?.lowercase()?.trim().orEmpty()
            if (host.isEmpty()) {
                throw GradleException(
                    "apiBaseUrl thiếu tên miền hợp lệ cho bản Release: '$url'. Truyền qua -PapiBaseUrl=https://<domain>/",
                )
            }
            if (allowLocalRelease) return

            val localHosts = setOf("localhost", "127.0.0.1", "10.0.2.2", "0.0.0.0")
            if (scheme != "https") {
                throw GradleException(
                    "Bản Release bắt buộc dùng HTTPS thay vì '$url' (IMP-15). " +
                        "Truyền -PapiBaseUrl=https://<domain>/ (hoặc thêm -PallowLocalRelease=true nếu chỉ kiểm thử cục bộ).",
                )
            }
            if (host in localHosts || host.endsWith(".localhost")) {
                throw GradleException(
                    "Bản Release không được trỏ về máy chủ cục bộ '$url' (IMP-15). " +
                        "Truyền -PapiBaseUrl=https://<domain>/ (hoặc thêm -PallowLocalRelease=true nếu chỉ kiểm thử cục bộ).",
                )
            }
        }
    }
}

android {
    namespace = "com.hienvla05.deviceinspection"
    compileSdk {
        version = release(37)
    }

    defaultConfig {
        applicationId = "com.hienvla05.deviceinspection"
        minSdk = 26
        targetSdk = 37
        versionCode = 1
        versionName = "1.0"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"

        val apiBaseUrl = resolveConfiguredApiBaseUrl()
        buildConfigField("String", "API_BASE_URL", "\"$apiBaseUrl\"")
        buildConfigField("String", "DEV_LAN_URL", "\"\"")
        buildConfigField("String", "DEV_LAN_CANDIDATES", "\"\"")
        buildConfigField("String", "DEV_PC_HOSTNAME", "\"\"")
    }

    val keystorePropsText = providers.fileContents(
        rootProject.layout.projectDirectory.file("keystore.properties"),
    ).asText.orNull
    val keystoreProps = Properties().apply {
        if (!keystorePropsText.isNullOrBlank()) {
            load(keystorePropsText.reader())
        }
    }
    val releaseStoreFilePath = providers.environmentVariable("ANDROID_KEYSTORE_PATH").orNull
        ?: keystoreProps.getProperty("storeFile")
    val releaseStorePassword = providers.environmentVariable("ANDROID_KEYSTORE_PASSWORD").orNull
        ?: keystoreProps.getProperty("storePassword")
    val releaseKeyAlias = providers.environmentVariable("ANDROID_KEY_ALIAS").orNull
        ?: keystoreProps.getProperty("keyAlias")
    val releaseKeyPassword = providers.environmentVariable("ANDROID_KEY_PASSWORD").orNull
        ?: keystoreProps.getProperty("keyPassword")
    val resolvedKeystoreFile = releaseStoreFilePath
        ?.trim()
        ?.takeIf { it.isNotEmpty() }
        ?.let { path -> rootProject.file(path).takeIf { it.isFile } }
    val hasReleaseSigning = resolvedKeystoreFile != null &&
        !releaseStorePassword.isNullOrBlank() &&
        !releaseKeyAlias.isNullOrBlank() &&
        !releaseKeyPassword.isNullOrBlank()

    if (hasReleaseSigning) {
        signingConfigs {
            create("release") {
                storeFile = resolvedKeystoreFile
                storePassword = releaseStorePassword
                keyAlias = releaseKeyAlias
                keyPassword = releaseKeyPassword
                enableV2Signing = true
                enableV3Signing = true
            }
        }
    }

    buildTypes {
        debug {
            val rawInfo = providers.of(DevLanNetworkInfoValueSource::class) {}.get()
            val parts = rawInfo.split("|", limit = 2)
            val candidatesCsv = parts.getOrElse(0) { "" }
            val primaryLanUrl = candidatesCsv.split(",").firstOrNull { it.isNotBlank() }.orEmpty()
            val pcHostname = parts.getOrElse(1) { "" }
                .replace("\"", "")
                .replace("\\", "")
            buildConfigField("String", "DEV_LAN_URL", "\"$primaryLanUrl\"")
            buildConfigField("String", "DEV_LAN_CANDIDATES", "\"$candidatesCsv\"")
            buildConfigField("String", "DEV_PC_HOSTNAME", "\"$pcHostname\"")
        }
        release {
            val allowLocalReleaseFlag = providers.gradleProperty("allowLocalRelease")
                .orNull
                ?.equals("true", ignoreCase = true) == true
            val releaseApiBaseUrl = resolveConfiguredApiBaseUrl(
                defaultScheme = "https",
                fallbackUrl = "http://10.0.2.2:8000/",
            )
            buildConfigField("String", "API_BASE_URL", "\"$releaseApiBaseUrl\"")
            // AGP 9 full-app R8 optimization: enables code shrinking, obfuscation,
            // resource shrinking and merges app/src/main/keepRules/rules.keep (AND-018).
            optimization {
                enable = true
            }
            if (hasReleaseSigning) {
                signingConfig = signingConfigs.getByName("release")
            }
            // Kiểm tra chặn HTTP / 10.0.2.2 / localhost qua Task có Input rõ ràng (tương thích Gradle 9 Configuration Cache — IMP-15)
            val verifyReleaseUrlTask = tasks.register<VerifyReleaseApiUrlTask>("verifyReleaseApiBaseUrl") {
                apiBaseUrl.set(releaseApiBaseUrl)
                allowLocalRelease.set(allowLocalReleaseFlag)
            }
            tasks.matching { it.name == "preReleaseBuild" }.configureEach {
                dependsOn(verifyReleaseUrlTask)
            }
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
}

dependencies {
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.material.icons.extended)
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.graphics)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.navigation.compose)
    implementation(libs.androidx.datastore.preferences)

    // CameraX & ML Kit (AND-004 -> AND-008/AND-009)
    implementation(libs.androidx.camera.core)
    implementation(libs.androidx.camera.camera2)
    implementation(libs.androidx.camera.lifecycle)
    implementation(libs.androidx.camera.view)
    implementation(libs.google.mlkit.barcode.scanning)
    implementation(libs.google.mlkit.text.recognition)

    // Room DB & WorkManager (AND-004 -> AND-012/AND-013)
    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)
    ksp(libs.androidx.room.compiler)
    implementation(libs.androidx.work.runtime.ktx)

    // Networking, JSON & Image Loading (AND-004/AND-005)
    implementation(libs.retrofit.core)
    implementation(libs.retrofit.converter.gson)
    implementation(libs.okhttp.core)
    implementation(libs.okhttp.logging.interceptor)
    implementation(libs.coil.compose)
    implementation(libs.kotlinx.coroutines.android)

    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(libs.okhttp.mockwebserver)

    androidTestImplementation(platform(libs.androidx.compose.bom))
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
    androidTestImplementation(libs.androidx.espresso.core)
    androidTestImplementation(libs.androidx.junit)
    androidTestImplementation(libs.kotlinx.coroutines.test)
    androidTestImplementation(libs.okhttp.mockwebserver)
    debugImplementation(libs.androidx.compose.ui.test.manifest)
    debugImplementation(libs.androidx.compose.ui.tooling)
}

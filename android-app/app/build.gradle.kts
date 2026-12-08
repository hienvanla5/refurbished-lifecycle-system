import org.gradle.api.provider.ValueSource
import org.gradle.api.provider.ValueSourceParameters
import java.net.Inet4Address
import java.net.NetworkInterface
import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.ksp)
}

/**
 * Dùng Gradle ValueSource để IP LAN của máy tính luôn được kiểm tra lại mỗi lần build,
 * tránh việc Configuration Cache giữ cứng IP cũ khi DHCP đổi địa chỉ Wi-Fi.
 */
abstract class DevLanApiUrlValueSource : ValueSource<String, ValueSourceParameters.None> {
    override fun obtain(): String {
        val virtualKeywords = listOf(
            "vmware", "vmnet", "virtual", "vethernet", "hyper-v",
            "wsl", "docker", "vbox", "loopback", "tap-", "tap ", "tun",
            "openvpn", "zerotier", "tailscale", "wireguard", "nordlynx",
            "bluetooth", "radmin", "hamachi",
        )
        data class Candidate(val priority: Int, val ipPriority: Int, val ip: String)
        val candidates = mutableListOf<Candidate>()

        val interfaces = runCatching { NetworkInterface.getNetworkInterfaces() }.getOrNull()
            ?: return ""
        while (interfaces.hasMoreElements()) {
            val nic = interfaces.nextElement()
            val isUsable = runCatching { nic.isUp && !nic.isLoopback && !nic.isVirtual }.getOrDefault(false)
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
                if (addr is Inet4Address && !addr.isLoopbackAddress && addr.isSiteLocalAddress) {
                    val host = addr.hostAddress ?: continue
                    val ipPriority = when {
                        host.startsWith("192.168.") -> 0
                        host.startsWith("10.") -> 1
                        else -> 2
                    }
                    candidates += Candidate(nicPriority, ipPriority, host)
                }
            }
        }

        val best = candidates.minWithOrNull(compareBy<Candidate> { it.priority }.thenBy { it.ipPriority })
        return best?.let { "http://${it.ip}:8000/" }.orEmpty()
    }
}

fun resolveConfiguredApiBaseUrl(): String {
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
        ?: "http://10.0.2.2:8000/"
    val trimmed = raw.trim().ifEmpty { "http://10.0.2.2:8000/" }
    val withScheme = if (trimmed.startsWith("http://", ignoreCase = true) ||
        trimmed.startsWith("https://", ignoreCase = true)
    ) {
        trimmed
    } else {
        "http://$trimmed"
    }
    return if (withScheme.endsWith("/")) withScheme else "$withScheme/"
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
    }

    buildTypes {
        debug {
            val detectedLanUrl = providers.of(DevLanApiUrlValueSource::class) {}.get()
            buildConfigField("String", "DEV_LAN_URL", "\"$detectedLanUrl\"")
        }
        release {
            optimization {
                enable = true
                packageScope = setOf("androidx.**", "kotlin.**", "kotlinx.**")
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
    debugImplementation(libs.androidx.compose.ui.test.manifest)
    debugImplementation(libs.androidx.compose.ui.tooling)
}

package com.hienvla05.deviceinspection.data.local

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.hienvla05.deviceinspection.BuildConfig
import com.hienvla05.deviceinspection.data.remote.dto.AuthenticatedUserDto
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map

private val Context.authDataStore: DataStore<Preferences> by preferencesDataStore(
    name = "refurbcheck_auth_prefs",
)

interface TokenStorage {
    val accessTokenFlow: Flow<String?>
    val currentUserFlow: Flow<AuthenticatedUserDto?>
    val baseUrlFlow: Flow<String>

    suspend fun getAccessToken(): String?
    suspend fun getStoredUser(): AuthenticatedUserDto?
    suspend fun getBaseUrl(): String
    suspend fun getRecentServerUrls(): List<String> = emptyList()
    suspend fun saveSession(token: String, user: AuthenticatedUserDto)
    suspend fun saveBaseUrl(baseUrl: String, isCustomOverride: Boolean = false)
    suspend fun clearSession()
}

class DataStoreTokenStorage(
    private val context: Context,
    private val isPhysicalDeviceProvider: () -> Boolean = { !DeviceEnvironment.isEmulator() },
) : TokenStorage {

    override val accessTokenFlow: Flow<String?> =
        context.authDataStore.data.map { prefs -> prefs[KEY_ACCESS_TOKEN] }

    override val currentUserFlow: Flow<AuthenticatedUserDto?> =
        context.authDataStore.data.map { prefs -> readUser(prefs) }

    override val baseUrlFlow: Flow<String> =
        context.authDataStore.data.map { prefs ->
            resolveEffectiveBaseUrl(
                savedUrl = prefs[KEY_BASE_URL],
                isUserCustomUrl = prefs[KEY_USER_CUSTOM_BASE_URL] ?: false,
                isPhysicalDevice = isPhysicalDeviceProvider(),
            )
        }

    override suspend fun getAccessToken(): String? = accessTokenFlow.first()

    override suspend fun getStoredUser(): AuthenticatedUserDto? = currentUserFlow.first()

    override suspend fun getBaseUrl(): String = baseUrlFlow.first()

    override suspend fun getRecentServerUrls(): List<String> {
        val raw = context.authDataStore.data.first()[KEY_RECENT_BASE_URLS].orEmpty()
        return parseRecentServerUrls(raw)
    }

    override suspend fun saveSession(token: String, user: AuthenticatedUserDto) {
        context.authDataStore.edit { prefs ->
            prefs[KEY_ACCESS_TOKEN] = token
            prefs[KEY_USER_ID] = user.userId
            prefs[KEY_USERNAME] = user.username
            prefs[KEY_FULL_NAME] = user.fullName
            prefs[KEY_ROLE] = user.role
            prefs[KEY_IS_ACTIVE] = user.isActive
        }
    }

    override suspend fun saveBaseUrl(baseUrl: String, isCustomOverride: Boolean) {
        val fallback = resolveDefaultBaseUrl(isPhysicalDeviceProvider())
        val normalized = normalizeBaseUrl(baseUrl, fallback)
        val currentAutoLan = buildDevLanUrl()
        val markAsCustom = isCustomOverride && normalized != currentAutoLan
        context.authDataStore.edit { prefs ->
            prefs[KEY_BASE_URL] = normalized
            prefs[KEY_USER_CUSTOM_BASE_URL] = markAsCustom
            val updatedRecent = mergeRecentServerUrls(
                existingRaw = prefs[KEY_RECENT_BASE_URLS],
                newUrl = normalized,
            )
            prefs[KEY_RECENT_BASE_URLS] = updatedRecent.joinToString(",")
        }
    }

    override suspend fun clearSession() {
        context.authDataStore.edit { prefs ->
            prefs.remove(KEY_ACCESS_TOKEN)
            prefs.remove(KEY_USER_ID)
            prefs.remove(KEY_USERNAME)
            prefs.remove(KEY_FULL_NAME)
            prefs.remove(KEY_ROLE)
            prefs.remove(KEY_IS_ACTIVE)
        }
    }

    private fun readUser(prefs: Preferences): AuthenticatedUserDto? {
        val userId = prefs[KEY_USER_ID] ?: return null
        val username = prefs[KEY_USERNAME] ?: return null
        val role = prefs[KEY_ROLE] ?: return null
        return AuthenticatedUserDto(
            userId = userId,
            username = username,
            fullName = prefs[KEY_FULL_NAME] ?: username,
            role = role,
            isActive = prefs[KEY_IS_ACTIVE] ?: true,
        )
    }

    companion object {
        const val EMULATOR_LOOPBACK_URL = "http://10.0.2.2:8000/"
        const val PHYSICAL_ADB_REVERSE_URL = "http://127.0.0.1:8000/"

        private val KEY_ACCESS_TOKEN = stringPreferencesKey("access_token")
        private val KEY_USER_ID = stringPreferencesKey("user_id")
        private val KEY_USERNAME = stringPreferencesKey("username")
        private val KEY_FULL_NAME = stringPreferencesKey("full_name")
        private val KEY_ROLE = stringPreferencesKey("role")
        private val KEY_IS_ACTIVE = booleanPreferencesKey("is_active")
        private val KEY_BASE_URL = stringPreferencesKey("api_base_url")
        private val KEY_USER_CUSTOM_BASE_URL = booleanPreferencesKey("user_custom_base_url")
        private val KEY_RECENT_BASE_URLS = stringPreferencesKey("recent_api_base_urls")
        private const val MAX_RECENT_SERVER_URLS = 6

        fun buildDevLanUrl(): String {
            val raw = BuildConfig.DEV_LAN_URL.trim()
            return if (raw.isEmpty()) "" else normalizeBaseUrl(raw, "")
        }

        fun buildDevLanCandidateUrls(): List<String> {
            return buildList {
                val primary = buildDevLanUrl()
                if (primary.isNotBlank()) add(primary)
                BuildConfig.DEV_LAN_CANDIDATES
                    .split(',')
                    .map { it.trim() }
                    .filter { it.isNotEmpty() }
                    .map { normalizeBaseUrl(it, "") }
                    .filter { it.isNotBlank() && it !in this }
                    .forEach { add(it) }
            }
        }

        fun buildDevPcHostname(): String = BuildConfig.DEV_PC_HOSTNAME.trim()

        fun parseRecentServerUrls(raw: String?): List<String> {
            if (raw.isNullOrBlank()) return emptyList()
            return raw.split(',')
                .map { it.trim() }
                .filter { it.isNotEmpty() }
                .map { normalizeBaseUrl(it, "") }
                .filter { it.isNotBlank() }
                .distinct()
                .take(MAX_RECENT_SERVER_URLS)
        }

        fun mergeRecentServerUrls(existingRaw: String?, newUrl: String): List<String> {
            val normalizedNew = normalizeBaseUrl(newUrl, "")
            val existing = parseRecentServerUrls(existingRaw)
            if (normalizedNew.isBlank() || normalizedNew == EMULATOR_LOOPBACK_URL) {
                return existing
            }
            return buildList {
                add(normalizedNew)
                existing.filter { it != normalizedNew }.forEach { add(it) }
            }.take(MAX_RECENT_SERVER_URLS)
        }

        fun resolveDefaultBaseUrl(isPhysicalDevice: Boolean): String {
            val buildConfigured = normalizeBaseUrl(BuildConfig.API_BASE_URL, EMULATOR_LOOPBACK_URL)
            if (!isPhysicalDevice || buildConfigured != EMULATOR_LOOPBACK_URL) {
                return buildConfigured
            }
            // Máy thật qua Wireless Debugging ưu tiên IP LAN PC vừa build (không lo rớt adb reverse)
            return buildDevLanUrl().ifEmpty { PHYSICAL_ADB_REVERSE_URL }
        }

        fun resolveEffectiveBaseUrl(
            savedUrl: String?,
            isUserCustomUrl: Boolean,
            isPhysicalDevice: Boolean,
            isDebugBuild: Boolean = BuildConfig.DEBUG,
            currentAutoLanUrl: String = buildDevLanUrl(),
            fallbackUrl: String = resolveDefaultBaseUrl(isPhysicalDevice),
        ): String {
            val savedNormalized = savedUrl
                ?.trim()
                ?.takeIf { it.isNotEmpty() }
                ?.let { normalizeBaseUrl(it, fallbackUrl) }
                ?: return fallbackUrl

            if (isPhysicalDevice && savedNormalized == EMULATOR_LOOPBACK_URL) {
                return fallbackUrl
            }

            val normalizedCurrentAuto = currentAutoLanUrl
                .trim()
                .takeIf { it.isNotEmpty() }
                ?.let { normalizeBaseUrl(it, "") }

            if (
                isPhysicalDevice &&
                isDebugBuild &&
                !isUserCustomUrl &&
                !normalizedCurrentAuto.isNullOrBlank() &&
                isAutoManagedDevServerUrl(savedNormalized) &&
                savedNormalized != normalizedCurrentAuto
            ) {
                return normalizedCurrentAuto
            }

            return savedNormalized
        }

        /**
         * Nhận diện các URL thử nghiệm cục bộ được phép tự động cập nhật / failover ở bản debug
         * khi đổi mạng Wi-Fi (bao gồm cả dải IPv4 mạng trường/cơ quan như 172.172.x.x và *.local,
         * nhưng tuyệt đối không áp dụng cho domain thật hay HTTPS).
         */
        fun isAutoManagedDevServerUrl(rawUrl: String): Boolean {
            if (isLocalDevServerUrl(rawUrl)) return true
            val trimmed = rawUrl.trim()
            if (trimmed.isEmpty()) return false
            val normalized = normalizeBaseUrl(trimmed, "")
            val uri = runCatching { java.net.URI(normalized) }.getOrNull() ?: return false
            if (!uri.scheme.equals("http", ignoreCase = true)) return false
            val host = uri.host?.lowercase()?.trim().orEmpty()
            if (host.isEmpty()) return false
            if (host.endsWith(".local")) return true
            val parts = host.split('.')
            if (parts.size != 4) return false
            val octets = parts.map { it.toIntOrNull() ?: return false }
            return octets.all { it in 0..255 }
        }

        fun isLocalDevServerUrl(rawUrl: String): Boolean {
            val trimmed = rawUrl.trim()
            if (trimmed.isEmpty()) return false
            val normalized = normalizeBaseUrl(trimmed, "")
            val uri = runCatching { java.net.URI(normalized) }.getOrNull() ?: return false
            if (!uri.scheme.equals("http", ignoreCase = true)) return false
            val host = uri.host?.lowercase()?.trim().orEmpty()
            if (host.isEmpty()) return false
            if (host == "127.0.0.1" || host == "localhost" || host == "10.0.2.2") return true
            val parts = host.split('.')
            if (parts.size != 4) return false
            val octets = parts.map { it.toIntOrNull() ?: return false }
            if (octets.any { it !in 0..255 }) return false
            val (first, second) = octets
            return first == 10 ||
                (first == 192 && second == 168) ||
                (first == 172 && second in 16..31)
        }

        fun normalizeBaseUrl(
            rawUrl: String,
            fallbackUrl: String = BuildConfig.API_BASE_URL,
            isDebugBuild: Boolean = BuildConfig.DEBUG,
        ): String {
            val trimmed = rawUrl.trim().ifEmpty { fallbackUrl.trim() }
            if (trimmed.isEmpty()) return ""
            val defaultScheme = if (isDebugBuild) "http://" else "https://"
            val withScheme = if (
                trimmed.startsWith("http://", ignoreCase = true) ||
                trimmed.startsWith("https://", ignoreCase = true)
            ) {
                trimmed
            } else {
                "$defaultScheme$trimmed"
            }
            return if (withScheme.endsWith("/")) withScheme else "$withScheme/"
        }
    }
}

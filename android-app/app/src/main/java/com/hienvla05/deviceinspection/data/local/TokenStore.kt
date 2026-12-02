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
    suspend fun saveSession(token: String, user: AuthenticatedUserDto)
    suspend fun saveBaseUrl(baseUrl: String)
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
            val fallback = resolveDefaultBaseUrl(isPhysicalDeviceProvider())
            val saved = prefs[KEY_BASE_URL]
            when {
                saved.isNullOrBlank() -> fallback
                isPhysicalDeviceProvider() && normalizeBaseUrl(saved, fallback) == EMULATOR_LOOPBACK_URL -> fallback
                else -> normalizeBaseUrl(saved, fallback)
            }
        }

    override suspend fun getAccessToken(): String? = accessTokenFlow.first()

    override suspend fun getStoredUser(): AuthenticatedUserDto? = currentUserFlow.first()

    override suspend fun getBaseUrl(): String = baseUrlFlow.first()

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

    override suspend fun saveBaseUrl(baseUrl: String) {
        val fallback = resolveDefaultBaseUrl(isPhysicalDeviceProvider())
        context.authDataStore.edit { prefs ->
            prefs[KEY_BASE_URL] = normalizeBaseUrl(baseUrl, fallback)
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

        fun buildDevLanUrl(): String {
            val raw = BuildConfig.DEV_LAN_URL.trim()
            return if (raw.isEmpty()) "" else normalizeBaseUrl(raw, "")
        }

        fun resolveDefaultBaseUrl(isPhysicalDevice: Boolean): String {
            val buildConfigured = normalizeBaseUrl(BuildConfig.API_BASE_URL, EMULATOR_LOOPBACK_URL)
            if (!isPhysicalDevice || buildConfigured != EMULATOR_LOOPBACK_URL) {
                return buildConfigured
            }
            // Máy thật qua Wireless Debugging ưu tiên IP LAN PC vừa build (không lo rớt adb reverse)
            return buildDevLanUrl().ifEmpty { PHYSICAL_ADB_REVERSE_URL }
        }

        fun normalizeBaseUrl(
            rawUrl: String,
            fallbackUrl: String = BuildConfig.API_BASE_URL,
        ): String {
            val trimmed = rawUrl.trim().ifEmpty { fallbackUrl.trim() }
            if (trimmed.isEmpty()) return ""
            val withScheme = if (
                trimmed.startsWith("http://", ignoreCase = true) ||
                trimmed.startsWith("https://", ignoreCase = true)
            ) {
                trimmed
            } else {
                "http://$trimmed"
            }
            return if (withScheme.endsWith("/")) withScheme else "$withScheme/"
        }
    }
}

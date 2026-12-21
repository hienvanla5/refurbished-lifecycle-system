package com.hienvla05.deviceinspection.data.remote

import com.google.gson.Gson
import com.google.gson.GsonBuilder
import com.hienvla05.deviceinspection.BuildConfig
import com.hienvla05.deviceinspection.data.local.DataStoreTokenStorage
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

object RetrofitClientFactory {

    val sharedGson: Gson = GsonBuilder().create()

    fun createOkHttpClient(
        tokenProvider: suspend () -> String?,
        onUnauthorized: suspend () -> Unit = {},
        enableLogging: Boolean = BuildConfig.DEBUG,
    ): OkHttpClient {
        val builder = OkHttpClient.Builder()
            .connectTimeout(12, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .writeTimeout(15, TimeUnit.SECONDS)
            .addInterceptor(
                AuthInterceptor(
                    tokenProvider = tokenProvider,
                    onUnauthorized = onUnauthorized,
                ),
            )

        if (enableLogging) {
            val logging = HttpLoggingInterceptor().apply {
                level = HttpLoggingInterceptor.Level.BASIC
                redactHeader("Authorization")
            }
            builder.addInterceptor(logging)
        }
        return builder.build()
    }

    fun createApiService(
        baseUrl: String = BuildConfig.API_BASE_URL,
        tokenProvider: suspend () -> String?,
        onUnauthorized: suspend () -> Unit = {},
        enableLogging: Boolean = BuildConfig.DEBUG,
    ): InspectionApiService {
        val normalized = DataStoreTokenStorage.normalizeBaseUrl(baseUrl)
        val parsedUrl = normalized.toHttpUrlOrNull()
            ?: throw IllegalArgumentException("Địa chỉ máy chủ API không hợp lệ: $baseUrl")
        val okHttpClient = createOkHttpClient(
            tokenProvider = tokenProvider,
            onUnauthorized = onUnauthorized,
            enableLogging = enableLogging,
        )
        return Retrofit.Builder()
            .baseUrl(parsedUrl)
            .client(okHttpClient)
            .addConverterFactory(GsonConverterFactory.create(sharedGson))
            .build()
            .create(InspectionApiService::class.java)
    }
}

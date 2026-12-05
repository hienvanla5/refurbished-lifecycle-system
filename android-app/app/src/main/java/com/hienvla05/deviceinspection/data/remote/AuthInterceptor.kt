package com.hienvla05.deviceinspection.data.remote

import kotlinx.coroutines.runBlocking
import okhttp3.Interceptor
import okhttp3.Response

class AuthInterceptor(
    private val tokenProvider: suspend () -> String?,
    private val onUnauthorized: suspend () -> Unit = {},
) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val original = chain.request()
        val skipAuth = original.header(HEADER_NO_AUTH).equals("true", ignoreCase = true)

        val requestBuilder = original.newBuilder().removeHeader(HEADER_NO_AUTH)
        if (!skipAuth && original.header(HEADER_AUTHORIZATION).isNullOrBlank()) {
            val token = runBlocking { tokenProvider() }
            if (!token.isNullOrBlank()) {
                requestBuilder.header(HEADER_AUTHORIZATION, "Bearer $token")
            }
        }

        val response = chain.proceed(requestBuilder.build())
        if (response.code == 401 && !skipAuth) {
            runBlocking { onUnauthorized() }
        }
        return response
    }

    companion object {
        const val HEADER_NO_AUTH = "No-Auth"
        private const val HEADER_AUTHORIZATION = "Authorization"
    }
}

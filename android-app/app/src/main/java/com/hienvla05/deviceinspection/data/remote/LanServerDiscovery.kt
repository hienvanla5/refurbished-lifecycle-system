package com.hienvla05.deviceinspection.data.remote

import com.hienvla05.deviceinspection.data.local.DataStoreTokenStorage
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import java.net.HttpURLConnection
import java.net.Inet4Address
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.NetworkInterface
import java.net.Socket
import java.net.URL

interface ServerDiscoveryProvider {
    suspend fun discoverBackendUrl(
        excludeUrls: Set<String> = emptySet(),
        priorityUrls: List<String> = emptyList(),
    ): String?
}

object NoOpServerDiscoveryProvider : ServerDiscoveryProvider {
    override suspend fun discoverBackendUrl(
        excludeUrls: Set<String>,
        priorityUrls: List<String>,
    ): String? = null
}

/**
 * Tự động dò tìm máy chủ Backend (cổng 8000) trong mạng Wi-Fi / LAN hiện tại khi điện thoại
 * đổi Wi-Fi hoặc chạy APK trên thiết bị khác mà không cần build lại hay gõ IP thủ công.
 */
class LanServerDiscovery(
    private val pcHostnameProvider: () -> String = { DataStoreTokenStorage.buildDevPcHostname() },
    private val localIpv4Provider: () -> LocalIpv4Network? = { detectActiveWifiIpv4() },
    private val port: Int = DEFAULT_BACKEND_PORT,
    private val probeUrl: suspend (String) -> Boolean = { candidateUrl ->
        probeHealthEndpoint(candidateUrl)
    },
    private val tcpProbeHost: suspend (String, Int) -> Boolean = { host, targetPort ->
        isTcpPortOpen(host, targetPort)
    },
    private val resolveHostnameIp: suspend (String) -> String? = { hostname ->
        resolveMdnsIpv4(hostname)
    },
) : ServerDiscoveryProvider {

    data class LocalIpv4Network(
        val hostAddress: String,
        val prefixLength: Int,
    )

    override suspend fun discoverBackendUrl(
        excludeUrls: Set<String>,
        priorityUrls: List<String>,
    ): String? = withContext(Dispatchers.IO) {
        val normalizedExcluded = excludeUrls
            .map { DataStoreTokenStorage.normalizeBaseUrl(it, "") }
            .filter { it.isNotBlank() }
            .toSet()

        // Pha 1: Dò song song các ứng viên ưu tiên (IP gần đây, IP lúc build, 127.0.0.1, <PC>.local)
        val fastCandidates = buildList {
            priorityUrls
                .map { DataStoreTokenStorage.normalizeBaseUrl(it, "") }
                .filter { it.isNotBlank() && it !in normalizedExcluded && it !in this }
                .forEach { add(it) }

            val hostname = pcHostnameProvider().trim()
            if (hostname.isNotEmpty()) {
                val resolvedIp = withTimeoutOrNull(MDNS_RESOLVE_TIMEOUT_MS) {
                    resolveHostnameIp("$hostname.local")
                }
                if (!resolvedIp.isNullOrBlank()) {
                    val mdnsUrl = DataStoreTokenStorage.normalizeBaseUrl("http://$resolvedIp:$port/", "")
                    if (mdnsUrl.isNotBlank() && mdnsUrl !in normalizedExcluded && mdnsUrl !in this) {
                        add(mdnsUrl)
                    }
                }
            }

            if (DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL !in normalizedExcluded &&
                DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL !in this
            ) {
                add(DataStoreTokenStorage.PHYSICAL_ADB_REVERSE_URL)
            }
        }

        if (fastCandidates.isNotEmpty()) {
            val fastFound = probeUrlsInParallel(
                urls = fastCandidates,
                timeoutMs = FAST_PHASE_TIMEOUT_MS,
                maxConcurrency = 8,
            )
            if (fastFound != null) {
                return@withContext fastFound
            }
        }

        // Pha 2: Quét nhanh tối đa 254 IP quanh dải /24 hiện tại của điện thoại trên Wi-Fi
        val localNet = localIpv4Provider() ?: return@withContext null
        val subnetHosts = buildSubnetScanHosts(localNet.hostAddress, localNet.prefixLength)
            .filter { ip ->
                val url = "http://$ip:$port/"
                url !in normalizedExcluded && url !in fastCandidates
            }
        if (subnetHosts.isEmpty()) return@withContext null

        return@withContext withTimeoutOrNull(SUBNET_SCAN_TIMEOUT_MS) {
            val found = CompletableDeferred<String?>()
            val semaphore = Semaphore(MAX_SCAN_CONCURRENCY)
            coroutineScope {
                val jobs = subnetHosts.map { ip ->
                    launch {
                        if (found.isCompleted) return@launch
                        val matchedUrl = semaphore.withPermit {
                            if (found.isCompleted) return@withPermit null
                            if (!tcpProbeHost(ip, port)) return@withPermit null
                            val candidateUrl = "http://$ip:$port/"
                            if (probeUrl(candidateUrl)) candidateUrl else null
                        }
                        if (matchedUrl != null) {
                            found.complete(matchedUrl)
                        }
                    }
                }
                launch {
                    jobs.forEach { it.join() }
                    if (!found.isCompleted) {
                        found.complete(null)
                    }
                }
                val winner = found.await()
                jobs.forEach { it.cancel() }
                winner
            }
        }
    }

    private suspend fun probeUrlsInParallel(
        urls: List<String>,
        timeoutMs: Long,
        maxConcurrency: Int,
    ): String? = withTimeoutOrNull(timeoutMs) {
        val found = CompletableDeferred<String?>()
        val semaphore = Semaphore(maxConcurrency)
        coroutineScope {
            val jobs = urls.map { candidateUrl ->
                launch {
                    if (found.isCompleted) return@launch
                    val ok = semaphore.withPermit {
                        if (found.isCompleted) return@withPermit false
                        probeUrl(candidateUrl)
                    }
                    if (ok) {
                        found.complete(candidateUrl)
                    }
                }
            }
            launch {
                jobs.forEach { it.join() }
                if (!found.isCompleted) {
                    found.complete(null)
                }
            }
            val winner = found.await()
            jobs.forEach { it.cancel() }
            winner
        }
    }

    companion object {
        const val DEFAULT_BACKEND_PORT = 8000
        private const val MDNS_RESOLVE_TIMEOUT_MS = 650L
        private const val FAST_PHASE_TIMEOUT_MS = 1_800L
        private const val SUBNET_SCAN_TIMEOUT_MS = 3_800L
        private const val TCP_CONNECT_TIMEOUT_MS = 280
        private const val HEALTH_CONNECT_TIMEOUT_MS = 900
        private const val HEALTH_READ_TIMEOUT_MS = 1_100
        private const val MAX_SCAN_CONCURRENCY = 48

        /**
         * Sinh danh sách IPv4 ứng viên quanh dải /24 hiện tại của điện thoại (tối đa 254 host),
         * ưu tiên gateway (.1) và các IP liền kề để tìm thấy máy chủ nhanh nhất mà không làm quá tải mạng lớn (/19, /16).
         */
        fun buildSubnetScanHosts(localIp: String, prefixLength: Int): List<String> {
            val octets = localIp.trim().split('.').mapNotNull { it.toIntOrNull() }
            if (octets.size != 4 || octets.any { it !in 0..255 }) return emptyList()
            val prefix = "${octets[0]}.${octets[1]}.${octets[2]}"
            val selfLastOctet = octets[3]

            return buildList {
                // Ưu tiên gateway .1 trong /24 hiện tại (rất hay gặp khi PC phát hotspot)
                if (selfLastOctet != 1) {
                    add("$prefix.1")
                }
                // Nếu mạng rộng hơn /24 (vd /19, /16), thử thêm gateway .0.1 của mạng lớn
                if (prefixLength in 16..23 && octets[2] != 0) {
                    val networkThirdOctet = octets[2] and (0xFF shl (24 - prefixLength) and 0xFF)
                    val bigGateway = "${octets[0]}.${octets[1]}.$networkThirdOctet.1"
                    if (bigGateway != localIp && bigGateway !in this) {
                        add(bigGateway)
                    }
                }
                // Các IP gần điện thoại nhất mở rộng dần ra 2 phía trong /24
                for (delta in 1..254) {
                    val right = selfLastOctet + delta
                    if (right in 2..254) {
                        val candidate = "$prefix.$right"
                        if (candidate !in this) add(candidate)
                    }
                    val left = selfLastOctet - delta
                    if (left in 2..254) {
                        val candidate = "$prefix.$left"
                        if (candidate !in this) add(candidate)
                    }
                }
            }
        }

        fun detectActiveWifiIpv4(): LocalIpv4Network? {
            val interfaces = runCatching { NetworkInterface.getNetworkInterfaces() }.getOrNull()
                ?: return null
            var fallbackNet: LocalIpv4Network? = null
            while (interfaces.hasMoreElements()) {
                val nic = interfaces.nextElement()
                val usable = runCatching {
                    nic.isUp && !nic.isLoopback && !nic.isVirtual && !nic.isPointToPoint
                }.getOrDefault(false)
                if (!usable) continue
                val name = nic.name.orEmpty().lowercase()
                val isWifi = name.startsWith("wlan") || name.contains("wifi") || name.startsWith("ap")

                for (ifaceAddr in nic.interfaceAddresses) {
                    val addr = ifaceAddr.address
                    if (
                        addr is Inet4Address &&
                        !addr.isLoopbackAddress &&
                        !addr.isLinkLocalAddress &&
                        !addr.isMulticastAddress &&
                        !addr.isAnyLocalAddress
                    ) {
                        val host = addr.hostAddress ?: continue
                        val prefix = ifaceAddr.networkPrefixLength.toInt().coerceIn(8, 30)
                        val candidate = LocalIpv4Network(hostAddress = host, prefixLength = prefix)
                        if (isWifi) {
                            return candidate
                        }
                        if (fallbackNet == null) {
                            fallbackNet = candidate
                        }
                    }
                }
            }
            return fallbackNet
        }

        private fun resolveMdnsIpv4(hostname: String): String? {
            return runCatching {
                InetAddress.getAllByName(hostname)
                    .firstOrNull { addr ->
                        addr is Inet4Address &&
                            !addr.isLoopbackAddress &&
                            !addr.isLinkLocalAddress &&
                            !addr.isMulticastAddress
                    }
                    ?.hostAddress
            }.getOrNull()
        }

        private fun isTcpPortOpen(host: String, port: Int): Boolean {
            return runCatching {
                Socket().use { socket ->
                    socket.connect(InetSocketAddress(host, port), TCP_CONNECT_TIMEOUT_MS)
                    true
                }
            }.getOrDefault(false)
        }

        fun probeHealthEndpoint(baseUrl: String): Boolean {
            val normalized = DataStoreTokenStorage.normalizeBaseUrl(baseUrl, "")
            if (normalized.isBlank()) return false
            return runCatching {
                val url = URL("${normalized}api/v1/health")
                val conn = (url.openConnection() as HttpURLConnection).apply {
                    requestMethod = "GET"
                    connectTimeout = HEALTH_CONNECT_TIMEOUT_MS
                    readTimeout = HEALTH_READ_TIMEOUT_MS
                    instanceFollowRedirects = false
                }
                try {
                    if (conn.responseCode != HttpURLConnection.HTTP_OK) return@runCatching false
                    val body = conn.inputStream.bufferedReader().use { it.readText() }
                    isExpectedBackendHealthBody(body)
                } finally {
                    conn.disconnect()
                }
            }.getOrDefault(false)
        }

        fun isExpectedBackendHealthBody(body: String): Boolean {
            if (body.isBlank()) return false
            val compact = body.replace(" ", "")
            val hasEnvelopeSuccess = compact.contains("\"success\":true")
            val hasStatusOk = compact.contains("\"status\":\"ok\"")
            val hasAppSignature = body.contains("Refurbished Device Lifecycle", ignoreCase = true) ||
                body.contains("RefurbCheck", ignoreCase = true) ||
                body.contains("\"app_name\"", ignoreCase = true)
            return hasEnvelopeSuccess && hasStatusOk && hasAppSignature
        }
    }
}

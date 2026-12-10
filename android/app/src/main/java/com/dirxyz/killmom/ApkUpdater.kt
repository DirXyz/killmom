package com.dirxyz.killmom

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.provider.Settings
import androidx.core.content.FileProvider
import kotlinx.coroutines.*
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.Inet4Address
import java.net.Inet6Address
import java.net.InetAddress
import java.net.URL

class ApkUpdater(
    private val context: Context,
    private val dispatchJs: (String) -> Unit
) {
    companion object {
        private const val KEY_MIRROR_PREFIX = "github_mirror_prefix"
        private const val KEY_PENDING_APK_PATH = "pending_apk_path"
        private const val MAX_REDIRECT_HOPS = 8
        private const val PROGRESS_THROTTLE_MS = 250L
        private val TAG_FROM_URL_REGEX = Regex("/releases/tag/([^/?#]+)")
        private val ALLOWED_RAW_PREFIXES = listOf(
            "https://github.com/${BuildConfig.GITHUB_REPO}/releases/download/",
            "https://objects.githubusercontent.com/"
        )
        private val ALLOWED_RAW_HOSTS = setOf("github.com", "objects.githubusercontent.com")
    }

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val mainHandler = Handler(Looper.getMainLooper())
    private val prefs = context.getSharedPreferences("killmom_prefs", Context.MODE_PRIVATE)
    private val downloadLock = Any()

    @Volatile
    private var downloadJob: Job? = null

    @Volatile
    private var downloadStatusJson: String = JSONObject().apply {
        put("status", "idle")
        put("percent", 0)
        put("downloaded_bytes", 0L)
        put("total_bytes", 0L)
        put("file_path", JSONObject.NULL)
        put("error", JSONObject.NULL)
    }.toString()

    @Volatile
    private var downloadedApkFile: File? = null

    init {
        restorePendingApkIfValid()
    }

    @Suppress("DEPRECATION")
    private fun restorePendingApkIfValid() {
        val savedPath = prefs.getString(KEY_PENDING_APK_PATH, null) ?: return
        val file = File(savedPath)
        if (!file.exists() || !file.isFile) {
            prefs.edit().remove(KEY_PENDING_APK_PATH).apply()
            return
        }
        try {
            val pkgInfo = context.packageManager.getPackageArchiveInfo(file.absolutePath, 0)
            if (pkgInfo == null || pkgInfo.packageName != context.packageName) {
                file.delete()
                prefs.edit().remove(KEY_PENDING_APK_PATH).apply()
                return
            }
            val pkgVersionCode = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                pkgInfo.longVersionCode
            } else {
                pkgInfo.versionCode.toLong()
            }
            if (pkgVersionCode <= BuildConfig.VERSION_CODE.toLong()) {
                file.delete()
                prefs.edit().remove(KEY_PENDING_APK_PATH).apply()
                return
            }
            downloadedApkFile = file
            val sz = file.length()
            updateDownloadState("ready", 100, sz, sz, file.absolutePath, null)
        } catch (_: Exception) {
            // Keep persisted path for applyPendingApk fallback check
        }
    }

    fun getMirrorPrefix(): String = prefs.getString(KEY_MIRROR_PREFIX, "") ?: ""

    fun setMirrorPrefix(prefix: String) {
        prefs.edit().putString(KEY_MIRROR_PREFIX, prefix.trim()).apply()
    }

    fun getStatusJson(): String = downloadStatusJson

    private fun resolveMirror(mirrorOverride: String?): String {
        return if (mirrorOverride == null) getMirrorPrefix() else mirrorOverride.trim()
    }

    private fun applyMirror(rawUrl: String, mirror: String): String {
        val cleanMirror = mirror.trim()
        if (cleanMirror.isEmpty()) return rawUrl
        val normalized = if (cleanMirror.endsWith("/")) cleanMirror else "$cleanMirror/"
        return normalized + rawUrl
    }

    private fun isPrivateOrLocalHost(rawHost: String): Boolean {
        val host = rawHost.trim().lowercase().trimEnd('.').removePrefix("[").removeSuffix("]")
        if (host.isEmpty() || host == "localhost" || host.endsWith(".localhost") || host == "localhost.localdomain") {
            return true
        }
        val isIpLiteral = host.matches(Regex("^\\d+\\.\\d+\\.\\d+\\.\\d+$")) || host.contains(":")
        if (!isIpLiteral) return false
        return try {
            val addr = InetAddress.getByName(host)
            if (addr.isAnyLocalAddress || addr.isLoopbackAddress || addr.isLinkLocalAddress ||
                addr.isSiteLocalAddress || addr.isMulticastAddress
            ) {
                return true
            }
            if (addr is Inet4Address) {
                val b = addr.address
                val b0 = b[0].toInt() and 0xFF
                val b1 = b[1].toInt() and 0xFF
                // 100.64.0.0/10 (CGNAT), 0.0.0.0/8, 192.0.0.0/24, 198.18.0.0/15
                if (b0 == 0 || (b0 == 100 && b1 in 64..127) || (b0 == 198 && (b1 == 18 || b1 == 19))) {
                    return true
                }
            } else if (addr is Inet6Address) {
                val b0 = addr.address[0].toInt() and 0xFF
                // fc00::/7 Unique Local Addresses
                if ((b0 and 0xFE) == 0xFC) return true
            }
            false
        } catch (_: Exception) {
            true
        }
    }

    private fun isValidMirrorPrefix(mirror: String): Boolean {
        val clean = mirror.trim()
        if (clean.isEmpty()) return true
        if (clean.any { it.isWhitespace() }) return false
        return try {
            val url = URL(clean)
            val proto = url.protocol.lowercase()
            if (proto != "https" && proto != "http") return false
            if (!url.userInfo.isNullOrEmpty()) return false
            !isPrivateOrLocalHost(url.host)
        } catch (_: Exception) {
            false
        }
    }

    private fun isAllowedRawDownloadUrl(rawUrl: String): Boolean {
        val clean = rawUrl.trim()
        if (clean.isEmpty() || clean.any { it.isWhitespace() }) return false
        return try {
            val url = URL(clean)
            if (!url.protocol.equals("https", ignoreCase = true)) return false
            if (!url.userInfo.isNullOrEmpty()) return false
            if (url.host.lowercase() !in ALLOWED_RAW_HOSTS) return false
            ALLOWED_RAW_PREFIXES.any { clean.startsWith(it) }
        } catch (_: Exception) {
            false
        }
    }

    private fun parseSemVer(ver: String): Triple<Int, Int, Int>? {
        val match = Regex("^[vV]?(\\d+)\\.(\\d+)\\.(\\d+)").find(ver.trim()) ?: return null
        return Triple(
            match.groupValues[1].toInt(),
            match.groupValues[2].toInt(),
            match.groupValues[3].toInt()
        )
    }

    private fun isNewer(latest: String, current: String): Boolean {
        val l = parseSemVer(latest) ?: return false
        val c = parseSemVer(current) ?: return false
        if (l.first != c.first) return l.first > c.first
        if (l.second != c.second) return l.second > c.second
        return l.third > c.third
    }

    private fun checkLatestViaRedirect(mirror: String): JSONObject? {
        val safeMirror = if (isValidMirrorPrefix(mirror)) mirror else ""
        val latestUrl = "https://github.com/${BuildConfig.GITHUB_REPO}/releases/latest"
        var currentUrl = applyMirror(latestUrl, safeMirror)
        var tagName = ""

        for (hop in 0 until 6) {
            var conn: HttpURLConnection? = null
            try {
                conn = (URL(currentUrl).openConnection() as HttpURLConnection).apply {
                    instanceFollowRedirects = false
                    connectTimeout = 10000
                    readTimeout = 12000
                    setRequestProperty("User-Agent", "KillMom-Android/${BuildConfig.VERSION_NAME}")
                    setRequestProperty("Accept", "text/html,application/xhtml+xml,*/*;q=0.8")
                }
                val code = conn.responseCode
                val loc = conn.getHeaderField("Location")
                if (code in listOf(301, 302, 303, 307, 308) && !loc.isNullOrBlank()) {
                    val resolved = URL(URL(currentUrl), loc).toString()
                    val match = TAG_FROM_URL_REGEX.find(resolved)
                    if (match != null) {
                        tagName = match.groupValues[1]
                        break
                    }
                    currentUrl = resolved
                } else {
                    val finalUrl = conn.url?.toString() ?: currentUrl
                    val match = TAG_FROM_URL_REGEX.find(finalUrl)
                    if (match != null) {
                        tagName = match.groupValues[1]
                    }
                    break
                }
            } catch (_: Exception) {
                return null
            } finally {
                try {
                    conn?.disconnect()
                } catch (_: Exception) {
                }
            }
        }

        if (tagName.isBlank()) return null
        val latestVer = tagName.trimStart('v', 'V')
        val apkAsset = JSONObject().apply {
            put("name", "KillMom-android.apk")
            put("size", 0L)
            put("download_url", "https://github.com/${BuildConfig.GITHUB_REPO}/releases/download/$tagName/KillMom-android.apk")
        }
        return JSONObject().apply {
            put("ok", true)
            put("current_version", BuildConfig.VERSION_NAME)
            put("latest_version", latestVer)
            put("tag_name", tagName)
            put("has_update", isNewer(tagName, BuildConfig.VERSION_NAME))
            put("release_notes", "已通过 GitHub Releases 重定向通道检测到最新版本（无 API 限流降级）。")
            put("html_url", "https://github.com/${BuildConfig.GITHUB_REPO}/releases/tag/$tagName")
            put("asset", apkAsset)
            put("via_fallback", true)
        }
    }

    fun checkLatest(reqId: String, mirrorOverride: String?) {
        scope.launch {
            val out = JSONObject()
            val mirror = resolveMirror(mirrorOverride)
            val apiUrl = "https://api.github.com/repos/${BuildConfig.GITHUB_REPO}/releases/latest"
            var shouldFallback = false
            var conn: HttpURLConnection? = null
            try {
                conn = (URL(apiUrl).openConnection() as HttpURLConnection).apply {
                    connectTimeout = 10000
                    readTimeout = 12000
                    setRequestProperty("Accept", "application/vnd.github+json")
                    setRequestProperty("User-Agent", "KillMom-Android/${BuildConfig.VERSION_NAME}")
                }
                val code = conn.responseCode
                if (code == 403 || code == 429) {
                    val reset = conn.getHeaderField("X-RateLimit-Reset")
                    out.put("ok", false)
                    out.put("rate_limited", true)
                    out.put(
                        "error",
                        "GitHub API 触发限流（HTTP $code${if (reset != null) "，预计重置时间戳 $reset" else ""}），请稍后重试或配置加速镜像并手动前往 Releases 下载。"
                    )
                    shouldFallback = true
                } else if (code == 404) {
                    out.put("ok", true)
                    out.put("has_update", false)
                    out.put("latest_version", BuildConfig.VERSION_NAME)
                    out.put("tag_name", "v${BuildConfig.VERSION_NAME}")
                    out.put("release_notes", "仓库尚未发布任何 Release。")
                } else if (code !in 200..299) {
                    out.put("ok", false)
                    out.put("error", "GitHub 检查更新返回异常状态码 HTTP $code。")
                } else {
                    val body = conn.inputStream.bufferedReader(Charsets.UTF_8).readText()
                    val json = JSONObject(body)
                    val tagName = json.optString("tag_name", "")
                    val latestVer = tagName.trimStart('v', 'V')
                    val notes = json.optString("body", "")
                    val htmlUrl = json.optString("html_url", "https://github.com/${BuildConfig.GITHUB_REPO}/releases")

                    val assets = json.optJSONArray("assets") ?: JSONArray()
                    var apkAsset: JSONObject? = null
                    for (i in 0 until assets.length()) {
                        val a = assets.getJSONObject(i)
                        val name = a.optString("name", "")
                        if (name.lowercase().endsWith(".apk")) {
                            apkAsset = JSONObject().apply {
                                put("name", name)
                                put("size", a.optLong("size", 0L))
                                put("download_url", a.optString("browser_download_url", ""))
                            }
                            break
                        }
                    }

                    out.put("ok", true)
                    out.put("current_version", BuildConfig.VERSION_NAME)
                    out.put("latest_version", latestVer)
                    out.put("tag_name", tagName)
                    out.put("has_update", isNewer(tagName, BuildConfig.VERSION_NAME))
                    out.put("release_notes", notes)
                    out.put("html_url", htmlUrl)
                    out.put("asset", apkAsset ?: JSONObject.NULL)
                }
            } catch (e: Exception) {
                out.put("ok", false)
                out.put(
                    "error",
                    "检查更新超时或网络不可达（${e.message ?: "请检查网络"}），可尝试填写 GitHub 加速镜像重试。"
                )
                shouldFallback = true
            } finally {
                try {
                    conn?.disconnect()
                } catch (_: Exception) {
                }
            }

            val finalJson = if (shouldFallback) {
                checkLatestViaRedirect(mirror) ?: out
            } else {
                out
            }
            dispatchJs("window.__kmOnUpdateCheckResult(${JSONObject.quote(reqId)}, ${JSONObject.quote(finalJson.toString())});")
        }
    }

    private fun openConnectionFollowingRedirects(startUrl: String): HttpURLConnection {
        var currentUrl = startUrl
        for (hop in 0..MAX_REDIRECT_HOPS) {
            val conn = (URL(currentUrl).openConnection() as HttpURLConnection).apply {
                instanceFollowRedirects = false
                connectTimeout = 15000
                readTimeout = 30000
                setRequestProperty("User-Agent", "KillMom-Android/${BuildConfig.VERSION_NAME}")
            }
            val code = conn.responseCode
            if (code in listOf(301, 302, 303, 307, 308)) {
                val loc = conn.getHeaderField("Location")
                conn.disconnect()
                if (loc.isNullOrBlank()) {
                    throw IllegalStateException("重定向缺少 Location 头（HTTP $code）")
                }
                if (hop == MAX_REDIRECT_HOPS) {
                    throw IllegalStateException("重定向次数过多（超过 $MAX_REDIRECT_HOPS 次）")
                }
                val resolvedUrl = URL(URL(currentUrl), loc)
                val proto = resolvedUrl.protocol.lowercase()
                if ((proto != "https" && proto != "http") || isPrivateOrLocalHost(resolvedUrl.host)) {
                    throw IllegalStateException("重定向目标地址不安全")
                }
                currentUrl = resolvedUrl.toString()
                continue
            }
            return conn
        }
        throw IllegalStateException("重定向失败")
    }

    @Suppress("DEPRECATION")
    fun startDownload(
        downloadUrl: String,
        filename: String,
        mirrorOverride: String?,
        expectedSize: Long = 0L
    ): String {
        val mirror = resolveMirror(mirrorOverride)
        if (!isAllowedRawDownloadUrl(downloadUrl) || !isValidMirrorPrefix(mirror)) {
            return JSONObject().apply {
                put("ok", false)
                put("error", "不允许的更新包下载地址或镜像地址。")
            }.toString()
        }

        synchronized(downloadLock) {
            if (downloadJob?.isActive == true) {
                return JSONObject(downloadStatusJson).apply {
                    put("ok", true)
                }.toString()
            }

            val finalUrl = applyMirror(downloadUrl.trim(), mirror)
            val updatesDir = context.getExternalFilesDir("updates") ?: File(context.filesDir, "updates")
            if (!updatesDir.exists()) updatesDir.mkdirs()
            val rawName = File(filename.ifBlank { "KillMom-update.apk" }).name
            val safeName = rawName.replace(Regex("[^A-Za-z0-9._-]"), "_").trim('.')
                .ifBlank { "KillMom-update.apk" }
            val outFile = File(updatesDir, safeName)
            val partFile = File(updatesDir, "$safeName.part")
            val expSize = expectedSize.coerceAtLeast(0L)

            downloadedApkFile = null
            updateDownloadState("downloading", 0, 0L, expSize, outFile.absolutePath, null)

            downloadJob = scope.launch {
                var conn: HttpURLConnection? = null
                try {
                    if (partFile.exists()) partFile.delete()
                    conn = openConnectionFollowingRedirects(finalUrl)
                    val code = conn.responseCode
                    if (code !in 200..299) {
                        throw IllegalStateException("HTTP $code")
                    }
                    val contentType = (conn.contentType ?: "").lowercase()
                    if (contentType.contains("text/html")) {
                        throw IllegalStateException("镜像返回了网页拦截页（text/html）而非安装包，请更换镜像或直连 GitHub")
                    }

                    val headerTotal = conn.contentLengthLong.coerceAtLeast(0L)
                    val total = if (headerTotal > 0L) headerTotal else expSize
                    var downloaded = 0L
                    var lastNotifyMs = 0L
                    val buf = ByteArray(16 * 1024)

                    conn.inputStream.use { input ->
                        FileOutputStream(partFile).use { fos ->
                            while (true) {
                                val read = input.read(buf)
                                if (read <= 0) break
                                fos.write(buf, 0, read)
                                downloaded += read
                                val now = SystemClock.elapsedRealtime()
                                if (now - lastNotifyMs >= PROGRESS_THROTTLE_MS) {
                                    lastNotifyMs = now
                                    val pct = if (total > 0L) ((downloaded * 100) / total).toInt().coerceIn(0, 100) else 0
                                    updateDownloadState("downloading", pct, downloaded, total, outFile.absolutePath, null)
                                }
                            }
                            fos.flush()
                        }
                    }

                    if (headerTotal > 0L && downloaded != headerTotal) {
                        throw IllegalStateException("文件下载不完整（收到 $downloaded / $headerTotal 字节）")
                    }
                    if (expSize > 0L && downloaded != expSize) {
                        throw IllegalStateException("文件大小与发布清单不符（收到 $downloaded / 预期 $expSize 字节）")
                    }

                    val magic = ByteArray(4)
                    val magicRead = FileInputStream(partFile).use { it.read(magic) }
                    if (magicRead < 4 ||
                        magic[0] != 0x50.toByte() ||
                        magic[1] != 0x4B.toByte() ||
                        magic[2] != 0x03.toByte() ||
                        magic[3] != 0x04.toByte()
                    ) {
                        throw IllegalStateException("安装包校验失败：非有效的 APK/ZIP 文件")
                    }

                    val pkgInfo = context.packageManager.getPackageArchiveInfo(partFile.absolutePath, 0)
                        ?: throw IllegalStateException("安装包校验失败：无法解析 APK 元数据")
                    if (pkgInfo.packageName != context.packageName) {
                        throw IllegalStateException("安装包校验失败：包名不匹配（${pkgInfo.packageName}）")
                    }

                    if (outFile.exists()) outFile.delete()
                    if (!partFile.renameTo(outFile)) {
                        throw IllegalStateException("安装包重命名失败")
                    }

                    // Clean up old APKs & stale partial files
                    updatesDir.listFiles()?.forEach { old ->
                        if (old.absolutePath != outFile.absolutePath &&
                            (old.name.endsWith(".apk", ignoreCase = true) || old.name.endsWith(".part", ignoreCase = true))
                        ) {
                            old.delete()
                        }
                    }

                    downloadedApkFile = outFile
                    prefs.edit().putString(KEY_PENDING_APK_PATH, outFile.absolutePath).apply()
                    updateDownloadState("ready", 100, downloaded, total.coerceAtLeast(downloaded), outFile.absolutePath, null)
                } catch (e: Exception) {
                    if (partFile.exists()) partFile.delete()
                    updateDownloadState("error", 0, 0L, 0L, null, "下载 APK 失败：${e.message}")
                } finally {
                    try {
                        conn?.disconnect()
                    } catch (_: Exception) {
                    }
                }
            }

            return JSONObject(downloadStatusJson).apply {
                put("ok", true)
            }.toString()
        }
    }

    fun applyPendingApk(): String {
        val file = downloadedApkFile?.takeIf { it.exists() && it.isFile }
            ?: prefs.getString(KEY_PENDING_APK_PATH, null)
                ?.let { File(it) }
                ?.takeIf { it.exists() && it.isFile }
                ?.also { downloadedApkFile = it }
        val resp = JSONObject()
        if (file == null || !file.exists()) {
            prefs.edit().remove(KEY_PENDING_APK_PATH).apply()
            resp.put("ok", false)
            resp.put("error", "未找到已下载的 APK 安装包。")
            return resp.toString()
        }

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !context.packageManager.canRequestPackageInstalls()) {
            try {
                val intent = Intent(
                    Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                    Uri.parse("package:${context.packageName}")
                ).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                mainHandler.post {
                    try {
                        context.startActivity(intent)
                    } catch (_: Exception) {
                    }
                }
                resp.put("ok", false)
                resp.put("error", "请先在系统设置中开启“允许来自此来源的应用安装”，开启后返回再次点击安装。")
                return resp.toString()
            } catch (e: Exception) {
                resp.put("ok", false)
                resp.put("error", "无法打开未知来源安装权限页面：${e.message}")
                return resp.toString()
            }
        }

        return try {
            val uri = FileProvider.getUriForFile(
                context,
                "${context.packageName}.fileprovider",
                file
            )
            val installIntent = Intent(Intent.ACTION_VIEW).apply {
                setDataAndType(uri, "application/vnd.android.package-archive")
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }
            mainHandler.post {
                try {
                    context.startActivity(installIntent)
                } catch (_: Exception) {
                }
            }
            resp.put("ok", true)
            resp.put("message", "已调起系统 APK 安装界面。")
            resp.toString()
        } catch (e: Exception) {
            resp.put("ok", false)
            resp.put("error", "调起安装器失败：${e.message}")
            resp.toString()
        }
    }

    private fun updateDownloadState(
        status: String,
        percent: Int,
        downloaded: Long,
        total: Long,
        path: String?,
        error: String?
    ) {
        downloadStatusJson = JSONObject().apply {
            put("status", status)
            put("percent", percent)
            put("downloaded_bytes", downloaded)
            put("total_bytes", total)
            put("file_path", path ?: JSONObject.NULL)
            put("error", error ?: JSONObject.NULL)
        }.toString()
    }

    fun destroy() {
        synchronized(downloadLock) {
            downloadJob?.cancel()
            downloadJob = null
        }
        scope.cancel()
    }
}

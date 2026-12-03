package com.dirxyz.killmom

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.core.content.FileProvider
import kotlinx.coroutines.*
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL

class ApkUpdater(
    private val context: Context,
    private val dispatchJs: (String) -> Unit
) {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val prefs = context.getSharedPreferences("killmom_prefs", Context.MODE_PRIVATE)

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

    fun getMirrorPrefix(): String = prefs.getString("github_mirror_prefix", "") ?: ""

    fun setMirrorPrefix(prefix: String) {
        prefs.edit().putString("github_mirror_prefix", prefix.trim()).apply()
    }

    fun getStatusJson(): String = downloadStatusJson

    private fun applyMirror(rawUrl: String, mirror: String): String {
        val cleanMirror = mirror.trim()
        if (cleanMirror.isEmpty()) return rawUrl
        val normalized = if (cleanMirror.endsWith("/")) cleanMirror else "$cleanMirror/"
        return normalized + rawUrl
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

    fun checkLatest(reqId: String, mirrorOverride: String) {
        scope.launch {
            val out = JSONObject()
            val mirror = mirrorOverride.ifBlank { getMirrorPrefix() }
            val apiUrl = "https://api.github.com/repos/${BuildConfig.GITHUB_REPO}/releases/latest"
            try {
                val conn = (URL(apiUrl).openConnection() as HttpURLConnection).apply {
                    connectTimeout = 10000
                    readTimeout = 12000
                    setRequestProperty("Accept", "application/vnd.github+json")
                    setRequestProperty("User-Agent", "KillMom-Android/${BuildConfig.VERSION_NAME}")
                }
                val code = conn.responseCode
                if (code == 403 || code == 429) {
                    val reset = conn.getHeaderField("X-RateLimit-Reset")
                    out.put("ok", false)
                    out.put(
                        "error",
                        "GitHub API 触发限流（HTTP $code${if (reset != null) "，预计重置时间戳 $reset" else ""}），请稍后重试或配置加速镜像并手动前往 Releases 下载。"
                    )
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
                conn.disconnect()
            } catch (e: Exception) {
                out.put("ok", false)
                out.put(
                    "error",
                    "检查更新超时或网络不可达（${e.message ?: "请检查网络"}），可尝试填写 GitHub 加速镜像重试。"
                )
            }
            dispatchJs("window.__kmOnUpdateCheckResult(${JSONObject.quote(reqId)}, ${JSONObject.quote(out.toString())});")
        }
    }

    fun startDownload(downloadUrl: String, filename: String, mirrorOverride: String) {
        scope.launch {
            val mirror = mirrorOverride.ifBlank { getMirrorPrefix() }
            val finalUrl = applyMirror(downloadUrl, mirror)
            val updatesDir = context.getExternalFilesDir("updates") ?: File(context.filesDir, "updates")
            if (!updatesDir.exists()) updatesDir.mkdirs()
            val safeName = File(filename.ifBlank { "KillMom-update.apk" }).name
            val outFile = File(updatesDir, safeName)
            downloadedApkFile = null

            updateDownloadState("downloading", 0, 0L, 0L, null, null)
            try {
                val conn = (URL(finalUrl).openConnection() as HttpURLConnection).apply {
                    instanceFollowRedirects = true
                    connectTimeout = 15000
                    readTimeout = 30000
                    setRequestProperty("User-Agent", "KillMom-Android/${BuildConfig.VERSION_NAME}")
                }
                val code = conn.responseCode
                if (code !in 200..299) {
                    throw IllegalStateException("HTTP $code")
                }
                val total = conn.contentLengthLong.coerceAtLeast(0L)
                var downloaded = 0L
                val buf = ByteArray(16 * 1024)
                conn.inputStream.use { input ->
                    FileOutputStream(outFile).use { fos ->
                        while (true) {
                            val read = input.read(buf)
                            if (read <= 0) break
                            fos.write(buf, 0, read)
                            downloaded += read
                            val pct = if (total > 0) ((downloaded * 100) / total).toInt().coerceIn(0, 100) else 0
                            updateDownloadState("downloading", pct, downloaded, total, outFile.absolutePath, null)
                        }
                    }
                }
                conn.disconnect()
                downloadedApkFile = outFile
                updateDownloadState("ready", 100, downloaded, total.coerceAtLeast(downloaded), outFile.absolutePath, null)
            } catch (e: Exception) {
                updateDownloadState("error", 0, 0L, 0L, null, "下载 APK 失败：${e.message}")
            }
        }
    }

    fun applyPendingApk(): String {
        val file = downloadedApkFile
        val resp = JSONObject()
        if (file == null || !file.exists()) {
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
                context.startActivity(intent)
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
            context.startActivity(installIntent)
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
        scope.cancel()
    }
}

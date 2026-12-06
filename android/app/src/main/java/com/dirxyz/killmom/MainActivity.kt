package com.dirxyz.killmom

import android.Manifest
import android.annotation.SuppressLint
import android.content.pm.PackageManager
import android.os.Bundle
import android.webkit.*
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.webkit.WebViewAssetLoader
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import org.json.JSONObject
import java.util.concurrent.Executors

class MainActivity : AppCompatActivity() {

    private lateinit var webView: WebView
    private lateinit var tcpBridge: KmTcpBridge
    private lateinit var apkUpdater: ApkUpdater
    private val offlineExecutor = Executors.newSingleThreadExecutor()
    private var offlineGame: PyObject? = null
    private var pendingPermissionReq: PermissionRequest? = null

    private val audioPermLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        val req = pendingPermissionReq
        pendingPermissionReq = null
        if (req != null) {
            if (granted) {
                req.grant(req.resources)
            } else {
                req.deny()
            }
        }
    }

    inner class KillMomNativeBridge {
        @JavascriptInterface
        fun getAppInfo(): String {
            return JSONObject().apply {
                put("app_version", BuildConfig.VERSION_NAME)
                put("protocol_version", BuildConfig.PROTOCOL_VERSION)
                put("platform", "android")
                put("repo", BuildConfig.GITHUB_REPO)
                put("mirror_prefix", apkUpdater.getMirrorPrefix())
            }.toString()
        }

        @JavascriptInterface
        fun setMirrorPrefix(prefix: String) {
            apkUpdater.setMirrorPrefix(prefix)
        }

        @JavascriptInterface
        fun getClientConfig(): String {
            val prefs = getSharedPreferences("killmom_client_prefs", MODE_PRIVATE)
            return prefs.getString("config_json", "{}") ?: "{}"
        }

        @JavascriptInterface
        fun saveClientConfig(jsonStr: String) {
            val prefs = getSharedPreferences("killmom_client_prefs", MODE_PRIVATE)
            prefs.edit().putString("config_json", jsonStr).apply()
            try {
                val obj = JSONObject(jsonStr)
                if (obj.has("github_mirror_prefix")) {
                    apkUpdater.setMirrorPrefix(obj.optString("github_mirror_prefix", ""))
                }
            } catch (_: Exception) {
            }
        }

        @JavascriptInterface
        fun vibrate(durationMs: Long) {
            runOnUiThread {
                try {
                    window?.decorView?.performHapticFeedback(
                        android.view.HapticFeedbackConstants.KEYBOARD_TAP
                    )
                } catch (_: Exception) {
                }
            }
        }

        @JavascriptInterface
        fun tcpConnect(connId: String, host: String, port: Int) {
            tcpBridge.connect(connId, host, port)
        }

        @JavascriptInterface
        fun tcpSendText(connId: String, text: String) {
            tcpBridge.sendText(connId, text)
        }

        @JavascriptInterface
        fun tcpSendBinaryBase64(connId: String, b64: String) {
            tcpBridge.sendBinaryBase64(connId, b64)
        }

        @JavascriptInterface
        fun tcpClose(connId: String) {
            tcpBridge.close(connId)
        }

        @JavascriptInterface
        fun tcpProbe(reqId: String, host: String, port: Int) {
            tcpBridge.probe(reqId, host, port)
        }

        @JavascriptInterface
        fun offlineRequest(requestId: Int, payload: String) {
            offlineExecutor.execute {
                val response = try {
                    val game = offlineGame ?: run {
                        synchronized(Python::class.java) {
                            if (!Python.isStarted()) Python.start(AndroidPlatform(applicationContext))
                        }
                        Python.getInstance().getModule("game.offline").callAttr("OfflineGame").also { offlineGame = it }
                    }
                    game.callAttr("request", payload).toString()
                } catch (error: Exception) {
                    android.util.Log.e("KillMom", "Offline request failed", error)
                    """{"type":"error","message":"单机对局无法处理，请退出后重试。"}"""
                }
                runOnUiThread {
                    if (!isDestroyed) {
                        webView.evaluateJavascript(
                            "window.__kmOnOfflineResult?.($requestId, ${JSONObject.quote(response)})",
                            null,
                        )
                    }
                }
            }
        }

        @JavascriptInterface
        fun checkUpdates(reqId: String, mirrorPrefix: String) {
            apkUpdater.checkLatest(reqId, mirrorPrefix)
        }

        @JavascriptInterface
        fun downloadUpdate(downloadUrl: String, filename: String, mirrorPrefix: String) {
            apkUpdater.startDownload(downloadUrl, filename, mirrorPrefix)
        }

        @JavascriptInterface
        fun getUpdateStatus(): String {
            return apkUpdater.getStatusJson()
        }

        @JavascriptInterface
        fun applyUpdate(): String {
            return apkUpdater.applyPendingApk()
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        WindowCompat.setDecorFitsSystemWindows(window, false)
        WindowInsetsControllerCompat(window, window.decorView).apply {
            systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            hide(WindowInsetsCompat.Type.systemBars())
        }

        webView = WebView(this)
        setContentView(webView)

        val dispatchJs: (String) -> Unit = { jsCode ->
            runOnUiThread {
                webView.evaluateJavascript(jsCode, null)
            }
        }

        tcpBridge = KmTcpBridge(dispatchJs)
        apkUpdater = ApkUpdater(this, dispatchJs)

        val assetLoader = WebViewAssetLoader.Builder()
            .addPathHandler("/", WebViewAssetLoader.AssetsPathHandler(this))
            .build()

        webView.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            mediaPlaybackRequiresUserGesture = false
            allowFileAccess = false
            allowContentAccess = false
            useWideViewPort = true
            loadWithOverviewMode = true
        }

        webView.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(
                view: WebView,
                request: WebResourceRequest
            ): WebResourceResponse? {
                return assetLoader.shouldInterceptRequest(request.url)
            }
        }

        webView.webChromeClient = object : WebChromeClient() {
            override fun onPermissionRequest(request: PermissionRequest) {
                runOnUiThread {
                    if (request.resources.contains(PermissionRequest.RESOURCE_AUDIO_CAPTURE)) {
                        val granted = ContextCompat.checkSelfPermission(
                            this@MainActivity,
                            Manifest.permission.RECORD_AUDIO
                        ) == PackageManager.PERMISSION_GRANTED
                        if (granted) {
                            request.grant(request.resources)
                        } else {
                            pendingPermissionReq?.deny()
                            pendingPermissionReq = request
                            audioPermLauncher.launch(Manifest.permission.RECORD_AUDIO)
                        }
                    } else {
                        request.deny()
                    }
                }
            }
        }

        webView.addJavascriptInterface(KillMomNativeBridge(), "KillMomNative")
        webView.loadUrl("https://appassets.androidplatform.net/static/index.html")
    }

    override fun onPause() {
        super.onPause()
        webView.evaluateJavascript("window.__kmOnLifecycle && window.__kmOnLifecycle('pause');", null)
        webView.onPause()
    }

    override fun onResume() {
        super.onResume()
        webView.onResume()
        webView.evaluateJavascript("window.__kmOnLifecycle && window.__kmOnLifecycle('resume');", null)
    }

    override fun onDestroy() {
        offlineExecutor.shutdownNow()
        tcpBridge.destroy()
        apkUpdater.destroy()
        webView.destroy()
        super.onDestroy()
    }
}

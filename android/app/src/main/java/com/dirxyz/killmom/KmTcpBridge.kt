package com.dirxyz.killmom

import android.util.Base64
import kotlinx.coroutines.*
import org.json.JSONObject
import java.io.DataInputStream
import java.io.DataOutputStream
import java.net.InetSocketAddress
import java.net.Socket
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.concurrent.ConcurrentHashMap

class KmTcpBridge(
    private val dispatchJs: (String) -> Unit
) {
    companion object {
        private val CLIENT_HELLO = byteArrayOf(
            'K'.code.toByte(), 'M'.code.toByte(), '2'.code.toByte(),
            '0'.code.toByte(), '2'.code.toByte(), '6'.code.toByte(),
            0x01, 0x00
        )
        private val SERVER_HELLO = byteArrayOf(
            'K'.code.toByte(), 'M'.code.toByte(), '2'.code.toByte(),
            '0'.code.toByte(), '2'.code.toByte(), '6'.code.toByte(),
            0x01, 0x01
        )
        private const val FRAME_TEXT: Byte = 0x01
        private const val FRAME_BINARY: Byte = 0x02
        private const val FRAME_PING: Byte = 0x03
        private const val FRAME_PONG: Byte = 0x04
        private const val FRAME_PROBE_REQ: Byte = 0x05
        private const val FRAME_PROBE_RESP: Byte = 0x06
        private const val MAX_FRAME_SIZE = 512 * 1024
    }

    private data class TcpSession(
        val id: String,
        val socket: Socket,
        val input: DataInputStream,
        val output: DataOutputStream,
        val writeLock: Any = Any(),
        @Volatile var closed: Boolean = false,
        var job: Job? = null,
        var pingJob: Job? = null
    )

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val sessions = ConcurrentHashMap<String, TcpSession>()

    fun connect(connId: String, host: String, port: Int) {
        scope.launch {
            var socket: Socket? = null
            try {
                socket = Socket()
                socket.tcpNoDelay = true
                socket.connect(InetSocketAddress(host, port), 8000)
                val input = DataInputStream(socket.getInputStream())
                val output = DataOutputStream(socket.getOutputStream())

                output.write(CLIENT_HELLO)
                output.flush()

                val helloBuf = ByteArray(SERVER_HELLO.size)
                socket.soTimeout = 5000
                input.readFully(helloBuf)
                if (!helloBuf.contentEquals(SERVER_HELLO)) {
                    throw IllegalStateException("对方端口返回的不是 KillMom 协议。")
                }
                socket.soTimeout = 0

                val session = TcpSession(connId, socket, input, output)
                sessions[connId] = session
                emitOpen(connId)

                session.pingJob = scope.launch {
                    while (isActive && !session.closed) {
                        delay(15000L)
                        try {
                            sendFrame(session, FRAME_PING, ByteArray(0))
                        } catch (_: Exception) {
                            break
                        }
                    }
                }

                session.job = currentCoroutineContext()[Job]
                while (isActive && !session.closed) {
                    val ftype = input.readByte()
                    val length = input.readInt()
                    if (length < 0 || length > MAX_FRAME_SIZE) {
                        throw IllegalStateException("非法帧长度: $length")
                    }
                    val payload = ByteArray(length)
                    if (length > 0) {
                        input.readFully(payload)
                    }
                    when (ftype) {
                        FRAME_TEXT -> emitText(connId, String(payload, Charsets.UTF_8))
                        FRAME_BINARY -> emitBinary(connId, Base64.encodeToString(payload, Base64.NO_WRAP))
                        FRAME_PING -> sendFrame(session, FRAME_PONG, ByteArray(0))
                    }
                }
            } catch (e: Exception) {
                emitError(connId, "连接房间失败：${e.message ?: "网络异常"}")
            } finally {
                sessions.remove(connId)?.let { closeSessionQuietly(it) }
                try {
                    socket?.close()
                } catch (_: Exception) {}
                emitClose(connId)
            }
        }
    }

    fun sendText(connId: String, text: String) {
        val session = sessions[connId] ?: return
        scope.launch {
            try {
                sendFrame(session, FRAME_TEXT, text.toByteArray(Charsets.UTF_8))
            } catch (e: Exception) {
                emitError(connId, "发送失败：${e.message}")
                close(connId)
            }
        }
    }

    fun sendBinaryBase64(connId: String, b64: String) {
        val session = sessions[connId] ?: return
        scope.launch {
            try {
                val bytes = Base64.decode(b64, Base64.DEFAULT)
                sendFrame(session, FRAME_BINARY, bytes)
            } catch (_: Exception) {
                close(connId)
            }
        }
    }

    fun close(connId: String) {
        val session = sessions.remove(connId) ?: return
        closeSessionQuietly(session)
        emitClose(connId)
    }

    fun probe(reqId: String, host: String, port: Int) {
        scope.launch {
            var socket: Socket? = null
            val result = JSONObject()
            try {
                socket = Socket()
                socket.tcpNoDelay = true
                socket.soTimeout = 4500
                socket.connect(InetSocketAddress(host, port), 4500)
                val input = DataInputStream(socket.getInputStream())
                val output = DataOutputStream(socket.getOutputStream())

                output.write(CLIENT_HELLO)
                output.flush()

                val helloBuf = ByteArray(SERVER_HELLO.size)
                input.readFully(helloBuf)
                if (!helloBuf.contentEquals(SERVER_HELLO)) {
                    throw IllegalStateException("目标端口不是 KillMom 房间协议。")
                }

                val hdr = ByteBuffer.allocate(5).order(ByteOrder.BIG_ENDIAN)
                    .put(FRAME_PROBE_REQ)
                    .putInt(0)
                    .array()
                output.write(hdr)
                output.flush()

                val respType = input.readByte()
                val respLen = input.readInt()
                if (respType != FRAME_PROBE_RESP || respLen < 0 || respLen > MAX_FRAME_SIZE) {
                    throw IllegalStateException("探测响应格式异常。")
                }
                val payload = ByteArray(respLen)
                if (respLen > 0) input.readFully(payload)
                val data = JSONObject(String(payload, Charsets.UTF_8))

                val hostVer = data.optString("app_version", "未知")
                val players = data.optInt("players", 0)
                val specs = data.optInt("spectators", 0)
                val verMatch = hostVer == BuildConfig.VERSION_NAME
                result.put("ok", true)
                result.put("host_version", hostVer)
                result.put(
                    "detail",
                    "TCP 协议直连成功！房主版本 v$hostVer（${if (verMatch) "版本一致" else "注意：与本机 v${BuildConfig.VERSION_NAME} 不一致"}），参赛 $players/6 · 旁观 $specs。"
                )
            } catch (e: Exception) {
                result.put("ok", false)
                result.put("detail", "连接 $host:$port 失败：${e.message ?: "请检查房间是否开启及樱花映射TCP隧道"}")
            } finally {
                try {
                    socket?.close()
                } catch (_: Exception) {}
            }
            dispatchJs("window.__kmOnProbeResult(${JSONObject.quote(reqId)}, ${JSONObject.quote(result.toString())});")
        }
    }

    fun destroy() {
        for ((_, s) in sessions) {
            closeSessionQuietly(s)
        }
        sessions.clear()
        scope.cancel()
    }

    private fun sendFrame(session: TcpSession, frameType: Byte, payload: ByteArray) {
        if (session.closed) return
        val frame = ByteBuffer.allocate(5 + payload.size).order(ByteOrder.BIG_ENDIAN)
            .put(frameType)
            .putInt(payload.size)
            .put(payload)
            .array()
        synchronized(session.writeLock) {
            if (!session.closed) {
                session.output.write(frame)
                session.output.flush()
            }
        }
    }

    private fun closeSessionQuietly(session: TcpSession) {
        session.closed = true
        session.pingJob?.cancel()
        session.job?.cancel()
        try {
            session.socket.close()
        } catch (_: Exception) {}
    }

    private fun emitOpen(connId: String) {
        dispatchJs("window.__kmOnTcpOpen && window.__kmOnTcpOpen(${JSONObject.quote(connId)});")
    }

    private fun emitText(connId: String, text: String) {
        dispatchJs("window.__kmOnTcpText && window.__kmOnTcpText(${JSONObject.quote(connId)}, ${JSONObject.quote(text)});")
    }

    private fun emitBinary(connId: String, b64: String) {
        dispatchJs("window.__kmOnTcpBinary && window.__kmOnTcpBinary(${JSONObject.quote(connId)}, ${JSONObject.quote(b64)});")
    }

    private fun emitError(connId: String, msg: String) {
        dispatchJs("window.__kmOnTcpError && window.__kmOnTcpError(${JSONObject.quote(connId)}, ${JSONObject.quote(msg)});")
    }

    private fun emitClose(connId: String) {
        dispatchJs("window.__kmOnTcpClose && window.__kmOnTcpClose(${JSONObject.quote(connId)});")
    }
}

// Cross-platform bridge abstracting PC desktop server vs Android WebView native shell

export const CLIENT_APP_VERSION = "1.5.4";
export const CLIENT_PROTOCOL_VERSION = 2;

const native = typeof window !== "undefined" ? window.KillMomNative || null : null;

export function getKmToken() {
  if (typeof document === "undefined") return "";
  return document.querySelector('meta[name="km-token"]')?.getAttribute("content") || "";
}

export function apiFetch(url, options = {}) {
  const token = getKmToken();
  const headers = new Headers(options.headers || {});
  if (token) {
    headers.set("X-KM-Token", token);
  }
  return fetch(url, { ...options, headers });
}

export const platformInfo = {
  isAndroid: Boolean(native),
  hasOfflineGame: typeof native?.offlineRequest === "function",
  platform: native ? "android" : "pc",
  appVersion: CLIENT_APP_VERSION,
  protocolVersion: CLIENT_PROTOCOL_VERSION,
  mirrorPrefix: "",
  serverConfig: null,
  frozen: false,
  repo: "DirXyz/killmom",
};

let offlineRequestId = 0;
const offlineRequests = new Map();

if (platformInfo.hasOfflineGame) {
  window.__kmOnOfflineResult = (id, response) => {
    offlineRequests.get(id)?.(response);
  };
}

export function requestOfflineGame(command) {
  if (!native) {
    return apiFetch("/api/offline", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(command),
    }).then(response => {
      if (!response.ok) throw new Error("单机对局连接中断，请重新开局。");
      return response.json();
    });
  }
  return new Promise((resolve, reject) => {
    const id = ++offlineRequestId;
    const timeout = setTimeout(() => {
      offlineRequests.delete(id);
      reject(new Error("单机引擎响应超时。"));
    }, 30000);
    offlineRequests.set(id, (response) => {
      clearTimeout(timeout);
      offlineRequests.delete(id);
      try {
        resolve(JSON.parse(response));
      } catch (error) {
        reject(error);
      }
    });
    try {
      native.offlineRequest(id, JSON.stringify(command));
    } catch (error) {
      clearTimeout(timeout);
      offlineRequests.delete(id);
      reject(error);
    }
  });
}

function uint8ToBase64(bytes) {
  let binary = "";
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
  }
  return btoa(binary);
}

function base64ToArrayBuffer(b64) {
  const binary = atob(b64);
  const len = binary.length;
  const bytes = new Uint8Array(len);
  for (let i = 0; i < len; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes.buffer;
}

export function normalizeTargetAddr(rawAddr) {
  let clean = String(rawAddr || "").trim().replace(/：/g, ":");
  if (!clean) return null;
  const useTls = /^(wss|https):\/\//i.test(clean);
  clean = clean.replace(/^(https?|wss?):\/\//i, "").replace(/\/.*$/, "");
  if (!clean) return null;
  const match = clean.match(/^(\[[^\]]+\]|[^:]+)(?::(\d+))?$/);
  if (!match) return null;
  const host = match[1].replace(/^\[|\]$/g, "");
  const port = match[2] ? parseInt(match[2], 10) : useTls ? 443 : 25678;
  if (!host || Number.isNaN(port) || port < 1 || port > 65535) return null;
  return {
    host,
    port,
    wsUrl: `${useTls ? "wss" : "ws"}://${host}:${port}/ws`,
  };
}

export async function initPlatformInfo() {
  if (native && typeof native.getAppInfo === "function") {
    try {
      const info = JSON.parse(native.getAppInfo());
      platformInfo.appVersion = info.app_version || CLIENT_APP_VERSION;
      platformInfo.protocolVersion = Number(info.protocol_version || CLIENT_PROTOCOL_VERSION);
      platformInfo.mirrorPrefix = info.mirror_prefix || "";
      platformInfo.repo = info.repo || platformInfo.repo;
      return { ...platformInfo };
    } catch (_) {
      return { ...platformInfo };
    }
  }

  try {
    const resp = await apiFetch("/api/app/info");
    if (resp.ok) {
      const info = await resp.json();
      platformInfo.appVersion = info.app_version || CLIENT_APP_VERSION;
      platformInfo.protocolVersion = Number(info.protocol_version || CLIENT_PROTOCOL_VERSION);
      platformInfo.mirrorPrefix = info.mirror_prefix || "";
      platformInfo.serverConfig = info.config || null;
        platformInfo.hasOfflineGame = Boolean(info.offline);
      platformInfo.frozen = Boolean(info.frozen);
      platformInfo.repo = info.repo || platformInfo.repo;
    }
  } catch (_) {}
  return { ...platformInfo };
}

class WebSocketRoomTransport {
  constructor(wsUrl, callbacks) {
    this.callbacks = callbacks;
    this._closedByUser = false;
    this.ws = new WebSocket(wsUrl);
    this.ws.binaryType = "arraybuffer";

    this.ws.onopen = () => this.callbacks.onOpen?.();
    this.ws.onmessage = (ev) => {
      if (typeof ev.data === "string") {
        this.callbacks.onText?.(ev.data);
      } else if (ev.data instanceof ArrayBuffer) {
        this.callbacks.onBinary?.(ev.data);
      }
    };
    this.ws.onerror = () => this.callbacks.onError?.("连不上房主啦，点一下“测测通不通”看看端口开没开。");
    this.ws.onclose = () => this.callbacks.onClose?.();
  }

  isOpen() {
    return this.ws && this.ws.readyState === WebSocket.OPEN;
  }

  sendText(text) {
    if (this.isOpen()) {
      this.ws.send(text);
    }
  }

  sendBinary(uint8OrBuf) {
    if (this.isOpen()) {
      this.ws.send(uint8OrBuf);
    }
  }

  close() {
    this._closedByUser = true;
    try {
      this.ws.close();
    } catch (_) {}
  }
}

class NativeTcpRoomTransport {
  constructor(host, port, callbacks) {
    this.callbacks = callbacks;
    this._open = false;
    this._closed = false;
    const connId = `tcp_${Date.now()}_${Math.random().toString(16).slice(2, 8)}`;
    this.connId = connId;

    if (!window.__kmTcpListeners) {
      window.__kmTcpListeners = new Map();
    }
    window.__kmTcpListeners.set(connId, this);
    this._ensureGlobalDispatchers();
    native.tcpConnect(connId, host, port);
  }

  _ensureGlobalDispatchers() {
    if (window.__kmTcpBound) return;
    window.__kmTcpBound = true;

    window.__kmOnTcpOpen = (connId) => {
      const t = window.__kmTcpListeners?.get(connId);
      if (!t || t._closed) return;
      t._open = true;
      t.callbacks.onOpen?.();
    };
    window.__kmOnTcpText = (connId, text) => {
      const t = window.__kmTcpListeners?.get(connId);
      if (!t || t._closed) return;
      t.callbacks.onText?.(text);
    };
    window.__kmOnTcpBinary = (connId, b64) => {
      const t = window.__kmTcpListeners?.get(connId);
      if (!t || t._closed) return;
      t.callbacks.onBinary?.(base64ToArrayBuffer(b64));
    };
    window.__kmOnTcpError = (connId, errMsg) => {
      const t = window.__kmTcpListeners?.get(connId);
      if (!t || t._closed) return;
      t.callbacks.onError?.(errMsg || "TCP 连接失败");
    };
    window.__kmOnTcpClose = (connId) => {
      const t = window.__kmTcpListeners?.get(connId);
      if (!t) return;
      window.__kmTcpListeners.delete(connId);
      if (t._closed) return;
      t._open = false;
      t._closed = true;
      t.callbacks.onClose?.();
    };
  }

  isOpen() {
    return this._open && !this._closed;
  }

  sendText(text) {
    if (this.isOpen()) {
      native.tcpSendText(this.connId, text);
    }
  }

  sendBinary(uint8OrBuf) {
    if (!this.isOpen()) return;
    const bytes = uint8OrBuf instanceof Uint8Array ? uint8OrBuf : new Uint8Array(uint8OrBuf);
    native.tcpSendBinaryBase64(this.connId, uint8ToBase64(bytes));
  }

  close() {
    if (this._closed) return;
    this._closed = true;
    this._open = false;
    window.__kmTcpListeners?.delete(this.connId);
    try {
      native.tcpClose(this.connId);
    } catch (_) {}
  }
}

export function createRoomTransport(rawAddr, callbacks) {
  const parsed = normalizeTargetAddr(rawAddr);
  if (!parsed) {
    throw new Error("地址不对哦，填像 192.168.1.10:25678 或 映射域名:端口 这样的格式。");
  }
  if (native) {
    return new NativeTcpRoomTransport(parsed.host, parsed.port, callbacks);
  }
  const isLocalDesktop = location.hostname === "127.0.0.1" || location.hostname === "localhost";
  const token = getKmToken();
  const tokenParam = token ? `&token=${encodeURIComponent(token)}` : "";
  const endpoint = isLocalDesktop
    ? `${location.protocol === "https:" ? "wss:" : "ws:"}//${location.host}/api/relay-ws?url=${encodeURIComponent(parsed.wsUrl)}${tokenParam}`
    : parsed.wsUrl;
  return new WebSocketRoomTransport(endpoint, callbacks);
}

export async function probeRoom(rawAddr) {
  if (native && typeof native.tcpProbe === "function") {
    const parsed = normalizeTargetAddr(rawAddr);
    if (!parsed) {
      return { ok: false, detail: "地址格式不正确。" };
    }
    return new Promise((resolve) => {
      const reqId = `probe_${Date.now()}_${Math.random().toString(16).slice(2, 6)}`;
      if (!window.__kmProbeCallbacks) window.__kmProbeCallbacks = new Map();
      window.__kmProbeCallbacks.set(reqId, resolve);
      if (!window.__kmOnProbeResult) {
        window.__kmOnProbeResult = (id, jsonStr) => {
          const cb = window.__kmProbeCallbacks?.get(id);
          window.__kmProbeCallbacks?.delete(id);
          if (!cb) return;
          try {
            cb(JSON.parse(jsonStr));
          } catch {
            cb({ ok: false, detail: "探测结果解析失败。" });
          }
        };
      }
      native.tcpProbe(reqId, parsed.host, parsed.port);
    });
  }

  const resp = await apiFetch("/api/net/probe", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ addr: rawAddr }),
  });
  return await resp.json();
}

export async function saveMirrorPrefix(prefix) {
  const clean = String(prefix || "").trim();
  platformInfo.mirrorPrefix = clean;
  if (native && typeof native.setMirrorPrefix === "function") {
    native.setMirrorPrefix(clean);
    return { ok: true, mirror_prefix: clean };
  }
  const resp = await apiFetch("/api/settings/mirror", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ mirror_prefix: clean }),
  });
  return await resp.json();
}

export async function checkForUpdates(mirrorPrefix = undefined) {
  const hasExplicit = mirrorPrefix !== undefined && mirrorPrefix !== null;
  const resolved = hasExplicit ? String(mirrorPrefix).trim() : null;
  if (native && typeof native.checkUpdates === "function") {
    return new Promise((resolve) => {
      const reqId = `upd_${Date.now()}_${Math.random().toString(16).slice(2, 6)}`;
      if (!window.__kmUpdateCallbacks) window.__kmUpdateCallbacks = new Map();
      window.__kmUpdateCallbacks.set(reqId, resolve);
      if (!window.__kmOnUpdateCheckResult) {
        window.__kmOnUpdateCheckResult = (id, jsonStr) => {
          const cb = window.__kmUpdateCallbacks?.get(id);
          window.__kmUpdateCallbacks?.delete(id);
          if (!cb) return;
          try {
            cb(JSON.parse(jsonStr));
          } catch {
            cb({ ok: false, error: "更新响应解析失败。" });
          }
        };
      }
      native.checkUpdates(reqId, resolved);
    });
  }

  const body = hasExplicit ? { mirror_prefix: resolved } : {};
  const resp = await apiFetch("/api/update/check", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return await resp.json();
}

export async function startUpdateDownload(
  downloadUrl,
  filename,
  mirrorPrefix = undefined,
  expectedSize = 0
) {
  const hasExplicit = mirrorPrefix !== undefined && mirrorPrefix !== null;
  const resolved = hasExplicit ? String(mirrorPrefix).trim() : null;
  const expSize = Math.max(0, Number(expectedSize || 0) || 0);
  if (native && typeof native.downloadUpdate === "function") {
    try {
      const raw = native.downloadUpdate(downloadUrl, filename, resolved, expSize);
      if (typeof raw === "string" && raw.trim()) {
        return JSON.parse(raw);
      }
      return { ok: true, status: "downloading" };
    } catch (err) {
      return { ok: false, error: err?.message || "启动下载失败。" };
    }
  }
  const payload = {
    download_url: downloadUrl,
    filename,
    expected_size: expSize,
  };
  if (hasExplicit) {
    payload.mirror_prefix = resolved;
  }
  const resp = await apiFetch("/api/update/download", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return await resp.json();
}

export async function getUpdateDownloadStatus() {
  if (native && typeof native.getUpdateStatus === "function") {
    try {
      return JSON.parse(native.getUpdateStatus());
    } catch {
      return { status: "idle", percent: 0 };
    }
  }
  const resp = await apiFetch("/api/update/status");
  return await resp.json();
}

export async function applyDownloadedUpdate() {
  if (native && typeof native.applyUpdate === "function") {
    try {
      return JSON.parse(native.applyUpdate());
    } catch {
      return { ok: false, error: "无法调用系统安装器。" };
    }
  }
  const resp = await apiFetch("/api/update/apply", { method: "POST" });
  return await resp.json();
}

export function bindLifecycle({ onPause, onResume, onFocusChange }) {
  const reportFocus = () => {
    const focused = !document.hidden && (typeof document.hasFocus !== "function" || document.hasFocus());
    onFocusChange?.(focused);
  };
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      onPause?.();
    } else {
      onResume?.();
    }
    reportFocus();
  });
  window.addEventListener("blur", () => onFocusChange?.(false));
  window.addEventListener("focus", () => reportFocus());
  window.addEventListener("pagehide", () => {
    onFocusChange?.(false);
    onPause?.();
  });
  window.__kmOnLifecycle = (state) => {
    if (state === "pause") {
      onFocusChange?.(false);
      onPause?.();
    }
    if (state === "resume") {
      onResume?.();
      reportFocus();
    }
  };
  reportFocus();
}

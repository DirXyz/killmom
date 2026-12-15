// Client configuration management, nickname gate validation, & cross-platform persistence
import { apiFetch } from "./platform.js";

const STORAGE_KEY = "killmom_client_settings_v2";

export const MIRROR_PRESETS = [
  { label: "直连 GitHub（海外/代理直通）", value: "" },
  { label: "ghfast.top（国内推荐）", value: "https://ghfast.top/" },
  { label: "ghproxy.net", value: "https://ghproxy.net/" },
  { label: "自定义镜像前缀", value: "__custom__" },
];

export const DEFAULT_CLIENT_SETTINGS = {
  client_id: "",
  nickname: "",
  github_mirror_prefix: "",
  graphics_quality: "high", // "low" | "medium" | "high"
  fps_limit: 0, // 0 = unlimited, 30, 60, 120
  shake_intensity: 100, // 0..100
  master_volume: 100, // 0..100
  bgm_volume: 45, // 0..100
  sfx_volume: 85, // 0..100
  voice_volume: 100, // 0..100
  muted: false,
  bgm_enabled: true,
  sfx_enabled: true,
  voice_enabled: true,
  voice_subtitles: true,
  pc_sensitivity: 100, // 50..200
  key_ptt: "v",
  key_confirm: "Enter",
  key_cancel: "Escape",
  key_end_turn: " ",
  joystick_mode: "auto", // "auto" | "fixed" | "floating" | "off"
  joystick_size: 100, // 70..140
  joystick_opacity: 85, // 30..100
  haptic_enabled: true,
};

let currentSettings = { ...DEFAULT_CLIENT_SETTINGS };
const listeners = new Set();

export function getDefaultSettingsForPlatform(isAndroid = false) {
  return {
    ...DEFAULT_CLIENT_SETTINGS,
    graphics_quality: isAndroid ? "medium" : "high",
    joystick_mode: isAndroid ? "fixed" : "auto",
  };
}

export function validateNickname(raw) {
  const clean = String(raw || "").trim();
  if (!clean) {
    return { ok: false, clean: "", reason: "先起个响亮的名字再开局吧！" };
  }
  if (clean.length < 2) {
    return { ok: false, clean, reason: "外号太短啦，至少来 2 个字才好记！" };
  }
  if (clean.length > 16) {
    return { ok: false, clean, reason: "名字太长挤不下了，最多 16 个字哦！" };
  }
  return { ok: true, clean };
}

export function sanitizeSettings(raw, isAndroid = false) {
  const base = getDefaultSettingsForPlatform(isAndroid);
  if (!raw || typeof raw !== "object") return base;
  const out = { ...base };

  out.client_id = String(raw.client_id ?? "").trim().slice(0, 64);
  out.nickname = String(raw.nickname ?? "").trim().slice(0, 16);
  out.github_mirror_prefix = String(raw.github_mirror_prefix ?? "").trim();
  out.graphics_quality = ["low", "medium", "high"].includes(raw.graphics_quality)
    ? raw.graphics_quality
    : base.graphics_quality;
  const fps = parseInt(raw.fps_limit, 10);
  out.fps_limit = [0, 30, 60, 120].includes(fps) ? fps : 0;

  const clampNum = (v, def, lo, hi) => {
    const n = parseInt(v, 10);
    return Number.isNaN(n) ? def : Math.max(lo, Math.min(hi, n));
  };
  out.shake_intensity = clampNum(raw.shake_intensity, base.shake_intensity, 0, 100);
  out.master_volume = clampNum(raw.master_volume, base.master_volume, 0, 100);
  out.bgm_volume = clampNum(raw.bgm_volume, base.bgm_volume, 0, 100);
  out.sfx_volume = clampNum(raw.sfx_volume, base.sfx_volume, 0, 100);
  out.voice_volume = clampNum(raw.voice_volume, base.voice_volume, 0, 100);
  out.pc_sensitivity = clampNum(raw.pc_sensitivity, base.pc_sensitivity, 50, 200);
  out.joystick_size = clampNum(raw.joystick_size, base.joystick_size, 70, 140);
  out.joystick_opacity = clampNum(raw.joystick_opacity, base.joystick_opacity, 30, 100);

  out.muted = Boolean(raw.muted);
  out.bgm_enabled = raw.bgm_enabled !== undefined ? Boolean(raw.bgm_enabled) : true;
  out.sfx_enabled = raw.sfx_enabled !== undefined ? Boolean(raw.sfx_enabled) : true;
  out.voice_enabled = raw.voice_enabled !== undefined ? Boolean(raw.voice_enabled) : true;
  out.voice_subtitles = raw.voice_subtitles !== undefined ? Boolean(raw.voice_subtitles) : true;
  out.haptic_enabled = raw.haptic_enabled !== undefined ? Boolean(raw.haptic_enabled) : true;

  out.joystick_mode = ["auto", "fixed", "floating", "off"].includes(raw.joystick_mode)
    ? raw.joystick_mode
    : base.joystick_mode;

  const keyStr = (k, def) => (typeof k === "string" && k.length > 0 ? k.slice(0, 12) : def);
  out.key_ptt = keyStr(raw.key_ptt, base.key_ptt);
  out.key_confirm = keyStr(raw.key_confirm, base.key_confirm);
  out.key_cancel = keyStr(raw.key_cancel, base.key_cancel);
  out.key_end_turn = keyStr(raw.key_end_turn, base.key_end_turn);

  return out;
}

export function getSettings() {
  return { ...currentSettings };
}

export function subscribeSettings(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

function notifySettingsListeners() {
  const snap = getSettings();
  listeners.forEach((fn) => {
    try {
      fn(snap);
    } catch (_) {}
  });
}

export async function initClientSettings(platformInfo) {
  const isAndroid = Boolean(platformInfo?.isAndroid);
  let merged = getDefaultSettingsForPlatform(isAndroid);

  // 1. LocalStorage cache
  try {
    const cached = localStorage.getItem(STORAGE_KEY);
    if (cached) {
      merged = { ...merged, ...JSON.parse(cached) };
    }
  } catch (_) {}

  // 2. Native Android SharedPreferences OR PC backend config.json
  const native = typeof window !== "undefined" ? window.KillMomNative : null;
  if (native && typeof native.getClientConfig === "function") {
    try {
      const nativeJson = JSON.parse(native.getClientConfig() || "{}");
      if (nativeJson && typeof nativeJson === "object" && Object.keys(nativeJson).length > 0) {
        merged = { ...merged, ...nativeJson };
      }
    } catch (_) {}
  } else if (platformInfo?.serverConfig && typeof platformInfo.serverConfig === "object") {
    merged = { ...merged, ...platformInfo.serverConfig };
  }

  if (!merged.github_mirror_prefix && platformInfo?.mirrorPrefix) {
    merged.github_mirror_prefix = platformInfo.mirrorPrefix;
  }

  currentSettings = sanitizeSettings(merged, isAndroid);
  if (!currentSettings.client_id) {
    currentSettings.client_id = `km_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 10)}`;
  }
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(currentSettings));
  } catch (_) {}
  notifySettingsListeners();
  return getSettings();
}

export function updateClientSettings(partial, platformInfo) {
  const isAndroid = Boolean(platformInfo?.isAndroid);
  currentSettings = sanitizeSettings({ ...currentSettings, ...partial }, isAndroid);
  if (platformInfo) {
    platformInfo.mirrorPrefix = currentSettings.github_mirror_prefix || "";
  }
  const serialized = JSON.stringify(currentSettings);
  try {
    localStorage.setItem(STORAGE_KEY, serialized);
  } catch (_) {}

  const native = typeof window !== "undefined" ? window.KillMomNative : null;
  if (native && typeof native.saveClientConfig === "function") {
    try {
      native.saveClientConfig(serialized);
    } catch (_) {}
  } else {
    apiFetch("/api/settings/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ config: currentSettings }),
    }).catch(() => {});
  }

  notifySettingsListeners();
  return getSettings();
}

export function resetClientSettings(platformInfo, keepNickname = true) {
  const isAndroid = Boolean(platformInfo?.isAndroid);
  const defaults = getDefaultSettingsForPlatform(isAndroid);
  defaults.client_id = currentSettings.client_id;
  if (keepNickname) {
    defaults.nickname = currentSettings.nickname;
  }
  return updateClientSettings(defaults, platformInfo);
}

export function formatKeyLabel(key) {
  if (key === " ") return "Space";
  if (key === "Escape") return "Esc";
  if (key === "Enter") return "Enter";
  if (key && key.length === 1) return key.toUpperCase();
  return key || "--";
}

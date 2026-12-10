import {
  CARD_META,
  ROLE_META,
  VFXCanvas,
  getCardSvg,
  getFeedIconSvg,
  getRoleSvg,
  getTumbleweedSvg,
  initSurfaceTextures,
} from "./art.js";
import { SoundEngine, VoiceChat } from "./audio.js";
import { ROLE_VOICE_LINES, SKILL_EVENT_VOICE_ROLE } from "./voice-lines.js";
import { hasSkillArt, roleCardArt, skillArt } from "./role-art.js";
import { InputManager } from "./input.js";
import {
  apiFetch,
  applyDownloadedUpdate,
  bindLifecycle,
  checkForUpdates,
  createRoomTransport,
  getKmToken,
  getUpdateDownloadStatus,
  initPlatformInfo,
  normalizeTargetAddr,
  platformInfo,
  probeRoom,
  requestOfflineGame,
  saveMirrorPrefix,
  startUpdateDownload,
} from "./platform.js";
import {
  MIRROR_PRESETS,
  formatKeyLabel,
  getSettings,
  initClientSettings,
  resetClientSettings,
  subscribeSettings,
  updateClientSettings,
  validateNickname,
} from "./settings.js";

function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

const $ = (id) => document.getElementById(id);

const screens = {
  connect: $("screen-connect"),
  lobby: $("screen-lobby"),
  game: $("screen-game"),
};
const ACTIVE_ROLE_SKILLS = new Set([
  "guard", "loyalist", "cowboy", "knight", "doctor", "detective",
  "alchemist", "bishop", "emperor",
  "killer", "assassin", "lord", "reaper", "madman",
  "vampire", "ghost", "succubus", "thief",
  "demon", "echo",
]);

function effectiveSkillRole(p) {
  if (!p) return null;
  if (p.role === "echo" && p.echo_copied_role) return p.echo_copied_role;
  return p.role;
}
let roleTapTimer;
const seatEffectTimers = new Map();
const seatCardImpacts = new Map();

function showScreen(name) {
  const prevScreen = state.currentScreen;
  state.currentScreen = name;
  Object.entries(screens).forEach(([k, el]) => {
    el.classList.toggle("hidden", k !== name);
  });
  if (name !== "game") {
    clearTimeout(roleTapTimer);
    roleTapTimer = undefined;
    for (const timer of seatEffectTimers.values()) clearTimeout(timer);
    seatEffectTimers.clear();
    seatCardImpacts.clear();
    $("gameover-banner-overlay")?.classList.add("hidden");
    if ($("mobile-game-info").open) $("mobile-game-info").close();
  }
  if (inputMgr) {
    inputMgr.updateJoystickVisibility(name === "game");
  }
  if (vfx) {
    vfx.setTableActive(name === "game", state.game?.current_seat || null);
  }
  const shouldRestartBgm =
    (prevScreen !== "connect" && name === "connect") ||
    (prevScreen === "connect" && name === "lobby") ||
    (prevScreen !== "game" && name === "game");
  if (shouldRestartBgm) {
    sound.restartBgm();
  }
}

function showToast(msg, isError = false) {
  const el = document.createElement("div");
  el.className = `toast ${isError ? "error" : ""}`;
  el.textContent = msg;
  $("toast-container").appendChild(el);
  setTimeout(() => el.remove(), 3800);
}

// ------------------------------------------------------------------
// Global State
// ------------------------------------------------------------------

const state = {
  transport: null,
  offline: null,
  localWs: null,
  you: null,
  lobby: null,
  game: null,
  hosting: false,
  targetMode: null,
  hoveredCardType: null,
  discardSelected: new Set(),
  lastEventId: 0,
  lastFeedCount: 0,
  lastFeedMaxId: 0,
  lastDrawFeedCount: 0,
  speakingTimers: new Map(),
  guardTargetSeat: null,
  crossbowState: null,
  assassinTargetSeat: null,
  loyalistConfirmOpen: false,
  imperialEdictCardId: null,
  alchemistModalOpen: false,
  alchemistSelected: new Set(),
  cutinTimer: null,
  selfDeathTimer: null,
  joyCardIndex: 0,
  joyTargetIndex: 0,
  keyboardNavActive: false,
  latestReleaseInfo: null,
  updatePollTimer: null,
  pendingJoinMeta: null,
  pendingNickAction: null,
  resetConfirmArmed: false,
  resetConfirmTimer: null,
  capturingKeyField: null,
  currentScreen: "connect",
  chatMessages: [],
  lastChatRenderCount: 0,
  chatCollapsed: false,
  openEmojiMenu: false,
  openInteractSeat: null,
  lastGameOverShown: false,
  lastEmojiSendTs: 0,
  lastInteractSendTs: 0,
};

const sound = new SoundEngine();
const voice = new VoiceChat(
  (binaryFrame) => {
    if (state.transport && state.transport.isOpen()) {
      state.transport.sendBinary(binaryFrame);
    }
  },
  (jsonObj) => sendWs(jsonObj),
  (isTalking, err) => {
    if (err) {
      showToast(err, true);
      return;
    }
    const pill = $("ptt-pill");
    const touchBtn = $("btn-touch-ptt");
    const pttKey = formatKeyLabel(getSettings().key_ptt);
    if (isTalking) {
      pill.textContent = `正在喊麦中 (松开 ${pttKey} 闭麦)`;
      pill.classList.add("green");
      touchBtn?.classList.add("talking");
      $("touch-ptt-label").textContent = "正在喊麦…";
      touchBtn?.setAttribute("aria-label", "正在说话");
    } else {
      pill.textContent = `按住 ${pttKey} 开麦`;
      pill.classList.remove("green");
      touchBtn?.classList.remove("talking");
      $("touch-ptt-label").textContent = "按住喊麦";
      touchBtn?.setAttribute("aria-label", "按住说话");
    }
    if (state.you) {
      const voiceSlot = state.you.is_spectator
        ? 100 + Math.max(0, state.you.spectator_index ?? 0)
        : state.you.slot_index;
      if (!isTalking) {
        if (state.you.is_spectator) {
          const sp = state.lobby?.spectators?.[Math.max(0, state.you.spectator_index ?? 0)];
          if (sp) sp.speaking = false;
        } else {
          const lp = state.lobby?.players?.[state.you.slot_index];
          if (lp) lp.speaking = false;
        }
      }
      markSlotSpeaking(voiceSlot, isTalking ? 1200 : 0);
    }
  },
  (voiceSlotIdx) => {
    markSlotSpeaking(voiceSlotIdx, 650);
  }
);

function canLocalSpeak() {
  if (!state.transport || !state.transport.isOpen()) return false;
  if (!state.game) return true;
  const g = state.game;
  if (g.phase !== "playing" && g.phase !== "peeking") return true;
  if (state.you?.is_spectator || g.is_spectator) {
    return Boolean(g.settings.allow_spectator_voice);
  }
  const me = g.players.find((p) => p.seat === g.my_seat);
  if (!me || me.status === "alive") return true;
  return Boolean(g.settings.allow_dead_voice);
}
voice.bindPushToTalk(canLocalSpeak);

const inputMgr = new InputManager({
  isAndroid: platformInfo.isAndroid,
  handCardsEl: $("hand-cards"),
  touchPttBtn: $("btn-touch-ptt"),
  joystickRoot: $("virtual-joystick"),
  joystickKnob: $("vj-knob"),
  joystickConfirmBtn: $("vj-confirm-btn"),
  onVoiceDown: () => {
    if (canLocalSpeak()) voice.startTalking(false);
  },
  onVoiceUp: () => {
    if (!voice.loopback) voice.stopTalking();
  },
  onCancelTarget: () => {
    state.keyboardNavActive = false;
    if (state.targetMode || state.guardTargetSeat) {
      state.targetMode = null;
      state.guardTargetSeat = null;
      renderGame();
    }
  },
  onNavigateHorizontal: (dir) => handleJoystickNavigate(dir),
  onConfirmFocused: () => handleJoystickConfirm(),
  onEndTurn: () => {
    const endBtn = $("btn-end-turn");
    if (state.currentScreen === "game" && endBtn && !endBtn.classList.contains("hidden") && !endBtn.disabled) {
      endBtn.click();
    }
  },
});
inputMgr.init();

["pointerdown", "keydown"].forEach((evName) => {
  window.addEventListener(
    evName,
    () => {
      sound.unlockFromGesture();
    },
    { once: true, passive: true }
  );
});

function handleJoystickNavigate(dir) {
  const g = state.game;
  if (!g || g.is_spectator || state.you?.is_spectator) return;
  state.keyboardNavActive = true;

  const targetables = g.players.filter((p) => isSeatTargetable(p));
  if (targetables.length > 0 && (state.targetMode || g.phase === "peeking" || g.active_prompt?.type === "lord_reveal")) {
    state.joyTargetIndex = (state.joyTargetIndex + dir + targetables.length) % targetables.length;
    renderGame();
    return;
  }

  const me = g.players.find((p) => p.seat === g.my_seat);
  const hand = me?.hand || [];
  if (hand.length > 0) {
    state.joyCardIndex = (state.joyCardIndex + dir + hand.length) % hand.length;
    const focusedCard = hand[state.joyCardIndex];
    if (focusedCard) {
      state.hoveredCardType = focusedCard.type;
    }
    renderGame();
  }
}

function handleJoystickConfirm() {
  const g = state.game;
  if (!g || g.is_spectator || state.you?.is_spectator) return;

  const targetables = g.players.filter((p) => isSeatTargetable(p));
  if (targetables.length > 0 && (state.targetMode || g.phase === "peeking" || g.active_prompt?.type === "lord_reveal")) {
    const idx = Math.max(0, Math.min(state.joyTargetIndex, targetables.length - 1));
    handleSeatClick(targetables[idx].seat);
    return;
  }

  const me = g.players.find((p) => p.seat === g.my_seat);
  const hand = me?.hand || [];
  if (!me || hand.length === 0) return;
  const effRole = effectiveSkillRole(me);
  const canAct = me.status === "alive" || (effRole === "undead" && me.status === "dying" && me.undead_immortal);
  const idx = Math.max(0, Math.min(state.joyCardIndex, hand.length - 1));
  const card = hand[idx];
  const isMyDiscard =
    g.phase === "playing" &&
    !g.active_prompt &&
    g.current_seat === me.seat &&
    g.sub_phase === "discard" &&
    canAct;
  const isMyAction =
    g.phase === "playing" &&
    !g.active_prompt &&
    g.current_seat === me.seat &&
    g.sub_phase === "action" &&
    canAct;

  if (!isMyDiscard && !isMyAction) return;
  if (isCardUsable(card, me, g, isMyAction, isMyDiscard)) {
    onCardClick(card, isMyDiscard);
  }
}

function markSlotSpeaking(slotIdx, durationMs) {
  if (durationMs <= 0) {
    state.speakingTimers.delete(slotIdx);
  } else {
    state.speakingTimers.set(slotIdx, Date.now() + durationMs);
    setTimeout(() => updateSpeakingRings(), durationMs + 30);
  }
  updateSpeakingRings();
}

function updateSpeakingRings() {
  const now = Date.now();
  if (state.lobby) {
    state.lobby.players.forEach((lp, idx) => {
      const el = document.querySelector(`[data-lobby-slot="${idx}"]`);
      if (el) {
        const isSelfSlot = !state.you?.is_spectator && state.you?.slot_index === idx;
        const active =
          (isSelfSlot ? voice.transmitting : (lp.speaking || (state.speakingTimers.get(idx) || 0) > now));
        el.classList.toggle("speaking", Boolean(active));
      }
    });
    (state.lobby.spectators || []).forEach((sp, sIdx) => {
      const el = document.querySelector(`[data-lobby-spec="${sIdx}"]`);
      if (el) {
        const isSelfSpec = Boolean(state.you?.is_spectator) && state.you?.spectator_index === sIdx;
        const active =
          (isSelfSpec ? voice.transmitting : (sp.speaking || (state.speakingTimers.get(100 + sIdx) || 0) > now));
        el.classList.toggle("speaking", Boolean(active));
      }
    });
  }
  if (state.game && state.lobby) {
    const idToSlot = new Map(state.lobby.players.map((lp, idx) => [lp.player_id, idx]));
    state.game.players.forEach((gp) => {
      const idx = idToSlot.get(gp.player_id);
      const pod = document.querySelector(`[data-seat-pod="${gp.seat}"]`);
      if (pod && idx !== undefined) {
        const lp = state.lobby.players[idx];
        const isSelfSlot = !state.you?.is_spectator && gp.player_id === state.you?.player_id;
        const active = isSelfSlot
          ? voice.transmitting
          : ((lp && lp.speaking) || (state.speakingTimers.get(idx) || 0) > now);
        pod.classList.toggle("speaking", Boolean(active));
      }
    });
  }
}

let vfx = null;

function getSeatStagePos(seat) {
  const pod = document.querySelector(`[data-seat-pod="${seat}"]`);
  const stage = $("table-stage");
  if (!pod || !stage) return null;
  const pr = pod.getBoundingClientRect();
  const sr = stage.getBoundingClientRect();
  return {
    x: pr.left - sr.left + pr.width / 2,
    y: pr.top - sr.top + pr.height / 2,
  };
}

function ensureVfx() {
  if (!vfx) {
    vfx = new VFXCanvas($("vfx-canvas"), getSeatStagePos, { isAndroid: platformInfo.isAndroid });
    const cfg = getSettings();
    vfx.applyGraphicsSettings({
      quality: cfg.graphics_quality,
      fpsLimit: cfg.fps_limit,
      shakeIntensity: cfg.shake_intensity,
    });
    vfx.setTableActive(state.currentScreen === "game", state.game?.current_seat || null);
  }
}

function connectLocalHeartbeat() {
  if (platformInfo.isAndroid) return;
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  const token = getKmToken();
  const qs = token ? `?token=${encodeURIComponent(token)}` : "";
  try {
    state.localWs = new WebSocket(`${proto}//${location.host}/api/local-ws${qs}`);
  } catch (_) {}
}

bindLifecycle({
  onPause: () => {
    voice.suspend();
    sound.suspend();
  },
  onResume: () => {
    sound.resume();
    voice.resume();
  },
  onFocusChange: (focused) => {
    sound.setWindowFocused(focused);
    if (!focused && voice.transmitting && !voice.loopback) {
      voice.stopTalking();
    }
  },
});

// ------------------------------------------------------------------
// Platform initialization & Update Controls
// ------------------------------------------------------------------

function applyAllClientSettings(cfg) {
  const targetQClass = `quality-${cfg.graphics_quality || "high"}`;
  if (!document.body.classList.contains(targetQClass)) {
    document.body.classList.remove("quality-low", "quality-medium", "quality-high");
    document.body.classList.add(targetQClass);
  }
  document.documentElement.style.setProperty("--shake-scale", String((cfg.shake_intensity ?? 100) / 100));
  initSurfaceTextures(cfg.graphics_quality || "high");

  sound.applySettings(cfg);
  inputMgr.applySettings(cfg);
  if (vfx) {
    vfx.applyGraphicsSettings({
      quality: cfg.graphics_quality,
      fpsLimit: cfg.fps_limit,
      shakeIntensity: cfg.shake_intensity,
    });
  }

  // Sync top nameplate & nickname fields without overwriting mid-edit focus
  const nick = (cfg.nickname || "").trim();
  if ($("input-nickname") && document.activeElement !== $("input-nickname")) {
    $("input-nickname").value = nick;
  }
  if ($("set-nickname") && document.activeElement !== $("set-nickname")) {
    $("set-nickname").value = nick;
  }
  if ($("nameplate-text")) {
    $("nameplate-text").textContent = nick ? `大名：${nick}` : "未起名 · 点这里报上大名";
  }
  if ($("set-nick-badge")) {
    const check = validateNickname(nick);
    $("set-nick-badge").textContent = check.ok ? "有效" : "待填写";
    $("set-nick-badge").className = `pill ${check.ok ? "green" : ""}`;
  }

  // Sync mirror & update modal field
  if ($("input-mirror-prefix") && document.activeElement !== $("input-mirror-prefix")) {
    $("input-mirror-prefix").value = cfg.github_mirror_prefix || "";
  }
  platformInfo.mirrorPrefix = cfg.github_mirror_prefix || "";

  // Sync quick header buttons
  const muteLabel = cfg.muted ? "声音：静音" : "声音：开";
  if ($("btn-mute-sfx")) $("btn-mute-sfx").textContent = muteLabel;
  if ($("btn-game-mute")) $("btn-game-mute").textContent = muteLabel;
  if ($("ptt-pill") && !voice.transmitting) {
    $("ptt-pill").textContent = `按住 ${formatKeyLabel(cfg.key_ptt)} 开麦`;
  }
  if ($("btn-toggle-joystick")) {
    const modeLabelMap = { off: "关", fixed: "固定", floating: "浮动", auto: inputMgr.joystickEnabled ? "开" : "关" };
    $("btn-toggle-joystick").textContent = `摇杆：${modeLabelMap[cfg.joystick_mode] || "自动"}`;
  }

  syncSettingsModalUI(cfg);
}

function syncSettingsModalUI(cfg) {
  if (!$("settings-modal")) return;
  const presetEl = $("set-mirror-preset");
  const customMirrorEl = $("set-mirror-custom");
  if (presetEl && customMirrorEl) {
    const match = MIRROR_PRESETS.find((p) => p.value !== "__custom__" && p.value === (cfg.github_mirror_prefix || ""));
    presetEl.value = match ? match.value : "__custom__";
    if (document.activeElement !== customMirrorEl) {
      customMirrorEl.value = cfg.github_mirror_prefix || "";
    }
  }

  document.querySelectorAll("[data-quality]").forEach((b) => {
    b.classList.toggle("active", b.getAttribute("data-quality") === cfg.graphics_quality);
  });
  document.querySelectorAll("[data-fps]").forEach((b) => {
    b.classList.toggle("active", Number(b.getAttribute("data-fps")) === Number(cfg.fps_limit));
  });
  if ($("set-shake-slider")) {
    $("set-shake-slider").value = cfg.shake_intensity;
    $("set-shake-val").textContent = `${cfg.shake_intensity}%`;
  }

  const setMuteBtn = $("btn-set-mute-toggle");
  if (setMuteBtn) {
    setMuteBtn.textContent = cfg.muted ? "声音：已一键静音" : "声音：开启中";
    setMuteBtn.className = `btn btn-sm ${cfg.muted ? "btn-danger" : "btn-success"}`;
  }
  if ($("set-master-vol")) {
    $("set-master-vol").value = cfg.master_volume;
    $("set-master-val").textContent = `${cfg.master_volume}%`;
  }
  if ($("set-bgm-vol")) {
    $("set-bgm-vol").value = cfg.bgm_volume;
    $("set-bgm-val").textContent = `${cfg.bgm_volume}%`;
  }
  if ($("set-sfx-vol")) {
    $("set-sfx-vol").value = cfg.sfx_volume;
    $("set-sfx-val").textContent = `${cfg.sfx_volume}%`;
  }
  if ($("set-voice-vol")) {
    $("set-voice-vol").value = cfg.voice_volume;
    $("set-voice-val").textContent = `${cfg.voice_volume}%`;
  }
  if ($("set-bgm-chk")) $("set-bgm-chk").checked = Boolean(cfg.bgm_enabled);
  if ($("set-sfx-chk")) $("set-sfx-chk").checked = Boolean(cfg.sfx_enabled);
  if ($("set-voice-chk")) $("set-voice-chk").checked = Boolean(cfg.voice_enabled);

  if ($("set-pc-sens")) {
    $("set-pc-sens").value = cfg.pc_sensitivity;
    $("set-pc-sens-val").textContent = `${cfg.pc_sensitivity}%`;
  }
  document.querySelectorAll("[data-keybind]").forEach((b) => {
    const field = b.getAttribute("data-keybind");
    const capturing = state.capturingKeyField === field;
    b.classList.toggle("capturing", capturing);
    b.textContent = capturing ? "请按键…" : formatKeyLabel(cfg[field]);
  });

  document.querySelectorAll("[data-joy-mode]").forEach((b) => {
    b.classList.toggle("active", b.getAttribute("data-joy-mode") === cfg.joystick_mode);
  });
  if ($("set-joy-size")) {
    $("set-joy-size").value = cfg.joystick_size;
    $("set-joy-size-val").textContent = `${cfg.joystick_size}%`;
  }
  if ($("set-joy-opacity")) {
    $("set-joy-opacity").value = cfg.joystick_opacity;
    $("set-joy-opacity-val").textContent = `${cfg.joystick_opacity}%`;
  }
  if ($("set-haptic-chk")) $("set-haptic-chk").checked = Boolean(cfg.haptic_enabled);
}

function initMirrorPresetSelect() {
  const sel = $("set-mirror-preset");
  if (!sel) return;
  sel.innerHTML = MIRROR_PRESETS.map((p) => `<option value="${esc(p.value)}">${esc(p.label)}</option>`).join("");
}

function openSettingsModal(defaultTab = "general") {
  state.capturingKeyField = null;
  document.body.dataset.capturingKey = "0";
  state.resetConfirmArmed = false;
  if ($("btn-set-reset")) $("btn-set-reset").textContent = "恢复默认";
  switchSettingsTab(defaultTab);
  syncSettingsModalUI(getSettings());
  $("settings-modal").classList.remove("hidden");
}

function switchSettingsTab(tabName) {
  state.capturingKeyField = null;
  document.body.dataset.capturingKey = "0";
  document.querySelectorAll("[data-settings-tab]").forEach((b) => {
    b.classList.toggle("active", b.getAttribute("data-settings-tab") === tabName);
  });
  document.querySelectorAll("[data-settings-pane]").forEach((p) => {
    p.classList.toggle("hidden", p.getAttribute("data-settings-pane") !== tabName);
  });
}

function requireNicknameAndRun(actionFn) {
  const raw = $("input-nickname").value;
  const check = validateNickname(raw);
  if (check.ok) {
    $("input-nickname").value = check.clean;
    updateClientSettings({ nickname: check.clean }, platformInfo);
    actionFn(check.clean);
    return;
  }

  state.pendingNickAction = actionFn;
  const row = $("nick-row-wrap");
  if (row) {
    row.classList.remove("nick-shake");
    void row.offsetWidth;
    row.classList.add("nick-shake");
  }
  $("nick-modal-input").value = check.clean;
  $("nick-modal-err").textContent = check.reason;
  $("nick-modal-err").classList.remove("hidden");
  $("nickname-modal").classList.remove("hidden");
  setTimeout(() => $("nick-modal-input")?.focus(), 40);
}

async function bootstrapApp() {
  await initPlatformInfo();
  document.body.classList.toggle("platform-android", platformInfo.isAndroid);
  document.body.classList.toggle("platform-pc", !platformInfo.isAndroid);
  connectLocalHeartbeat();

  initMirrorPresetSelect();
  subscribeSettings(applyAllClientSettings);
  const cfg = await initClientSettings(platformInfo);

  const verText = `版本 v${platformInfo.appVersion} · ${platformInfo.isAndroid ? "Android端" : "PC端"}`;
  $("app-version-pill").textContent = verText;
  $("upd-cur-ver").textContent = `v${platformInfo.appVersion}`;
  if ($("set-version-info")) {
    $("set-version-info").textContent = `当前 ${verText} · 协议 v${platformInfo.protocolVersion}`;
  }

  if (platformInfo.isAndroid) {
    $("host-connect-box").classList.add("hidden");
    $("connect-grid").classList.add("android-single");
    $("mobile-game-feed").append($("center-stats"), $("csgo-feed"));
    $("offline-setup").classList.toggle("hidden", !platformInfo.hasOfflineGame);
    $("join-box-desc").innerHTML =
      "手机端请蹭 <strong>PC 房主</strong> 开的局（推荐 PC 开“只开房当裁判”+ 樱花映射 TCP 隧道，贴上<strong>地址:端口</strong>就能丝滑直连）。";
  }

  applyAllClientSettings(cfg);
  silentStartupUpdateCheck();
}

async function silentStartupUpdateCheck() {
  try {
    const res = await checkForUpdates(platformInfo.mirrorPrefix);
    state.latestReleaseInfo = res;
    if (res.ok && res.has_update) {
      $("update-dot")?.classList.remove("hidden");
      showToast(`有新版本 v${res.latest_version} 啦，点左上角“瞄一眼新版”去升级！`);
    }
  } catch (_) {}
}

async function openUpdateModal(autoCheck = true) {
  $("update-modal").classList.remove("hidden");
  $("upd-cur-ver").textContent = `v${platformInfo.appVersion}`;
  $("input-mirror-prefix").value = platformInfo.mirrorPrefix || "";

  let st = null;
  try {
    st = await getUpdateDownloadStatus();
  } catch (_) {}

  if (state.latestReleaseInfo) {
    renderUpdateCheckResult(state.latestReleaseInfo);
  }

  if (st && st.status === "downloading") {
    const pct = Math.max(0, Math.min(100, Number(st.percent || 0)));
    $("upd-progress-wrap").classList.remove("hidden");
    $("upd-progress-fill").style.width = `${pct}%`;
    $("upd-progress-text").textContent = `${pct}%`;
    $("btn-upd-download").disabled = true;
    $("btn-upd-apply").classList.add("hidden");
    $("upd-message").textContent = `正在继续下载更新包…（${pct}%）`;
    pollUpdateDownload();
    return;
  }

  if (st && st.status === "ready") {
    $("upd-progress-wrap").classList.remove("hidden");
    $("upd-progress-fill").style.width = "100%";
    $("upd-progress-text").textContent = "100%";
    $("btn-upd-download").classList.add("hidden");
    $("btn-upd-apply").classList.remove("hidden");
    $("upd-message").textContent = "下好啦！点“装上并重启！”马上体验最新版。";
    return;
  }

  if (autoCheck) {
    runManualUpdateCheck();
  }
}

async function runManualUpdateCheck() {
  $("upd-message").textContent = "正在去 GitHub 瞄一眼有没有新版…";
  $("upd-btn-state")?.remove?.();
  $("btn-upd-download").classList.add("hidden");
  $("btn-upd-apply").classList.add("hidden");
  const mirror = $("input-mirror-prefix").value.trim();
  const res = await checkForUpdates(mirror);
  state.latestReleaseInfo = res;
  renderUpdateCheckResult(res);
}

function renderUpdateCheckResult(res) {
  if (!res) return;
  const dlBtn = $("btn-upd-download");
  const applyBtn = $("btn-upd-apply");
  const notesEl = $("upd-notes");

  if (!res.ok) {
    $("upd-latest-ver").textContent = "没连上";
    $("upd-message").textContent = res.error || "这会儿连不上 GitHub，在设置里换个加速镜像试试？";
    notesEl.classList.add("hidden");
    dlBtn.classList.add("hidden");
    applyBtn.classList.add("hidden");
    return;
  }

  $("upd-latest-ver").textContent = res.latest_version ? `v${res.latest_version}` : res.tag_name || "--";
  if (res.release_notes) {
    notesEl.textContent = res.release_notes;
    notesEl.classList.remove("hidden");
  } else {
    notesEl.classList.add("hidden");
  }

  if (res.has_update) {
    $("update-dot")?.classList.remove("hidden");
    if (res.asset) {
      $("upd-message").textContent = `发现新版 v${res.latest_version}！（包名：${res.asset.name}）`;
      dlBtn.disabled = false;
      dlBtn.classList.remove("hidden");
    } else {
      $("upd-message").textContent = `发现新版 v${res.latest_version}，但没匹配到这个平台的包，去 GitHub 页面手动下载吧！`;
      dlBtn.classList.add("hidden");
    }
  } else {
    $("update-dot")?.classList.add("hidden");
    $("upd-message").textContent = `已经是最新版啦（v${platformInfo.appVersion}），放心开黑！`;
    dlBtn.classList.add("hidden");
  }
}

function stopUpdatePoll() {
  if (state.updatePollTimer) {
    clearTimeout(state.updatePollTimer);
    state.updatePollTimer = null;
  }
}

function pollUpdateDownload() {
  stopUpdatePoll();
  let errStreak = 0;
  const step = async () => {
    state.updatePollTimer = null;
    if ($("update-modal")?.classList.contains("hidden")) return;
    try {
      const st = await getUpdateDownloadStatus();
      errStreak = 0;
      const wrap = $("upd-progress-wrap");
      const fill = $("upd-progress-fill");
      const text = $("upd-progress-text");

      if (st.status === "idle") {
        wrap.classList.add("hidden");
        $("btn-upd-download").disabled = false;
        return;
      }

      wrap.classList.remove("hidden");
      const pct = Math.max(0, Math.min(100, Number(st.percent || 0)));
      fill.style.width = `${pct}%`;
      text.textContent = `${pct}%`;

      if (st.status === "ready") {
        $("upd-message").textContent = "下好啦！点“装上并重启！”马上体验最新版。";
        $("btn-upd-download").classList.add("hidden");
        $("btn-upd-apply").classList.remove("hidden");
        return;
      }
      if (st.status === "error") {
        $("upd-message").textContent = st.error || "下载半路断了，换个加速镜像再试一下？";
        $("btn-upd-download").disabled = false;
        return;
      }
    } catch (_) {
      errStreak += 1;
      if (errStreak >= 6) {
        $("upd-message").textContent = "获取下载进度失败，请稍后重试。";
        $("btn-upd-download").disabled = false;
        return;
      }
    }
    state.updatePollTimer = setTimeout(step, 350);
  };
  state.updatePollTimer = setTimeout(step, 350);
}

$("btn-open-update").addEventListener("click", () => openUpdateModal(true));
$("btn-lobby-update").addEventListener("click", () => openUpdateModal(true));
$("btn-upd-close").addEventListener("click", () => {
  stopUpdatePoll();
  $("update-modal").classList.add("hidden");
});
$("btn-upd-check").addEventListener("click", () => runManualUpdateCheck());

$("btn-save-mirror").addEventListener("click", async () => {
  const mirror = $("input-mirror-prefix").value.trim();
  updateClientSettings({ github_mirror_prefix: mirror }, platformInfo);
  const res = await saveMirrorPrefix(mirror);
  if (res.ok) {
    showToast("好嘞，镜像地址已经记下来了！");
  }
});

$("btn-upd-download").addEventListener("click", async () => {
  const asset = state.latestReleaseInfo?.asset;
  if (!asset) return;
  const mirror = $("input-mirror-prefix").value.trim();
  const dlBtn = $("btn-upd-download");
  dlBtn.disabled = true;
  $("upd-progress-wrap").classList.remove("hidden");
  $("upd-message").textContent = `正在疯狂拉取 ${asset.name}…`;
  try {
    const res = await startUpdateDownload(asset.download_url, asset.name, mirror, asset.size || 0);
    if (res && res.ok === false) {
      dlBtn.disabled = false;
      $("upd-progress-wrap").classList.add("hidden");
      $("upd-message").textContent = res.error || "下载启动失败，请检查地址或镜像。";
      return;
    }
    pollUpdateDownload();
  } catch (err) {
    dlBtn.disabled = false;
    $("upd-progress-wrap").classList.add("hidden");
    $("upd-message").textContent = err?.message || "下载请求失败，请稍后重试。";
  }
});

$("btn-upd-apply").addEventListener("click", async () => {
  const res = await applyDownloadedUpdate();
  if (!res.ok) {
    showToast(res.error || "没调起安装器，请再试一次。", true);
    return;
  }
  showToast(res.message || "马上装完重启，稍等两秒…");
});

$("btn-vm-close").addEventListener("click", () => {
  $("version-mismatch-modal").classList.add("hidden");
});
$("btn-vm-update").addEventListener("click", () => {
  $("version-mismatch-modal").classList.add("hidden");
  openUpdateModal(true);
});

$("btn-toggle-joystick").addEventListener("click", () => {
  const cur = getSettings().joystick_mode;
  const nextMode = cur === "off" ? (platformInfo.isAndroid ? "fixed" : "auto") : "off";
  updateClientSettings({ joystick_mode: nextMode }, platformInfo);
});

// ------------------------------------------------------------------
// Transport & Handshake Validation
// ------------------------------------------------------------------

function sendWs(obj) {
  if (state.transport && state.transport.isOpen()) {
    state.transport.sendText(JSON.stringify(obj));
  }
}

function sendGameAction(action) {
  if (state.offline) {
    const session = state.offline;
    if (session.actionPending) return;
    session.actionPending = true;
    clearTimeout(session.timer);
    runOfflineCommand(session, { type: "game_action", action }).finally(() => {
      session.actionPending = false;
    });
    return;
  }
  sendWs({ type: "game_action", action });
}

async function runOfflineCommand(session, command) {
  try {
    const message = await requestOfflineGame(command);
    if (state.offline !== session) return;
    if (message && message.type !== "offline_retry") handleServerMessage(message);
    if (command.type === "start" && message?.type !== "state") {
      state.offline = null;
      document.body.classList.remove("single-player");
    } else if (message && (message.type !== "error" || command.type === "game_action") &&
        state.game?.phase !== "game_over") {
      clearTimeout(session.timer);
      session.timer = setTimeout(() => runOfflineCommand(session, { type: "tick" }), 260);
    }
  } catch (error) {
    if (state.offline !== session) return;
    showToast(error.message || "单机对局无法继续。", true);
    if (command.type === "start") {
      state.offline = null;
      document.body.classList.remove("single-player");
    }
  }
}

const offlineCount = $("offline-player-count");
for (let count = 4; count <= 15; count++) {
  offlineCount.add(new Option(`${count} 人（你 + ${count - 1} AI）`, String(count), count === 6, count === 6));
}

$("offline-setup").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!platformInfo.hasOfflineGame || state.offline || state.transport) return;
  const nickname = validateNickname($("input-nickname").value);
  const start = $("btn-start-offline");
  start.disabled = true;
  start.textContent = "正在开局…";
  state.offline = { timer: null, actionPending: false };
  state.chatMessages = [];
  document.body.classList.add("single-player");
  await runOfflineCommand(state.offline, {
    type: "start", name: nickname.ok ? nickname.clean : "玩家", count: Number(offlineCount.value),
  });
  start.disabled = false;
  start.textContent = "开始单机";
});

function connectToRoom(rawAddr, nickname, { asSpectator = false, spectatorHost = false } = {}) {
  if (state.offline) return;
  if (state.transport) {
    state.transport.close();
    state.transport = null;
  }

  let transport;
  try {
    transport = createRoomTransport(rawAddr, {
      onOpen: () => {
        sendWs({
          type: "join",
          name: nickname,
          client_id: getSettings().client_id || "",
          app_version: platformInfo.appVersion,
          protocol_version: platformInfo.protocolVersion,
          platform: platformInfo.platform,
          as_spectator: Boolean(asSpectator),
          spectator_host: Boolean(spectatorHost),
        });
      },
      onText: (rawText) => {
        let msg;
        try {
          msg = JSON.parse(rawText);
        } catch {
          return;
        }
        handleServerMessage(msg);
      },
      onBinary: (buf) => {
        voice.handleIncomingFrame(buf);
      },
      onError: (errText) => {
        showToast(errText || "连不上房主啦，点一下“测测通不通”看看端口开没开。", true);
      },
      onClose: () => {
        if (state.transport === transport) {
          state.transport = null;
          state.you = null;
          state.lobby = null;
          if (state.winVoiceTimer) {
            clearTimeout(state.winVoiceTimer);
            state.winVoiceTimer = null;
          }
          state.game = null;
          resetInteractiveGameState();
          $("prompt-modal").classList.add("hidden");
          showScreen("connect");
          showToast("哎呀，和房主走散了，检查下网络再连吧。", true);
        }
      },
    });
  } catch (err) {
    showToast(err.message || "地址格式无效。", true);
    return;
  }
  state.transport = transport;
}

function handleServerMessage(msg) {
  if (msg.type === "version_mismatch") {
    if (state.transport) {
      const t = state.transport;
      state.transport = null;
      t.close();
    }
    $("vm-message").textContent = msg.message || "客户端版本与房主不一致，无法加入。";
    $("vm-host-ver").textContent = msg.host_version ? `v${msg.host_version}` : "--";
    $("vm-client-ver").textContent = msg.client_version ? `v${msg.client_version}` : `v${platformInfo.appVersion}`;
    $("version-mismatch-modal").classList.remove("hidden");
    return;
  }
  if (msg.type === "error") {
    showToast(msg.message || "操作失败", true);
    return;
  }
  if (msg.type === "welcome") {
    if (msg.reclaimed) {
      showToast("重连成功，已重新接管原托管席位！");
    }
    showScreen("lobby");
    return;
  }
  if (msg.type === "chat_message" && msg.message) {
    state.chatMessages.push(msg.message);
    if (state.chatMessages.length > 80) state.chatMessages = state.chatMessages.slice(-80);
    renderChatMessages();
    return;
  }
  if (msg.type === "player_emoji") {
    spawnSeatEmoji(msg.seat, msg.emoji);
    return;
  }
  if (msg.type === "player_interaction") {
    spawnSeatInteraction(msg.from_seat, msg.target_seat, msg.kind);
    return;
  }
  if (msg.type === "voice_state") {
    const isSpeaking = Boolean(msg.speaking);
    if (state.lobby) {
      (state.lobby.players || []).forEach((lp, idx) => {
        if (lp.player_id === msg.player_id) {
          lp.speaking = isSpeaking;
          if (!isSpeaking) state.speakingTimers.delete(idx);
        }
      });
      (state.lobby.spectators || []).forEach((sp, sIdx) => {
        if (sp.player_id === msg.player_id) {
          sp.speaking = isSpeaking;
          if (!isSpeaking) state.speakingTimers.delete(100 + sIdx);
        }
      });
    }
    updateSpeakingRings();
    return;
  }
  if (msg.type === "state") {
    state.you = msg.you;
    state.lobby = msg.lobby;
    if (Array.isArray(msg.lobby?.chat_history)) {
      state.chatMessages = msg.lobby.chat_history;
    }
    const prevPhase = state.game ? state.game.phase : null;
    state.game = msg.game;

    if (!state.game) {
      state.targetMode = null;
      state.guardTargetSeat = null;
      state.hoveredCardType = null;
      state.openEmojiMenu = false;
      state.openInteractSeat = null;
      state.lastGameOverShown = false;
      state.discardSelected.clear();
      state.lastEventId = 0;
      state.lastFeedCount = 0;
      state.lastFeedMaxId = 0;
      state.lastDrawFeedCount = 0;
      $("prompt-modal").classList.add("hidden");
      $("self-death-overlay").classList.add("hidden");
      $("gameover-banner-overlay")?.classList.add("hidden");
      $("guard-amount-bar").classList.add("hidden");
      $("gameover-center-bar").classList.add("hidden");
      $("vfx-dom-layer").innerHTML = "";
      showScreen("lobby");
      renderLobby();
    } else {
      if (prevPhase === null || (prevPhase === "game_over" && state.game.phase !== "game_over")) {
        state.lastEventId = 0;
        state.lastFeedCount = 0;
        state.lastFeedMaxId = 0;
        state.lastDrawFeedCount = 0;
        state.lastChatRenderCount = 0;
        state.lastGameOverShown = false;
        const feedEl = $("csgo-feed");
        if (feedEl) feedEl.innerHTML = "";
        $("gameover-banner-overlay")?.classList.add("hidden");
        if (prevPhase === "game_over") {
          sound.restartBgm();
        }
      }
      showScreen("game");
      ensureVfx();
      renderGame();
      renderChatMessages();
      processNewEvents(state.game.events || []);
    }
  }
}

// ------------------------------------------------------------------
// DOM Animations: Draw Fly/Flip, Seat Card-Play Pop-Up, Death Slash, Self Death "死", Cut-In
// ------------------------------------------------------------------

function triggerShake() {
  const stage = $("table-stage");
  if (!stage) return;
  stage.classList.remove("table-shake");
  void stage.offsetWidth;
  stage.classList.add("table-shake");
}

function triggerCameraPunch(heavy = false) {
  const stage = $("table-stage");
  if (!stage) return;
  stage.classList.remove("camera-punch", "table-shake");
  void stage.offsetWidth;
  stage.classList.add(heavy ? "camera-punch" : "table-shake");
}

function triggerSeatJuice(seat, juiceClass = "juice-bounce") {
  if (!seat) return;
  if (vfx) {
    vfx.triggerSeatSpring(seat, juiceClass === "hit-flash" ? 1.35 : 0.9);
  }
  if (juiceClass === "hit-flash") {
    inputMgr.haptic(22);
  }
  const pod = document.querySelector(`[data-seat-pod="${seat}"]`);
  if (!pod) return;
  pod.classList.remove("juice-bounce", "hit-flash");
  void pod.offsetWidth;
  pod.classList.add(juiceClass);
}

function spawnFloatText(seat, text, color) {
  const layer = $("vfx-dom-layer");
  const pos = getSeatStagePos(seat);
  if (!layer || !pos) return;
  const el = document.createElement("div");
  el.className = "float-badge";
  el.style.left = `${pos.x}px`;
  el.style.top = `${pos.y - 26}px`;
  el.style.color = color;
  el.textContent = text;
  layer.appendChild(el);
  setTimeout(() => el.remove(), 1300);
}

function spawnSeatPlayedCard(seat, cardType) {
  const layer = $("vfx-dom-layer");
  const pos = getSeatStagePos(seat);
  const cm = CARD_META[cardType];
  if (!layer || !pos || !cm) return;

  const el = document.createElement("div");
  el.className = "seat-played-card";
  el.style.left = `${pos.x}px`;
  el.style.top = `${pos.y}px`;
  el.style.borderColor = cm.color;
  el.innerHTML = `
    <div style="width:100%;display:flex;justify-content:space-between;font-size:13px;font-weight:800;color:${cm.color};">
      <span>${cm.name}</span>
      <span>${cm.badge}</span>
    </div>
    ${getCardSvg(cardType)}
  `;
  layer.appendChild(el);
  setTimeout(() => el.remove(), 1800);
}

function spawnSeatDeathSlash(seat) {
  const layer = $("vfx-dom-layer");
  const pos = getSeatStagePos(seat);
  if (!layer || !pos) return;
  const el = document.createElement("div");
  el.className = "seat-death-slash";
  el.style.left = `${pos.x}px`;
  el.style.top = `${pos.y}px`;
  el.innerHTML = `
    <svg viewBox="0 0 240 130">
      <defs>
        <linearGradient id="dSlashGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#ef4444" stop-opacity="0" />
          <stop offset="35%" stop-color="#ffffff" stop-opacity="1" />
          <stop offset="65%" stop-color="#ff2e4c" stop-opacity="1" />
          <stop offset="100%" stop-color="#ef4444" stop-opacity="0" />
        </linearGradient>
      </defs>
      <path d="M18 16 L222 114" stroke="url(#dSlashGrad)" stroke-width="14" stroke-linecap="round"/>
      <path d="M40 105 L200 25" stroke="#fca5a5" stroke-width="5" stroke-linecap="round" opacity="0.8"/>
    </svg>
  `;
  layer.appendChild(el);
  setTimeout(() => el.remove(), 1400);
}

function triggerSelfDeathOverlay() {
  const el = $("self-death-overlay");
  if (!el) return;
  if (state.selfDeathTimer) {
    clearTimeout(state.selfDeathTimer);
    state.selfDeathTimer = null;
  }
  el.classList.remove("hidden");
  el.innerHTML = `
    <div class="self-death-slash-beam"></div>
    <div class="self-death-char">死</div>
  `;
  el.style.animation = "none";
  void el.offsetWidth;
  el.style.animation = "";
  state.selfDeathTimer = setTimeout(() => {
    el.classList.add("hidden");
  }, 2200);
}

function spawnDrawAnimation(seat, cardType) {
  const layer = $("vfx-dom-layer");
  const stage = $("table-stage");
  const targetPos = getSeatStagePos(seat);
  if (!layer || !stage || !targetPos) return;
  const sr = stage.getBoundingClientRect();
  const cx = sr.width / 2;
  const cy = sr.height * 0.48;

  const isSpectator = Boolean(state.you?.is_spectator || state.game?.is_spectator);
  const showFace = Boolean(
    cardType && ((seat === state.game?.my_seat && !isSpectator) || (isSpectator && state.game?.god_view))
  );
  const el = document.createElement("div");
  el.className = `fly-card ${showFace ? "flip-in" : "card-back show"}`;
  el.style.left = `${cx}px`;
  el.style.top = `${cy}px`;

  if (showFace) {
    const cm = CARD_META[cardType];
    el.style.borderColor = "#1e2540";
    el.innerHTML = `
      <span style="font-size:14px;font-weight:900;color:${cm?.color || "#1e2540"};">${cm?.name || ""}</span>
      ${getCardSvg(cardType)}
      <span style="font-size:10px;font-weight:800;color:#5a678a;">入手牌</span>
    `;
  } else {
    el.innerHTML = `<span style="font-size:12px;font-weight:900;color:#ffe066;">KillMom</span>`;
  }
  layer.appendChild(el);

  const holdMs = showFace ? 520 : 160;
  setTimeout(() => {
    el.style.left = `${targetPos.x}px`;
    el.style.top = `${targetPos.y}px`;
    el.style.transform = "translate(-50%, -50%) scale(0.45)";
    el.style.opacity = "0";
  }, holdMs);

  setTimeout(() => el.remove(), holdMs + 560);
}

function showCutIn(iconHtml, title, sub, borderColor = "#ffc312") {
  const el = $("skill-cutin");
  if (!el) return;
  if (state.cutinTimer) {
    clearTimeout(state.cutinTimer);
    state.cutinTimer = null;
  }
  el.classList.remove("hidden");
  el.style.borderTopColor = "#1e2540";
  el.style.borderBottomColor = borderColor;
  el.innerHTML = `
    ${iconHtml}
    <div>
      <div style="font-size:16px;font-weight:900;color:#1e2540;letter-spacing:1px;">${esc(title)}</div>
      <div style="font-size:12px;font-weight:800;color:#5a678a;">${esc(sub)}</div>
    </div>
  `;
  el.style.animation = "none";
  void el.offsetWidth;
  el.style.animation = "";
  state.cutinTimer = setTimeout(() => {
    el.classList.add("hidden");
  }, 1520);
}

function spawnVoiceLineBubble(seat, roleId, kind = "skill") {
  const line = ROLE_VOICE_LINES[roleId]?.[kind];
  if (!line) return;
  const layer = $("vfx-dom-layer");
  const stage = $("table-stage");
  if (!layer || !stage) return;

  const seatKey = seat != null ? String(seat) : "stage";
  layer.querySelectorAll(`.voice-line-bubble[data-voice-seat="${seatKey}"]`).forEach((n) => n.remove());

  const sr = stage.getBoundingClientRect();
  let x = sr.width / 2;
  let y = Math.max(82, sr.height * 0.24);

  if (seat != null && kind !== "win") {
    const pod = document.querySelector(`[data-seat-pod="${seat}"]`);
    const pos = getSeatStagePos(seat);
    if (pod && pos) {
      const pr = pod.getBoundingClientRect();
      x = Math.max(96, Math.min(sr.width - 96, pos.x));
      y = Math.max(54, pr.top - sr.top - 8);
    } else if (pos) {
      x = Math.max(96, Math.min(sr.width - 96, pos.x));
      y = Math.max(54, pos.y - 52);
    }
  } else if (kind === "win") {
    x = sr.width / 2;
    y = Math.max(88, sr.height * 0.22);
  }

  const roleName = ROLE_META[roleId]?.name || "";
  const el = document.createElement("div");
  el.className = `voice-line-bubble kind-${kind}`;
  el.dataset.voiceSeat = seatKey;
  el.style.left = `${x}px`;
  el.style.top = `${y}px`;
  el.innerHTML = `
    ${roleName ? `<span class="voice-line-role-tag">${esc(roleName)}</span>` : ""}
    <span class="voice-line-text">「${esc(line)}」</span>
  `;
  layer.appendChild(el);
  setTimeout(() => el.remove(), 2550);
}

function triggerRoleVoice(roleId, kind = "skill", seat = null) {
  if (!roleId || !ROLE_VOICE_LINES[roleId]?.[kind]) return false;
  spawnVoiceLineBubble(seat, roleId, kind);
  sound.playRoleVoice(roleId, kind).catch(() => {});
  return true;
}

function pickGameOverVoiceTarget(g, winner, isSpectator) {
  const players = Array.isArray(g?.players) ? g.players : [];
  if (!players.length || !winner) return null;
  if (!isSpectator && g?.my_seat != null) {
    const me = players.find((p) => p.seat === g.my_seat);
    if (me && me.role && ROLE_VOICE_LINES[me.role] && (me.faction === winner || me.role === winner)) {
      return { roleId: me.role, seat: me.seat };
    }
  }
  if (winner === "mom") {
    const mom = players.find((p) => p.role === "mom") || players.find((p) => p.faction === "mom");
    if (mom?.role) return { roleId: mom.role, seat: mom.seat };
  } else if (winner === "killer") {
    const aliveKiller =
      players.find((p) => p.faction === "killer" && p.status === "alive" && p.role) ||
      players.find((p) => p.faction === "killer" && p.role);
    if (aliveKiller?.role) return { roleId: aliveKiller.role, seat: aliveKiller.seat };
  } else {
    const solo =
      players.find((p) => p.role === winner) ||
      players.find((p) => p.faction === winner && p.role);
    if (solo?.role) return { roleId: solo.role, seat: solo.seat };
  }
  return null;
}

function processNewEvents(events) {
  const g = state.game;
  const seatName = (s) => {
    const p = g?.players?.find((x) => x.seat === s);
    return p ? `${s}号 ${p.name}` : `${s}号`;
  };
  const isSpectator = Boolean(state.you?.is_spectator || g?.is_spectator);
  let playedDeathVoiceInBatch = false;

  for (const evt of events) {
    if (evt.id <= state.lastEventId) continue;
    state.lastEventId = evt.id;
    sound.playEvent(evt.type);
    if (vfx) vfx.triggerEvent(evt);

    const mappedSkillVoiceRole = SKILL_EVENT_VOICE_ROLE[evt.type];
    if (mappedSkillVoiceRole) {
      triggerRoleVoice(mappedSkillVoiceRole, "skill", evt.source_seat ?? evt.seat ?? null);
    } else if (evt.type === "role_revealed" && evt.role === "trickster") {
      triggerRoleVoice("trickster", "skill", evt.seat ?? null);
    } else if (evt.type === "game_over") {
      const winner = evt.winner || g?.winner;
      const target = pickGameOverVoiceTarget(g, winner, isSpectator);
      if (target) {
        if (state.winVoiceTimer) {
          clearTimeout(state.winVoiceTimer);
          state.winVoiceTimer = null;
        }
        if (playedDeathVoiceInBatch) {
          state.winVoiceTimer = setTimeout(() => {
            state.winVoiceTimer = null;
            triggerRoleVoice(target.roleId, "win", target.seat);
          }, 1700);
        } else {
          triggerRoleVoice(target.roleId, "win", target.seat);
        }
      }
    }

    if (evt.type === "card_drawn") {
      spawnDrawAnimation(evt.seat, evt.card_type);
      triggerSeatJuice(evt.seat, "juice-bounce");
    } else if (evt.type === "card_strike") {
      spawnSeatPlayedCard(evt.source_seat, "strike");
      triggerSeatJuice(evt.source_seat, "juice-bounce");
    } else if (evt.type === "card_slash") {
      spawnSeatPlayedCard(evt.source_seat, "slash");
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      triggerCameraPunch(true);
      showCutIn(getCardSvg("slash"), "破防强袭 · 斩", `${seatName(evt.source_seat)} → ${seatName(evt.target_seat)}`, "#ffb800");
    } else if (evt.type === "card_dodge") {
      spawnSeatPlayedCard(evt.seat, "dodge");
      triggerSeatJuice(evt.seat, "juice-bounce");
      spawnFloatText(evt.seat, "闪避!", "#26b7ff");
      if (evt.damage_kind === "killer_skill") spawnSkillAccent(evt.seat, "killer-dodge", "闪避");
    } else if (evt.type === "card_peach") {
      spawnSeatPlayedCard(evt.source_seat, "peach");
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      triggerSeatJuice(evt.target_seat, "juice-bounce");
      const label = evt.mode === "revive" ? "复活!" : evt.mode === "cure" ? "解毒!" : "+1♥";
      spawnFloatText(evt.target_seat, label, "#ff5ca8");
    } else if (evt.type === "card_nullify") {
      spawnSeatPlayedCard(evt.seat, "nullify");
      triggerSeatJuice(evt.seat, "juice-bounce");
      spawnFloatText(evt.seat, "无懈可击!", "#0e7490");
    } else if (evt.type === "card_ex_nihilo") {
      spawnSeatPlayedCard(evt.source_seat, "ex_nihilo");
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      spawnFloatText(evt.source_seat, `+${evt.count || 2}牌`, "#1d4ed8");
    } else if (evt.type === "card_swap_hand") {
      spawnSeatPlayedCard(evt.source_seat, "swap_hand");
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      triggerSeatJuice(evt.target_seat, "juice-bounce");
      spawnFloatText(evt.target_seat, "手牌互换!", "#7c3aed");
    } else if (evt.type === "card_imperial_edict") {
      spawnSeatPlayedCard(evt.source_seat, "imperial_edict");
      triggerCameraPunch(true);
      const sub = evt.mode === "draw_all" ? "全场各摸 1 张牌！" : "其余玩家禁疗 1 回合！";
      showCutIn(getCardSvg("imperial_edict"), "锦囊 · 天子敕令", `${seatName(evt.source_seat)}：${sub}`, "#fbbf24");
    } else if (evt.type === "card_borrow_arrows") {
      spawnSeatPlayedCard(evt.seat, "borrow_arrows");
      triggerSeatJuice(evt.seat, "juice-bounce");
      spawnFloatText(evt.seat, "草船借箭!", "#0284c7");
    } else if (evt.type === "borrow_arrows_gain") {
      triggerSeatJuice(evt.seat, "juice-bounce");
      spawnFloatText(evt.seat, `借箭 +${evt.count}`, "#0284c7");
    } else if (evt.type === "card_miracle_heal") {
      spawnSeatPlayedCard(evt.source_seat, "miracle_heal");
      triggerSeatJuice(evt.target_seat, "juice-bounce");
      spawnFloatText(evt.target_seat, "妙手回春!", "#059669");
    } else if (evt.type === "card_purify") {
      spawnSeatPlayedCard(evt.seat, "purify");
      triggerSeatJuice(evt.seat, "juice-bounce");
      spawnFloatText(evt.seat, "净化!", "#0d9488");
    } else if (evt.type === "card_anti_heal") {
      spawnSeatPlayedCard(evt.source_seat, "anti_heal");
      triggerSeatJuice(evt.target_seat, "hit-flash");
      spawnFloatText(evt.target_seat, "禁疗!", "#c2410c");
    } else if (evt.type === "card_poison") {
      spawnSeatPlayedCard(evt.source_seat, "poison");
      triggerSeatJuice(evt.source_seat, "juice-bounce");
    } else if (evt.type === "poison_damage") {
      triggerCameraPunch(false);
      triggerSeatJuice(evt.target_seat, "hit-flash");
      spawnFloatText(evt.target_seat, evt.first_reveal ? "毒发显形 -1♥" : "毒发 -1♥", "#7e22ce");
    } else if (evt.type === "card_peach_garden") {
      spawnSeatPlayedCard(evt.source_seat, "peach_garden");
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      (evt.healed_seats || []).forEach((s) => {
        triggerSeatJuice(s, "juice-bounce");
        spawnFloatText(s, "+1♥", "#15803d");
      });
    } else if (evt.type === "card_chaos") {
      spawnSeatPlayedCard(evt.source_seat, "chaos");
      triggerSeatJuice(evt.source_seat, "juice-bounce");
    } else if (evt.type === "chaos_triggered") {
      triggerSeatJuice(evt.seat, "hit-flash");
      spawnFloatText(evt.seat, "混沌!", "#a21caf");
      spawnSeatDizzyStars(evt.seat);
    } else if (evt.type === "skill_cactus") {
      triggerCameraPunch(true);
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      spawnSkillAccent(evt.source_seat, "cactus", "免伤");
      if (evt.target_seat) flySkillEffect(evt.source_seat, evt.target_seat, "cactus", "反伤");
      showCutIn(getRoleSvg("cactus"), "仙人掌 · 荆棘", `${seatName(evt.source_seat)} 抵消伤害并反伤 1 血`, "#22c55e");
    } else if (evt.type === "skill_madman") {
      triggerSeatJuice(evt.seat, "juice-bounce");
      spawnSkillAccent(evt.seat, "madman", `+${evt.drawn} 牌`);
      const ownHand = !isSpectator && evt.seat === g.my_seat ? $("hand-cards") : null;
      for (let index = 0; index < evt.drawn; index++) {
        flySkillEffect(ownHand ? evt.seat : null, ownHand || evt.seat, "draw", "🂠", 220 + index * 110);
      }
      showCutIn(getRoleSvg("madman"), "疯子 · 疯狂抽牌", `${seatName(evt.seat)} 自扣 1 血，抽 ${evt.drawn} 牌`, "#fb7185");
    } else if (evt.type === "undead_immortal") {
      triggerSeatJuice(evt.seat, "juice-bounce");
      spawnSkillAccent(evt.seat, "undead");
      showCutIn(getRoleSvg("undead"), "亡灵 · 不灭显现", `${seatName(evt.seat)} 濒死超1轮暴露身份！`, "#6366f1");
    } else if (evt.type === "mom_passive_revive") {
      triggerCameraPunch(false);
      triggerSeatJuice(evt.seat, "juice-bounce");
      spawnSkillAccent(evt.seat, "mom");
      spawnFloatText(evt.seat, "母爱复苏 +1♥", "#15994d");
      showCutIn(getRoleSvg("mom"), "妈妈 · 母爱复苏", `${seatName(evt.seat)} 首次流血自动1血复活！`, "#2ed573");
    } else if (evt.type === "skill_lock_cancelled") {
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      triggerSeatJuice(evt.target_seat, "juice-bounce");
      spawnFloatText(evt.source_seat, "同阵营解锁!", "#0284c7");
    } else if (evt.type === "card_wine") {
      spawnSeatPlayedCard(evt.seat || evt.source_seat, "wine");
      triggerSeatJuice(evt.seat || evt.source_seat, "juice-bounce");
      spawnFloatText(evt.seat || evt.source_seat, evt.mode === "self_save" ? "酒·自救!" : "酒 +1伤!", "#a855f7");
    } else if (evt.type === "card_crossbow") {
      spawnSeatPlayedCard(evt.source_seat, "crossbow");
      triggerCameraPunch(true);
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      showCutIn(getCardSvg("crossbow"), `诸葛连弩 · ${evt.count}连发`, `${seatName(evt.source_seat)} → ${seatName(evt.target_seat)}`, "#ef4444");
    } else if (evt.type === "card_steal") {
      spawnSeatPlayedCard(evt.source_seat, "steal");
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      spawnFloatText(evt.target_seat, "被顺牌!", "#38bdf8");
    } else if (evt.type === "card_dismantle") {
      spawnSeatPlayedCard(evt.source_seat, "dismantle");
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      spawnFloatText(evt.target_seat, "被拆牌!", "#fb923c");
    } else if (evt.type === "card_duel_start") {
      spawnSeatPlayedCard(evt.source_seat, "duel");
      triggerCameraPunch(true);
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      showCutIn(getCardSvg("duel"), "锦囊 · 决斗", `${seatName(evt.source_seat)} 挑战 ${seatName(evt.target_seat)}！`, "#be123c");
    } else if (evt.type === "card_duel_strike") {
      spawnSeatPlayedCard(evt.seat, "strike");
      triggerSeatJuice(evt.seat, "juice-bounce");
      spawnFloatText(evt.seat, `决斗杀 #${evt.count}`, "#ff4d4f");
    } else if (evt.type === "card_duel_resolved") {
      triggerCameraPunch(false);
      triggerSeatJuice(evt.winner_seat, "juice-bounce");
      spawnFloatText(evt.winner_seat, "决斗胜!", "#2ed573");
    } else if (evt.type === "card_harvest_start") {
      spawnSeatPlayedCard(evt.source_seat, "harvest");
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      showCutIn(getCardSvg("harvest"), "锦囊 · 五谷丰登", `${seatName(evt.source_seat)} 亮出 ${(evt.pool || []).length} 张牌全员选牌！`, "#ca8a04");
    } else if (evt.type === "card_harvest_pick") {
      triggerSeatJuice(evt.seat, "juice-bounce");
      const cname = CARD_META[evt.card?.type]?.name || "牌";
      spawnFloatText(evt.seat, `拿【${cname}】`, "#ca8a04");
    } else if (evt.type === "card_savage_assault") {
      spawnSeatPlayedCard(evt.source_seat, "savage_assault");
      triggerCameraPunch(true);
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      showCutIn(getCardSvg("savage_assault"), "锦囊 · 南蛮入侵", `${seatName(evt.source_seat)} 发起全场冲锋！`, "#f59e0b");
    } else if (evt.type === "card_arrow_barrage") {
      spawnSeatPlayedCard(evt.source_seat, "arrow_barrage");
      triggerCameraPunch(true);
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      showCutIn(getCardSvg("arrow_barrage"), "锦囊 · 万箭齐发", `${seatName(evt.source_seat)} 齐射箭雨！`, "#38bdf8");
    } else if (evt.type === "card_aoe_defend") {
      spawnSeatPlayedCard(evt.seat, evt.card_needed || "strike");
      triggerSeatJuice(evt.seat, "juice-bounce");
      spawnFloatText(evt.seat, "挡住!", "#38bdf8");
    } else if (evt.type === "damage") {
      triggerCameraPunch(false);
      triggerSeatJuice(evt.target_seat, "hit-flash");
      const maxNote = evt.reduce_max_hp ? ` (-${evt.reduce_max_hp}上限)` : "";
      const amountText = evt.source_seat === evt.target_seat &&
        g.players.some((p) => p.seat === evt.target_seat && p.role === "madman")
        ? `−${evt.amount} 血`
        : `-${evt.amount}♥${maxNote}`;
      spawnFloatText(evt.target_seat, amountText, "#ff4757");
      if (evt.damage_kind === "loyalist_skill") {
        spawnSkillAccent(evt.target_seat, "loyalist");
      } else if (evt.damage_kind === "killer_skill") {
        spawnSkillAccent(evt.target_seat, "killer", "命中");
      }
    } else if (evt.type === "player_dead") {
      triggerCameraPunch(true);
      triggerSeatJuice(evt.seat, "hit-flash");
      sound.playEvent("card_slash");
      spawnSeatDeathSlash(evt.seat);
      const isLocalSelf = !isSpectator && evt.seat === g?.my_seat;
      const deadPlayer = g?.players?.find((p) => p.seat === evt.seat);
      if (isLocalSelf) {
        if (!seatCardImpacts.has(evt.seat)) {
          triggerSelfDeathOverlay();
        }
        const selfRole = deadPlayer?.role || evt.role;
        if (selfRole && selfRole !== "unknown") {
          if (triggerRoleVoice(selfRole, "death", evt.seat)) {
            playedDeathVoiceInBatch = true;
          }
        }
      } else {
        const isPublicOrGod = Boolean(
          deadPlayer?.revealed || g?.god_view || g?.phase === "game_over"
        );
        const visibleRole =
          deadPlayer?.role && deadPlayer.role !== "unknown" ? deadPlayer.role : null;
        if (isPublicOrGod && visibleRole) {
          if (triggerRoleVoice(visibleRole, "death", evt.seat)) {
            playedDeathVoiceInBatch = true;
          }
        }
      }
    } else if (evt.type === "skill_guard") {
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      triggerSeatJuice(evt.target_seat, "juice-bounce");
      spawnSkillAccent(evt.source_seat, "guard");
      spawnCardImpact(evt.target_seat, "guard_target", "守护");
      flySkillEffect(evt.source_seat, evt.target_seat, "guard", "♥");
      spawnFloatText(evt.source_seat, `-${evt.amount}♥`, "#db2777");
      spawnFloatText(evt.target_seat, `+${evt.amount}♥`, "#2ed573");
      showCutIn(getRoleSvg("guard"), "守卫 · 生命守护", `${seatName(evt.source_seat)} 为 ${seatName(evt.target_seat)} 守护转移 ${evt.amount} 血`, "#1e90ff");
    } else if (evt.type === "skill_loyalist") {
      triggerCameraPunch(true);
      triggerSeatJuice(evt.source_seat, "hit-flash");
      spawnSkillAccent(evt.source_seat, "loyalist_target", "忠烈");
      if (evt.target_seat != null) {
        spawnCardImpact(evt.target_seat, "loyalist_target", "爆破");
        flySkillEffect(evt.source_seat, evt.target_seat, "loyalist", "💥");
      }
      showCutIn(getRoleSvg("loyalist"), "忠臣 · 忠烈自爆", `${seatName(evt.source_seat)} 引爆炸药包`, "#ffc312");
    } else if (evt.type === "skill_cowboy_lock") {
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      showCutIn(getRoleSvg("cowboy"), "牛仔 · 午时已到", `${seatName(evt.source_seat)} 锁定 ${seatName(evt.target_seat)} 开始蓄力！`, "#f59e0b");
    } else if (evt.type === "skill_cowboy_fire") {
      triggerCameraPunch(true);
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      spawnSkillAccent(evt.target_seat, "cowboy");
      showCutIn(getRoleSvg("cowboy"), `牛仔 · 午时开枪 (${evt.damage}伤)`, `${seatName(evt.source_seat)} → ${seatName(evt.target_seat)}`, "#ff2e4c");
    } else if (evt.type === "skill_knight") {
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      spawnSkillAccent(evt.source_seat, "knight");
      spawnSkillAccent(evt.target_seat, "knight");
      showCutIn(getRoleSvg("knight"), "骑士 · 骑士决斗", `${seatName(evt.source_seat)} 锁定 ${seatName(evt.target_seat)} 展开决斗`, "#38bdf8");
    } else if (evt.type === "skill_doctor") {
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      triggerSeatJuice(evt.target_seat, "juice-bounce");
      spawnSkillAccent(evt.source_seat, "doctor", "救治");
      spawnCardImpact(evt.target_seat, "doctor_target", `+${evt.restored ?? evt.hp} 血`);
      flySkillEffect(evt.source_seat, evt.target_seat, "doctor", "✚");
      spawnFloatText(evt.target_seat, `复活至 ${evt.hp}♥`, "#10b981");
      showCutIn(getRoleSvg("doctor"), "医生 · 起死回生", `${seatName(evt.source_seat)} 救活了 ${seatName(evt.target_seat)}`, "#10b981");
    } else if (evt.type === "skill_detective") {
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      spawnSkillAccent(evt.source_seat, "detective", "查验");
      spawnCardImpact(evt.target_seat, "detective_target", "查明");
      flySkillEffect(evt.source_seat, evt.target_seat, "detective", "🔍");
      showCutIn(getRoleSvg("detective"), "侦探 · 真相大白", `${seatName(evt.source_seat)} 查明并公开 ${seatName(evt.target_seat)} 身份`, "#60a5fa");
    } else if (evt.type === "skill_assassin_hit") {
      triggerCameraPunch(true);
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      triggerSeatJuice(evt.target_seat, "hit-flash");
      spawnCardImpact(evt.target_seat, "assassin", "命中");
      showCutIn(getRoleSvg("assassin"), "刺客 · 刺杀命中", `${seatName(evt.source_seat)} 猜中并公开 ${seatName(evt.target_seat)} 身份！`, "#ff2e4c");
    } else if (evt.type === "skill_assassin_miss") {
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      spawnSkillAccent(evt.source_seat, "assassin-miss", "未中");
      showCutIn(getRoleSvg("assassin"), "刺客 · 刺杀失手", `${seatName(evt.source_seat)} 猜测落空，身份已暴露`, "#ff6b81");
    } else if (evt.type === "skill_killer") {
      triggerCameraPunch(true);
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      spawnSkillAccent(evt.source_seat, "killer", "出手");
      showCutIn(getRoleSvg("killer"), "杀手 · 斩杀", `${seatName(evt.source_seat)} 突袭 ${seatName(evt.target_seat)}`, "#ff4757");
    } else if (evt.type === "skill_lord") {
      triggerCameraPunch(false);
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      spawnSkillAccent(evt.source_seat, "lord", "领域");
      spawnCardImpact(evt.target_seat, "lord_target", evt.deferred ? "下回合" : "压制");
      flySkillEffect(evt.source_seat, evt.target_seat, "lord", "♛");
      showCutIn(getRoleSvg("lord"), "领主 · 领域压制",
        evt.deferred ? `${seatName(evt.target_seat)} 下回合生效` : `${seatName(evt.target_seat)} 已被压制`, "#be123c");
    } else if (evt.type === "skill_reaper") {
      triggerCameraPunch(true);
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      triggerSeatJuice(evt.target_seat, "hit-flash");
      spawnCardImpact(evt.target_seat, "reaper", evt.outcome === "dying" ? "亡灵濒死" : "出局");
      showCutIn(getRoleSvg("reaper"), "死神 · 死亡收割", `${seatName(evt.source_seat)} → ${seatName(evt.target_seat)}`, "#a855f7");
    } else if (evt.type === "bounty_contract" && !isSpectator && evt.seat === g.my_seat) {
      showCutIn(getRoleSvg("bounty"), "赏金猎人 · 契约生效", `已加入${g.players.find((p) => p.seat === evt.seat)?.faction_name || ""}`, "#ca8a04");
    } else if (evt.type === "bounty_rogue") {
      triggerCameraPunch(false);
      triggerSeatJuice(evt.seat, "juice-bounce");
      spawnSkillAccent(evt.seat, "bounty", "赏金令");
      showCutIn(getRoleSvg("bounty"), "赏金猎人 · 赏金令", `${seatName(evt.seat)} 已公开转为独狼`, "#ca8a04");
    } else if (evt.type === "lord_triggered") {
      triggerSeatJuice(evt.seat, "juice-bounce");
      showCutIn(getRoleSvg("assassin"), "刺客 · 临终敕令", `${seatName(evt.seat)} 即将公布一名玩家真实身份`, "#ff6b81");
    } else if (evt.type === "skill_demon") {
      triggerCameraPunch(false);
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      spawnSkillAccent(evt.source_seat, "demon", "单挑");
      spawnCardImpact(evt.target_seat, "demon_target", "单挑");
      flySkillEffect(evt.source_seat, evt.target_seat, "demon", "⚔");
      showCutIn(getRoleSvg("demon"), "恶魔之子 · 生死单挑", `${seatName(evt.source_seat)} 挑战 ${seatName(evt.target_seat)}`, "#9c51ff");
    } else if (evt.type === "skill_echo") {
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      spawnSkillAccent(evt.source_seat, "echo", "复制");
      spawnCardImpact(evt.target_seat, "echo_target", "回响");
      flySkillEffect(evt.source_seat, evt.target_seat, "echo", "〰");
      showCutIn(getRoleSvg("echo"), "回声 · 人格复制", `${seatName(evt.source_seat)} 复制了 ${seatName(evt.target_seat)} 的能力（技能保密）`, "#7c3aed");
    } else if (evt.type === "skill_echo_secret" && !isSpectator && evt.seat === g.my_seat) {
      showToast(`你已复制 ${evt.target_seat}号 的技能：【${evt.copied_role_name} · ${evt.copied_skill_name}】`, false);
    } else if (evt.type === "skill_vampire") {
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      triggerSeatJuice(evt.target_seat, "hit-flash");
      spawnSkillAccent(evt.source_seat, "vampire", "猩红");
      spawnCardImpact(evt.target_seat, "vampire_target", "标记");
      flySkillEffect(evt.source_seat, evt.target_seat, "vampire", "🩸");
      spawnFloatText(evt.target_seat, "-1♥ 猩红标记", "#f43f5e");
      if (evt.healed > 0) spawnFloatText(evt.source_seat, `+${evt.healed}♥`, "#2ed573");
      showCutIn(getRoleSvg("vampire"), "吸血鬼 · 猩红注入", `${seatName(evt.source_seat)} 标记了 ${seatName(evt.target_seat)}`, "#be123c");
    } else if (evt.type === "vampire_drain") {
      triggerSeatJuice(evt.target_seat, "hit-flash");
      spawnSkillAccent(evt.source_seat, "vampire", "汲取");
      spawnCardImpact(evt.target_seat, "vampire_target", "-1♥");
      spawnFloatText(evt.target_seat, "-1♥ 吸取", "#f43f5e");
      if (evt.healed > 0) spawnFloatText(evt.source_seat, `+${evt.healed}♥`, "#2ed573");
    } else if (evt.type === "skill_ghost") {
      triggerSeatJuice(evt.seat, "juice-bounce");
      spawnSkillAccent(evt.seat, "ghost", "虚空");
      showCutIn(getRoleSvg("ghost"), "幽灵 · 遁入虚空", `${seatName(evt.seat)} 全解控进入虚空 ${evt.turns || 2} 回合`, "#0284c7");
    } else if (evt.type === "skill_succubus") {
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      triggerSeatJuice(evt.target_seat, "juice-bounce");
      spawnSkillAccent(evt.source_seat, "succubus", "魅惑");
      spawnCardImpact(evt.target_seat, "succubus_target", evt.mom_exposed ? "暴露" : "魅惑");
      flySkillEffect(evt.source_seat, evt.target_seat, "succubus", "💗");
      const joinedLabel = evt.joined_faction === "echo" ? "独立阵营" : "杀手阵营";
      showCutIn(
        getRoleSvg("succubus"),
        evt.mom_exposed ? "魅魔 · 暴露妈妈" : "魅魔 · 魅惑",
        evt.mom_exposed
          ? `${seatName(evt.target_seat)} 竟是【妈妈】，身份已暴露！`
          : `${seatName(evt.target_seat)} 被魅惑归入${joinedLabel}！`,
        evt.joined_faction === "echo" ? "#7c3aed" : "#db2777"
      );
    } else if (evt.type === "skill_alchemist") {
      triggerSeatJuice(evt.seat, "juice-bounce");
      spawnSkillAccent(evt.seat, "alchemist", "炼金");
      showCutIn(getRoleSvg("alchemist"), "炼金术师 · 炼金术", `${seatName(evt.seat)} 炼化转化了 ${evt.count || 1} 张牌`, "#0d9488");
    } else if (evt.type === "skill_bishop") {
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      triggerSeatJuice(evt.target_seat, "juice-bounce");
      spawnSkillAccent(evt.source_seat, "bishop", "赐福");
      spawnCardImpact(evt.target_seat, "bishop_target", "圣光");
      flySkillEffect(evt.source_seat, evt.target_seat, "bishop", "✨");
      showCutIn(getRoleSvg("bishop"), "主教 · 圣光赐福", `${seatName(evt.source_seat)} 为 ${seatName(evt.target_seat)} 赐福 3 回合`, "#d97706");
    } else if (evt.type === "bishop_blessing") {
      const bMap = { heal: "赐福回复/回春 ✨", damage_boost: "赐福下次伤害 +1 ⚔", draw: "赐福额外摸 1 牌 🃏" };
      spawnCardImpact(evt.target_seat, "bishop_target", "赐福");
      spawnFloatText(evt.target_seat, bMap[evt.effect] || "圣光赐福 ✨", "#d97706");
    } else if (evt.type === "skill_emperor") {
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      spawnSkillAccent(evt.source_seat, "emperor", "御驾");
      showCutIn(getRoleSvg("emperor"), "皇帝 · 御驾亲征", `${seatName(evt.source_seat)} ${evt.turns || 2}回合免疫全部非伤害负面效果`, "#b45309");
    } else if (evt.type === "skill_thief") {
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      triggerSeatJuice(evt.target_seat, "hit-flash");
      spawnSkillAccent(evt.source_seat, "thief", "盗窃");
      spawnCardImpact(evt.target_seat, "thief_target", `-${evt.count}牌`);
      flySkillEffect(evt.target_seat, evt.source_seat, "thief", "💰");
      spawnFloatText(evt.source_seat, `盗取 ${evt.count} 牌`, "#4f46e5");
      showCutIn(getRoleSvg("thief"), "窃贼 · 妙手盗窃", `${seatName(evt.source_seat)} 拿走了 ${seatName(evt.target_seat)} 全部 ${evt.count} 张手牌`, "#4f46e5");
    } else if (evt.type === "duel_tie" || evt.type === "duel_resolved") {
      const choices = { rock: "✊ 石头", paper: "✋ 布", scissors: "✌ 剪刀" };
      const tied = evt.type === "duel_tie";
      const first = choices[tied ? evt.choice : evt.challenger_choice];
      const second = choices[tied ? evt.choice : evt.target_choice];
      spawnSkillAccent(evt.challenger_seat, "duel-choice", first);
      spawnSkillAccent(evt.target_seat, "duel-choice", second);
      showCutIn(skillArt("demon"), tied ? "平局，重新猜拳" : "生死单挑 · 揭晓",
        `${evt.challenger_seat}号 ${first} · ${evt.target_seat}号 ${second}${tied ? "" : ` · ${evt.winner_seat}号胜`}`, "#9c51ff");
    }
  }
}

const EMOJI_OPTIONS = [
  { id: "like", glyph: "👍", label: "点赞" },
  { id: "dislike", glyph: "👎", label: "倒赞" },
  { id: "laugh", glyph: "😂", label: "大笑" },
  { id: "cry", glyph: "😭", label: "哭泣" },
  { id: "angry", glyph: "😡", label: "生气" },
  { id: "shock", glyph: "😮", label: "吃惊" },
  { id: "question", glyph: "❓", label: "疑问" },
];

const INTERACT_OPTIONS = [
  { id: "pat", glyph: "🫳", label: "摸头" },
  { id: "egg", glyph: "🥚", label: "丢鸡蛋" },
  { id: "tomato", glyph: "🍅", label: "丢番茄" },
  { id: "dislike", glyph: "👎", label: "倒赞" },
  { id: "like", glyph: "👍", label: "点赞" },
  { id: "shit", glyph: "💩", label: "丢SHIT" },
];

function spawnSeatEmoji(seat, emojiId) {
  const layer = $("vfx-dom-layer");
  const pos = getSeatStagePos(seat);
  const opt = EMOJI_OPTIONS.find((e) => e.id === emojiId);
  if (!layer || !pos || !opt) return;
  const g = state.game;
  const isSelf = g && !g.is_spectator && !state.you?.is_spectator && seat === g.my_seat;
  const pod = document.querySelector(`[data-seat-pod="${seat}"]`);
  const podHalfW = pod ? pod.getBoundingClientRect().width * 0.5 : 100;

  const el = document.createElement("div");
  el.className = `emoji-pop-bubble ${isSelf ? "pos-top" : "pos-right"}`;
  el.style.left = isSelf ? `${pos.x}px` : `${pos.x + podHalfW + 26}px`;
  el.style.top = isSelf ? `${pos.y - 68}px` : `${pos.y}px`;
  el.innerHTML = `<span class="emoji-pop-glyph">${opt.glyph}</span>`;
  layer.appendChild(el);
  sound.playSfx("dodge", 0.3);
  setTimeout(() => el.remove(), 1900);
}

function spawnSeatInteraction(fromSeat, targetSeat, kind) {
  const layer = $("vfx-dom-layer");
  const fromPos = getSeatStagePos(fromSeat);
  const toPos = getSeatStagePos(targetSeat);
  const opt = INTERACT_OPTIONS.find((x) => x.id === kind);
  if (!layer || !fromPos || !toPos || !opt) return;

  const flyer = document.createElement("div");
  flyer.className = "interact-fly-item";
  flyer.textContent = opt.glyph;
  flyer.style.left = `${fromPos.x}px`;
  flyer.style.top = `${fromPos.y}px`;
  layer.appendChild(flyer);

  const start = performance.now();
  const duration = 430;
  const stepFly = (now) => {
    const t = Math.min(1, (now - start) / duration);
    const ease = 1 - Math.pow(1 - t, 2);
    const x = fromPos.x + (toPos.x - fromPos.x) * ease;
    const y = fromPos.y + (toPos.y - fromPos.y) * ease - Math.sin(t * Math.PI) * 52;
    flyer.style.left = `${x}px`;
    flyer.style.top = `${y}px`;
    flyer.style.transform = `translate(-50%, -50%) scale(${0.95 + Math.sin(t * Math.PI) * 0.45}) rotate(${Math.round(t * 240)}deg)`;
    if (t < 1) {
      requestAnimationFrame(stepFly);
      return;
    }
    flyer.remove();
    const curTargetPos = getSeatStagePos(targetSeat) || toPos;
    const impact = document.createElement("div");
    impact.className = `interact-impact interact-${kind}`;
    impact.style.left = `${curTargetPos.x}px`;
    impact.style.top = `${kind === "pat" ? curTargetPos.y - 42 : curTargetPos.y}px`;
    impact.innerHTML = `
      <span class="interact-impact-glyph">${opt.glyph}</span>
      ${kind === "pat" ? '<span class="interact-pat-label">乖巧摸摸头~</span>' : ""}
    `;
    layer.appendChild(impact);
    if (kind === "pat" || kind === "like") {
      triggerSeatJuice(targetSeat, "juice-bounce");
      sound.playSfx("peach", 0.34);
    } else {
      triggerSeatJuice(targetSeat, "hit-flash");
      sound.playSfx("damage", 0.35);
    }
    setTimeout(() => impact.remove(), 1450);
  };
  requestAnimationFrame(stepFly);
}

function spawnSeatDizzyStars(seat) {
  const layer = $("vfx-dom-layer");
  const pos = getSeatStagePos(seat);
  if (!layer || !pos) return;
  const el = document.createElement("div");
  el.className = "seat-dizzy-stars";
  el.style.left = `${pos.x}px`;
  el.style.top = `${pos.y - 46}px`;
  el.innerHTML = `
    <span class="dizzy-star s1">★</span>
    <span class="dizzy-star s2">✦</span>
    <span class="dizzy-star s3">★</span>
  `;
  layer.appendChild(el);
  setTimeout(() => el.remove(), 1850);
}

function spawnSkillAccent(seat, key, label = "") {
  const layer = $("vfx-dom-layer");
  const pod = document.querySelector(`[data-seat-pod="${seat}"]`);
  if (!layer || !pod) return;
  const bounds = layer.getBoundingClientRect();
  const card = pod.getBoundingClientRect();
  const artHtml = skillArt(key);
  const accent = document.createElement("div");
  accent.className = `role-effect role-effect-${key}${artHtml.includes("skill-art-svg") ? " role-effect-svg" : ""}`;
  accent.style.left = `${Math.min(bounds.width - 24, card.right - bounds.left - 21)}px`;
  accent.style.top = `${card.top - bounds.top + Math.min(30, card.height / 2)}px`;
  accent.innerHTML = `${artHtml}${label ? `<strong>${esc(label)}</strong>` : ""}`;
  layer.appendChild(accent);
  setTimeout(() => accent.remove(), 1300);
  pod.classList.add("role-effect-active");
  clearTimeout(seatEffectTimers.get(seat));
  seatEffectTimers.set(seat, setTimeout(() => {
    seatEffectTimers.delete(seat);
    document.querySelector(`[data-seat-pod="${seat}"]`)?.classList.remove("role-effect-active");
  }, key === "cowboy" ? 380 : 1300));
}

function cardImpactMarkup(seat) {
  const effect = seatCardImpacts.get(seat);
  if (!effect) return "";
  const visual = hasSkillArt(effect.key)
    ? skillArt(effect.key)
    : `<img src="/static/assets/roles/${effect.key}-hit.jpg" alt="" />`;
  return `<span class="role-card-impact role-card-impact-${effect.key}">
    ${visual}
    <strong>${esc(effect.label)}</strong>
  </span>`;
}

function spawnCardImpact(seat, key, label) {
  const effect = { key, label };
  seatCardImpacts.set(seat, effect);
  const selector = `[data-seat-pod="${seat}"]`;
  const pod = document.querySelector(selector);
  pod?.querySelector(".role-card-impact")?.remove();
  pod?.insertAdjacentHTML("afterbegin", cardImpactMarkup(seat));
  setTimeout(() => {
    if (seatCardImpacts.get(seat) !== effect) return;
    seatCardImpacts.delete(seat);
    document.querySelector(selector)?.querySelector(".role-card-impact")?.remove();
  }, 1050);
}

function flySkillEffect(fromSeat, to, key, label, delay = 0) {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const getBounds = (seat) => document.querySelector(`[data-seat-pod="${seat}"]`)?.getBoundingClientRect();
  const target = typeof to === "number" ? getBounds(to) : to?.getBoundingClientRect();
  const source = fromSeat == null ? $("table-stage").getBoundingClientRect() : getBounds(fromSeat);
  if (!source || !target) return;
  const effect = document.createElement("div");
  effect.className = `role-effect-flight role-effect-flight-${key}`;
  effect.textContent = label;
  effect.style.left = `${source.left + source.width / 2}px`;
  effect.style.top = `${source.top + source.height / 2}px`;
  const dx = target.left + target.width / 2 - source.left - source.width / 2;
  const dy = target.top + target.height / 2 - source.top - source.height / 2;
  document.body.appendChild(effect);
  const motion = effect.animate([
    { transform: "translate(-50%, -50%) scale(.75)", opacity: 0 },
    { transform: `translate(calc(-50% + ${dx * .5}px),calc(-50% + ${dy * .5 - 28}px)) scale(1)`, opacity: 1 },
    { transform: `translate(calc(-50% + ${dx}px),calc(-50% + ${dy}px)) scale(.55)`, opacity: 0 },
  ], { duration: 620, delay, easing: "ease-in-out", fill: "both" });
  motion.onfinish = () => effect.remove();
}

function factionBadge(player, role) {
  const label = player.faction_name || role.factionName;
  return label ? `<span class="role-faction role-faction-${esc(player.faction)}" title="${esc(label)}">${esc(label)}</span>` : "";
}

function renderChatMessages() {
  const listEl = $("chat-messages");
  if (!listEl) return;
  const msgs = state.chatMessages || [];
  const wasNearBottom = listEl.scrollHeight - listEl.scrollTop - listEl.clientHeight < 34;
  if (msgs.length === 0) {
    listEl.innerHTML = `<div class="chat-empty-tip">暂无聊天消息，来聊两句吧~</div>`;
    state.lastChatRenderCount = 0;
    return;
  }
  listEl.innerHTML = msgs
    .map((m) => {
      const tag = m.is_spectator
        ? `<span class="chat-tag spec">旁观</span>`
        : m.seat
          ? `<span class="chat-tag seat">${m.seat}号</span>`
          : "";
      return `
        <div class="chat-msg-item">
          <div class="chat-msg-meta">${tag}<strong class="chat-sender">${esc(m.sender_name)}</strong></div>
          <div class="chat-msg-text">${esc(m.text)}</div>
        </div>
      `;
    })
    .join("");
  if (wasNearBottom || msgs.length > state.lastChatRenderCount) {
    listEl.scrollTop = listEl.scrollHeight;
  }
  state.lastChatRenderCount = msgs.length;
}

function sendChatText() {
  const input = $("chat-input");
  if (!input) return;
  const text = input.value.trim();
  if (!text) return;
  sendWs({ type: "chat_message", text });
  input.value = "";
}

$("btn-chat-send")?.addEventListener("click", sendChatText);
$("chat-input")?.addEventListener("keydown", (e) => {
  e.stopPropagation();
  if (e.key === "Enter") {
    e.preventDefault();
    sendChatText();
  }
});

function syncChatPanelCollapseUI() {
  const panel = $("chat-panel");
  const btn = $("btn-chat-collapse");
  if (!panel || !btn) return;
  panel.classList.toggle("collapsed", Boolean(state.chatCollapsed));
  btn.textContent = state.chatCollapsed ? "展开" : "收起";
  btn.setAttribute("aria-expanded", String(!state.chatCollapsed));
}

$("btn-chat-collapse")?.addEventListener("click", (event) => {
  event.stopPropagation();
  if (platformInfo.isAndroid) {
    screens.game.classList.remove("mobile-chat-open");
    $("btn-mobile-chat")?.setAttribute("aria-expanded", "false");
    return;
  }
  state.chatCollapsed = !state.chatCollapsed;
  syncChatPanelCollapseUI();
});

$("btn-mobile-chat").addEventListener("click", (event) => {
  const open = screens.game.classList.toggle("mobile-chat-open");
  event.currentTarget.setAttribute("aria-expanded", String(open));
  if (open) {
    state.chatCollapsed = false;
    syncChatPanelCollapseUI();
    $("chat-panel").scrollIntoView({ block: "nearest" });
    const chatList = $("chat-messages");
    if (chatList) chatList.scrollTop = chatList.scrollHeight;
  }
});

document.addEventListener("click", () => {
  if (state.openEmojiMenu || state.openInteractSeat !== null) {
    state.openEmojiMenu = false;
    state.openInteractSeat = null;
    renderGame();
  }
});

$("gameover-banner-overlay")?.addEventListener("click", () => {
  $("gameover-banner-overlay")?.classList.add("hidden");
});

// ------------------------------------------------------------------
// Connect Screen, Mandatory Nickname Gate & 4-Tab Settings Controls
// ------------------------------------------------------------------

$("input-nickname")?.addEventListener("change", () => {
  const clean = $("input-nickname").value.trim().slice(0, 16);
  updateClientSettings({ nickname: clean }, platformInfo);
});

$("btn-nameplate-edit")?.addEventListener("click", () => {
  state.pendingNickAction = null;
  const check = validateNickname($("input-nickname").value);
  $("nick-modal-input").value = check.clean;
  $("nick-modal-err").classList.add("hidden");
  $("nickname-modal").classList.remove("hidden");
  setTimeout(() => $("nick-modal-input")?.focus(), 40);
});

function submitNicknameGate() {
  const check = validateNickname($("nick-modal-input").value);
  if (!check.ok) {
    $("nick-modal-err").textContent = check.reason;
    $("nick-modal-err").classList.remove("hidden");
    const card = $("nickname-modal-card");
    if (card) {
      card.classList.remove("nick-shake");
      void card.offsetWidth;
      card.classList.add("nick-shake");
    }
    return;
  }
  $("nick-modal-err").classList.add("hidden");
  $("input-nickname").value = check.clean;
  updateClientSettings({ nickname: check.clean }, platformInfo);
  $("nickname-modal").classList.add("hidden");
  inputMgr.haptic(14);
  const pending = state.pendingNickAction;
  state.pendingNickAction = null;
  if (typeof pending === "function") {
    pending(check.clean);
  }
}

$("btn-nick-confirm")?.addEventListener("click", submitNicknameGate);
$("btn-nick-cancel")?.addEventListener("click", () => {
  state.pendingNickAction = null;
  $("nickname-modal").classList.add("hidden");
});
$("nick-modal-input")?.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    e.preventDefault();
    submitNicknameGate();
  }
});

// Unified 4-Tab Settings Modal Wiring
[$("btn-open-settings"), $("btn-lobby-settings"), $("btn-game-settings")].forEach((btn) => {
  btn?.addEventListener("click", () => openSettingsModal("general"));
});
$("btn-set-close")?.addEventListener("click", () => {
  state.capturingKeyField = null;
  document.body.dataset.capturingKey = "0";
  $("settings-modal").classList.add("hidden");
});
document.querySelectorAll("[data-settings-tab]").forEach((btn) => {
  btn.addEventListener("click", () => switchSettingsTab(btn.getAttribute("data-settings-tab")));
});

$("set-nickname")?.addEventListener("input", () => {
  const clean = $("set-nickname").value.trim().slice(0, 16);
  updateClientSettings({ nickname: clean }, platformInfo);
});
$("set-mirror-preset")?.addEventListener("change", () => {
  const val = $("set-mirror-preset").value;
  if (val !== "__custom__") {
    updateClientSettings({ github_mirror_prefix: val }, platformInfo);
    saveMirrorPrefix(val).catch(() => {});
  } else {
    $("set-mirror-custom")?.focus();
  }
});
$("set-mirror-custom")?.addEventListener("change", () => {
  const val = $("set-mirror-custom").value.trim();
  updateClientSettings({ github_mirror_prefix: val }, platformInfo);
  saveMirrorPrefix(val).catch(() => {});
});
$("btn-set-check-update")?.addEventListener("click", () => {
  $("settings-modal").classList.add("hidden");
  openUpdateModal(true);
});

document.querySelectorAll("[data-quality]").forEach((btn) => {
  btn.addEventListener("click", () => {
    updateClientSettings({ graphics_quality: btn.getAttribute("data-quality") }, platformInfo);
    inputMgr.haptic(12);
  });
});
document.querySelectorAll("[data-fps]").forEach((btn) => {
  btn.addEventListener("click", () => {
    updateClientSettings({ fps_limit: Number(btn.getAttribute("data-fps")) }, platformInfo);
  });
});
$("set-shake-slider")?.addEventListener("input", () => {
  updateClientSettings({ shake_intensity: Number($("set-shake-slider").value) }, platformInfo);
});
$("set-shake-slider")?.addEventListener("change", () => {
  if (state.currentScreen === "game") triggerShake();
});

$("btn-set-mute-toggle")?.addEventListener("click", () => toggleMute());
$("set-bgm-chk")?.addEventListener("change", () => {
  updateClientSettings({ bgm_enabled: $("set-bgm-chk").checked }, platformInfo);
});
$("set-sfx-chk")?.addEventListener("change", () => {
  updateClientSettings({ sfx_enabled: $("set-sfx-chk").checked }, platformInfo);
});
$("set-voice-chk")?.addEventListener("change", () => {
  updateClientSettings({ voice_enabled: $("set-voice-chk").checked }, platformInfo);
});

const bindVolSlider = (id, key, channel) => {
  const el = $(id);
  if (!el) return;
  el.addEventListener("input", () => {
    updateClientSettings({ [key]: Number(el.value), muted: false }, platformInfo);
  });
  el.addEventListener("change", () => sound.playPreviewTone(channel));
  el.addEventListener("pointerup", () => sound.playPreviewTone(channel));
};
bindVolSlider("set-master-vol", "master_volume", "sfx");
bindVolSlider("set-bgm-vol", "bgm_volume", "bgm");
bindVolSlider("set-sfx-vol", "sfx_volume", "sfx");
bindVolSlider("set-voice-vol", "voice_volume", "sfx");

$("set-pc-sens")?.addEventListener("input", () => {
  updateClientSettings({ pc_sensitivity: Number($("set-pc-sens").value) }, platformInfo);
});
document.querySelectorAll("[data-keybind]").forEach((btn) => {
  btn.addEventListener("click", () => {
    const field = btn.getAttribute("data-keybind");
    state.capturingKeyField = state.capturingKeyField === field ? null : field;
    document.body.dataset.capturingKey = state.capturingKeyField ? "1" : "0";
    syncSettingsModalUI(getSettings());
  });
});
window.addEventListener("keydown", (e) => {
  if (!state.capturingKeyField) return;
  e.preventDefault();
  e.stopPropagation();
  const field = state.capturingKeyField;
  state.capturingKeyField = null;
  document.body.dataset.capturingKey = "0";
  const newKey = e.key;
  const cur = getSettings();
  const otherField = ["key_ptt", "key_confirm", "key_cancel", "key_end_turn"].find(
    (k) => k !== field && String(cur[k]).toLowerCase() === String(newKey).toLowerCase()
  );
  if (otherField) {
    showToast(`这个键已经绑给别的功能啦，换个键试试！`, true);
    syncSettingsModalUI(cur);
    return;
  }
  updateClientSettings({ [field]: newKey }, platformInfo);
  sound.playPreviewTone("sfx");
});

document.querySelectorAll("[data-joy-mode]").forEach((btn) => {
  btn.addEventListener("click", () => {
    updateClientSettings({ joystick_mode: btn.getAttribute("data-joy-mode") }, platformInfo);
    inputMgr.haptic(12);
  });
});
$("set-joy-size")?.addEventListener("input", () => {
  updateClientSettings({ joystick_size: Number($("set-joy-size").value) }, platformInfo);
});
$("set-joy-opacity")?.addEventListener("input", () => {
  updateClientSettings({ joystick_opacity: Number($("set-joy-opacity").value) }, platformInfo);
});
$("set-haptic-chk")?.addEventListener("change", () => {
  updateClientSettings({ haptic_enabled: $("set-haptic-chk").checked }, platformInfo);
  if ($("set-haptic-chk").checked) inputMgr.haptic(20);
});

$("btn-set-reset")?.addEventListener("click", () => {
  const btn = $("btn-set-reset");
  if (!state.resetConfirmArmed) {
    state.resetConfirmArmed = true;
    btn.textContent = "确定重置？再点一次！";
    clearTimeout(state.resetConfirmTimer);
    state.resetConfirmTimer = setTimeout(() => {
      state.resetConfirmArmed = false;
      btn.textContent = "恢复默认";
    }, 3200);
    return;
  }
  clearTimeout(state.resetConfirmTimer);
  state.resetConfirmArmed = false;
  btn.textContent = "恢复默认";
  resetClientSettings(platformInfo, true);
  sound.playPreviewTone("sfx");
  showToast("全部设置已恢复默认！", false);
});

$("btn-create-room").addEventListener("click", () => {
  if (platformInfo.isAndroid) {
    return showToast("手机端不便开内网穿透，点下面“去蹭好友的局”连电脑房主最快！", true);
  }
  requireNicknameAndRun(async (nick) => {
    const port = parseInt($("input-host-port").value, 10) || 25678;
    const spectatorHost = Boolean($("chk-spectator-host").checked);
    try {
      const resp = await apiFetch("/api/host/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ port }),
      });
      const data = await resp.json();
      if (!resp.ok || !data.ok) {
        return showToast(data.error || "这桌没开起来，换个端口号试试？", true);
      }
      state.hosting = true;
      connectToRoom(`127.0.0.1:${data.port}`, nick, {
        asSpectator: spectatorHost,
        spectatorHost,
      });
    } catch {
      connectToRoom(`${location.hostname}:${port}`, nick, {
        asSpectator: spectatorHost,
        spectatorHost,
      });
    }
  });
});

$("btn-probe-room").addEventListener("click", async () => {
  const addr = $("input-join-addr").value.trim();
  if (!addr) return showToast("先贴上房主的地址再测！", true);
  try {
    const data = await probeRoom(addr);
    showToast(data.detail || (data.ok ? "通了！" : "连不上！"), !data.ok);
  } catch {
    showToast("测不通，核对下地址格式和端口再试吧！", true);
  }
});

$("btn-join-room").addEventListener("click", () => {
  const addr = $("input-join-addr").value.trim();
  const joinRole = $("select-join-role").value;
  if (!normalizeTargetAddr(addr)) {
    return showToast("地址不对哦，填像 127.0.0.1:25678 或 映射域名:端口 这样的格式！", true);
  }
  requireNicknameAndRun((nick) => {
    connectToRoom(addr, nick, { asSpectator: joinRole === "spectator", spectatorHost: false });
  });
});

// ------------------------------------------------------------------
// Lobby Rendering & Controls
// ------------------------------------------------------------------

function renderLobby() {
  const lobby = state.lobby;
  const you = state.you;
  if (!lobby || !you) return;

  const targetPlayers = lobby.settings?.player_count || 6;
  $("lobby-players-title").textContent = `牌桌席位（凑齐 ${targetPlayers} 人就能发牌）`;
  $("lobby-port-pill").textContent = `端口：${lobby.port}`;
  $("lobby-ip-pill").textContent = `局域网IP：${(lobby.local_ips || []).join(" / ")}`;
  $("lobby-count-badge").textContent = `${lobby.players.length} / ${targetPlayers}`;

  const maxSpecs = lobby.settings?.max_spectators ?? lobby.max_spectators ?? 8;
  const specs = lobby.spectators || [];
  $("lobby-spec-badge").textContent = `${specs.length} / ${maxSpecs}`;

  const rolePill = $("lobby-role-pill");
  if (you.is_spectator) {
    rolePill.textContent = you.is_host ? "身份：旁观裁判（托管）" : "身份：围观观众";
    rolePill.className = "pill blue";
    $("btn-switch-role").textContent = "我要上桌";
    $("btn-switch-role").disabled = lobby.players.length >= targetPlayers;
  } else {
    rolePill.textContent = you.is_host ? "身份：房主玩家" : "身份：上桌牌友";
    rolePill.className = "pill green";
    $("btn-switch-role").textContent = "去围观";
    $("btn-switch-role").disabled = (you.is_host && platformInfo.isAndroid) || specs.length >= maxSpecs;
  }

  const listEl = $("lobby-slot-list");
  listEl.innerHTML = "";
  for (let i = 0; i < targetPlayers; i++) {
    const p = lobby.players[i];
    const row = document.createElement("div");
    row.className = `lobby-slot ${p ? "" : "empty"}`;
    row.dataset.lobbySlot = String(i);
    if (!p) {
      row.innerHTML = `<span>空位 #${i + 1}</span><span style="color:var(--ink-muted);font-size:12px;">虚位以待，喊朋友或塞个人机吧</span>`;
    } else {
      const tags = [];
      if (p.is_host) tags.push('<span class="pill">房主</span>');
      if (p.is_bot) tags.push('<span class="pill green">人机</span>');
      if (p.platform === "android") tags.push('<span class="pill blue">手机</span>');
      if (p.player_id === you.player_id) tags.push('<span class="pill">我</span>');
      if (lobby.settings.require_player_ready) {
        tags.push(
          p.is_bot || p.is_ready
            ? '<span class="pill green">已准备</span>'
            : '<span class="pill">未准备</span>'
        );
      }
      const kickBtn =
        you.is_host && p.player_id !== you.player_id
          ? `<button class="btn btn-sm btn-danger" data-kick="${esc(p.player_id)}" data-bot="${p.is_bot ? "1" : "0"}">请出</button>`
          : "";
      row.innerHTML = `
        <div style="display:flex;align-items:center;gap:8px;">
          <strong>#${i + 1} ${esc(p.name)}</strong>
          ${tags.join("")}
        </div>
        <div>${kickBtn}</div>
      `;
    }
    listEl.appendChild(row);
  }

  const specListEl = $("lobby-spec-list");
  if (specs.length === 0) {
    specListEl.innerHTML = `<span style="font-size:12px;color:var(--ink-muted);">板凳还空着，没人围观</span>`;
  } else {
    specListEl.innerHTML = specs
      .map((sp, sIdx) => {
        const hostTag = sp.is_host ? `<span class="pill" style="padding:1px 6px;font-size:10px;">旁观房主</span>` : "";
        const selfTag = sp.player_id === you.player_id ? `<span class="pill green" style="padding:1px 6px;font-size:10px;">我</span>` : "";
        const kickBtn =
          you.is_host && sp.player_id !== you.player_id
            ? `<button class="btn btn-sm btn-danger" style="padding:2px 6px;font-size:10px;" data-kick="${esc(sp.player_id)}" data-bot="0">请出</button>`
            : "";
        return `
          <div class="spec-chip" data-lobby-spec="${sIdx}">
            <span>👁 ${esc(sp.name)}</span>
            ${hostTag}
            ${selfTag}
            ${kickBtn}
          </div>
        `;
      })
      .join("");
  }

  document.querySelectorAll("#screen-lobby [data-kick]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const pid = btn.getAttribute("data-kick");
      const isBot = btn.getAttribute("data-bot") === "1";
      sendWs({ type: isBot ? "remove_bot" : "kick_player", player_id: pid });
    });
  });

  const isHost = you.is_host;
  $("btn-add-bot").disabled = !isHost || lobby.players.length >= targetPlayers;
  $("btn-fill-bots").disabled = !isHost || lobby.players.length >= targetPlayers;
  $("btn-remove-bot").disabled = !isHost || !lobby.players.some((p) => p.is_bot);
  $("btn-start-game").disabled = !isHost || lobby.players.length !== targetPlayers;
  const readyBtn = $("btn-toggle-ready");
  if (readyBtn) {
    const mySlot = lobby.players.find((p) => p.player_id === you.player_id);
    const showReady = Boolean(lobby.settings.require_player_ready && !you.is_spectator && mySlot);
    readyBtn.classList.toggle("hidden", !showReady);
    if (showReady) {
      readyBtn.textContent = mySlot.is_ready ? "取消准备" : "准备";
      readyBtn.className = `btn btn-sm ${mySlot.is_ready ? "" : "btn-gold"}`.trim();
    }
  }
  $("settings-readonly-tip").classList.toggle("hidden", isHost);

  syncSettingsForm(lobby.settings, isHost);
  updateSpeakingRings();
}

function syncSettingsForm(settings, isHost) {
  document.querySelectorAll("[data-setting]").forEach((el) => {
    const key = el.getAttribute("data-setting");
    const val = settings[key];
    if (el.tagName === "SELECT") {
      el.value = String(val);
    } else {
      el.value = val;
    }
    el.disabled = key === "require_player_ready"
      ? !isHost || !state.you?.is_spectator
      : !isHost;
  });
  const totalFromFactions =
    Number(settings.mom_faction_count || 0) +
    Number(settings.killer_faction_count || 0) +
    Number(settings.third_faction_count || 0);
  const totalP = totalFromFactions >= 4 ? totalFromFactions : Number(settings.player_count || 6);
  if ($("lobby-total-players-pill")) {
    $("lobby-total-players-pill").textContent = `总人数：${totalP} 人`;
  }
  if ($("lobby-total-players-box")) {
    $("lobby-total-players-box").textContent = `${totalP} 人局`;
  }
  document.querySelectorAll("[data-weight]").forEach((el) => {
    const key = el.getAttribute("data-weight");
    el.value = settings.deck_weights[key] ?? 0;
    el.disabled = !isHost;
  });

  const enabled = new Set(settings.enabled_roles || []);
  let thirdCount = 0;
  document.querySelectorAll("[data-role-pool]").forEach((cb) => {
    const roleId = cb.getAttribute("data-role-pool");
    if (roleId === "mom") {
      cb.checked = true;
      cb.disabled = true;
    } else {
      cb.checked = enabled.has(roleId);
      cb.disabled = !isHost;
      if (cb.checked && ["demon", "bounty", "trickster", "echo"].includes(roleId)) {
        thirdCount++;
      }
    }
  });
  const poolLabel = $("role-pool-summary");
  if (poolLabel) {
    const modeNote =
      settings.role_pool_mode === "custom"
        ? `自由精准选择：已选 ${enabled.size} 个 / 需等于 ${settings.player_count} 人`
        : `系统随机池：已启用 ${enabled.size} 个职业`;
    poolLabel.textContent = `职业池勾选（${modeNote} · 第三阵营已选 ${thirdCount}/1）`;
  }
}

function pushUpdatedSettings() {
  if (!state.you?.is_host || !state.lobby) return;
  const next = {
    ...state.lobby.settings,
    deck_weights: { ...state.lobby.settings.deck_weights },
  };
  document.querySelectorAll("[data-setting]").forEach((el) => {
    const key = el.getAttribute("data-setting");
    if (key === "role_pool_mode") {
      next[key] = el.value;
    } else if (el.tagName === "SELECT") {
      next[key] = el.value === "true";
    } else {
      next[key] = parseInt(el.value, 10);
    }
  });
  document.querySelectorAll("[data-weight]").forEach((el) => {
    const key = el.getAttribute("data-weight");
    next.deck_weights[key] = parseInt(el.value, 10);
  });
  const nextRoles = ["mom"];
  document.querySelectorAll("[data-role-pool]").forEach((cb) => {
    const roleId = cb.getAttribute("data-role-pool");
    if (roleId !== "mom" && cb.checked) {
      nextRoles.push(roleId);
    }
  });
  next.enabled_roles = nextRoles;
  const clamp = (v, def, lo, hi) => {
    const n = parseInt(v, 10);
    return Number.isNaN(n) ? def : Math.max(lo, Math.min(hi, n));
  };
  next.mom_faction_count = clamp(next.mom_faction_count, 3, 1, 7);
  next.killer_faction_count = clamp(next.killer_faction_count, 2, 1, 7);
  next.third_faction_count = clamp(next.third_faction_count, 1, 0, 1);
  if (next.mom_faction_count + next.killer_faction_count + next.third_faction_count < 4) {
    next.mom_faction_count = 4 - next.killer_faction_count - next.third_faction_count;
  }
  next.player_count = Math.max(
    4,
    Math.min(15, next.mom_faction_count + next.killer_faction_count + next.third_faction_count)
  );
  sendWs({ type: "update_settings", settings: next });
}

document.querySelectorAll("[data-setting], [data-weight], [data-role-pool]").forEach((el) => {
  el.addEventListener("change", pushUpdatedSettings);
});

document.querySelectorAll("[data-rule-target]").forEach((btn) => {
  btn.addEventListener("click", () => {
    const targetId = btn.getAttribute("data-rule-target");
    const targetEl = targetId ? $(targetId) : null;
    const container = $("settings-form");
    if (targetEl && container) {
      const top = Math.max(0, targetEl.offsetTop - container.offsetTop - 4);
      container.scrollTo({ top, behavior: "smooth" });
    }
    document.querySelectorAll("[data-rule-target]").forEach((b) => {
      b.classList.toggle("active", b === btn);
    });
  });
});

$("settings-form")?.addEventListener("scroll", () => {
  const container = $("settings-form");
  if (!container) return;
  const scrollPos = container.scrollTop + 28;
  const btns = Array.from(document.querySelectorAll("[data-rule-target]"));
  let activeBtn = btns[0];
  for (const b of btns) {
    const el = $(b.getAttribute("data-rule-target"));
    if (el && el.offsetTop - container.offsetTop <= scrollPos) {
      activeBtn = b;
    }
  }
  btns.forEach((b) => b.classList.toggle("active", b === activeBtn));
});

$("btn-switch-role").addEventListener("click", () => {
  if (!state.you) return;
  sendWs({
    type: "switch_role",
    target_role: state.you.is_spectator ? "player" : "spectator",
  });
});

$("btn-add-bot").addEventListener("click", () => sendWs({ type: "add_bot" }));
$("btn-fill-bots").addEventListener("click", () => sendWs({ type: "fill_bots" }));
$("btn-remove-bot").addEventListener("click", () => sendWs({ type: "remove_bot" }));
$("btn-toggle-ready")?.addEventListener("click", () => sendWs({ type: "toggle_ready" }));
$("btn-start-game").addEventListener("click", () => sendWs({ type: "start_game" }));

$("btn-leave-room").addEventListener("click", leaveRoom);
$("btn-game-leave").addEventListener("click", () => {
  if (state.you?.is_host && state.game) {
    state.targetMode = null;
    state.guardTargetSeat = null;
    state.crossbowState = null;
    state.assassinTargetSeat = null;
    state.loyalistConfirmOpen = false;
    state.imperialEdictCardId = null;
    sendWs({ type: "restart_lobby" });
  } else {
    leaveRoom();
  }
});

function resetInteractiveGameState() {
  state.targetMode = null;
  state.guardTargetSeat = null;
  state.crossbowState = null;
  state.assassinTargetSeat = null;
  state.loyalistConfirmOpen = false;
  state.imperialEdictCardId = null;
  state.alchemistModalOpen = false;
  state.alchemistSelected.clear();
  state.hoveredCardType = null;
  state.keyboardNavActive = false;
  state.discardSelected.clear();
  screens.game?.classList.remove("mobile-chat-open");
  $("btn-mobile-chat")?.setAttribute("aria-expanded", "false");
}

async function leaveRoom() {
  resetInteractiveGameState();
  if (state.offline) {
    clearTimeout(state.offline.timer);
    state.offline = null;
    document.body.classList.remove("single-player");
    $("vfx-dom-layer").replaceChildren();
    requestOfflineGame({ type: "close" }).catch(() => {});
  }
  if (state.transport) {
    const t = state.transport;
    state.transport = null;
    t.close();
  }
  if (state.hosting) {
    state.hosting = false;
    try {
      await apiFetch("/api/host/stop", { method: "POST" });
    } catch (_) {}
  }
  if (state.winVoiceTimer) {
    clearTimeout(state.winVoiceTimer);
    state.winVoiceTimer = null;
  }
  state.game = null;
  state.lobby = null;
  state.you = null;
  $("prompt-modal").classList.add("hidden");
  $("self-death-overlay").classList.add("hidden");
  showScreen("connect");
}

function toggleMute() {
  const nextMuted = !getSettings().muted;
  updateClientSettings({ muted: nextMuted }, platformInfo);
}
$("btn-mute-sfx").addEventListener("click", toggleMute);
$("btn-game-mute").addEventListener("click", toggleMute);

const micTestBtn = $("btn-mic-test");
micTestBtn.addEventListener("pointerdown", (e) => {
  e.preventDefault();
  voice.startTalking(true);
});
micTestBtn.addEventListener("pointerup", () => voice.stopTalking());
micTestBtn.addEventListener("pointercancel", () => voice.stopTalking());
micTestBtn.addEventListener("pointerleave", () => {
  if (voice.loopback) voice.stopTalking();
});

// ------------------------------------------------------------------
// 2D Tabletop Game Rendering, Spectator HUD, CSGO Feed, Draw Feed, Inspector
// ------------------------------------------------------------------

function renderHearts(hp, maxHp, showNum = true) {
  let html = "";
  if (hp <= 0) {
    html = '<span class="heart-dot empty">♡</span>'.repeat(Math.min(maxHp, 6));
  } else {
    const normal = Math.min(hp, maxHp);
    const extra = Math.max(0, hp - maxHp);
    html = '<span class="heart-dot">♥</span>'.repeat(normal);
    if (extra > 0) {
      html += `<span class="heart-dot overmax">+${extra}♥</span>`;
    }
  }
  if (showNum) {
    html += `<span class="hp-num-pill">${hp}/${maxHp}</span>`;
  }
  return html;
}

function computeSeatPosition(rel, total) {
  if (total === 6) {
    return null; // Use tuned CSS .rel-0..rel-5 coordinates
  }
  if (rel === 0) {
    return { left: 50, top: 86 };
  }
  const theta = Math.PI / 2 + (2 * Math.PI * rel) / total;
  const cx = 46;
  const cy = 49;
  const rx = 34;
  const ry = 37;
  return {
    left: Number((cx + rx * Math.cos(theta)).toFixed(1)),
    top: Number((cy + ry * Math.sin(theta)).toFixed(1)),
  };
}

function isSeatTargetable(p) {
  const g = state.game;
  if (!g || g.is_spectator || state.you?.is_spectator) return false;
  if (g.phase === "peeking") {
    const me = g.players.find((x) => x.seat === g.my_seat);
    return me && !me.has_peeked && p.seat !== g.my_seat;
  }
  if (g.active_prompt?.type === "lord_reveal" && g.active_prompt.actor_seat === g.my_seat) {
    return (g.active_prompt.candidates || []).includes(p.seat);
  }
  if (!state.targetMode) return false;

  const me = g.players.find((x) => x.seat === g.my_seat);
  if (me?.dueling_knight_seat && p.seat !== me.seat && p.seat !== me.dueling_knight_seat) {
    return false;
  }

  const kind = state.targetMode.kind;
  const effRole = effectiveSkillRole(me);
  const isImmortalUndeadDying = Boolean(
    me && effRole === "undead" && me.status === "dying" && me.undead_immortal
  );
  if (p.seat !== me.seat && p.ghost_void_turns > 0) {
    return false;
  }
  const wardedEmperorBlocked = Boolean(
    p.seat !== me.seat &&
    p.emperor_ward_turns > 0 &&
    p.status === "alive" &&
    [
      "card_steal", "card_dismantle", "card_swap_hand",
      "card_anti_heal", "card_poison", "card_chaos",
      "skill_knight", "skill_succubus", "skill_thief", "skill_echo",
    ].includes(kind)
  );
  if (wardedEmperorBlocked) {
    return false;
  }
  if ((kind === "card_strike" || kind === "card_slash" || kind === "card_crossbow" || kind === "card_duel") && me?.ghost_void_turns > 0) {
    return false;
  }
  if ((kind === "card_strike" || kind === "card_crossbow") && me?.wine_buff) {
    return (
      p.seat !== g.my_seat &&
      (p.status === "alive" || (p.status === "dying" && p.undead_immortal))
    );
  }
  if (kind === "card_peach_any") {
    const canUndeadSelfSave = Boolean(
      isImmortalUndeadDying && p.seat === g.my_seat && p.status === "dying"
    );
    if (canUndeadSelfSave) return true;
    if (isImmortalUndeadDying && p.seat === g.my_seat) return false;
    return (
      p.status === "dying" ||
      (p.status === "alive" && p.hp < p.max_hp && (p.anti_heal_turns === 0 || p.poison_visible))
    );
  }
  if (kind === "card_slash") {
    return (
      p.seat !== g.my_seat &&
      (p.status === "alive" || (p.status === "dying" && p.undead_immortal))
    );
  }
  if (kind === "card_purify") {
    if ((me.sealed_active || me.cowboy_target_seat) && p.seat !== g.my_seat) return false;
    if (isImmortalUndeadDying && p.seat === g.my_seat) return false;
    return (
      p.status === "alive" ||
      (p.seat !== g.my_seat && p.status === "dying" && Boolean(p.miracle_heal_buff))
    );
  }
  if (kind === "card_steal" || kind === "card_dismantle") {
    return p.seat !== g.my_seat && (p.status === "alive" || p.status === "dying") && p.hand_count > 0;
  }
  if (kind === "card_duel") {
    return p.seat !== g.my_seat && p.status === "alive";
  }
  if (kind === "card_swap_hand") {
    return p.seat !== g.my_seat && (p.status === "alive" || p.status === "dying");
  }
  if (kind === "card_miracle_heal") {
    return p.status === "alive" || p.status === "dying";
  }
  if (kind === "skill_doctor") {
    return p.seat !== g.my_seat && (p.status === "dead" || p.status === "dying");
  }
  if (kind === "skill_guard_target") {
    return p.seat !== g.my_seat && p.status === "alive" && p.anti_heal_turns === 0;
  }
  if (kind === "skill_detective") {
    return p.seat !== g.my_seat && (p.status === "alive" || p.status === "dying") && !p.revealed;
  }
  if (kind === "skill_assassin") {
    return p.seat !== g.my_seat && p.status === "alive" && !p.revealed;
  }
  if (kind === "skill_reaper") {
    return p.seat !== g.my_seat && p.status === "alive" && p.hp === 1;
  }
  if (kind === "skill_echo") {
    return p.seat !== g.my_seat && p.status === "alive" && !["bounty", "trickster", "echo"].includes(p.role || "");
  }
  if (kind === "skill_succubus") {
    return (
      p.seat !== g.my_seat &&
      ((p.status === "alive" && p.hp === 1) || p.status === "dying") &&
      !(p.role === "mom" && p.revealed)
    );
  }
  if (kind === "skill_bishop") {
    return p.status === "alive";
  }
  if (kind === "skill_thief") {
    return p.seat !== g.my_seat && p.hand_count > 0;
  }
  return p.seat !== g.my_seat && p.status === "alive";
}

function handleSeatClick(seat) {
  const g = state.game;
  if (!g) return;
  if (g.is_spectator || state.you?.is_spectator) {
    const nextSeat = g.follow_seat === seat ? null : seat;
    sendWs({ type: "set_spectate_target", seat: nextSeat });
    return;
  }
  if (g.phase === "peeking") {
    const me = g.players.find((x) => x.seat === g.my_seat);
    if (me && !me.has_peeked && seat !== g.my_seat) {
      sendGameAction({ type: "peek", target_seat: seat });
    }
    return;
  }

  if (g.active_prompt?.type === "lord_reveal" && g.active_prompt.actor_seat === g.my_seat) {
    if ((g.active_prompt.candidates || []).includes(seat)) {
      sendGameAction({ type: "respond_lord_reveal", target_seat: seat });
    }
    return;
  }

  if (!state.targetMode) return;
  const tm = state.targetMode;
  state.targetMode = null;

  if (tm.kind === "card_strike") {
    sendGameAction({ type: "play_strike", card_id: tm.cardId, target_seat: seat });
  } else if (tm.kind === "card_slash") {
    sendGameAction({ type: "play_slash", card_id: tm.cardId, target_seat: seat });
  } else if (tm.kind === "card_crossbow") {
    state.crossbowState = { cardId: tm.cardId, targetSeat: seat };
  } else if (tm.kind === "card_steal") {
    sendGameAction({ type: "play_steal", card_id: tm.cardId, target_seat: seat });
  } else if (tm.kind === "card_dismantle") {
    sendGameAction({ type: "play_dismantle", card_id: tm.cardId, target_seat: seat });
  } else if (tm.kind === "card_duel") {
    sendGameAction({ type: "play_duel", card_id: tm.cardId, target_seat: seat });
  } else if (tm.kind === "card_swap_hand") {
    sendGameAction({ type: "play_swap_hand", card_id: tm.cardId, target_seat: seat });
  } else if (tm.kind === "card_miracle_heal") {
    sendGameAction({ type: "play_miracle_heal", card_id: tm.cardId, target_seat: seat });
  } else if (tm.kind === "card_anti_heal") {
    sendGameAction({ type: "play_anti_heal", card_id: tm.cardId, target_seat: seat });
  } else if (tm.kind === "card_poison") {
    sendGameAction({ type: "play_poison", card_id: tm.cardId, target_seat: seat });
  } else if (tm.kind === "card_chaos") {
    sendGameAction({ type: "play_chaos", card_id: tm.cardId, target_seat: seat });
  } else if (tm.kind === "card_purify") {
    sendGameAction({ type: "play_purify", card_id: tm.cardId, target_seat: seat });
  } else if (tm.kind === "card_peach_any") {
    const target = g.players.find((x) => x.seat === seat);
    if (target && target.status === "dying") {
      sendGameAction({ type: "play_peach_revive", card_id: tm.cardId, target_seat: seat });
    } else {
      sendGameAction({ type: "play_peach_heal", card_id: tm.cardId, target_seat: seat });
    }
  } else if (tm.kind === "skill_guard_target") {
    state.guardTargetSeat = seat;
  } else if (tm.kind === "skill_cowboy_lock") {
    sendGameAction({ type: "skill_cowboy_lock", target_seat: seat });
  } else if (tm.kind === "skill_knight") {
    sendGameAction({ type: "skill_knight", target_seat: seat });
  } else if (tm.kind === "skill_doctor") {
    sendGameAction({ type: "skill_doctor", target_seat: seat });
  } else if (tm.kind === "skill_detective") {
    sendGameAction({ type: "skill_detective", target_seat: seat });
  } else if (tm.kind === "skill_assassin") {
    state.assassinTargetSeat = seat;
  } else if (tm.kind === "skill_lord") {
    sendGameAction({ type: "skill_lord", target_seat: seat });
  } else if (tm.kind === "skill_reaper") {
    sendGameAction({ type: "skill_reaper", target_seat: seat });
  } else if (tm.kind === "skill_killer") {
    sendGameAction({ type: "skill_killer", target_seat: seat });
  } else if (tm.kind === "skill_demon") {
    sendGameAction({ type: "skill_demon", target_seat: seat });
  } else if (tm.kind === "skill_echo") {
    sendGameAction({ type: "skill_echo", target_seat: seat });
  } else if (tm.kind === "skill_vampire") {
    sendGameAction({ type: "skill_vampire", target_seat: seat });
  } else if (tm.kind === "skill_succubus") {
    sendGameAction({ type: "skill_succubus", target_seat: seat });
  } else if (tm.kind === "skill_bishop") {
    sendGameAction({ type: "skill_bishop", target_seat: seat });
  } else if (tm.kind === "skill_thief") {
    sendGameAction({ type: "skill_thief", target_seat: seat });
  }
  renderGame();
}

function _buildFeedItemEl(item, isNew) {
  const actorHtml = item.actor_seat
    ? `<span class="feed-actor">${item.actor_seat}号 ${esc(item.actor_name)}</span>`
    : "";
  const targetHtml = item.target_seat
    ? `<span class="feed-target">${item.target_seat}号 ${esc(item.target_name)}</span>`
    : item.target_name
      ? `<span class="feed-target">${esc(item.target_name)}</span>`
      : "";
  const detailHtml = item.detail ? `<span class="feed-detail">${esc(item.detail)}</span>` : "";
  const row = document.createElement("div");
  row.className = `feed-item accent-${item.accent || "gray"}${isNew ? " feed-item-new" : ""}`;
  row.dataset.feedId = String(item.id);
  row.innerHTML = `
    ${actorHtml}
    <span class="feed-mid">${getFeedIconSvg(item.icon)}<span>${esc(item.badge)}</span></span>
    ${targetHtml}
    ${detailHtml}
  `;
  return row;
}

function renderCsgoFeed(feedItems) {
  const feedEl = $("csgo-feed");
  if (!feedEl) return;

  const scrollTop = feedEl.scrollTop;
  const wasNearBottom = feedEl.scrollHeight - scrollTop - feedEl.clientHeight <= 14;

  if (!feedItems || feedItems.length === 0) {
    if (!feedEl.querySelector(".feed-empty-tip")) {
      feedEl.innerHTML = `<div class="feed-empty-tip" style="color:var(--ink-muted);font-size:12px;text-align:center;padding:24px 0;">等待开局交互播报…</div>`;
    }
    state.lastFeedCount = 0;
    state.lastFeedMaxId = 0;
    return;
  }

  feedEl.querySelector(".feed-empty-tip")?.remove();
  const latestId = feedItems[feedItems.length - 1].id || 0;
  const isReset = state.lastFeedMaxId === 0 || latestId < state.lastFeedMaxId;

  if (isReset) {
    feedEl.innerHTML = "";
    feedItems.forEach((item) => feedEl.appendChild(_buildFeedItemEl(item, false)));
    state.lastFeedMaxId = latestId;
    feedEl.scrollTop = feedEl.scrollHeight;
    state.lastFeedCount = feedItems.length;
    return;
  }

  const newItems = feedItems.filter((item) => (item.id || 0) > state.lastFeedMaxId);
  if (newItems.length > 0) {
    newItems.forEach((item) => feedEl.appendChild(_buildFeedItemEl(item, true)));
    while (feedEl.children.length > 120) {
      feedEl.removeChild(feedEl.firstElementChild);
    }
    state.lastFeedMaxId = latestId;
  }

  if (wasNearBottom) {
    feedEl.scrollTop = feedEl.scrollHeight;
  } else {
    feedEl.scrollTop = scrollTop;
  }
  state.lastFeedCount = feedItems.length;
}

function openMobileGameInfo(role, canActivate = false) {
  const dialog = $("mobile-game-info");
  const skill = $("mobile-skill-desc");
  $("mobile-game-feed").classList.toggle("hidden", Boolean(role));
  skill.classList.toggle("hidden", !role);
  $("mobile-skill-hint").classList.toggle("hidden", !canActivate);
  $("mobile-game-info-title").textContent = role
    ? `${role.name} · ${role.skillName || "技能"}`
    : "对局播报";
  skill.textContent = role?.desc || "";
  dialog.showModal();
  if (!role) {
    const feed = $("csgo-feed");
    feed.scrollTop = feed.scrollHeight;
  }
}

$("btn-mobile-game-feed").addEventListener("click", () => openMobileGameInfo());

$("my-role-panel").addEventListener("click", (event) => {
  if (!event.target.closest(".role-info-btn")) return;
  const game = state.game;
  const me = game?.players.find((player) => player.seat === game.my_seat);
  const role = ROLE_META[me?.role];
  if (!role) return;
  if (!ACTIVE_ROLE_SKILLS.has(me.role)) {
    openMobileGameInfo(role);
    return;
  }
  if (roleTapTimer !== undefined) {
    clearTimeout(roleTapTimer);
    roleTapTimer = undefined;
    if (!canClickRoleSkill(me, game)) {
      showToast("当前无法发动技能", true);
      return;
    }
    $("btn-skill-use").click();
    if (state.targetMode) $("seats-layer").scrollIntoView({ block: "nearest" });
    return;
  }
  roleTapTimer = setTimeout(() => {
    roleTapTimer = undefined;
    if (state.currentScreen === "game" && !state.you?.is_spectator &&
        $("prompt-modal").classList.contains("hidden") && !$("mobile-game-info").open) {
      openMobileGameInfo(role, true);
    }
  }, 280);
});

function positionSeatPopover(menuEl) {
  if (!menuEl) return;
  menuEl.classList.remove("open-right", "open-below", "open-above");
  menuEl.style.marginTop = "";
  const stage = $("table-stage");
  const bounds = stage ? stage.getBoundingClientRect() : { left: 0, right: window.innerWidth, top: 0, bottom: window.innerHeight };
  const minX = Math.max(8, bounds.left + 8);
  const maxX = Math.min(window.innerWidth - 8, bounds.right - 8);
  const minY = Math.max(8, bounds.top + 8);
  const maxY = Math.min(window.innerHeight - 8, bounds.bottom - 8);

  let rect = menuEl.getBoundingClientRect();
  if (rect.left < minX) {
    menuEl.classList.add("open-right");
    rect = menuEl.getBoundingClientRect();
    if (rect.right > maxX) {
      menuEl.classList.remove("open-right");
      menuEl.classList.add(rect.top > (minY + maxY) / 2 ? "open-above" : "open-below");
      rect = menuEl.getBoundingClientRect();
    }
  } else if (rect.right > maxX) {
    menuEl.classList.add(rect.top > (minY + maxY) / 2 ? "open-above" : "open-below");
    rect = menuEl.getBoundingClientRect();
  }
  if (rect.top < minY) {
    menuEl.style.marginTop = `${Math.round(minY - rect.top)}px`;
  } else if (rect.bottom > maxY) {
    menuEl.style.marginTop = `${Math.round(maxY - rect.bottom)}px`;
  }
}

function emojiControlHtml() {
  const options = EMOJI_OPTIONS.map((em) =>
    `<button type="button" class="emoji-choice-btn" data-send-emoji="${em.id}" aria-label="${em.label}" title="${em.label}">${em.glyph}</button>`
  ).join("");
  return `
    <div class="seat-side-anchor self-emoji-anchor">
      <button type="button" class="seat-side-btn seat-emoji-btn" aria-label="发送表情" aria-expanded="${state.openEmojiMenu}" title="发送表情">😊</button>
      ${state.openEmojiMenu ? `<div class="seat-emoji-menu">${options}</div>` : ""}
    </div>`;
}

function bindEmojiControls(root) {
  root.querySelector(".seat-emoji-btn")?.addEventListener("click", (event) => {
    event.stopPropagation();
    state.openInteractSeat = null;
    state.openEmojiMenu = !state.openEmojiMenu;
    renderGame();
  });
  root.querySelector(".seat-emoji-menu")?.addEventListener("click", (event) => event.stopPropagation());
  root.querySelectorAll("[data-send-emoji]").forEach((button) => {
    button.addEventListener("click", (event) => {
      event.stopPropagation();
      state.openEmojiMenu = false;
      const now = Date.now();
      if (now >= state.lastEmojiSendTs) {
        state.lastEmojiSendTs = now + 1000;
        sendWs({ type: "send_emoji", emoji: button.dataset.sendEmoji });
      } else {
        showToast("表情冷却中，稍后再发~", true);
      }
      renderGame();
    });
  });
}

function renderDrawFeed(drawItems) {
  const el = $("draw-feed");
  if (!el) return;
  const wasNearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 30;
  if (!drawItems || drawItems.length === 0) {
    el.innerHTML = `<div style="color:var(--ink-muted);font-size:11px;text-align:center;padding:18px 0;">暂无抽牌记录</div>`;
    state.lastDrawFeedCount = 0;
    return;
  }
  el.innerHTML = drawItems
    .map((d) => {
      const cls = d.kind === "skip_draw" ? "draw-feed-item skip" : "draw-feed-item";
      return `
        <div class="${cls}">
          <div style="font-weight:900;color:#1e2540;">${d.actor_seat}号 ${esc(d.actor_name)}</div>
          <div style="display:flex;justify-content:space-between;color:${d.kind === "skip_draw" ? "#5a678a" : "#0f62bd"};">
            <span>${esc(d.badge)}</span>
            <span>${esc(d.detail)}</span>
          </div>
        </div>
      `;
    })
    .join("");

  if (wasNearBottom || drawItems.length > state.lastDrawFeedCount) {
    el.scrollTop = el.scrollHeight;
  }
  state.lastDrawFeedCount = drawItems.length;
}

function renderCardDescBox(cardType) {
  const box = $("card-desc-box");
  if (!box) return;
  const cm = cardType ? CARD_META[cardType] : null;
  if (platformInfo.isAndroid) box.classList.toggle("hidden", !cm);
  if (!cm) {
    box.innerHTML = `
      <div class="card-desc-title">卡牌说明</div>
      <div class="card-desc-body">将鼠标悬停或触控点选手牌查看效果；PC滚轮/触屏滑动或虚拟摇杆可选牌。</div>
    `;
    return;
  }
  box.innerHTML = `
    <div class="card-desc-title" style="color:${cm.color};">【${cm.name}】· ${cm.badge}</div>
    <div class="card-desc-body">${esc(cm.desc)}</div>
  `;
}

function isCardUsable(card, me, g, isMyAction, isMyDiscard) {
  if (isMyDiscard) return true;
  if (!isMyAction) return false;
  const effRole = effectiveSkillRole(me);
  const isImmortalUndeadDying = effRole === "undead" && me.status === "dying" && me.undead_immortal;
  if (isImmortalUndeadDying) {
    if (card.type === "peach") {
      return g.players.some((p) => {
        if (p.seat === me.seat) {
          return true;
        }
        if (p.ghost_void_turns > 0) return false;
        if (me.dueling_knight_seat && p.seat !== me.dueling_knight_seat) return false;
        return (
          p.status === "dying" ||
          (p.status === "alive" && p.hp < p.max_hp && (p.anti_heal_turns === 0 || p.poison_visible))
        );
      });
    }
    if (card.type === "wine") {
      return true;
    }
    if (card.type === "purify") {
      if (me.sealed_active || me.cowboy_target_seat) return false;
      return g.players.some((p) => {
        if (p.seat === me.seat || p.ghost_void_turns > 0) return false;
        if (me.dueling_knight_seat && p.seat !== me.dueling_knight_seat) return false;
        return p.status === "alive" || (p.status === "dying" && Boolean(p.miracle_heal_buff));
      });
    }
    return false;
  }
  if (card.type === "purify") {
    if (me.sealed_active || me.cowboy_target_seat) {
      return Boolean(g.settings.purify_cleans_skills);
    }
    return g.players.some((p) => {
      if (p.seat !== me.seat && p.ghost_void_turns > 0) return false;
      if (me.dueling_knight_seat && p.seat !== me.seat && p.seat !== me.dueling_knight_seat) {
        return false;
      }
      return (
        p.status === "alive" ||
        (p.seat !== me.seat && p.status === "dying" && Boolean(p.miracle_heal_buff))
      );
    });
  }
  if (me.sealed_active || me.cowboy_target_seat) return false;

  const allowedOthers = g.players.filter(
    (p) =>
      p.seat !== me.seat &&
      p.ghost_void_turns === 0 &&
      (!me.dueling_knight_seat || p.seat === me.dueling_knight_seat)
  );
  const nonEmperorWardOthers = allowedOthers.filter(
    (p) => !(p.emperor_ward_turns > 0 && p.status === "alive")
  );

  if (card.type === "strike") {
    return (
      me.ghost_void_turns === 0 &&
      g.attacks_used_this_turn < 1 &&
      allowedOthers.some(
        (p) => p.status === "alive" || (Boolean(me.wine_buff) && p.status === "dying" && p.undead_immortal)
      )
    );
  }
  if (card.type === "slash") {
    return (
      me.ghost_void_turns === 0 &&
      g.attacks_used_this_turn < 1 &&
      allowedOthers.some(
        (p) => p.status === "alive" || (p.status === "dying" && p.undead_immortal)
      )
    );
  }
  if (card.type === "crossbow") {
    const hasStrike = (me.hand || []).some((c) => c.type === "strike");
    return (
      me.ghost_void_turns === 0 &&
      g.attacks_used_this_turn < 1 &&
      hasStrike &&
      allowedOthers.some(
        (p) => p.status === "alive" || (Boolean(me.wine_buff) && p.status === "dying" && p.undead_immortal)
      )
    );
  }
  if (card.type === "peach") {
    return g.players.some((p) => {
      if (p.seat !== me.seat && p.ghost_void_turns > 0) return false;
      if (me.dueling_knight_seat && p.seat !== me.seat && p.seat !== me.dueling_knight_seat) {
        return false;
      }
      return (
        p.status === "dying" ||
        (p.status === "alive" && p.hp < p.max_hp && (p.anti_heal_turns === 0 || p.poison_visible))
      );
    });
  }
  if (card.type === "wine") {
    return !me.wine_used_this_turn && !me.wine_buff;
  }
  if (card.type === "steal" || card.type === "dismantle") {
    return nonEmperorWardOthers.some(
      (p) => (p.status === "alive" || p.status === "dying") && p.hand_count > 0
    );
  }
  if (card.type === "duel") {
    return me.ghost_void_turns === 0 && allowedOthers.some((p) => p.status === "alive");
  }
  if (card.type === "harvest") {
    return true;
  }
  if (card.type === "swap_hand") {
    return nonEmperorWardOthers.some((p) => p.status === "alive" || p.status === "dying");
  }
  if (card.type === "miracle_heal") {
    return g.players.some((p) => {
      if (p.seat !== me.seat && p.ghost_void_turns > 0) return false;
      if (me.dueling_knight_seat && p.seat !== me.seat && p.seat !== me.dueling_knight_seat) {
        return false;
      }
      return p.status === "alive" || p.status === "dying";
    });
  }
  if (card.type === "anti_heal") {
    return nonEmperorWardOthers.some((p) => p.status === "alive");
  }
  if (card.type === "poison" || card.type === "chaos") {
    return nonEmperorWardOthers.some((p) => p.status === "alive");
  }
  if (card.type === "ex_nihilo" || card.type === "imperial_edict") {
    return card.type === "ex_nihilo" || !me.dueling_knight_seat;
  }
  if (card.type === "savage_assault" || card.type === "arrow_barrage") {
    return me.ghost_void_turns === 0 && !me.dueling_knight_seat;
  }
  if (card.type === "peach_garden") {
    if (!me.dueling_knight_seat) return true;
    const total = g.players.length;
    const aliveSeats = new Set(g.players.filter((p) => p.status === "alive").map((p) => p.seat));
    const neighbors = [];
    for (const stepDir of [-1, 1]) {
      for (let d = 1; d < total; d++) {
        const s = ((me.seat - 1 + stepDir * d + total * 10) % total) + 1;
        if (aliveSeats.has(s)) {
          if (!neighbors.includes(s)) neighbors.push(s);
          break;
        }
      }
    }
    return neighbors.every((n) => n === me.dueling_knight_seat);
  }
  return false;
}

function renderGame() {
  const g = state.game;
  if (!g) return;
  const isSpectator = Boolean(g.is_spectator || state.you?.is_spectator);
  const me = g.players.find((p) => p.seat === g.my_seat);
  if (!canLocalSpeak() && voice.transmitting && !voice.loopback) {
    voice.stopTalking();
  }
  const meCanAct = Boolean(
    me && (me.status === "alive" || (me.status === "dying" && me.undead_immortal))
  );

  $("game-turn-badge").textContent = `第 ${g.turn_number} 回合`;
  const subLabel =
    g.sub_phase === "draw"
      ? "你的抽牌阶段"
      : g.sub_phase === "discard"
        ? (g.discard_return_sub_phase === "action" ? "抽牌超限 · 先弃牌" : "你的弃牌阶段")
        : "你的出牌回合";
  const phaseMap = {
    peeking: "开局查看身份",
    playing: g.active_prompt
      ? "等待响应结算"
      : !isSpectator && g.current_seat === g.my_seat
        ? subLabel
        : `${g.current_seat}号玩家回合`,
    game_over: "对局结束",
  };
  $("game-phase-badge").textContent = phaseMap[g.phase] || g.phase;
  $("god-view-badge").classList.toggle("hidden", !g.god_view);
  $("spectator-mode-badge").classList.toggle("hidden", !isSpectator);
  $("spectator-mode-badge").textContent = state.you?.is_host
    ? "PC 旁观房主托管中"
    : "旁观观战中";
  if ($("btn-game-leave")) {
    $("btn-game-leave").textContent = state.offline ? "退出单机" : state.you?.is_host ? "返回大厅" : "离开房间";
  }

  $("pile-info").textContent = `牌堆: ${g.draw_pile_count} | 弃牌: ${g.discard_pile_count}`;
  $("top-discard-info").textContent = g.top_discard
    ? `最近弃牌: 【${CARD_META[g.top_discard.type]?.name || g.top_discard.type}】`
    : "最近弃牌: 无";
  renderGameOverCenterBar(g);
  renderCsgoFeed(g.feed || []);
  const chatInput = $("chat-input");
  const chatSendBtn = $("btn-chat-send");
  if (chatInput && chatSendBtn) {
    const chatBlocked = Boolean(state.offline) || (isSpectator && !g.settings.allow_spectator_chat);
    chatInput.disabled = chatBlocked;
    chatSendBtn.disabled = chatBlocked;
    chatInput.placeholder = state.offline
      ? "单机模式暂不支持聊天"
      : chatBlocked
        ? "房主已禁止旁观者打字"
        : "按回车发条消息…";
  }

  if (!isSpectator) {
    renderGuardAmountBar(me, g);
    renderCrossbowBar(me, g);
  } else {
    $("guard-amount-bar").classList.add("hidden");
    $("crossbow-amount-bar").classList.add("hidden");
  }

  const showDrawPopup =
    !isSpectator &&
    g.phase === "playing" &&
    !g.active_prompt &&
    g.current_seat === g.my_seat &&
    g.sub_phase === "draw" &&
    meCanAct &&
    !me?.sealed_active &&
    !me?.cowboy_target_seat;
  const drawPopup = $("draw-popup");
  drawPopup.classList.toggle("hidden", !showDrawPopup);
  if (showDrawPopup) {
    $("draw-popup-title").textContent = `摸牌啦！还能摸 ${g.draws_remaining} 张`;
  }
  if (vfx) {
    vfx.setTableActive(true, g.phase === "playing" ? g.current_seat : null);
  }

  const targetableSeats = g.players.filter((p) => isSeatTargetable(p)).map((p) => p.seat);
  const focusedTargetSeat =
    targetableSeats.length > 0 && (state.targetMode || g.phase === "peeking" || g.active_prompt?.type === "lord_reveal")
      ? targetableSeats[Math.max(0, Math.min(state.joyTargetIndex, targetableSeats.length - 1))]
      : null;

  // Dynamic N-player seats around table
  const totalSeats = g.players.length || 6;
  const seatsLayer = $("seats-layer");
  seatsLayer.innerHTML = "";
  const anchorSeat = g.my_seat || 1;
  for (const p of g.players) {
    const rel = (p.seat - anchorSeat + totalSeats) % totalSeats;
    const dynPos = platformInfo.isAndroid ? null : computeSeatPosition(rel, totalSeats);
    const isSelfSeat = !isSpectator && p.seat === g.my_seat;
    const isFollowedSeat = isSpectator && g.follow_seat === p.seat;
    const targetable = isSeatTargetable(p);
    const knownFactionClass = p.faction ? `known-${p.faction}` : "";
    const hasOpenMenu = (isSelfSeat && state.openEmojiMenu) || (!isSelfSeat && state.openInteractSeat === p.seat);

    const pod = document.createElement("div");
    pod.dataset.seatPod = String(p.seat);
    if (p.role) pod.dataset.roleArt = p.role;
    pod.className = [
      "seat-pod",
      hasOpenMenu ? "menu-open" : "",
      seatEffectTimers.has(p.seat) ? "role-effect-active" : "",
      g.events?.some((event) => event.id > state.lastEventId &&
        event.type === "skill_detective" && event.target_seat === p.seat) ? "role-reveal-pending" : "",
      platformInfo.isAndroid && !isSpectator && !isSelfSeat ? "interactive-seat" : "",
      dynPos || platformInfo.isAndroid ? "" : `rel-${rel}`,
      totalSeats > 6 ? "compact-seat" : "",
      knownFactionClass,
      g.phase === "playing" && g.current_seat === p.seat ? "active-turn" : "",
      p.status === "dying" ? "dying" : "",
      p.undead_immortal ? "immortal-undead" : "",
      p.ghost_void_turns > 0 && p.status === "alive" ? "ghost-void" : "",
      p.status === "dead" ? "dead" : "",
      targetable ? "targetable" : "",
      isFollowedSeat ? "following" : "",
      (inputMgr.joystickEnabled || state.keyboardNavActive) && focusedTargetSeat === p.seat ? "joy-focused" : "",
    ]
      .filter(Boolean)
      .join(" ");

    if (dynPos) {
      pod.style.left = `${dynPos.left}%`;
      pod.style.top = `${dynPos.top}%`;
    }

    const roleMeta = p.role ? ROLE_META[p.role] : null;
    const roleLabel = roleMeta
      ? `<span class="seat-role-name" style="color:${roleMeta.color};" title="${p.revealed ? "身份已公开" : "当前视角已知"}">${roleMeta.name}</span>${factionBadge(p, roleMeta)}`
      : `<span style="color:#64748b;">未知身份</span>${p.faction_name ? factionBadge(p, {}) : ""}`;

    let statusText = `${p.hand_count} 张牌`;
    if (p.status === "dying") {
      if (p.undead_immortal) {
        statusText = "亡灵濒死（仅限斩杀）";
      } else {
        statusText =
          g.settings.dying_rounds === 0 ? "濒死（无限轮）" : `濒死（剩${p.dying_rounds_left}轮）`;
      }
    } else if (p.status === "dead") {
      statusText = "已阵亡";
    }

    const peekNote =
      g.phase !== "peeking" && isSelfSeat && p.peeked_by && p.peeked_by.length > 0
        ? `<div class="peek-badge">注意：${p.peeked_by.map((s) => `${s}号`).join("、")} 查看了你</div>`
        : "";
    const peekTargetNote =
      g.phase !== "peeking" &&
      p.peeked_target &&
      (g.settings.show_peek_targets || isSelfSeat || g.god_view)
        ? `<div class="peek-badge target-peek">${isSelfSeat ? "你" : `${p.seat}号`}查看了 ${p.peeked_target}号</div>`
        : "";
    const peekNotes = peekNote + peekTargetNote;
    const peekHtml = platformInfo.isAndroid && peekNotes
      ? `<details class="seat-peek-details"><summary>查验记录</summary>${peekNotes}</details>`
      : peekNotes;

    const chips = [];
    if (p.sealed_active) chips.push(`<span class="mini-tag seal">领域压制</span>`);
    if (p.sealed_pending) chips.push(`<span class="mini-tag seal-pending">压制待发</span>`);
    if (p.undead_immortal) chips.push(`<span class="mini-tag immortal">不灭</span>`);
    if (p.anti_heal_turns > 0) chips.push(`<span class="mini-tag anti-heal">禁疗</span>`);
    if (p.miracle_heal_buff) chips.push(`<span class="mini-tag miracle">妙手回春</span>`);
    if (p.poison_visible) chips.push(`<span class="mini-tag poison">中毒</span>`);
    if (p.chaos_visible) chips.push(`<span class="mini-tag chaos">混沌</span>`);
    if (p.dueling_knight_seat || p.knight_duel_target_seat) {
      chips.push(`<span class="mini-tag duel">⚔ 决斗 #${p.dueling_knight_seat || p.knight_duel_target_seat}</span>`);
    }
    if (p.wine_buff) chips.push(`<span class="mini-tag wine">酒+1伤</span>`);
    if (p.cowboy_target_seat) chips.push(`<span class="mini-tag wine">蓄力:${p.cowboy_charge}</span>`);
    if (p.cactus_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">荆棘CD:${p.cactus_cooldown}</span>`);
    }
    if (p.madman_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">狂抽CD:${p.madman_cooldown}</span>`);
    }
    if (p.killer_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">斩杀CD:${p.killer_cooldown}</span>`);
    }
    if (p.lord_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">压制CD:${p.lord_cooldown}</span>`);
    }
    if (p.assassin_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">刺杀CD:${p.assassin_cooldown}</span>`);
    }
    if (p.reaper_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">收割CD:${p.reaper_cooldown}</span>`);
    }
    if (p.loyalist_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">自爆CD:${p.loyalist_cooldown}</span>`);
    }
    if (p.guard_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">守护CD:${p.guard_cooldown}</span>`);
    }
    if (p.cowboy_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">蓄力CD:${p.cowboy_cooldown}</span>`);
    }
    if (p.knight_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">决斗CD:${p.knight_cooldown}</span>`);
    }
    if (p.doctor_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">回生CD:${p.doctor_cooldown}</span>`);
    }
    if (p.detective_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">查验CD:${p.detective_cooldown}</span>`);
    }
    if (p.demon_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">单挑CD:${p.demon_cooldown}</span>`);
    }
    if (p.cowboy_recover_turns > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">技能恢复:${p.cowboy_recover_turns}</span>`);
    }
    if (p.knight_recover_turns > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">技能恢复:${p.knight_recover_turns}</span>`);
    }
    if (p.lord_recover_turns > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">技能恢复:${p.lord_recover_turns}</span>`);
    }
    if (p.ghost_void_turns > 0 && p.status === "alive") {
      chips.push(`<span class="mini-tag ghost-void">虚空免疫:${p.ghost_void_turns}</span>`);
    }
    if (p.vampire_marked_by_seat) {
      chips.push(`<span class="mini-tag vampire">猩红标记(#${p.vampire_marked_by_seat})</span>`);
    }
    if (p.bishop_blessing_turns > 0) {
      chips.push(`<span class="mini-tag bishop">赐福:${p.bishop_blessing_turns}</span>`);
    }
    if (p.bishop_damage_boost > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag bishop">下伤+${p.bishop_damage_boost}</span>`);
    }
    if (p.emperor_ward_turns > 0 && p.status === "alive") {
      chips.push(`<span class="mini-tag emperor">御驾免疫:${p.emperor_ward_turns}</span>`);
    }
    if (p.charmed_to_killer || p.charmed_to_echo) {
      chips.push(`<span class="mini-tag charmed">已被魅惑</span>`);
    }
    if (p.echo_copied_role_name && (isSelfSeat || g.god_view)) {
      chips.push(`<span class="mini-tag echo">复制:${esc(p.echo_copied_role_name)}</span>`);
    }
    if (p.role === "alchemist" && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">炼金层数:${p.alchemist_charges}/2</span>`);
    }
    if (p.echo_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">复制CD:${p.echo_cooldown}</span>`);
    }
    if (p.vampire_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">猩红CD:${p.vampire_cooldown}</span>`);
    }
    if (p.ghost_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">虚空CD:${p.ghost_cooldown}</span>`);
    }
    if (p.succubus_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">魅惑CD:${p.succubus_cooldown}</span>`);
    }
    if (p.bishop_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">赐福CD:${p.bishop_cooldown}</span>`);
    }
    if (p.emperor_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">御驾CD:${p.emperor_cooldown}</span>`);
    }
    if (p.thief_cooldown > 0 && (isSelfSeat || p.revealed || g.god_view)) {
      chips.push(`<span class="mini-tag cd">盗窃CD:${p.thief_cooldown}</span>`);
    }
    const chipsHtml = chips.length > 0 ? `<div class="status-chips-row">${chips.join("")}</div>` : "";

    const turnHintHtml =
      !isSpectator && isSelfSeat && g.phase === "playing" && g.current_seat === p.seat
        ? `<div class="seat-turn-hint">你的回合！</div>`
        : "";

    const tumbleweedHtml = p.cowboy_target_seat
      ? `<div class="cowboy-tumbleweed" title="午时已到蓄力中">${getTumbleweedSvg()}</div>`
      : "";
    const cowboyDamage = p.locked_by_cowboy_seat ? Math.max(1, Math.min(p.locked_by_cowboy_charge, p.hp)) : 0;
    const deadeyeHtml = cowboyDamage
      ? `<div class="deadeye-overlay">
           <img class="deadeye-card-art" src="/static/assets/roles/cowboy-lock.jpg" alt="" />
           <span class="deadeye-dmg-pill">被锁定 · ${cowboyDamage}伤</span>
           <span class="deadeye-gauge" aria-hidden="true">${"<i></i>".repeat(cowboyDamage)}</span>
         </div>`
      : "";

    const heartsHtml = `<div class="hp-hearts" title="生命 ${p.hp}/${p.max_hp}">${renderHearts(p.hp, p.max_hp, true)}</div>`;

    const micIconHtml = `<span class="seat-mic-icon" title="语音开麦中"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M11 5L6 9H2v6h4l5 4V5z" fill="currentColor" stroke="#1e2540" stroke-width="1.8" stroke-linejoin="round"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 6a8.5 8.5 0 0 1 0 12" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg></span>`;

    let sideControlHtml = "";
    if (!state.offline && !isSpectator && isSelfSeat) {
      if (!platformInfo.isAndroid) sideControlHtml = emojiControlHtml();
    } else if (!state.offline && !isSpectator && !isSelfSeat) {
      const interactItems = INTERACT_OPTIONS.map(
        (it) =>
          `<button type="button" class="interact-choice-btn" data-send-interact="${it.id}" data-interact-seat="${p.seat}" title="${it.label}">${it.glyph}<span>${it.label}</span></button>`
      ).join("");
      const menuHtml =
        state.openInteractSeat === p.seat
          ? `<div class="seat-interact-menu">${interactItems}</div>`
          : "";
      sideControlHtml = `
        <div class="seat-side-anchor other-interact-anchor">
          <button type="button" class="seat-side-btn seat-interact-btn" data-toggle-interact="${p.seat}" title="互动">🎭</button>
          ${menuHtml}
        </div>
      `;
    }

    pod.innerHTML = `
      ${roleCardArt(p)}
      ${turnHintHtml}
      ${p.sealed_active ? '<span class="seat-chain-art" aria-hidden="true"><img src="/static/assets/roles/lord-seal.jpg" alt="" /></span>' : ""}
      ${cardImpactMarkup(p.seat)}
      ${p.undead_immortal ? `<span class="seat-undead-fire" aria-hidden="true">${skillArt("undead")}</span>` : ""}
      ${sideControlHtml}
      ${deadeyeHtml}
      ${tumbleweedHtml}
      <div class="seat-top">
        <div class="seat-avatar">${getRoleSvg(p.role)}</div>
        <div class="seat-info">
          <div class="seat-name-row">
            <span class="seat-num">${p.seat}号</span>
            <span class="seat-name-text" title="${esc(p.name)}">${esc(p.name)}</span>
          </div>
          <div class="seat-role-tag">${roleLabel}${micIconHtml}</div>
        </div>
      </div>
      <div class="seat-meta">
        ${heartsHtml}
        <span style="color:var(--ink-muted);font-size:11px;font-weight:800;">${statusText}</span>
      </div>
      ${chipsHtml}
      ${peekHtml}
    `;

    pod.querySelector(".seat-peek-details")?.addEventListener("click", (event) => event.stopPropagation());
    if (isSelfSeat && !platformInfo.isAndroid) bindEmojiControls(pod);

    pod.querySelector("[data-toggle-interact]")?.addEventListener("click", (ev) => {
      ev.stopPropagation();
      const s = Number(ev.currentTarget.getAttribute("data-toggle-interact"));
      state.openEmojiMenu = false;
      state.openInteractSeat = state.openInteractSeat === s ? null : s;
      renderGame();
    });
    pod.querySelector(".seat-interact-menu")?.addEventListener("click", (ev) => ev.stopPropagation());
    pod.querySelectorAll("[data-send-interact]").forEach((ib) => {
      ib.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const ikind = ib.getAttribute("data-send-interact");
        const tSeat = Number(ib.getAttribute("data-interact-seat"));
        state.openInteractSeat = null;
        const now = Date.now();
        if (now < state.lastInteractSendTs) {
          showToast("互动冷却中，请稍后再试~", true);
          renderGame();
          return;
        }
        state.lastInteractSendTs = now + 1000;
        sendWs({ type: "send_interaction", target_seat: tSeat, kind: ikind });
        renderGame();
      });
    });

    if (targetable || isSpectator) {
      pod.style.cursor = "pointer";
      pod.addEventListener("click", () => handleSeatClick(p.seat));
    }
    seatsLayer.appendChild(pod);

    const openMenuEl = pod.querySelector(".seat-interact-menu, .seat-emoji-menu");
    if (openMenuEl) {
      positionSeatPopover(openMenuEl);
    }
  }
  $("player-bottom-hud").classList.toggle("hidden", isSpectator);
  $("spectator-hud").classList.toggle("hidden", !isSpectator);
  if (platformInfo.isAndroid) {
    const hud = $(isSpectator ? "spectator-hud" : "player-bottom-hud");
    const feedButton = $("btn-mobile-game-feed");
    if (feedButton.parentElement !== hud) hud.appendChild(feedButton);
    const mic = $("btn-touch-ptt");
    const micArea = isSpectator ? hud : $("btn-skill-use").parentElement;
    if (mic.parentElement !== micArea) micArea.appendChild(mic);
  }

  if (isSpectator) {
    renderSpectatorHud(g);
    $("prompt-modal").classList.add("hidden");
  } else {
    renderBottomHud(me);
    renderPromptModal(me);
    if ($("mobile-game-info").open && !$("prompt-modal").classList.contains("hidden")) {
      $("mobile-game-info").close();
    }
  }
  updateSpeakingRings();
}

function renderSpectatorHud(g) {
  const you = state.you || {};
  const followed = g.follow_seat ? g.players.find((p) => p.seat === g.follow_seat) : null;
  const voiceHint = g.settings.allow_spectator_voice
    ? "围观也能开麦唠嗑"
    : "围观席已闭麦，防止剧透";

  $("spec-summary-col").innerHTML = `
    <div style="font-size:15px;font-weight:900;color:#0e4a8a;">
      ${you.is_host ? "裁判托管围观中" : "搬小板凳看戏中"}
    </div>
    <div style="font-size:12px;color:#334155;font-weight:700;line-height:1.45;">
      当前视角：<strong>${followed ? `盯着 ${followed.seat}号 ${esc(followed.name)}` : "上帝全局看戏"}</strong><br/>
      模式：${g.god_view ? "上帝视角（全场明牌）" : "普通视角"} · ${voiceHint}
    </div>
  `;

  const btnsEl = $("spec-follow-btns");
  const freeActive = g.follow_seat == null ? "btn-gold" : "";
  const seatBtns = g.players
    .map((p) => {
      const cls = g.follow_seat === p.seat ? "btn btn-sm btn-gold" : "btn btn-sm";
      return `<button class="${cls}" data-follow-seat="${p.seat}">${p.seat}号 ${esc(p.name)}</button>`;
    })
    .join("");
  btnsEl.innerHTML = `
    <button class="btn btn-sm ${freeActive}" data-follow-seat="">上帝全局看戏</button>
    ${seatBtns}
  `;
  btnsEl.querySelectorAll("[data-follow-seat]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const val = btn.getAttribute("data-follow-seat");
      sendWs({ type: "set_spectate_target", seat: val ? parseInt(val, 10) : null });
    });
  });

  const handCol = $("spec-hand-col");
  if (!followed) {
    handCol.innerHTML = `
      <div style="font-size:12px;font-weight:900;color:#b45309;">未锁定跟随玩家</div>
      <div style="font-size:12px;color:var(--ink-muted);font-weight:700;line-height:1.45;">
        点击左侧任意座位按钮或桌面玩家框即可切换视角；上帝视角下跟随玩家可查看其真实手牌。
      </div>
    `;
  } else {
    const roleMeta = followed.role ? ROLE_META[followed.role] : null;
    const cardsHtml =
      followed.hand && followed.hand.length > 0
        ? followed.hand
            .map((c) => {
              const cm = CARD_META[c.type];
              return `<span class="pill" style="background:#ffffff;border-color:#1e2540;color:${cm?.color || "#1e2540"};">${cm?.name || c.type}</span>`;
            })
            .join("")
        : `<span style="font-size:12px;color:var(--ink-muted);">${g.god_view ? "空手牌" : "非上帝视角隐藏手牌（共 " + followed.hand_count + " 张）"}</span>`;

    handCol.innerHTML = `
      <div style="font-size:13px;font-weight:900;color:${roleMeta?.color || "#1e2540"};">
        跟随：${followed.seat}号 ${esc(followed.name)} · ${roleMeta ? roleMeta.name : "未知身份"}
      </div>
      <div style="font-size:12px;color:#334155;font-weight:800;">生命 ${followed.hp}/${followed.max_hp} · 手牌 (${followed.hand_count})</div>
      <div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:2px;">${cardsHtml}</div>
    `;
  }
}

function renderBottomHud(me) {
  const g = state.game;
  if (!me) return;

  const meta = ROLE_META[me.role] || {};
  const effRole = effectiveSkillRole(me);
  const effMeta = ROLE_META[effRole] || meta;
  const factionNamesMap = {
    mom: "妈妈阵营",
    killer: "杀手阵营",
    demon: "独立阵营",
    trickster: "独立阵营",
    echo: "独立阵营",
    bounty_solo: "独立阵营",
    third: "独立阵营",
  };
  let bountyLineHtml = "";
  if (me.role === "bounty" && !me.charmed_to_killer && !me.charmed_to_echo) {
    const bText = me.bounty_rogue
      ? "当前阵营：独立阵营（独狼 · 仅自己存活获胜）"
      : me.bounty_joined_faction
        ? `契约阵营：已加入 ${factionNamesMap[me.bounty_joined_faction] || me.bounty_joined_faction}`
        : "契约阵营：独立阵营（偷看玩家后加入其阵营）";
    bountyLineHtml = `<div class="my-bounty-faction">${esc(bText)}</div>`;
  } else if (me.role === "echo" && me.echo_copied_role) {
    bountyLineHtml = `<div class="my-bounty-faction">已复制技能：【${esc(me.echo_copied_role_name || effMeta.name)} · ${esc(me.echo_copied_skill_name || effMeta.skillName)}】</div>`;
  } else if (me.charmed_to_killer) {
    bountyLineHtml = `<div class="my-bounty-faction">魅惑归属：已转为【杀手阵营】（保留原技能）</div>`;
  } else if (me.charmed_to_echo) {
    bountyLineHtml = `<div class="my-bounty-faction">魅惑归属：已转为【独立阵营】（保留原技能）</div>`;
  }
  const rolePanel = $("my-role-panel");
  rolePanel.dataset.roleArt = me.role || "";
  const avatar = getRoleSvg(me.role);
  rolePanel.innerHTML = `
    ${roleCardArt(me)}
    <div class="my-role-head">
      ${platformInfo.isAndroid
        ? `<button type="button" class="seat-avatar role-info-btn" aria-label="${ACTIVE_ROLE_SKILLS.has(me.role) ? "单点查看技能，双击发动技能" : "查看角色技能"}" aria-haspopup="dialog" aria-controls="mobile-game-info">${avatar}</button>`
        : `<div class="seat-avatar">${avatar}</div>`}
      <div>
        <div class="my-role-title" style="color:${meta.color || "#1e2540"};">${meta.name || "未知"}${factionBadge(me, meta)}</div>
        <div style="font-size:12px;font-weight:800;color:#5a678a;">${me.seat}号位</div>
      </div>
      ${platformInfo.isAndroid && !state.offline ? emojiControlHtml() : ""}
    </div>
    ${bountyLineHtml}
    ${platformInfo.isAndroid ? "" : `<div class="my-role-desc">${esc(meta.desc || "")}</div>`}
  `;
  if (platformInfo.isAndroid) {
    bindEmojiControls(rolePanel);
  }

  const targetBox = $("target-prompt-box");
  const targetText = $("targeting-text");
  const cancelBtn = $("btn-cancel-target");

  if (g.phase === "peeking" && !me.has_peeked) {
    targetBox.classList.add("active");
    targetText.textContent = "偷偷看一眼！点桌上任意一人查底细";
    cancelBtn.classList.add("hidden");
  } else if (g.active_prompt?.type === "lord_reveal" && g.active_prompt.actor_seat === me.seat) {
    targetBox.classList.add("active");
    targetText.textContent = "亮底牌时间：点桌上还没露身份的人，掀他老底！";
    cancelBtn.classList.add("hidden");
  } else if (state.targetMode) {
    targetBox.classList.add("active");
    cancelBtn.classList.remove("hidden");
    const labelMap = {
      card_strike: "点谁就砍谁一【杀】！",
      card_slash: "挑个人猛【斩】（也能砍濒死亡灵）",
      card_crossbow: "架起【诸葛连弩】，点个倒霉蛋！",
      card_steal: "手痒了！点一个有牌的人亮牌顺一张",
      card_dismantle: "拆家咯！点一个有牌的人亮牌拆一张",
      card_duel: "发起【决斗】！点一名存活玩家（对方先出杀）",
      card_swap_hand: "偷梁换柱！点一个玩家互换手牌",
      card_miracle_heal: "妙手回春！点一名玩家挂上回春",
      card_anti_heal: "禁疗！点一名玩家封住回血",
      card_poison: "暗中撒毒！悄悄点一名玩家下毒",
      card_chaos: "施放混沌！悄悄点一名玩家扰乱",
      card_purify: "净化！点一名存活玩家清除状态，或点带【妙手回春】的濒死玩家救起",
      card_peach_any: "点残血/中毒玩家喂【桃】，或拉起濒死队友",
      skill_guard_target: "挑个队友施展【生命守护】分他点血！",
      skill_cowboy_lock: "午时已到！点你想瞄准的家伙",
      skill_knight: "拔剑吧！点一个人跟你单挑决斗",
      skill_doctor: "起死回生！点一个倒下的人救活",
      skill_detective: "点个没露脸的，把老底全掀了！",
      skill_assassin: "刺杀！点个没露脸的家伙猜职业！",
      skill_lord: "领域压制！点一个家伙压制他",
      skill_reaper: "死亡收割！点场上只剩 1 血的家伙！",
      skill_killer: "斩杀！扣 1 血顺便砍 1 点血上限",
      skill_demon: "挑个人猜拳决生死，输了直接抬走！",
      skill_echo: "人格复制！点一名玩家复制其技能（不可选赏金/欺诈）",
      skill_vampire: "猩红注入！点一名存活玩家打上吸血标记",
      skill_succubus: "魅惑！点仅剩 1 血或濒死的玩家（已公开妈妈除外）",
      skill_bishop: "圣光赐福！点一名存活玩家（包括自己）降下 3 回合赐福",
      skill_emperor: "御驾亲征！点一名存活玩家，再挑选 3 张牌弃置",
      skill_thief: "盗窃！点任意持有手牌的玩家（存活/濒死/出局）拿走全部手牌",
    };
    targetText.textContent = labelMap[state.targetMode.kind] || "点桌上一个人当目标";
  } else {
    targetBox.classList.remove("active");
    cancelBtn.classList.add("hidden");
    if (me.sealed_active && g.phase === "playing" && g.current_seat === me.seat) {
      targetText.textContent = "被【领主】镇住了：这轮不能摸不能出，直接点“过”吧";
    } else if (me.cowboy_target_seat && g.phase === "playing" && g.current_seat === me.seat) {
      targetText.textContent = `【午时已到】架枪蓄力中（当前 ${me.cowboy_charge} 伤）：随时能开枪！`;
    } else if (g.active_prompt?.type === "harvest_pick" && g.active_prompt.picker_seat !== me.seat) {
      const remNames = (g.active_prompt.pool || []).map((c) => CARD_META[c.type]?.name || c.type).join("、");
      const pickedNames = (g.active_prompt.picked || []).map((x) => `${x.seat}号拿[${CARD_META[x.card?.type]?.name || x.card?.type}]`).join(" ");
      targetText.textContent = `【五谷丰登】等待 ${g.active_prompt.picker_seat}号 选牌｜剩余：${remNames || "无"}${pickedNames ? `｜已选：${pickedNames}` : ""}`;
    } else if (g.active_prompt?.type === "card_duel_turn" && g.active_prompt.responder_seat !== me.seat) {
      targetText.textContent = `【决斗】等待 ${g.active_prompt.responder_seat}号 出【杀】（已拼 ${g.active_prompt.strikes_played || 0} 杀）…`;
    } else if (g.phase === "playing" && g.current_seat === me.seat) {
      targetText.textContent =
        g.sub_phase === "draw"
          ? "先在中间决定摸不摸牌～"
          : g.sub_phase === "discard"
            ? (g.discard_return_sub_phase === "action"
              ? `抽牌后手牌超啦，先挑 ${me.hand.length - g.settings.max_hand_size} 张牌扔掉再出牌`
              : `手牌超啦，挑 ${me.hand.length - g.settings.max_hand_size} 张牌扔掉`)
            : "到你啦！选牌出招，或者点右边亮底牌";
    } else {
      targetText.textContent = "等等，对面正在憋大招…";
    }
  }

  const canActTurn = me.status === "alive" || (me.status === "dying" && me.undead_immortal);
  const isMyAction =
    g.phase === "playing" &&
    !g.active_prompt &&
    g.current_seat === me.seat &&
    g.sub_phase === "action" &&
    canActTurn;
  const isMyDiscard =
    g.phase === "playing" &&
    !g.active_prompt &&
    g.current_seat === me.seat &&
    g.sub_phase === "discard" &&
    canActTurn;

  const handEl = $("hand-cards");
  handEl.classList.toggle("hand-sealed", Boolean(me.sealed_active));
  const handScroll = handEl.scrollLeft;
  handEl.innerHTML = "";
  const hand = me.hand || [];
  if (state.joyCardIndex >= hand.length) {
    state.joyCardIndex = Math.max(0, hand.length - 1);
  }

  hand.forEach((card, idx) => {
    const cm = CARD_META[card.type];
    const usable = isCardUsable(card, me, g, isMyAction, isMyDiscard);

    const cardEl = document.createElement("div");
    const isSel =
      state.discardSelected.has(card.id) ||
      (state.targetMode && state.targetMode.cardId === card.id);
    const isJoyFocus = (inputMgr.joystickEnabled || state.keyboardNavActive) && idx === state.joyCardIndex;
    cardEl.className = `game-card card-${card.type} ${usable ? "" : "disabled"} ${isSel ? "selected" : ""} ${isJoyFocus ? "joy-focused" : ""}`;
    cardEl.innerHTML = `
      <div class="card-title-row">
        <span style="color:${cm.color};">${cm.name}</span>
        <span style="font-size:11px;font-weight:900;color:#5a678a;">${cm.badge}</span>
      </div>
      ${getCardSvg(card.type)}
      ${platformInfo.isAndroid
        ? `<div class="card-face-text">${esc(cm.desc)}</div>`
        : `<div style="font-size:11px;font-weight:800;color:#5a678a;">${usable ? "点我出牌" : "先留着"}</div>`}
    `;
    cardEl.addEventListener("mouseenter", () => {
      state.hoveredCardType = card.type;
      renderCardDescBox(card.type);
    });
    cardEl.addEventListener("mouseleave", () => {
      state.hoveredCardType = null;
      const selType = state.targetMode?.cardId
        ? me.hand.find((c) => c.id === state.targetMode.cardId)?.type
        : null;
      renderCardDescBox(selType);
    });
    cardEl.addEventListener("click", () => {
      state.joyCardIndex = idx;
      state.hoveredCardType = card.type;
      renderCardDescBox(card.type);
      if (usable) {
        onCardClick(card, isMyDiscard);
      }
    });
    handEl.appendChild(cardEl);
  });
  handEl.scrollLeft = handScroll;

  const activeCardType =
    state.hoveredCardType ||
    (state.targetMode?.cardId ? me.hand.find((c) => c.id === state.targetMode.cardId)?.type : null);
  renderCardDescBox(activeCardType);

  const canSkill = canClickRoleSkill(me, g);
  const skillBtn = $("btn-skill-use");
  const isEchoCopy = me.role === "echo" && Boolean(me.echo_copied_role);
  const displaySkillName = isEchoCopy
    ? `${effMeta.skillName || effRole} (复制)`
    : meta.skillName || "技能";

  if (effRole === "mom") {
    skillBtn.textContent = !isEchoCopy && me.mom_passive_used ? "被动：母爱复苏（已触发）" : "被动：母爱复苏（1血保底）";
    skillBtn.disabled = true;
  } else if (["undead", "bounty", "trickster", "cactus"].includes(effRole)) {
    const cdText = effRole === "cactus" && !isEchoCopy
      ? (me.cactus_skill_used ? " (已用尽)" : me.cactus_cooldown > 0 ? ` (冷却:${me.cactus_cooldown})` : "")
      : "";
    skillBtn.textContent = `被动：${displaySkillName}${cdText}`;
    skillBtn.disabled = true;
  } else if (effRole === "cowboy" && me.cowboy_target_seat) {
    skillBtn.textContent = `开枪！午时已到 (${me.cowboy_charge}伤)`;
    skillBtn.disabled = !canSkill;
  } else if (!isEchoCopy && effRole === "alchemist") {
    if (me.alchemist_charges <= 0) {
      skillBtn.textContent = me.alchemist_recharge_turns > 0 ? `炼金术 充能(${me.alchemist_recharge_turns})` : "炼金术已用尽";
      skillBtn.disabled = true;
    } else if (me.alchemist_used_this_turn) {
      skillBtn.textContent = `炼金术 本回合已用 (${me.alchemist_charges}/2)`;
      skillBtn.disabled = true;
    } else {
      skillBtn.textContent = `发动：炼金术 (${me.alchemist_charges}/2层${me.alchemist_recharge_turns ? `·充${me.alchemist_recharge_turns}` : ""})`;
      skillBtn.disabled = !canSkill;
    }
  } else if (!isEchoCopy && effRole === "vampire" && me.vampire_mark_target_seat) {
    skillBtn.textContent = `猩红注入中 (${Math.max(0, 8 - (me.vampire_mark_turns || 0))}轮)`;
    skillBtn.disabled = true;
  } else if (!isEchoCopy && effRole === "ghost" && me.ghost_void_turns > 0) {
    skillBtn.textContent = `遁入虚空生效中 (${me.ghost_void_turns}轮)`;
    skillBtn.disabled = true;
  } else if (!isEchoCopy && effRole === "bishop" && me.bishop_effect_active) {
    skillBtn.textContent = `赐福生效中 (${me.bishop_effect_turns || 1}轮)`;
    skillBtn.disabled = true;
  } else if (!isEchoCopy && effRole === "emperor" && me.emperor_effect_active) {
    skillBtn.textContent = `御驾亲征生效中 (${me.emperor_ward_turns || 1}轮)`;
    skillBtn.disabled = true;
  } else if (!isEchoCopy && (
    (me.role === "cowboy" && me.cowboy_recover_turns > 0) ||
    (me.role === "knight" && me.knight_recover_turns > 0) ||
    (me.role === "lord" && me.lord_recover_turns > 0)
  )) {
    const rec = me.cowboy_recover_turns || me.knight_recover_turns || me.lord_recover_turns;
    skillBtn.textContent = `${meta.skillName || "技能"} 恢复冷却(${rec})`;
    skillBtn.disabled = true;
  } else if (!isEchoCopy && (
    (me.role === "guard" && me.guard_cooldown > 0) ||
    (me.role === "madman" && me.madman_cooldown > 0) ||
    (me.role === "killer" && me.killer_cooldown > 0) ||
    (me.role === "assassin" && me.assassin_cooldown > 0) ||
    (me.role === "lord" && me.lord_cooldown > 0) ||
    (me.role === "reaper" && me.reaper_cooldown > 0) ||
    (me.role === "loyalist" && me.loyalist_cooldown > 0) ||
    (me.role === "cowboy" && me.cowboy_cooldown > 0) ||
    (me.role === "knight" && me.knight_cooldown > 0) ||
    (me.role === "doctor" && me.doctor_cooldown > 0) ||
    (me.role === "detective" && me.detective_cooldown > 0) ||
    (me.role === "demon" && me.demon_cooldown > 0) ||
    (me.role === "echo" && me.echo_cooldown > 0) ||
    (me.role === "vampire" && me.vampire_cooldown > 0) ||
    (me.role === "ghost" && me.ghost_cooldown > 0) ||
    (me.role === "succubus" && me.succubus_cooldown > 0) ||
    (me.role === "bishop" && me.bishop_cooldown > 0) ||
    (me.role === "emperor" && me.emperor_cooldown > 0) ||
    (me.role === "thief" && me.thief_cooldown > 0)
  )) {
    const cdVal = me[`${me.role}_cooldown`] || 0;
    skillBtn.textContent = `${meta.skillName || "技能"} 冷却(${cdVal})`;
    skillBtn.disabled = true;
  } else if (!isEchoCopy && me[`${me.role}_skill_used`]) {
    skillBtn.textContent = `${meta.skillName || "技能"}已用尽`;
    skillBtn.disabled = true;
  } else {
    skillBtn.textContent = `发动：${displaySkillName}`;
    skillBtn.disabled = !canSkill;
  }

  $("btn-end-turn").classList.toggle("hidden", isMyDiscard);
  $("btn-end-turn").disabled = !isMyAction;

  const confirmDiscardBtn = $("btn-confirm-discard");
  confirmDiscardBtn.classList.toggle("hidden", !isMyDiscard);
  if (isMyDiscard) {
    const needed = me.hand.length - g.settings.max_hand_size;
    confirmDiscardBtn.textContent = `确认弃牌 (${state.discardSelected.size}/${needed})`;
    confirmDiscardBtn.disabled = state.discardSelected.size !== needed;
  }
}

function canClickRoleSkill(me, g) {
  if (!me || g.is_spectator || state.you?.is_spectator) return false;
  if (g.phase !== "playing" || g.active_prompt || me.status !== "alive") return false;
  const effRole = effectiveSkillRole(me);
  if (me.sealed_active && effRole !== "ghost") return false;
  if (effRole === "cowboy" && me.cowboy_target_seat) {
    return true; // Cowboy can fire anytime once locked
  }
  if (!ACTIVE_ROLE_SKILLS.has(effRole)) return false;
  const isEchoCopy = me.role === "echo" && Boolean(me.echo_copied_role);
  if (!isEchoCopy) {
    if (me.role === "guard" && (me.guard_skill_used || me.guard_cooldown > 0)) return false;
    if (me.role === "madman" && (me.madman_skill_used || me.madman_cooldown > 0)) return false;
    if (me.role === "killer" && (me.killer_skill_used || me.killer_cooldown > 0)) return false;
    if (me.role === "assassin" && (me.assassin_skill_used || me.assassin_cooldown > 0)) return false;
    if (me.role === "lord" && (me.lord_skill_used || me.lord_cooldown > 0)) return false;
    if (me.role === "reaper" && (me.reaper_skill_used || me.reaper_cooldown > 0)) return false;
    if (me.role === "loyalist" && (me.loyalist_skill_used || me.loyalist_cooldown > 0)) return false;
    if (me.role === "cowboy" && (me.cowboy_skill_used || me.cowboy_cooldown > 0 || me.cowboy_recover_turns > 0)) return false;
    if (me.role === "knight" && (me.knight_skill_used || me.knight_cooldown > 0 || me.knight_recover_turns > 0)) return false;
    if (me.role === "lord" && me.lord_recover_turns > 0) return false;
    if (me.role === "doctor" && (me.doctor_skill_used || me.doctor_cooldown > 0)) return false;
    if (me.role === "detective" && (me.detective_skill_used || me.detective_cooldown > 0)) return false;
    if (me.role === "demon" && (me.demon_skill_used || me.demon_cooldown > 0)) return false;
    if (me.role === "echo" && (me.echo_skill_used || me.echo_cooldown > 0)) return false;
    if (me.role === "vampire" && (me.vampire_skill_used || me.vampire_cooldown > 0 || me.vampire_mark_target_seat)) return false;
    if (me.role === "ghost" && (me.ghost_skill_used || me.ghost_cooldown > 0 || me.ghost_void_turns > 0)) return false;
    if (me.role === "succubus" && (me.succubus_skill_used || me.succubus_cooldown > 0)) return false;
    if (me.role === "bishop" && (me.bishop_skill_used || me.bishop_cooldown > 0 || me.bishop_effect_active)) return false;
    if (me.role === "emperor" && (me.emperor_skill_used || me.emperor_cooldown > 0 || me.emperor_effect_active)) return false;
    if (me.role === "thief" && (me.thief_skill_used || me.thief_cooldown > 0)) return false;
    if (me.role === "alchemist" && (me.alchemist_charges <= 0 || me.alchemist_used_this_turn)) return false;
  }
  if (effRole === "alchemist" && (me.hand || []).length < 1) return false;
  if (!g.settings.skills_anytime) {
    if (g.current_seat !== me.seat || g.sub_phase !== "action") return false;
  }
  return true;
}

function onCardClick(card, isMyDiscard) {
  const g = state.game;
  const me = g.players.find((p) => p.seat === g.my_seat);
  if (isMyDiscard) {
    if (state.discardSelected.has(card.id)) {
      state.discardSelected.delete(card.id);
    } else {
      const needed = me.hand.length - g.settings.max_hand_size;
      if (state.discardSelected.size < needed) {
        state.discardSelected.add(card.id);
      }
    }
    renderGame();
    return;
  }

  if (card.type === "wine") {
    sendGameAction({ type: "play_wine", card_id: card.id });
    return;
  }
  if (card.type === "ex_nihilo") {
    sendGameAction({ type: "play_ex_nihilo", card_id: card.id });
    return;
  }
  if (card.type === "harvest") {
    sendGameAction({ type: "play_harvest", card_id: card.id });
    return;
  }
  if (card.type === "purify") {
    state.targetMode = { kind: "card_purify", cardId: card.id };
    renderGame();
    return;
  }
  if (card.type === "peach_garden") {
    sendGameAction({ type: "play_peach_garden", card_id: card.id });
    return;
  }
  if (card.type === "imperial_edict") {
    state.imperialEdictCardId = card.id;
    renderPromptModal(me);
    return;
  }
  if (card.type === "savage_assault") {
    sendGameAction({ type: "play_savage_assault", card_id: card.id });
    return;
  }
  if (card.type === "arrow_barrage") {
    sendGameAction({ type: "play_arrow_barrage", card_id: card.id });
    return;
  }

  if (card.type === "strike") {
    state.targetMode = { kind: "card_strike", cardId: card.id };
    renderGame();
  } else if (card.type === "slash") {
    state.targetMode = { kind: "card_slash", cardId: card.id };
    renderGame();
  } else if (card.type === "crossbow") {
    state.crossbowState = null;
    state.targetMode = { kind: "card_crossbow", cardId: card.id };
    renderGame();
  } else if (card.type === "steal") {
    state.targetMode = { kind: "card_steal", cardId: card.id };
    renderGame();
  } else if (card.type === "dismantle") {
    state.targetMode = { kind: "card_dismantle", cardId: card.id };
    renderGame();
  } else if (card.type === "duel") {
    state.targetMode = { kind: "card_duel", cardId: card.id };
    renderGame();
  } else if (card.type === "swap_hand") {
    state.targetMode = { kind: "card_swap_hand", cardId: card.id };
    renderGame();
  } else if (card.type === "miracle_heal") {
    state.targetMode = { kind: "card_miracle_heal", cardId: card.id };
    renderGame();
  } else if (card.type === "anti_heal") {
    state.targetMode = { kind: "card_anti_heal", cardId: card.id };
    renderGame();
  } else if (card.type === "poison") {
    state.targetMode = { kind: "card_poison", cardId: card.id };
    renderGame();
  } else if (card.type === "chaos") {
    state.targetMode = { kind: "card_chaos", cardId: card.id };
    renderGame();
  } else if (card.type === "peach") {
    const validTargets = g.players.filter((p) => {
      if (p.seat !== me.seat && p.ghost_void_turns > 0) return false;
      if (me.dueling_knight_seat && p.seat !== me.seat && p.seat !== me.dueling_knight_seat) {
        return false;
      }
      return (
        p.status === "dying" ||
        (p.status === "alive" && p.hp < p.max_hp && (p.anti_heal_turns === 0 || p.poison_visible))
      );
    });
    if (validTargets.length === 1 && validTargets[0].seat === me.seat) {
      const actType = me.status === "dying" ? "play_peach_revive" : "play_peach_heal";
      sendGameAction({ type: actType, card_id: card.id, target_seat: me.seat });
    } else if (validTargets.length > 0) {
      state.targetMode = { kind: "card_peach_any", cardId: card.id };
      renderGame();
    }
  }
}

$("btn-draw-one").addEventListener("click", () => {
  sendGameAction({ type: "draw_card" });
});

$("btn-finish-draw").addEventListener("click", () => {
  sendGameAction({ type: "finish_draw" });
});

$("btn-cancel-target").addEventListener("click", () => {
  state.targetMode = null;
  state.guardTargetSeat = null;
  state.crossbowState = null;
  state.alchemistModalOpen = false;
  state.alchemistSelected.clear();
  renderGame();
});

$("btn-end-turn").addEventListener("click", () => {
  state.targetMode = null;
  state.guardTargetSeat = null;
  state.crossbowState = null;
  state.discardSelected.clear();
  sendGameAction({ type: "end_turn" });
});

$("btn-confirm-discard").addEventListener("click", () => {
  const ids = Array.from(state.discardSelected);
  state.discardSelected.clear();
  sendGameAction({ type: "discard", card_ids: ids });
});

$("btn-skill-use").addEventListener("click", () => {
  const g = state.game;
  const me = g?.players.find((p) => p.seat === g.my_seat);
  if (!me || !canClickRoleSkill(me, g)) return;
  const effRole = effectiveSkillRole(me);
  if (effRole === "guard") {
    state.guardTargetSeat = null;
    state.targetMode = { kind: "skill_guard_target" };
    renderGame();
  } else if (effRole === "loyalist") {
    state.loyalistConfirmOpen = true;
    renderPromptModal(me);
  } else if (effRole === "cowboy") {
    if (me.cowboy_target_seat) {
      sendGameAction({ type: "skill_cowboy_fire" });
    } else {
      state.targetMode = { kind: "skill_cowboy_lock" };
      renderGame();
    }
  } else if (effRole === "knight") {
    state.targetMode = { kind: "skill_knight" };
    renderGame();
  } else if (effRole === "doctor") {
    state.targetMode = { kind: "skill_doctor" };
    renderGame();
  } else if (effRole === "detective") {
    state.targetMode = { kind: "skill_detective" };
    renderGame();
  } else if (effRole === "assassin") {
    state.assassinTargetSeat = null;
    state.targetMode = { kind: "skill_assassin" };
    renderGame();
  } else if (effRole === "lord") {
    state.targetMode = { kind: "skill_lord" };
    renderGame();
  } else if (effRole === "reaper") {
    state.targetMode = { kind: "skill_reaper" };
    renderGame();
  } else if (effRole === "killer") {
    state.targetMode = { kind: "skill_killer" };
    renderGame();
  } else if (effRole === "madman") {
    sendGameAction({ type: "skill_madman" });
  } else if (effRole === "demon") {
    state.targetMode = { kind: "skill_demon" };
    renderGame();
  } else if (effRole === "echo") {
    state.targetMode = { kind: "skill_echo" };
    renderGame();
  } else if (effRole === "vampire") {
    state.targetMode = { kind: "skill_vampire" };
    renderGame();
  } else if (effRole === "ghost") {
    sendGameAction({ type: "skill_ghost" });
  } else if (effRole === "succubus") {
    state.targetMode = { kind: "skill_succubus" };
    renderGame();
  } else if (effRole === "alchemist") {
    state.alchemistModalOpen = true;
    state.alchemistSelected = new Set();
    renderPromptModal(me);
  } else if (effRole === "bishop") {
    state.targetMode = { kind: "skill_bishop" };
    renderGame();
  } else if (effRole === "emperor") {
    sendGameAction({ type: "skill_emperor" });
  } else if (effRole === "thief") {
    state.targetMode = { kind: "skill_thief" };
    renderGame();
  }
});

function renderGameOverCenterBar(g) {
  const bar = $("gameover-center-bar");
  if (!bar) return;
  if (g.phase !== "game_over") {
    bar.classList.add("hidden");
    return;
  }
  bar.classList.remove("hidden");
  const actionHtml = state.offline
    ? `<button id="btn-offline-restart" class="btn btn-sm btn-gold">返回单机设置</button>`
    : state.you?.is_host
    ? `<button id="btn-center-restart" class="btn btn-sm btn-gold">返回大厅再来一局</button>`
    : `<span style="color:#422006;font-weight:800;font-size:11px;">等待房主返回大厅…</span>`;
  bar.innerHTML = `
    <div class="gameover-center-head">
      <div class="gameover-center-title">${esc(g.winner_name)}获胜！</div>
      ${actionHtml}
    </div>
    <div class="gameover-center-reason">${esc(g.win_reason)}</div>
  `;
  if (state.you?.is_host) {
    $("btn-center-restart").onclick = () => sendWs({ type: "restart_lobby" });
  }
  if (state.offline) $("btn-offline-restart").onclick = leaveRoom;

  if (!state.lastGameOverShown) {
    state.lastGameOverShown = true;
    const isSpec = Boolean(g.is_spectator || state.you?.is_spectator);
    const me = g.players.find((p) => p.seat === g.my_seat);
    const playerWon = Boolean(
      me &&
        (me.faction === g.winner ||
          (g.winner === "bounty_solo" && me.role === "bounty" && me.bounty_rogue))
    );
    const isVictory = isSpec || playerWon;
    const overlay = $("gameover-banner-overlay");
    if (overlay) {
      overlay.classList.remove("hidden", "victory", "defeat");
      overlay.classList.add(isVictory ? "victory" : "defeat");
      overlay.classList.toggle("after-card-impact", g.events?.some((evt) =>
        evt.id > state.lastEventId && ["skill_reaper", "skill_assassin_hit"].includes(evt.type)
      ));
      overlay.innerHTML = `
        <div class="gameover-banner-card">
          <div class="gameover-banner-title">${isVictory ? "Victory!" : "Game Over"}</div>
          <div class="gameover-banner-sub">${esc(g.winner_name)}获胜 · ${esc(g.win_reason)}</div>
          <div class="gameover-banner-hint">点击任意处收起横幅</div>
        </div>
      `;
    }
    if (isVictory && vfx) {
      vfx.triggerFireworks();
    }
  }
}

function renderGuardAmountBar(me, g) {
  const bar = $("guard-amount-bar");
  if (!bar) return;
  if (
    !state.guardTargetSeat ||
    g.phase !== "playing" ||
    g.active_prompt ||
    !me ||
    effectiveSkillRole(me) !== "guard" ||
    me.status !== "alive" ||
    me.hp <= 0
  ) {
    state.guardTargetSeat = null;
    bar.classList.add("hidden");
    return;
  }
  const target = g.players.find((p) => p.seat === state.guardTargetSeat);
  if (!target || target.status !== "alive" || target.seat === me.seat) {
    state.guardTargetSeat = null;
    bar.classList.add("hidden");
    return;
  }
  bar.classList.remove("hidden");
  const btns = [];
  for (let amt = 1; amt <= me.hp; amt++) {
    const label = amt === me.hp ? `${amt}血 (全转自杀)` : `${amt}血`;
    const cls = amt === me.hp ? "btn btn-sm btn-danger" : "btn btn-sm btn-gold";
    btns.push(`<button class="${cls}" data-guard-amt="${amt}">${label}</button>`);
  }
  bar.innerHTML = `
    <div style="font-size:13px;font-weight:900;color:#0e4a8a;">
      生命守护 → 向 ${target.seat}号 ${esc(target.name)} 转移生命值（使用后暴露身份）
    </div>
    <div class="guard-amount-btns">
      ${btns.join("")}
      <button id="btn-guard-bar-cancel" class="btn btn-sm">取消</button>
    </div>
  `;
  bar.querySelectorAll("[data-guard-amt]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const amt = parseInt(btn.getAttribute("data-guard-amt"), 10);
      const tSeat = state.guardTargetSeat;
      state.guardTargetSeat = null;
      bar.classList.add("hidden");
      sendGameAction({ type: "skill_guard", target_seat: tSeat, amount: amt });
    });
  });
  $("btn-guard-bar-cancel").onclick = () => {
    state.guardTargetSeat = null;
    bar.classList.add("hidden");
  };
}

function renderCrossbowBar(me, g) {
  const bar = $("crossbow-amount-bar");
  if (!bar) return;
  if (
    !state.crossbowState ||
    g.phase !== "playing" ||
    g.active_prompt ||
    !me ||
    me.status !== "alive" ||
    g.current_seat !== me.seat ||
    g.sub_phase !== "action"
  ) {
    state.crossbowState = null;
    bar.classList.add("hidden");
    return;
  }
  const target = g.players.find((p) => p.seat === state.crossbowState.targetSeat);
  const strikes = (me.hand || []).filter((c) => c.type === "strike");
  const canKillUndeadWithCrossbow = Boolean(me.wine_buff && target?.status === "dying" && target?.undead_immortal);
  if (!target || (target.status !== "alive" && !canKillUndeadWithCrossbow) || target.seat === me.seat || strikes.length === 0) {
    state.crossbowState = null;
    bar.classList.add("hidden");
    return;
  }
  const maxShots = Math.min(strikes.length, Math.max(1, target.max_hp - 1));
  bar.classList.remove("hidden");
  const btns = [];
  for (let cnt = 1; cnt <= maxShots; cnt++) {
    btns.push(`<button class="btn btn-sm btn-danger" data-xb-cnt="${cnt}">连发 ${cnt} 张【杀】</button>`);
  }
  bar.innerHTML = `
    <div style="font-size:13px;font-weight:900;color:#c41d30;">
      诸葛连弩 → ${target.seat}号 ${esc(target.name)}（上限 ${Math.max(1, target.max_hp - 1)} 张杀）
    </div>
    <div class="guard-amount-btns">
      ${btns.join("")}
      <button id="btn-xb-bar-cancel" class="btn btn-sm">取消</button>
    </div>
  `;
  bar.querySelectorAll("[data-xb-cnt]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const cnt = parseInt(btn.getAttribute("data-xb-cnt"), 10);
      const { cardId, targetSeat } = state.crossbowState;
      const strikeIds = strikes.slice(0, cnt).map((c) => c.id);
      state.crossbowState = null;
      bar.classList.add("hidden");
      sendGameAction({
        type: "play_crossbow",
        card_id: cardId,
        target_seat: targetSeat,
        strike_ids: strikeIds,
      });
    });
  });
  $("btn-xb-bar-cancel").onclick = () => {
    state.crossbowState = null;
    bar.classList.add("hidden");
  };
}

// ------------------------------------------------------------------
// Modals (Dodge, Self-Save, Duel, Loyalist Confirm)
// ------------------------------------------------------------------

function renderPromptModal(me) {
  const g = state.game;
  const modal = $("prompt-modal");
  const box = $("prompt-modal-content");

  if (!me || g.phase === "game_over" || g.is_spectator) {
    modal.classList.add("hidden");
    return;
  }

  const p = g.active_prompt;
  if (!p) {
    if (state.alchemistModalOpen) {
    const hand = me.hand || [];
    if (hand.length === 0) {
      state.alchemistModalOpen = false;
      modal.classList.add("hidden");
      return;
    }
    modal.classList.remove("hidden");
    const cardsHtml = hand
      .map((c) => {
        const cm = CARD_META[c.type] || { name: c.type };
        const sel = state.alchemistSelected.has(c.id) ? "selected" : "";
        return `<button type="button" class="alchemy-pick-btn ${sel}" data-alch-card="${c.id}">${getCardSvg(c.type)}<span>${esc(cm.name)}</span></button>`;
      })
      .join("");
    box.innerHTML = `
      <h3>炼金术师 · 炼金术（选 1~3 张转化）</h3>
      <p>挑选 1 到 3 张手牌，每张牌将随机变成一张与原类型不同的新牌！已选 ${state.alchemistSelected.size}/3 张：</p>
      <div class="alchemy-card-grid">${cardsHtml}</div>
      <div class="modal-actions">
        <button id="m-alch-cancel" class="btn">取消</button>
        <button id="m-alch-ok" class="btn btn-gold" ${state.alchemistSelected.size >= 1 && state.alchemistSelected.size <= 3 ? "" : "disabled"}>确认炼金 (${state.alchemistSelected.size})</button>
      </div>
    `;
    box.querySelectorAll("[data-alch-card]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const cid = btn.getAttribute("data-alch-card");
        if (state.alchemistSelected.has(cid)) {
          state.alchemistSelected.delete(cid);
        } else if (state.alchemistSelected.size < 3) {
          state.alchemistSelected.add(cid);
        }
        renderPromptModal(me);
      });
    });
    $("m-alch-cancel").onclick = () => {
      state.alchemistModalOpen = false;
      state.alchemistSelected.clear();
      modal.classList.add("hidden");
    };
    $("m-alch-ok").onclick = () => {
      const ids = Array.from(state.alchemistSelected);
      state.alchemistModalOpen = false;
      state.alchemistSelected.clear();
      modal.classList.add("hidden");
      sendGameAction({ type: "skill_alchemist", card_ids: ids });
    };
    return;
  }

  if (state.loyalistConfirmOpen) {
    modal.classList.remove("hidden");
    const baseDmg = Math.max(1, g.settings.loyalist_damage ?? g.settings.initial_hp - 1);
    const dmg = Math.max(1, baseDmg - (me.loyalist_uses || 0));
    box.innerHTML = `
      <h3>忠臣 · 忠烈自爆</h3>
      <p>发动后你将暴露身份并立即自杀进入濒死，对圆桌左右相邻的存活玩家造成 ${dmg} 点不可闪避伤害！确定发动吗？</p>
      <div class="modal-actions">
        <button id="m-loy-cancel" class="btn">再想想</button>
        <button id="m-loy-ok" class="btn btn-danger">确认自爆！</button>
      </div>
    `;
    $("m-loy-cancel").onclick = () => {
      state.loyalistConfirmOpen = false;
      modal.classList.add("hidden");
    };
    $("m-loy-ok").onclick = () => {
      state.loyalistConfirmOpen = false;
      modal.classList.add("hidden");
      sendGameAction({ type: "skill_loyalist" });
    };
    return;
  }

  if (state.assassinTargetSeat) {
    const tgt = g.players.find((x) => x.seat === state.assassinTargetSeat);
    if (!tgt || tgt.status !== "alive" || tgt.revealed) {
      state.assassinTargetSeat = null;
      modal.classList.add("hidden");
      return;
    }
    modal.classList.remove("hidden");
    const revealedRoles = new Set(g.players.filter((x) => x.revealed).map((x) => x.role));
    const pool = (g.available_roles && g.available_roles.length ? g.available_roles : Object.keys(ROLE_META)).filter(
      (r) => (me.role !== "assassin" || r !== "assassin") && !revealedRoles.has(r)
    );
    const btnsHtml = pool
      .map((r) => {
        const rm = ROLE_META[r];
        if (!rm) return "";
        return `<button class="guess-role-btn" data-guess-role="${r}" style="color:${rm.color};">${getRoleSvg(r)}<span>${rm.name}</span></button>`;
      })
      .join("");
    box.innerHTML = `
      <h3>刺客 · 刺杀（猜职业）</h3>
      <p>目标：<strong>${tgt.seat}号 ${esc(tgt.name)}</strong>。猜中公开其身份并令其降至 1 血（1 血直接出局）；猜错仅暴露身份。</p>
      <div class="guess-role-grid">${btnsHtml}</div>
      <div class="modal-actions">
        <button id="m-ass-cancel" class="btn">先不猜了</button>
      </div>
    `;
    box.querySelectorAll("[data-guess-role]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const guess = btn.getAttribute("data-guess-role");
        const tSeat = state.assassinTargetSeat;
        state.assassinTargetSeat = null;
        modal.classList.add("hidden");
        sendGameAction({ type: "skill_assassin", target_seat: tSeat, guessed_role: guess });
      });
    });
    $("m-ass-cancel").onclick = () => {
      state.assassinTargetSeat = null;
      modal.classList.add("hidden");
    };
    return;
  }

  if (state.imperialEdictCardId) {
    const cid = state.imperialEdictCardId;
    if (!(me.hand || []).some((c) => c.id === cid)) {
      state.imperialEdictCardId = null;
      modal.classList.add("hidden");
      return;
    }
    modal.classList.remove("hidden");
    box.innerHTML = `
      <h3>锦囊 · 天子敕令（二选一）</h3>
      <p>作为执掌天子敕令的玩家，请选择本轮要颁布的全场敕令：</p>
      <div class="modal-actions">
        <button id="m-edict-anti" class="btn btn-danger">其余全员禁疗 1 回合</button>
        <button id="m-edict-draw" class="btn btn-success">所有人（含自己）摸 1 牌</button>
        <button id="m-edict-cancel" class="btn">先不出了</button>
      </div>
    `;
    $("m-edict-anti").onclick = () => {
      state.imperialEdictCardId = null;
      modal.classList.add("hidden");
      sendGameAction({ type: "play_imperial_edict", card_id: cid, mode: "anti_heal_others" });
    };
    $("m-edict-draw").onclick = () => {
      state.imperialEdictCardId = null;
      modal.classList.add("hidden");
      sendGameAction({ type: "play_imperial_edict", card_id: cid, mode: "draw_all" });
    };
    $("m-edict-cancel").onclick = () => {
      state.imperialEdictCardId = null;
      modal.classList.add("hidden");
    };
    return;
  }

  modal.classList.add("hidden");
  return;
  }

  // Server active_prompt has priority over any pending client-local modal!
  state.alchemistModalOpen = false;
  state.loyalistConfirmOpen = false;
  state.assassinTargetSeat = null;
  state.imperialEdictCardId = null;

  if (p.type === "nullify_trick" && p.target_seat === me.seat) {
    modal.classList.remove("hidden");
    box.innerHTML = `
      <h3>锦囊防御 · 无懈可击</h3>
      <p>${p.source_seat}号对你使用了【${esc(p.card_name || "锦囊牌")}】，是否打出【无懈可击】抵消本次效果？</p>
      <div class="modal-actions">
        <button id="m-nt-no" class="btn btn-danger">不挡，吃下效果</button>
        <button id="m-nt-yes" class="btn btn-success">打出【无懈可击】！</button>
      </div>
    `;
    $("m-nt-no").onclick = () => sendGameAction({ type: "respond_nullify_trick", use_nullify: false });
    $("m-nt-yes").onclick = () => sendGameAction({ type: "respond_nullify_trick", use_nullify: true });
    return;
  }

  if (p.type === "pick_target_card" && p.actor_seat === me.seat) {
    modal.classList.remove("hidden");
    const hand = p.target_hand || [];
    const isSteal = p.trick_kind === "steal";
    const cardsHtml = hand
      .map((c) => {
        const cm = CARD_META[c.type] || { name: c.type };
        return `<button type="button" class="alchemy-pick-btn" data-pick-target-card="${c.id}">${getCardSvg(c.type)}<span>${esc(cm.name)}</span></button>`;
      })
      .join("");
    box.innerHTML = `
      <h3>${isSteal ? "顺手牵羊 · 挑选拿走 1 张牌" : "过河拆桥 · 挑选弃置 1 张牌"}</h3>
      <p>目标：<strong>${p.target_seat}号 ${esc(p.target_name || "")}</strong>（全部真实手牌共 ${hand.length} 张，点击立即${isSteal ? "收入手牌" : "丢进弃牌堆"}）：</p>
      <div class="alchemy-card-grid">${cardsHtml}</div>
    `;
    box.querySelectorAll("[data-pick-target-card]").forEach((btn) => {
      btn.addEventListener("click", () => {
        sendGameAction({ type: "respond_pick_target_card", card_id: btn.getAttribute("data-pick-target-card") });
      });
    });
    return;
  }

  if (p.type === "card_duel_turn" && p.responder_seat === me.seat) {
    modal.classList.remove("hidden");
    const hasStrike = !me.sealed_active && (me.hand || []).some((c) => c.type === "strike");
    const strikeBtn = hasStrike
      ? `<button id="m-cduel-yes" class="btn btn-success">打出【杀】！</button>`
      : "";
    box.innerHTML = `
      <h3>决斗交锋 · 第 ${p.round || 1} 轮</h3>
      <p>对手 ${p.opponent_seat}号 正在与你进行【决斗】（已拼 ${p.strikes_played || 0} 杀）。期间全员禁止放技能、打出的【杀】不吃【酒】。轮到你出【杀】，否则直接受到 1 点伤害！</p>
      <div class="modal-actions">
        <button id="m-cduel-no" class="btn btn-danger">${hasStrike ? "不出杀，认输 (-1血)" : "无杀可用，认输 (-1血)"}</button>
        ${strikeBtn}
      </div>
    `;
    $("m-cduel-no").onclick = () => sendGameAction({ type: "respond_card_duel", use_strike: false });
    if (hasStrike) {
      $("m-cduel-yes").onclick = () => sendGameAction({ type: "respond_card_duel", use_strike: true });
    }
    return;
  }

  if (p.type === "harvest_pick" && p.picker_seat === me.seat) {
    modal.classList.remove("hidden");
    const pool = p.pool || [];
    const picked = p.picked || [];
    const pickedHtml = picked.length
      ? `<p style="font-size:12px;color:var(--ink-muted);">已挑选：${picked.map((x) => `${x.seat}号→【${esc(CARD_META[x.card?.type]?.name || x.card?.type || "")}】`).join(" · ")}</p>`
      : "";
    const cardsHtml = pool
      .map((c) => {
        const cm = CARD_META[c.type] || { name: c.type };
        return `<button type="button" class="alchemy-pick-btn" data-harvest-card="${c.id}">${getCardSvg(c.type)}<span>${esc(cm.name)}</span></button>`;
      })
      .join("");
    box.innerHTML = `
      <h3>五谷丰登 · 到你选牌！</h3>
      <p>${p.source_seat}号 打出了【五谷丰登】，请从以下亮出的剩余牌中挑选 1 张加入手牌：</p>
      ${pickedHtml}
      <div class="alchemy-card-grid">${cardsHtml}</div>
    `;
    box.querySelectorAll("[data-harvest-card]").forEach((btn) => {
      btn.addEventListener("click", () => {
        sendGameAction({ type: "respond_harvest_pick", card_id: btn.getAttribute("data-harvest-card") });
      });
    });
    return;
  }

  if (p.type === "borrow_arrows" && p.target_seat === me.seat) {
    modal.classList.remove("hidden");
    const aoeName = CARD_META[p.aoe_type]?.name || "群体锦囊";
    const needName = CARD_META[p.card_needed]?.name || "杀";
    box.innerHTML = `
      <h3>草船借箭好时机！</h3>
      <p>${p.source_seat}号打出了【${aoeName}】！是否打出【草船借箭】先免疫本次伤害，并在结算后收集别人打出的【${needName}】（最多2张）？</p>
      <div class="modal-actions">
        <button id="m-borrow-no" class="btn">先留着</button>
        <button id="m-borrow-yes" class="btn btn-success">打出【草船借箭】！</button>
      </div>
    `;
    $("m-borrow-no").onclick = () => sendGameAction({ type: "respond_borrow_arrows", use_card: false });
    $("m-borrow-yes").onclick = () => sendGameAction({ type: "respond_borrow_arrows", use_card: true });
    return;
  }

  if (p.type === "damage_react" && p.target_seat === me.seat) {
    modal.classList.remove("hidden");
    const srcText = p.source_seat ? `${p.source_seat}号` : "未知来源";
    const maxHpNote = p.reduce_max_hp ? `并扣除 ${p.reduce_max_hp} 点上限` : "";
    const nullBtn = p.can_nullify
      ? `<button id="m-dr-nullify" class="btn btn-success">打出【无懈可击】</button>`
      : "";
    const cacBtn = p.can_cactus
      ? `<button id="m-dr-cactus" class="btn btn-gold">仙人掌·荆棘</button>`
      : "";
    box.innerHTML = `
      <h3>不可闪避的伤害来袭！</h3>
      <p>${srcText}对你造成 ${p.amount || 1} 点伤害${maxHpNote}，是否触发免伤响应？</p>
      <div class="modal-actions">
        <button id="m-dr-no" class="btn btn-danger">硬扛下来</button>
        ${nullBtn}
        ${cacBtn}
      </div>
    `;
    $("m-dr-no").onclick = () => sendGameAction({ type: "respond_damage_react", response_mode: "pass" });
    if (p.can_nullify) {
      $("m-dr-nullify").onclick = () => sendGameAction({ type: "respond_damage_react", response_mode: "nullify" });
    }
    if (p.can_cactus) {
      $("m-dr-cactus").onclick = () => sendGameAction({ type: "respond_damage_react", response_mode: "cactus" });
    }
    return;
  }

  if (p.type === "aoe_respond" && p.target_seat === me.seat) {
    modal.classList.remove("hidden");
    const aoeName = CARD_META[p.aoe_type]?.name || "群体锦囊";
    const needName = CARD_META[p.card_needed]?.name || "杀";
    const cardBtn = p.can_card
      ? `<button id="m-aoe-yes" class="btn btn-success">打出【${needName}】挡住</button>`
      : "";
    const nullBtn = p.can_nullify
      ? `<button id="m-aoe-nullify" class="btn btn-blue">打出【无懈可击】</button>`
      : "";
    const cacBtn = p.can_cactus
      ? `<button id="m-aoe-cactus" class="btn btn-gold">仙人掌·荆棘</button>`
      : "";
    box.innerHTML = `
      <h3>${aoeName} 来袭！</h3>
      <p>${p.source_seat}号打出了【${aoeName}】，快抵御以免掉 1 血！</p>
      <div class="modal-actions">
        <button id="m-aoe-no" class="btn btn-danger">硬扛（-1血）</button>
        ${cardBtn}
        ${nullBtn}
        ${cacBtn}
      </div>
    `;
    $("m-aoe-no").onclick = () => sendGameAction({ type: "respond_aoe", response_mode: "pass" });
    if (p.can_card) {
      $("m-aoe-yes").onclick = () => sendGameAction({ type: "respond_aoe", response_mode: "card" });
    }
    if (p.can_nullify) {
      $("m-aoe-nullify").onclick = () => sendGameAction({ type: "respond_aoe", response_mode: "nullify" });
    }
    if (p.can_cactus) {
      $("m-aoe-cactus").onclick = () => sendGameAction({ type: "respond_aoe", response_mode: "cactus" });
    }
    return;
  }

  if (p.type === "dodge" && p.target_seat === me.seat) {
    modal.classList.remove("hidden");
    const reqDodges = Number(p.dodges_required || 1);
    const attackLabel =
      p.kind === "undead_slash"
        ? "你正处于亡灵不灭状态，对面一【斩】砍过来了！甩 1 张【闪】或【无懈可击】躲开？"
        : p.kind === "undead_wine_strike"
          ? "你正处于亡灵不灭状态，对面打出一发【酒杀】！甩 1 张【闪】或【无懈可击】躲开？"
          : reqDodges > 1
            ? `${p.source_seat}号朝你招呼了一发带【酒】强化【杀】（${p.amount || 2}伤），需同时甩出 ${reqDodges} 张【闪】才躲得掉！`
            : `${p.source_seat}号朝你招呼过来了，要不要防御这 ${p.amount || 1} 点伤害？`;
    const dodgeBtn = p.can_dodge !== false
      ? `<button id="m-dodge-yes" class="btn btn-success">甩 ${reqDodges > 1 ? reqDodges + " 张" : "一张"}【闪】！</button>`
      : "";
    const nullBtn = p.can_nullify
      ? `<button id="m-dodge-nullify" class="btn btn-blue">打出【无懈可击】</button>`
      : "";
    const cacBtn = p.can_cactus
      ? `<button id="m-dodge-cactus" class="btn btn-gold">仙人掌·荆棘</button>`
      : "";
    box.innerHTML = `
      <h3>有人动手啦！</h3>
      <p>${attackLabel}</p>
      <div class="modal-actions">
        <button id="m-dodge-no" class="btn btn-danger">硬扛下来</button>
        ${dodgeBtn}
        ${nullBtn}
        ${cacBtn}
      </div>
    `;
    $("m-dodge-no").onclick = () => sendGameAction({ type: "respond_dodge", response_mode: "pass" });
    if (p.can_dodge !== false) {
      $("m-dodge-yes").onclick = () => sendGameAction({ type: "respond_dodge", response_mode: "dodge" });
    }
    if (p.can_nullify) {
      $("m-dodge-nullify").onclick = () => sendGameAction({ type: "respond_dodge", response_mode: "nullify" });
    }
    if (p.can_cactus) {
      $("m-dodge-cactus").onclick = () => sendGameAction({ type: "respond_dodge", response_mode: "cactus" });
    }
    return;
  }

  if (p.type === "self_save" && p.target_seat === me.seat) {
    modal.classList.remove("hidden");
    const hasPeach = (me.hand || []).some((c) => c.type === "peach");
    const hasWine = (me.hand || []).some((c) => c.type === "wine");
    const peachBtn = hasPeach
      ? `<button id="m-save-peach" class="btn btn-success">啃【桃】续命！</button>`
      : "";
    const wineBtn = hasWine
      ? `<button id="m-save-wine" class="btn btn-gold">灌口【酒】顶住！</button>`
      : "";
    box.innerHTML = `
      <h3>要撑不住了！</h3>
      <p>血条见底啦！手里还有【桃】或【酒】，赶紧来一口保住最后 1 滴血？</p>
      <div class="modal-actions">
        <button id="m-save-no" class="btn btn-danger">算了，听天由命</button>
        ${wineBtn}
        ${peachBtn}
      </div>
    `;
    $("m-save-no").onclick = () => sendGameAction({ type: "respond_self_save", use_peach: false });
    if (hasPeach) {
      $("m-save-peach").onclick = () =>
        sendGameAction({ type: "respond_self_save", use_peach: true, card_type: "peach" });
    }
    if (hasWine) {
      $("m-save-wine").onclick = () =>
        sendGameAction({ type: "respond_self_save", use_peach: true, card_type: "wine" });
    }
    return;
  }

  if (p.type === "duel" && (p.challenger_seat === me.seat || p.target_seat === me.seat)) {
    modal.classList.remove("hidden");
    const oppSeat = p.challenger_seat === me.seat ? p.target_seat : p.challenger_seat;
    const opp = g.players.find((x) => x.seat === oppSeat);
    const chosen = p.own_choice;
    const tieText = p.last_tie
      ? `<span style="color:#c41d30;font-weight:900;">上一轮双方平局！请重新出拳！</span><br/>`
      : "";

    box.innerHTML = `
      <h3>生死单挑 · 剪刀石头布（第 ${p.round} 轮）</h3>
      <p>${tieText}对手：${oppSeat}号 ${esc(opp?.name || "")}。败者将直接出局且无法用桃自救！</p>
      <div class="rps-row">
        <button class="rps-btn ${chosen === "rock" ? "chosen" : ""}" data-rps="rock" ${chosen ? "disabled" : ""}>✊ 石头</button>
        <button class="rps-btn ${chosen === "scissors" ? "chosen" : ""}" data-rps="scissors" ${chosen ? "disabled" : ""}>✌️ 剪刀</button>
        <button class="rps-btn ${chosen === "paper" ? "chosen" : ""}" data-rps="paper" ${chosen ? "disabled" : ""}>✋ 布</button>
      </div>
      <div style="text-align:center;font-size:13px;font-weight:800;color:var(--ink-muted);">
        ${chosen ? "已出拳，等待对方选择…" : "请立即选择你的出拳"}
      </div>
    `;
    box.querySelectorAll("[data-rps]").forEach((btn) => {
      btn.addEventListener("click", () => {
        sendGameAction({ type: "respond_duel", choice: btn.getAttribute("data-rps") });
      });
    });
    return;
  }

  modal.classList.add("hidden");
}

document.addEventListener("pointerdown", () => {
  state.keyboardNavActive = false;
}, { passive: true });

bootstrapApp();

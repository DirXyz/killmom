import { CARD_META, ROLE_META, VFXCanvas, getCardSvg, getFeedIconSvg, getRoleSvg } from "./art.js";
import { SoundEngine, VoiceChat } from "./audio.js";
import { InputManager } from "./input.js";
import {
  applyDownloadedUpdate,
  bindLifecycle,
  checkForUpdates,
  createRoomTransport,
  getUpdateDownloadStatus,
  initPlatformInfo,
  normalizeTargetAddr,
  platformInfo,
  probeRoom,
  saveMirrorPrefix,
  startUpdateDownload,
} from "./platform.js";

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

function showScreen(name) {
  Object.entries(screens).forEach(([k, el]) => {
    el.classList.toggle("hidden", k !== name);
  });
  if (inputMgr) {
    inputMgr.updateJoystickVisibility(name === "game");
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
  lastDrawFeedCount: 0,
  speakingTimers: new Map(),
  guardTargetSeat: null,
  loyalistConfirmOpen: false,
  cutinTimer: null,
  selfDeathTimer: null,
  joyCardIndex: 0,
  joyTargetIndex: 0,
  latestReleaseInfo: null,
  updatePollTimer: null,
  pendingJoinMeta: null,
  currentScreen: "connect",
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
    if (isTalking) {
      pill.textContent = "正在语音中 (松开 V 闭麦)";
      pill.classList.add("green");
      touchBtn?.classList.add("talking");
      if (touchBtn) touchBtn.textContent = "正在语音…";
    } else {
      pill.textContent = "按住 V 开麦说话";
      pill.classList.remove("green");
      touchBtn?.classList.remove("talking");
      if (touchBtn) touchBtn.textContent = "按住说话";
    }
    if (state.you) {
      const voiceSlot = state.you.is_spectator
        ? 100 + Math.max(0, state.you.spectator_index ?? 0)
        : state.you.slot_index;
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
  if (g.phase !== "playing") return true;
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
    if (voice.transmitting && !voice.loopback) voice.stopTalking();
  },
  onCancelTarget: () => {
    if (state.targetMode || state.guardTargetSeat) {
      state.targetMode = null;
      state.guardTargetSeat = null;
      renderGame();
    }
  },
  onNavigateHorizontal: (dir) => handleJoystickNavigate(dir),
  onConfirmFocused: () => handleJoystickConfirm(),
});
inputMgr.init();

function handleJoystickNavigate(dir) {
  const g = state.game;
  if (!g || g.is_spectator || state.you?.is_spectator) return;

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
  const idx = Math.max(0, Math.min(state.joyCardIndex, hand.length - 1));
  const card = hand[idx];
  const isMyDiscard =
    g.phase === "playing" &&
    !g.active_prompt &&
    g.current_seat === me.seat &&
    g.sub_phase === "discard" &&
    me.status === "alive";
  const isMyAction =
    g.phase === "playing" &&
    !g.active_prompt &&
    g.current_seat === me.seat &&
    g.sub_phase === "action" &&
    me.status === "alive";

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
        const active = lp.speaking || (state.speakingTimers.get(idx) || 0) > now;
        el.classList.toggle("speaking", active);
      }
    });
    (state.lobby.spectators || []).forEach((sp, sIdx) => {
      const el = document.querySelector(`[data-lobby-spec="${sIdx}"]`);
      if (el) {
        const active = sp.speaking || (state.speakingTimers.get(100 + sIdx) || 0) > now;
        el.classList.toggle("speaking", active);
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
        const active = (lp && lp.speaking) || (state.speakingTimers.get(idx) || 0) > now;
        pod.classList.toggle("speaking", active);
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
  }
}

function connectLocalHeartbeat() {
  if (platformInfo.isAndroid) return;
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  try {
    state.localWs = new WebSocket(`${proto}//${location.host}/api/local-ws`);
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
});

// ------------------------------------------------------------------
// Platform initialization & Update Controls
// ------------------------------------------------------------------

async function bootstrapApp() {
  await initPlatformInfo();
  document.body.classList.toggle("platform-android", platformInfo.isAndroid);
  document.body.classList.toggle("platform-pc", !platformInfo.isAndroid);
  connectLocalHeartbeat();

  const verText = `版本 v${platformInfo.appVersion} · ${platformInfo.isAndroid ? "Android端" : "PC端"}`;
  $("app-version-pill").textContent = verText;
  $("upd-cur-ver").textContent = `v${platformInfo.appVersion}`;
  $("input-mirror-prefix").value = platformInfo.mirrorPrefix || "";

  if (platformInfo.isAndroid) {
    $("host-connect-box").classList.add("hidden");
    $("connect-grid").classList.add("android-single");
    $("join-box-desc").innerHTML =
      "手机端请加入 <strong>PC 房主</strong> 开启的房间（推荐 PC 开启“旁观者托管开房”+ 樱花映射 TCP 隧道，输入 <strong>节点域名:端口</strong> 即可低延迟直连）。";
    inputMgr.setJoystickEnabled(true);
    $("btn-toggle-joystick").textContent = "虚拟摇杆：开";
  }

  silentStartupUpdateCheck();
}

async function silentStartupUpdateCheck() {
  try {
    const res = await checkForUpdates(platformInfo.mirrorPrefix);
    state.latestReleaseInfo = res;
    if (res.ok && res.has_update) {
      $("update-dot")?.classList.remove("hidden");
      showToast(`发现新版本 v${res.latest_version}，可点击左上角“检查更新”升级。`);
    }
  } catch (_) {}
}

function openUpdateModal(autoCheck = true) {
  $("update-modal").classList.remove("hidden");
  $("upd-cur-ver").textContent = `v${platformInfo.appVersion}`;
  $("input-mirror-prefix").value = platformInfo.mirrorPrefix || "";
  if (state.latestReleaseInfo) {
    renderUpdateCheckResult(state.latestReleaseInfo);
  }
  if (autoCheck) {
    runManualUpdateCheck();
  }
}

async function runManualUpdateCheck() {
  $("upd-message").textContent = "正在连接 GitHub Releases 检查最新版本…";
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
    $("upd-latest-ver").textContent = "检查失败";
    $("upd-message").textContent = res.error || "无法获取版本信息，请检查网络或配置加速镜像。";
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
      $("upd-message").textContent = `发现新版本 v${res.latest_version}（安装包：${res.asset.name}）`;
      dlBtn.classList.remove("hidden");
    } else {
      $("upd-message").textContent = `发现新版本 v${res.latest_version}，但当前 Release 未匹配到本平台安装包，请前往 GitHub Releases 页面手动下载。`;
      dlBtn.classList.add("hidden");
    }
  } else {
    $("update-dot")?.classList.add("hidden");
    $("upd-message").textContent = `当前已是最新版本（v${platformInfo.appVersion}）。`;
    dlBtn.classList.add("hidden");
  }
}

function pollUpdateDownload() {
  if (state.updatePollTimer) {
    clearInterval(state.updatePollTimer);
    state.updatePollTimer = null;
  }
  state.updatePollTimer = setInterval(async () => {
    const st = await getUpdateDownloadStatus();
    const wrap = $("upd-progress-wrap");
    const fill = $("upd-progress-fill");
    const text = $("upd-progress-text");
    wrap.classList.remove("hidden");
    const pct = Math.max(0, Math.min(100, Number(st.percent || 0)));
    fill.style.width = `${pct}%`;
    text.textContent = `${pct}%`;

    if (st.status === "ready") {
      clearInterval(state.updatePollTimer);
      state.updatePollTimer = null;
      $("upd-message").textContent = "更新包下载完成！点击“立即安装并重启”完成更新。";
      $("btn-upd-download").classList.add("hidden");
      $("btn-upd-apply").classList.remove("hidden");
    } else if (st.status === "error") {
      clearInterval(state.updatePollTimer);
      state.updatePollTimer = null;
      $("upd-message").textContent = st.error || "下载更新包失败，可尝试配置 GitHub 加速镜像后重试。";
      $("btn-upd-download").disabled = false;
    }
  }, 350);
}

$("btn-open-update").addEventListener("click", () => openUpdateModal(true));
$("btn-lobby-update").addEventListener("click", () => openUpdateModal(true));
$("btn-upd-close").addEventListener("click", () => $("update-modal").classList.add("hidden"));
$("btn-upd-check").addEventListener("click", () => runManualUpdateCheck());

$("btn-save-mirror").addEventListener("click", async () => {
  const mirror = $("input-mirror-prefix").value.trim();
  const res = await saveMirrorPrefix(mirror);
  if (res.ok) {
    showToast("镜像设置已保存。");
  }
});

$("btn-upd-download").addEventListener("click", async () => {
  const asset = state.latestReleaseInfo?.asset;
  if (!asset) return;
  const mirror = $("input-mirror-prefix").value.trim();
  $("btn-upd-download").disabled = true;
  $("upd-progress-wrap").classList.remove("hidden");
  $("upd-message").textContent = `正在下载 ${asset.name}…`;
  await startUpdateDownload(asset.download_url, asset.name, mirror);
  pollUpdateDownload();
});

$("btn-upd-apply").addEventListener("click", async () => {
  const res = await applyDownloadedUpdate();
  if (!res.ok) {
    showToast(res.error || "无法启动安装程序。", true);
    return;
  }
  showToast(res.message || "正在安装更新，游戏将自动重启…");
});

$("btn-vm-close").addEventListener("click", () => {
  $("version-mismatch-modal").classList.add("hidden");
});
$("btn-vm-update").addEventListener("click", () => {
  $("version-mismatch-modal").classList.add("hidden");
  openUpdateModal(true);
});

$("btn-toggle-joystick").addEventListener("click", () => {
  const next = !inputMgr.joystickEnabled;
  inputMgr.setJoystickEnabled(next);
  inputMgr.updateJoystickVisibility(true);
  $("btn-toggle-joystick").textContent = `虚拟摇杆：${next ? "开" : "关"}`;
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
  sendWs({ type: "game_action", action });
}

function connectToRoom(rawAddr, nickname, { asSpectator = false, spectatorHost = false } = {}) {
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
        showToast(errText || "连接房间失败，请点击“测试连通性”排查地址与端口。", true);
      },
      onClose: () => {
        if (state.transport === transport) {
          state.transport = null;
          state.you = null;
          state.lobby = null;
          state.game = null;
          state.targetMode = null;
          state.hoveredCardType = null;
          $("prompt-modal").classList.add("hidden");
          showScreen("connect");
          showToast("已与房间断开连接。");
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
    showScreen("lobby");
    return;
  }
  if (msg.type === "state") {
    state.you = msg.you;
    state.lobby = msg.lobby;
    const prevPhase = state.game ? state.game.phase : null;
    state.game = msg.game;

    if (!state.game) {
      state.targetMode = null;
      state.guardTargetSeat = null;
      state.hoveredCardType = null;
      state.discardSelected.clear();
      state.lastEventId = 0;
      state.lastFeedCount = 0;
      state.lastDrawFeedCount = 0;
      $("prompt-modal").classList.add("hidden");
      $("self-death-overlay").classList.add("hidden");
      $("guard-amount-bar").classList.add("hidden");
      $("gameover-center-bar").classList.add("hidden");
      $("vfx-dom-layer").innerHTML = "";
      showScreen("lobby");
      renderLobby();
    } else {
      if (prevPhase === null) {
        state.lastEventId = 0;
        state.lastFeedCount = 0;
        state.lastDrawFeedCount = 0;
      }
      showScreen("game");
      ensureVfx();
      renderGame();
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

function processNewEvents(events) {
  const g = state.game;
  const seatName = (s) => {
    const p = g?.players?.find((x) => x.seat === s);
    return p ? `${s}号 ${p.name}` : `${s}号`;
  };
  const isSpectator = Boolean(state.you?.is_spectator || g?.is_spectator);

  for (const evt of events) {
    if (evt.id <= state.lastEventId) continue;
    state.lastEventId = evt.id;
    sound.playEvent(evt.type);
    if (vfx) vfx.triggerEvent(evt);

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
    } else if (evt.type === "card_peach") {
      spawnSeatPlayedCard(evt.source_seat, "peach");
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      triggerSeatJuice(evt.target_seat, "juice-bounce");
      const label = evt.mode === "revive" ? "复活!" : "+1♥";
      spawnFloatText(evt.target_seat, label, "#ff5ca8");
    } else if (evt.type === "damage") {
      triggerCameraPunch(false);
      triggerSeatJuice(evt.target_seat, "hit-flash");
      spawnFloatText(evt.target_seat, `-${evt.amount}♥`, "#ff4757");
    } else if (evt.type === "player_dead") {
      triggerCameraPunch(true);
      triggerSeatJuice(evt.seat, "hit-flash");
      sound.playEvent("card_slash");
      spawnSeatDeathSlash(evt.seat);
      if (!isSpectator && evt.seat === g?.my_seat) {
        triggerSelfDeathOverlay();
      }
    } else if (evt.type === "skill_guard") {
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      triggerSeatJuice(evt.target_seat, "juice-bounce");
      spawnFloatText(evt.target_seat, `+${evt.amount}♥`, "#2ed573");
      showCutIn(getRoleSvg("guard"), "守卫 · 生命转移", `${seatName(evt.source_seat)} 为 ${seatName(evt.target_seat)} 转移 ${evt.amount} 血`, "#1e90ff");
    } else if (evt.type === "skill_loyalist") {
      triggerCameraPunch(true);
      triggerSeatJuice(evt.source_seat, "hit-flash");
      showCutIn(getRoleSvg("loyalist"), "忠臣 · 忠烈自爆", `${seatName(evt.source_seat)} 引爆自身重创邻座`, "#ffc312");
    } else if (evt.type === "skill_killer") {
      triggerCameraPunch(true);
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      showCutIn(getRoleSvg("killer"), "杀手 · 自爆暗杀", `${seatName(evt.source_seat)} 突袭 ${seatName(evt.target_seat)}`, "#ff4757");
    } else if (evt.type === "lord_triggered") {
      triggerSeatJuice(evt.seat, "juice-bounce");
      showCutIn(getRoleSvg("lord"), "领主 · 临终敕令", `${seatName(evt.seat)} 即将公布一名玩家身份`, "#ff6b81");
    } else if (evt.type === "skill_demon") {
      triggerCameraPunch(false);
      triggerSeatJuice(evt.source_seat, "juice-bounce");
      showCutIn(getRoleSvg("demon"), "恶魔之子 · 生死单挑", `${seatName(evt.source_seat)} 挑战 ${seatName(evt.target_seat)}`, "#9c51ff");
    }
  }
}

// ------------------------------------------------------------------
// Connect Screen Actions
// ------------------------------------------------------------------

$("btn-create-room").addEventListener("click", async () => {
  if (platformInfo.isAndroid) {
    return showToast("手机端不便端口映射，请使用“加入好友房间”连接 PC 房主。", true);
  }
  const nick = $("input-nickname").value.trim();
  const port = parseInt($("input-host-port").value, 10) || 25678;
  const spectatorHost = Boolean($("chk-spectator-host").checked);
  if (!nick) return showToast("请先输入临时昵称。", true);

  try {
    const resp = await fetch("/api/host/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ port }),
    });
    const data = await resp.json();
    if (!resp.ok || !data.ok) {
      return showToast(data.error || "开启房间失败。", true);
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

$("btn-probe-room").addEventListener("click", async () => {
  const addr = $("input-join-addr").value.trim();
  if (!addr) return showToast("请先输入要测试的房主地址。", true);
  try {
    const data = await probeRoom(addr);
    showToast(data.detail || (data.ok ? "连通成功" : "连接失败"), !data.ok);
  } catch {
    showToast("连通性探测失败，请检查地址格式与网络。", true);
  }
});

$("btn-join-room").addEventListener("click", () => {
  const nick = $("input-nickname").value.trim();
  const addr = $("input-join-addr").value.trim();
  const joinRole = $("select-join-role").value;
  if (!nick) return showToast("请先输入临时昵称。", true);
  if (!normalizeTargetAddr(addr)) {
    return showToast("请输入有效的房主地址（IP:端口 或 映射域名:端口）。", true);
  }
  connectToRoom(addr, nick, { asSpectator: joinRole === "spectator", spectatorHost: false });
});

// ------------------------------------------------------------------
// Lobby Rendering & Controls
// ------------------------------------------------------------------

function renderLobby() {
  const lobby = state.lobby;
  const you = state.you;
  if (!lobby || !you) return;

  $("lobby-port-pill").textContent = `端口：${lobby.port}`;
  $("lobby-ip-pill").textContent = `局域网IP：${(lobby.local_ips || []).join(" / ")}`;
  $("lobby-count-badge").textContent = `${lobby.players.length} / 6`;

  const maxSpecs = lobby.settings?.max_spectators ?? lobby.max_spectators ?? 8;
  const specs = lobby.spectators || [];
  $("lobby-spec-badge").textContent = `${specs.length} / ${maxSpecs}`;

  const rolePill = $("lobby-role-pill");
  if (you.is_spectator) {
    rolePill.textContent = you.is_host ? "身份：旁观房主（托管）" : "身份：旁观者";
    rolePill.className = "pill blue";
    $("btn-switch-role").textContent = "切换为参赛玩家";
    $("btn-switch-role").disabled = lobby.players.length >= 6;
  } else {
    rolePill.textContent = you.is_host ? "身份：房主玩家" : "身份：参赛玩家";
    rolePill.className = "pill green";
    $("btn-switch-role").textContent = "切换为旁观观战";
    $("btn-switch-role").disabled = (you.is_host && platformInfo.isAndroid) || specs.length >= maxSpecs;
  }

  const listEl = $("lobby-slot-list");
  listEl.innerHTML = "";
  for (let i = 0; i < 6; i++) {
    const p = lobby.players[i];
    const row = document.createElement("div");
    row.className = `lobby-slot ${p ? "" : "empty"}`;
    row.dataset.lobbySlot = String(i);
    if (!p) {
      row.innerHTML = `<span>空位 #${i + 1}</span><span style="color:var(--ink-muted);font-size:12px;">等待玩家或添加人机</span>`;
    } else {
      const tags = [];
      if (p.is_host) tags.push('<span class="pill">房主</span>');
      if (p.is_bot) tags.push('<span class="pill green">AI人机</span>');
      if (p.platform === "android") tags.push('<span class="pill blue">手机</span>');
      if (p.player_id === you.player_id) tags.push('<span class="pill">我</span>');
      const kickBtn =
        you.is_host && p.player_id !== you.player_id
          ? `<button class="btn btn-sm btn-danger" data-kick="${esc(p.player_id)}" data-bot="${p.is_bot ? "1" : "0"}">移除</button>`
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
    specListEl.innerHTML = `<span style="font-size:12px;color:var(--ink-muted);">暂无旁观者</span>`;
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
  $("btn-add-bot").disabled = !isHost || lobby.players.length >= 6;
  $("btn-fill-bots").disabled = !isHost || lobby.players.length >= 6;
  $("btn-remove-bot").disabled = !isHost || !lobby.players.some((p) => p.is_bot);
  $("btn-start-game").disabled = !isHost || lobby.players.length !== 6;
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
    el.disabled = !isHost;
  });
  document.querySelectorAll("[data-weight]").forEach((el) => {
    const key = el.getAttribute("data-weight");
    el.value = settings.deck_weights[key] ?? 0;
    el.disabled = !isHost;
  });
}

function pushUpdatedSettings() {
  if (!state.you?.is_host || !state.lobby) return;
  const next = { ...state.lobby.settings, deck_weights: { ...state.lobby.settings.deck_weights } };
  document.querySelectorAll("[data-setting]").forEach((el) => {
    const key = el.getAttribute("data-setting");
    if (el.tagName === "SELECT") {
      next[key] = el.value === "true";
    } else {
      next[key] = parseInt(el.value, 10);
    }
  });
  document.querySelectorAll("[data-weight]").forEach((el) => {
    const key = el.getAttribute("data-weight");
    next.deck_weights[key] = parseInt(el.value, 10);
  });
  sendWs({ type: "update_settings", settings: next });
}

document.querySelectorAll("[data-setting], [data-weight]").forEach((el) => {
  el.addEventListener("change", pushUpdatedSettings);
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
$("btn-start-game").addEventListener("click", () => sendWs({ type: "start_game" }));

$("btn-leave-room").addEventListener("click", leaveRoom);
$("btn-game-leave").addEventListener("click", leaveRoom);

async function leaveRoom() {
  if (state.transport) {
    const t = state.transport;
    state.transport = null;
    t.close();
  }
  if (state.hosting) {
    state.hosting = false;
    try {
      await fetch("/api/host/stop", { method: "POST" });
    } catch (_) {}
  }
  state.game = null;
  state.lobby = null;
  state.you = null;
  $("prompt-modal").classList.add("hidden");
  $("self-death-overlay").classList.add("hidden");
  showScreen("connect");
}

function toggleMute() {
  sound.muted = !sound.muted;
  const label = sound.muted ? "音效：关" : "音效：开";
  $("btn-mute-sfx").textContent = label;
  $("btn-game-mute").textContent = label;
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
  if (state.targetMode.kind === "card_peach_any") {
    return p.status === "dying" || (p.status === "alive" && p.hp < g.settings.initial_hp);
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
  } else if (tm.kind === "card_peach_any") {
    const target = g.players.find((x) => x.seat === seat);
    if (target && target.status === "dying") {
      sendGameAction({ type: "play_peach_revive", card_id: tm.cardId, target_seat: seat });
    } else {
      sendGameAction({ type: "play_peach_heal", card_id: tm.cardId, target_seat: seat });
    }
  } else if (tm.kind === "skill_guard_target") {
    state.guardTargetSeat = seat;
  } else if (tm.kind === "skill_killer") {
    sendGameAction({ type: "skill_killer", target_seat: seat });
  } else if (tm.kind === "skill_demon") {
    sendGameAction({ type: "skill_demon", target_seat: seat });
  }
  renderGame();
}

function renderCsgoFeed(feedItems) {
  const feedEl = $("csgo-feed");
  if (!feedEl) return;

  const wasNearBottom =
    feedEl.scrollHeight - feedEl.scrollTop - feedEl.clientHeight < 36;

  if (!feedItems || feedItems.length === 0) {
    feedEl.innerHTML = `<div style="color:var(--ink-muted);font-size:12px;text-align:center;padding:24px 0;">等待开局交互播报…</div>`;
    state.lastFeedCount = 0;
    return;
  }

  feedEl.innerHTML = feedItems
    .map((item) => {
      const actorHtml = item.actor_seat
        ? `<span class="feed-actor">${item.actor_seat}号 ${esc(item.actor_name)}</span>`
        : "";
      const targetHtml = item.target_seat
        ? `<span class="feed-target">${item.target_seat}号 ${esc(item.target_name)}</span>`
        : item.target_name
          ? `<span class="feed-target">${esc(item.target_name)}</span>`
          : "";
      const detailHtml = item.detail ? `<span class="feed-detail">${esc(item.detail)}</span>` : "";
      return `
        <div class="feed-item accent-${esc(item.accent || "gray")}">
          ${actorHtml}
          <span class="feed-mid">${getFeedIconSvg(item.icon)}<span>${esc(item.badge)}</span></span>
          ${targetHtml}
          ${detailHtml}
        </div>
      `;
    })
    .join("");

  if (wasNearBottom || feedItems.length > state.lastFeedCount) {
    feedEl.scrollTop = feedEl.scrollHeight;
  }
  state.lastFeedCount = feedItems.length;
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
  if (card.type === "strike" || card.type === "slash") {
    return g.attacks_used_this_turn < 1;
  }
  if (card.type === "peach") {
    return g.players.some(
      (p) => p.status === "dying" || (p.status === "alive" && p.hp < g.settings.initial_hp)
    );
  }
  return false;
}

function renderGame() {
  const g = state.game;
  if (!g) return;
  const isSpectator = Boolean(g.is_spectator || state.you?.is_spectator);
  const me = g.players.find((p) => p.seat === g.my_seat);

  $("game-turn-badge").textContent = `第 ${g.turn_number} 回合`;
  const subLabel =
    g.sub_phase === "draw"
      ? "你的抽牌阶段"
      : g.sub_phase === "discard"
        ? "你的弃牌阶段"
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

  $("pile-info").textContent = `牌堆: ${g.draw_pile_count} | 弃牌: ${g.discard_pile_count}`;
  $("top-discard-info").textContent = g.top_discard
    ? `最近弃牌: 【${CARD_META[g.top_discard.type]?.name || g.top_discard.type}】`
    : "最近弃牌: 无";
  renderGameOverCenterBar(g);
  renderCsgoFeed(g.feed || []);
  renderDrawFeed(g.draw_feed || []);

  if (!isSpectator) {
    renderGuardAmountBar(me, g);
  } else {
    $("guard-amount-bar").classList.add("hidden");
  }

  const showDrawPopup =
    !isSpectator &&
    g.phase === "playing" &&
    !g.active_prompt &&
    g.current_seat === g.my_seat &&
    g.sub_phase === "draw" &&
    me?.status === "alive";
  const drawPopup = $("draw-popup");
  drawPopup.classList.toggle("hidden", !showDrawPopup);
  if (showDrawPopup) {
    $("draw-popup-title").textContent = `你的抽牌阶段 · 还可抽取 ${g.draws_remaining} 张`;
  }

  const targetableSeats = g.players.filter((p) => isSeatTargetable(p)).map((p) => p.seat);
  const focusedTargetSeat =
    targetableSeats.length > 0 && (state.targetMode || g.phase === "peeking" || g.active_prompt?.type === "lord_reveal")
      ? targetableSeats[Math.max(0, Math.min(state.joyTargetIndex, targetableSeats.length - 1))]
      : null;

  // 6 seats around table
  const seatsLayer = $("seats-layer");
  seatsLayer.innerHTML = "";
  const anchorSeat = g.my_seat || 1;
  for (const p of g.players) {
    const rel = (p.seat - anchorSeat + 6) % 6;
    const isSelfSeat = !isSpectator && p.seat === g.my_seat;
    const isFollowedSeat = isSpectator && g.follow_seat === p.seat;
    const targetable = isSeatTargetable(p);
    const knownFactionClass = p.faction ? `known-${p.faction}` : "";

    const pod = document.createElement("div");
    pod.dataset.seatPod = String(p.seat);
    pod.className = [
      "seat-pod",
      `rel-${rel}`,
      knownFactionClass,
      g.phase === "playing" && g.current_seat === p.seat ? "active-turn" : "",
      p.status === "dying" ? "dying" : "",
      p.status === "dead" ? "dead" : "",
      targetable ? "targetable" : "",
      isFollowedSeat ? "following" : "",
      inputMgr.joystickEnabled && focusedTargetSeat === p.seat ? "joy-focused" : "",
    ]
      .filter(Boolean)
      .join(" ");

    const roleMeta = p.role ? ROLE_META[p.role] : null;
    const roleLabel = roleMeta
      ? `<span style="color:${roleMeta.color};">${roleMeta.name}${p.revealed ? "（已公开）" : ""}</span>`
      : `<span style="color:#64748b;">未知身份</span>`;

    let statusText = `${p.hand_count} 张牌`;
    if (p.status === "dying") {
      statusText =
        g.settings.dying_rounds === 0 ? "濒死（无限轮）" : `濒死（剩${p.dying_rounds_left}轮）`;
    } else if (p.status === "dead") {
      statusText = "已阵亡";
    }

    const peekNote =
      isSelfSeat && p.peeked_by && p.peeked_by.length > 0
        ? `<div class="peek-badge">注意：${p.peeked_by.map((s) => `${s}号`).join("、")} 查看了你</div>`
        : "";

    const heartsHtml = isSelfSeat
      ? `<span style="color:#5a678a;font-size:11px;font-weight:800;">我的座位</span>`
      : `<div class="hp-hearts" title="生命 ${p.hp}/${p.max_hp}">${renderHearts(p.hp, p.max_hp, true)}</div>`;

    pod.innerHTML = `
      <div class="seat-top">
        <div class="seat-avatar">${getRoleSvg(p.role)}</div>
        <div class="seat-info">
          <div class="seat-name-row">
            <span class="seat-num">${p.seat}号</span>
            <span class="seat-name-text">${esc(p.name)}</span>
          </div>
          <div class="seat-role-tag">${roleLabel}</div>
        </div>
      </div>
      <div class="seat-meta">
        ${heartsHtml}
        <span style="color:var(--ink-muted);font-size:11px;font-weight:800;">${statusText}</span>
      </div>
      ${peekNote}
    `;

    if (targetable || isSpectator) {
      pod.style.cursor = "pointer";
      pod.addEventListener("click", () => handleSeatClick(p.seat));
    }
    seatsLayer.appendChild(pod);
  }

  $("player-bottom-hud").classList.toggle("hidden", isSpectator);
  $("spectator-hud").classList.toggle("hidden", !isSpectator);

  if (isSpectator) {
    renderSpectatorHud(g);
    $("prompt-modal").classList.add("hidden");
  } else {
    renderBottomHud(me);
    renderPromptModal(me);
  }
  updateSpeakingRings();
}

function renderSpectatorHud(g) {
  const you = state.you || {};
  const followed = g.follow_seat ? g.players.find((p) => p.seat === g.follow_seat) : null;
  const voiceHint = g.settings.allow_spectator_voice
    ? "本局允许旁观者开麦语音"
    : "本局旁观者默认局内禁麦防剧透";

  $("spec-summary-col").innerHTML = `
    <div style="font-size:15px;font-weight:900;color:#0e4a8a;">
      ${you.is_host ? "PC 旁观房主模式" : "自由观战席位"}
    </div>
    <div style="font-size:12px;color:#334155;font-weight:700;line-height:1.45;">
      当前视角：<strong>${followed ? `跟随 ${followed.seat}号 ${esc(followed.name)}` : "自由上帝视角（全局）"}</strong><br/>
      模式：${g.god_view ? "上帝视角（可见全场身份）" : "普通视角"} · ${voiceHint}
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
    <button class="btn btn-sm ${freeActive}" data-follow-seat="">自由上帝视角</button>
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
  $("my-role-panel").innerHTML = `
    <div class="my-role-head">
      <div class="seat-avatar">${getRoleSvg(me.role)}</div>
      <div>
        <div style="font-weight:900;font-size:16px;color:${meta.color || "#1e2540"};">${meta.name || "未知"}</div>
        <div style="font-size:12px;font-weight:800;color:#5a678a;">${meta.factionName || ""} · ${me.seat}号位</div>
      </div>
    </div>
    <div class="my-role-desc">${esc(meta.desc || "")}</div>
    <div class="my-hp-bar" title="我的生命值 ${me.hp}/${me.max_hp}">
      ${renderHearts(me.hp, me.max_hp, true)}
    </div>
  `;

  const targetBox = $("target-prompt-box");
  const targetText = $("targeting-text");
  const cancelBtn = $("btn-cancel-target");

  if (g.phase === "peeking" && !me.has_peeked) {
    targetBox.classList.add("active");
    targetText.textContent = "开局查看：请点击圆桌上任意一名其他玩家查看身份";
    cancelBtn.classList.add("hidden");
  } else if (g.active_prompt?.type === "lord_reveal" && g.active_prompt.actor_seat === me.seat) {
    targetBox.classList.add("active");
    targetText.textContent = "领主临终敕令：请直接点击圆桌上任意一名未暴露玩家公布其身份";
    cancelBtn.classList.add("hidden");
  } else if (state.targetMode) {
    targetBox.classList.add("active");
    cancelBtn.classList.remove("hidden");
    const labelMap = {
      card_strike: "点击一名存活玩家作为【杀】目标",
      card_slash: "点击一名存活玩家作为【斩】目标",
      card_peach_any: "点击受伤存活玩家回血，或点击濒死玩家复活",
      skill_guard_target: "点击一名存活玩家作为【守卫转血】目标",
      skill_killer: "点击一名存活玩家发动【杀手暗杀】",
      skill_demon: "点击一名存活玩家发起【生死单挑】",
    };
    targetText.textContent = labelMap[state.targetMode.kind] || "请选择目标";
  } else {
    targetBox.classList.remove("active");
    cancelBtn.classList.add("hidden");
    if (g.phase === "playing" && g.current_seat === me.seat) {
      targetText.textContent =
        g.sub_phase === "draw"
          ? "请在桌面中央选择是否抽牌"
          : g.sub_phase === "discard"
            ? `请点击选择 ${me.hand.length - g.settings.max_hand_size} 张牌弃置`
            : "轮到你出牌，点击手牌或右侧技能";
    } else {
      targetText.textContent = "等待其他玩家行动中…";
    }
  }

  const isMyAction =
    g.phase === "playing" &&
    !g.active_prompt &&
    g.current_seat === me.seat &&
    g.sub_phase === "action" &&
    me.status === "alive";
  const isMyDiscard =
    g.phase === "playing" &&
    !g.active_prompt &&
    g.current_seat === me.seat &&
    g.sub_phase === "discard" &&
    me.status === "alive";

  const handEl = $("hand-cards");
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
    const isJoyFocus = inputMgr.joystickEnabled && idx === state.joyCardIndex;
    cardEl.className = `game-card card-${card.type} ${usable ? "" : "disabled"} ${isSel ? "selected" : ""} ${isJoyFocus ? "joy-focused" : ""}`;
    cardEl.innerHTML = `
      <div class="card-title-row">
        <span style="color:${cm.color};">${cm.name}</span>
        <span style="font-size:11px;font-weight:900;color:#5a678a;">${cm.badge}</span>
      </div>
      ${getCardSvg(card.type)}
      <div style="font-size:11px;font-weight:800;color:#5a678a;">${usable ? "点击使用" : "当前不可用"}</div>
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

  const activeCardType =
    state.hoveredCardType ||
    (state.targetMode?.cardId ? me.hand.find((c) => c.id === state.targetMode.cardId)?.type : null);
  renderCardDescBox(activeCardType);

  const canSkill = canClickRoleSkill(me, g);
  const skillBtn = $("btn-skill-use");
  if (me.role === "mom" || me.role === "lord") {
    skillBtn.textContent = me.role === "mom" ? "无主动技能" : "死亡时自动触发";
    skillBtn.disabled = true;
  } else if (me.role === "killer" && me.killer_skill_used) {
    skillBtn.textContent = "暗杀已用尽";
    skillBtn.disabled = true;
  } else {
    skillBtn.textContent = `发动：${meta.skillName || "技能"}`;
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
  if (!["guard", "loyalist", "killer", "demon"].includes(me.role)) return false;
  if (me.role === "killer" && me.killer_skill_used) return false;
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

  if (card.type === "strike") {
    state.targetMode = { kind: "card_strike", cardId: card.id };
    renderGame();
  } else if (card.type === "slash") {
    state.targetMode = { kind: "card_slash", cardId: card.id };
    renderGame();
  } else if (card.type === "peach") {
    const validTargets = g.players.filter(
      (p) => p.status === "dying" || (p.status === "alive" && p.hp < g.settings.initial_hp)
    );
    if (validTargets.length === 1 && validTargets[0].seat === me.seat) {
      sendGameAction({ type: "play_peach_heal", card_id: card.id, target_seat: me.seat });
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
  renderGame();
});

$("btn-end-turn").addEventListener("click", () => {
  state.targetMode = null;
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
  if (me.role === "guard") {
    state.guardTargetSeat = null;
    state.targetMode = { kind: "skill_guard_target" };
    renderGame();
  } else if (me.role === "loyalist") {
    state.loyalistConfirmOpen = true;
    renderPromptModal(me);
  } else if (me.role === "killer") {
    state.targetMode = { kind: "skill_killer" };
    renderGame();
  } else if (me.role === "demon") {
    state.targetMode = { kind: "skill_demon" };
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
  const actionHtml = state.you?.is_host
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
}

function renderGuardAmountBar(me, g) {
  const bar = $("guard-amount-bar");
  if (!bar) return;
  if (
    !state.guardTargetSeat ||
    g.phase !== "playing" ||
    g.active_prompt ||
    !me ||
    me.role !== "guard" ||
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
      向 ${target.seat}号 ${esc(target.name)} 转移生命值（使用后暴露身份）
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

  if (state.loyalistConfirmOpen) {
    modal.classList.remove("hidden");
    const dmg = Math.max(1, g.settings.loyalist_damage ?? g.settings.initial_hp - 1);
    box.innerHTML = `
      <h3>忠臣技能 · 忠烈自爆</h3>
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

  const p = g.active_prompt;
  if (!p) {
    modal.classList.add("hidden");
    return;
  }

  if (p.type === "dodge" && p.target_seat === me.seat) {
    modal.classList.remove("hidden");
    box.innerHTML = `
      <h3>受到攻击！</h3>
      <p>${p.source_seat}号玩家对你发动了攻击，是否打出【闪】来规避这 1 点伤害？</p>
      <div class="modal-actions">
        <button id="m-dodge-no" class="btn btn-danger">放弃闪避（承受伤害）</button>
        <button id="m-dodge-yes" class="btn btn-success">打出【闪】规避</button>
      </div>
    `;
    $("m-dodge-no").onclick = () => sendGameAction({ type: "respond_dodge", use_dodge: false });
    $("m-dodge-yes").onclick = () => sendGameAction({ type: "respond_dodge", use_dodge: true });
    return;
  }

  if (p.type === "self_save" && p.target_seat === me.seat) {
    modal.classList.remove("hidden");
    box.innerHTML = `
      <h3>生死关头 · 桃自救</h3>
      <p>你的血量已归零！手牌中有【桃】，是否立即吃桃自救（保留1点生命）？</p>
      <div class="modal-actions">
        <button id="m-save-no" class="btn btn-danger">放弃自救</button>
        <button id="m-save-yes" class="btn btn-success">使用【桃】自救！</button>
      </div>
    `;
    $("m-save-no").onclick = () => sendGameAction({ type: "respond_self_save", use_peach: false });
    $("m-save-yes").onclick = () => sendGameAction({ type: "respond_self_save", use_peach: true });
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

bootstrapApp();

// CC0 OGG Audio playback with Web Audio API procedural synth fallback + Push-to-Talk (V key)

const VOICE_MAGIC = 0x01;
const TARGET_SAMPLE_RATE = 16000;

const SFX_FILES = {
  draw: "/static/assets/sfx/draw.ogg",
  strike: "/static/assets/sfx/strike.ogg",
  slash: "/static/assets/sfx/slash.ogg",
  dodge: "/static/assets/sfx/dodge.ogg",
  peach: "/static/assets/sfx/peach.ogg",
  explode: "/static/assets/sfx/explode.ogg",
  damage: "/static/assets/sfx/damage.ogg",
  reveal: "/static/assets/sfx/reveal.ogg",
  duel: "/static/assets/sfx/duel.ogg",
  win: "/static/assets/sfx/win.ogg",
};

const EVENT_SFX_MAP = {
  turn_started: null,
  card_drawn: "draw",
  card_strike: "strike",
  card_slash: "slash",
  card_crossbow: "strike",
  card_savage_assault: "explode",
  card_arrow_barrage: "slash",
  card_aoe_defend: "dodge",
  card_dodge: "dodge",
  card_peach: "peach",
  card_wine: "peach",
  card_steal: "draw",
  card_dismantle: "damage",
  skill_guard: "peach",
  skill_doctor: "peach",
  skill_detective: "reveal",
  skill_loyalist: "explode",
  skill_killer: "strike",
  skill_assassin_hit: "slash",
  skill_assassin_miss: "dodge",
  skill_cowboy_lock: "reveal",
  skill_cowboy_fire: "explode",
  skill_knight: "duel",
  skill_lord: "reveal",
  skill_reaper: "slash",
  skill_cactus: "damage",
  skill_madman: "draw",
  skill_demon: "duel",
  skill_alchemist: "draw",
  skill_bishop: "peach",
  skill_emperor: "reveal",
  skill_vampire: "damage",
  skill_ghost: "dodge",
  skill_succubus: "reveal",
  skill_thief: "draw",
  skill_echo: "reveal",
  mom_passive_revive: "peach",
  skill_lock_cancelled: "reveal",
  undead_immortal: "reveal",
  bounty_rogue: "reveal",
  chaos_triggered: "duel",
  card_nullify: "dodge",
  card_ex_nihilo: "draw",
  card_swap_hand: "draw",
  card_imperial_edict: "reveal",
  card_borrow_arrows: "dodge",
  borrow_arrows_gain: "draw",
  card_miracle_heal: "peach",
  card_purify: "peach",
  card_anti_heal: "damage",
  card_poison: "reveal",
  poison_damage: "damage",
  card_peach_garden: "peach",
  card_chaos: "duel",
  damage: "damage",
  role_revealed: "reveal",
  lord_triggered: "reveal",
  duel_resolved: "duel",
  game_over: "win",
};

const BGM_PLAYLIST = [
  "/static/assets/audio/bgm_main.mp3",
  "/static/assets/audio/bgm_2.mp3",
  "/static/assets/audio/bgm_3.mp3",
];
const BGM_BASE_CALIBRATION = 0.26;

export class SoundEngine {
  constructor() {
    this.ctx = null;
    this.muted = false;
    this.masterVolume = 1.0;
    this.bgmVolume = 0.45;
    this.sfxVolume = 0.85;
    this.voiceVolume = 1.0;
    this.bgmEnabled = true;
    this.sfxEnabled = true;
    this.voiceEnabled = true;
    this.buffers = new Map();
    this.voiceBuffers = new Map();
    this._voicePending = new Map();
    this._voiceFailed = new Set();
    this._voiceMaxCache = 48;
    this.voiceGain = null;
    this._activeVoiceSource = null;
    this._activeVoiceClipGain = null;
    this._activeVoiceKey = null;
    this._voiceQueue = [];
    this._voiceMaxQueue = 3;
    this._voiceDraining = false;
    this._voiceGapTimer = null;
    this._voicePlaySeq = 0;
    this._loading = false;
    this._unlocked = false;

    this._bgmAudio = null;
    this._currentBgmUrl = null;
    this._bgmFadeRaf = null;
    this._bgmFadeMult = 1.0;
    this._bgmTransitionId = 0;
    this._pendingBgmRestart = false;
    this._suspended = false;
    this._windowFocused = typeof document !== "undefined" ? (!document.hidden && document.hasFocus()) : true;
    this._initBgmElement();
  }

  _pickRandomBgmUrl(excludeCurrent = true) {
    if (BGM_PLAYLIST.length === 0) return "";
    const pool =
      excludeCurrent && this._currentBgmUrl && BGM_PLAYLIST.length > 1
        ? BGM_PLAYLIST.filter((u) => u !== this._currentBgmUrl)
        : BGM_PLAYLIST;
    return pool[Math.floor(Math.random() * pool.length)];
  }

  _initBgmElement() {
    if (typeof Audio === "undefined") return;
    try {
      const url = this._pickRandomBgmUrl(false);
      const audio = new Audio(url);
      audio.loop = false;
      audio.preload = "auto";
      audio.volume = 0;
      audio.addEventListener("ended", () => {
        this.restartBgm();
      });
      this._currentBgmUrl = url;
      this._bgmAudio = audio;
    } catch (_) {
      this._bgmAudio = null;
    }
  }

  applySettings(cfg) {
    if (!cfg) return;
    this.muted = Boolean(cfg.muted);
    this.bgmEnabled = cfg.bgm_enabled !== undefined ? Boolean(cfg.bgm_enabled) : true;
    this.sfxEnabled = cfg.sfx_enabled !== undefined ? Boolean(cfg.sfx_enabled) : true;
    this.voiceEnabled = cfg.voice_enabled !== undefined ? Boolean(cfg.voice_enabled) : true;
    this.masterVolume = Math.max(0, Math.min(1, Number(cfg.master_volume ?? 100) / 100));
    this.bgmVolume = Math.max(0, Math.min(1, Number(cfg.bgm_volume ?? 45) / 100));
    this.sfxVolume = Math.max(0, Math.min(1, Number(cfg.sfx_volume ?? 85) / 100));
    this.voiceVolume = Math.max(0, Math.min(1, Number(cfg.voice_volume ?? 100) / 100));
    this._syncVoiceGainNow();
    if (this.muted || !this.voiceEnabled) {
      this.clearVoiceQueue(true);
    }
    this._syncBgmState();
  }

  unlockFromGesture() {
    this._unlocked = true;
    this._ensureCtx();
    if (this._pendingBgmRestart) {
      this._pendingBgmRestart = false;
      this.restartBgm();
    } else {
      this._syncBgmState();
    }
  }

  _effectiveSfxGain() {
    if (this.muted || !this.sfxEnabled) return 0;
    return this.masterVolume * this.sfxVolume;
  }

  _effectiveVoiceGain() {
    if (this.muted || !this.voiceEnabled) return 0;
    return Math.max(0, Math.min(1.25, this.masterVolume * this.sfxVolume * this.voiceVolume));
  }

  _syncVoiceGainNow() {
    if (this.voiceGain && this.ctx) {
      const target = this._effectiveVoiceGain();
      try {
        this.voiceGain.gain.setTargetAtTime(target, this.ctx.currentTime, 0.02);
      } catch (_) {
        this.voiceGain.gain.value = target;
      }
    }
  }

  _effectiveBgmGain() {
    if (this.muted || !this.bgmEnabled) return 0;
    return Math.max(0, Math.min(1, this.masterVolume * this.bgmVolume * BGM_BASE_CALIBRATION));
  }

  _applyBgmVolumeNow() {
    if (!this._bgmAudio) return;
    const v = Math.max(0, Math.min(1, this._effectiveBgmGain() * this._bgmFadeMult));
    this._bgmAudio.volume = v;
  }

  _fadeBgmMult(fromMult, toMult, durationMs, onDone) {
    if (this._bgmFadeRaf) {
      cancelAnimationFrame(this._bgmFadeRaf);
      this._bgmFadeRaf = null;
    }
    if (durationMs <= 16) {
      this._bgmFadeMult = toMult;
      this._applyBgmVolumeNow();
      if (onDone) onDone();
      return;
    }
    const start = performance.now();
    const step = (now) => {
      const t = Math.min(1, (now - start) / durationMs);
      this._bgmFadeMult = fromMult + (toMult - fromMult) * t;
      this._applyBgmVolumeNow();
      if (t < 1) {
        this._bgmFadeRaf = requestAnimationFrame(step);
      } else {
        this._bgmFadeRaf = null;
        if (onDone) onDone();
      }
    };
    this._bgmFadeRaf = requestAnimationFrame(step);
  }

  restartBgm() {
    const audio = this._bgmAudio;
    if (!audio) return;
    const nextUrl = this._pickRandomBgmUrl(true);
    if (!this._unlocked) {
      this._pendingBgmRestart = true;
      try {
        if (nextUrl && nextUrl !== this._currentBgmUrl) {
          this._currentBgmUrl = nextUrl;
          audio.src = nextUrl;
        }
        audio.currentTime = 0;
      } catch (_) {}
      return;
    }

    const token = ++this._bgmTransitionId;

    const startFromZero = () => {
      if (token !== this._bgmTransitionId) return;
      const targetGain = this._effectiveBgmGain();
      try {
        if (nextUrl && nextUrl !== this._currentBgmUrl) {
          this._currentBgmUrl = nextUrl;
          audio.src = nextUrl;
        }
        audio.currentTime = 0;
      } catch (_) {}
      if (this._suspended || !this._windowFocused || targetGain <= 0.002) {
        this._bgmFadeMult = 1.0;
        this._applyBgmVolumeNow();
        if (!audio.paused) audio.pause();
        return;
      }
      this._bgmFadeMult = 0.0;
      this._applyBgmVolumeNow();
      this._pendingBgmRestart = false;
      const playProm = audio.play();
      if (playProm && typeof playProm.catch === "function") {
        playProm.catch(() => {
          this._pendingBgmRestart = true;
          const retryUnlock = () => {
            window.removeEventListener("pointerdown", retryUnlock);
            window.removeEventListener("keydown", retryUnlock);
            this.unlockFromGesture();
          };
          window.addEventListener("pointerdown", retryUnlock, { passive: true });
          window.addEventListener("keydown", retryUnlock, { passive: true });
        });
      }
      this._fadeBgmMult(0.0, 1.0, 160);
    };

    if (!audio.paused && audio.volume > 0.005) {
      this._fadeBgmMult(this._bgmFadeMult, 0.0, 110, startFromZero);
    } else {
      startFromZero();
    }
  }

  setWindowFocused(focused) {
    const next = Boolean(focused);
    if (this._windowFocused === next) return;
    this._windowFocused = next;
    if (!next && this._bgmFadeRaf) {
      cancelAnimationFrame(this._bgmFadeRaf);
      this._bgmFadeRaf = null;
    }
    this._syncBgmState();
  }

  _syncBgmState() {
    const audio = this._bgmAudio;
    if (!audio) return;
    const targetGain = this._effectiveBgmGain();
    const shouldPlay = this._unlocked && !this._suspended && this._windowFocused && targetGain > 0.002;
    this._applyBgmVolumeNow();
    if (shouldPlay) {
      if (this._pendingBgmRestart) {
        this._pendingBgmRestart = false;
        this.restartBgm();
        return;
      }
      if (audio.paused) {
        this._bgmFadeMult = 0.0;
        this._applyBgmVolumeNow();
        const playProm = audio.play();
        if (playProm && typeof playProm.catch === "function") {
          playProm.catch(() => {
            this._pendingBgmRestart = true;
          });
        }
        this._fadeBgmMult(0.0, 1.0, 140);
      }
    } else if (!audio.paused) {
      audio.pause();
    }
  }

  playPreviewTone(channel = "sfx") {
    const ctx = this._ensureCtx();
    if (!ctx) return;
    const base = channel === "bgm" ? this.masterVolume * this.bgmVolume : this.masterVolume * this.sfxVolume;
    const g = this.muted ? 0 : Math.max(0.01, base * 0.16);
    if (g <= 0) return;
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = channel === "bgm" ? "triangle" : "sine";
    osc.frequency.setValueAtTime(channel === "bgm" ? 587.33 : 740, now);
    osc.frequency.exponentialRampToValueAtTime(channel === "bgm" ? 783.99 : 1046.5, now + 0.09);
    gain.gain.setValueAtTime(g, now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + 0.13);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.14);
  }

  playSfx(key, gainVal = 0.42) {
    if (this._effectiveSfxGain() <= 0.001) return;
    if (!this._playBuffer(key, gainVal)) {
      this._tone(620, 880, 0.11, "sine", 0.09);
    }
  }

  _ensureCtx() {
    if (!this.ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) {
        this.ctx = new AC();
        this.voiceGain = this.ctx.createGain();
        this.voiceGain.gain.value = this._effectiveVoiceGain();
        this.voiceGain.connect(this.ctx.destination);
      }
    }
    if (this.ctx && this.ctx.state === "suspended") {
      this.ctx.resume().catch(() => {});
    }
    if (this.ctx && !this._loading) {
      this._loading = true;
      this._preloadAll();
    }
    return this.ctx;
  }

  _stopActiveVoice(fadeSec = 0.045) {
    const prevSrc = this._activeVoiceSource;
    const prevGain = this._activeVoiceClipGain;
    this._activeVoiceSource = null;
    this._activeVoiceClipGain = null;
    this._activeVoiceKey = null;
    if (this._voiceGapTimer) {
      clearTimeout(this._voiceGapTimer);
      this._voiceGapTimer = null;
    }
    if (!prevSrc) return;
    try {
      prevSrc.onended = null;
      const ctx = this.ctx;
      if (ctx && prevGain && fadeSec > 0) {
        const now = ctx.currentTime;
        prevGain.gain.cancelScheduledValues(now);
        prevGain.gain.setValueAtTime(Math.max(0.0001, prevGain.gain.value), now);
        prevGain.gain.linearRampToValueAtTime(0.0001, now + fadeSec);
        prevSrc.stop(now + fadeSec + 0.01);
      } else {
        prevSrc.stop();
      }
    } catch (_) {}
  }

  clearVoiceQueue(stopActive = true) {
    this._voiceQueue = [];
    this._voicePlaySeq += 1;
    this._voiceDraining = false;
    if (stopActive) {
      this._stopActiveVoice(0.045);
    }
  }

  async _loadRoleVoiceBuffer(key, url) {
    if (this.voiceBuffers.has(key)) {
      const cached = this.voiceBuffers.get(key);
      // Refresh LRU position
      this.voiceBuffers.delete(key);
      this.voiceBuffers.set(key, cached);
      return cached;
    }
    if (this._voiceFailed.has(key)) return null;
    if (this._voicePending.has(key)) return this._voicePending.get(key);

    const ctx = this._ensureCtx();
    if (!ctx) return null;

    const task = (async () => {
      try {
        const resp = await fetch(url);
        if (!resp.ok) {
          this._voiceFailed.add(key);
          return null;
        }
        const arr = await resp.arrayBuffer();
        const buf = await ctx.decodeAudioData(arr);
        if (this.voiceBuffers.size >= this._voiceMaxCache) {
          const oldestKey = this.voiceBuffers.keys().next().value;
          if (oldestKey !== undefined) this.voiceBuffers.delete(oldestKey);
        }
        this.voiceBuffers.set(key, buf);
        return buf;
      } catch (_) {
        this._voiceFailed.add(key);
        return null;
      } finally {
        this._voicePending.delete(key);
      }
    })();

    this._voicePending.set(key, task);
    return task;
  }

  async playRoleVoice(roleId, kind = "skill") {
    if (!roleId || !["skill", "death", "win"].includes(kind)) return false;
    if (this._suspended || this._effectiveVoiceGain() <= 0.001) return false;
    const ctx = this._ensureCtx();
    if (!ctx) return false;

    const key = `${roleId}_${kind}`;
    const url = `/static/assets/voice/${roleId}_${kind}.ogg`;

    // Preload immediately so queued items play with zero fetch gap
    const loadPromise = this._loadRoleVoiceBuffer(key, url);

    // Avoid duplicate back-to-back enqueue of the exact same clip
    const lastQueued = this._voiceQueue.length > 0 ? this._voiceQueue[this._voiceQueue.length - 1] : null;
    if (lastQueued && lastQueued.key === key) {
      return true;
    }
    if (!lastQueued && this._activeVoiceSource && this._activeVoiceKey === key) {
      return true;
    }

    const item = { key, kind, loadPromise };
    if (kind === "win") {
      // Let any currently playing clip finish naturally, drop stale queued skills, and play win next
      this._voiceQueue = this._voiceQueue.filter((q) => q.kind === "death").slice(-1);
      this._voiceQueue.push(item);
    } else {
      if (this._voiceQueue.length >= this._voiceMaxQueue) {
        const dropIdx = this._voiceQueue.findIndex((q) => q.kind === "skill");
        if (dropIdx >= 0) {
          this._voiceQueue.splice(dropIdx, 1);
        } else {
          this._voiceQueue.shift();
        }
      }
      this._voiceQueue.push(item);
    }

    if (!this._voiceDraining) {
      this._drainVoiceQueue();
    }
    return true;
  }

  async _drainVoiceQueue() {
    if (this._voiceDraining) return;
    this._voiceDraining = true;
    const seq = this._voicePlaySeq;
    try {
      while (this._voiceQueue.length > 0) {
        if (seq !== this._voicePlaySeq || this._suspended || this._effectiveVoiceGain() <= 0.001) {
          break;
        }
        const item = this._voiceQueue.shift();
        const buf = await item.loadPromise;
        if (!buf || seq !== this._voicePlaySeq || this._suspended || this._effectiveVoiceGain() <= 0.001) {
          continue;
        }
        const ctx = this._ensureCtx();
        if (!ctx) break;
        await this._playVoiceBufferOnce(ctx, item.key, buf, seq);
        if (this._voiceQueue.length > 0 && seq === this._voicePlaySeq && !this._suspended) {
          await new Promise((resolve) => {
            this._voiceGapTimer = setTimeout(() => {
              this._voiceGapTimer = null;
              resolve();
            }, 90);
          });
        }
      }
    } finally {
      if (seq === this._voicePlaySeq) {
        this._voiceDraining = false;
      }
    }
  }

  _playVoiceBufferOnce(ctx, key, buf, seq) {
    return new Promise((resolve) => {
      if (seq !== this._voicePlaySeq || this._suspended || this._effectiveVoiceGain() <= 0.001) {
        resolve(false);
        return;
      }
      try {
        if (ctx.state === "suspended") {
          ctx.resume().catch(() => {});
        }
        if (!this.voiceGain) {
          this.voiceGain = ctx.createGain();
          this.voiceGain.gain.value = this._effectiveVoiceGain();
          this.voiceGain.connect(ctx.destination);
        } else {
          this._syncVoiceGainNow();
        }

        const src = ctx.createBufferSource();
        src.buffer = buf;
        const clipGain = ctx.createGain();
        const now = ctx.currentTime;
        clipGain.gain.setValueAtTime(0.001, now);
        clipGain.gain.linearRampToValueAtTime(1.0, now + 0.012);
        src.connect(clipGain);
        clipGain.connect(this.voiceGain);

        this._activeVoiceSource = src;
        this._activeVoiceClipGain = clipGain;
        this._activeVoiceKey = key;

        let settled = false;
        const finish = () => {
          if (settled) return;
          settled = true;
          if (this._activeVoiceSource === src) {
            this._activeVoiceSource = null;
            this._activeVoiceClipGain = null;
            this._activeVoiceKey = null;
          }
          resolve(true);
        };
        src.onended = finish;
        // Fallback safety timeout in case onended never fires on suspended audio context
        const guardMs = Math.max(400, Math.ceil((buf.duration || 3.0) * 1000) + 350);
        setTimeout(finish, guardMs);
        src.start(now);
      } catch (_) {
        resolve(false);
      }
    });
  }

  async _preloadAll() {
    const ctx = this.ctx;
    if (!ctx) return;
    await Promise.all(
      Object.entries(SFX_FILES).map(async ([key, url]) => {
        try {
          const resp = await fetch(url);
          if (!resp.ok) return;
          const arr = await resp.arrayBuffer();
          const buf = await ctx.decodeAudioData(arr);
          this.buffers.set(key, buf);
        } catch (_) {
          // Synth fallback handles missing/failed audio seamlessly
        }
      })
    );
  }

  _playBuffer(key, gainVal = 0.55) {
    const sfxMult = this._effectiveSfxGain();
    if (sfxMult <= 0.001) return false;
    const ctx = this._ensureCtx();
    if (!ctx) return false;
    const buf = this.buffers.get(key);
    if (!buf) return false;
    const src = ctx.createBufferSource();
    src.buffer = buf;
    const gain = ctx.createGain();
    gain.gain.value = gainVal * sfxMult;
    src.connect(gain);
    gain.connect(ctx.destination);
    src.start(ctx.currentTime);
    return true;
  }

  suspend() {
    this._suspended = true;
    this._stopActiveVoice(0.02);
    if (this._bgmFadeRaf) {
      cancelAnimationFrame(this._bgmFadeRaf);
      this._bgmFadeRaf = null;
    }
    if (this._bgmAudio && !this._bgmAudio.paused) {
      this._bgmAudio.pause();
    }
    if (this.ctx && this.ctx.state === "running") {
      this.ctx.suspend().catch(() => {});
    }
  }

  resume() {
    this._suspended = false;
    if (this.ctx && this.ctx.state === "suspended") {
      this.ctx.resume().then(() => this._syncBgmState()).catch(() => {});
    } else {
      this._syncBgmState();
    }
  }

  _tone(freq, endFreq, duration, type = "sine", gainVal = 0.14) {
    const sfxMult = this._effectiveSfxGain();
    if (sfxMult <= 0.001) return;
    const ctx = this._ensureCtx();
    if (!ctx) return;
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, now);
    if (endFreq !== freq) {
      osc.frequency.exponentialRampToValueAtTime(Math.max(20, endFreq), now + duration);
    }
    gain.gain.setValueAtTime(Math.max(0.001, gainVal * sfxMult), now);
    gain.gain.exponentialRampToValueAtTime(0.001, now + duration);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + duration);
  }

  playEvent(evtType) {
    if (this._effectiveSfxGain() <= 0.001) return;
    const mapped = EVENT_SFX_MAP[evtType];
    if (mapped && this._playBuffer(mapped, evtType === "damage" ? 0.35 : 0.55)) {
      return;
    }

    switch (evtType) {
      case "turn_started":
        this._tone(420, 560, 0.11, "triangle", 0.08);
        break;
      case "card_drawn":
        this._tone(480, 740, 0.09, "sine", 0.09);
        break;
      case "card_strike":
      case "skill_killer":
        this._tone(260, 90, 0.18, "sawtooth", 0.14);
        break;
      case "card_slash":
        this._tone(520, 110, 0.25, "sawtooth", 0.18);
        break;
      case "card_dodge":
        this._tone(660, 980, 0.16, "sine", 0.12);
        break;
      case "card_peach":
      case "skill_guard":
        this._tone(523, 659, 0.22, "sine", 0.12);
        setTimeout(() => this._tone(659, 784, 0.22, "sine", 0.1), 80);
        break;
      case "skill_loyalist":
        this._tone(160, 48, 0.45, "sawtooth", 0.22);
        break;
      case "role_revealed":
      case "lord_triggered":
        this._tone(330, 660, 0.28, "triangle", 0.14);
        break;
      case "skill_demon":
      case "duel_resolved":
        this._tone(220, 440, 0.22, "square", 0.11);
        break;
      case "game_over":
        this._tone(440, 554, 0.2, "triangle", 0.14);
        setTimeout(() => this._tone(554, 659, 0.2, "triangle", 0.14), 140);
        setTimeout(() => this._tone(659, 880, 0.35, "triangle", 0.16), 280);
        break;
      default:
        break;
    }
  }
}

export class VoiceChat {
  constructor(sendBinaryFn, sendJsonFn, onStatusChange, onRemoteSpeak) {
    this.sendBinary = sendBinaryFn;
    this.sendJson = sendJsonFn;
    this.onStatusChange = onStatusChange;
    this.onRemoteSpeak = onRemoteSpeak;

    this.ctx = null;
    this.stream = null;
    this.source = null;
    this.processor = null;
    this.transmitting = false;
    this._wantTransmit = false;
    this._pipelinePromise = null;
    this.loopback = false;
    this.speakerNextTime = new Map();
    this.keyBound = false;
    this.canSpeakFn = () => true;
  }

  bindPushToTalk(canSpeakFn) {
    this.canSpeakFn = canSpeakFn;
  }

  suspend() {
    if (this.transmitting) {
      this.stopTalking();
    }
    if (this.ctx && this.ctx.state === "running") {
      this.ctx.suspend().catch(() => {});
    }
  }

  resume() {
    if (this.ctx && this.ctx.state === "suspended") {
      this.ctx.resume().catch(() => {});
    }
  }

  async _ensureAudioPipeline() {
    if (this._pipelinePromise) {
      return this._pipelinePromise;
    }
    this._pipelinePromise = (async () => {
      if (!this.ctx) {
        const AC = window.AudioContext || window.webkitAudioContext;
        this.ctx = new AC();
      }
      if (this.ctx.state === "suspended") {
        await this.ctx.resume();
      }
      if (!this.stream) {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
          throw new Error("没拿到麦克风权限，检查下系统或应用设置再试麦吧。");
        }
        this.stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true,
          },
        });
        this.source = this.ctx.createMediaStreamSource(this.stream);
        this.processor = this.ctx.createScriptProcessor(4096, 1, 1);
        const silentGain = this.ctx.createGain();
        silentGain.gain.value = 0;

        this.processor.onaudioprocess = (ev) => {
          if (!this.transmitting) return;
          const input = ev.inputBuffer.getChannelData(0);
          const pcm = this._downsampleToInt16(input, this.ctx.sampleRate, TARGET_SAMPLE_RATE);
          if (this.loopback) {
            this._playPcm(0, pcm.buffer);
          } else {
            const frame = new Uint8Array(1 + pcm.byteLength);
            frame[0] = VOICE_MAGIC;
            frame.set(new Uint8Array(pcm.buffer), 1);
            this.sendBinary(frame);
          }
        };

        this.source.connect(this.processor);
        this.processor.connect(silentGain);
        silentGain.connect(this.ctx.destination);
      }
    })();
    try {
      await this._pipelinePromise;
    } finally {
      this._pipelinePromise = null;
    }
  }

  _downsampleToInt16(floatData, inRate, outRate) {
    const ratio = inRate / outRate;
    const outLen = Math.max(1, Math.floor(floatData.length / ratio));
    const out = new Int16Array(outLen);
    for (let i = 0; i < outLen; i++) {
      const idx = Math.min(floatData.length - 1, Math.floor(i * ratio));
      const s = Math.max(-1, Math.min(1, floatData[idx]));
      out[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
    }
    return out;
  }

  async startTalking(loopback = false) {
    this._wantTransmit = true;
    if (this.transmitting) return;
    this.loopback = loopback;
    try {
      await this._ensureAudioPipeline();
      if (!this._wantTransmit) return;
      this.transmitting = true;
      this.onStatusChange(true, null);
    } catch (err) {
      this._wantTransmit = false;
      this.transmitting = false;
      this.onStatusChange(false, err.message || "无法开启麦克风");
    }
  }

  stopTalking() {
    this._wantTransmit = false;
    const wasTransmitting = this.transmitting;
    const wasLoopback = this.loopback;
    this.transmitting = false;
    this.loopback = false;
    if (wasTransmitting) {
      this.onStatusChange(false, null);
      if (!wasLoopback && this.sendJson) {
        this.sendJson({ type: "voice_stop" });
      }
    }
  }

  handleIncomingFrame(arrayBuffer) {
    const view = new Uint8Array(arrayBuffer);
    if (view.length < 4 || view[0] !== VOICE_MAGIC) return;
    const slotIndex = view[1];
    const pcmBytes = arrayBuffer.slice(2);
    this._playPcm(slotIndex, pcmBytes);
    if (this.onRemoteSpeak) this.onRemoteSpeak(slotIndex);
  }

  _playPcm(slotIndex, pcmArrayBuffer) {
    if (!this.ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      this.ctx = new AC();
    }
    if (this.ctx.state === "suspended") {
      this.ctx.resume().catch(() => {});
    }
    const int16 = new Int16Array(pcmArrayBuffer);
    if (int16.length === 0) return;

    const buffer = this.ctx.createBuffer(1, int16.length, TARGET_SAMPLE_RATE);
    const ch = buffer.getChannelData(0);
    for (let i = 0; i < int16.length; i++) {
      ch[i] = int16[i] / 32768.0;
    }

    const src = this.ctx.createBufferSource();
    src.buffer = buffer;
    src.connect(this.ctx.destination);

    const now = this.ctx.currentTime;
    let nextStart = this.speakerNextTime.get(slotIndex) || now;
    if (nextStart < now || nextStart - now > 0.35) {
      nextStart = now + 0.03;
    }
    src.start(nextStart);
    this.speakerNextTime.set(slotIndex, nextStart + buffer.duration);
  }
}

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
  damage: "damage",
  role_revealed: "reveal",
  lord_triggered: "reveal",
  skill_demon: "duel",
  duel_resolved: "duel",
  game_over: "win",
};

export class SoundEngine {
  constructor() {
    this.ctx = null;
    this.muted = false;
    this.masterVolume = 1.0;
    this.bgmVolume = 0.45;
    this.sfxVolume = 0.85;
    this.bgmEnabled = true;
    this.sfxEnabled = true;
    this.buffers = new Map();
    this._loading = false;
    this._bgmTimer = null;
    this._bgmStep = 0;
    this._unlocked = false;
  }

  applySettings(cfg) {
    if (!cfg) return;
    this.muted = Boolean(cfg.muted);
    this.bgmEnabled = cfg.bgm_enabled !== undefined ? Boolean(cfg.bgm_enabled) : true;
    this.sfxEnabled = cfg.sfx_enabled !== undefined ? Boolean(cfg.sfx_enabled) : true;
    this.masterVolume = Math.max(0, Math.min(1, Number(cfg.master_volume ?? 100) / 100));
    this.bgmVolume = Math.max(0, Math.min(1, Number(cfg.bgm_volume ?? 45) / 100));
    this.sfxVolume = Math.max(0, Math.min(1, Number(cfg.sfx_volume ?? 85) / 100));
    this._syncBgmState();
  }

  unlockFromGesture() {
    this._unlocked = true;
    this._ensureCtx();
    this._syncBgmState();
  }

  _effectiveSfxGain() {
    if (this.muted || !this.sfxEnabled) return 0;
    return this.masterVolume * this.sfxVolume;
  }

  _effectiveBgmGain() {
    if (this.muted || !this.bgmEnabled) return 0;
    return this.masterVolume * this.bgmVolume * 0.12;
  }

  _syncBgmState() {
    const shouldPlay = this._unlocked && this._effectiveBgmGain() > 0.002;
    if (shouldPlay && !this._bgmTimer) {
      const notes = [523.25, 659.25, 783.99, 659.25, 587.33, 698.46, 880.0, 783.99];
      this._bgmTimer = setInterval(() => {
        if (!this.ctx || this.ctx.state !== "running") return;
        const g = this._effectiveBgmGain();
        if (g <= 0.002) return;
        const f = notes[this._bgmStep % notes.length];
        this._bgmStep++;
        const now = this.ctx.currentTime;
        const osc = this.ctx.createOscillator();
        const gain = this.ctx.createGain();
        osc.type = "triangle";
        osc.frequency.setValueAtTime(f, now);
        gain.gain.setValueAtTime(0.001, now);
        gain.gain.linearRampToValueAtTime(g * 0.55, now + 0.03);
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.36);
        osc.connect(gain);
        gain.connect(this.ctx.destination);
        osc.start(now);
        osc.stop(now + 0.38);
      }, 460);
    } else if (!shouldPlay && this._bgmTimer) {
      clearInterval(this._bgmTimer);
      this._bgmTimer = null;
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

  _ensureCtx() {
    if (!this.ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) this.ctx = new AC();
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
    if (this._bgmTimer) {
      clearInterval(this._bgmTimer);
      this._bgmTimer = null;
    }
    if (this.ctx && this.ctx.state === "running") {
      this.ctx.suspend().catch(() => {});
    }
  }

  resume() {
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
    if (this.transmitting) return;
    this.loopback = loopback;
    try {
      await this._ensureAudioPipeline();
      this.transmitting = true;
      this.onStatusChange(true, null);
    } catch (err) {
      this.transmitting = false;
      this.onStatusChange(false, err.message || "无法开启麦克风");
    }
  }

  stopTalking() {
    if (!this.transmitting) return;
    this.transmitting = false;
    const wasLoopback = this.loopback;
    this.loopback = false;
    this.onStatusChange(false, null);
    if (!wasLoopback && this.sendJson) {
      this.sendJson({ type: "voice_stop" });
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

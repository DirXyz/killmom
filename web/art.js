// Procedural SVG role emblems, card illustrations, CSGO feed icons, and Sprite+Canvas 60fps VFX engine

export const ROLE_META = {
  mom: {
    name: "妈妈",
    faction: "mom",
    factionName: "妈妈阵营",
    color: "#34d399",
    bg: "linear-gradient(145deg, #064e3b, #022c22)",
    skillName: "核心守护",
    desc: "无主动技能，无濒死状态。只要妈妈倒下且杀手阵营仍有活人，杀手阵营立刻获胜！",
  },
  guard: {
    name: "守卫",
    faction: "mom",
    factionName: "妈妈阵营",
    color: "#38bdf8",
    bg: "linear-gradient(145deg, #0c4a6e, #082f49)",
    skillName: "生命转移",
    desc: "暴露身份并将 1~全部 生命转给任意存活玩家（可超初始上限，全转则自己濒死）。",
  },
  loyalist: {
    name: "忠臣",
    faction: "mom",
    factionName: "妈妈阵营",
    color: "#fbbf24",
    bg: "linear-gradient(145deg, #78350f, #451a03)",
    skillName: "忠烈自爆",
    desc: "暴露身份并自杀濒死，对圆桌左右相邻存活玩家造成巨额不可闪避伤害。",
  },
  killer: {
    name: "杀手",
    faction: "killer",
    factionName: "杀手阵营",
    color: "#f87171",
    bg: "linear-gradient(145deg, #7f1d1d, #450a0a)",
    skillName: "自爆暗杀",
    desc: "整局限1次，暴露身份对任意存活玩家打出1点伤害。",
  },
  lord: {
    name: "领主",
    faction: "killer",
    factionName: "杀手阵营",
    color: "#fb7185",
    bg: "linear-gradient(145deg, #881337, #4c0519)",
    skillName: "临终敕令",
    desc: "死亡或濒死时可公布一名未暴露玩家的真实身份。",
  },
  demon: {
    name: "恶魔之子",
    faction: "demon",
    factionName: "恶魔阵营",
    color: "#c084fc",
    bg: "linear-gradient(145deg, #581c87, #2e1065)",
    skillName: "生死单挑",
    desc: "暴露身份随时发起剪刀石头布单挑（平局重猜），败者直接出局且无法自救。",
  },
};

export const CARD_META = {
  strike: {
    name: "杀",
    badge: "攻击",
    color: "#ef4444",
    accent: "#fca5a5",
    desc: "对任意存活玩家造成1点伤害，目标可用【闪】抵消。",
  },
  dodge: {
    name: "闪",
    badge: "防御",
    color: "#38bdf8",
    accent: "#bae6fd",
    desc: "受到【杀】或可闪避技能攻击时打出，规避伤害。",
  },
  slash: {
    name: "斩",
    badge: "强袭",
    color: "#f59e0b",
    accent: "#fde68a",
    desc: "对任意存活玩家造成1点伤害，不可被【闪】躲避。",
  },
  peach: {
    name: "桃",
    badge: "回复",
    color: "#f472b6",
    accent: "#fbcfe8",
    desc: "回1点血 / 复活濒死玩家 / 濒死瞬间自救。",
  },
};

export function getRoleSvg(roleId) {
  switch (roleId) {
    case "mom":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <defs><radialGradient id="gMom" cx="50%" cy="40%" r="55%"><stop offset="0%" stop-color="#6ee7b7"/><stop offset="100%" stop-color="#047857"/></radialGradient></defs>
        <circle cx="40" cy="40" r="34" fill="url(#gMom)" opacity="0.22"/>
        <path d="M40 14 L46 25 L58 23 L52 34 C52 50 40 60 40 60 C40 60 28 50 28 34 L22 23 L34 25 Z" fill="none" stroke="#6ee7b7" stroke-width="2.6" stroke-linejoin="round"/>
        <path d="M40 31 C36 26 28 29 30 37 C32 43 40 49 40 49 C40 49 48 43 50 37 C52 29 44 26 40 31 Z" fill="#34d399"/>
        <circle cx="40" cy="64" r="3" fill="#a7f3d0"/>
      </svg>`;
    case "guard":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <circle cx="40" cy="40" r="34" fill="#0284c7" opacity="0.2"/>
        <path d="M40 12 L62 21 V40 C62 55 51 64 40 69 C29 64 18 55 18 40 V21 Z" fill="#0c4a6e" stroke="#38bdf8" stroke-width="2.8"/>
        <path d="M40 22 V56 M28 37 H52" stroke="#bae6fd" stroke-width="4" stroke-linecap="round"/>
      </svg>`;
    case "loyalist":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <circle cx="40" cy="40" r="34" fill="#d97706" opacity="0.22"/>
        <polygon points="40,10 47,28 66,24 53,40 66,56 47,52 40,70 33,52 14,56 27,40 14,24 33,28" fill="#f59e0b" opacity="0.88" stroke="#fef3c7" stroke-width="1.8"/>
        <circle cx="40" cy="40" r="9" fill="#fef3c7"/>
      </svg>`;
    case "killer":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <circle cx="40" cy="40" r="34" fill="#dc2626" opacity="0.22"/>
        <path d="M58 16 L32 48 L24 40 Z" fill="#f87171" stroke="#fecaca" stroke-width="2" stroke-linejoin="round"/>
        <path d="M21 57 L31 47 M22 44 L36 58" stroke="#fca5a5" stroke-width="3.2" stroke-linecap="round"/>
        <circle cx="52" cy="54" r="10" fill="none" stroke="#ef4444" stroke-width="2" stroke-dasharray="4 3"/>
      </svg>`;
    case "lord":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <circle cx="40" cy="40" r="34" fill="#be123c" opacity="0.24"/>
        <path d="M16 54 L22 25 L34 38 L40 18 L46 38 L58 25 L64 54 Z" fill="#fb7185" stroke="#ffe4e6" stroke-width="2.2" stroke-linejoin="round"/>
        <rect x="18" y="56" width="44" height="7" rx="3" fill="#fda4af"/>
        <circle cx="40" cy="39" r="4" fill="#881337"/>
      </svg>`;
    case "demon":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <circle cx="40" cy="40" r="34" fill="#9333ea" opacity="0.26"/>
        <path d="M22 20 C18 32 24 42 29 44 C26 54 32 64 40 66 C48 64 54 54 51 44 C56 42 62 32 58 20 C52 28 47 30 40 30 C33 30 28 28 22 20 Z" fill="#581c87" stroke="#d8b4fe" stroke-width="2.4"/>
        <polygon points="31,42 37,45 33,49" fill="#f0abfc"/>
        <polygon points="49,42 43,45 47,49" fill="#f0abfc"/>
      </svg>`;
    default:
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <circle cx="40" cy="40" r="30" fill="#1e293b" stroke="#64748b" stroke-width="2.5" stroke-dasharray="5 4"/>
        <text x="40" y="50" text-anchor="middle" fill="#94a3b8" font-size="30" font-weight="bold">?</text>
      </svg>`;
  }
}

export function getCardSvg(cardType) {
  switch (cardType) {
    case "strike":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M48 12 L24 42 L18 36 Z" fill="#ef4444" stroke="#fecaca" stroke-width="2"/>
        <path d="M14 50 L23 41 M16 39 L27 50" stroke="#fca5a5" stroke-width="3" stroke-linecap="round"/>
      </svg>`;
    case "dodge":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M32 10 L50 18 V34 C50 45 41 52 32 56 C23 52 14 45 14 34 V18 Z" fill="#0369a1" stroke="#7dd3fc" stroke-width="2.4"/>
        <path d="M24 30 C29 24 37 24 41 32 C37 39 28 40 23 36" fill="none" stroke="#e0f2fe" stroke-width="2.6" stroke-linecap="round"/>
      </svg>`;
    case "slash":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M14 50 L50 14" stroke="#fbbf24" stroke-width="4.5" stroke-linecap="round"/>
        <path d="M22 14 C38 14 49 25 50 42 C41 31 33 23 22 14 Z" fill="#f59e0b" stroke="#fef3c7" stroke-width="1.8"/>
        <path d="M12 34 L28 22 L24 36 L38 28" fill="none" stroke="#fde68a" stroke-width="2" stroke-linecap="round"/>
      </svg>`;
    case "peach":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M32 18 C22 14 14 23 16 34 C18 44 32 52 32 52 C32 52 46 44 48 34 C50 23 42 14 32 18 Z" fill="#ec4899" stroke="#fbcfe8" stroke-width="2"/>
        <path d="M32 18 C34 11 42 9 46 13 C42 17 36 18 32 18 Z" fill="#34d399"/>
      </svg>`;
    default:
      return "";
  }
}

export function getFeedIconSvg(iconName) {
  switch (iconName) {
    case "strike":
      return getCardSvg("strike");
    case "dodge":
      return getCardSvg("dodge");
    case "slash":
      return getCardSvg("slash");
    case "peach":
      return getCardSvg("peach");
    case "guard":
      return getRoleSvg("guard");
    case "loyalist":
      return getRoleSvg("loyalist");
    case "killer":
      return getRoleSvg("killer");
    case "lord":
      return getRoleSvg("lord");
    case "demon":
      return getRoleSvg("demon");
    case "draw":
      return `<svg viewBox="0 0 40 40" class="feed-svg">
        <rect x="9" y="8" width="16" height="22" rx="3" fill="#1e3a8a" stroke="#93c5fd" stroke-width="2"/>
        <rect x="15" y="11" width="16" height="22" rx="3" fill="#2563eb" stroke="#e0f2fe" stroke-width="2"/>
      </svg>`;
    case "dying":
      return `<svg viewBox="0 0 40 40" class="feed-svg">
        <circle cx="20" cy="20" r="14" fill="#7c2d12" stroke="#fb923c" stroke-width="2.2"/>
        <path d="M20 11 V22 M20 26 V29" stroke="#fed7aa" stroke-width="3" stroke-linecap="round"/>
      </svg>`;
    case "dead":
      return `<svg viewBox="0 0 40 40" class="feed-svg">
        <circle cx="20" cy="18" r="11" fill="#450a0a" stroke="#f87171" stroke-width="2.2"/>
        <path d="M13 31 L27 17 M27 31 L13 17" stroke="#fca5a5" stroke-width="2.6" stroke-linecap="round"/>
      </svg>`;
    default:
      return `<svg viewBox="0 0 40 40" class="feed-svg">
        <polygon points="20,5 24,15 35,16 27,23 29,34 20,28 11,34 13,23 5,16 16,15" fill="#eab308" stroke="#fef3c7" stroke-width="1.5"/>
      </svg>`;
  }
}

const SPRITE_URLS = {
  slash: "/static/assets/vfx/slash.png",
  spark: "/static/assets/vfx/spark.png",
  star: "/static/assets/vfx/star.png",
  ring: "/static/assets/vfx/ring.png",
  glow: "/static/assets/vfx/glow.png",
};

export class VFXCanvas {
  constructor(canvasEl, getSeatPosFn) {
    this.canvas = canvasEl;
    this.ctx = canvasEl.getContext("2d");
    this.getSeatPos = getSeatPosFn;
    this.effects = [];
    this.particles = [];
    this.sprites = {};
    this._tintedCache = new Map();
    this.raf = null;

    this._loadSprites();
    this._resize = this._resize.bind(this);
    this._loop = this._loop.bind(this);
    window.addEventListener("resize", this._resize);
    this._resize();
  }

  _loadSprites() {
    for (const [k, url] of Object.entries(SPRITE_URLS)) {
      const img = new Image();
      img.src = url;
      img.onload = () => {
        this.sprites[k] = img;
      };
    }
  }

  _getTintedSprite(name, color) {
    const img = this.sprites[name];
    if (!img) return null;
    const key = `${name}_${color}`;
    if (this._tintedCache.has(key)) return this._tintedCache.get(key);
    const off = document.createElement("canvas");
    off.width = 96;
    off.height = 96;
    const octx = off.getContext("2d");
    octx.drawImage(img, 0, 0, 96, 96);
    octx.globalCompositeOperation = "source-in";
    octx.fillStyle = color;
    octx.fillRect(0, 0, 96, 96);
    this._tintedCache.set(key, off);
    return off;
  }

  _spawnBurst(at, color, spriteName, count = 14, speed = 130, size = 34, duration = 620) {
    const now = performance.now();
    for (let i = 0; i < count; i++) {
      const angle = (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.45;
      const spd = speed * (0.45 + Math.random() * 0.8);
      this.particles.push({
        x: at.x,
        y: at.y,
        vx: Math.cos(angle) * spd,
        vy: Math.sin(angle) * spd,
        size: size * (0.65 + Math.random() * 0.65),
        rot: Math.random() * Math.PI * 2,
        vrot: (Math.random() - 0.5) * 5,
        color,
        spriteName,
        start: now,
        duration: duration * (0.75 + Math.random() * 0.45),
      });
    }
  }

  _resize() {
    if (!this.canvas || !this.canvas.parentElement) return;
    const rect = this.canvas.parentElement.getBoundingClientRect();
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    this.canvas.width = Math.max(1, Math.floor(rect.width * dpr));
    this.canvas.height = Math.max(1, Math.floor(rect.height * dpr));
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.width = rect.width;
    this.height = rect.height;
  }

  triggerEvent(evt) {
    const now = performance.now();
    const pos = (s) => this.getSeatPos(s) || { x: this.width / 2, y: this.height / 2 };

    if (evt.type === "card_strike" || evt.type === "skill_killer") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      const color = evt.type === "skill_killer" ? "#fb7185" : "#ff3b3b";
      this.effects.push({ kind: "projectile", from, to, color, start: now, duration: 760 });
      setTimeout(() => this._spawnBurst(to, color, "spark", 18, 165, 50, 760), 540);
    } else if (evt.type === "card_slash") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      this.effects.push({ kind: "slash", from, to, color: "#ffb703", start: now, duration: 880 });
      setTimeout(() => {
        this._spawnBurst(to, "#ffb703", "slash", 14, 185, 58, 820);
        this._spawnBurst(to, "#fef08a", "spark", 16, 210, 44, 740);
      }, 420);
    } else if (evt.type === "card_dodge") {
      const at = pos(evt.seat);
      this.effects.push({ kind: "ring", at, color: "#00d2ff", start: now, duration: 880 });
      this._spawnBurst(at, "#7dd3fc", "ring", 9, 85, 50, 780);
    } else if (evt.type === "card_peach") {
      const at = pos(evt.target_seat);
      this.effects.push({ kind: "heal", at, color: "#ff4da6", start: now, duration: 1020 });
      this._spawnBurst(at, "#f9a8d4", "star", 16, 115, 44, 920);
    } else if (evt.type === "skill_guard") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      this.effects.push({ kind: "beam", from, to, color: "#34d399", start: now, duration: 960 });
      this._spawnBurst(to, "#6ee7b7", "glow", 14, 100, 52, 880);
    } else if (evt.type === "skill_loyalist") {
      const origin = pos(evt.source_seat);
      this.effects.push({ kind: "shockwave", at: origin, color: "#f59e0b", start: now, duration: 1120 });
      this._spawnBurst(origin, "#fbbf24", "spark", 26, 240, 56, 960);
      for (const t of evt.targets || []) {
        const tp = pos(t);
        this.effects.push({ kind: "slash", from: origin, to: tp, color: "#fbbf24", start: now + 120, duration: 820 });
        setTimeout(() => this._spawnBurst(tp, "#f59e0b", "slash", 14, 185, 52, 780), 500);
      }
    } else if (evt.type === "skill_demon" || evt.type === "duel_resolved") {
      const center = { x: this.width / 2, y: this.height / 2 };
      this.effects.push({ kind: "shockwave", at: center, color: "#c084fc", start: now, duration: 960 });
      this._spawnBurst(center, "#d8b4fe", "star", 20, 195, 52, 880);
    } else if (evt.type === "role_revealed" || evt.type === "lord_triggered") {
      const at = pos(evt.seat);
      this.effects.push({ kind: "ring", at, color: "#fbbf24", start: now, duration: 920 });
      this._spawnBurst(at, "#fde047", "star", 15, 130, 44, 820);
    } else if (evt.type === "player_dead") {
      const at = pos(evt.seat);
      this.effects.push({
        kind: "slash",
        from: { x: at.x - 105, y: at.y - 80 },
        to: { x: at.x + 105, y: at.y + 80 },
        color: "#ff2e4c",
        start: now,
        duration: 980,
      });
      this._spawnBurst(at, "#ff2e4c", "slash", 16, 175, 56, 950);
      this._spawnBurst(at, "#fecaca", "spark", 18, 210, 42, 900);
    }

    if ((this.effects.length > 0 || this.particles.length > 0) && !this.raf) {
      this._resize();
      this.raf = requestAnimationFrame(this._loop);
    }
  }

  _loop(now) {
    const ctx = this.ctx;
    ctx.clearRect(0, 0, this.width, this.height);

    const aliveFx = [];
    for (const fx of this.effects) {
      if (now < fx.start) {
        aliveFx.push(fx);
        continue;
      }
      const t = Math.min(1, (now - fx.start) / fx.duration);
      this._drawFx(ctx, fx, t);
      if (t < 1) aliveFx.push(fx);
    }
    this.effects = aliveFx;

    const aliveParticles = [];
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    for (const p of this.particles) {
      const t = Math.min(1, (now - p.start) / p.duration);
      const dt = (now - p.start) / 1000;
      const x = p.x + p.vx * dt * (1 - t * 0.35);
      const y = p.y + p.vy * dt * (1 - t * 0.35);
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(p.rot + p.vrot * dt);
      ctx.globalAlpha = Math.max(0, 1 - t);
      const sprite = this._getTintedSprite(p.spriteName, p.color);
      const sz = p.size * (1 - t * 0.3);
      if (sprite) {
        ctx.drawImage(sprite, -sz / 2, -sz / 2, sz, sz);
      } else {
        ctx.fillStyle = p.color;
        ctx.beginPath();
        ctx.arc(0, 0, sz * 0.18, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
      if (t < 1) aliveParticles.push(p);
    }
    ctx.restore();
    this.particles = aliveParticles;

    if (this.effects.length > 0 || this.particles.length > 0) {
      this.raf = requestAnimationFrame(this._loop);
    } else {
      this.raf = null;
    }
  }

  _drawFx(ctx, fx, t) {
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    if (fx.kind === "projectile") {
      const x = fx.from.x + (fx.to.x - fx.from.x) * t;
      const y = fx.from.y + (fx.to.y - fx.from.y) * t - Math.sin(t * Math.PI) * 44;
      ctx.strokeStyle = fx.color;
      ctx.lineWidth = 4.5;
      ctx.globalAlpha = 1 - t * 0.35;
      ctx.beginPath();
      ctx.moveTo(fx.from.x, fx.from.y);
      ctx.lineTo(x, y);
      ctx.stroke();

      const glow = this._getTintedSprite("glow", fx.color);
      if (glow) {
        ctx.drawImage(glow, x - 26, y - 26, 52, 52);
      } else {
        ctx.fillStyle = "#fff";
        ctx.beginPath();
        ctx.arc(x, y, 8, 0, Math.PI * 2);
        ctx.fill();
      }
    } else if (fx.kind === "slash") {
      const p = Math.min(1, t * 1.45);
      const x = fx.from.x + (fx.to.x - fx.from.x) * p;
      const y = fx.from.y + (fx.to.y - fx.from.y) * p;
      ctx.strokeStyle = fx.color;
      ctx.shadowColor = fx.color;
      ctx.shadowBlur = 18;
      ctx.lineWidth = 6 * (1 - t * 0.45);
      ctx.globalAlpha = 1 - t;
      ctx.beginPath();
      ctx.moveTo(fx.from.x, fx.from.y);
      ctx.lineTo(x, y);
      ctx.stroke();
      if (t > 0.48) {
        const s = (t - 0.48) / 0.52;
        ctx.lineWidth = 5 * (1 - s * 0.5);
        ctx.beginPath();
        ctx.moveTo(fx.to.x - 38 * s, fx.to.y - 34 * s);
        ctx.lineTo(fx.to.x + 38 * s, fx.to.y + 34 * s);
        ctx.moveTo(fx.to.x + 32 * s, fx.to.y - 32 * s);
        ctx.lineTo(fx.to.x - 32 * s, fx.to.y + 32 * s);
        ctx.stroke();
      }
    } else if (fx.kind === "ring" || fx.kind === "shockwave") {
      const maxR = fx.kind === "shockwave" ? 210 : 72;
      ctx.strokeStyle = fx.color;
      ctx.lineWidth = 5 * (1 - t);
      ctx.globalAlpha = 1 - t;
      ctx.beginPath();
      ctx.arc(fx.at.x, fx.at.y, 14 + maxR * t, 0, Math.PI * 2);
      ctx.stroke();

      const ringSprite = this._getTintedSprite("ring", fx.color);
      if (ringSprite) {
        const sz = 40 + maxR * 1.3 * t;
        ctx.drawImage(ringSprite, fx.at.x - sz / 2, fx.at.y - sz / 2, sz, sz);
      }
    } else if (fx.kind === "heal") {
      ctx.fillStyle = fx.color;
      ctx.globalAlpha = 1 - t;
      const glow = this._getTintedSprite("glow", fx.color);
      if (glow) {
        const sz = 68 + 30 * t;
        ctx.drawImage(glow, fx.at.x - sz / 2, fx.at.y - sz / 2, sz, sz);
      }
      for (let i = 0; i < 6; i++) {
        const angle = (Math.PI * 2 * i) / 6 + t * 2.2;
        const px = fx.at.x + Math.cos(angle) * (28 * t + 10);
        const py = fx.at.y + Math.sin(angle) * 16 - t * 48;
        ctx.beginPath();
        ctx.arc(px, py, 4.5 * (1 - t * 0.5), 0, Math.PI * 2);
        ctx.fill();
      }
    } else if (fx.kind === "beam") {
      ctx.strokeStyle = fx.color;
      ctx.shadowColor = fx.color;
      ctx.shadowBlur = 16;
      ctx.lineWidth = 6 * (1 - t * 0.4);
      ctx.globalAlpha = 1 - t;
      ctx.setLineDash([14, 8]);
      ctx.lineDashOffset = -t * 110;
      ctx.beginPath();
      ctx.moveTo(fx.from.x, fx.from.y);
      ctx.lineTo(fx.to.x, fx.to.y);
      ctx.stroke();
    }
    ctx.restore();
  }
}

// Stylized Cartoon SVG role portraits, toy card art, feed icons, and hard-edged geometric VFX engine

export const ROLE_META = {
  mom: {
    name: "妈妈",
    faction: "mom",
    factionName: "妈妈阵营",
    color: "#15994d",
    accent: "#2ed573",
    skillName: "核心守护",
    desc: "无主动技能，可进入濒死并被【桃】救活。妈妈彻底阵亡且杀手阵营仍有活人，杀手阵营获胜！",
  },
  guard: {
    name: "守卫",
    faction: "mom",
    factionName: "妈妈阵营",
    color: "#0f62bd",
    accent: "#1e90ff",
    skillName: "生命转移",
    desc: "暴露身份并将 1~全部 生命转给任意存活玩家（可超初始上限，全转则自己濒死）。",
  },
  loyalist: {
    name: "忠臣",
    faction: "mom",
    factionName: "妈妈阵营",
    color: "#c78a00",
    accent: "#ffc312",
    skillName: "忠烈自爆",
    desc: "暴露身份并自杀濒死，对圆桌左右相邻存活玩家造成不可闪避伤害。",
  },
  killer: {
    name: "杀手",
    faction: "killer",
    factionName: "杀手阵营",
    color: "#c41d30",
    accent: "#ff4757",
    skillName: "自爆暗杀",
    desc: "整局限1次，暴露身份对任意存活玩家打出1点伤害。",
  },
  lord: {
    name: "领主",
    faction: "killer",
    factionName: "杀手阵营",
    color: "#be185d",
    accent: "#ff6b81",
    skillName: "临终敕令",
    desc: "死亡或濒死时可公布一名未暴露玩家的真实身份。",
  },
  demon: {
    name: "恶魔之子",
    faction: "demon",
    factionName: "恶魔阵营",
    color: "#6423ba",
    accent: "#9c51ff",
    skillName: "生死单挑",
    desc: "暴露身份随时发起剪刀石头布单挑（平局重猜），败者直接出局且无法自救。",
  },
};

export const CARD_META = {
  strike: {
    name: "杀",
    badge: "攻击",
    color: "#d91c2b",
    accent: "#ff4d4f",
    desc: "对任意存活玩家造成1点伤害，目标可用【闪】抵消。",
  },
  dodge: {
    name: "闪",
    badge: "防御",
    color: "#0b75b5",
    accent: "#26b7ff",
    desc: "受到【杀】或可闪避技能攻击时打出，规避伤害。",
  },
  slash: {
    name: "斩",
    badge: "强袭",
    color: "#b87300",
    accent: "#ffb800",
    desc: "对任意存活玩家造成1点伤害，不可被【闪】躲避。",
  },
  peach: {
    name: "桃",
    badge: "回复",
    color: "#bd2670",
    accent: "#ff5ca8",
    desc: "回1点血 / 复活濒死玩家 / 濒死瞬间自救。",
  },
};

const INK = "#1e2540";

export function getRoleSvg(roleId) {
  switch (roleId) {
    case "mom":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#d1fae5"/>
        <circle cx="40" cy="44" r="24" fill="#2ed573" stroke="${INK}" stroke-width="3.4"/>
        <path d="M58 29 C65 42 58 62 40 66 C48 56 54 42 58 29 Z" fill="#15994d" opacity="0.55"/>
        <path d="M23 27 L31 15 L40 24 L49 15 L57 27 Z" fill="#ffc312" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>
        <path d="M40 37 C35 31 25 34 27 43 C29 51 40 58 40 58 C40 58 51 51 53 43 C55 34 45 31 40 37 Z" fill="#ff5ca8" stroke="${INK}" stroke-width="2.8" stroke-linejoin="round"/>
        <ellipse cx="32" cy="36" rx="4.5" ry="2.4" transform="rotate(-25 32 36)" fill="#ffffff" opacity="0.88"/>
      </svg>`;
    case "guard":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#dbeafe"/>
        <path d="M40 12 L64 21 V40 C64 56 52 65 40 70 C28 65 16 56 16 40 V21 Z" fill="#1e90ff" stroke="${INK}" stroke-width="3.5" stroke-linejoin="round"/>
        <path d="M40 16 L60 24 V40 C60 53 50 61 40 65 V16 Z" fill="#0f62bd" opacity="0.48"/>
        <path d="M40 26 V52 M28 39 H52" stroke="#ffffff" stroke-width="7.5" stroke-linecap="round"/>
        <path d="M40 26 V52 M28 39 H52" stroke="${INK}" stroke-width="2.2" stroke-linecap="round" opacity="0.22"/>
        <circle cx="26" cy="24" r="3" fill="#ffffff" opacity="0.85"/>
      </svg>`;
    case "loyalist":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#fef3c7"/>
        <polygon points="40,8 48,25 67,19 57,36 72,49 53,53 56,71 40,61 24,71 27,53 8,49 23,36 13,19 32,25" fill="#ffc312" stroke="${INK}" stroke-width="3.2" stroke-linejoin="round"/>
        <circle cx="40" cy="42" r="14" fill="#ff7f50" stroke="${INK}" stroke-width="3"/>
        <circle cx="35" cy="37" r="4" fill="#ffffff" opacity="0.9"/>
      </svg>`;
    case "killer":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#ffe4e6"/>
        <circle cx="40" cy="42" r="24" fill="#ff4757" stroke="${INK}" stroke-width="3.4"/>
        <path d="M22 39 H58 L54 55 H26 Z" fill="${INK}"/>
        <polygon points="29,44 37,46 31,50" fill="#ffe066"/>
        <polygon points="51,44 43,46 49,50" fill="#ffe066"/>
        <path d="M56 13 L35 33 L41 39 L63 18 Z" fill="#e2e8f0" stroke="${INK}" stroke-width="2.8" stroke-linejoin="round"/>
        <circle cx="29" cy="28" r="3.5" fill="#ffffff" opacity="0.8"/>
      </svg>`;
    case "lord":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#fce7f3"/>
        <path d="M14 55 L19 23 L33 37 L40 15 L47 37 L61 23 L66 55 Z" fill="#ff6b81" stroke="${INK}" stroke-width="3.4" stroke-linejoin="round"/>
        <rect x="16" y="56" width="48" height="10" rx="5" fill="#ffc312" stroke="${INK}" stroke-width="3.2"/>
        <circle cx="40" cy="40" r="5.5" fill="#ffe066" stroke="${INK}" stroke-width="2.4"/>
        <circle cx="24" cy="36" r="3.5" fill="#ffffff" opacity="0.85"/>
      </svg>`;
    case "demon":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#f3e8ff"/>
        <path d="M20 15 C15 26 20 36 27 39 C23 51 29 65 40 67 C51 65 57 51 53 39 C60 36 65 26 60 15 C54 24 47 28 40 28 C33 28 26 24 20 15 Z" fill="#9c51ff" stroke="${INK}" stroke-width="3.4" stroke-linejoin="round"/>
        <ellipse cx="32" cy="44" rx="4.5" ry="5.5" fill="#ffe066" stroke="${INK}" stroke-width="2.2"/>
        <ellipse cx="48" cy="44" rx="4.5" ry="5.5" fill="#ffe066" stroke="${INK}" stroke-width="2.2"/>
        <path d="M33 55 Q40 60 47 55" fill="none" stroke="${INK}" stroke-width="3" stroke-linecap="round"/>
        <circle cx="31" cy="33" r="3" fill="#ffffff" opacity="0.75"/>
      </svg>`;
    default:
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#e2e8f0"/>
        <circle cx="40" cy="40" r="24" fill="#94a3b8" stroke="${INK}" stroke-width="3.2" stroke-dasharray="6 4"/>
        <text x="40" y="51" text-anchor="middle" fill="#ffffff" stroke="${INK}" stroke-width="2" font-size="34" font-weight="900">?</text>
      </svg>`;
  }
}

export function getCardSvg(cardType) {
  switch (cardType) {
    case "strike":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M51 11 L24 41 L18 35 Z" fill="#ff4d4f" stroke="${INK}" stroke-width="3.2" stroke-linejoin="round"/>
        <path d="M47 15 L25 38" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round" opacity="0.85"/>
        <path d="M13 51 L23 41 M16 36 L28 48" stroke="#ffc312" stroke-width="5.5" stroke-linecap="round"/>
        <path d="M13 51 L23 41 M16 36 L28 48" stroke="${INK}" stroke-width="2.2" stroke-linecap="round"/>
      </svg>`;
    case "dodge":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M32 9 L52 17 V34 C52 46 42 54 32 58 C22 54 12 46 12 34 V17 Z" fill="#26b7ff" stroke="${INK}" stroke-width="3.2" stroke-linejoin="round"/>
        <path d="M23 29 C29 22 38 22 42 31 C38 40 28 41 22 36" fill="none" stroke="#ffffff" stroke-width="4.5" stroke-linecap="round"/>
        <circle cx="22" cy="20" r="2.6" fill="#ffffff"/>
      </svg>`;
    case "slash":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M15 50 C20 28 33 14 53 11 C45 27 33 41 15 50 Z" fill="#ffb800" stroke="${INK}" stroke-width="3.2" stroke-linejoin="round"/>
        <path d="M23 41 C31 29 38 21 47 16" stroke="#ffffff" stroke-width="3" stroke-linecap="round"/>
        <polygon points="16,18 20,24 27,22 21,28 24,34 17,30 11,33 14,26 9,21 15,23" fill="#ffe066" stroke="${INK}" stroke-width="1.8"/>
      </svg>`;
    case "peach":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M32 18 C20 13 12 24 14 36 C17 47 32 55 32 55 C32 55 47 47 50 36 C52 24 44 13 32 18 Z" fill="#ff5ca8" stroke="${INK}" stroke-width="3.2" stroke-linejoin="round"/>
        <path d="M32 18 C34 10 44 7 49 13 C43 18 37 19 32 18 Z" fill="#2ed573" stroke="${INK}" stroke-width="2.6" stroke-linejoin="round"/>
        <ellipse cx="24" cy="28" rx="4.5" ry="2.6" transform="rotate(-30 24 28)" fill="#ffffff" opacity="0.9"/>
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
        <rect x="7" y="7" width="16" height="22" rx="4" fill="#26b7ff" stroke="${INK}" stroke-width="2.5"/>
        <rect x="15" y="11" width="16" height="22" rx="4" fill="#ffe066" stroke="${INK}" stroke-width="2.5"/>
      </svg>`;
    case "dying":
      return `<svg viewBox="0 0 40 40" class="feed-svg">
        <circle cx="20" cy="20" r="14" fill="#ff7f50" stroke="${INK}" stroke-width="2.6"/>
        <path d="M20 11 V22 M20 27 V29" stroke="#ffffff" stroke-width="3.6" stroke-linecap="round"/>
      </svg>`;
    case "dead":
      return `<svg viewBox="0 0 40 40" class="feed-svg">
        <circle cx="20" cy="20" r="14" fill="#ff4757" stroke="${INK}" stroke-width="2.6"/>
        <path d="M13 27 L27 13 M27 27 L13 13" stroke="#ffffff" stroke-width="3.4" stroke-linecap="round"/>
      </svg>`;
    default:
      return `<svg viewBox="0 0 40 40" class="feed-svg">
        <polygon points="20,5 24,15 35,16 27,23 29,34 20,28 11,34 13,23 5,16 16,15" fill="#ffc312" stroke="${INK}" stroke-width="2.2"/>
      </svg>`;
  }
}

export class VFXCanvas {
  constructor(canvasEl, getSeatPosFn, options = {}) {
    this.canvas = canvasEl;
    this.ctx = canvasEl.getContext("2d");
    this.getSeatPos = getSeatPosFn;
    this.isAndroid = Boolean(options.isAndroid);
    this.effects = [];
    this.particles = [];
    this.raf = null;
    this.hitStopUntil = 0;

    this._resize = this._resize.bind(this);
    this._loop = this._loop.bind(this);
    window.addEventListener("resize", this._resize);
    this._resize();
  }

  triggerHitStop(durationMs = 65) {
    const until = performance.now() + durationMs;
    if (until > this.hitStopUntil) {
      this.hitStopUntil = until;
    }
  }

  _scaledCount(base) {
    return this.isAndroid ? Math.max(4, Math.round(base * 0.6)) : base;
  }

  _spawnToonBurst(at, color, shape = "star", count = 12, speed = 155, size = 14, duration = 640) {
    const now = performance.now();
    const n = this._scaledCount(count);
    for (let i = 0; i < n; i++) {
      const angle = (Math.PI * 2 * i) / n + (Math.random() - 0.5) * 0.42;
      const spd = speed * (0.5 + Math.random() * 0.72);
      this.particles.push({
        x: at.x,
        y: at.y,
        vx: Math.cos(angle) * spd,
        vy: Math.sin(angle) * spd,
        size: size * (0.72 + Math.random() * 0.56),
        rot: Math.random() * Math.PI * 2,
        vrot: (Math.random() - 0.5) * 6,
        color,
        shape,
        start: now,
        duration: duration * (0.78 + Math.random() * 0.35),
      });
    }
  }

  _resize() {
    if (!this.canvas || !this.canvas.parentElement) return;
    const rect = this.canvas.parentElement.getBoundingClientRect();
    const maxDpr = this.isAndroid ? 1.65 : 2;
    const dpr = Math.min(window.devicePixelRatio || 1, maxDpr);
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
      const color = evt.type === "skill_killer" ? "#ff6b81" : "#ff4757";
      this.effects.push({ kind: "projectile", from, to, color, start: now, duration: 540 });
      setTimeout(() => {
        this._spawnToonBurst(to, color, "diamond", 10, 175, 13, 560);
        this._spawnToonBurst(to, "#ffffff", "puff", 6, 105, 16, 480);
      }, 420);
    } else if (evt.type === "card_slash") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      this.triggerHitStop(70);
      this.effects.push({ kind: "comic_slash", from, to, color: "#ffb800", start: now, duration: 680 });
      setTimeout(() => {
        this._spawnToonBurst(to, "#ffb800", "star", 12, 200, 16, 660);
        this._spawnToonBurst(to, "#fff3c4", "puff", 7, 130, 17, 560);
      }, 310);
    } else if (evt.type === "card_dodge") {
      const at = pos(evt.seat);
      this.effects.push({ kind: "ring", at, color: "#26b7ff", start: now, duration: 680 });
      this._spawnToonBurst(at, "#ffffff", "puff", 7, 110, 15, 540);
    } else if (evt.type === "card_peach") {
      const at = pos(evt.target_seat);
      this.effects.push({ kind: "heal", at, color: "#ff5ca8", start: now, duration: 840 });
      this._spawnToonBurst(at, "#ff85c0", "star", 12, 120, 14, 720);
    } else if (evt.type === "skill_guard") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      this.effects.push({ kind: "beam", from, to, color: "#2ed573", start: now, duration: 820 });
      this._spawnToonBurst(to, "#2ed573", "star", 10, 115, 14, 680);
    } else if (evt.type === "skill_loyalist") {
      const origin = pos(evt.source_seat);
      this.triggerHitStop(75);
      this.effects.push({ kind: "shockwave", at: origin, color: "#ffc312", start: now, duration: 920 });
      this._spawnToonBurst(origin, "#ffe066", "puff", 12, 210, 20, 740);
      this._spawnToonBurst(origin, "#ff7f50", "star", 14, 245, 16, 760);
      for (const t of evt.targets || []) {
        const tp = pos(t);
        this.effects.push({ kind: "comic_slash", from: origin, to: tp, color: "#ffc312", start: now + 90, duration: 680 });
      }
    } else if (evt.type === "skill_demon" || evt.type === "duel_resolved") {
      const center = { x: this.width / 2, y: this.height / 2 };
      this.effects.push({ kind: "shockwave", at: center, color: "#9c51ff", start: now, duration: 820 });
      this._spawnToonBurst(center, "#c084fc", "star", 14, 200, 16, 720);
    } else if (evt.type === "role_revealed" || evt.type === "lord_triggered") {
      const at = pos(evt.seat);
      this.effects.push({ kind: "ring", at, color: "#ffc312", start: now, duration: 760 });
      this._spawnToonBurst(at, "#ffe066", "star", 11, 140, 15, 680);
    } else if (evt.type === "player_dead") {
      const at = pos(evt.seat);
      this.triggerHitStop(75);
      this.effects.push({
        kind: "comic_slash",
        from: { x: at.x - 105, y: at.y - 80 },
        to: { x: at.x + 105, y: at.y + 80 },
        color: "#ff4757",
        start: now,
        duration: 840,
      });
      this._spawnToonBurst(at, "#ff4757", "diamond", 14, 195, 16, 780);
      this._spawnToonBurst(at, "#ffffff", "puff", 8, 130, 18, 660);
    }

    if ((this.effects.length > 0 || this.particles.length > 0) && !this.raf) {
      this._resize();
      this.raf = requestAnimationFrame(this._loop);
    }
  }

  _loop(now) {
    if (now < this.hitStopUntil) {
      this.raf = requestAnimationFrame(this._loop);
      return;
    }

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
    for (const p of this.particles) {
      const t = Math.min(1, (now - p.start) / p.duration);
      const dt = (now - p.start) / 1000;
      const easeOut = 1 - t * 0.4;
      const x = p.x + p.vx * dt * easeOut;
      const y = p.y + p.vy * dt * easeOut;

      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(p.rot + p.vrot * dt);
      ctx.globalAlpha = Math.max(0, 1 - Math.pow(t, 1.8));
      const sz = Math.max(2, p.size * (p.shape === "puff" ? 0.8 + t * 0.7 : 1 - t * 0.35));
      this._drawParticleShape(ctx, p.shape, sz, p.color);
      ctx.restore();

      if (t < 1) aliveParticles.push(p);
    }
    this.particles = aliveParticles;

    if (this.effects.length > 0 || this.particles.length > 0) {
      this.raf = requestAnimationFrame(this._loop);
    } else {
      this.raf = null;
    }
  }

  _drawParticleShape(ctx, shape, sz, color) {
    ctx.fillStyle = color;
    ctx.strokeStyle = INK;
    ctx.lineWidth = 2.2;
    ctx.lineJoin = "round";

    if (shape === "puff") {
      ctx.beginPath();
      ctx.arc(0, 0, sz * 0.55, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    } else if (shape === "diamond") {
      ctx.beginPath();
      ctx.moveTo(0, -sz * 0.8);
      ctx.lineTo(sz * 0.55, 0);
      ctx.lineTo(0, sz * 0.8);
      ctx.lineTo(-sz * 0.55, 0);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    } else {
      // 4-point crisp cartoon star
      const outer = sz * 0.85;
      const inner = sz * 0.32;
      ctx.beginPath();
      for (let i = 0; i < 8; i++) {
        const r = i % 2 === 0 ? outer : inner;
        const a = (Math.PI / 4) * i;
        const px = Math.cos(a) * r;
        const py = Math.sin(a) * r;
        if (i === 0) ctx.moveTo(px, py);
        else ctx.lineTo(px, py);
      }
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }
  }

  _drawFx(ctx, fx, t) {
    ctx.save();
    ctx.lineCap = "round";
    ctx.lineJoin = "round";

    if (fx.kind === "projectile") {
      const x = fx.from.x + (fx.to.x - fx.from.x) * t;
      const y = fx.from.y + (fx.to.y - fx.from.y) * t - Math.sin(t * Math.PI) * 48;

      ctx.strokeStyle = INK;
      ctx.lineWidth = 10;
      ctx.beginPath();
      ctx.moveTo(fx.from.x, fx.from.y);
      ctx.lineTo(x, y);
      ctx.stroke();

      ctx.strokeStyle = fx.color;
      ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.moveTo(fx.from.x, fx.from.y);
      ctx.lineTo(x, y);
      ctx.stroke();

      ctx.fillStyle = "#ffffff";
      ctx.strokeStyle = INK;
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.arc(x, y, 10, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    } else if (fx.kind === "comic_slash") {
      const p = Math.min(1, t * 1.5);
      const x = fx.from.x + (fx.to.x - fx.from.x) * p;
      const y = fx.from.y + (fx.to.y - fx.from.y) * p;

      ctx.globalAlpha = 1 - Math.pow(t, 2);
      ctx.strokeStyle = INK;
      ctx.lineWidth = 12 * (1 - t * 0.4);
      ctx.beginPath();
      ctx.moveTo(fx.from.x, fx.from.y);
      ctx.lineTo(x, y);
      ctx.stroke();

      ctx.strokeStyle = fx.color;
      ctx.lineWidth = 7 * (1 - t * 0.4);
      ctx.beginPath();
      ctx.moveTo(fx.from.x, fx.from.y);
      ctx.lineTo(x, y);
      ctx.stroke();

      if (t > 0.35) {
        const s = (t - 0.35) / 0.65;
        const r = 40 * Math.sin(s * Math.PI * 0.5 + 0.35);
        ctx.strokeStyle = INK;
        ctx.lineWidth = 10;
        ctx.beginPath();
        ctx.moveTo(fx.to.x - r, fx.to.y - r);
        ctx.lineTo(fx.to.x + r, fx.to.y + r);
        ctx.moveTo(fx.to.x + r, fx.to.y - r);
        ctx.lineTo(fx.to.x - r, fx.to.y + r);
        ctx.stroke();

        ctx.strokeStyle = "#ffffff";
        ctx.lineWidth = 4.5;
        ctx.stroke();
      }
    } else if (fx.kind === "ring" || fx.kind === "shockwave") {
      const maxR = fx.kind === "shockwave" ? 210 : 76;
      const radius = 16 + maxR * t;
      ctx.globalAlpha = 1 - t;

      ctx.strokeStyle = INK;
      ctx.lineWidth = 9 * (1 - t * 0.4);
      ctx.beginPath();
      ctx.arc(fx.at.x, fx.at.y, radius, 0, Math.PI * 2);
      ctx.stroke();

      ctx.strokeStyle = fx.color;
      ctx.lineWidth = 4.5 * (1 - t * 0.4);
      ctx.stroke();
    } else if (fx.kind === "heal") {
      ctx.globalAlpha = 1 - t;
      for (let i = 0; i < 6; i++) {
        const angle = (Math.PI * 2 * i) / 6 + t * 2.4;
        const px = fx.at.x + Math.cos(angle) * (28 * t + 12);
        const py = fx.at.y + Math.sin(angle) * 14 - t * 50;
        ctx.fillStyle = i % 2 === 0 ? fx.color : "#2ed573";
        ctx.strokeStyle = INK;
        ctx.lineWidth = 2.2;
        ctx.beginPath();
        ctx.arc(px, py, 6.5 * (1 - t * 0.45), 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
      }
    } else if (fx.kind === "beam") {
      ctx.globalAlpha = 1 - t * 0.7;
      ctx.setLineDash([16, 10]);
      ctx.lineDashOffset = -t * 120;
      ctx.strokeStyle = INK;
      ctx.lineWidth = 10 * (1 - t * 0.35);
      ctx.beginPath();
      ctx.moveTo(fx.from.x, fx.from.y);
      ctx.lineTo(fx.to.x, fx.to.y);
      ctx.stroke();

      ctx.strokeStyle = fx.color;
      ctx.lineWidth = 5.5 * (1 - t * 0.35);
      ctx.stroke();
    }

    ctx.restore();
  }
}

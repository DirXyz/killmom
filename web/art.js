// Stylized Cartoon SVG portraits (13 roles), toy cards (8 cards), Overwatch Deadeye & tumbleweed art, and hard-edged VFX engine

export const ROLE_META = {
  mom: {
    name: "妈妈",
    faction: "mom",
    factionName: "妈妈阵营",
    color: "#15994d",
    accent: "#2ed573",
    skillName: "无主动技能",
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
    desc: "暴露身份并自杀濒死，对圆桌左右相邻存活玩家造成巨额不可闪避伤害。",
  },
  cowboy: {
    name: "牛仔",
    faction: "mom",
    factionName: "妈妈阵营",
    color: "#b45309",
    accent: "#f59e0b",
    skillName: "午时已到",
    desc: "整局限1次锁定一名玩家蓄力（首轮1伤，每次自己回合+1直至目标当前血量）。蓄力时禁抽禁出，随时可开枪造成不可闪避伤害。",
  },
  knight: {
    name: "骑士",
    faction: "mom",
    factionName: "妈妈阵营",
    color: "#0369a1",
    accent: "#38bdf8",
    skillName: "骑士决斗",
    desc: "整局限1次暴露身份选择决斗目标：在任意一方濒死或死亡前，该目标只能对骑士或自己出牌或放技能。",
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
  assassin: {
    name: "刺客",
    faction: "killer",
    factionName: "杀手阵营",
    color: "#be185d",
    accent: "#ff6b81",
    skillName: "临终敕令",
    desc: "死亡或濒死时可公布一名未暴露玩家的真实身份。",
  },
  lord: {
    name: "领主",
    faction: "killer",
    factionName: "杀手阵营",
    color: "#9f1239",
    accent: "#fb7185",
    skillName: "威压封锁",
    desc: "整局限1次暴露身份封锁一名玩家：直至其下回合结束前无法抽牌、出牌，且不能闪避或自救。",
  },
  undead: {
    name: "亡灵",
    faction: "killer",
    factionName: "杀手阵营",
    color: "#4338ca",
    accent: "#818cf8",
    skillName: "亡灵不灭",
    desc: "进入濒死永不出局，唯有【斩】可杀死濒死亡灵（且亡灵可用【闪】躲【斩】）；复活后最大血量变更。",
  },
  reaper: {
    name: "死神",
    faction: "killer",
    factionName: "杀手阵营",
    color: "#581c87",
    accent: "#a855f7",
    skillName: "灵魂收割",
    desc: "整局限1次暴露身份，直接收割一名当前仅剩1血的存活玩家强制出局（亡灵则进入濒死）。",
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
  bounty: {
    name: "赏金猎人",
    faction: "third",
    factionName: "赏金中立",
    color: "#0f766e",
    accent: "#14b8a6",
    skillName: "阵营契约",
    desc: "开局偷看谁便加入其真实阵营；若仅剩1滴血则暴露并永久退队成独狼，仅自己存活时独赢。",
  },
  trickster: {
    name: "欺诈师",
    faction: "trickster",
    factionName: "欺诈阵营",
    color: "#c026d3",
    accent: "#e879f9",
    skillName: "身份伪装",
    desc: "独立第三阵营（独活获胜）；开局被查看时会伪装成与查看者同一阵营的随机身份。",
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
    desc: "受到【杀】、可闪避技能或亡灵濒死受【斩】时打出，规避伤害。",
  },
  slash: {
    name: "斩",
    badge: "强袭",
    color: "#b87300",
    accent: "#ffb800",
    desc: "造成1点不可闪避伤害；也可对濒死【亡灵】使用（亡灵可用闪躲避）将其彻底击杀。",
  },
  peach: {
    name: "桃",
    badge: "回复",
    color: "#bd2670",
    accent: "#ff5ca8",
    desc: "为存活玩家回1血 / 复活濒死玩家 / 濒死瞬间自救。",
  },
  wine: {
    name: "酒",
    badge: "狂饮",
    color: "#7e22ce",
    accent: "#a855f7",
    desc: "使下一次攻击伤害+1（可留到下一回合，不可叠加）；或濒死瞬间仅自己饮酒自救。",
  },
  crossbow: {
    name: "诸葛连弩",
    badge: "连发",
    color: "#b91c1c",
    accent: "#ef4444",
    desc: "消耗手中 1 至（目标最大血量-1）张【杀】，同时向目标连打多发【杀】。",
  },
  steal: {
    name: "顺手牵羊",
    badge: "窃牌",
    color: "#0284c7",
    accent: "#38bdf8",
    desc: "对任意有手牌的存活或濒死玩家使用，随机偷取其1张手牌。",
  },
  dismantle: {
    name: "过河拆墙",
    badge: "拆牌",
    color: "#c2410c",
    accent: "#fb923c",
    desc: "对任意有手牌的存活或濒死玩家使用，使其随机弃置1张手牌。",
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
        <circle cx="26" cy="24" r="3" fill="#ffffff" opacity="0.85"/>
      </svg>`;
    case "loyalist":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#fef3c7"/>
        <polygon points="40,8 48,25 67,19 57,36 72,49 53,53 56,71 40,61 24,71 27,53 8,49 23,36 13,19 32,25" fill="#ffc312" stroke="${INK}" stroke-width="3.2" stroke-linejoin="round"/>
        <circle cx="40" cy="42" r="14" fill="#ff7f50" stroke="${INK}" stroke-width="3"/>
        <circle cx="35" cy="37" r="4" fill="#ffffff" opacity="0.9"/>
      </svg>`;
    case "cowboy":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#fef3c7"/>
        <ellipse cx="40" cy="47" rx="22" ry="19" fill="#f59e0b" stroke="${INK}" stroke-width="3.2"/>
        <path d="M12 36 Q40 43 68 36 Q56 29 53 16 Q40 21 27 16 Q24 29 12 36 Z" fill="#92400e" stroke="${INK}" stroke-width="3.2" stroke-linejoin="round"/>
        <path d="M27 28 H53" stroke="#ffc312" stroke-width="4"/>
        <polygon points="40,41 43,48 51,48 45,53 47,60 40,56 33,60 35,53 29,48 37,48" fill="#ffe066" stroke="${INK}" stroke-width="2.2"/>
      </svg>`;
    case "knight":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#e0f2fe"/>
        <path d="M40 10 C50 10 56 17 55 24 L38 24 Z" fill="#ef4444" stroke="${INK}" stroke-width="2.6" stroke-linejoin="round"/>
        <path d="M21 36 C21 22 30 16 40 16 C50 16 59 22 59 36 V56 L40 68 L21 56 Z" fill="#94a3b8" stroke="${INK}" stroke-width="3.4" stroke-linejoin="round"/>
        <path d="M26 39 H54 L50 51 H30 Z" fill="${INK}"/>
        <path d="M31 44 H49" stroke="#38bdf8" stroke-width="3.6" stroke-linecap="round"/>
        <circle cx="30" cy="25" r="3" fill="#ffffff" opacity="0.85"/>
      </svg>`;
    case "killer":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#ffe4e6"/>
        <circle cx="40" cy="42" r="24" fill="#ff4757" stroke="${INK}" stroke-width="3.4"/>
        <path d="M22 39 H58 L54 55 H26 Z" fill="${INK}"/>
        <polygon points="29,44 37,46 31,50" fill="#ffe066"/>
        <polygon points="51,44 43,46 49,50" fill="#ffe066"/>
        <path d="M56 13 L35 33 L41 39 L63 18 Z" fill="#e2e8f0" stroke="${INK}" stroke-width="2.8" stroke-linejoin="round"/>
      </svg>`;
    case "assassin":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#fce7f3"/>
        <path d="M14 55 L19 23 L33 37 L40 15 L47 37 L61 23 L66 55 Z" fill="#ff6b81" stroke="${INK}" stroke-width="3.4" stroke-linejoin="round"/>
        <rect x="16" y="56" width="48" height="10" rx="5" fill="#ffc312" stroke="${INK}" stroke-width="3.2"/>
        <circle cx="40" cy="40" r="5.5" fill="#ffe066" stroke="${INK}" stroke-width="2.4"/>
      </svg>`;
    case "lord":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#ffe4e6"/>
        <circle cx="40" cy="40" r="25" fill="#be123c" stroke="${INK}" stroke-width="3.4"/>
        <path d="M22 28 L58 52 M58 28 L22 52" stroke="#cbd5e1" stroke-width="7" stroke-linecap="round"/>
        <path d="M22 28 L58 52 M58 28 L22 52" stroke="${INK}" stroke-width="2.6" stroke-linecap="round" stroke-dasharray="6 5"/>
        <circle cx="40" cy="40" r="9" fill="#ffc312" stroke="${INK}" stroke-width="3"/>
      </svg>`;
    case "undead":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#e0e7ff"/>
        <path d="M20 42 C20 24 30 15 40 15 C50 15 60 24 60 42 C60 52 54 57 50 59 V66 H30 V59 C26 57 20 52 20 42 Z" fill="#6366f1" stroke="${INK}" stroke-width="3.4" stroke-linejoin="round"/>
        <circle cx="32" cy="41" r="6" fill="${INK}"/>
        <circle cx="48" cy="41" r="6" fill="${INK}"/>
        <circle cx="32" cy="41" r="2.6" fill="#34d399"/>
        <circle cx="48" cy="41" r="2.6" fill="#34d399"/>
        <path d="M35 58 V66 M40 58 V66 M45 58 V66" stroke="${INK}" stroke-width="2.4"/>
      </svg>`;
    case "reaper":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#f3e8ff"/>
        <circle cx="40" cy="42" r="23" fill="#4c1d95" stroke="${INK}" stroke-width="3.4"/>
        <path d="M21 58 L54 19" stroke="#f59e0b" stroke-width="5.5" stroke-linecap="round"/>
        <path d="M54 19 C39 11 23 16 14 29 C28 24 41 25 50 31 Z" fill="#e2e8f0" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>
        <circle cx="37" cy="44" r="3" fill="#ff4757"/>
        <circle cx="49" cy="44" r="3" fill="#ff4757"/>
      </svg>`;
    case "demon":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#f3e8ff"/>
        <path d="M20 15 C15 26 20 36 27 39 C23 51 29 65 40 67 C51 65 57 51 53 39 C60 36 65 26 60 15 C54 24 47 28 40 28 C33 28 26 24 20 15 Z" fill="#9c51ff" stroke="${INK}" stroke-width="3.4" stroke-linejoin="round"/>
        <ellipse cx="32" cy="44" rx="4.5" ry="5.5" fill="#ffe066" stroke="${INK}" stroke-width="2.2"/>
        <ellipse cx="48" cy="44" rx="4.5" ry="5.5" fill="#ffe066" stroke="${INK}" stroke-width="2.2"/>
        <path d="M33 55 Q40 60 47 55" fill="none" stroke="${INK}" stroke-width="3" stroke-linecap="round"/>
      </svg>`;
    case "bounty":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#ccfbf1"/>
        <circle cx="40" cy="40" r="24" fill="#14b8a6" stroke="${INK}" stroke-width="3.4"/>
        <circle cx="40" cy="40" r="14" fill="#fef08a" stroke="${INK}" stroke-width="3"/>
        <path d="M40 12 V23 M40 57 V68 M12 40 H23 M57 40 H68" stroke="${INK}" stroke-width="3.4" stroke-linecap="round"/>
        <circle cx="40" cy="40" r="5" fill="#ff4757" stroke="${INK}" stroke-width="2.2"/>
      </svg>`;
    case "trickster":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#fae8ff"/>
        <path d="M16 25 C16 25 28 20 40 26 L40 62 C26 60 16 48 16 25 Z" fill="#e879f9" stroke="${INK}" stroke-width="3.2" stroke-linejoin="round"/>
        <path d="M64 25 C64 25 52 20 40 26 L40 62 C54 60 64 48 64 25 Z" fill="#38bdf8" stroke="${INK}" stroke-width="3.2" stroke-linejoin="round"/>
        <circle cx="29" cy="39" r="3.5" fill="${INK}"/>
        <circle cx="51" cy="39" r="3.5" fill="${INK}"/>
        <path d="M27 50 Q40 56 53 49" fill="none" stroke="${INK}" stroke-width="3" stroke-linecap="round"/>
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
    case "wine":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M25 11 H39 V17 C45 21 48 27 46 35 C44 45 48 53 32 54 C16 53 20 45 18 35 C16 27 19 21 25 17 Z" fill="#a855f7" stroke="${INK}" stroke-width="3.2" stroke-linejoin="round"/>
        <rect x="26" y="7" width="12" height="6" rx="2" fill="#ffc312" stroke="${INK}" stroke-width="2.4"/>
        <circle cx="32" cy="37" r="7" fill="#ffe066" stroke="${INK}" stroke-width="2.4"/>
      </svg>`;
    case "crossbow":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M16 14 C36 14 48 26 48 48" fill="none" stroke="#f59e0b" stroke-width="6" stroke-linecap="round"/>
        <path d="M16 14 C36 14 48 26 48 48" fill="none" stroke="${INK}" stroke-width="2.4" stroke-linecap="round"/>
        <path d="M13 51 L51 13" stroke="#ef4444" stroke-width="4.5" stroke-linecap="round"/>
        <path d="M16 14 L48 48" stroke="#cbd5e1" stroke-width="2.2" stroke-dasharray="4 3"/>
        <polygon points="52,12 42,14 50,22" fill="#ffc312" stroke="${INK}" stroke-width="2"/>
      </svg>`;
    case "steal":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <rect x="13" y="23" width="20" height="28" rx="4" fill="#38bdf8" stroke="${INK}" stroke-width="2.8" transform="rotate(-10 23 37)"/>
        <path d="M47 16 C35 16 32 25 32 32 H48 C48 25 45 16 47 16 Z" fill="#ffc312" stroke="${INK}" stroke-width="2.8"/>
        <path d="M35 32 C35 44 47 46 51 36" fill="none" stroke="${INK}" stroke-width="3.4" stroke-linecap="round"/>
      </svg>`;
    case "dismantle":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M16 48 L42 22" stroke="#92400e" stroke-width="6.5" stroke-linecap="round"/>
        <rect x="31" y="10" width="22" height="14" rx="4" transform="rotate(45 42 17)" fill="#fb923c" stroke="${INK}" stroke-width="3"/>
        <polygon points="15,18 23,14 21,23 28,26 19,29 14,24" fill="#ffe066" stroke="${INK}" stroke-width="2"/>
      </svg>`;
    default:
      return "";
  }
}

export function getTumbleweedSvg() {
  return `<svg viewBox="0 0 40 40" class="tumbleweed-svg">
    <circle cx="20" cy="20" r="16" fill="#d97706" fill-opacity="0.25" stroke="#92400e" stroke-width="2.4" stroke-dasharray="6 3"/>
    <path d="M8 20 C14 10 26 10 32 20 C26 30 14 30 8 20 Z" fill="none" stroke="#78350f" stroke-width="2.2"/>
    <path d="M20 6 C28 14 28 26 20 34 C12 26 12 14 20 6 Z" fill="none" stroke="#b45309" stroke-width="2.2"/>
    <path d="M10 12 L30 28 M30 12 L10 28" stroke="#78350f" stroke-width="1.8" stroke-linecap="round"/>
  </svg>`;
}

export function getDeadeyeSvg(charge, maxHp) {
  const ratio = Math.max(0.2, Math.min(1, charge / Math.max(1, maxHp)));
  const isLethal = charge >= maxHp;
  const innerR = Math.round(38 - ratio * 22);
  const skullHtml = isLethal
    ? `<circle cx="40" cy="40" r="13" fill="#ff2e4c" stroke="${INK}" stroke-width="2.4"/>
       <circle cx="35.5" cy="38" r="2.8" fill="#ffffff"/>
       <circle cx="44.5" cy="38" r="2.8" fill="#ffffff"/>
       <path d="M35 46 H45" stroke="#ffffff" stroke-width="2.6" stroke-linecap="round"/>`
    : `<circle cx="40" cy="40" r="${innerR}" fill="none" stroke="#ff2e4c" stroke-width="3" stroke-dasharray="8 5"/>`;

  return `<svg viewBox="0 0 80 80" class="deadeye-svg">
    <circle cx="40" cy="40" r="35" fill="rgba(255,46,76,0.14)" stroke="#ff2e4c" stroke-width="3"/>
    <path d="M40 2 V14 M40 66 V78 M2 40 H14 M66 40 H78" stroke="#ff2e4c" stroke-width="3.5" stroke-linecap="round"/>
    ${skullHtml}
  </svg>`;
}

export function getFeedIconSvg(iconName) {
  if (CARDS_KEYS.has(iconName)) {
    return getCardSvg(iconName);
  }
  if (ROLES_KEYS.has(iconName)) {
    return getRoleSvg(iconName);
  }
  switch (iconName) {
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

const CARDS_KEYS = new Set(["strike", "dodge", "slash", "peach", "wine", "crossbow", "steal", "dismantle"]);
const ROLES_KEYS = new Set(["mom", "guard", "loyalist", "cowboy", "knight", "killer", "assassin", "lord", "undead", "reaper", "demon", "bounty", "trickster"]);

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
    } else if (evt.type === "card_crossbow") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      const count = Math.min(5, evt.count || 2);
      for (let i = 0; i < count; i++) {
        this.effects.push({ kind: "projectile", from, to, color: "#ef4444", start: now + i * 110, duration: 420 });
      }
      setTimeout(() => this._spawnToonBurst(to, "#ef4444", "diamond", 14, 190, 14, 620), 360);
    } else if (evt.type === "card_slash" || evt.type === "skill_reaper") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      const color = evt.type === "skill_reaper" ? "#a855f7" : "#ffb800";
      this.triggerHitStop(75);
      this.effects.push({ kind: "comic_slash", from, to, color, start: now, duration: 680 });
      setTimeout(() => {
        this._spawnToonBurst(to, color, "star", 12, 200, 16, 660);
        this._spawnToonBurst(to, "#fff3c4", "puff", 7, 130, 17, 560);
      }, 310);
    } else if (evt.type === "skill_cowboy_fire") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      this.triggerHitStop(85);
      this.effects.push({ kind: "beam", from, to, color: "#ff2e4c", start: now, duration: 560 });
      this.effects.push({ kind: "shockwave", at: to, color: "#ffc312", start: now + 120, duration: 760 });
      this._spawnToonBurst(to, "#ff2e4c", "star", 16, 230, 18, 760);
      this._spawnToonBurst(to, "#ffe066", "puff", 10, 145, 18, 620);
    } else if (evt.type === "skill_cowboy_lock" || evt.type === "cowboy_charge") {
      const at = pos(evt.target_seat);
      this.effects.push({ kind: "ring", at, color: "#ff2e4c", start: now, duration: 640 });
    } else if (evt.type === "skill_knight" || evt.type === "skill_lord") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      const color = evt.type === "skill_knight" ? "#38bdf8" : "#be123c";
      this.effects.push({ kind: "beam", from, to, color, start: now, duration: 780 });
      this._spawnToonBurst(to, color, "diamond", 10, 140, 14, 640);
    } else if (evt.type === "card_steal" || evt.type === "card_dismantle") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      const color = evt.type === "card_steal" ? "#38bdf8" : "#fb923c";
      this.effects.push({ kind: "beam", from: evt.type === "card_steal" ? to : from, to: evt.type === "card_steal" ? from : to, color, start: now, duration: 620 });
      this._spawnToonBurst(to, color, "puff", 7, 120, 15, 520);
    } else if (evt.type === "card_wine") {
      const at = pos(evt.seat || evt.source_seat);
      this.effects.push({ kind: "heal", at, color: "#a855f7", start: now, duration: 720 });
      this._spawnToonBurst(at, "#c084fc", "star", 10, 125, 14, 620);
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
    } else if (evt.type === "role_revealed" || evt.type === "lord_triggered" || evt.type === "bounty_rogue") {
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

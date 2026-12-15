// Stylized Cartoon SVG portraits (25 roles), toy cards (21 cards), Overwatch Deadeye & tumbleweed art, and hard-edged VFX engine

export const ROLE_META = {
  mom: {
    name: "妈妈",
    faction: "mom",
    factionName: "妈妈阵营",
    color: "#15994d",
    accent: "#2ed573",
    skillName: "母爱复苏",
    desc: "【被动·整局限1次】濒死救援超时后，以1点生命复活并公开身份。被死神、恶魔单挑或刺客直接淘汰时无法触发。妈妈彻底出局，妈妈阵营判负。",
  },
  guard: {
    name: "守卫",
    faction: "mom",
    factionName: "妈妈阵营",
    color: "#0f62bd",
    accent: "#1e90ff",
    skillName: "生命守护",
    desc: "【主动·默认无冷却，可设冷却或整局限1次】公开身份，将自己至少1点生命转给另一名未被禁疗的存活玩家。对方可以超过生命上限，转出全部生命会使自己濒死。",
  },
  loyalist: {
    name: "忠臣",
    faction: "mom",
    factionName: "妈妈阵营",
    color: "#c78a00",
    accent: "#ffc312",
    skillName: "忠烈自爆",
    desc: "【主动·获救后默认冷却4回合，设为0则整局限1次】公开身份，自己进入濒死，对左右最近的存活玩家造成不可闪避的伤害，虚空中的幽灵除外。伤害由房主设置，默认比初始生命少1点，每次再用递减1点，最低1点。",
  },
  cowboy: {
    name: "牛仔",
    faction: "mom",
    factionName: "妈妈阵营",
    color: "#b45309",
    accent: "#f59e0b",
    skillName: "午时已到",
    desc: "【主动·默认整局限1次，可设冷却】公开身份，锁定另一名存活玩家。蓄力从1点起，每个自己的回合开始时加1，开枪伤害不超过目标当前生命且不可闪避。蓄力期间不能抽牌或出牌，响应结算结束后可开枪。任一方濒死或出局即中断。目标公开为同阵营时解除锁定，2回合后可再用。",
  },
  knight: {
    name: "骑士",
    faction: "mom",
    factionName: "妈妈阵营",
    color: "#0369a1",
    accent: "#38bdf8",
    skillName: "骑士决斗",
    desc: "【主动·默认整局限1次，可设冷却】公开身份，向另一名存活玩家发起决斗。对方只能以你或自己为目标出牌和发动技能。任一方濒死或出局时结束并开始冷却。目标公开为同阵营时提前结束，2回合后可再用。",
  },
  doctor: {
    name: "医生",
    faction: "mom",
    factionName: "妈妈阵营",
    color: "#059669",
    accent: "#34d399",
    skillName: "起死回生",
    desc: "【主动·默认整局限1次，可设冷却】公开身份，复活一名濒死或已出局的玩家，保留其手牌。通常恢复至房间设定的复活生命值，受目标生命上限、禁疗和亡灵状态影响。",
  },
  detective: {
    name: "侦探",
    faction: "mom",
    factionName: "妈妈阵营",
    color: "#1d4ed8",
    accent: "#60a5fa",
    skillName: "真相大白",
    desc: "【主动·默认整局限1次，可设冷却】公开自己及另一名玩家的真实身份。目标须存活或濒死，且身份尚未公开。",
  },
  killer: {
    name: "杀手",
    faction: "killer",
    factionName: "杀手阵营",
    color: "#c41d30",
    accent: "#ff4757",
    skillName: "斩杀",
    desc: "【主动·默认冷却4回合，设为0则整局限1次】公开身份，对另一名存活玩家造成1点伤害并降低1点生命上限，最低降至1点。默认无法用【闪】躲避，房主可开启闪避。",
  },
  assassin: {
    name: "刺客",
    faction: "killer",
    factionName: "杀手阵营",
    color: "#be185d",
    accent: "#ff6b81",
    skillName: "刺杀",
    desc: "【主动·默认冷却4回合，设为0则整局限1次】公开身份，猜测另一名身份未公开的存活玩家的职业。猜中则公开对方身份并将其打到1点生命。目标原本只有1点生命时直接出局，亡灵则进入濒死。猜错也会消耗技能。",
  },
  lord: {
    name: "领主",
    faction: "killer",
    factionName: "杀手阵营",
    color: "#9f1239",
    accent: "#fb7185",
    skillName: "领域压制",
    desc: "【主动·默认冷却4回合，设为0则整局限1次】公开身份，封锁另一名存活玩家。封锁期间不能抽牌、出牌、防御或自救，持续到对方回合结束。若对方本回合已行动，则下回合生效。目标公开为同阵营时自动解封，默认2回合后可再用。",
  },
  undead: {
    name: "亡灵",
    faction: "killer",
    factionName: "杀手阵营",
    color: "#4338ca",
    accent: "#818cf8",
    skillName: "亡灵不灭",
    desc: "【被动】濒死满1轮仍未获救时，公开身份并进入不灭状态。不灭时每回合摸1张牌，可用【酒】自救，也可对他人使用【桃】和【净化】。只有【斩】或酒强化的【杀】能使你出局，可用1张【闪】或【无懈可击】抵消。复活时生命上限降低1点，最低1点，并回满生命。",
  },
  reaper: {
    name: "死神",
    faction: "killer",
    factionName: "杀手阵营",
    color: "#581c87",
    accent: "#a855f7",
    skillName: "死亡收割",
    desc: "【主动·默认冷却5回合，设为0则整局限1次】公开身份，将另一名仅剩1点生命的存活玩家直接淘汰。目标是亡灵时，只会使其进入濒死。",
  },
  cactus: {
    name: "仙人掌",
    faction: "killer",
    factionName: "杀手阵营",
    color: "#15803d",
    accent: "#4ade80",
    skillName: "荆棘",
    desc: "【被动·默认冷却1回合，设为0则整局限1次】受到【杀】、【斩】等可用荆棘响应的伤害时，可公开身份，抵消最多2点伤害。伤害来源仍存活时，反弹给对方1点不可闪避的伤害。",
  },
  madman: {
    name: "疯子",
    faction: "killer",
    factionName: "杀手阵营",
    color: "#b91c1c",
    accent: "#fb7185",
    skillName: "疯狂抽牌",
    desc: "【主动·默认冷却1回合，设为0则整局限1次】公开身份，摸2张牌并失去1点生命。仅剩1点生命时也能发动，随后进入濒死，可用手牌自救。",
  },
  demon: {
    name: "恶魔之子",
    faction: "demon",
    factionName: "独立阵营",
    color: "#6423ba",
    accent: "#9c51ff",
    skillName: "生死单挑",
    desc: "【主动·默认无冷却，可设冷却或整局限1次】公开身份，与另一名存活玩家猜拳，平局重猜。败者默认直接出局，房主可改为允许救援。妈妈因你赢得单挑而彻底出局时，你的阵营直接获胜。",
  },
  bounty: {
    name: "赏金猎人",
    faction: "third",
    factionName: "独立阵营",
    color: "#0f766e",
    accent: "#14b8a6",
    skillName: "阵营契约",
    desc: "【被动】加入开局偷看到的职业所属阵营，欺诈师的伪装也会影响归属。存活时首次只剩1点生命，公开身份、摸2张牌并成为独狼，仅自己存活时获胜。被魅惑后不再触发独狼。",
  },
  trickster: {
    name: "欺诈师",
    faction: "trickster",
    factionName: "独立阵营",
    color: "#c026d3",
    accent: "#e879f9",
    skillName: "身份伪装",
    desc: "【被动】仅自己存活时获胜。开局被偷看时，随机伪装成查看者阵营的其他职业。若对方属于独立阵营，则从妈妈和杀手阵营随机伪装。两种情况下均不会伪装成妈妈。被侦探揭露时摸2张牌。",
  },
  alchemist: {
    name: "炼金术师",
    faction: "mom",
    factionName: "妈妈阵营",
    color: "#0d9488",
    accent: "#2dd4bf",
    skillName: "炼金术",
    desc: "【主动·最多2次充能，默认每3回合回充1次，设为0则不回充】每回合限用1次。公开身份，将1至3张手牌分别换成与原牌类型不同的随机新牌。",
  },
  bishop: {
    name: "主教",
    faction: "mom",
    factionName: "妈妈阵营",
    color: "#d97706",
    accent: "#fbbf24",
    skillName: "赐福",
    desc: "【主动·赐福结束后默认冷却3回合，设为0则整局限1次】公开身份，赐福一名存活玩家（可选自己）3回合。每回合随机获得一种效果：回复1点生命（禁疗时改为解禁疗，满血时改为【妙手回春】）、本回合下次对他人造成伤害时加1（【决斗】牌除外），或摸1张牌。",
  },
  emperor: {
    name: "皇帝",
    faction: "mom",
    factionName: "妈妈阵营",
    color: "#b45309",
    accent: "#fde047",
    skillName: "御驾亲征",
    desc: "【主动·效果结束后默认冷却5回合，设为0则整局限1次】公开身份，清除自身中毒、禁疗和混沌。2回合内免疫骑士决斗、魅惑、盗窃、复制，以及其他玩家的毒药、禁疗等干扰牌。仍会受到伤害，也可被【决斗】牌和恶魔单挑选中。",
  },
  vampire: {
    name: "吸血鬼",
    faction: "killer",
    factionName: "杀手阵营",
    color: "#991b1b",
    accent: "#f43f5e",
    skillName: "猩红注入",
    desc: "【主动·标记解除后默认冷却5回合，设为0则整局限1次】公开身份，标记另一名存活玩家并立即吸取1点生命。自己的第1、3、5、7个回合开始时再各吸1点，目标可用【无懈可击】抵消定时吸取。回血不超过上限，任一方濒死、出局或到第8回合时解除标记。",
  },
  ghost: {
    name: "幽灵",
    faction: "killer",
    factionName: "杀手阵营",
    color: "#0284c7",
    accent: "#7dd3fc",
    skillName: "遁入虚空",
    desc: "【主动·虚空结束后默认冷却5回合，设为0则整局限1次】即使被领主封锁也能发动。公开身份，清除负面状态和锁定，进入虚空2回合。期间免疫他人的单体牌、群体牌和指向技能，无法直接造成伤害，仍可对他人使用【混沌】、【禁疗】和【毒药】。",
  },
  succubus: {
    name: "魅魔",
    faction: "killer",
    factionName: "杀手阵营",
    color: "#db2777",
    accent: "#f472b6",
    skillName: "魅惑",
    desc: "【主动·默认整局限1次，可设冷却】公开身份，选择另一名仅剩1点生命或濒死的玩家，已公开的妈妈除外。若目标是未公开的妈妈，揭露其身份并摸2张牌。其他目标加入杀手阵营，保留原技能，原身份保密。濒死者通常以1点生命获救，不灭亡灵按自身被动复活。",
  },
  thief: {
    name: "窃贼",
    faction: "killer",
    factionName: "杀手阵营",
    color: "#4f46e5",
    accent: "#a78bfa",
    skillName: "盗窃",
    desc: "【主动·默认冷却3回合，设为0则整局限1次】公开身份，夺走另一名玩家的全部手牌。只要目标有手牌，存活、濒死或已出局都可以选，盗窃目标和牌数公开。",
  },
  echo: {
    name: "回声",
    faction: "echo",
    factionName: "独立阵营",
    color: "#7c3aed",
    accent: "#c4b5fd",
    skillName: "人格复制",
    desc: "【主动·复制技能用完后默认冷却3回合，设为0则整局限1次】公开身份，秘密复制另一名存活玩家的技能。赏金猎人、欺诈师和回声的技能不能复制。用过一次便恢复原技能。复制魅惑时让目标加入回声所属的独立阵营，可共同获胜。复制忠臣时自爆后保留1点生命，复制亡灵时在复活后恢复原技能。",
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
    desc: "出牌阶段限饮1次增伤酒（未用杀可留到下回合，下回合用杀或回合结束消散）：强化下次【杀】/连弩首杀伤害+1且须2闪；濒死自救无次数限制。",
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
    desc: "对任意有手牌的存活或濒死玩家使用，亮出其全部真实手牌并自由挑选偷走1张。",
  },
  dismantle: {
    name: "过河拆桥",
    badge: "拆牌",
    color: "#c2410c",
    accent: "#fb923c",
    desc: "对任意有手牌的存活或濒死玩家使用，亮出其全部真实手牌并自由挑选弃置1张。",
  },
  savage_assault: {
    name: "南蛮入侵",
    badge: "群体",
    color: "#b45309",
    accent: "#f59e0b",
    desc: "顺时针令除你外所有存活玩家依次打出1张【杀】，否则-1血（不占出牌攻击次数，不吃【酒】）。",
  },
  arrow_barrage: {
    name: "万箭齐发",
    badge: "群体",
    color: "#0369a1",
    accent: "#38bdf8",
    desc: "顺时针令除你外所有存活玩家依次打出1张【闪】，否则-1血（不占出牌攻击次数，不吃【酒】）。",
  },
  nullify: {
    name: "无懈可击",
    badge: "反制",
    color: "#0e7490",
    accent: "#22d3ee",
    desc: "抵消伤害卡牌（杀/斩/连弩/南蛮/万箭）或指定锦囊（顺手/拆桥/偷梁/决斗/禁疗/天子敕令禁疗项/吸血鬼定时吸取）；不可抵消五谷丰登、普通技能、毒药与混沌。",
  },
  ex_nihilo: {
    name: "无中生有",
    badge: "补牌",
    color: "#1d4ed8",
    accent: "#60a5fa",
    desc: "出牌阶段使用，立即随机抽取 2 张牌。",
  },
  swap_hand: {
    name: "偷梁换柱",
    badge: "换牌",
    color: "#6d28d9",
    accent: "#a78bfa",
    desc: "选择任意一名存活或濒死玩家，与之互相交换全部手牌。",
  },
  imperial_edict: {
    name: "天子敕令",
    badge: "敕令",
    color: "#b45309",
    accent: "#fbbf24",
    desc: "二选一：令其余所有存活玩家禁疗1回合；或令场上所有玩家（含自己）各摸1张牌。",
  },
  borrow_arrows: {
    name: "草船借箭",
    badge: "借箭",
    color: "#0369a1",
    accent: "#38bdf8",
    desc: "有人打【南蛮】或【万箭】时打出：免伤并在结算后收走他人打出的对应【杀/闪】（最多2张）。",
  },
  miracle_heal: {
    name: "妙手回春",
    badge: "增益",
    color: "#059669",
    accent: "#34d399",
    desc: "选择一名玩家（含自己），下次对其使用的【桃】多回 1 血（解毒也能回1血）。",
  },
  purify: {
    name: "净化",
    badge: "驱散",
    color: "#0d9488",
    accent: "#2dd4bf",
    desc: "指定任意存活玩家清除禁疗、所有中毒（含潜伏毒）与未触发混沌（保密结果，不伤妙手回春）；若其他濒死玩家带【妙手回春】可直接消耗回春1血救起（不能自救）。",
  },
  anti_heal: {
    name: "禁疗",
    badge: "封疗",
    color: "#c2410c",
    accent: "#f97316",
    desc: "选择一名存活玩家，1回合内禁止以任何形式增加生命值。",
  },
  poison: {
    name: "毒药",
    badge: "暗毒",
    color: "#6b21a8",
    accent: "#c084fc",
    desc: "暗中向一名玩家撒毒（不播报且起初未知）：第2次自己回合结束时显形-1血，之后每回合初-1血。",
  },
  peach_garden: {
    name: "桃园结义",
    badge: "群疗",
    color: "#15803d",
    accent: "#4ade80",
    desc: "为自己及左右相邻存活玩家各回复 1 点生命（不溢出）。",
  },
  chaos: {
    name: "混沌",
    badge: "扰乱",
    color: "#7e22ce",
    accent: "#d946ef",
    desc: "暗中令一名玩家混沌（起初未知）：出牌随机目标（含己）、出闪30%、濒死50%自救，触发1次解除。",
  },
  duel: {
    name: "决斗",
    badge: "死斗",
    color: "#be123c",
    accent: "#fb7185",
    desc: "指定一名存活目标（可被无懈）：目标起轮流打出【杀】（不吃酒且期间禁放技能），先不出者受1点直接伤害。",
  },
  harvest: {
    name: "五谷丰登",
    badge: "丰收",
    color: "#ca8a04",
    accent: "#facc15",
    desc: "不可无懈！亮出等同存活玩家数的牌，从使用者起顺时针每人挑1张（幽灵虚空与领主封锁者跳过），余牌弃置。",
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
        <path d="M17 62 22 31 40 24 58 31 63 62Z" fill="#d97706" stroke="${INK}" stroke-width="3"/>
        <path d="M28 32V18L40 10 52 18V32L40 41Z" fill="#fbbf24" stroke="${INK}" stroke-width="3"/>
        <path d="M31 22H49L45 29H35Z" fill="${INK}"/>
        <path d="M18 61V48L40 38 62 48V61L40 70Z" fill="#fff0ba" stroke="${INK}" stroke-width="3"/>
        <path d="M40 46V60M34 53H46" stroke="#b45309" stroke-width="3" stroke-linecap="round"/>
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
    case "doctor":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#d1fae5"/>
        <rect x="16" y="24" width="48" height="40" rx="10" fill="#ffffff" stroke="${INK}" stroke-width="3.4"/>
        <path d="M31 24 V17 C31 14 33 12 36 12 H44 C47 12 49 14 49 17 V24" fill="none" stroke="${INK}" stroke-width="3.2"/>
        <path d="M40 32 V56 M28 44 H52" stroke="#10b981" stroke-width="8" stroke-linecap="round"/>
        <path d="M40 32 V56 M28 44 H52" stroke="${INK}" stroke-width="2" stroke-linecap="round" opacity="0.25"/>
      </svg>`;
    case "detective":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#dbeafe"/>
        <circle cx="35" cy="36" r="17" fill="#93c5fd" stroke="${INK}" stroke-width="3.4"/>
        <circle cx="35" cy="36" r="10" fill="#eff6ff" stroke="${INK}" stroke-width="2.4"/>
        <path d="M47 48 L63 64" stroke="#92400e" stroke-width="7.5" stroke-linecap="round"/>
        <path d="M47 48 L63 64" stroke="${INK}" stroke-width="2.5" stroke-linecap="round"/>
        <ellipse cx="31" cy="32" rx="4" ry="2.2" transform="rotate(-30 31 32)" fill="#ffffff"/>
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
    case "cactus":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#dcfce7"/>
        <path d="M31 66 V24 C31 16 49 16 49 24 V66 Z" fill="#22c55e" stroke="${INK}" stroke-width="3.3"/>
        <path d="M31 44 H22 C17 44 17 30 22 30 H24 V38 H31" fill="#4ade80" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>
        <path d="M49 48 H58 C63 48 63 32 58 32 H56 V41 H49" fill="#4ade80" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>
        <path d="M25 22 L19 18 M55 22 L61 18 M25 56 L19 56 M55 56 L61 56 M40 12 V7" stroke="#ef4444" stroke-width="3" stroke-linecap="round"/>
        <circle cx="36" cy="31" r="2.6" fill="${INK}"/><circle cx="44" cy="31" r="2.6" fill="${INK}"/>
      </svg>`;
    case "madman":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#ffe4e6"/>
        <circle cx="40" cy="42" r="23" fill="#fb7185" stroke="${INK}" stroke-width="3.4"/>
        <circle cx="31" cy="37" r="7" fill="#ffffff" stroke="${INK}" stroke-width="2.6"/>
        <circle cx="49" cy="37" r="5.5" fill="#ffe066" stroke="${INK}" stroke-width="2.6"/>
        <circle cx="32" cy="37" r="2.2" fill="${INK}"/><circle cx="49" cy="37" r="2" fill="${INK}"/>
        <path d="M26 51 Q40 61 54 49" fill="none" stroke="${INK}" stroke-width="3.4" stroke-linecap="round"/>
        <path d="M22 18 L31 24 L37 14 L44 23 L54 15" fill="none" stroke="#ef4444" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>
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
    case "alchemist":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#ccfbf1"/>
        <path d="M32 14 H48 V27 L61 52 C64 60 58 67 48 67 H32 C22 67 16 60 19 52 L32 27 Z" fill="#14b8a6" stroke="${INK}" stroke-width="3.2" stroke-linejoin="round"/>
        <path d="M24 51 Q40 45 56 51 C57 59 52 63 40 63 C28 63 23 59 24 51 Z" fill="#fde047"/>
        <circle cx="35" cy="54" r="3" fill="#ffffff"/>
        <circle cx="45" cy="44" r="2.5" fill="#99f6e4"/>
        <rect x="30" y="10" width="20" height="6" rx="3" fill="#f59e0b" stroke="${INK}" stroke-width="2.4"/>
      </svg>`;
    case "bishop":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#fef3c7"/>
        <circle cx="40" cy="40" r="25" fill="#fbbf24" fill-opacity="0.32" stroke="#f59e0b" stroke-width="2.6" stroke-dasharray="5 3"/>
        <path d="M26 58 V37 C26 24 34 15 40 12 C46 15 54 24 54 37 V58 Z" fill="#ffffff" stroke="${INK}" stroke-width="3.2" stroke-linejoin="round"/>
        <path d="M40 23 V49 M30 34 H50" stroke="#d97706" stroke-width="6" stroke-linecap="round"/>
      </svg>`;
    case "emperor":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#fef08a"/>
        <path d="M16 55 L20 26 L32 37 L40 16 L48 37 L60 26 L64 55 Z" fill="#fbbf24" stroke="${INK}" stroke-width="3.3" stroke-linejoin="round"/>
        <rect x="16" y="55" width="48" height="11" rx="5" fill="#dc2626" stroke="${INK}" stroke-width="3"/>
        <circle cx="40" cy="40" r="5" fill="#ef4444" stroke="${INK}" stroke-width="2.2"/>
        <circle cx="24" cy="44" r="3.5" fill="#38bdf8" stroke="${INK}" stroke-width="1.8"/>
        <circle cx="56" cy="44" r="3.5" fill="#38bdf8" stroke="${INK}" stroke-width="1.8"/>
      </svg>`;
    case "vampire":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#ffe4e6"/>
        <path d="M16 26 L28 45 L18 64 H62 L52 45 L64 26 L49 34 L40 26 L31 34 Z" fill="#1e2540" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>
        <circle cx="40" cy="41" r="16" fill="#fda4af" stroke="${INK}" stroke-width="3"/>
        <path d="M33 48 L36 55 L39 48 M41 48 L44 55 L47 48" fill="#ffffff" stroke="${INK}" stroke-width="1.8" stroke-linejoin="round"/>
        <circle cx="34" cy="39" r="2.8" fill="#be123c"/><circle cx="46" cy="39" r="2.8" fill="#be123c"/>
      </svg>`;
    case "ghost":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#e0f2fe"/>
        <path d="M22 64 V37 C22 22 30 14 40 14 C50 14 58 22 58 37 V64 L50 57 L40 64 L30 57 Z" fill="#bae6fd" stroke="${INK}" stroke-width="3.2" stroke-linejoin="round"/>
        <ellipse cx="33" cy="36" rx="4" ry="5.5" fill="${INK}"/>
        <ellipse cx="47" cy="36" rx="4" ry="5.5" fill="${INK}"/>
        <circle cx="34" cy="34" r="1.5" fill="#ffffff"/><circle cx="48" cy="34" r="1.5" fill="#ffffff"/>
        <ellipse cx="40" cy="47" rx="5" ry="3.5" fill="#38bdf8"/>
      </svg>`;
    case "succubus":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#fce7f3"/>
        <path d="M22 28 C14 20 18 11 26 14 C28 19 29 24 31 27 M58 28 C66 20 62 11 54 14 C52 19 51 24 49 27" fill="#ec4899" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>
        <circle cx="40" cy="42" r="20" fill="#f472b6" stroke="${INK}" stroke-width="3.2"/>
        <path d="M40 35 C36 30 28 33 30 41 C32 47 40 53 40 53 C40 53 48 47 50 41 C52 33 44 30 40 35 Z" fill="#fff1f2" stroke="${INK}" stroke-width="2.4"/>
      </svg>`;
    case "thief":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#ede9fe"/>
        <circle cx="40" cy="42" r="23" fill="#4f46e5" stroke="${INK}" stroke-width="3.4"/>
        <path d="M21 35 Q40 41 59 35 L56 47 Q40 43 24 47 Z" fill="${INK}"/>
        <circle cx="33" cy="40" r="3" fill="#fde047"/><circle cx="47" cy="40" r="3" fill="#fde047"/>
        <rect x="47" y="13" width="16" height="21" rx="3" fill="#38bdf8" stroke="${INK}" stroke-width="2.6" transform="rotate(14 55 23)"/>
      </svg>`;
    case "echo":
      return `<svg viewBox="0 0 80 80" class="art-svg">
        <rect width="80" height="80" rx="14" fill="#ede9fe"/>
        <circle cx="40" cy="40" r="26" fill="none" stroke="#8b5cf6" stroke-width="3.2" stroke-dasharray="6 4"/>
        <circle cx="40" cy="40" r="18" fill="#a78bfa" stroke="${INK}" stroke-width="3.2"/>
        <path d="M31 35 Q40 27 49 35 M31 46 Q40 54 49 46" fill="none" stroke="#ffffff" stroke-width="3.4" stroke-linecap="round"/>
        <circle cx="40" cy="40" r="4" fill="#fde047" stroke="${INK}" stroke-width="2"/>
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
    case "savage_assault":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M14 48 C14 31 24 22 40 22 C50 22 54 31 50 48 Z" fill="#f59e0b" stroke="${INK}" stroke-width="3.2" stroke-linejoin="round"/>
        <path d="M19 36 C12 31 11 21 18 16 C21 21 21 27 25 30" fill="none" stroke="#fef08a" stroke-width="5.5" stroke-linecap="round"/>
        <path d="M19 36 C12 31 11 21 18 16 C21 21 21 27 25 30" fill="none" stroke="${INK}" stroke-width="2.4" stroke-linecap="round"/>
        <circle cx="33" cy="34" r="3" fill="${INK}"/>
      </svg>`;
    case "arrow_barrage":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M14 28 L34 10 M24 42 L48 18 M34 54 L54 34" stroke="#0284c7" stroke-width="4.5" stroke-linecap="round"/>
        <polygon points="12,30 22,29 14,21" fill="#ffc312" stroke="${INK}" stroke-width="2"/>
        <polygon points="22,44 32,43 24,35" fill="#ffc312" stroke="${INK}" stroke-width="2"/>
        <polygon points="32,56 42,55 34,47" fill="#ffc312" stroke="${INK}" stroke-width="2"/>
      </svg>`;
    case "nullify":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <circle cx="32" cy="32" r="21" fill="#22d3ee" stroke="${INK}" stroke-width="3.2"/>
        <path d="M22 25 C28 19 36 19 42 25 C39 34 25 30 22 39 C28 45 36 45 42 39" fill="none" stroke="#ffffff" stroke-width="4" stroke-linecap="round"/>
      </svg>`;
    case "ex_nihilo":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <rect x="14" y="18" width="22" height="30" rx="5" fill="#60a5fa" stroke="${INK}" stroke-width="3" transform="rotate(-8 25 33)"/>
        <rect x="28" y="15" width="22" height="30" rx="5" fill="#fde047" stroke="${INK}" stroke-width="3" transform="rotate(8 39 30)"/>
        <path d="M39 24 V34 M34 29 H44" stroke="${INK}" stroke-width="3.2" stroke-linecap="round"/>
      </svg>`;
    case "swap_hand":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M14 24 H46 L38 16 M50 40 H18 L26 48" fill="none" stroke="#7c3aed" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M14 24 H46 L38 16 M50 40 H18 L26 48" fill="none" stroke="${INK}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`;
    case "imperial_edict":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <rect x="13" y="18" width="38" height="28" rx="6" fill="#fbbf24" stroke="${INK}" stroke-width="3.2"/>
        <path d="M21 27 H43 M21 37 H37" stroke="${INK}" stroke-width="3.2" stroke-linecap="round"/>
        <circle cx="43" cy="37" r="4" fill="#ef4444" stroke="${INK}" stroke-width="2"/>
      </svg>`;
    case "borrow_arrows":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M12 42 H52 L45 52 H19 Z" fill="#b45309" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>
        <path d="M22 42 L18 20 M32 42 V16 M42 42 L46 20" stroke="#38bdf8" stroke-width="3.5" stroke-linecap="round"/>
        <path d="M10 54 Q32 48 54 54" fill="none" stroke="#0284c7" stroke-width="3" stroke-linecap="round"/>
      </svg>`;
    case "miracle_heal":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <circle cx="32" cy="32" r="20" fill="#a7f3d0" stroke="${INK}" stroke-width="3"/>
        <path d="M32 20 V44 M20 32 H44" stroke="#059669" stroke-width="7.5" stroke-linecap="round"/>
        <polygon points="48,14 50,19 55,19 51,22 53,27 48,24 43,27 45,22 41,19 46,19" fill="#fde047" stroke="${INK}" stroke-width="1.6"/>
      </svg>`;
    case "purify":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M32 10 L38 25 L54 32 L38 39 L32 54 L26 39 L10 32 L26 25 Z" fill="#2dd4bf" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>
        <circle cx="32" cy="32" r="6" fill="#ffffff"/>
      </svg>`;
    case "anti_heal":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M32 18 C20 13 12 24 14 36 C17 47 32 55 32 55 C32 55 47 47 50 36 C52 24 44 13 32 18 Z" fill="#fed7aa" stroke="${INK}" stroke-width="3"/>
        <circle cx="32" cy="34" r="16" fill="none" stroke="#ef4444" stroke-width="4.5"/>
        <path d="M21 23 L43 45" stroke="#ef4444" stroke-width="4.5" stroke-linecap="round"/>
      </svg>`;
    case "poison":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M26 11 H38 V18 L48 34 C51 44 45 53 32 53 C19 53 13 44 16 34 L26 18 Z" fill="#c084fc" stroke="${INK}" stroke-width="3.2" stroke-linejoin="round"/>
        <circle cx="28" cy="39" r="3.5" fill="#4ade80"/><circle cx="38" cy="35" r="2.5" fill="#4ade80"/>
        <rect x="27" y="7" width="10" height="5" rx="2" fill="#64748b" stroke="${INK}" stroke-width="2"/>
      </svg>`;
    case "peach_garden":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M20 26 C14 23 10 29 12 36 C14 43 22 47 22 47 C22 47 30 43 32 36 C34 29 28 23 20 26 Z" fill="#ff5ca8" stroke="${INK}" stroke-width="2.8"/>
        <path d="M44 26 C36 23 30 29 32 36 C34 43 42 47 42 47 C42 47 50 43 52 36 C54 29 50 23 44 26 Z" fill="#4ade80" stroke="${INK}" stroke-width="2.8"/>
        <path d="M32 14 C24 10 19 17 21 25 C23 32 32 37 32 37 C32 37 41 32 43 25 C45 17 40 10 32 14 Z" fill="#f472b6" stroke="${INK}" stroke-width="2.8"/>
      </svg>`;
    case "chaos":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <circle cx="32" cy="32" r="21" fill="#e879f9" stroke="${INK}" stroke-width="3.2"/>
        <path d="M32 32 C32 25 40 25 40 32 C40 42 22 43 21 30 C20 18 37 14 46 24" fill="none" stroke="${INK}" stroke-width="3.6" stroke-linecap="round"/>
      </svg>`;
    case "duel":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <path d="M14 50 L48 16" stroke="#fb7185" stroke-width="5.5" stroke-linecap="round"/>
        <path d="M50 50 L16 16" stroke="#ff4d4f" stroke-width="5.5" stroke-linecap="round"/>
        <path d="M14 50 L48 16 M50 50 L16 16" stroke="${INK}" stroke-width="2" stroke-linecap="round"/>
        <path d="M12 42 L22 52 M42 52 L52 42" stroke="#ffc312" stroke-width="4.2" stroke-linecap="round"/>
      </svg>`;
    case "harvest":
      return `<svg viewBox="0 0 64 64" class="card-svg">
        <rect x="12" y="24" width="40" height="24" rx="7" fill="#facc15" stroke="${INK}" stroke-width="3.2"/>
        <path d="M22 24 C22 14 42 14 42 24" fill="#fde047" stroke="${INK}" stroke-width="3"/>
        <path d="M20 34 H44 M25 41 H39" stroke="#92400e" stroke-width="3.2" stroke-linecap="round"/>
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

const CARDS_KEYS = new Set([
  "strike", "dodge", "slash", "peach", "wine", "crossbow", "steal", "dismantle",
  "savage_assault", "arrow_barrage", "nullify", "ex_nihilo", "swap_hand",
  "imperial_edict", "borrow_arrows", "miracle_heal", "purify", "anti_heal",
  "poison", "peach_garden", "chaos", "duel", "harvest",
]);
const ROLES_KEYS = new Set([
  "mom", "guard", "loyalist", "cowboy", "knight", "doctor", "detective",
  "alchemist", "bishop", "emperor",
  "killer", "assassin", "lord", "undead", "reaper", "cactus", "madman",
  "vampire", "ghost", "succubus", "thief",
  "demon", "bounty", "trickster", "echo",
]);

export class Spring1D {
  constructor(value = 0, stiffness = 210, damping = 15) {
    this.value = value;
    this.target = value;
    this.vel = 0;
    this.stiffness = stiffness;
    this.damping = damping;
  }

  impulse(dv) {
    this.vel += dv;
  }

  step(dt) {
    const clamped = Math.min(0.05, Math.max(0.001, dt));
    const force = -this.stiffness * (this.value - this.target) - this.damping * this.vel;
    this.vel += force * clamped;
    this.value += this.vel * clamped;
    return this.value;
  }

  isSettled() {
    return Math.abs(this.value - this.target) < 0.002 && Math.abs(this.vel) < 0.002;
  }
}

let _cachedFeltUrl = null;
let _cachedPaperUrl = null;
let _lastSurfaceQuality = null;

export function initSurfaceTextures(quality = "high") {
  if (typeof document === "undefined") return;
  if (_lastSurfaceQuality === quality) return;
  _lastSurfaceQuality = quality;
  const root = document.documentElement;
  if (quality === "low") {
    root.style.setProperty("--felt-noise-img", "none");
    root.style.setProperty("--paper-grain-img", "none");
    return;
  }
  if (!_cachedFeltUrl) {
    try {
      const c = document.createElement("canvas");
      c.width = 96;
      c.height = 96;
      const g = c.getContext("2d");
      const img = g.createImageData(96, 96);
      let seed = 1337;
      const rand = () => {
        seed = (seed * 1664525 + 1013904223) >>> 0;
        return seed / 4294967296;
      };
      for (let i = 0; i < img.data.length; i += 4) {
        const n = rand();
        const isWarm = n > 0.55;
        img.data[i] = isWarm ? 255 : 22;
        img.data[i + 1] = isWarm ? 250 : 48;
        img.data[i + 2] = isWarm ? 210 : 88;
        img.data[i + 3] = Math.floor(n * 18);
      }
      g.putImageData(img, 0, 0);
      // Subtle woven grass tufts
      g.strokeStyle = "rgba(255, 250, 214, 0.08)";
      g.lineWidth = 1;
      for (let k = 0; k < 22; k++) {
        const x = rand() * 90;
        const y = rand() * 90;
        g.beginPath();
        g.moveTo(x, y);
        g.lineTo(x + (rand() - 0.5) * 4, y - 4);
        g.stroke();
      }
      _cachedFeltUrl = `url("${c.toDataURL("image/png")}")`;
    } catch (_) {
      _cachedFeltUrl = "none";
    }
  }
  if (!_cachedPaperUrl) {
    try {
      const c2 = document.createElement("canvas");
      c2.width = 80;
      c2.height = 80;
      const g2 = c2.getContext("2d");
      const img2 = g2.createImageData(80, 80);
      let s2 = 7919;
      const r2 = () => {
        s2 = (s2 * 1664525 + 1013904223) >>> 0;
        return s2 / 4294967296;
      };
      for (let i = 0; i < img2.data.length; i += 4) {
        const n = r2();
        img2.data[i] = n > 0.5 ? 255 : 46;
        img2.data[i + 1] = n > 0.5 ? 248 : 58;
        img2.data[i + 2] = n > 0.5 ? 232 : 96;
        img2.data[i + 3] = Math.floor(n * 9);
      }
      g2.putImageData(img2, 0, 0);
      _cachedPaperUrl = `url("${c2.toDataURL("image/png")}")`;
    } catch (_) {
      _cachedPaperUrl = "none";
    }
  }
  root.style.setProperty("--felt-noise-img", _cachedFeltUrl);
  root.style.setProperty("--paper-grain-img", _cachedPaperUrl);
}

export class VFXCanvas {
  constructor(canvasEl, getSeatPosFn, options = {}) {
    this.canvas = canvasEl;
    this.ctx = canvasEl.getContext("2d");
    this.getSeatPos = getSeatPosFn;
    this.isAndroid = Boolean(options.isAndroid);
    this.quality = this.isAndroid ? "medium" : "high";
    this.fpsLimit = 0;
    this.shakeIntensity = 1.0;
    this.effects = [];
    this.particles = [];
    this.motes = [];
    this.seatSprings = new Map();
    this.currentTurnSeat = null;
    this.raf = null;
    this.lastFrameTime = 0;
    this.lastSpringTime = 0;
    this.hitStopUntil = 0;
    this.tableActive = false;
    this._timers = new Set();

    this._resize = this._resize.bind(this);
    this._loop = this._loop.bind(this);
    window.addEventListener("resize", this._resize);
    this._resize();
    this._initAmbientMotes();
  }

  _initAmbientMotes() {
    this.motes = [];
    const count = 16;
    for (let i = 0; i < count; i++) {
      this.motes.push({
        u: Math.random(),
        v: Math.random(),
        r: 2 + Math.random() * 2.5,
        speed: 0.008 + Math.random() * 0.015,
        phase: Math.random() * Math.PI * 2,
      });
    }
  }

  applyGraphicsSettings({ quality, fpsLimit, shakeIntensity }) {
    if (quality) this.quality = quality;
    this.fpsLimit = Number(fpsLimit || 0);
    this.shakeIntensity = Math.max(0, Math.min(1, Number(shakeIntensity ?? 100) / 100));
    this._resize();
    if (this.quality === "low") {
      document.querySelectorAll("[data-seat-pod]").forEach((pod) => {
        pod.style.removeProperty("--sp-x");
        pod.style.removeProperty("--sp-rot");
        pod.style.removeProperty("--sp-sx");
        pod.style.removeProperty("--sp-sy");
        pod.style.removeProperty("--sp-lag-x");
      });
    } else if (this.tableActive) {
      this.ensureRunning();
    }
  }

  _later(fn, delayMs) {
    const id = setTimeout(() => {
      this._timers.delete(id);
      if (this.tableActive) fn();
    }, delayMs);
    this._timers.add(id);
    return id;
  }

  setTableActive(active, currentSeat = null) {
    this.tableActive = Boolean(active);
    this.currentTurnSeat = currentSeat;
    if (!this.tableActive) {
      for (const id of this._timers) clearTimeout(id);
      this._timers.clear();
      this.effects = [];
      this.particles = [];
      if (this.raf) {
        cancelAnimationFrame(this.raf);
        this.raf = null;
      }
      return;
    }
    if (this.quality !== "low") {
      this.ensureRunning();
    }
  }

  triggerSeatSpring(seat, strength = 1.0) {
    if (!seat || this.quality === "low") return;
    let sp = this.seatSprings.get(seat);
    if (!sp) {
      sp = {
        x: new Spring1D(0, 220, 12),
        rot: new Spring1D(0, 180, 11),
        sx: new Spring1D(1, 260, 14),
        lagX: new Spring1D(0, 130, 10),
      };
      this.seatSprings.set(seat, sp);
    }
    const dir = Math.random() > 0.5 ? 1 : -1;
    sp.x.impulse(dir * 75 * strength);
    sp.rot.impulse(dir * 42 * strength);
    sp.sx.impulse(1.65 * strength);
    sp.lagX.impulse(-dir * 52 * strength);
    this.ensureRunning();
  }

  ensureRunning() {
    if (!this.raf) {
      this._resize();
      this.raf = requestAnimationFrame(this._loop);
    }
  }

  triggerHitStop(durationMs = 65) {
    if (this.quality === "low") return;
    const until = performance.now() + durationMs;
    if (until > this.hitStopUntil) {
      this.hitStopUntil = until;
    }
  }

  _scaledCount(base) {
    const qMult = this.quality === "low" ? 0.4 : this.quality === "medium" ? 0.72 : 1.0;
    const platMult = this.isAndroid ? 0.75 : 1.0;
    return Math.max(3, Math.round(base * qMult * platMult));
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
    const qMax = this.quality === "low" ? 1.15 : this.quality === "medium" ? 1.5 : 2;
    const maxDpr = this.isAndroid ? Math.min(qMax, 1.65) : qMax;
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

    if (evt.type === "card_strike") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      const color = "#ff4757";
      this.effects.push({ kind: "projectile", from, to, color, start: now, duration: 540 });
      this._later(() => {
        this._spawnToonBurst(to, color, "diamond", 10, 175, 13, 560);
        this._spawnToonBurst(to, "#ffffff", "puff", 6, 105, 16, 480);
        this.ensureRunning();
      }, 420);
    } else if (evt.type === "card_crossbow") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      const count = Math.min(5, evt.count || 2);
      for (let i = 0; i < count; i++) {
        this.effects.push({ kind: "projectile", from, to, color: "#ef4444", start: now + i * 110, duration: 420 });
      }
      this._later(() => {
        this._spawnToonBurst(to, "#ef4444", "diamond", 14, 190, 14, 620);
        this.ensureRunning();
      }, 360);
    } else if (evt.type === "card_slash") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      const color = "#ffb800";
      this.triggerHitStop(75);
      this.effects.push({ kind: "comic_slash", from, to, color, start: now, duration: 680 });
      this._later(() => {
        this._spawnToonBurst(to, color, "star", 12, 200, 16, 660);
        this._spawnToonBurst(to, "#fff3c4", "puff", 7, 130, 17, 560);
        this.ensureRunning();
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
    } else if (evt.type === "skill_lord") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      const color = "#be123c";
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
    } else if (evt.type === "damage" && evt.damage_kind === "loyalist_skill") {
      const origin = pos(evt.source_seat);
      const target = pos(evt.target_seat);
      this.effects.push({ kind: "projectile", from: origin, to: target, color: "#ffc312", start: now, duration: 300 });
      this.effects.push({ kind: "shockwave", at: target, color: "#ffe066", start: now + 220, duration: 620 });
    } else if (evt.type === "skill_demon" || evt.type === "duel_resolved") {
      const center = { x: this.width / 2, y: this.height / 2 };
      this.effects.push({ kind: "shockwave", at: center, color: "#9c51ff", start: now, duration: 820 });
      this._spawnToonBurst(center, "#c084fc", "star", 14, 200, 16, 720);
    } else if (evt.type === "card_savage_assault" || evt.type === "card_arrow_barrage") {
      const origin = pos(evt.source_seat);
      const color = evt.type === "card_savage_assault" ? "#f59e0b" : "#38bdf8";
      this.effects.push({ kind: "shockwave", at: origin, color, start: now, duration: 880 });
      this._spawnToonBurst(origin, color, "star", 16, 230, 16, 720);
    } else if (evt.type === "skill_doctor") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      this.effects.push({ kind: "beam", from, to, color: "#10b981", start: now, duration: 820 });
      this.effects.push({ kind: "heal", at: to, color: "#34d399", start: now + 100, duration: 860 });
      this._spawnToonBurst(to, "#34d399", "star", 14, 140, 16, 740);
    } else if (evt.type === "skill_detective") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      this.effects.push({ kind: "beam", from, to, color: "#60a5fa", start: now, duration: 760 });
      this._spawnToonBurst(to, "#93c5fd", "diamond", 10, 140, 14, 640);
    } else if (evt.type === "skill_assassin_hit") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      this.triggerHitStop(85);
      this.effects.push({ kind: "beam", from, to, color: "#ff2e4c", start: now, duration: 480 });
      this.effects.push({ kind: "shockwave", at: to, color: "#ff2e4c", start: now + 90, duration: 640 });
      this._spawnToonBurst(to, "#ff2e4c", "star", 16, 220, 16, 720);
      this._spawnToonBurst(to, "#1e2540", "puff", 7, 120, 14, 540);
    } else if (evt.type === "skill_assassin_miss") {
      const at = pos(evt.source_seat);
      this._spawnToonBurst(at, "#cbd5e1", "puff", 8, 110, 14, 520);
    } else if (evt.type === "skill_reaper") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      this.triggerHitStop(80);
      this.effects.push({ kind: "comic_slash", from, to, color: "#7e22ce", start: now, duration: 720 });
      this.effects.push({ kind: "ring", at: to, color: "#1e1b4b", start: now + 80, duration: 680 });
      this._spawnToonBurst(to, "#3b0764", "puff", 12, 165, 18, 680);
      this._spawnToonBurst(to, "#c084fc", "star", 10, 195, 14, 640);
    } else if (evt.type === "mom_passive_revive") {
      const at = pos(evt.seat);
      this.effects.push({ kind: "heal", at, color: "#2ed573", start: now, duration: 920 });
      this.effects.push({ kind: "shockwave", at, color: "#ffc312", start: now, duration: 780 });
      this._spawnToonBurst(at, "#2ed573", "star", 14, 150, 16, 760);
    } else if (evt.type === "skill_lock_cancelled") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      this.effects.push({ kind: "beam", from, to, color: "#38bdf8", start: now, duration: 640 });
      this._spawnToonBurst(from, "#38bdf8", "star", 9, 130, 13, 580);
      this._spawnToonBurst(to, "#38bdf8", "star", 9, 130, 13, 580);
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
    } else if (evt.type === "skill_cactus") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      this.effects.push({ kind: "ring", at: from, color: "#22c55e", start: now, duration: 640 });
      if (evt.target_seat) {
        this.effects.push({ kind: "projectile", from, to, color: "#ef4444", start: now + 90, duration: 480 });
      }
      this._spawnToonBurst(from, "#4ade80", "star", 10, 140, 14, 620);
    } else if (evt.type === "skill_madman") {
      const at = pos(evt.seat);
      this.effects.push({ kind: "ring", at, color: "#fb7185", start: now, duration: 640 });
      this._spawnToonBurst(at, "#fb7185", "diamond", 12, 150, 14, 620);
    } else if (evt.type === "card_nullify" || evt.type === "card_borrow_arrows" || evt.type === "borrow_arrows_gain" || evt.type === "card_purify") {
      const at = pos(evt.seat);
      this.effects.push({ kind: "ring", at, color: "#2dd4bf", start: now, duration: 660 });
      this._spawnToonBurst(at, "#22d3ee", "star", 10, 130, 14, 600);
    } else if (evt.type === "card_ex_nihilo" || evt.type === "card_imperial_edict") {
      const at = pos(evt.source_seat);
      this.effects.push({ kind: "shockwave", at, color: "#fbbf24", start: now, duration: 760 });
      this._spawnToonBurst(at, "#60a5fa", "star", 12, 160, 15, 640);
    } else if (evt.type === "card_swap_hand") {
      const from = pos(evt.source_seat);
      const to = pos(evt.target_seat);
      this.effects.push({ kind: "beam", from, to, color: "#a78bfa", start: now, duration: 700 });
      this._spawnToonBurst(to, "#a78bfa", "diamond", 10, 140, 14, 620);
    } else if (evt.type === "card_miracle_heal" || evt.type === "card_peach_garden") {
      const at = pos(evt.target_seat || evt.source_seat);
      this.effects.push({ kind: "heal", at, color: "#34d399", start: now, duration: 760 });
      this._spawnToonBurst(at, "#34d399", "star", 12, 130, 14, 660);
    } else if (evt.type === "card_anti_heal" || evt.type === "poison_damage" || evt.type === "undead_immortal") {
      const at = pos(evt.target_seat || evt.seat);
      this.effects.push({ kind: "ring", at, color: "#a855f7", start: now, duration: 720 });
      this._spawnToonBurst(at, "#c084fc", "puff", 10, 120, 15, 580);
    } else if (evt.type === "card_poison" || evt.type === "card_chaos" || evt.type === "chaos_triggered") {
      const at = pos(evt.source_seat || evt.seat);
      if (evt.type === "chaos_triggered") {
        this.effects.push({ kind: "ring", at, color: "#c026d3", start: now, duration: 640 });
      }
      this._spawnToonBurst(at, "#d946ef", evt.type === "chaos_triggered" ? "star" : "puff", 10, 130, 14, 560);
    }

    if ((this.effects.length > 0 || this.particles.length > 0) && !this.raf) {
      this._resize();
      this.raf = requestAnimationFrame(this._loop);
    }
  }

  triggerFireworks() {
    if (!this.canvas || !this.width || !this.height) return;
    const palette = ["#ffc312", "#ff4757", "#2ed573", "#38bdf8", "#a855f7", "#ff5ca8"];
    const waves = this.quality === "low" ? 4 : 8;
    for (let i = 0; i < waves; i++) {
      this._later(() => {
        if (!this.tableActive || !this.width || !this.height) return;
        const pt = {
          x: this.width * (0.18 + Math.random() * 0.64),
          y: this.height * (0.16 + Math.random() * 0.44),
        };
        const col = palette[i % palette.length];
        const col2 = palette[(i + 2) % palette.length];
        const now = performance.now();
        this.effects.push({ kind: "shockwave", at: pt, color: col, start: now, duration: 860 });
        this._spawnToonBurst(pt, col, "star", 16, 235, 16, 980);
        this._spawnToonBurst(pt, col2, "diamond", 10, 160, 13, 860);
        if (!this.raf) {
          this._resize();
          this.raf = requestAnimationFrame(this._loop);
        }
      }, i * 240);
    }
  }

  _drawAmbientLife(ctx, now) {
    if (this.quality === "low" || !this.tableActive || !this.width || !this.height) return;
    const sec = now * 0.001;

    // 0. Drifting soft cloud shadows & warm sunlight shift (depth & warm/cool contrast)
    ctx.save();
    for (let c = 0; c < 3; c++) {
      const u = ((0.18 + c * 0.36 + sec * (0.012 + c * 0.004)) % 1.4) - 0.2;
      const v = 0.25 + c * 0.24 + Math.sin(sec * 0.25 + c) * 0.04;
      const rx = this.width * (0.18 + c * 0.04);
      const ry = this.height * (0.13 + c * 0.03);
      const grad = ctx.createRadialGradient(u * this.width, v * this.height, rx * 0.12, u * this.width, v * this.height, rx);
      grad.addColorStop(0, "rgba(22, 42, 82, 0.14)");
      grad.addColorStop(1, "rgba(22, 42, 82, 0)");
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.ellipse(u * this.width, v * this.height, rx, ry, -0.25, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();

    // 1. Soft breathing glow ripple beneath active turn player
    if (this.currentTurnSeat) {
      const tp = this.getSeatPos(this.currentTurnSeat);
      if (tp) {
        const pulse = (sec * 0.75) % 1;
        ctx.save();
        ctx.strokeStyle = `rgba(255, 195, 18, ${(1 - pulse) * 0.55})`;
        ctx.lineWidth = 4;
        ctx.beginPath();
        ctx.ellipse(tp.x, tp.y + 34, 72 + pulse * 36, 22 + pulse * 12, 0, 0, Math.PI * 2);
        ctx.stroke();
        ctx.restore();
      }
    }

    // 2. Corner cartoon swaying foliage & festive pennants (sinusoidal wind field)
    const drawCornerLeafCluster = (ox, oy, flipX) => {
      ctx.save();
      ctx.translate(ox, oy);
      ctx.scale(flipX, 1);
      for (let i = 0; i < 3; i++) {
        const sway = Math.sin(sec * 1.9 + i * 0.9 + ox * 0.01) * 0.09;
        ctx.save();
        ctx.rotate(-0.35 + i * 0.36 + sway);
        ctx.fillStyle = i % 2 === 0 ? "#2ed573" : "#6ce082";
        ctx.strokeStyle = INK;
        ctx.lineWidth = 2.4;
        ctx.beginPath();
        ctx.ellipse(18, 0, 20, 9, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();
        ctx.restore();
      }
      ctx.restore();
    };
    drawCornerLeafCluster(18, 18, 1);
    drawCornerLeafCluster(this.width - 18, 18, -1);

    // 3. Drifting floating warm dust motes (high quality renders more motes)
    const moteLimit = this.quality === "high" ? this.motes.length : Math.min(7, this.motes.length);
    ctx.save();
    for (let i = 0; i < moteLimit; i++) {
      const m = this.motes[i];
      const mx = ((m.u + Math.sin(sec * 0.4 + m.phase) * 0.04) * this.width);
      const my = (((m.v - sec * m.speed) % 1 + 1) % 1) * this.height;
      const alpha = 0.24 + 0.22 * Math.sin(sec * 2.1 + m.phase);
      ctx.fillStyle = `rgba(255, 249, 214, ${alpha.toFixed(2)})`;
      ctx.beginPath();
      ctx.arc(mx, my, m.r, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  _stepSeatSprings(now) {
    const dt = this.lastSpringTime ? Math.min(0.05, (now - this.lastSpringTime) / 1000) : 0.016;
    this.lastSpringTime = now;
    if (this.quality === "low" || this.seatSprings.size === 0) return;

    for (const [seat, sp] of this.seatSprings.entries()) {
      const x = sp.x.step(dt);
      const rot = sp.rot.step(dt);
      const sx = sp.sx.step(dt);
      const sy = 2 - sx; // volume-preserving squash & stretch
      const lagX = sp.lagX.step(dt);

      const pod = document.querySelector(`[data-seat-pod="${seat}"]`);
      if (pod) {
        pod.style.setProperty("--sp-x", `${x.toFixed(2)}px`);
        pod.style.setProperty("--sp-rot", `${(rot * 0.14).toFixed(2)}deg`);
        pod.style.setProperty("--sp-sx", sx.toFixed(3));
        pod.style.setProperty("--sp-sy", Math.max(0.84, sy).toFixed(3));
        pod.style.setProperty("--sp-lag-x", `${(lagX * 0.45).toFixed(2)}px`);
      }

      if (sp.x.isSettled() && sp.rot.isSettled() && sp.sx.isSettled() && sp.lagX.isSettled()) {
        if (pod) {
          pod.style.removeProperty("--sp-x");
          pod.style.removeProperty("--sp-rot");
          pod.style.removeProperty("--sp-sx");
          pod.style.removeProperty("--sp-sy");
          pod.style.removeProperty("--sp-lag-x");
        }
        this.seatSprings.delete(seat);
      }
    }
  }

  _loop(now) {
    if (this.fpsLimit > 0 && this.lastFrameTime) {
      const minDelta = 1000 / this.fpsLimit;
      if (now - this.lastFrameTime < minDelta - 1) {
        this.raf = requestAnimationFrame(this._loop);
        return;
      }
    }
    this.lastFrameTime = now;

    if (now < this.hitStopUntil) {
      this.raf = requestAnimationFrame(this._loop);
      return;
    }

    this._stepSeatSprings(now);

    const ctx = this.ctx;
    ctx.clearRect(0, 0, this.width, this.height);

    this._drawAmbientLife(ctx, now);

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

    const keepRunning =
      this.effects.length > 0 ||
      this.particles.length > 0 ||
      this.seatSprings.size > 0 ||
      (this.tableActive && this.quality !== "low");

    if (keepRunning) {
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

"""Core constants, 17 role definitions, 21 card types, and configurable room settings."""

from dataclasses import dataclass, field
from typing import Any, Dict, List

ROLES: Dict[str, Dict[str, str]] = {
    "mom": {
        "id": "mom",
        "name": "妈妈",
        "faction": "mom",
        "faction_name": "妈妈阵营",
        "skill_name": "无技能",
        "description": "没有主动技能，可进入濒死并被【桃】救活。妈妈死亡且杀手阵营仍有成员存活时，杀手阵营获胜。",
    },
    "guard": {
        "id": "guard",
        "name": "守卫",
        "faction": "mom",
        "faction_name": "妈妈阵营",
        "skill_name": "生命转移",
        "description": "使用后身份暴露：将自身1点至全部生命值转移给其他存活玩家（可超过目标初始血量上限，全转则会令自己进入濒死）。",
    },
    "loyalist": {
        "id": "loyalist",
        "name": "忠臣",
        "faction": "mom",
        "faction_name": "妈妈阵营",
        "skill_name": "忠烈自爆",
        "description": "使用后身份暴露并立即自杀进入濒死，对圆桌左右相邻的存活玩家造成不可闪避伤害（伤害可在开局前设置）。",
    },
    "cowboy": {
        "id": "cowboy",
        "name": "牛仔",
        "faction": "mom",
        "faction_name": "妈妈阵营",
        "skill_name": "午时已到",
        "description": "整局限1次，使用后暴露身份并锁定一名存活玩家开始蓄力（第1轮1点，每次回到牛仔回合+1，上限为目标当前血量）。蓄力期间无法抽牌或出牌，随时可开枪造成当前蓄力点数的不可闪避伤害；双方濒死或死亡则蓄力中断。",
    },
    "knight": {
        "id": "knight",
        "name": "骑士",
        "faction": "mom",
        "faction_name": "妈妈阵营",
        "skill_name": "骑士决斗",
        "description": "整局限1次，使用后暴露身份并选择一名存活玩家发起决斗：在骑士或目标任意一方进入濒死或死亡前，该目标只能对骑士或自己出牌/发动技能。",
    },
    "doctor": {
        "id": "doctor",
        "name": "医生",
        "faction": "mom",
        "faction_name": "妈妈阵营",
        "skill_name": "起死回生",
        "description": "整局限1次，使用后暴露身份，选择任意一名已出局或濒死的玩家将其复活（恢复开局设定血量并保留原手牌；亡灵复活上限按规则调整）。",
    },
    "detective": {
        "id": "detective",
        "name": "侦探",
        "faction": "mom",
        "faction_name": "妈妈阵营",
        "skill_name": "真相大白",
        "description": "整局限1次，使用后暴露身份，主动选择一名未公开身份的存活或濒死玩家，将其真实身份公布于众。",
    },
    "killer": {
        "id": "killer",
        "name": "杀手",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "暗杀",
        "description": "整局限1次，使用后暴露身份，对任意存活玩家造成1点伤害并同时扣除其1点最大生命值（最低减至1；能否被【闪】躲避取决于房主设置）。",
    },
    "assassin": {
        "id": "assassin",
        "name": "刺客",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "精准刺杀",
        "description": "整局限1次，使用后暴露身份并猜测一名未公开玩家的职业：猜对令其降至1血（1血直接出局，亡灵进濒死）；猜错仅暴露身份且技能失效。",
    },
    "lord": {
        "id": "lord",
        "name": "领主",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "威压封锁",
        "description": "整局限1次，使用后暴露身份并封锁一名存活玩家：若目标尚未结束当前行动或不在其回合，立即禁闪禁自救禁技能并持续至其下回合结束；若目标本回合已行动，则推迟到其下个回合全程生效。",
    },
    "undead": {
        "id": "undead",
        "name": "亡灵",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "亡灵不灭",
        "description": "被动技能：进入濒死不会自然超时出局，仅能被【斩】杀死（且亡灵濒死时仍可用【闪】躲避【斩】，技能无法杀死濒死亡灵）；1轮内复活保持原上限并按复活血量恢复，超过1轮将暴露身份并显示【不灭】，此后复活上限缩减并直接回满。",
    },
    "reaper": {
        "id": "reaper",
        "name": "死神",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "灵魂收割",
        "description": "整局限1次，使用后暴露身份，直接收割一名当前仅剩1滴血的存活玩家使其强制死亡出局（对亡灵则令其进入濒死态）。",
    },
    "cactus": {
        "id": "cactus",
        "name": "仙人掌",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "尖刺反伤",
        "description": "受到非锁定/裁决类伤害（如杀、斩、杀手/忠臣技能、群体锦囊）时，可暴露身份无效本次伤害并对出牌者造成1点不可闪避伤害；每过2个自己回合重置冷却。",
    },
    "madman": {
        "id": "madman",
        "name": "疯子",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "疯狂抽牌",
        "description": "使用后暴露身份，扣除自身1点生命值并随机抽取2张牌（1血时也可发动并进入濒死自救）；有1回合间隔冷却。",
    },
    "demon": {
        "id": "demon",
        "name": "恶魔之子",
        "faction": "demon",
        "faction_name": "恶魔阵营",
        "skill_name": "生死单挑",
        "description": "使用后身份暴露，随时选择一名存活玩家进行一局剪刀石头布（平局重猜）；败者直接死亡且无法自救。",
    },
    "bounty": {
        "id": "bounty",
        "name": "赏金猎人",
        "faction": "third",
        "faction_name": "赏金中立",
        "skill_name": "阵营契约",
        "description": "开局查看任意玩家身份后自动加入其所属真实阵营；若赏金猎人血量降至1点，将立即暴露身份并永久退出阵营转为独狼（仅剩自己存活时独自获胜）。",
    },
    "trickster": {
        "id": "trickster",
        "name": "欺诈师",
        "faction": "trickster",
        "faction_name": "欺诈阵营",
        "skill_name": "身份伪装",
        "description": "独立第三阵营，仅剩自己存活时独自获胜；开局被他人查看身份时，会伪装成与查看者同阵营的非查看者本人随机身份。",
    },
}

CLASSIC_ROLE_ORDER = ["mom", "guard", "loyalist", "killer", "assassin", "demon"]
ROLE_ORDER = list(CLASSIC_ROLE_ORDER)

ALL_ROLE_ORDER = [
    "mom",
    "guard",
    "loyalist",
    "cowboy",
    "knight",
    "doctor",
    "detective",
    "killer",
    "assassin",
    "lord",
    "undead",
    "reaper",
    "cactus",
    "madman",
    "demon",
    "bounty",
    "trickster",
]

MOM_POOL_ROLES = ["mom", "guard", "loyalist", "cowboy", "knight", "doctor", "detective"]
KILLER_POOL_ROLES = ["killer", "assassin", "lord", "undead", "reaper", "cactus", "madman"]
THIRD_FACTION_ROLES = ["demon", "bounty", "trickster"]
INDEPENDENT_WIN_FACTIONS = {"demon", "trickster", "bounty_solo", "third"}

FACTION_NAMES = {
    "mom": "妈妈阵营",
    "killer": "杀手阵营",
    "demon": "恶魔阵营",
    "trickster": "欺诈阵营",
    "bounty_solo": "独狼赏金猎人",
    "third": "中立第三阵营",
}

CARDS: Dict[str, Dict[str, str]] = {
    "strike": {
        "id": "strike",
        "name": "杀",
        "description": "对场上任意一名存活玩家造成1点伤害，目标可使用【闪】抵消。",
    },
    "dodge": {
        "id": "dodge",
        "name": "闪",
        "description": "受到【杀】、可闪避技能或（亡灵濒死时）受到【斩】时打出，抵消本次伤害。",
    },
    "slash": {
        "id": "slash",
        "name": "斩",
        "description": "对任意存活玩家造成1点不可闪避伤害；也可对濒死状态的【亡灵】使用（亡灵可用【闪】躲避）将其彻底击杀。",
    },
    "peach": {
        "id": "peach",
        "name": "桃",
        "description": "出牌阶段回复存活玩家1点生命；或救活一名濒死玩家；或濒死瞬间自救。",
    },
    "wine": {
        "id": "wine",
        "name": "酒",
        "description": "出牌阶段饮用，仅强化下一次【杀】（或诸葛连弩首张【杀】），使其伤害+1且须打出2张【闪】方可躲避（可保留至下回合，不强化斩或技能）；或濒死瞬间仅用于自己自救回1血。",
    },
    "crossbow": {
        "id": "crossbow",
        "name": "诸葛连弩",
        "description": "消耗手中 1 至（目标最大血量-1）张【杀】，本回合消耗攻击次数同时向同一目标连续打出多张【杀】（若有酒则首张【杀】伤害+1且需2【闪】）。",
    },
    "steal": {
        "id": "steal",
        "name": "顺手牵羊",
        "description": "对任意一名有手牌的存活或濒死玩家使用，随机偷取其1张手牌加入自己手牌（不消耗攻击次数）。",
    },
    "dismantle": {
        "id": "dismantle",
        "name": "过河拆桥",
        "description": "对任意一名有手牌的存活或濒死玩家使用，使其随机弃置1张手牌（不消耗攻击次数）。",
    },
    "savage_assault": {
        "id": "savage_assault",
        "name": "南蛮入侵",
        "description": "顺时针依次对除你外所有存活玩家结算：每名玩家须打出一张【杀】，否则受到1点伤害（不消耗攻击次数，不吃【酒】加成）。",
    },
    "arrow_barrage": {
        "id": "arrow_barrage",
        "name": "万箭齐发",
        "description": "顺时针依次对除你外所有存活玩家结算：每名玩家须打出一张【闪】，否则受到1点伤害（不消耗攻击次数，不吃【酒】加成）。",
    },
    "nullify": {
        "id": "nullify",
        "name": "无懈可击",
        "description": "受到其他玩家的非裁决类伤害卡牌（杀、斩、连弩、南蛮、万箭）或常规伤害技能时打出，直接无视本次伤害。",
    },
    "ex_nihilo": {
        "id": "ex_nihilo",
        "name": "无中生有",
        "description": "出牌阶段使用，立即从牌堆随机抽取2张牌。",
    },
    "swap_hand": {
        "id": "swap_hand",
        "name": "偷梁换柱",
        "description": "出牌阶段选择任意一名存活或濒死玩家，与对方互相交换全部手牌。",
    },
    "imperial_edict": {
        "id": "imperial_edict",
        "name": "天子敕令",
        "description": "二选一群体指令：让除自己外所有存活玩家禁疗1个有效回合；或让场上所有存活玩家（包括自己）各摸1张牌。",
    },
    "borrow_arrows": {
        "id": "borrow_arrows",
        "name": "草船借箭",
        "description": "当他人打出【南蛮入侵】或【万箭齐发】时打出：先免疫本次群体伤害，并在结算后获得其他玩家打出的对应【杀】或【闪】（最多2张）。",
    },
    "miracle_heal": {
        "id": "miracle_heal",
        "name": "妙手回春",
        "description": "选择一名存活或濒死玩家（含自己），使任何人下次对其使用【桃】时额外回复1点生命（解毒时也能回1血，不溢出上限）。",
    },
    "purify": {
        "id": "purify",
        "name": "净化",
        "description": "消除自身全部卡牌负面状态（禁疗、毒药、混沌等；若房主开启，亦可解除领主封锁、牛仔锁定与骑士决斗）。",
    },
    "anti_heal": {
        "id": "anti_heal",
        "name": "禁疗",
        "description": "选择一名存活玩家，使其在接下来1个有效回合内无法以任何卡牌或技能增加生命值（含濒死自救与被桃）。",
    },
    "poison": {
        "id": "poison",
        "name": "毒药",
        "description": "秘密向一名存活玩家撒毒（不公布且目标起初不知情）：第2次自己回合结束时毒发-1血并显露中毒，之后每回合开始-1血；可用【桃】解毒（本次桃不回血）。",
    },
    "peach_garden": {
        "id": "peach_garden",
        "name": "桃园结义",
        "description": "出牌阶段使用，为自己及左右相邻的存活玩家各回复1点生命（不会溢出上限）。",
    },
    "chaos": {
        "id": "chaos",
        "name": "混沌",
        "description": "秘密使一名存活玩家陷入混沌（不公布且目标不知情）：出牌目标全随机（可能误伤自己）、出闪仅30%成功、濒死仅50%自救，任意触发1次后解除。",
    },
}

CARD_TYPES = [
    "strike",
    "dodge",
    "slash",
    "peach",
    "wine",
    "crossbow",
    "steal",
    "dismantle",
    "savage_assault",
    "arrow_barrage",
    "nullify",
    "ex_nihilo",
    "swap_hand",
    "imperial_edict",
    "borrow_arrows",
    "miracle_heal",
    "purify",
    "anti_heal",
    "poison",
    "peach_garden",
    "chaos",
]
RPS_CHOICES = ["rock", "paper", "scissors"]


def _clamp_int(val: Any, default: int, lo: int, hi: int) -> int:
    try:
        num = int(val)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, num))


def _to_bool(val: Any, default: bool) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        lower = val.strip().lower()
        if lower in ("true", "1", "yes", "on"):
            return True
        if lower in ("false", "0", "no", "off"):
            return False
    if isinstance(val, (int, float)):
        return bool(val)
    return default


DEFAULT_DECK_WEIGHTS = {
    "strike": 24,
    "dodge": 14,
    "slash": 8,
    "peach": 10,
    "wine": 6,
    "crossbow": 4,
    "steal": 6,
    "dismantle": 6,
    "savage_assault": 4,
    "arrow_barrage": 4,
    "nullify": 6,
    "ex_nihilo": 6,
    "swap_hand": 4,
    "imperial_edict": 4,
    "borrow_arrows": 4,
    "miracle_heal": 4,
    "purify": 6,
    "anti_heal": 5,
    "poison": 5,
    "peach_garden": 4,
    "chaos": 5,
}


@dataclass
class RoomSettings:
    initial_hp: int = 4
    initial_hand_size: int = 2
    draw_per_turn: int = 2
    max_hand_size: int = 5
    deck_weights: Dict[str, int] = field(default_factory=lambda: dict(DEFAULT_DECK_WEIGHTS))
    notify_peeked: bool = True
    skills_anytime: bool = True
    killer_skill_dodgeable: bool = False
    lord_reveal_max_uses: int = 1
    demon_duel_revivable: bool = False
    dying_rounds: int = 1
    revive_hp: int = 1
    allow_dead_voice: bool = False
    loyalist_damage: int | None = None
    reveal_on_death: bool = False
    max_spectators: int = 8
    spectator_god_view: bool = True
    allow_spectator_voice: bool = False
    player_count: int = 6
    role_pool_mode: str = "random"  # "random" | "custom"
    enabled_roles: List[str] = field(default_factory=lambda: list(ALL_ROLE_ORDER))
    undead_revive_max_hp: int = 2
    purify_cleans_skills: bool = False

    def __post_init__(self) -> None:
        self.player_count = max(4, min(15, int(self.player_count)))
        if self.role_pool_mode not in ("random", "custom"):
            self.role_pool_mode = "random"
        clean_roles = [r for r in self.enabled_roles if r in ROLES]
        seen = set()
        deduped: List[str] = []
        for r in clean_roles:
            if r not in seen:
                seen.add(r)
                deduped.append(r)
        if "mom" not in seen:
            deduped.insert(0, "mom")
        self.enabled_roles = deduped
        self.undead_revive_max_hp = max(1, min(10, int(self.undead_revive_max_hp)))

        if self.loyalist_damage is None:
            self.loyalist_damage = max(1, self.initial_hp - 1)
        else:
            self.loyalist_damage = max(1, min(10, int(self.loyalist_damage)))
        self.max_spectators = max(0, min(20, int(self.max_spectators)))

    @classmethod
    def from_dict(cls, data: Dict[str, Any] | None) -> "RoomSettings":
        if not isinstance(data, dict):
            return cls()
        initial_hp = _clamp_int(data.get("initial_hp"), 4, 2, 10)
        initial_hand_size = _clamp_int(data.get("initial_hand_size"), 2, 0, 6)
        draw_per_turn = _clamp_int(data.get("draw_per_turn"), 2, 1, 5)
        max_hand_size = _clamp_int(data.get("max_hand_size"), 5, 2, 12)
        lord_reveal_max_uses = _clamp_int(data.get("lord_reveal_max_uses"), 1, 0, 5)
        dying_rounds = _clamp_int(data.get("dying_rounds"), 1, 0, 10)
        revive_hp = _clamp_int(data.get("revive_hp"), 1, 1, initial_hp)
        loyalist_damage = _clamp_int(
            data.get("loyalist_damage"), max(1, initial_hp - 1), 1, 10
        )
        max_spectators = _clamp_int(data.get("max_spectators"), 8, 0, 20)
        player_count = _clamp_int(data.get("player_count"), 6, 4, 15)
        undead_revive_max_hp = _clamp_int(data.get("undead_revive_max_hp"), 2, 1, 10)

        raw_mode = str(data.get("role_pool_mode", "random")).strip().lower()
        role_pool_mode = raw_mode if raw_mode in ("random", "custom") else "random"

        raw_roles = data.get("enabled_roles")
        if isinstance(raw_roles, list):
            enabled_roles = [str(r) for r in raw_roles if str(r) in ROLES]
        else:
            enabled_roles = list(ALL_ROLE_ORDER)

        raw_weights = data.get("deck_weights")
        weights = dict(DEFAULT_DECK_WEIGHTS)
        if isinstance(raw_weights, dict):
            for k in CARD_TYPES:
                weights[k] = _clamp_int(raw_weights.get(k), DEFAULT_DECK_WEIGHTS[k], 0, 60)
        if sum(weights.values()) < 10:
            weights = dict(DEFAULT_DECK_WEIGHTS)

        return cls(
            initial_hp=initial_hp,
            initial_hand_size=initial_hand_size,
            draw_per_turn=draw_per_turn,
            max_hand_size=max_hand_size,
            deck_weights=weights,
            notify_peeked=_to_bool(data.get("notify_peeked"), True),
            skills_anytime=_to_bool(data.get("skills_anytime"), True),
            killer_skill_dodgeable=_to_bool(data.get("killer_skill_dodgeable"), False),
            lord_reveal_max_uses=lord_reveal_max_uses,
            demon_duel_revivable=_to_bool(data.get("demon_duel_revivable"), False),
            dying_rounds=dying_rounds,
            revive_hp=revive_hp,
            allow_dead_voice=_to_bool(data.get("allow_dead_voice"), False),
            loyalist_damage=loyalist_damage,
            reveal_on_death=_to_bool(data.get("reveal_on_death"), False),
            max_spectators=max_spectators,
            spectator_god_view=_to_bool(data.get("spectator_god_view"), True),
            allow_spectator_voice=_to_bool(data.get("allow_spectator_voice"), False),
            player_count=player_count,
            role_pool_mode=role_pool_mode,
            enabled_roles=enabled_roles,
            undead_revive_max_hp=undead_revive_max_hp,
            purify_cleans_skills=_to_bool(data.get("purify_cleans_skills"), False),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "initial_hp": self.initial_hp,
            "initial_hand_size": self.initial_hand_size,
            "draw_per_turn": self.draw_per_turn,
            "max_hand_size": self.max_hand_size,
            "deck_weights": dict(self.deck_weights),
            "notify_peeked": self.notify_peeked,
            "skills_anytime": self.skills_anytime,
            "killer_skill_dodgeable": self.killer_skill_dodgeable,
            "lord_reveal_max_uses": self.lord_reveal_max_uses,
            "demon_duel_revivable": self.demon_duel_revivable,
            "dying_rounds": self.dying_rounds,
            "revive_hp": self.revive_hp,
            "allow_dead_voice": self.allow_dead_voice,
            "loyalist_damage": self.loyalist_damage,
            "reveal_on_death": self.reveal_on_death,
            "max_spectators": self.max_spectators,
            "spectator_god_view": self.spectator_god_view,
            "allow_spectator_voice": self.allow_spectator_voice,
            "player_count": self.player_count,
            "role_pool_mode": self.role_pool_mode,
            "enabled_roles": list(self.enabled_roles),
            "undead_revive_max_hp": self.undead_revive_max_hp,
            "purify_cleans_skills": self.purify_cleans_skills,
        }

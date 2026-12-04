"""Core constants, 13 role definitions, 8 card types, and configurable room settings."""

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
        "description": "整局限1次，使用后暴露身份并封锁一名存活玩家：使其在自己下个完整回合结束前无法抽牌、出牌，且无法打出【闪】或濒死自救。",
    },
    "undead": {
        "id": "undead",
        "name": "亡灵",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "亡灵不灭",
        "description": "被动技能：进入濒死不会自然超时出局，仅能被【斩】杀死（且亡灵濒死时仍可用【闪】躲避【斩】，技能无法杀死濒死亡灵）；被【桃】复活后最大生命值调整为房主设定上限。",
    },
    "reaper": {
        "id": "reaper",
        "name": "死神",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "灵魂收割",
        "description": "整局限1次，使用后暴露身份，直接收割一名当前仅剩1滴血的存活玩家使其强制死亡出局（对亡灵则令其进入濒死态）。",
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
        "description": "独立第三阵营，仅剩自己存活时独自获胜；开局被他人查看身份时，会伪装成与查看者同一阵营的随机身份。",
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
    "demon",
    "bounty",
    "trickster",
]

MOM_POOL_ROLES = ["mom", "guard", "loyalist", "cowboy", "knight", "doctor", "detective"]
KILLER_POOL_ROLES = ["killer", "assassin", "lord", "undead", "reaper"]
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
        "description": "出牌阶段饮用，使下一次攻击伤害+1（可保留至下回合，不可叠加）；或濒死瞬间仅用于自己自救回1血。",
    },
    "crossbow": {
        "id": "crossbow",
        "name": "诸葛连弩",
        "description": "消耗手中 1 至（目标最大血量-1）张【杀】，本回合消耗攻击次数同时向同一目标连续打出多张【杀】（目标可逐张用【闪】抵消）。",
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
    killer_skill_dodgeable: bool = True
    lord_reveal_max_uses: int = 1
    demon_duel_revivable: bool = False
    dying_rounds: int = 1
    revive_hp: int = 1
    allow_dead_voice: bool = True
    loyalist_damage: int | None = None
    reveal_on_death: bool = False
    max_spectators: int = 8
    spectator_god_view: bool = True
    allow_spectator_voice: bool = False
    player_count: int = 6
    role_pool_mode: str = "random"  # "random" | "custom"
    enabled_roles: List[str] = field(default_factory=lambda: list(ALL_ROLE_ORDER))
    undead_revive_max_hp: int = 2

    def __post_init__(self) -> None:
        self.player_count = max(4, min(13, int(self.player_count)))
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
        player_count = _clamp_int(data.get("player_count"), 6, 4, 13)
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
            killer_skill_dodgeable=_to_bool(data.get("killer_skill_dodgeable"), True),
            lord_reveal_max_uses=lord_reveal_max_uses,
            demon_duel_revivable=_to_bool(data.get("demon_duel_revivable"), False),
            dying_rounds=dying_rounds,
            revive_hp=revive_hp,
            allow_dead_voice=_to_bool(data.get("allow_dead_voice"), True),
            loyalist_damage=loyalist_damage,
            reveal_on_death=_to_bool(data.get("reveal_on_death"), False),
            max_spectators=max_spectators,
            spectator_god_view=_to_bool(data.get("spectator_god_view"), True),
            allow_spectator_voice=_to_bool(data.get("allow_spectator_voice"), False),
            player_count=player_count,
            role_pool_mode=role_pool_mode,
            enabled_roles=enabled_roles,
            undead_revive_max_hp=undead_revive_max_hp,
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
        }

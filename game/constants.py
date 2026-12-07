"""Core constants, 25 role definitions, 23 card types, and configurable room settings."""

from dataclasses import dataclass, field
from typing import Any, Dict, List

ROLES: Dict[str, Dict[str, str]] = {
    "mom": {
        "id": "mom",
        "name": "妈妈",
        "faction": "mom",
        "faction_name": "妈妈阵营",
        "skill_name": "母爱复苏",
        "description": "【被动·整局1次】首次濒死未获救自然流血时，自动1血复活并暴露身份（死神/恶魔单挑/刺客直接击杀不触发）。妈妈彻底死亡则妈妈阵营判负。",
    },
    "guard": {
        "id": "guard",
        "name": "守卫",
        "faction": "mom",
        "faction_name": "妈妈阵营",
        "skill_name": "生命守护",
        "description": "【主动·默认无CD，可设CD/一次性】暴露身份，将自身1至全部血量转给其他存活玩家（可超上限；全转则自己濒死）。",
    },
    "loyalist": {
        "id": "loyalist",
        "name": "忠臣",
        "faction": "mom",
        "faction_name": "妈妈阵营",
        "skill_name": "忠烈自爆",
        "description": "【主动·被救起后默认4回合CD，可调/设0一次性】暴露身份并自杀濒死，对左右相邻存活玩家造成高额不可闪避伤害（再次自爆伤害-1，最低1）。",
    },
    "cowboy": {
        "id": "cowboy",
        "name": "牛仔",
        "faction": "mom",
        "faction_name": "妈妈阵营",
        "skill_name": "午时已到",
        "description": "【主动·默认一次性，可调CD】暴露身份锁定目标蓄力（首轮1伤，每回合+1至目标当前血量），蓄力时禁抽禁出，随时开枪造成不可闪避伤害（目标公开同阵营自动解锁并2回合恢复）。",
    },
    "knight": {
        "id": "knight",
        "name": "骑士",
        "faction": "mom",
        "faction_name": "妈妈阵营",
        "skill_name": "骑士决斗",
        "description": "【主动·默认一次性，可调CD】暴露身份挑起决斗，任一方濒死/出局前，目标只能对骑士或自己出牌/放技能（决斗结束后转CD；同阵营自动解斗并2回合恢复）。",
    },
    "doctor": {
        "id": "doctor",
        "name": "医生",
        "faction": "mom",
        "faction_name": "妈妈阵营",
        "skill_name": "起死回生",
        "description": "【主动·默认一次性，可调CD】暴露身份，复活任意1名已出局或濒死玩家（恢复设定血量并保留原手牌）。",
    },
    "detective": {
        "id": "detective",
        "name": "侦探",
        "faction": "mom",
        "faction_name": "妈妈阵营",
        "skill_name": "真相大白",
        "description": "【主动·默认一次性，可调CD】暴露身份，指定1名未公开身份的存活或濒死玩家，公开其真实职业。",
    },
    "killer": {
        "id": "killer",
        "name": "杀手",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "斩杀",
        "description": "【主动·默认4回合CD，0为一次性】暴露身份，对存活玩家造成1点伤害并扣除1点最大生命值（最低1；是否可闪按房主设置）。",
    },
    "assassin": {
        "id": "assassin",
        "name": "刺客",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "刺杀",
        "description": "【主动·默认4回合CD，0为一次性】暴露身份猜未公开玩家职业：猜对公开对方身份并降至1血（1血直接出局）；猜错仅暴露自己并进CD。",
    },
    "lord": {
        "id": "lord",
        "name": "领主",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "领域压制",
        "description": "【主动·默认4回合CD，0为一次性】暴露身份封锁存活玩家，禁抽禁出禁闪禁自救至其回合结束（目标公开同阵营自动解封并2回合恢复）。",
    },
    "undead": {
        "id": "undead",
        "name": "亡灵",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "亡灵不灭",
        "description": "【被动】第1轮濒死同常人；超1轮暴露身份入不灭（每回合摸1牌，可用【桃】/【酒】自救，仅【斩】或【酒杀】可杀且可用1【闪】或【无懈】躲避），不灭复活上限-1并回满。",
    },
    "reaper": {
        "id": "reaper",
        "name": "死神",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "死亡收割",
        "description": "【主动·默认5回合CD，0为一次性】暴露身份，直接收割1名当前仅剩1血的存活玩家出局（对亡灵则进濒死）。",
    },
    "cactus": {
        "id": "cactus",
        "name": "仙人掌",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "荆棘",
        "description": "【被动·默认1回合CD，0为一次性】受到非锁定伤害时可暴露身份抵消最多2点伤害，并反伤出牌者1点不可闪避伤害。",
    },
    "madman": {
        "id": "madman",
        "name": "疯子",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "疯狂抽牌",
        "description": "【主动·默认1回合CD，0为一次性】暴露身份，扣除自己1点血并随机摸2张牌（1血也可发动进濒死自救）。",
    },
    "demon": {
        "id": "demon",
        "name": "恶魔之子",
        "faction": "demon",
        "faction_name": "独立阵营",
        "skill_name": "生死单挑",
        "description": "【主动·默认无CD，可设CD/一次性】暴露身份发起石头剪刀布单挑（平局重猜），败者出局；单挑杀死妈妈直接获胜。",
    },
    "bounty": {
        "id": "bounty",
        "name": "赏金猎人",
        "faction": "third",
        "faction_name": "独立阵营",
        "skill_name": "阵营契约",
        "description": "【被动】开局偷看谁便加入其真实阵营；首次降至1血（整局1次，被魅惑后不触发）暴露摸2牌并转独狼，独活即赢。",
    },
    "trickster": {
        "id": "trickster",
        "name": "欺诈师",
        "faction": "trickster",
        "faction_name": "独立阵营",
        "skill_name": "身份伪装",
        "description": "【被动】独活获胜；被偷看时伪装成查看者同阵营随机职业；被侦探揭露时摸2张牌。",
    },
    "alchemist": {
        "id": "alchemist",
        "name": "炼金术师",
        "faction": "mom",
        "faction_name": "妈妈阵营",
        "skill_name": "炼金术",
        "description": "【主动·满2层充能，默认3回合充1层，0不充能】每回合限1次，将1~3张手牌随机转化为不同类型的新牌。",
    },
    "bishop": {
        "id": "bishop",
        "name": "主教",
        "faction": "mom",
        "faction_name": "妈妈阵营",
        "skill_name": "赐福",
        "description": "【主动·默认3回合CD（结束后转CD），0为一次性】为存活玩家赐福3回合：每回合随机回1血（解禁疗/满血得回春）、下伤+1或摸1牌。",
    },
    "emperor": {
        "id": "emperor",
        "name": "皇帝",
        "faction": "mom",
        "faction_name": "妈妈阵营",
        "skill_name": "御驾亲征",
        "description": "【主动·默认5回合CD（结束后转CD），0为一次性】清自身毒/禁疗/混沌，2回合免疫骑士决斗、魅惑、盗窃、复制及非伤害牌，但不躲伤害、【决斗】牌与恶魔单挑。",
    },
    "vampire": {
        "id": "vampire",
        "name": "吸血鬼",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "猩红注入",
        "description": "【主动·默认5回合CD（解标后转CD），0为一次性】标记存活玩家先吸1血（不溢出），第1/3/5/7回合初各吸1血（可无懈），濒死或满8回合解标。",
    },
    "ghost": {
        "id": "ghost",
        "name": "幽灵",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "遁入虚空",
        "description": "【主动·默认5回合CD（结束后转CD），0为一次性】全解控并进入虚空2回合：免疫单体/群体与指向技，不可造成伤害（仍可混乱/禁疗/下毒）。",
    },
    "succubus": {
        "id": "succubus",
        "name": "魅魔",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "魅惑",
        "description": "【主动·默认一次性，可调CD】选1血或濒死玩家（已公开妈妈除外）：未公开妈妈暴露并使魅魔摸2张牌；其余目标救起并拉入杀手阵营。",
    },
    "thief": {
        "id": "thief",
        "name": "窃贼",
        "faction": "killer",
        "faction_name": "杀手阵营",
        "skill_name": "盗窃",
        "description": "【主动·默认3回合CD，0为一次性】暴露身份，夺走任意有牌玩家（存活/濒死/出局均可）全部手牌并全员可见。",
    },
    "echo": {
        "id": "echo",
        "name": "回声",
        "faction": "echo",
        "faction_name": "独立阵营",
        "skill_name": "人格复制",
        "description": "【主动·默认3回合CD，0为一次性】公开身份保密复制他人技能（禁赏金/欺诈），用1次变回并转CD；复制魅魔拉人入回声独立阵营共赢，忠臣自爆保1血，亡灵复活后变回。",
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
    "alchemist",
    "bishop",
    "emperor",
    "killer",
    "assassin",
    "lord",
    "undead",
    "reaper",
    "cactus",
    "madman",
    "vampire",
    "ghost",
    "succubus",
    "thief",
    "demon",
    "bounty",
    "trickster",
    "echo",
]

MOM_POOL_ROLES = [
    "mom",
    "guard",
    "loyalist",
    "cowboy",
    "knight",
    "doctor",
    "detective",
    "alchemist",
    "bishop",
    "emperor",
]
KILLER_POOL_ROLES = [
    "killer",
    "assassin",
    "lord",
    "undead",
    "reaper",
    "cactus",
    "madman",
    "vampire",
    "ghost",
    "succubus",
    "thief",
]
THIRD_FACTION_ROLES = ["demon", "bounty", "trickster", "echo"]
INDEPENDENT_WIN_FACTIONS = {"demon", "trickster", "bounty_solo", "echo", "third"}

FACTION_NAMES = {
    "mom": "妈妈阵营",
    "killer": "杀手阵营",
    "demon": "独立阵营",
    "trickster": "独立阵营",
    "bounty_solo": "独立阵营",
    "echo": "独立阵营",
    "third": "独立阵营",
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
        "description": "每回合限1次主动饮用加伤害：仅强化下一次【杀】（或连弩首张【杀】）使其伤害+1且须2张【闪】；若当回合未出杀可保留到下回合，并在用杀后或下回合结束时失效；濒死自救回1血无次数限制。",
    },
    "crossbow": {
        "id": "crossbow",
        "name": "诸葛连弩",
        "description": "消耗手中 1 至（目标最大血量-1）张【杀】，本回合消耗攻击次数同时向同一目标连续打出多张【杀】（若有酒则首张【杀】伤害+1且需2【闪】）。",
    },
    "steal": {
        "id": "steal",
        "name": "顺手牵羊",
        "description": "对任意一名有手牌的存活或濒死玩家使用，检视对方全部手牌并自由挑选其中1张加入自己手牌（可被【无懈可击】抵消，不消耗攻击次数）。",
    },
    "dismantle": {
        "id": "dismantle",
        "name": "过河拆桥",
        "description": "对任意一名有手牌的存活或濒死玩家使用，检视对方全部手牌并自由挑选其中1张弃置（可被【无懈可击】抵消，不消耗攻击次数）。",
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
        "description": "对他人打出的伤害卡牌（杀、斩、连弩、南蛮、万箭）或指定/干扰锦囊（决斗、顺手、拆桥、偷梁、禁疗、天子敕令禁疗项）打出，抵消对自己的效果（不可抵消角色技能、五谷丰登、毒药与混沌）。",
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
        "description": "指定任意存活玩家清除禁疗、所有中毒（含未显性毒药）与未触发混沌（保密不提示结果，不清除妙手回春；若开启则同时解除技能封锁/锁定）；若其他濒死玩家带有【妙手回春】，可消耗回春直接将其1血救起（不能自救）。",
    },
    "anti_heal": {
        "id": "anti_heal",
        "name": "禁疗",
        "description": "选择一名存活玩家，使其在接下来1个有效回合内无法通过常规回血手段增加生命值（不影响妈妈被动复生与濒死救援/自救）。",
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
    "duel": {
        "id": "duel",
        "name": "决斗",
        "description": "选择一名存活玩家发起锦囊决斗（可用【无懈可击】抵消）：从目标开始双方轮流打出【杀】（进弃牌堆，不吃酒加成，期间所有人不能放技能），先无杀或弃打的一方受另一方 1 点伤害。",
    },
    "harvest": {
        "id": "harvest",
        "name": "五谷丰登",
        "description": "全局不可无懈可击：从牌堆亮出与参与存活玩家（跳过虚空幽灵）等量的牌，从出牌者开始顺时针依次挑选 1 张加入手牌（全员可见选牌结果，领主压制跳过选牌）。",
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
    "duel",
    "harvest",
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
    "duel": 4,
    "harvest": 4,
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
    demon_duel_revivable: bool = False
    dying_rounds: int = 1
    revive_hp: int = 1
    allow_dead_voice: bool = True
    loyalist_damage: int | None = None
    reveal_on_death: bool = False
    max_spectators: int = 8
    spectator_god_view: bool = True
    allow_spectator_voice: bool = False
    allow_spectator_chat: bool = True
    show_peek_targets: bool = False
    player_count: int = 6
    mom_faction_count: int | None = None
    killer_faction_count: int | None = None
    third_faction_count: int | None = None
    role_pool_mode: str = "random"  # "random" | "custom"
    enabled_roles: List[str] = field(default_factory=lambda: list(ALL_ROLE_ORDER))
    undead_revive_max_hp: int = 2
    purify_cleans_skills: bool = False
    cactus_cooldown_turns: int = 1
    madman_cooldown_turns: int = 1
    killer_cooldown_turns: int = 4
    lord_cooldown_turns: int = 4
    assassin_cooldown_turns: int = 4
    reaper_cooldown_turns: int = 5
    echo_cooldown_turns: int = 3
    vampire_cooldown_turns: int = 5
    ghost_cooldown_turns: int = 5
    succubus_cooldown_turns: int = 0
    alchemist_cooldown_turns: int = 3
    bishop_cooldown_turns: int = 3
    emperor_cooldown_turns: int = 5
    thief_cooldown_turns: int = 3
    guard_cooldown_turns: int = -1
    loyalist_cooldown_turns: int = 4
    cowboy_cooldown_turns: int = 0
    knight_cooldown_turns: int = 0
    doctor_cooldown_turns: int = 0
    detective_cooldown_turns: int = 0
    demon_cooldown_turns: int = -1
    require_player_ready: bool = False

    def __post_init__(self) -> None:
        self.player_count = max(4, min(15, int(self.player_count)))
        if (
            self.mom_faction_count is None
            and self.killer_faction_count is None
            and self.third_faction_count is None
        ):
            if self.player_count == 6:
                self.mom_faction_count = 3
                self.killer_faction_count = 2
                self.third_faction_count = 1
            else:
                third = 1 if self.player_count >= 5 else 0
                killer = max(1, min(7, (self.player_count // 2) - third))
                mom = max(1, min(7, self.player_count - killer - third))
                total = mom + killer + third
                if total < self.player_count:
                    killer = min(7, killer + (self.player_count - total))
                self.mom_faction_count = mom
                self.killer_faction_count = killer
                self.third_faction_count = third
        else:
            mom = max(1, min(7, int(self.mom_faction_count if self.mom_faction_count is not None else 3)))
            killer = max(1, min(7, int(self.killer_faction_count if self.killer_faction_count is not None else 2)))
            third = max(0, min(1, int(self.third_faction_count if self.third_faction_count is not None else 1)))
            if mom + killer + third < 4:
                mom = min(7, 4 - killer - third)
            self.mom_faction_count = mom
            self.killer_faction_count = killer
            self.third_faction_count = third
            self.player_count = max(4, min(15, mom + killer + third))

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

        self.loyalist_damage = (
            max(1, self.initial_hp - 1)
            if self.loyalist_damage is None
            else max(1, min(10, int(self.loyalist_damage)))
        )
        self.max_spectators = max(0, min(20, int(self.max_spectators)))
        self.cactus_cooldown_turns = max(0, min(10, int(self.cactus_cooldown_turns)))
        self.madman_cooldown_turns = max(0, min(10, int(self.madman_cooldown_turns)))
        self.killer_cooldown_turns = max(0, min(10, int(self.killer_cooldown_turns)))
        self.lord_cooldown_turns = max(0, min(10, int(self.lord_cooldown_turns)))
        self.assassin_cooldown_turns = max(0, min(10, int(self.assassin_cooldown_turns)))
        self.reaper_cooldown_turns = max(0, min(10, int(self.reaper_cooldown_turns)))
        self.echo_cooldown_turns = max(0, min(10, int(self.echo_cooldown_turns)))
        self.vampire_cooldown_turns = max(0, min(10, int(self.vampire_cooldown_turns)))
        self.ghost_cooldown_turns = max(0, min(10, int(self.ghost_cooldown_turns)))
        self.succubus_cooldown_turns = max(0, min(10, int(self.succubus_cooldown_turns)))
        self.alchemist_cooldown_turns = max(0, min(10, int(self.alchemist_cooldown_turns)))
        self.bishop_cooldown_turns = max(0, min(10, int(self.bishop_cooldown_turns)))
        self.emperor_cooldown_turns = max(0, min(10, int(self.emperor_cooldown_turns)))
        self.thief_cooldown_turns = max(0, min(10, int(self.thief_cooldown_turns)))
        self.guard_cooldown_turns = max(-1, min(10, int(self.guard_cooldown_turns)))
        self.loyalist_cooldown_turns = max(0, min(10, int(self.loyalist_cooldown_turns)))
        self.cowboy_cooldown_turns = max(0, min(10, int(self.cowboy_cooldown_turns)))
        self.knight_cooldown_turns = max(0, min(10, int(self.knight_cooldown_turns)))
        self.doctor_cooldown_turns = max(0, min(10, int(self.doctor_cooldown_turns)))
        self.detective_cooldown_turns = max(0, min(10, int(self.detective_cooldown_turns)))
        self.demon_cooldown_turns = max(-1, min(10, int(self.demon_cooldown_turns)))

    @classmethod
    def from_dict(cls, data: Dict[str, Any] | None) -> "RoomSettings":
        if not isinstance(data, dict):
            return cls()
        initial_hp = _clamp_int(data.get("initial_hp"), 4, 2, 10)
        initial_hand_size = _clamp_int(data.get("initial_hand_size"), 2, 0, 6)
        draw_per_turn = _clamp_int(data.get("draw_per_turn"), 2, 1, 5)
        max_hand_size = _clamp_int(data.get("max_hand_size"), 5, 2, 12)
        dying_rounds = _clamp_int(data.get("dying_rounds"), 1, 0, 10)
        revive_hp = _clamp_int(data.get("revive_hp"), 1, 1, initial_hp)
        loyalist_damage = _clamp_int(
            data.get("loyalist_damage"), max(1, initial_hp - 1), 1, 10
        )
        max_spectators = _clamp_int(data.get("max_spectators"), 8, 0, 20)
        player_count = _clamp_int(data.get("player_count"), 6, 4, 15)
        undead_revive_max_hp = _clamp_int(data.get("undead_revive_max_hp"), 2, 1, 10)
        cactus_cooldown_turns = _clamp_int(data.get("cactus_cooldown_turns"), 1, 0, 10)
        madman_cooldown_turns = _clamp_int(data.get("madman_cooldown_turns"), 1, 0, 10)
        killer_cooldown_turns = _clamp_int(data.get("killer_cooldown_turns"), 4, 0, 10)
        lord_cooldown_turns = _clamp_int(data.get("lord_cooldown_turns"), 4, 0, 10)
        assassin_cooldown_turns = _clamp_int(data.get("assassin_cooldown_turns"), 4, 0, 10)
        reaper_cooldown_turns = _clamp_int(data.get("reaper_cooldown_turns"), 5, 0, 10)
        echo_cooldown_turns = _clamp_int(data.get("echo_cooldown_turns"), 3, 0, 10)
        vampire_cooldown_turns = _clamp_int(data.get("vampire_cooldown_turns"), 5, 0, 10)
        ghost_cooldown_turns = _clamp_int(data.get("ghost_cooldown_turns"), 5, 0, 10)
        succubus_cooldown_turns = _clamp_int(data.get("succubus_cooldown_turns"), 0, 0, 10)
        alchemist_cooldown_turns = _clamp_int(data.get("alchemist_cooldown_turns"), 3, 0, 10)
        bishop_cooldown_turns = _clamp_int(data.get("bishop_cooldown_turns"), 3, 0, 10)
        emperor_cooldown_turns = _clamp_int(data.get("emperor_cooldown_turns"), 5, 0, 10)
        thief_cooldown_turns = _clamp_int(data.get("thief_cooldown_turns"), 3, 0, 10)
        guard_cooldown_turns = _clamp_int(data.get("guard_cooldown_turns"), -1, -1, 10)
        loyalist_cooldown_turns = _clamp_int(data.get("loyalist_cooldown_turns"), 4, 0, 10)
        cowboy_cooldown_turns = _clamp_int(data.get("cowboy_cooldown_turns"), 0, 0, 10)
        knight_cooldown_turns = _clamp_int(data.get("knight_cooldown_turns"), 0, 0, 10)
        doctor_cooldown_turns = _clamp_int(data.get("doctor_cooldown_turns"), 0, 0, 10)
        detective_cooldown_turns = _clamp_int(data.get("detective_cooldown_turns"), 0, 0, 10)
        demon_cooldown_turns = _clamp_int(data.get("demon_cooldown_turns"), -1, -1, 10)

        has_faction_keys = any(
            k in data for k in ("mom_faction_count", "killer_faction_count", "third_faction_count")
        )
        if has_faction_keys:
            mom_cnt: int | None = _clamp_int(data.get("mom_faction_count"), 3, 1, 7)
            killer_cnt: int | None = _clamp_int(data.get("killer_faction_count"), 2, 1, 7)
            third_cnt: int | None = _clamp_int(data.get("third_faction_count"), 1, 0, 1)
        else:
            mom_cnt = None
            killer_cnt = None
            third_cnt = None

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
            demon_duel_revivable=_to_bool(data.get("demon_duel_revivable"), False),
            dying_rounds=dying_rounds,
            revive_hp=revive_hp,
            allow_dead_voice=_to_bool(data.get("allow_dead_voice"), True),
            loyalist_damage=loyalist_damage,
            reveal_on_death=_to_bool(data.get("reveal_on_death"), False),
            max_spectators=max_spectators,
            spectator_god_view=_to_bool(data.get("spectator_god_view"), True),
            allow_spectator_voice=_to_bool(data.get("allow_spectator_voice"), False),
            allow_spectator_chat=_to_bool(data.get("allow_spectator_chat"), True),
            show_peek_targets=_to_bool(data.get("show_peek_targets"), False),
            player_count=player_count,
            mom_faction_count=mom_cnt,
            killer_faction_count=killer_cnt,
            third_faction_count=third_cnt,
            role_pool_mode=role_pool_mode,
            enabled_roles=enabled_roles,
            undead_revive_max_hp=undead_revive_max_hp,
            purify_cleans_skills=_to_bool(data.get("purify_cleans_skills"), False),
            cactus_cooldown_turns=cactus_cooldown_turns,
            madman_cooldown_turns=madman_cooldown_turns,
            killer_cooldown_turns=killer_cooldown_turns,
            lord_cooldown_turns=lord_cooldown_turns,
            assassin_cooldown_turns=assassin_cooldown_turns,
            reaper_cooldown_turns=reaper_cooldown_turns,
            echo_cooldown_turns=echo_cooldown_turns,
            vampire_cooldown_turns=vampire_cooldown_turns,
            ghost_cooldown_turns=ghost_cooldown_turns,
            succubus_cooldown_turns=succubus_cooldown_turns,
            alchemist_cooldown_turns=alchemist_cooldown_turns,
            bishop_cooldown_turns=bishop_cooldown_turns,
            emperor_cooldown_turns=emperor_cooldown_turns,
            thief_cooldown_turns=thief_cooldown_turns,
            guard_cooldown_turns=guard_cooldown_turns,
            loyalist_cooldown_turns=loyalist_cooldown_turns,
            cowboy_cooldown_turns=cowboy_cooldown_turns,
            knight_cooldown_turns=knight_cooldown_turns,
            doctor_cooldown_turns=doctor_cooldown_turns,
            detective_cooldown_turns=detective_cooldown_turns,
            demon_cooldown_turns=demon_cooldown_turns,
            require_player_ready=_to_bool(data.get("require_player_ready"), False),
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
            "demon_duel_revivable": self.demon_duel_revivable,
            "dying_rounds": self.dying_rounds,
            "revive_hp": self.revive_hp,
            "allow_dead_voice": self.allow_dead_voice,
            "loyalist_damage": self.loyalist_damage,
            "reveal_on_death": self.reveal_on_death,
            "max_spectators": self.max_spectators,
            "spectator_god_view": self.spectator_god_view,
            "allow_spectator_voice": self.allow_spectator_voice,
            "allow_spectator_chat": self.allow_spectator_chat,
            "show_peek_targets": self.show_peek_targets,
            "player_count": self.player_count,
            "mom_faction_count": self.mom_faction_count,
            "killer_faction_count": self.killer_faction_count,
            "third_faction_count": self.third_faction_count,
            "role_pool_mode": self.role_pool_mode,
            "enabled_roles": list(self.enabled_roles),
            "undead_revive_max_hp": self.undead_revive_max_hp,
            "purify_cleans_skills": self.purify_cleans_skills,
            "cactus_cooldown_turns": self.cactus_cooldown_turns,
            "madman_cooldown_turns": self.madman_cooldown_turns,
            "killer_cooldown_turns": self.killer_cooldown_turns,
            "lord_cooldown_turns": self.lord_cooldown_turns,
            "assassin_cooldown_turns": self.assassin_cooldown_turns,
            "reaper_cooldown_turns": self.reaper_cooldown_turns,
            "echo_cooldown_turns": self.echo_cooldown_turns,
            "vampire_cooldown_turns": self.vampire_cooldown_turns,
            "ghost_cooldown_turns": self.ghost_cooldown_turns,
            "succubus_cooldown_turns": self.succubus_cooldown_turns,
            "alchemist_cooldown_turns": self.alchemist_cooldown_turns,
            "bishop_cooldown_turns": self.bishop_cooldown_turns,
            "emperor_cooldown_turns": self.emperor_cooldown_turns,
            "thief_cooldown_turns": self.thief_cooldown_turns,
            "guard_cooldown_turns": self.guard_cooldown_turns,
            "loyalist_cooldown_turns": self.loyalist_cooldown_turns,
            "cowboy_cooldown_turns": self.cowboy_cooldown_turns,
            "knight_cooldown_turns": self.knight_cooldown_turns,
            "doctor_cooldown_turns": self.doctor_cooldown_turns,
            "detective_cooldown_turns": self.detective_cooldown_turns,
            "demon_cooldown_turns": self.demon_cooldown_turns,
            "require_player_ready": self.require_player_ready,
        }

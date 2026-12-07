"""Authoritative N-player (4~15) card & social-deduction game engine supporting 25 roles & 21 cards."""

from __future__ import annotations

import random
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .constants import (
    ALL_ROLE_ORDER,
    CARDS,
    CARD_TYPES,
    CLASSIC_ROLE_ORDER,
    FACTION_NAMES,
    INDEPENDENT_WIN_FACTIONS,
    KILLER_POOL_ROLES,
    MOM_POOL_ROLES,
    ROLES,
    RPS_CHOICES,
    THIRD_FACTION_ROLES,
    RoomSettings,
)


@dataclass
class PlayerState:
    player_id: str
    name: str
    is_bot: bool
    seat: int
    role: str
    faction: str
    hp: int
    max_hp: int
    status: str = "alive"  # "alive" | "dying" | "dead"
    hand: List[Dict[str, str]] = field(default_factory=list)
    revealed: bool = False
    known_roles: Dict[int, str] = field(default_factory=dict)
    peeked_target: Optional[int] = None
    peeked_by: List[int] = field(default_factory=list)
    killer_skill_used: bool = False
    killer_cooldown: int = 0
    lord_reveals_used: int = 0  # legacy field kept unused
    lord_skill_used: bool = False  # Lord (领主) seal skill
    lord_cooldown: int = 0
    sealed_active: bool = False
    sealed_pending: bool = False
    undead_dying_rounds_elapsed: int = 0
    undead_immortal_revealed: bool = False
    cactus_skill_used: bool = False
    cactus_cooldown: int = 0
    madman_skill_used: bool = False
    madman_cooldown: int = 0
    anti_heal_turns: int = 0
    miracle_heal_buff: bool = False
    poison_stage: Optional[str] = None  # None | "pending" | "active"
    poison_ticks_remaining: int = 0
    poison_revealed: bool = False
    chaos_active: bool = False
    cowboy_skill_used: bool = False
    cowboy_target_seat: Optional[int] = None
    cowboy_charge: int = 0
    knight_skill_used: bool = False
    knight_cooldown: int = 0
    knight_duel_target_seat: Optional[int] = None
    cowboy_cooldown: int = 0
    guard_skill_used: bool = False
    guard_cooldown: int = 0
    demon_skill_used: bool = False
    demon_cooldown: int = 0
    loyalist_skill_used: bool = False
    bounty_joined_faction: Optional[str] = None
    bounty_rogue: bool = False
    bounty_rogue_triggered: bool = False
    reaper_skill_used: bool = False
    reaper_cooldown: int = 0
    doctor_skill_used: bool = False
    doctor_cooldown: int = 0
    detective_skill_used: bool = False
    detective_cooldown: int = 0
    assassin_skill_used: bool = False
    assassin_cooldown: int = 0
    loyalist_cooldown: int = 0
    loyalist_uses: int = 0
    killed_by_demon_duel: bool = False
    killed_by_demon_duel_faction: Optional[str] = None
    wine_buff: bool = False
    wine_used_this_turn: bool = False
    wine_carried_from_prev_turn: bool = False
    dying_trigger_seat: Optional[int] = None
    dying_rounds_left: int = 0
    mom_passive_used: bool = False
    cowboy_recover_turns: int = 0
    knight_recover_turns: int = 0
    lord_recover_turns: int = 0
    lord_seal_source_seat: Optional[int] = None
    echo_copied_role: Optional[str] = None
    echo_skill_used: bool = False
    echo_cooldown: int = 0
    vampire_skill_used: bool = False
    vampire_cooldown: int = 0
    vampire_mark_target_seat: Optional[int] = None
    vampire_mark_turns: int = 0
    ghost_skill_used: bool = False
    ghost_cooldown: int = 0
    ghost_void_turns: int = 0
    succubus_skill_used: bool = False
    succubus_cooldown: int = 0
    charmed_to_killer: bool = False
    charmed_to_echo: bool = False
    alchemist_charges: int = 2
    alchemist_recharge_turns: int = 0
    alchemist_last_used_seq: int = -1
    bishop_skill_used: bool = False
    bishop_cooldown: int = 0
    bishop_blessing_turns: int = 0
    bishop_damage_boost: int = 0
    bishop_effect_target_seat: Optional[int] = None
    bishop_blessing_source_seat: Optional[int] = None
    emperor_skill_used: bool = False
    emperor_cooldown: int = 0
    emperor_ward_target_seat: Optional[int] = None
    emperor_ward_turns: int = 0
    thief_skill_used: bool = False
    thief_cooldown: int = 0


class GameError(ValueError):
    """Raised when an invalid player action is attempted."""


def select_roles_for_game(
    player_count: int, settings: RoomSettings, rng: random.Random
) -> List[str]:
    """Select `player_count` roles honoring Mom requirement and max-1 third-faction cap."""
    enabled = [r for r in settings.enabled_roles if r in ROLES]
    if "mom" not in enabled:
        enabled.insert(0, "mom")

    third_selected = [r for r in enabled if r in THIRD_FACTION_ROLES]
    mom_candidates = [r for r in enabled if r in MOM_POOL_ROLES and r != "mom"]
    killer_candidates = [r for r in enabled if r in KILLER_POOL_ROLES]

    if settings.role_pool_mode == "custom":
        if len(third_selected) > 1:
            raise GameError("独立/第三阵营（恶魔之子、赏金猎人、欺诈师、回声）整局最多只能启用1个。")
        if len(enabled) != player_count:
            raise GameError(
                f"自由选择职业模式下，勾选职业总数（当前 {len(enabled)} 个）必须等于玩家人数（{player_count} 人）。"
            )
        chosen = list(enabled)
        rng.shuffle(chosen)
        return chosen

    # Random balanced pool mode honoring per-faction counts
    target_mom = max(1, int(settings.mom_faction_count or 3))
    target_killer = max(1, int(settings.killer_faction_count or 2))
    target_third = max(0, min(1, int(settings.third_faction_count if settings.third_faction_count is not None else 1)))

    if target_mom + target_killer + target_third != player_count:
        target_third = 1 if (target_third > 0 and third_selected and player_count >= 5) else 0
        rem = player_count - target_third
        target_killer = max(1 if killer_candidates else 0, min(target_killer, len(killer_candidates), rem - 1))
        target_mom = rem - target_killer

    if target_third > 0 and not third_selected:
        raise GameError("已设置启用 1 名第三阵营玩家，但职业池中未勾选任何第三阵营职业。")
    if 1 + len(mom_candidates) < target_mom:
        raise GameError(
            f"妈妈阵营人数设为 {target_mom}，但职业池仅启用了 {1 + len(mom_candidates)} 个妈妈阵营职业（含必选妈妈），请多勾选几个或调低人数。"
        )
    if len(killer_candidates) < target_killer:
        raise GameError(
            f"杀手阵营人数设为 {target_killer}，但职业池仅启用了 {len(killer_candidates)} 个杀手阵营职业，请多勾选几个或调低人数。"
        )

    chosen: List[str] = ["mom"]
    rng.shuffle(mom_candidates)
    rng.shuffle(killer_candidates)
    chosen.extend(mom_candidates[: target_mom - 1])
    chosen.extend(killer_candidates[:target_killer])
    if target_third > 0 and third_selected:
        chosen.append(rng.choice(third_selected))

    rng.shuffle(chosen)
    return chosen


class GameEngine:
    def __init__(
        self,
        player_specs: List[Dict[str, Any]],
        settings: Optional[RoomSettings] = None,
        rng: Optional[random.Random] = None,
    ) -> None:
        self.settings = settings or RoomSettings()
        if len(player_specs) != self.settings.player_count:
            raise GameError(
                f"当前规则设定为 {self.settings.player_count} 人局，实际参与人数为 {len(player_specs)}。"
            )
        self.num_players = len(player_specs)
        self.rng = rng or random.Random()

        shuffled_specs = list(player_specs)
        self.rng.shuffle(shuffled_specs)
        assigned_roles = select_roles_for_game(self.num_players, self.settings, self.rng)

        self.players: List[PlayerState] = []
        self._id_to_player: Dict[str, PlayerState] = {}
        self._seat_to_player: Dict[int, PlayerState] = {}

        for idx, spec in enumerate(shuffled_specs):
            seat = idx + 1
            role = assigned_roles[idx]
            faction = ROLES[role]["faction"]
            p = PlayerState(
                player_id=str(spec["player_id"]),
                name=str(spec["name"]),
                is_bot=bool(spec.get("is_bot", False)),
                seat=seat,
                role=role,
                faction=faction,
                hp=self.settings.initial_hp,
                max_hp=self.settings.initial_hp,
                known_roles={seat: role},
            )
            self.players.append(p)
            self._id_to_player[p.player_id] = p
            self._seat_to_player[seat] = p

        self.phase: str = "peeking"  # "peeking" | "playing" | "game_over"
        self.sub_phase: str = "peeking"  # "peeking" | "draw" | "action" | "discard"
        self.discard_return_sub_phase: str = "end_turn"  # "action" (pre-action) | "end_turn"
        self.current_seat: int = 1
        self.turn_number: int = 0
        self._turn_sequence: int = 0
        self.current_turn_acted: bool = False
        self.attacks_used_this_turn: int = 0
        self.draws_remaining: int = 0
        self.draws_taken_this_turn: int = 0

        self.draw_pile: List[Dict[str, str]] = []
        self.discard_pile: List[Dict[str, str]] = []
        self.active_prompt: Optional[Dict[str, Any]] = None
        self.effect_queue: List[Dict[str, Any]] = []

        self.winner: Optional[str] = None
        self.win_reason: str = ""
        self._next_event_id: int = 1
        self._next_feed_id: int = 1
        self._next_draw_feed_id: int = 1
        self.events: List[Dict[str, Any]] = []
        self.feed: List[Dict[str, Any]] = []
        self.draw_feed: List[Dict[str, Any]] = []
        self.logs: List[str] = []

        self._add_log("座位已随机排定，身份已秘密分发。请各位选择一名玩家查看其身份。")
        self._emit_event("game_started", {})

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _emit_event(self, kind: str, data: Dict[str, Any]) -> None:
        evt = {"id": self._next_event_id, "type": kind, **data}
        self._next_event_id += 1
        self.events.append(evt)
        if len(self.events) > 80:
            self.events = self.events[-80:]

    def _add_log(self, text: str) -> None:
        self.logs.append(text)
        if len(self.logs) > 80:
            self.logs = self.logs[-80:]

    def _add_feed(
        self,
        kind: str,
        icon: str,
        badge: str,
        actor: Optional[PlayerState] = None,
        target: Optional[PlayerState] = None,
        target_text: str = "",
        detail: str = "",
        accent: str = "gray",
    ) -> None:
        item = {
            "id": self._next_feed_id,
            "kind": kind,
            "icon": icon,
            "badge": badge,
            "actor_seat": actor.seat if actor else None,
            "actor_name": actor.name if actor else "",
            "target_seat": target.seat if target else None,
            "target_name": target.name if target else target_text,
            "detail": detail,
            "accent": accent,
            "turn": self.turn_number,
        }
        self._next_feed_id += 1
        self.feed.append(item)
        if len(self.feed) > 120:
            self.feed = self.feed[-120:]

    def _add_draw_feed(
        self,
        actor: PlayerState,
        kind: str,
        badge: str,
        detail: str,
        accent: str = "blue",
    ) -> None:
        item = {
            "id": self._next_draw_feed_id,
            "kind": kind,
            "badge": badge,
            "actor_seat": actor.seat,
            "actor_name": actor.name,
            "detail": detail,
            "accent": accent,
            "turn": self.turn_number,
        }
        self._next_draw_feed_id += 1
        self.draw_feed.append(item)
        if len(self.draw_feed) > 80:
            self.draw_feed = self.draw_feed[-80:]

    def _knows_role(self, viewer: PlayerState, target: PlayerState) -> bool:
        return (
            viewer.seat == target.seat
            or target.revealed
            or (target.seat in viewer.known_roles)
        )

    def _truly_knows_role(self, viewer: PlayerState, target: PlayerState) -> bool:
        if viewer.seat == target.seat or target.revealed:
            return True
        return viewer.known_roles.get(target.seat) == target.role

    def _player_by_id(self, player_id: str) -> PlayerState:
        p = self._id_to_player.get(player_id)
        if not p:
            raise GameError("未知的玩家。")
        return p

    def _player_by_seat(self, seat: int) -> PlayerState:
        p = self._seat_to_player.get(int(seat))
        if not p:
            raise GameError("无效的座位号。")
        return p

    def _player_by_role(self, role: str) -> Optional[PlayerState]:
        for p in self.players:
            if p.role == role:
                return p
        return None

    def _build_and_shuffle_deck(self) -> None:
        deck: List[Dict[str, str]] = []
        for ctype in CARD_TYPES:
            count = self.settings.deck_weights.get(ctype, 0)
            for _ in range(count):
                deck.append({"id": uuid.uuid4().hex[:10], "type": ctype})
        if not deck:
            for ctype in CARD_TYPES:
                deck.append({"id": uuid.uuid4().hex[:10], "type": ctype})
        self.rng.shuffle(deck)
        self.draw_pile = deck
        self.discard_pile = []

    def _pop_draw_pile_cards(self, count: int) -> List[Dict[str, str]]:
        popped: List[Dict[str, str]] = []
        for _ in range(count):
            if not self.draw_pile:
                if not self.discard_pile:
                    break
                self.draw_pile = list(self.discard_pile)
                self.discard_pile = []
                self.rng.shuffle(self.draw_pile)
                self._add_log("牌堆已空，弃牌堆已自动洗牌重置。")
                self._emit_event("deck_reshuffled", {})
            popped.append(self.draw_pile.pop())
        return popped

    def _draw_cards(self, player: PlayerState, count: int) -> List[Dict[str, str]]:
        drawn = self._pop_draw_pile_cards(count)
        player.hand.extend(drawn)
        return drawn

    def _pop_card(self, player: PlayerState, card_id: str, expected_type: Optional[str] = None) -> Dict[str, str]:
        for idx, card in enumerate(player.hand):
            if card["id"] == card_id:
                if expected_type and card["type"] != expected_type:
                    raise GameError(f"该牌不是【{CARDS[expected_type]['name']}】。")
                return player.hand.pop(idx)
        raise GameError("手牌中不存在该卡牌。")

    def _discard_card(self, card: Dict[str, str]) -> None:
        self.discard_pile.append(card)

    def _seats_in_cw_arc(self, start_excl: int, end_incl: int) -> List[int]:
        seats: List[int] = []
        cur = start_excl
        for _ in range(self.num_players):
            cur = (cur % self.num_players) + 1
            seats.append(cur)
            if cur == end_incl:
                break
        return seats

    def _nearest_alive_neighbors(self, center_seat: int) -> List[int]:
        cw_target: Optional[int] = None
        ccw_target: Optional[int] = None
        for step in range(1, self.num_players):
            seat = ((center_seat - 1 + step) % self.num_players) + 1
            if self._player_by_seat(seat).status == "alive":
                cw_target = seat
                break
        for step in range(1, self.num_players):
            seat = ((center_seat - 1 - step) % self.num_players) + 1
            if self._player_by_seat(seat).status == "alive":
                ccw_target = seat
                break
        targets: List[int] = []
        if cw_target is not None:
            targets.append(cw_target)
        if ccw_target is not None and ccw_target not in targets:
            targets.append(ccw_target)
        return targets

    def _active_dueling_knight_for(self, actor: PlayerState) -> Optional[PlayerState]:
        if actor.status != "alive":
            return None
        for p in self.players:
            if (
                self._has_skill(p, "knight")
                and p.status == "alive"
                and p.knight_duel_target_seat == actor.seat
            ):
                return p
        return None

    def _assert_knight_duel_target(self, actor: PlayerState, target_seat: int) -> None:
        knight = self._active_dueling_knight_for(actor)
        if knight and target_seat not in (knight.seat, actor.seat):
            raise GameError(
                f"你正在【骑士决斗】中，只能对 {knight.seat}号【{knight.name}】或自己出牌或发动技能。"
            )

    def _effective_skill_role(self, p: PlayerState) -> str:
        if p.role == "echo" and p.echo_copied_role:
            return p.echo_copied_role
        return p.role

    def _has_skill(self, p: PlayerState, role_id: str) -> bool:
        return self._effective_skill_role(p) == role_id

    def _is_copying_echo(self, p: PlayerState, role_id: Optional[str] = None) -> bool:
        if p.role != "echo" or not p.echo_copied_role:
            return False
        return role_id is None or p.echo_copied_role == role_id

    def _complete_echo_copy_use(self, p: PlayerState) -> None:
        if p.role != "echo" or not p.echo_copied_role:
            return
        old_role = p.echo_copied_role
        p.echo_copied_role = None
        self._consume_skill_use(p, "echo_skill_used", "echo_cooldown", self.settings.echo_cooldown_turns)
        cd = self.settings.echo_cooldown_turns
        cd_text = "整局已耗尽" if cd == 0 else f"进入 {cd} 回合冷却"
        self._add_log(
            f"【人格复归】{p.seat}号【{p.name}】（回声）的复制能力【{ROLES[old_role]['skill_name']}】已生效，变回【人格复制】并{cd_text}！"
        )

    def _consume_echo_or_role_skill(
        self, actor: PlayerState, role_id: str, used_attr: str, cd_attr: str, cd_turns: int
    ) -> None:
        if self._is_copying_echo(actor, role_id):
            self._complete_echo_copy_use(actor)
        else:
            self._consume_skill_use(actor, used_attr, cd_attr, cd_turns)

    def _is_ghost_void(self, p: PlayerState) -> bool:
        return p.ghost_void_turns > 0 and p.status == "alive"

    def _is_emperor_warded(self, target: PlayerState) -> bool:
        return target.status == "alive" and target.emperor_ward_turns > 0

    def _is_emperor_protected_from(self, target: PlayerState, attacker: PlayerState) -> bool:
        return target.seat != attacker.seat and self._is_emperor_warded(target)

    def _assert_can_target_by_card(
        self,
        actor: PlayerState,
        target: PlayerState,
        offensive: bool = False,
        poison_or_chaos: bool = False,
        non_damage_trick: bool = False,
        is_card_duel: bool = False,
    ) -> None:
        self._assert_knight_duel_target(actor, target.seat)
        if target.seat != actor.seat and self._is_ghost_void(target):
            raise GameError(f"{target.seat}号【{target.name}】处于【遁入虚空】状态，无法被单体卡牌选中！")
        if offensive and actor.seat != target.seat and self._is_ghost_void(actor):
            raise GameError("你当前处于【遁入虚空】状态，期间无法对他人造成伤害！")
        if is_card_duel and target.seat != actor.seat and self._is_emperor_warded(target):
            raise GameError(f"{target.seat}号【{target.name}】处于【御驾亲征】状态，无法被【决斗】选中！")
        if (poison_or_chaos or non_damage_trick) and target.seat != actor.seat and self._is_emperor_warded(target):
            raise GameError(f"{target.seat}号【{target.name}】处于【御驾亲征】状态，免疫该非伤害类效果！")

    def _assert_can_target_by_skill(
        self, actor: PlayerState, target: PlayerState, respect_emperor_ward: bool = False
    ) -> None:
        self._assert_knight_duel_target(actor, target.seat)
        if target.seat != actor.seat and self._is_ghost_void(target):
            raise GameError(f"{target.seat}号【{target.name}】处于【遁入虚空】状态，无法被技能选中！")
        if respect_emperor_ward and target.seat != actor.seat and self._is_emperor_warded(target):
            raise GameError(f"{target.seat}号【{target.name}】处于【御驾亲征】状态，无法被该技能选中！")

    def _break_vampire_marks_for(self, target: PlayerState, reason: str, start_cd: bool = True) -> None:
        for vp in self.players:
            if vp.vampire_mark_target_seat == target.seat or (vp.seat == target.seat and vp.vampire_mark_target_seat is not None):
                marked = self._seat_to_player.get(vp.vampire_mark_target_seat) if vp.vampire_mark_target_seat else None
                vp.vampire_mark_target_seat = None
                vp.vampire_mark_turns = 0
                if start_cd and vp.role == "vampire":
                    self._consume_skill_use(
                        vp, "vampire_skill_used", "vampire_cooldown", self.settings.vampire_cooldown_turns
                    )
                cd_note = (
                    f"，吸血鬼开始 {self.settings.vampire_cooldown_turns} 回合冷却"
                    if (start_cd and vp.role == "vampire" and self.settings.vampire_cooldown_turns > 0)
                    else ""
                )
                self._add_log(
                    f"【猩红解除】{vp.seat}号与 {marked.seat if marked else '?'}号 的【猩红注入】标记因{reason}已解除{cd_note}！"
                )
                self._emit_event(
                    "vampire_mark_ended",
                    {"vampire_seat": vp.seat, "target_seat": marked.seat if marked else None, "reason": reason},
                )

    def _unlock_locks_on_target(
        self, target: PlayerState, reason_label: str, use_initiator_cd: bool = False
    ) -> None:
        for cp in self.players:
            if self._has_skill(cp, "cowboy") and cp.cowboy_target_seat == target.seat:
                cp.cowboy_target_seat = None
                cp.cowboy_charge = 0
                if self._is_copying_echo(cp, "cowboy"):
                    self._complete_echo_copy_use(cp)
                else:
                    cp.cowboy_cooldown = 0
                    cp.cowboy_recover_turns = 3
                self._add_log(
                    f"【{reason_label}解锁】{target.seat}号【{target.name}】解除 {cp.seat}号【牛仔】午时蓄力，2回合后恢复技能！"
                )
                self._add_feed(
                    kind="skill_lock_cancelled",
                    icon="cowboy",
                    badge=f"{reason_label}解锁",
                    actor=cp,
                    target=target,
                    detail="2回合恢复",
                    accent="blue",
                )
                self._emit_event(
                    "skill_lock_cancelled",
                    {"source_seat": cp.seat, "target_seat": target.seat, "role": "cowboy"},
                )

        for kp in self.players:
            if self._has_skill(kp, "knight") and kp.knight_duel_target_seat == target.seat:
                kp.knight_duel_target_seat = None
                if self._is_copying_echo(kp, "knight"):
                    self._complete_echo_copy_use(kp)
                else:
                    kp.knight_cooldown = 0
                    kp.knight_recover_turns = 3
                self._add_log(
                    f"【{reason_label}解斗】{target.seat}号【{target.name}】解除 {kp.seat}号【骑士】决斗限制，2回合后恢复技能！"
                )
                self._add_feed(
                    kind="skill_lock_cancelled",
                    icon="knight",
                    badge=f"{reason_label}解斗",
                    actor=kp,
                    target=target,
                    detail="2回合恢复",
                    accent="blue",
                )
                self._emit_event(
                    "skill_lock_cancelled",
                    {"source_seat": kp.seat, "target_seat": target.seat, "role": "knight"},
                )

        if (target.sealed_active or target.sealed_pending) and target.lord_seal_source_seat is not None:
            lord = self._seat_to_player.get(target.lord_seal_source_seat)
            target.sealed_active = False
            target.sealed_pending = False
            target.lord_seal_source_seat = None
            if lord:
                if self._is_copying_echo(lord, "lord"):
                    self._complete_echo_copy_use(lord)
                    note = "回声进CD"
                elif lord.role == "echo":
                    note = "封印已解除"
                elif use_initiator_cd:
                    # Ghost cleanse: initiator with CD enters CD, without CD (0) recovers in 2 turns
                    if self.settings.lord_cooldown_turns > 0:
                        lord.lord_skill_used = False
                        lord.lord_cooldown = max(lord.lord_cooldown, self.settings.lord_cooldown_turns + 1)
                        note = f"进入{self.settings.lord_cooldown_turns}回合CD"
                    else:
                        lord.lord_skill_used = False
                        lord.lord_recover_turns = 3
                        note = "2回合恢复"
                else:
                    if lord.lord_skill_used or lord.lord_cooldown > 3:
                        lord.lord_cooldown = 0
                        lord.lord_recover_turns = 3
                    elif lord.lord_cooldown > 0:
                        lord.lord_recover_turns = lord.lord_cooldown
                        lord.lord_cooldown = 0
                    else:
                        lord.lord_recover_turns = 3
                    note = f"{max(1, lord.lord_recover_turns - 1)}回合恢复"
                self._add_log(
                    f"【{reason_label}解封】{target.seat}号【{target.name}】解除 {lord.seat}号【领主】领域压制（{note}）！"
                )
                self._add_feed(
                    kind="skill_lock_cancelled",
                    icon="lord",
                    badge=f"{reason_label}解封",
                    actor=lord,
                    target=target,
                    detail=note,
                    accent="blue",
                )
                self._emit_event(
                    "skill_lock_cancelled",
                    {"source_seat": lord.seat, "target_seat": target.seat, "role": "lord"},
                )

    def _clear_broken_duels_and_locks(self) -> None:
        for p in self.players:
            if self._has_skill(p, "cowboy") and p.cowboy_target_seat is not None:
                tgt = self._player_by_seat(p.cowboy_target_seat)
                if p.status != "alive" or tgt.status != "alive":
                    old_seat = p.cowboy_target_seat
                    p.cowboy_target_seat = None
                    p.cowboy_charge = 0
                    self._add_log(f"{p.seat}号【牛仔】的【午时已到】锁定状态已中断。")
                    self._emit_event("cowboy_broken", {"seat": p.seat, "target_seat": old_seat})
                    if self._is_copying_echo(p, "cowboy"):
                        self._complete_echo_copy_use(p)
                    elif p.role == "cowboy":
                        self._consume_skill_use(
                            p, "cowboy_skill_used", "cowboy_cooldown", self.settings.cowboy_cooldown_turns
                        )
            if self._has_skill(p, "knight") and p.knight_duel_target_seat is not None:
                tgt = self._player_by_seat(p.knight_duel_target_seat)
                if p.status != "alive" or tgt.status != "alive":
                    old_seat = p.knight_duel_target_seat
                    p.knight_duel_target_seat = None
                    self._add_log(f"{p.seat}号【骑士】与 {old_seat}号 的决斗已结束。")
                    self._emit_event("knight_duel_ended", {"seat": p.seat, "target_seat": old_seat})
                    if self._is_copying_echo(p, "knight"):
                        self._complete_echo_copy_use(p)
                    elif p.role == "knight":
                        self._consume_skill_use(
                            p, "knight_skill_used", "knight_cooldown", self.settings.knight_cooldown_turns
                        )
            if p.vampire_mark_target_seat is not None:
                tgt = self._player_by_seat(p.vampire_mark_target_seat)
                if p.status != "alive" or tgt.status != "alive":
                    self._break_vampire_marks_for(tgt, reason="一方濒死或出局", start_cd=True)
            if p.bishop_blessing_source_seat is not None and p.status != "alive":
                self._finish_bishop_effect_for(p, reason="受祝福者濒死或出局")
            if p.emperor_ward_turns > 0 and p.status != "alive":
                self._finish_emperor_ward(p, reason="皇帝濒死或出局")

    def _same_faction_excl_bounty(self, a: PlayerState, b: PlayerState) -> bool:
        if a.seat == b.seat:
            return False
        a_charmed = a.charmed_to_killer or a.charmed_to_echo
        b_charmed = b.charmed_to_killer or b.charmed_to_echo
        if (a.role == "bounty" and not a_charmed) or (b.role == "bounty" and not b_charmed):
            return False
        return a.faction == b.faction and a.faction in ("mom", "killer", "echo")

    def _check_same_faction_unlocks(self, target: PlayerState) -> None:
        for cp in self.players:
            if (
                self._has_skill(cp, "cowboy")
                and cp.cowboy_target_seat == target.seat
                and self._same_faction_excl_bounty(cp, target)
            ):
                cp.cowboy_target_seat = None
                cp.cowboy_charge = 0
                if self._is_copying_echo(cp, "cowboy"):
                    self._complete_echo_copy_use(cp)
                else:
                    cp.cowboy_cooldown = 0
                    cp.cowboy_recover_turns = 3
                self._add_log(
                    f"【同阵营解锁】{target.seat}号【{target.name}】归属同阵营，{cp.seat}号【牛仔】午时蓄力自动解除，2回合后恢复技能！"
                )
                self._add_feed(
                    kind="skill_lock_cancelled",
                    icon="cowboy",
                    badge="同阵营解锁",
                    actor=cp,
                    target=target,
                    detail="2回合恢复",
                    accent="blue",
                )
                self._emit_event(
                    "skill_lock_cancelled",
                    {"source_seat": cp.seat, "target_seat": target.seat, "role": "cowboy"},
                )

        for kp in self.players:
            if (
                self._has_skill(kp, "knight")
                and kp.knight_duel_target_seat == target.seat
                and self._same_faction_excl_bounty(kp, target)
            ):
                kp.knight_duel_target_seat = None
                if self._is_copying_echo(kp, "knight"):
                    self._complete_echo_copy_use(kp)
                else:
                    kp.knight_cooldown = 0
                    kp.knight_recover_turns = 3
                self._add_log(
                    f"【同阵营解斗】{target.seat}号【{target.name}】归属同阵营，{kp.seat}号【骑士】决斗自动解除，2回合后恢复技能！"
                )
                self._add_feed(
                    kind="skill_lock_cancelled",
                    icon="knight",
                    badge="同阵营解斗",
                    actor=kp,
                    target=target,
                    detail="2回合恢复",
                    accent="blue",
                )
                self._emit_event(
                    "skill_lock_cancelled",
                    {"source_seat": kp.seat, "target_seat": target.seat, "role": "knight"},
                )

        if (target.sealed_active or target.sealed_pending) and target.lord_seal_source_seat is not None:
            lord = self._seat_to_player.get(target.lord_seal_source_seat)
            if lord and self._same_faction_excl_bounty(lord, target):
                target.sealed_active = False
                target.sealed_pending = False
                target.lord_seal_source_seat = None
                if self._is_copying_echo(lord, "lord"):
                    self._complete_echo_copy_use(lord)
                    detail_txt = "回声进CD"
                elif lord.role == "echo":
                    detail_txt = "封印解除"
                else:
                    if lord.lord_skill_used or lord.lord_cooldown > 3:
                        lord.lord_cooldown = 0
                        lord.lord_recover_turns = 3
                    elif lord.lord_cooldown > 0:
                        lord.lord_recover_turns = lord.lord_cooldown
                        lord.lord_cooldown = 0
                    else:
                        lord.lord_recover_turns = 3
                    detail_txt = f"{max(1, lord.lord_recover_turns - 1)}回合恢复"
                self._add_log(
                    f"【同阵营解封】{target.seat}号【{target.name}】归属同阵营，{lord.seat}号【领主】领域压制自动解除，领主{detail_txt}！"
                )
                self._add_feed(
                    kind="skill_lock_cancelled",
                    icon="lord",
                    badge="同阵营解封",
                    actor=lord,
                    target=target,
                    detail=detail_txt,
                    accent="blue",
                )
                self._emit_event(
                    "skill_lock_cancelled",
                    {"source_seat": lord.seat, "target_seat": target.seat, "role": "lord"},
                )

    def _check_locks_by_charmed_actor(self, actor: PlayerState) -> None:
        if actor.cowboy_target_seat is not None:
            self._check_same_faction_unlocks(self._player_by_seat(actor.cowboy_target_seat))
        if actor.knight_duel_target_seat is not None:
            self._check_same_faction_unlocks(self._player_by_seat(actor.knight_duel_target_seat))
        for p in self.players:
            if (p.sealed_active or p.sealed_pending) and p.lord_seal_source_seat == actor.seat:
                self._check_same_faction_unlocks(p)

    def _reveal_player(self, target: PlayerState, **event_fields: Any) -> None:
        was_revealed = target.revealed
        target.revealed = True
        if was_revealed:
            return
        self._emit_event("role_revealed", {"seat": target.seat, "role": target.role, **event_fields})
        self._check_same_faction_unlocks(target)

    def _is_immortal_undead_dying(self, p: PlayerState) -> bool:
        return self._has_skill(p, "undead") and p.status == "dying" and p.undead_immortal_revealed

    def _can_take_turn(self, p: PlayerState) -> bool:
        return p.status == "alive" or self._is_immortal_undead_dying(p)

    def _consume_skill_use(self, actor: PlayerState, used_attr: str, cd_attr: str, cd_turns: int) -> None:
        if cd_turns < 0:
            setattr(actor, used_attr, False)
            setattr(actor, cd_attr, 0)
        elif cd_turns == 0:
            setattr(actor, used_attr, True)
            setattr(actor, cd_attr, 0)
        else:
            setattr(actor, used_attr, False)
            setattr(actor, cd_attr, cd_turns + 1)

    def _check_bounty_rogue(self, player: PlayerState) -> None:
        if (
            player.role == "bounty"
            and player.status == "alive"
            and player.hp == 1
            and not player.bounty_rogue
            and not player.bounty_rogue_triggered
            and not player.charmed_to_killer
            and not player.charmed_to_echo
        ):
            player.bounty_rogue = True
            player.bounty_rogue_triggered = True
            player.faction = "bounty_solo"
            drawn = self._draw_cards(player, 2)
            self._add_log(
                f"【独狼觉醒】{player.seat}号【{player.name}】（赏金猎人）仅剩1滴血，自动暴露身份、抽取 {len(drawn)} 张牌并永久退出原阵营，成为独立独狼（仅剩自己存活即获胜）！"
            )
            self._add_feed(
                kind="bounty_rogue",
                icon="bounty",
                badge=f"叛离独狼 +{len(drawn)}牌",
                actor=player,
                target_text="仅剩1血·退出阵营",
                accent="purple",
            )
            self._reveal_player(player)
            self._emit_event("bounty_rogue", {"seat": player.seat, "drawn": len(drawn)})

    def _can_use_active_skill(self, actor: PlayerState, allow_while_sealed: bool = False) -> None:
        if self.phase != "playing":
            raise GameError("当前不在对局阶段。")
        if self.active_prompt is not None:
            raise GameError("当前有待处理的响应，请先等待结算。")
        if actor.status != "alive":
            raise GameError("只有存活玩家才能主动发动技能。")
        if actor.sealed_active and not allow_while_sealed:
            raise GameError("你当前被【领主】领域压制，无法发动技能。")
        if not self.settings.skills_anytime:
            if self.current_seat != actor.seat or self.sub_phase != "action":
                raise GameError("当前设置仅允许在自己出牌阶段发动技能。")

    def _mark_turn_acted(self, actor: PlayerState) -> None:
        if self.phase == "playing" and actor.seat == self.current_seat:
            self.current_turn_acted = True

    # ------------------------------------------------------------------
    # Win conditions & dying / damage resolution
    # ------------------------------------------------------------------

    def _check_win_conditions(self) -> bool:
        if self.phase == "game_over":
            return True

        alive_players = [p for p in self.players if p.status == "alive"]

        # Priority 1: Sole surviving independent third-faction player (Demon / Trickster / Bounty Solo / Echo)
        if len(alive_players) == 1:
            sole = alive_players[0]
            if sole.faction in INDEPENDENT_WIN_FACTIONS:
                fname = FACTION_NAMES.get(sole.faction, sole.faction)
                self._finish_game(
                    sole.faction,
                    f"场上仅剩 {sole.seat}号【{sole.name}】（{ROLES[sole.role]['name']}）独活，{fname}获胜！",
                )
                return True

        # Priority 1b: Echo + any players charmed into Echo's independent faction win together once all others fall
        if alive_players and {p.faction for p in alive_players} == {"echo"}:
            self._finish_game(
                "echo",
                "场上仅剩回声所属的独立阵营成员存活，独立阵营共同获胜！",
            )
            return True

        mom = self._player_by_role("mom")
        killer_alive = any(
            p.faction == "killer" and p.status == "alive" for p in self.players
        )
        third_alive = [
            p for p in alive_players if p.faction in INDEPENDENT_WIN_FACTIONS
        ]

        # Priority 2: Once Mom is thoroughly dead, Mom faction can NEVER win.
        if mom is not None and mom.status == "dead":
            if mom.killed_by_demon_duel:
                win_f = mom.killed_by_demon_duel_faction or "demon"
                self._finish_game(win_f, f"生死单挑中亲手击杀妈妈，{FACTION_NAMES.get(win_f, win_f)}直接获胜！")
                return True
            if killer_alive:
                self._finish_game("killer", "妈妈已彻底死亡，且杀手阵营仍有成员存活，杀手阵营获胜！")
                return True
            if third_alive:
                t = third_alive[0]
                fname = FACTION_NAMES.get(t.faction, t.faction)
                self._finish_game(
                    t.faction,
                    f"妈妈已彻底死亡且杀手阵营已全灭，第三阵营 {t.seat}号【{t.name}】获胜！",
                )
                return True
            self._finish_game("killer", "妈妈已彻底死亡（妈妈阵营无法获胜），杀手阵营获胜！")
            return True

        # Priority 3: Mom faction wins if all non-Mom-faction players are eliminated (and Mom is not dead)
        non_mom = [p for p in self.players if p.faction != "mom"]
        if non_mom and (mom is None or mom.status != "dead"):
            if all(p.status == "dead" for p in non_mom):
                self._finish_game("mom", "所有敌对与第三阵营成员已全部死亡，妈妈阵营获胜！")
                return True
            # Note: Undead dying never auto-decays, so only non-undead dying count as unable to act when dying_rounds==0
            if self.settings.dying_rounds == 0 and all(
                p.status == "dead" or (p.status == "dying" and not self._has_skill(p, "undead"))
                for p in non_mom
            ):
                self._finish_game("mom", "所有敌对阵营已全部失去行动能力，妈妈阵营获胜！")
                return True

        # Priority 4: All surviving players share one real faction (non-third-neutral) and mutually truly know roles
        if alive_players:
            factions = {p.faction for p in alive_players}
            if len(factions) == 1:
                sole_faction = next(iter(factions))
                has_recoverable_dying_enemy = any(
                    p.status == "dying"
                    and p.faction != sole_faction
                    and (
                        self._has_skill(p, "undead")
                        or (p.role == "mom" and not p.mom_passive_used and self.settings.dying_rounds > 0)
                    )
                    for p in self.players
                )
                if (
                    sole_faction != "third"
                    and not has_recoverable_dying_enemy
                    and not (sole_faction == "mom" and mom is not None and mom.status == "dead")
                    and all(
                        self._truly_knows_role(u, v) for u in alive_players for v in alive_players
                    )
                ):
                    fname = FACTION_NAMES.get(sole_faction, sole_faction)
                    self._finish_game(
                        sole_faction,
                        f"场上存活玩家均为{fname}且彼此已知真实身份，忽略其他阵营濒死状态直接获胜！",
                    )
                    return True

        return False

    def _finish_game(self, winner: str, reason: str) -> None:
        self.phase = "game_over"
        self.sub_phase = "game_over"
        self.active_prompt = None
        self.effect_queue.clear()
        self.winner = winner
        self.win_reason = reason
        for p in self.players:
            p.revealed = True
        fname = FACTION_NAMES.get(winner, winner)
        self._add_log(f"【游戏结束】{fname}获胜！{reason}")
        self._add_feed(
            kind="game_over",
            icon="system",
            badge=f"{fname}获胜",
            target_text="对局结束",
            accent="gold",
        )
        self._emit_event("game_over", {"winner": winner, "reason": reason})

    def _mark_thoroughly_dead(self, target: PlayerState, badge: str, target_text: str) -> None:
        target.status = "dead"
        target.hp = 0
        if self._has_skill(target, "undead"):
            target.dying_rounds_left = 0
            if target.dying_trigger_seat is None:
                target.dying_trigger_seat = self.current_seat
        else:
            target.dying_trigger_seat = None
            target.dying_rounds_left = 0
        target.sealed_active = False
        target.sealed_pending = False
        target.lord_seal_source_seat = None
        target.anti_heal_turns = 0
        target.miracle_heal_buff = False
        target.poison_stage = None
        target.poison_ticks_remaining = 0
        target.poison_revealed = False
        target.chaos_active = False
        if target.ghost_void_turns > 0:
            target.ghost_void_turns = 0
            if target.role == "ghost":
                self._consume_skill_use(
                    target, "ghost_skill_used", "ghost_cooldown", self.settings.ghost_cooldown_turns
                )
        self._finish_bishop_effect_for(target, reason="目标出局")
        target.bishop_blessing_turns = 0
        target.bishop_damage_boost = 0
        if target.emperor_ward_turns > 0:
            self._finish_emperor_ward(target, reason="皇帝出局")
        self._break_vampire_marks_for(target, reason="玩家出局", start_cd=True)
        self._clear_broken_duels_and_locks()

        detail = ""
        if self.settings.reveal_on_death:
            self._reveal_player(target, on_death=True)
            detail = f"身份：{ROLES[target.role]['name']}"
        self._add_feed(
            kind="dead",
            icon="dead",
            badge=badge,
            actor=target,
            target_text=target_text,
            detail=detail,
            accent="red",
        )
        self._emit_event("player_dead", {"seat": target.seat, "role": target.role})

    def _handle_zero_hp(self, target: PlayerState, force_instant_dead: bool = False) -> None:
        target.hp = 0
        self._clear_broken_duels_and_locks()
        if force_instant_dead:
            if target.role == "undead" and target.status == "alive":
                target.dying_trigger_seat = self.current_seat
                target.undead_dying_rounds_elapsed = 0
                target.undead_immortal_revealed = False
            self._add_log(f"{target.seat}号【{target.name}】直接死亡出局！")
            self._mark_thoroughly_dead(target, badge="阵亡出局", target_text="彻底出局")
        else:
            target.status = "dying"
            target.dying_trigger_seat = self.current_seat
            target.dying_rounds_left = self.settings.dying_rounds
            if self._has_skill(target, "undead"):
                target.undead_dying_rounds_elapsed = 0
                target.undead_immortal_revealed = False
            target.poison_stage = None
            target.poison_ticks_remaining = 0
            target.poison_revealed = False
            self._clear_broken_duels_and_locks()
            rounds_text = "无限轮" if self.settings.dying_rounds == 0 else f"{self.settings.dying_rounds}轮"
            self._add_log(f"{target.seat}号【{target.name}】陷入濒死状态（{rounds_text}，等待【桃】救援）。")
            self._add_feed(
                kind="dying",
                icon="dying",
                badge="陷入濒死",
                actor=target,
                target_text=f"待救援（{rounds_text}）",
                accent="orange",
            )
            self._emit_event("player_dying", {"seat": target.seat})

        if self._check_win_conditions():
            return

    def _revive_target(
        self, target: PlayerState, is_peach_card: bool, fixed_hp: Optional[int] = None
    ) -> None:
        is_undead = self._has_skill(target, "undead")
        is_undead_immortal = is_undead and (
            target.undead_immortal_revealed or target.undead_dying_rounds_elapsed >= 1
        )
        if is_undead_immortal:
            if target.anti_heal_turns > 0 and target.miracle_heal_buff:
                target.anti_heal_turns = 0
                target.miracle_heal_buff = False
            target.max_hp = max(1, target.max_hp - 1)
            target.hp = target.max_hp
        elif target.anti_heal_turns > 0:
            if target.miracle_heal_buff:
                target.anti_heal_turns = 0
                target.miracle_heal_buff = False
            target.hp = 1
        else:
            bonus = 1 if (is_peach_card and target.miracle_heal_buff) else 0
            if bonus:
                target.miracle_heal_buff = False
            default_hp = 1 if is_undead else self.settings.revive_hp
            base_hp = fixed_hp if fixed_hp is not None else default_hp
            target.hp = max(1, min(target.max_hp, base_hp + bonus))
        if is_undead:
            target.undead_dying_rounds_elapsed = 0
            target.undead_immortal_revealed = False
        target.status = "alive"
        target.dying_trigger_seat = None
        target.dying_rounds_left = 0
        target.poison_stage = None
        target.poison_ticks_remaining = 0
        target.poison_revealed = False
        target.killed_by_demon_duel = False
        if target.role == "loyalist" and target.loyalist_uses > 0:
            self._consume_skill_use(
                target, "loyalist_skill_used", "loyalist_cooldown", self.settings.loyalist_cooldown_turns
            )
        if self._is_copying_echo(target, "undead"):
            self._complete_echo_copy_use(target)

    def _heal_vampire_overflow(self, vp: PlayerState, amount: int = 1) -> int:
        if vp.status != "alive":
            return 0
        if vp.hp >= vp.max_hp:
            self._add_log(f"{vp.seat}号【{vp.name}】生命值已满（{vp.hp}/{vp.max_hp}），本次吸血未再超过血量上限。")
            return 0
        if vp.anti_heal_turns > 0:
            if vp.miracle_heal_buff:
                vp.miracle_heal_buff = False
                actual = min(amount, vp.max_hp - vp.hp)
                vp.hp += actual
                return actual
            self._add_log(f"{vp.seat}号【{vp.name}】处于【禁疗】状态且无【妙手回春】，未能吸取回血。")
            return 0
        actual = min(amount, vp.max_hp - vp.hp)
        vp.hp += actual
        return actual

    def _finish_emperor_ward(self, emperor: PlayerState, reason: str = "") -> None:
        emperor.emperor_ward_target_seat = None
        emperor.emperor_ward_turns = 0
        if emperor.role == "emperor":
            self._consume_skill_use(
                emperor, "emperor_skill_used", "emperor_cooldown", self.settings.emperor_cooldown_turns
            )
            cd = self.settings.emperor_cooldown_turns
            cd_note = f"，开始 {cd} 回合冷却" if cd > 0 else "，技能已耗尽"
        else:
            cd_note = ""
        self._add_log(
            f"【御驾期满】{emperor.seat}号【{emperor.name}】的【御驾亲征】状态已结束（{reason or '已到期'}）{cd_note}！"
        )

    def _finish_bishop_effect_for(self, target: PlayerState, reason: str = "") -> None:
        src_seat = target.bishop_blessing_source_seat
        target.bishop_blessing_turns = 0
        target.bishop_blessing_source_seat = None
        if src_seat is None:
            return
        caster = self._seat_to_player.get(src_seat)
        if caster is None:
            return
        if caster.bishop_effect_target_seat == target.seat:
            caster.bishop_effect_target_seat = None
        if caster.role == "bishop":
            self._consume_skill_use(
                caster, "bishop_skill_used", "bishop_cooldown", self.settings.bishop_cooldown_turns
            )
            cd = self.settings.bishop_cooldown_turns
            cd_note = f"，开始 {cd} 回合冷却" if cd > 0 else "，技能已耗尽"
            self._add_log(
                f"【赐福期满】{caster.seat}号【主教】对 {target.seat}号【{target.name}】的赐福结束（{reason or '已全部生效'}）{cd_note}！"
            )

    def _trigger_bishop_blessing(self, target: PlayerState, effect_choice: Optional[str] = None) -> None:
        if target.status != "alive" or self.phase != "playing":
            return
        choice = effect_choice or self.rng.choice(["heal", "damage_boost", "draw"])
        if choice == "heal":
            if target.anti_heal_turns > 0:
                target.anti_heal_turns = 0
                effect_desc = "解除【禁疗】状态"
                detail_badge = "赐福·解禁疗"
            elif target.hp < target.max_hp:
                target.hp += 1
                effect_desc = f"回复 1 点生命（当前：{target.hp}/{target.max_hp}）"
                detail_badge = "赐福 +1♥"
            else:
                target.miracle_heal_buff = True
                effect_desc = "满血获得【妙手回春】状态"
                detail_badge = "赐福·回春"
        elif choice == "damage_boost":
            target.bishop_damage_boost += 1
            effect_desc = "本回合内下次造成伤害 +1"
            detail_badge = "赐福 +1伤"
        else:
            drawn = self._draw_cards(target, 1)
            effect_desc = f"额外摸 {len(drawn)} 张牌"
            detail_badge = "赐福 +1牌"

        self._add_log(f"【圣光赐福】{target.seat}号【{target.name}】获得赐福增益：{effect_desc}！")
        self._add_feed(
            kind="bishop_blessing_proc",
            icon="bishop",
            badge=detail_badge,
            actor=target,
            target_text=effect_desc,
            accent="green",
        )
        self._emit_event("bishop_blessing", {"target_seat": target.seat, "effect": choice})

    def _apply_damage(
        self,
        target_seat: int,
        amount: int,
        source_seat: Optional[int],
        allow_self_save: bool = True,
        force_instant_dead: bool = False,
        reduce_max_hp: int = 0,
        damage_kind: Optional[str] = None,
    ) -> None:
        target = self._player_by_seat(target_seat)
        if target.status != "alive" or self.phase != "playing":
            return

        src_player = self._seat_to_player.get(source_seat) if source_seat else None
        if src_player and src_player.seat != target.seat:
            if self._is_ghost_void(src_player) and damage_kind != "cactus_reflect":
                self._add_log(f"【虚空限制】{src_player.seat}号处于【遁入虚空】状态，无法对他人造成伤害。")
                return
            if (
                src_player.seat == self.current_seat
                and src_player.bishop_damage_boost > 0
                and amount > 0
                and damage_kind != "card_duel"
            ):
                boost = src_player.bishop_damage_boost
                src_player.bishop_damage_boost = 0
                amount += boost
                self._add_log(f"【赐福增伤】{src_player.seat}号【{src_player.name}】本次伤害 +{boost}！")

        if reduce_max_hp > 0:
            target.max_hp = max(1, target.max_hp - reduce_max_hp)
        target.hp -= amount

        self._emit_event(
            "damage",
            {
                "source_seat": source_seat,
                "target_seat": target_seat,
                "amount": amount,
                "reduce_max_hp": reduce_max_hp,
                "hp_after": max(0, target.hp),
                "max_hp_after": target.max_hp,
                "damage_kind": damage_kind,
            },
        )
        max_hp_note = f"，同时最大生命值 -{reduce_max_hp}（当前上限：{target.max_hp}）" if reduce_max_hp > 0 else ""
        self._add_log(
            f"{target.seat}号【{target.name}】受到 {amount} 点伤害（当前血量：{max(0, target.hp)}）{max_hp_note}。"
        )

        if target.hp <= 0:
            can_save_cards = any(c["type"] in ("peach", "wine") for c in target.hand)
            if allow_self_save and can_save_cards and not target.sealed_active:
                self.active_prompt = {
                    "type": "self_save",
                    "target_seat": target.seat,
                    "source_seat": source_seat,
                    "force_instant_dead": force_instant_dead,
                }
                self._add_log(f"{target.seat}号【{target.name}】血量归零，可选择打出【桃】或【酒】自救。")
            else:
                if allow_self_save and target.sealed_active and can_save_cards:
                    self._add_log(f"{target.seat}号【{target.name}】处于【领主】领域压制中，无法打出牌自救！")
                self._handle_zero_hp(target, force_instant_dead=force_instant_dead)
        else:
            self._check_bounty_rogue(target)
            self._check_win_conditions()

    def _trigger_cactus_reflect(
        self,
        defender: PlayerState,
        source_seat: Optional[int],
        amount: int = 1,
        reduce_max_hp: int = 0,
        allow_self_save: bool = True,
        force_instant_dead: bool = False,
        damage_kind: Optional[str] = None,
    ) -> None:
        self._consume_echo_or_role_skill(
            defender,
            "cactus",
            "cactus_skill_used",
            "cactus_cooldown",
            self.settings.cactus_cooldown_turns,
        )
        self._reveal_skill_user(defender)
        source_player = self._player_by_seat(source_seat) if source_seat else None
        mitigated = min(2, max(1, int(amount)))
        remaining_dmg = max(0, int(amount) - 2)
        pen_note = f"（抵消 {mitigated} 点，超出 {remaining_dmg} 点仍生效）" if remaining_dmg > 0 else "（完全免伤）"
        self._add_log(
            f"【荆棘】{defender.seat}号【{defender.name}】（仙人掌）暴露身份{pen_note}"
            + (f"，对 {source_player.seat}号【{source_player.name}】反弹 1 点不可闪避伤害！" if source_player else "！")
        )
        self._add_feed(
            kind="skill_cactus",
            icon="cactus",
            badge="荆棘",
            actor=defender,
            target=source_player,
            detail=f"免{mitigated}伤反1♥" + (f" · 透{remaining_dmg}" if remaining_dmg > 0 else ""),
            accent="red",
        )
        self._emit_event(
            "skill_cactus",
            {"source_seat": defender.seat, "target_seat": source_seat, "mitigated": mitigated, "remaining": remaining_dmg},
        )
        if remaining_dmg > 0 and defender.status == "alive":
            self.effect_queue.insert(
                0,
                {
                    "type": "incoming_damage",
                    "target_seat": defender.seat,
                    "amount": remaining_dmg,
                    "reduce_max_hp": reduce_max_hp,
                    "source_seat": source_seat,
                    "kind": damage_kind,
                    "can_nullify": False,
                    "can_cactus": False,
                    "allow_self_save": allow_self_save,
                    "force_instant_dead": force_instant_dead,
                },
            )
        if source_player and source_player.status == "alive" and source_player.seat != defender.seat:
            self.effect_queue.insert(
                0,
                {
                    "type": "incoming_damage",
                    "target_seat": source_player.seat,
                    "amount": 1,
                    "source_seat": defender.seat,
                    "kind": "cactus_reflect",
                    "can_nullify": False,
                    "can_cactus": False,
                    "allow_self_save": True,
                },
            )

    def _process_queue(self) -> None:
        while self.phase == "playing" and self.active_prompt is None and self.effect_queue:
            eff = self.effect_queue.pop(0)
            etype = eff["type"]
            if etype == "strike_hit":
                target = self._player_by_seat(eff["target_seat"])
                is_undead_kill_shot = (
                    eff.get("kind") == "undead_wine_strike"
                    and target.status == "dying"
                    and self._is_immortal_undead_dying(target)
                )
                if target.status != "alive" and not is_undead_kill_shot:
                    continue
                source_seat = eff["source_seat"]
                dodges_required = 1 if is_undead_kill_shot else int(eff.get("dodges_required", 1))
                is_other = source_seat is not None and source_seat != target.seat
                dodge_count = sum(1 for c in target.hand if c["type"] == "dodge")
                can_dodge = not target.sealed_active and dodge_count >= dodges_required
                can_nullify = bool(
                    eff.get("can_nullify", True)
                    and is_other
                    and not target.sealed_active
                    and any(c["type"] == "nullify" for c in target.hand)
                )
                can_cactus = (
                    False
                    if is_undead_kill_shot
                    else bool(
                        is_other
                        and not target.sealed_active
                        and self._has_skill(target, "cactus")
                        and (
                            self._is_copying_echo(target, "cactus")
                            or (not target.cactus_skill_used and target.cactus_cooldown == 0)
                        )
                    )
                )
                if can_dodge or can_nullify or can_cactus:
                    self.active_prompt = {
                        "type": "dodge",
                        "target_seat": target.seat,
                        "source_seat": source_seat,
                        "kind": eff.get("kind", "strike"),
                        "amount": int(eff.get("amount", 1)),
                        "dodges_required": dodges_required,
                        "reduce_max_hp": int(eff.get("reduce_max_hp", 0)),
                        "can_dodge": can_dodge,
                        "can_nullify": can_nullify,
                        "can_cactus": can_cactus,
                    }
                    break
                if is_undead_kill_shot:
                    self._add_log(f"{target.seat}号【亡灵】无法防御【酒杀】，被彻底击杀出局！")
                    self._mark_thoroughly_dead(target, badge="酒杀亡灵", target_text="不灭被酒杀彻底出局")
                    continue
                if target.sealed_active and (
                    dodge_count >= dodges_required or any(c["type"] == "nullify" for c in target.hand)
                ):
                    self._add_log(f"{target.seat}号【{target.name}】处于【领主】封锁状态，无法防御！")
                self._apply_damage(
                    target_seat=target.seat,
                    amount=int(eff.get("amount", 1)),
                    source_seat=source_seat,
                    allow_self_save=True,
                    reduce_max_hp=int(eff.get("reduce_max_hp", 0)),
                    damage_kind=eff.get("kind"),
                )
            elif etype == "incoming_damage":
                target = self._player_by_seat(eff["target_seat"])
                if target.status != "alive":
                    continue
                source_seat = eff.get("source_seat")
                is_other = source_seat is not None and source_seat != target.seat
                can_nullify = bool(
                    eff.get("can_nullify", True)
                    and is_other
                    and not target.sealed_active
                    and any(c["type"] == "nullify" for c in target.hand)
                )
                can_cactus = bool(
                    eff.get("can_cactus", False)
                    and is_other
                    and not target.sealed_active
                    and self._has_skill(target, "cactus")
                    and (
                        self._is_copying_echo(target, "cactus")
                        or (not target.cactus_skill_used and target.cactus_cooldown == 0)
                    )
                )
                if can_nullify or can_cactus:
                    self.active_prompt = {
                        "type": "damage_react",
                        "target_seat": target.seat,
                        "source_seat": source_seat,
                        "kind": eff.get("kind", "damage"),
                        "amount": int(eff.get("amount", 1)),
                        "reduce_max_hp": int(eff.get("reduce_max_hp", 0)),
                        "allow_self_save": bool(eff.get("allow_self_save", True)),
                        "force_instant_dead": bool(eff.get("force_instant_dead", False)),
                        "can_nullify": can_nullify,
                        "can_cactus": can_cactus,
                    }
                    break
                self._apply_damage(
                    target_seat=target.seat,
                    amount=int(eff.get("amount", 1)),
                    source_seat=source_seat,
                    allow_self_save=bool(eff.get("allow_self_save", True)),
                    force_instant_dead=bool(eff.get("force_instant_dead", False)),
                    reduce_max_hp=int(eff.get("reduce_max_hp", 0)),
                    damage_kind=eff.get("kind"),
                )
            elif etype == "borrow_arrows_check":
                aoe_ctx = eff["aoe_ctx"]
                target = self._player_by_seat(eff["target_seat"])
                if target.status != "alive":
                    continue
                if not target.sealed_active and any(c["type"] == "borrow_arrows" for c in target.hand):
                    self.active_prompt = {
                        "type": "borrow_arrows",
                        "target_seat": target.seat,
                        "source_seat": aoe_ctx["source_seat"],
                        "aoe_type": aoe_ctx["aoe_type"],
                        "card_needed": aoe_ctx["card_needed"],
                        "aoe_ctx": aoe_ctx,
                    }
                    break
            elif etype == "aoe_step":
                aoe_ctx = eff["aoe_ctx"]
                target = self._player_by_seat(eff["target_seat"])
                if target.status != "alive":
                    continue
                if target.seat in aoe_ctx["borrowers"]:
                    self._add_log(
                        f"{target.seat}号【{target.name}】因已打出【草船借箭】，免受本次【{CARDS[aoe_ctx['aoe_type']]['name']}】伤害！"
                    )
                    continue
                needed = aoe_ctx["card_needed"]
                source_seat = aoe_ctx["source_seat"]
                can_card = not target.sealed_active and any(c["type"] == needed for c in target.hand)
                can_nullify = bool(
                    source_seat != target.seat
                    and not target.sealed_active
                    and any(c["type"] == "nullify" for c in target.hand)
                )
                can_cactus = bool(
                    source_seat != target.seat
                    and not target.sealed_active
                    and self._has_skill(target, "cactus")
                    and (
                        self._is_copying_echo(target, "cactus")
                        or (not target.cactus_skill_used and target.cactus_cooldown == 0)
                    )
                )
                if can_card or can_nullify or can_cactus:
                    self.active_prompt = {
                        "type": "aoe_respond",
                        "aoe_type": aoe_ctx["aoe_type"],
                        "card_needed": needed,
                        "target_seat": target.seat,
                        "source_seat": source_seat,
                        "can_card": can_card,
                        "can_nullify": can_nullify,
                        "can_cactus": can_cactus,
                        "aoe_ctx": aoe_ctx,
                    }
                    break
                if target.sealed_active and any(c["type"] in (needed, "nullify") for c in target.hand):
                    self._add_log(
                        f"{target.seat}号【{target.name}】处于【领主】领域压制中，无法打出【{CARDS[needed]['name']}】或【无懈可击】响应！"
                    )
                self._apply_damage(
                    target_seat=target.seat,
                    amount=1,
                    source_seat=source_seat,
                    allow_self_save=True,
                )
            elif etype == "aoe_finish":
                aoe_ctx = eff["aoe_ctx"]
                borrowers = list(aoe_ctx.get("borrowers") or [])
                if not borrowers:
                    continue
                gain_count = min(2, int(aoe_ctx.get("defended_count", 0)))
                needed = aoe_ctx["card_needed"]
                need_name = CARDS[needed]["name"]
                for b_seat in borrowers:
                    bp = self._player_by_seat(b_seat)
                    if bp.status != "alive":
                        continue
                    if gain_count > 0:
                        for _ in range(gain_count):
                            bp.hand.append({"id": uuid.uuid4().hex[:10], "type": needed})
                        self._add_log(
                            f"【草船借箭】结算完毕！{bp.seat}号【{bp.name}】成功收获 {gain_count} 张【{need_name}】！"
                        )
                        self._add_feed(
                            kind="borrow_arrows_gain",
                            icon="borrow_arrows",
                            badge=f"借箭 +{gain_count}{need_name}",
                            actor=bp,
                            target_text="草船收箭",
                            accent="blue",
                        )
                        self._emit_event(
                            "borrow_arrows_gain",
                            {"seat": bp.seat, "card_type": needed, "count": gain_count},
                        )
                    else:
                        self._add_log(
                            f"【草船借箭】结算完毕，场上无人打出【{need_name}】，{bp.seat}号【{bp.name}】本次未获得卡牌。"
                        )
            elif etype == "damage":
                self._apply_damage(
                    target_seat=eff["target_seat"],
                    amount=eff["amount"],
                    source_seat=eff.get("source_seat"),
                    allow_self_save=eff.get("allow_self_save", True),
                    force_instant_dead=eff.get("force_instant_dead", False),
                    reduce_max_hp=int(eff.get("reduce_max_hp", 0)),
                    damage_kind=eff.get("kind"),
                )
            elif etype == "zero_hp":
                t = self._player_by_seat(eff["target_seat"])
                if t.status == "alive":
                    self._handle_zero_hp(t, force_instant_dead=eff.get("force_instant_dead", False))
            elif etype == "trick_effect":
                target = self._player_by_seat(eff["target_seat"])
                source_seat = eff.get("source_seat")
                trick_kind = eff["trick_kind"]
                valid_target = (
                    target.status == "alive"
                    if trick_kind in ("anti_heal", "edict_anti_heal", "duel")
                    else target.status in ("alive", "dying")
                )
                if not valid_target:
                    continue
                can_nullify = bool(
                    source_seat is not None
                    and source_seat != target.seat
                    and not target.sealed_active
                    and any(c["type"] == "nullify" for c in target.hand)
                )
                if can_nullify:
                    trick_label_map = {
                        "steal": "顺手牵羊",
                        "dismantle": "过河拆桥",
                        "swap_hand": "偷梁换柱",
                        "duel": "决斗",
                        "anti_heal": "禁疗",
                        "edict_anti_heal": "天子敕令·禁疗",
                        "vampire_drain": "猩红吸取",
                    }
                    self.active_prompt = {
                        "type": "nullify_trick",
                        "target_seat": target.seat,
                        "source_seat": source_seat,
                        "trick_kind": trick_kind,
                        "card_name": trick_label_map.get(trick_kind, trick_kind),
                        "chaos_shifted": bool(eff.get("chaos_shifted")),
                    }
                    break
                self._execute_trick_effect(eff)
            elif etype == "vampire_drain":
                vp = self._player_by_seat(eff["vampire_seat"])
                tgt = self._player_by_seat(eff["target_seat"])
                if vp.status != "alive" or tgt.status != "alive" or vp.vampire_mark_target_seat != tgt.seat:
                    continue
                if self._is_ghost_void(tgt) or self._is_ghost_void(vp):
                    self._add_log(f"【猩红吸取】{tgt.seat}号【{tgt.name}】当前免疫来自 {vp.seat}号 的伤害，本次定时吸取未生效。")
                    continue
                can_nullify = bool(
                    vp.seat != tgt.seat
                    and not tgt.sealed_active
                    and any(c["type"] == "nullify" for c in tgt.hand)
                )
                if can_nullify:
                    self.active_prompt = {
                        "type": "nullify_trick",
                        "target_seat": tgt.seat,
                        "source_seat": vp.seat,
                        "trick_kind": "vampire_drain",
                        "card_name": "猩红吸取",
                    }
                    break
                self._execute_trick_effect(
                    {"trick_kind": "vampire_drain", "source_seat": vp.seat, "target_seat": tgt.seat}
                )
            elif etype == "advance_turn_continue":
                self._finish_advance_turn(int(eff["prev_seat"]))
                break

        if self.phase == "playing" and self.active_prompt is None and not self.effect_queue:
            if self._check_win_conditions():
                return
            cur = self._player_by_seat(self.current_seat)
            if not self._can_take_turn(cur):
                self._advance_turn(self.current_seat)

    def _begin_turn(self, seat: int) -> None:
        if self.phase != "playing":
            return
        self.current_seat = seat
        self.turn_number += 1
        self._turn_sequence += 1
        self.current_turn_acted = False
        self.attacks_used_this_turn = 0
        self.draws_taken_this_turn = 0
        self.discard_return_sub_phase = "end_turn"
        player = self._player_by_seat(seat)
        player.wine_used_this_turn = False
        player.wine_carried_from_prev_turn = bool(player.wine_buff)
        player.bishop_damage_boost = 0

        # Cooldown decrements on own turn start
        if player.cactus_cooldown > 0:
            player.cactus_cooldown -= 1
            if player.cactus_cooldown == 0 and player.role == "cactus":
                self._add_log(f"{player.seat}号【仙人掌】的【荆棘】冷却已重置！")
        if player.madman_cooldown > 0:
            player.madman_cooldown -= 1
        if player.killer_cooldown > 0:
            player.killer_cooldown -= 1
            if player.killer_cooldown == 0 and player.role == "killer":
                self._add_log(f"{player.seat}号【杀手】的【斩杀】冷却已重置！")
        if player.lord_cooldown > 0:
            player.lord_cooldown -= 1
            if player.lord_cooldown == 0 and player.role == "lord":
                self._add_log(f"{player.seat}号【领主】的【领域压制】冷却已重置！")
        if player.assassin_cooldown > 0:
            player.assassin_cooldown -= 1
            if player.assassin_cooldown == 0 and player.role == "assassin":
                self._add_log(f"{player.seat}号【刺客】的【刺杀】冷却已重置！")
        if player.reaper_cooldown > 0:
            player.reaper_cooldown -= 1
            if player.reaper_cooldown == 0 and player.role == "reaper":
                self._add_log(f"{player.seat}号【死神】的【死亡收割】冷却已重置！")
        if player.loyalist_cooldown > 0:
            player.loyalist_cooldown -= 1
            if player.loyalist_cooldown == 0 and player.role == "loyalist":
                self._add_log(f"{player.seat}号【忠臣】的【忠烈自爆】冷却已重置！")
        if player.guard_cooldown > 0:
            player.guard_cooldown -= 1
            if player.guard_cooldown == 0 and player.role == "guard":
                self._add_log(f"{player.seat}号【守卫】的【生命守护】冷却已重置！")
        if player.cowboy_cooldown > 0:
            player.cowboy_cooldown -= 1
            if player.cowboy_cooldown == 0 and player.role == "cowboy":
                self._add_log(f"{player.seat}号【牛仔】的【午时已到】冷却已重置！")
        if player.knight_cooldown > 0:
            player.knight_cooldown -= 1
            if player.knight_cooldown == 0 and player.role == "knight":
                self._add_log(f"{player.seat}号【骑士】的【骑士决斗】冷却已重置！")
        if player.doctor_cooldown > 0:
            player.doctor_cooldown -= 1
            if player.doctor_cooldown == 0 and player.role == "doctor":
                self._add_log(f"{player.seat}号【医生】的【起死回生】冷却已重置！")
        if player.detective_cooldown > 0:
            player.detective_cooldown -= 1
            if player.detective_cooldown == 0 and player.role == "detective":
                self._add_log(f"{player.seat}号【侦探】的【真相大白】冷却已重置！")
        if player.demon_cooldown > 0:
            player.demon_cooldown -= 1
            if player.demon_cooldown == 0 and player.role == "demon":
                self._add_log(f"{player.seat}号【恶魔之子】的【生死单挑】冷却已重置！")
        if player.cowboy_recover_turns > 0:
            player.cowboy_recover_turns -= 1
            if player.cowboy_recover_turns == 0 and player.role == "cowboy":
                player.cowboy_skill_used = False
                self._add_log(f"【技能恢复】{player.seat}号【牛仔】的【午时已到】已冷却完毕，可再次使用！")
        if player.knight_recover_turns > 0:
            player.knight_recover_turns -= 1
            if player.knight_recover_turns == 0 and player.role == "knight":
                player.knight_skill_used = False
                self._add_log(f"【技能恢复】{player.seat}号【骑士】的【骑士决斗】已冷却完毕，可再次使用！")
        if player.lord_recover_turns > 0:
            player.lord_recover_turns -= 1
            if player.lord_recover_turns == 0 and player.role == "lord":
                player.lord_skill_used = False
                self._add_log(f"【技能恢复】{player.seat}号【领主】的【领域压制】已冷却完毕，可再次使用！")
        if player.echo_cooldown > 0:
            player.echo_cooldown -= 1
            if player.echo_cooldown == 0 and player.role == "echo":
                self._add_log(f"{player.seat}号【回声】的【人格复制】冷却已重置！")
        if player.vampire_cooldown > 0:
            player.vampire_cooldown -= 1
            if player.vampire_cooldown == 0 and player.role == "vampire":
                self._add_log(f"{player.seat}号【吸血鬼】的【猩红注入】冷却已重置！")
        if player.ghost_cooldown > 0:
            player.ghost_cooldown -= 1
            if player.ghost_cooldown == 0 and player.role == "ghost":
                self._add_log(f"{player.seat}号【幽灵】的【遁入虚空】冷却已重置！")
        if player.ghost_void_turns > 0:
            player.ghost_void_turns -= 1
            if player.ghost_void_turns == 0:
                if player.role == "ghost":
                    self._consume_skill_use(
                        player, "ghost_skill_used", "ghost_cooldown", self.settings.ghost_cooldown_turns
                    )
                cd_note = (
                    f"，开始 {self.settings.ghost_cooldown_turns} 回合冷却"
                    if (player.role == "ghost" and self.settings.ghost_cooldown_turns > 0)
                    else ("，技能已耗尽" if player.role == "ghost" else "")
                )
                self._add_log(
                    f"【虚空消散】{player.seat}号【{player.name}】的【遁入虚空】状态已结束，恢复可被选中状态{cd_note}。"
                )
        if player.succubus_cooldown > 0:
            player.succubus_cooldown -= 1
            if player.succubus_cooldown == 0 and player.role == "succubus":
                self._add_log(f"{player.seat}号【魅魔】的【魅惑】冷却已重置！")
        if (
            player.role == "alchemist"
            and self.settings.alchemist_cooldown_turns > 0
            and player.alchemist_charges < 2
            and player.alchemist_recharge_turns > 0
        ):
            player.alchemist_recharge_turns -= 1
            if player.alchemist_recharge_turns == 0:
                player.alchemist_charges = min(2, player.alchemist_charges + 1)
                self._add_log(
                    f"【炼金充能】{player.seat}号【炼金术师】恢复 1 层【炼金术】（当前：{player.alchemist_charges}/2 层）！"
                )
                if player.alchemist_charges < 2:
                    player.alchemist_recharge_turns = self.settings.alchemist_cooldown_turns + 1
        if player.bishop_cooldown > 0:
            player.bishop_cooldown -= 1
            if player.bishop_cooldown == 0 and player.role == "bishop":
                self._add_log(f"{player.seat}号【主教】的【赐福】冷却已重置！")
        if player.emperor_cooldown > 0:
            player.emperor_cooldown -= 1
            if player.emperor_cooldown == 0 and player.role == "emperor":
                self._add_log(f"{player.seat}号【皇帝】的【御驾亲征】冷却已重置！")
        if player.emperor_ward_turns > 0:
            player.emperor_ward_turns -= 1
            if player.emperor_ward_turns == 0:
                self._finish_emperor_ward(player, reason="2回合效果结束")
        if player.thief_cooldown > 0:
            player.thief_cooldown -= 1
            if player.thief_cooldown == 0 and player.role == "thief":
                self._add_log(f"{player.seat}号【窃贼】的【盗窃】冷却已重置！")

        # Bishop blessing turn-start random proc
        if player.status == "alive" and player.bishop_blessing_turns > 0:
            player.bishop_blessing_turns -= 1
            self._trigger_bishop_blessing(player)
            if player.bishop_blessing_turns == 0 and player.bishop_blessing_source_seat is not None:
                self._finish_bishop_effect_for(player, reason="3回合赐福全部生效")

        # Vampire mark tick on caster's turn start (triggers periodic drain on turns 1, 3, 5, 7; expires after turn 8 & starts CD)
        vampire_drain_queued = False
        if player.vampire_mark_target_seat is not None:
            v_tgt = self._player_by_seat(player.vampire_mark_target_seat)
            if player.status != "alive" or v_tgt.status != "alive":
                self._break_vampire_marks_for(v_tgt, reason="一方濒死或出局", start_cd=True)
            else:
                player.vampire_mark_turns += 1
                tick_num = player.vampire_mark_turns
                if tick_num in (1, 3, 5, 7):
                    self.effect_queue.append(
                        {"type": "vampire_drain", "vampire_seat": player.seat, "target_seat": v_tgt.seat}
                    )
                    vampire_drain_queued = True
                if tick_num >= 8:
                    player.vampire_mark_target_seat = None
                    player.vampire_mark_turns = 0
                    if player.role == "vampire":
                        self._consume_skill_use(
                            player,
                            "vampire_skill_used",
                            "vampire_cooldown",
                            self.settings.vampire_cooldown_turns,
                        )
                    cd_note = (
                        f"，开始 {self.settings.vampire_cooldown_turns} 回合冷却"
                        if (player.role == "vampire" and self.settings.vampire_cooldown_turns > 0)
                        else ""
                    )
                    self._add_log(
                        f"【猩红到期】{player.seat}号与 {v_tgt.seat}号 的【猩红注入】8回合标记已自动结束{cd_note}！"
                    )
                    self._emit_event(
                        "vampire_mark_ended",
                        {"vampire_seat": player.seat, "target_seat": v_tgt.seat, "reason": "8回合期满"},
                    )

        # Promote deferred Lord seal
        if player.sealed_pending:
            player.sealed_pending = False
            player.sealed_active = True

        # Active poison turn-start damage tick (after initial 2nd-turn-end trigger)
        if player.status == "alive" and player.poison_stage == "active":
            player.poison_revealed = True
            self._add_log(f"【剧毒发作】{player.seat}号【{player.name}】回合开始毒发，失去 1 点生命！")
            self._add_feed(
                kind="poison_damage",
                icon="poison",
                badge="毒发 -1♥",
                actor=player,
                target_text="回合初毒伤",
                accent="purple",
            )
            self._emit_event("poison_damage", {"target_seat": player.seat, "amount": 1, "first_reveal": False})
            self._apply_damage(player.seat, 1, source_seat=None, allow_self_save=True)
            if self.phase != "playing":
                return
            if player.status != "alive" and self.active_prompt is None:
                self._advance_turn(seat)
                return

        # Cowboy charging increment on Cowboy's turn start
        if self._has_skill(player, "cowboy") and player.cowboy_target_seat is not None:
            tgt = self._player_by_seat(player.cowboy_target_seat)
            if tgt.status != "alive":
                player.cowboy_target_seat = None
                player.cowboy_charge = 0
                if self._is_copying_echo(player, "cowboy"):
                    self._complete_echo_copy_use(player)
            else:
                if player.cowboy_charge < tgt.hp:
                    player.cowboy_charge = min(tgt.hp, player.cowboy_charge + 1)
                    self._add_log(
                        f"【午时已到】{player.seat}号【牛仔】蓄力提升至 {player.cowboy_charge} 点伤害（锁定 {tgt.seat}号【{tgt.name}】）！"
                    )
                    self._add_feed(
                        kind="cowboy_charge",
                        icon="cowboy",
                        badge=f"午时蓄力 {player.cowboy_charge}⚡",
                        actor=player,
                        target=tgt,
                        accent="gold",
                    )
                    self._emit_event(
                        "cowboy_charge",
                        {"seat": player.seat, "target_seat": tgt.seat, "charge": player.cowboy_charge},
                    )

        # Cowboy charging or Lord seal forbids draw phase
        if player.sealed_active:
            self.sub_phase = "action"
            self.draws_remaining = 0
            self._add_log(f"--- 第 {self.turn_number} 回合：{player.seat}号【{player.name}】被【领主】领域压制，跳过抽牌且无法出牌 ---")
        elif self._has_skill(player, "cowboy") and player.cowboy_target_seat is not None:
            self.sub_phase = "action"
            self.draws_remaining = 0
            self._add_log(f"--- 第 {self.turn_number} 回合：{player.seat}号【牛仔】蓄力锁定中，跳过抽牌且无法出牌 ---")
        elif self.settings.draw_per_turn > 0:
            is_immortal_undead = self._is_immortal_undead_dying(player)
            self.sub_phase = "draw"
            self.draws_remaining = min(1, self.settings.draw_per_turn) if is_immortal_undead else self.settings.draw_per_turn
            immortal_note = "（亡灵不灭阶段：仅可摸1张牌、对他人用桃/净化）" if is_immortal_undead else ""
            self._add_log(f"--- 第 {self.turn_number} 回合：{player.seat}号【{player.name}】回合开始{immortal_note} ---")
        else:
            self.draws_remaining = 0
            self._add_log(f"--- 第 {self.turn_number} 回合：{player.seat}号【{player.name}】回合开始 ---")
            self._enter_action_or_pre_discard(player)

        self._emit_event(
            "turn_started",
            {"seat": seat, "turn": self.turn_number, "draws_remaining": self.draws_remaining},
        )
        if vampire_drain_queued:
            self._process_queue()

    def _tick_dying_for_crossed_seats(self, crossed_seats: set[int]) -> bool:
        """Advance dying-round timers across `crossed_seats`. Returns True if the game ended."""
        for p in self.players:
            if (
                self.settings.dying_rounds > 0
                and p.status == "dying"
                and not self._has_skill(p, "undead")
                and p.dying_trigger_seat in crossed_seats
            ):
                p.dying_rounds_left -= 1
                if p.dying_rounds_left <= 0:
                    if (p.role == "mom" and not p.mom_passive_used) or self._is_copying_echo(p, "mom"):
                        is_echo_mom = self._is_copying_echo(p, "mom")
                        if not is_echo_mom:
                            p.mom_passive_used = True
                        p.status = "alive"
                        p.hp = 1
                        p.dying_trigger_seat = None
                        p.dying_rounds_left = 0
                        p.poison_stage = None
                        p.poison_ticks_remaining = 0
                        p.poison_revealed = False
                        self._add_log(
                            f"【母爱复苏】{p.seat}号【{p.name}】（{ROLES[p.role]['name']}）首次濒死救援轮数耗尽，触发被动回复 1 血复活并暴露身份！"
                        )
                        self._add_feed(
                            kind="mom_passive",
                            icon="mom",
                            badge="母爱复苏",
                            actor=p,
                            target_text="1血复活·身份暴露",
                            accent="green",
                        )
                        self._emit_event("mom_passive_revive", {"seat": p.seat})
                        self._reveal_player(p)
                        if is_echo_mom:
                            self._complete_echo_copy_use(p)
                        if self._check_win_conditions():
                            return True
                    else:
                        self._add_log(f"{p.seat}号【{p.name}】濒死救援轮数耗尽，彻底死亡出局！")
                        self._mark_thoroughly_dead(p, badge="濒死出局", target_text="救援超时阵亡")
                        if self._check_win_conditions():
                            return True
                else:
                    self._add_log(f"{p.seat}号【{p.name}】濒死剩余 {p.dying_rounds_left} 轮。")

            if (
                self._has_skill(p, "undead")
                and p.status in ("dying", "dead")
                and p.dying_trigger_seat in crossed_seats
            ):
                p.undead_dying_rounds_elapsed += 1
                if (
                    p.status == "dying"
                    and p.undead_dying_rounds_elapsed >= 1
                    and not p.undead_immortal_revealed
                ):
                    p.undead_immortal_revealed = True
                    p.dying_rounds_left = 0
                    self._add_log(
                        f"【亡灵不灭】{p.seat}号【{p.name}】濒死超过 1 轮仍未消散，暴露身份并显现【不灭】效果（仅限【斩】或【酒杀】击杀）！"
                    )
                    self._add_feed(
                        kind="undead_immortal",
                        icon="undead",
                        badge="亡灵·不灭",
                        actor=p,
                        target_text="超时复活缩血上限",
                        accent="purple",
                    )
                    self._emit_event("undead_immortal", {"seat": p.seat})
                    self._reveal_player(p)
        return False

    def _finish_advance_turn(self, prev_seat: int) -> None:
        if self.phase != "playing":
            return
        next_seat: Optional[int] = None
        for step in range(1, self.num_players + 1):
            candidate = ((prev_seat - 1 + step) % self.num_players) + 1
            if self._can_take_turn(self._player_by_seat(candidate)):
                next_seat = candidate
                break

        if next_seat is None:
            if self._check_win_conditions():
                return
            all_seats = set(range(1, self.num_players + 1))
            max_rounds = max(2, self.settings.dying_rounds + 2)
            for _ in range(max_rounds):
                if self._tick_dying_for_crossed_seats(all_seats):
                    return
                for step in range(1, self.num_players + 1):
                    candidate = ((prev_seat - 1 + step) % self.num_players) + 1
                    if self._can_take_turn(self._player_by_seat(candidate)):
                        next_seat = candidate
                        break
                if next_seat is not None:
                    break
            if next_seat is None:
                self._check_win_conditions()
                return

        crossed_seats = set(self._seats_in_cw_arc(prev_seat, next_seat))
        if self._tick_dying_for_crossed_seats(crossed_seats):
            return

        # Re-check next_seat in case a Mom revived or an Undead transitioned into immortal dying along crossed_seats
        for step in range(1, self.num_players + 1):
            candidate = ((prev_seat - 1 + step) % self.num_players) + 1
            if self._can_take_turn(self._player_by_seat(candidate)):
                next_seat = candidate
                break

        self._begin_turn(next_seat)

    def _advance_turn(self, prev_seat: int) -> None:
        if self.phase != "playing":
            return
        prev_player = self._player_by_seat(prev_seat)
        prev_player.bishop_damage_boost = 0
        if prev_player.wine_buff and prev_player.wine_carried_from_prev_turn:
            prev_player.wine_buff = False
            prev_player.wine_carried_from_prev_turn = False
            self._add_log(f"{prev_player.seat}号【{prev_player.name}】上回合保留的【酒】效果在本回合结束时消散。")
        if prev_player.sealed_active:
            prev_player.sealed_active = False
            prev_player.lord_seal_source_seat = None
            self._add_log(f"{prev_player.seat}号【{prev_player.name}】的【领主】领域压制效果已结束。")
        if prev_player.anti_heal_turns > 0:
            prev_player.anti_heal_turns -= 1
            if prev_player.anti_heal_turns == 0:
                self._add_log(f"{prev_player.seat}号【{prev_player.name}】的【禁疗】状态已解除。")

        if prev_player.status == "alive" and prev_player.poison_stage == "pending":
            prev_player.poison_ticks_remaining -= 1
            if prev_player.poison_ticks_remaining <= 0:
                prev_player.poison_stage = "active"
                prev_player.poison_revealed = True
                self._add_log(f"【剧毒发作！】{prev_player.seat}号【{prev_player.name}】体内毒素爆发，失去 1 点生命（已显现【中毒】）！")
                self._add_feed(
                    kind="poison_damage",
                    icon="poison",
                    badge="毒发显形 -1♥",
                    actor=prev_player,
                    target_text="已显现中毒",
                    accent="purple",
                )
                self._emit_event("poison_damage", {"target_seat": prev_player.seat, "amount": 1, "first_reveal": True})
                self._apply_damage(prev_player.seat, 1, source_seat=None, allow_self_save=True)
                if self.phase != "playing":
                    return
                if self.active_prompt is not None or self.effect_queue:
                    self.effect_queue.append({"type": "advance_turn_continue", "prev_seat": prev_seat})
                    return

        self._finish_advance_turn(prev_seat)

    # ------------------------------------------------------------------
    # Public action dispatcher
    # ------------------------------------------------------------------

    def perform_action(self, player_id: str, action: Dict[str, Any]) -> None:
        if self.phase == "game_over":
            raise GameError("游戏已结束。")
        if not isinstance(action, dict):
            raise GameError("操作请求格式无效。")

        actor = self._player_by_id(player_id)
        atype = action.get("type")

        if atype == "peek":
            self._action_peek(actor, action)
        elif atype == "draw_card":
            self._action_draw_card(actor)
        elif atype == "finish_draw":
            self._action_finish_draw(actor)
        elif atype == "play_strike":
            self._action_play_strike(actor, action)
        elif atype == "play_slash":
            self._action_play_slash(actor, action)
        elif atype == "play_peach_heal":
            self._action_play_peach_heal(actor, action)
        elif atype == "play_peach_revive":
            self._action_play_peach_revive(actor, action)
        elif atype == "play_wine":
            self._action_play_wine(actor, action)
        elif atype == "play_crossbow":
            self._action_play_crossbow(actor, action)
        elif atype == "play_steal":
            self._action_play_steal(actor, action)
        elif atype == "play_dismantle":
            self._action_play_dismantle(actor, action)
        elif atype == "play_duel":
            self._action_play_duel(actor, action)
        elif atype == "play_harvest":
            self._action_play_harvest(actor, action)
        elif atype == "play_savage_assault":
            self._action_play_aoe(actor, action, "savage_assault", "strike")
        elif atype == "play_arrow_barrage":
            self._action_play_aoe(actor, action, "arrow_barrage", "dodge")
        elif atype == "play_ex_nihilo":
            self._action_play_ex_nihilo(actor, action)
        elif atype == "play_swap_hand":
            self._action_play_swap_hand(actor, action)
        elif atype == "play_imperial_edict":
            self._action_play_imperial_edict(actor, action)
        elif atype == "play_miracle_heal":
            self._action_play_miracle_heal(actor, action)
        elif atype == "play_purify":
            self._action_play_purify(actor, action)
        elif atype == "play_anti_heal":
            self._action_play_anti_heal(actor, action)
        elif atype == "play_poison":
            self._action_play_poison(actor, action)
        elif atype == "play_peach_garden":
            self._action_play_peach_garden(actor, action)
        elif atype == "play_chaos":
            self._action_play_chaos(actor, action)
        elif atype == "end_turn":
            self._action_end_turn(actor)
        elif atype == "discard":
            self._action_discard(actor, action)
        elif atype == "respond_dodge":
            self._action_respond_dodge(actor, action)
        elif atype == "respond_aoe":
            self._action_respond_aoe(actor, action)
        elif atype == "respond_borrow_arrows":
            self._action_respond_borrow_arrows(actor, action)
        elif atype == "respond_damage_react":
            self._action_respond_damage_react(actor, action)
        elif atype == "respond_nullify_trick":
            self._action_respond_nullify_trick(actor, action)
        elif atype == "respond_pick_target_card":
            self._action_respond_pick_target_card(actor, action)
        elif atype == "respond_card_duel":
            self._action_respond_card_duel(actor, action)
        elif atype == "respond_harvest_pick":
            self._action_respond_harvest_pick(actor, action)
        elif atype == "respond_self_save":
            self._action_respond_self_save(actor, action)
        elif atype == "respond_lord_reveal":
            self._action_respond_lord_reveal(actor, action)
        elif atype == "respond_duel":
            self._action_respond_duel(actor, action)
        elif atype == "skill_guard":
            self._action_skill_guard(actor, action)
        elif atype == "skill_loyalist":
            self._action_skill_loyalist(actor)
        elif atype == "skill_cowboy_lock":
            self._action_skill_cowboy_lock(actor, action)
        elif atype == "skill_cowboy_fire":
            self._action_skill_cowboy_fire(actor)
        elif atype == "skill_knight":
            self._action_skill_knight(actor, action)
        elif atype == "skill_doctor":
            self._action_skill_doctor(actor, action)
        elif atype == "skill_detective":
            self._action_skill_detective(actor, action)
        elif atype == "skill_killer":
            self._action_skill_killer(actor, action)
        elif atype == "skill_assassin":
            self._action_skill_assassin(actor, action)
        elif atype == "skill_lord":
            self._action_skill_lord(actor, action)
        elif atype == "skill_reaper":
            self._action_skill_reaper(actor, action)
        elif atype == "skill_madman":
            self._action_skill_madman(actor)
        elif atype == "skill_demon":
            self._action_skill_demon(actor, action)
        elif atype == "skill_echo":
            self._action_skill_echo(actor, action)
        elif atype == "skill_vampire":
            self._action_skill_vampire(actor, action)
        elif atype == "skill_ghost":
            self._action_skill_ghost(actor)
        elif atype == "skill_succubus":
            self._action_skill_succubus(actor, action)
        elif atype == "skill_alchemist":
            self._action_skill_alchemist(actor, action)
        elif atype == "skill_bishop":
            self._action_skill_bishop(actor, action)
        elif atype == "skill_emperor":
            self._action_skill_emperor(actor, action)
        elif atype == "skill_thief":
            self._action_skill_thief(actor, action)
        else:
            raise GameError(f"不支持的操作类型：{atype}")

    # ------------------------------------------------------------------
    # Action handlers
    # ------------------------------------------------------------------

    def _trickster_disguise_for(self, viewer: PlayerState) -> str:
        if viewer.faction == "mom":
            pool = [r for r in MOM_POOL_ROLES if r != "mom" and r != viewer.role]
            if not pool:
                pool = [r for r in MOM_POOL_ROLES if r != viewer.role]
            return self.rng.choice(pool)
        if viewer.faction == "killer":
            pool = [r for r in KILLER_POOL_ROLES if r != viewer.role]
            return self.rng.choice(pool)
        pool = [r for r in (MOM_POOL_ROLES + KILLER_POOL_ROLES) if r != "mom" and r != viewer.role]
        return self.rng.choice(pool)

    def _action_peek(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if self.phase != "peeking":
            raise GameError("当前不是开局查看身份阶段。")
        if actor.peeked_target is not None:
            raise GameError("你已经查看过一名玩家的身份了。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能选择查看自己的身份。")
        target = self._player_by_seat(target_seat)

        actor.peeked_target = target_seat
        perceived_role = (
            self._trickster_disguise_for(actor)
            if target.role == "trickster"
            else target.role
        )
        actor.known_roles[target_seat] = perceived_role

        if actor.role == "bounty" and not actor.bounty_rogue and not actor.bounty_rogue_triggered and not actor.charmed_to_killer and not actor.charmed_to_echo:
            joined_faction = ROLES[perceived_role]["faction"]
            if joined_faction in ("mom", "killer", "demon", "trickster", "echo"):
                actor.faction = joined_faction
                actor.bounty_joined_faction = joined_faction
                self._emit_event("bounty_contract", {"seat": actor.seat, "faction": joined_faction})

        if self.settings.notify_peeked:
            target.peeked_by.append(actor.seat)

        self._emit_event("peek_done", {"seat": actor.seat})

        if all(p.peeked_target is not None for p in self.players):
            self.phase = "playing"
            self._build_and_shuffle_deck()
            for p in self.players:
                if self.settings.initial_hand_size > 0:
                    self._draw_cards(p, self.settings.initial_hand_size)
            self._add_log("所有玩家查看完毕！发牌完成，1号玩家开始第一回合。")
            self._begin_turn(1)

    def _enter_action_or_pre_discard(self, actor: PlayerState) -> None:
        if len(actor.hand) > self.settings.max_hand_size:
            self.sub_phase = "discard"
            self.discard_return_sub_phase = "action"
            excess = len(actor.hand) - self.settings.max_hand_size
            self._add_log(
                f"{actor.seat}号【{actor.name}】抽牌后手牌超出上限（{len(actor.hand)}/{self.settings.max_hand_size}），须先弃置 {excess} 张牌才能出牌。"
            )
        else:
            self.discard_return_sub_phase = "end_turn"
            self.sub_phase = "action"

    def _action_draw_card(self, actor: PlayerState) -> None:
        if self.phase != "playing" or self.active_prompt is not None:
            raise GameError("当前无法抽牌。")
        if self.current_seat != actor.seat or self.sub_phase != "draw":
            raise GameError("当前不在你的抽牌阶段。")
        if not self._can_take_turn(actor):
            raise GameError("只有存活或处于不灭阶段的亡灵玩家才能抽牌。")
        if actor.sealed_active:
            raise GameError("你已被【领主】领域压制，无法抽牌。")
        if actor.cowboy_target_seat is not None:
            raise GameError("牛仔蓄力期间无法抽牌。")
        if self.draws_remaining <= 0:
            raise GameError("本回合已达到最大抽牌数。")

        drawn = self._draw_cards(actor, 1)
        if not drawn:
            self.draws_remaining = 0
            self._add_log("牌堆与弃牌堆均已空，结束抽牌。")
            self._enter_action_or_pre_discard(actor)
            return

        card = drawn[0]
        self._mark_turn_acted(actor)
        self.draws_remaining -= 1
        self.draws_taken_this_turn += 1
        self._add_log(f"{actor.seat}号【{actor.name}】抽取了第 {self.draws_taken_this_turn} 张牌。")
        self._add_draw_feed(
            actor=actor,
            kind="draw",
            badge="抽牌",
            detail=f"第 {self.draws_taken_this_turn} 张",
            accent="blue",
        )
        self._emit_event(
            "card_drawn",
            {
                "seat": actor.seat,
                "card_type": card["type"],
                "card_id": card["id"],
                "remaining": self.draws_remaining,
            },
        )
        if self.draws_remaining <= 0:
            self._enter_action_or_pre_discard(actor)

    def _action_finish_draw(self, actor: PlayerState) -> None:
        if self.phase != "playing" or self.active_prompt is not None:
            raise GameError("当前无法结束抽牌。")
        if self.current_seat != actor.seat or self.sub_phase != "draw":
            raise GameError("当前不在你的抽牌阶段。")
        if not self._can_take_turn(actor):
            raise GameError("只有存活或处于不灭阶段的亡灵玩家才能操作。")

        if self.draws_taken_this_turn == 0:
            self._add_log(f"{actor.seat}号【{actor.name}】选择不抽牌。")
            self._add_draw_feed(
                actor=actor,
                kind="skip_draw",
                badge="不抽牌",
                detail="跳过摸牌",
                accent="gray",
            )
        self.draws_remaining = 0
        self._enter_action_or_pre_discard(actor)

    def _require_own_action_phase(self, actor: PlayerState) -> None:
        if self.phase != "playing":
            raise GameError("当前不在对局阶段。")
        if self.active_prompt is not None:
            raise GameError("请先完成当前的响应。")
        if self.current_seat != actor.seat or self.sub_phase != "action":
            raise GameError("现在不是你的出牌阶段。")
        if not self._can_take_turn(actor):
            raise GameError("你当前无法出牌。")

    def _require_can_play_cards(
        self,
        actor: PlayerState,
        allow_purify_break: bool = False,
        allowed_in_immortal_undead: bool = False,
    ) -> None:
        self._require_own_action_phase(actor)
        if self._is_immortal_undead_dying(actor) and not allowed_in_immortal_undead:
            raise GameError("【亡灵】处于不灭濒死阶段，只能对其他玩家使用【桃】或【净化】，以及用【闪】躲避【斩】。")
        if actor.sealed_active and not (allow_purify_break and self.settings.purify_cleans_skills):
            raise GameError("你当前被【领主】领域压制，本回合无法出牌！")
        if self._has_skill(actor, "cowboy") and actor.cowboy_target_seat is not None and not (
            allow_purify_break and self.settings.purify_cleans_skills
        ):
            raise GameError("牛仔蓄力期间无法出牌，只能选择开枪或结束回合。")

    def _consume_wine_bonus(self, actor: PlayerState) -> int:
        if actor.wine_buff:
            actor.wine_buff = False
            actor.wine_carried_from_prev_turn = False
            return 1
        return 0

    def _resolve_chaos_target(
        self, actor: PlayerState, intended_seat: int, allow_dying: bool = False
    ) -> tuple[PlayerState, bool]:
        if not actor.chaos_active:
            return self._player_by_seat(intended_seat), False
        actor.chaos_active = False
        statuses = ("alive", "dying") if allow_dying else ("alive",)
        pool = [
            p
            for p in self.players
            if p.status in statuses and (p.seat == actor.seat or not self._is_ghost_void(p))
        ]
        if not pool:
            return self._player_by_seat(intended_seat), False
        chosen = self.rng.choice(pool)
        shifted = chosen.seat != intended_seat
        if shifted:
            self._emit_event("chaos_triggered", {"seat": actor.seat, "kind": "redirect"})
        return chosen, shifted

    def _action_play_strike(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        if self.attacks_used_this_turn >= 1:
            raise GameError("每回合只能发动一次攻击（杀、斩或诸葛连弩）。")
        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己使用【杀】。")
        intended = self._player_by_seat(target_seat)
        self._assert_can_target_by_card(actor, intended, offensive=True)
        wine_active = bool(actor.wine_buff)
        killing_dying_undead = (
            wine_active
            and intended.status == "dying"
            and self._has_skill(intended, "undead")
            and intended.undead_immortal_revealed
        )
        if intended.status != "alive" and not killing_dying_undead:
            if (
                intended.status == "dying"
                and self._has_skill(intended, "undead")
                and intended.undead_immortal_revealed
            ):
                raise GameError("普通【杀】无法击杀不灭【亡灵】，请使用【斩】或【酒杀】！")
            raise GameError("目标不是存活状态。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "strike")
        self._discard_card(card)
        self._mark_turn_acted(actor)
        self.attacks_used_this_turn += 1
        bonus = self._consume_wine_bonus(actor)
        dmg = 1 + bonus
        dodges_required = 2 if bonus > 0 else 1

        target, shifted = self._resolve_chaos_target(actor, target_seat, allow_dying=False)
        chaos_prefix = "[混乱] " if shifted else ""

        if bonus > 0 and target.status == "dying" and self._is_immortal_undead_dying(target):
            self._add_log(
                f"{chaos_prefix}{actor.seat}号【{actor.name}】对不灭状态的【亡灵】{target.seat}号【{target.name}】打出了【酒杀】（亡灵可用1张【闪】或【无懈可击】躲避）！"
            )
            self._add_feed(
                kind="play_strike",
                icon="strike",
                badge=f"{chaos_prefix}酒杀亡灵",
                actor=actor,
                target=target,
                detail="1闪或无懈可躲",
                accent="red",
            )
            self._emit_event("card_strike", {"source_seat": actor.seat, "target_seat": target.seat, "damage": dmg})
            self.effect_queue.append(
                {
                    "type": "strike_hit",
                    "source_seat": actor.seat,
                    "target_seat": target.seat,
                    "amount": dmg,
                    "dodges_required": 1,
                    "kind": "undead_wine_strike",
                }
            )
            self._process_queue()
            return

        wine_note = f"（酒+1，伤害{dmg}，需2闪）" if bonus > 0 else ""
        self._add_log(f"{chaos_prefix}{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】打出了【杀】{wine_note}！")
        self._add_feed(
            kind="play_strike",
            icon="strike",
            badge=f"{chaos_prefix}杀{'·酒' if bonus > 0 else ''}",
            actor=actor,
            target=target,
            detail=f"{dmg}伤/需{dodges_required}闪" if bonus > 0 else "",
            accent="red",
        )
        self._emit_event("card_strike", {"source_seat": actor.seat, "target_seat": target.seat, "damage": dmg})

        self.effect_queue.append(
            {
                "type": "strike_hit",
                "source_seat": actor.seat,
                "target_seat": target.seat,
                "amount": dmg,
                "dodges_required": dodges_required,
                "kind": "strike",
            }
        )
        self._process_queue()

    def _action_play_slash(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        if self.attacks_used_this_turn >= 1:
            raise GameError("每回合只能发动一次攻击（杀、斩或诸葛连弩）。")
        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己使用【斩】。")
        intended = self._player_by_seat(target_seat)
        self._assert_can_target_by_card(actor, intended, offensive=True)

        killing_dying_undead = (
            intended.status == "dying"
            and self._has_skill(intended, "undead")
            and intended.undead_immortal_revealed
        )
        if intended.status != "alive" and not killing_dying_undead:
            raise GameError("只能对存活玩家或已触发【不灭】的濒死【亡灵】使用【斩】。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "slash")
        self._discard_card(card)
        self._mark_turn_acted(actor)
        self.attacks_used_this_turn += 1
        dmg = 1  # 酒只强化【杀】，不强化【斩】

        target, shifted = self._resolve_chaos_target(actor, target_seat, allow_dying=False)
        chaos_prefix = "[混乱] " if shifted else ""

        if target.status == "dying" and self._has_skill(target, "undead"):
            self._add_log(
                f"{chaos_prefix}{actor.seat}号【{actor.name}】对濒死的【亡灵】{target.seat}号【{target.name}】挥出【斩】（亡灵可用1张【闪】或【无懈可击】躲避）！"
            )
            self._add_feed(
                kind="play_slash",
                icon="slash",
                badge=f"{chaos_prefix}斩杀亡灵",
                actor=actor,
                target=target,
                accent="gold",
            )
            self._emit_event("card_slash", {"source_seat": actor.seat, "target_seat": target.seat})
            has_dodge = any(c["type"] == "dodge" for c in target.hand)
            has_nullify = any(c["type"] == "nullify" for c in target.hand)
            if (has_dodge or has_nullify) and not target.sealed_active:
                self.active_prompt = {
                    "type": "dodge",
                    "target_seat": target.seat,
                    "source_seat": actor.seat,
                    "kind": "undead_slash",
                    "amount": 1,
                    "dodges_required": 1,
                    "can_dodge": has_dodge,
                    "can_nullify": has_nullify,
                    "can_cactus": False,
                }
            else:
                self._mark_thoroughly_dead(target, badge="斩杀亡灵", target_text="濒死被斩彻底出局")
                self._process_queue()
            return

        self._add_log(f"{chaos_prefix}{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】打出【斩】（不可闪避）！")
        self._add_feed(
            kind="play_slash",
            icon="slash",
            badge=f"{chaos_prefix}斩",
            actor=actor,
            target=target,
            accent="gold",
        )
        self._emit_event("card_slash", {"source_seat": actor.seat, "target_seat": target.seat, "damage": dmg})
        self.effect_queue.append(
            {
                "type": "incoming_damage",
                "target_seat": target.seat,
                "amount": dmg,
                "source_seat": actor.seat,
                "kind": "slash",
                "can_nullify": (target.seat != actor.seat),
                "can_cactus": (target.seat != actor.seat),
                "allow_self_save": True,
            }
        )
        self._process_queue()

    def _apply_peach_on_alive(
        self, actor: PlayerState, target: PlayerState, chaos_shifted: bool = False
    ) -> None:
        chaos_prefix = "[混乱] " if chaos_shifted else ""
        if target.status == "dying":
            self._revive_target(target, is_peach_card=True)
            self._add_log(
                f"{chaos_prefix}{actor.seat}号【{actor.name}】使用【桃】复活了 {target.seat}号【{target.name}】（恢复至 {target.hp}/{target.max_hp} 血）！"
            )
            self._add_feed(
                kind="play_peach_revive",
                icon="peach",
                badge=f"{chaos_prefix}桃·复活",
                actor=actor,
                target=target,
                detail=f"回{target.hp}血",
                accent="pink",
            )
            self._emit_event("card_peach", {"source_seat": actor.seat, "target_seat": target.seat, "mode": "revive"})
            self._check_bounty_rogue(target)
            return

        if target.poison_stage is not None:
            target.poison_stage = None
            target.poison_ticks_remaining = 0
            target.poison_revealed = False
            heal_amt = 0
            if target.miracle_heal_buff:
                target.miracle_heal_buff = False
                if target.anti_heal_turns == 0 and target.hp < target.max_hp:
                    heal_amt = min(1, target.max_hp - target.hp)
                    target.hp += heal_amt
            extra_note = f"且因【妙手回春】回复 {heal_amt} 血" if heal_amt > 0 else "（本次不回血）"
            self._add_log(f"{chaos_prefix}{actor.seat}号【{actor.name}】使用【桃】解除了 {target.seat}号【{target.name}】的中毒状态{extra_note}！")
            self._add_feed(
                kind="play_peach_cure",
                icon="peach",
                badge=f"{chaos_prefix}桃·解毒" + (f"+{heal_amt}♥" if heal_amt else ""),
                actor=actor,
                target=target,
                accent="pink",
            )
            self._emit_event("card_peach", {"source_seat": actor.seat, "target_seat": target.seat, "mode": "cure"})
            return

        if target.anti_heal_turns > 0:
            self._add_log(f"{target.seat}号【{target.name}】处于【禁疗】状态，无法回复生命值！")
            return

        if target.hp >= target.max_hp:
            self._add_log(f"{target.seat}号【{target.name}】血量已满，本次【桃】未造成回血。")
            return

        raw_heal = 2 if target.miracle_heal_buff else 1
        if target.miracle_heal_buff:
            target.miracle_heal_buff = False
        actual = min(raw_heal, target.max_hp - target.hp)
        target.hp += actual
        if target.seat == actor.seat:
            self._add_log(f"{chaos_prefix}{actor.seat}号【{actor.name}】使用【桃】回复 {actual} 点生命（当前：{target.hp}）。")
            self._add_feed(
                kind="play_peach_heal",
                icon="peach",
                badge=f"{chaos_prefix}桃 +{actual}♥",
                actor=actor,
                target_text="回复自己",
                accent="pink",
            )
        else:
            self._add_log(
                f"{chaos_prefix}{actor.seat}号【{actor.name}】使用【桃】为 {target.seat}号【{target.name}】回复 {actual} 点生命（当前：{target.hp}）。"
            )
            self._add_feed(
                kind="play_peach_heal",
                icon="peach",
                badge=f"{chaos_prefix}桃 +{actual}♥",
                actor=actor,
                target=target,
                accent="pink",
            )
        self._emit_event("card_peach", {"source_seat": actor.seat, "target_seat": target.seat, "mode": "heal"})

    def _action_play_peach_heal(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor, allowed_in_immortal_undead=True)
        raw_target = action.get("target_seat")
        target_seat = actor.seat if raw_target is None else int(raw_target)
        if self._is_immortal_undead_dying(actor) and target_seat == actor.seat:
            raise GameError("【亡灵】处于不灭濒死阶段，不能对自己使用【桃】回血！")
        intended = self._player_by_seat(target_seat)
        self._assert_can_target_by_card(actor, intended)
        if intended.status != "alive":
            raise GameError("只能对存活玩家使用【桃】回血（濒死玩家请使用复活）。")
        if intended.hp >= intended.max_hp:
            raise GameError("目标生命值已满（或已超过上限），无法用【桃】回血或解毒。")
        if intended.anti_heal_turns > 0 and intended.poison_stage is None:
            raise GameError("目标处于【禁疗】状态，无法回复生命值。")
        card = self._pop_card(actor, str(action.get("card_id", "")), "peach")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target, shifted = self._resolve_chaos_target(actor, target_seat, allow_dying=True)
        self._apply_peach_on_alive(actor, target, chaos_shifted=shifted)

    def _action_play_peach_revive(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor, allowed_in_immortal_undead=True)
        target_seat = int(action.get("target_seat", 0))
        intended = self._player_by_seat(target_seat)
        self._assert_can_target_by_card(actor, intended)
        if intended.status != "dying":
            raise GameError("只能对处于濒死状态的玩家使用【桃】复活。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "peach")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target, shifted = self._resolve_chaos_target(actor, target_seat, allow_dying=True)
        self._apply_peach_on_alive(actor, target, chaos_shifted=shifted)

    def _action_play_wine(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        is_undead_immortal = self._is_immortal_undead_dying(actor)
        self._require_can_play_cards(actor, allowed_in_immortal_undead=is_undead_immortal)
        if is_undead_immortal:
            is_echo = self._is_copying_echo(actor, "undead")
            card = self._pop_card(actor, str(action.get("card_id", "")), "wine")
            self._discard_card(card)
            self._mark_turn_acted(actor)
            self._revive_target(actor, is_peach_card=False)
            self._add_log(
                f"【{'回声·酒自救' if is_echo else '亡灵·酒自救'}】{actor.seat}号【{actor.name}】处于亡灵不灭阶段，饮【酒】复活自身（恢复至 {actor.hp}/{actor.max_hp} 血）{'并解除复制' if is_echo else ''}！"
            )
            self._add_feed(
                kind="play_wine",
                icon="wine",
                badge="酒·复活",
                actor=actor,
                target=actor,
                detail=f"回{actor.hp}血",
                accent="purple",
            )
            self._emit_event("card_wine", {"source_seat": actor.seat, "target_seat": actor.seat, "mode": "revive"})
            self._check_bounty_rogue(actor)
            self._check_win_conditions()
            return
        if actor.wine_used_this_turn:
            raise GameError("每回合只能使用 1 张【酒】进行增伤。")
        if actor.wine_buff:
            raise GameError("你当前已带有未消耗的【酒】增伤效果（不可叠加）。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "wine")
        self._discard_card(card)
        self._mark_turn_acted(actor)
        actor.wine_buff = True
        actor.wine_used_this_turn = True
        actor.wine_carried_from_prev_turn = False
        self._add_log(f"{actor.seat}号【{actor.name}】饮下【酒】，下次【杀】伤害+1且须2张【闪】抵消（可留至下回合结束前）！")
        self._add_feed(
            kind="play_wine",
            icon="wine",
            badge="饮酒 +1伤·2闪",
            actor=actor,
            target_text="下次杀强化",
            accent="purple",
        )
        self._emit_event("card_wine", {"seat": actor.seat, "mode": "buff"})

    def _action_play_crossbow(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        if self.attacks_used_this_turn >= 1:
            raise GameError("每回合只能发动一次攻击（杀、斩或诸葛连弩）。")
        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己使用【诸葛连弩】。")
        intended = self._player_by_seat(target_seat)
        self._assert_can_target_by_card(actor, intended, offensive=True)
        wine_active = bool(actor.wine_buff)
        killing_dying_undead = (
            wine_active
            and intended.status == "dying"
            and self._has_skill(intended, "undead")
            and intended.undead_immortal_revealed
        )
        if intended.status != "alive" and not killing_dying_undead:
            if (
                intended.status == "dying"
                and self._has_skill(intended, "undead")
                and intended.undead_immortal_revealed
            ):
                raise GameError("【诸葛连弩】需带有【酒】效果的首张【酒杀】方可击杀不灭【亡灵】。")
            raise GameError("目标不是存活状态。")

        strike_ids = action.get("strike_ids") or []
        max_shots = max(1, intended.max_hp - 1)
        if not isinstance(strike_ids, list) or len(strike_ids) < 1 or len(strike_ids) > max_shots:
            raise GameError(f"必须消耗 1 到 {max_shots} 张【杀】（不超过目标最大血量-1）。")
        if len(set(strike_ids)) != len(strike_ids):
            raise GameError("不能重复选择同一张【杀】。")

        crossbow_card = self._pop_card(actor, str(action.get("card_id", "")), "crossbow")
        popped_strikes = [self._pop_card(actor, str(cid), "strike") for cid in strike_ids]

        self._discard_card(crossbow_card)
        for s_card in popped_strikes:
            self._discard_card(s_card)
        self._mark_turn_acted(actor)
        self.attacks_used_this_turn += 1

        bonus = self._consume_wine_bonus(actor)
        target, shifted = self._resolve_chaos_target(actor, target_seat, allow_dying=False)
        chaos_prefix = "[混乱] " if shifted else ""
        count = len(popped_strikes)
        self._add_log(
            f"{chaos_prefix}{actor.seat}号【{actor.name}】发动【诸葛连弩】，向 {target.seat}号【{target.name}】连射 {count} 张【杀】！"
        )
        self._add_feed(
            kind="play_crossbow",
            icon="crossbow",
            badge=f"{chaos_prefix}连弩 ×{count}",
            actor=actor,
            target=target,
            detail="首杀带酒杀亡灵" if (bonus > 0 and target.status == "dying") else ("首杀带酒需2闪" if bonus > 0 else "可逐张闪避"),
            accent="red",
        )
        self._emit_event(
            "card_crossbow",
            {"source_seat": actor.seat, "target_seat": target.seat, "count": count},
        )
        for idx in range(count):
            is_wine_shot = idx == 0 and bonus > 0
            is_undead_wine = is_wine_shot and target.status == "dying" and self._is_immortal_undead_dying(target)
            self.effect_queue.append(
                {
                    "type": "strike_hit",
                    "source_seat": actor.seat,
                    "target_seat": target.seat,
                    "amount": 1 + (bonus if idx == 0 else 0),
                    "dodges_required": 1 if is_undead_wine else (2 if is_wine_shot else 1),
                    "kind": "undead_wine_strike" if is_undead_wine else "strike",
                }
            )
        self._process_queue()

    def _execute_trick_effect(self, eff: Dict[str, Any]) -> None:
        trick_kind = eff["trick_kind"]
        actor = self._player_by_seat(eff["source_seat"])
        target = self._player_by_seat(eff["target_seat"])
        chaos_prefix = "[混乱] " if eff.get("chaos_shifted") else ""
        if target.seat != actor.seat and self._is_ghost_void(target):
            self._add_log(f"{target.seat}号处于【遁入虚空】状态，免疫了该锦囊/吸取效果。")
            return
        if trick_kind == "vampire_drain":
            if target.status != "alive" or actor.status != "alive":
                return
            healed = self._heal_vampire_overflow(actor, 1)
            heal_note = f"，吸血鬼回复 {healed} 血（当前 {actor.hp} 血）" if healed > 0 else ""
            self._add_log(
                f"【猩红吸取】{actor.seat}号【{actor.name}】定时吸取 {target.seat}号【{target.name}】1 点生命{heal_note}！"
            )
            self._add_feed(
                kind="skill_vampire_drain",
                icon="vampire",
                badge="猩红吸取 -1/+1♥",
                actor=actor,
                target=target,
                detail=f"吸血{actor.hp}♥",
                accent="red",
            )
            self._emit_event("vampire_drain", {"source_seat": actor.seat, "target_seat": target.seat, "healed": healed})
            self._apply_damage(target.seat, 1, source_seat=actor.seat, allow_self_save=True, damage_kind="vampire_drain")
            return
        if (
            trick_kind in ("steal", "dismantle", "swap_hand", "anti_heal", "edict_anti_heal")
            and target.seat != actor.seat
            and self._is_emperor_warded(target)
        ):
            self._add_log(f"{chaos_prefix}【御驾护体】{target.seat}号处于【御驾亲征】状态，免疫了该锦囊效果！")
            return
        if trick_kind in ("steal", "dismantle"):
            if target.status not in ("alive", "dying") or not target.hand:
                cname = CARDS[trick_kind]["name"]
                self._add_log(f"{chaos_prefix}{actor.seat}号【{actor.name}】对 {target.seat}号使用【{cname}】，但目标没有手牌！")
                return
            if trick_kind == "steal" and target.seat == actor.seat:
                self._add_log(f"{chaos_prefix}{actor.seat}号【{actor.name}】对自己使用【顺手牵羊】，摸了摸自己手牌。")
                return
            self.active_prompt = {
                "type": "pick_target_card",
                "trick_kind": trick_kind,
                "actor_seat": actor.seat,
                "target_seat": target.seat,
                "target_name": target.name,
                "target_hand": [dict(c) for c in target.hand],
                "chaos_shifted": bool(eff.get("chaos_shifted")),
            }
            return
        elif trick_kind == "duel":
            if target.status != "alive" or actor.status != "alive":
                return
            if target.seat == actor.seat:
                self._add_log(f"{chaos_prefix}{actor.seat}号【{actor.name}】打出的【决斗】因混乱转回自身，决斗取消。")
                return
            if self._is_ghost_void(actor) or self._is_ghost_void(target):
                self._add_log(f"{chaos_prefix}【决斗】因虚空免疫而失效。")
                return
            self._add_log(
                f"{chaos_prefix}{actor.seat}号【{actor.name}】向 {target.seat}号【{target.name}】发起【决斗】！由 {target.seat}号开始轮流打出【杀】（期间禁止使用技能，不吃酒）！"
            )
            self._add_feed(
                kind="play_duel",
                icon="duel",
                badge=f"{chaos_prefix}决斗",
                actor=actor,
                target=target,
                detail=f"{target.seat}号先出杀",
                accent="red",
            )
            self._emit_event("card_duel_start", {"source_seat": actor.seat, "target_seat": target.seat})
            self.active_prompt = {
                "type": "card_duel_turn",
                "source_seat": actor.seat,
                "target_seat": target.seat,
                "responder_seat": target.seat,
                "opponent_seat": actor.seat,
                "round": 1,
                "strikes_played": 0,
                "chaos_shifted": bool(eff.get("chaos_shifted")),
            }
            return
        elif trick_kind == "swap_hand":
            if target.status not in ("alive", "dying"):
                return
            if target.seat == actor.seat:
                self._add_log(f"{chaos_prefix}{actor.seat}号【{actor.name}】对自己使用【偷梁换柱】，手牌毫无变化。")
                self._emit_event("card_swap_hand", {"source_seat": actor.seat, "target_seat": actor.seat})
                return
            actor.hand, target.hand = target.hand, actor.hand
            self._add_log(
                f"{chaos_prefix}{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】使用【偷梁换柱】，双方互换了全部手牌！"
            )
            self._add_feed(
                kind="play_swap_hand",
                icon="swap_hand",
                badge=f"{chaos_prefix}偷梁换柱",
                actor=actor,
                target=target,
                detail="互换手牌",
                accent="purple",
            )
            self._emit_event("card_swap_hand", {"source_seat": actor.seat, "target_seat": target.seat})
        elif trick_kind in ("anti_heal", "edict_anti_heal"):
            if target.status != "alive":
                return
            target.anti_heal_turns = max(target.anti_heal_turns, 1)
            if trick_kind == "anti_heal":
                self._add_log(
                    f"{chaos_prefix}{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】打出【禁疗】，1 回合内无法以任何形式回血！"
                )
                self._add_feed(
                    kind="play_anti_heal",
                    icon="anti_heal",
                    badge=f"{chaos_prefix}禁疗1回合",
                    actor=actor,
                    target=target,
                    accent="orange",
                )
                self._emit_event("card_anti_heal", {"source_seat": actor.seat, "target_seat": target.seat})
            else:
                self._add_log(f"【天子敕令】{target.seat}号【{target.name}】受到敕令约束，禁疗 1 回合！")

    def _action_play_steal(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己使用【顺手牵羊】。")
        intended = self._player_by_seat(target_seat)
        self._assert_can_target_by_card(actor, intended, non_damage_trick=True)
        if intended.status not in ("alive", "dying"):
            raise GameError("只能对存活或濒死玩家使用【顺手牵羊】。")
        if not intended.hand:
            raise GameError("目标没有手牌可供偷取。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "steal")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target, shifted = self._resolve_chaos_target(actor, target_seat, allow_dying=True)
        if target.seat == actor.seat:
            self._execute_trick_effect({"trick_kind": "steal", "source_seat": actor.seat, "target_seat": target.seat, "chaos_shifted": shifted})
            return
        self.effect_queue.append({"type": "trick_effect", "trick_kind": "steal", "source_seat": actor.seat, "target_seat": target.seat, "chaos_shifted": shifted})
        self._process_queue()

    def _action_play_dismantle(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己使用【过河拆桥】。")
        intended = self._player_by_seat(target_seat)
        self._assert_can_target_by_card(actor, intended, non_damage_trick=True)
        if intended.status not in ("alive", "dying"):
            raise GameError("只能对存活或濒死玩家使用【过河拆桥】。")
        if not intended.hand:
            raise GameError("目标没有手牌可被弃置。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "dismantle")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target, shifted = self._resolve_chaos_target(actor, target_seat, allow_dying=True)
        if target.seat == actor.seat:
            self._execute_trick_effect({"trick_kind": "dismantle", "source_seat": actor.seat, "target_seat": target.seat, "chaos_shifted": shifted})
            return
        self.effect_queue.append({"type": "trick_effect", "trick_kind": "dismantle", "source_seat": actor.seat, "target_seat": target.seat, "chaos_shifted": shifted})
        self._process_queue()

    def _action_play_duel(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己使用【决斗】。")
        intended = self._player_by_seat(target_seat)
        self._assert_can_target_by_card(actor, intended, offensive=True)
        if intended.status != "alive":
            raise GameError("只能对存活玩家发起【决斗】。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "duel")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target, shifted = self._resolve_chaos_target(actor, target_seat, allow_dying=False)
        if target.seat == actor.seat:
            self._execute_trick_effect(
                {"trick_kind": "duel", "source_seat": actor.seat, "target_seat": target.seat, "chaos_shifted": shifted}
            )
            return
        self.effect_queue.append(
            {"type": "trick_effect", "trick_kind": "duel", "source_seat": actor.seat, "target_seat": target.seat, "chaos_shifted": shifted}
        )
        self._process_queue()

    def _action_play_harvest(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        card = self._pop_card(actor, str(action.get("card_id", "")), "harvest")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        alive_count = len([p for p in self.players if p.status == "alive"])
        pool = self._pop_draw_pile_cards(alive_count)
        if not pool:
            self._add_log(f"{actor.seat}号【{actor.name}】打出了【五谷丰登】，但牌堆与弃牌堆均已空，未能亮出牌。")
            return

        ordered_seats = [actor.seat] + [s for s in self._seats_in_cw_arc(actor.seat, actor.seat) if s != actor.seat]
        turn_queue = [
            s
            for s in ordered_seats
            if self._player_by_seat(s).status == "alive" and not self._is_ghost_void(self._player_by_seat(s))
        ]
        card_names = "、".join(f"【{CARDS[c['type']]['name']}】" for c in pool)
        self._add_log(f"{actor.seat}号【{actor.name}】打出了【五谷丰登】，亮出 {len(pool)} 张牌：{card_names}！")
        self._add_feed(
            kind="play_harvest",
            icon="harvest",
            badge=f"五谷丰登 ×{len(pool)}",
            actor=actor,
            target_text="全员依次选牌",
            detail=card_names,
            accent="gold",
        )
        self._emit_event("card_harvest_start", {"source_seat": actor.seat, "pool": [dict(c) for c in pool]})

        self._advance_harvest_picker(
            {
                "source_seat": actor.seat,
                "pool": pool,
                "picked": [],
                "remaining_queue": turn_queue,
            }
        )

    def _advance_harvest_picker(self, ctx: Dict[str, Any]) -> None:
        pool = list(ctx.get("pool", []))
        picked = list(ctx.get("picked", []))
        remaining_queue = list(ctx.get("remaining_queue", []))
        while remaining_queue and pool:
            next_seat = int(remaining_queue.pop(0))
            p = self._player_by_seat(next_seat)
            if p.status != "alive" or self._is_ghost_void(p):
                continue
            if p.sealed_active:
                self._add_log(f"【五谷丰登】{p.seat}号【{p.name}】处于【领主】领域压制状态，跳过其选牌轮次。")
                continue
            self.active_prompt = {
                "type": "harvest_pick",
                "source_seat": ctx["source_seat"],
                "picker_seat": next_seat,
                "pool": [dict(c) for c in pool],
                "picked": [dict(x) for x in picked],
                "remaining_queue": list(remaining_queue),
            }
            return

        leftover_count = len(pool)
        for c in pool:
            self._discard_card(c)
        if leftover_count > 0:
            self._add_log(f"【五谷丰登】结算完毕，剩余 {leftover_count} 张牌弃入弃牌堆。")
        else:
            self._add_log("【五谷丰登】所有亮出的牌均已被挑选完毕！")
        self.active_prompt = None
        self._emit_event(
            "card_harvest_finish",
            {"source_seat": ctx["source_seat"], "picked": picked, "discarded_count": leftover_count},
        )
        self._process_queue()

    def _action_play_aoe(
        self, actor: PlayerState, action: Dict[str, Any], card_type: str, card_needed: str
    ) -> None:
        self._require_can_play_cards(actor)
        if self._is_ghost_void(actor):
            raise GameError("你当前处于【遁入虚空】状态，期间无法打出伤害性群体牌！")
        if self._active_dueling_knight_for(actor) is not None:
            raise GameError("你正在【骑士决斗】中，不能使用群体锦囊牌。")

        card = self._pop_card(actor, str(action.get("card_id", "")), card_type)
        self._discard_card(card)
        self._mark_turn_acted(actor)

        cname = CARDS[card_type]["name"]
        need_name = CARDS[card_needed]["name"]
        self._add_log(
            f"{actor.seat}号【{actor.name}】打出了【{cname}】！除其外所有存活玩家须顺时针打出【{need_name}】，否则 -1 血。"
        )
        self._add_feed(
            kind=f"play_{card_type}",
            icon=card_type,
            badge=cname,
            actor=actor,
            target_text="全场存活角色",
            accent="gold" if card_type == "arrow_barrage" else "orange",
        )
        self._emit_event(f"card_{card_type}", {"source_seat": actor.seat})

        aoe_ctx: Dict[str, Any] = {
            "aoe_type": card_type,
            "card_needed": card_needed,
            "source_seat": actor.seat,
            "borrowers": [],
            "defended_count": 0,
        }
        cw_seats = self._seats_in_cw_arc(actor.seat, actor.seat)
        other_alive = [
            s
            for s in cw_seats
            if s != actor.seat
            and self._player_by_seat(s).status == "alive"
            and not self._is_ghost_void(self._player_by_seat(s))
        ]
        for s in other_alive:
            self.effect_queue.append(
                {
                    "type": "borrow_arrows_check",
                    "aoe_ctx": aoe_ctx,
                    "target_seat": s,
                }
            )
        for s in other_alive:
            self.effect_queue.append(
                {
                    "type": "aoe_step",
                    "aoe_ctx": aoe_ctx,
                    "target_seat": s,
                }
            )
        self.effect_queue.append({"type": "aoe_finish", "aoe_ctx": aoe_ctx})
        self._process_queue()

    def _action_play_ex_nihilo(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        card = self._pop_card(actor, str(action.get("card_id", "")), "ex_nihilo")
        self._discard_card(card)
        self._mark_turn_acted(actor)
        drawn = self._draw_cards(actor, 2)
        self._add_log(f"{actor.seat}号【{actor.name}】打出【无中生有】，额外抽取 {len(drawn)} 张牌！")
        self._add_feed(
            kind="play_ex_nihilo",
            icon="ex_nihilo",
            badge=f"无中生有 +{len(drawn)}",
            actor=actor,
            target_text="随机抽2牌",
            accent="blue",
        )
        self._emit_event("card_ex_nihilo", {"source_seat": actor.seat, "count": len(drawn)})

    def _action_play_swap_hand(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己使用【偷梁换柱】。")
        intended = self._player_by_seat(target_seat)
        self._assert_can_target_by_card(actor, intended, non_damage_trick=True)
        if intended.status not in ("alive", "dying"):
            raise GameError("只能与存活或濒死玩家交换手牌。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "swap_hand")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target, shifted = self._resolve_chaos_target(actor, target_seat, allow_dying=True)
        if target.seat == actor.seat:
            self._execute_trick_effect({"trick_kind": "swap_hand", "source_seat": actor.seat, "target_seat": target.seat, "chaos_shifted": shifted})
            return
        self.effect_queue.append({"type": "trick_effect", "trick_kind": "swap_hand", "source_seat": actor.seat, "target_seat": target.seat, "chaos_shifted": shifted})
        self._process_queue()

    def _action_play_imperial_edict(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        if self._active_dueling_knight_for(actor) is not None:
            raise GameError("你正在【骑士决斗】中，不能使用【天子敕令】。")
        mode = str(action.get("mode", "")).strip()
        if mode not in ("anti_heal_others", "draw_all"):
            raise GameError("天子敕令必须选择一项效果：全员禁疗 或 全员摸牌。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "imperial_edict")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        if mode == "anti_heal_others":
            cw_seats = self._seats_in_cw_arc(actor.seat, actor.seat)
            other_alive = [
                s
                for s in cw_seats
                if s != actor.seat
                and self._player_by_seat(s).status == "alive"
                and not self._is_ghost_void(self._player_by_seat(s))
                and not self._is_emperor_warded(self._player_by_seat(s))
            ]
            self._add_log(
                f"{actor.seat}号【{actor.name}】宣读【天子敕令 · 断绝医道】！除其外所有存活玩家将禁疗 1 回合（可用【无懈可击】抵消）！"
            )
            self._add_feed(
                kind="play_imperial_edict",
                icon="imperial_edict",
                badge="天子敕令·全禁疗",
                actor=actor,
                target_text="其余玩家禁疗",
                accent="gold",
            )
            self._emit_event("card_imperial_edict", {"source_seat": actor.seat, "mode": mode})
            for s in other_alive:
                self.effect_queue.append({"type": "trick_effect", "trick_kind": "edict_anti_heal", "source_seat": actor.seat, "target_seat": s})
            self._process_queue()
        else:
            cw_seats = self._seats_in_cw_arc(actor.seat, actor.seat)
            for s in cw_seats:
                p = self._player_by_seat(s)
                if p.status == "alive" and (p.seat == actor.seat or not self._is_ghost_void(p)):
                    self._draw_cards(p, 1)
            self._add_log(
                f"{actor.seat}号【{actor.name}】宣读【天子敕令 · 普天同赐】！场上所有存活玩家（含自己）各摸 1 张牌！"
            )
            self._add_feed(
                kind="play_imperial_edict",
                icon="imperial_edict",
                badge="天子敕令·全摸牌",
                actor=actor,
                target_text="全场各摸1张",
                accent="gold",
            )
            self._emit_event("card_imperial_edict", {"source_seat": actor.seat, "mode": mode})

    def _action_play_miracle_heal(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        raw_target = action.get("target_seat")
        target_seat = actor.seat if raw_target is None else int(raw_target)
        intended = self._player_by_seat(target_seat)
        self._assert_can_target_by_card(actor, intended)
        if intended.status not in ("alive", "dying"):
            raise GameError("只能对存活或濒死玩家使用【妙手回春】。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "miracle_heal")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target, shifted = self._resolve_chaos_target(actor, target_seat, allow_dying=True)
        chaos_prefix = "[混乱] " if shifted else ""
        target.miracle_heal_buff = True
        self._add_log(
            f"{chaos_prefix}{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】施展【妙手回春】！下次【桃】对其多回 1 血。"
        )
        self._add_feed(
            kind="play_miracle_heal",
            icon="miracle_heal",
            badge=f"{chaos_prefix}妙手回春",
            actor=actor,
            target=target,
            detail="下口桃+1♥",
            accent="green",
        )
        self._emit_event("card_miracle_heal", {"source_seat": actor.seat, "target_seat": target.seat})

    def _action_play_purify(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        raw_target = action.get("target_seat")
        target_seat = actor.seat if raw_target is None else int(raw_target)
        self._require_can_play_cards(
            actor,
            allow_purify_break=(target_seat == actor.seat),
            allowed_in_immortal_undead=True,
        )
        if self._is_immortal_undead_dying(actor) and target_seat == actor.seat:
            raise GameError("【亡灵】处于不灭濒死阶段，只能对其他玩家使用【净化】。")
        intended = self._player_by_seat(target_seat)
        self._assert_can_target_by_card(actor, intended)
        if intended.status == "dying" and target_seat == actor.seat:
            raise GameError("自己带有【妙手回春】时不能用【净化】救自己，必须由其他玩家对你使用【净化】。")
        can_revive_dying = (
            intended.status == "dying"
            and intended.seat != actor.seat
            and intended.miracle_heal_buff
        )
        if intended.status != "alive" and not can_revive_dying:
            raise GameError("【净化】只能对存活玩家，或身上带有【妙手回春】的其他濒死玩家使用。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "purify")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target, shifted = self._resolve_chaos_target(actor, target_seat, allow_dying=True)
        chaos_prefix = "[混乱] " if shifted else ""
        if target.status == "dying":
            if target.seat != actor.seat and target.miracle_heal_buff:
                target.miracle_heal_buff = False
                self._revive_target(target, is_peach_card=False, fixed_hp=1)
                target.anti_heal_turns = 0
                target.chaos_active = False
                if self.settings.purify_cleans_skills:
                    target.sealed_active = False
                    target.sealed_pending = False
                    target.lord_seal_source_seat = None
                    self._break_vampire_marks_for(target, reason="净化解除", start_cd=True)
                self._add_log(
                    f"{chaos_prefix}{actor.seat}号【{actor.name}】对濒死的 {target.seat}号【{target.name}】使用【净化】，消耗【妙手回春】将其救起（恢复至 {target.hp}/{target.max_hp} 血）！"
                )
                self._add_feed(
                    kind="play_purify",
                    icon="purify",
                    badge=f"{chaos_prefix}净化·回春救起",
                    actor=actor,
                    target=target,
                    detail=f"回{target.hp}♥",
                    accent="green",
                )
                self._emit_event("card_purify", {"source_seat": actor.seat, "target_seat": target.seat, "seat": target.seat, "revived": True})
                self._check_bounty_rogue(target)
                self._check_win_conditions()
            else:
                self._add_log(f"{chaos_prefix}{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】使用了【净化】。")
                self._add_feed(
                    kind="play_purify",
                    icon="purify",
                    badge=f"{chaos_prefix}净化",
                    actor=actor,
                    target=target,
                    accent="green",
                )
                self._emit_event("card_purify", {"source_seat": actor.seat, "target_seat": target.seat, "seat": target.seat, "revived": False})
            return

        # Clear anti-heal, ALL poison (including unrevealed pending poison), and chaos (never miracle_heal_buff)
        if target.anti_heal_turns > 0:
            target.anti_heal_turns = 0
        if target.poison_stage is not None:
            target.poison_stage = None
            target.poison_ticks_remaining = 0
            target.poison_revealed = False
        if target.chaos_active:
            target.chaos_active = False

        if self.settings.purify_cleans_skills:
            if target.sealed_active or target.sealed_pending:
                target.sealed_active = False
                target.sealed_pending = False
                target.lord_seal_source_seat = None
            for p in self.players:
                if self._has_skill(p, "cowboy") and p.cowboy_target_seat == target.seat:
                    p.cowboy_target_seat = None
                    p.cowboy_charge = 0
                    if self._is_copying_echo(p, "cowboy"):
                        self._complete_echo_copy_use(p)
                if self._has_skill(p, "knight") and p.knight_duel_target_seat == target.seat:
                    p.knight_duel_target_seat = None
                    if self._is_copying_echo(p, "knight"):
                        self._complete_echo_copy_use(p)
            for vp in self.players:
                if vp.vampire_mark_target_seat == target.seat:
                    vp.vampire_mark_target_seat = None
                    vp.vampire_mark_turns = 0
                    if vp.role == "vampire":
                        self._consume_skill_use(
                            vp, "vampire_skill_used", "vampire_cooldown", self.settings.vampire_cooldown_turns
                        )

        # Deliberately do NOT reveal whether any hidden state (e.g. Chaos/pending Poison) was cleansed
        self._add_log(f"{chaos_prefix}{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】打出了【净化】。")
        self._add_feed(
            kind="play_purify",
            icon="purify",
            badge=f"{chaos_prefix}净化",
            actor=actor,
            target=target,
            accent="green",
        )
        self._emit_event("card_purify", {"source_seat": actor.seat, "target_seat": target.seat, "seat": target.seat, "revived": False})

    def _action_play_anti_heal(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己使用【禁疗】。")
        intended = self._player_by_seat(target_seat)
        self._assert_can_target_by_card(actor, intended, non_damage_trick=True)
        if intended.status != "alive":
            raise GameError("只能对存活玩家使用【禁疗】。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "anti_heal")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target, shifted = self._resolve_chaos_target(actor, target_seat, allow_dying=False)
        if target.seat == actor.seat:
            self._execute_trick_effect({"trick_kind": "anti_heal", "source_seat": actor.seat, "target_seat": target.seat, "chaos_shifted": shifted})
            return
        self.effect_queue.append({"type": "trick_effect", "trick_kind": "anti_heal", "source_seat": actor.seat, "target_seat": target.seat, "chaos_shifted": shifted})
        self._process_queue()

    def _action_play_poison(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能主动对自己使用【毒药】。")
        intended = self._player_by_seat(target_seat)
        self._assert_can_target_by_card(actor, intended, poison_or_chaos=True)
        if intended.status != "alive":
            raise GameError("只能对存活玩家暗中撒毒。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "poison")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target, shifted = self._resolve_chaos_target(actor, target_seat, allow_dying=False)
        chaos_prefix = "[混乱] " if shifted else ""
        if target.seat != actor.seat and self._is_emperor_protected_from(target, actor):
            self._add_log(
                f"{chaos_prefix}【御驾护体】{target.seat}号【御驾亲征】隔绝了来自 {actor.seat}号 的【毒药】！"
            )
            return
        target.poison_stage = "pending"
        target.poison_ticks_remaining = 2
        target.poison_revealed = False

        self._add_log(f"{chaos_prefix}{actor.seat}号【{actor.name}】暗中撒出了一包【毒药】（目标未知）…")
        self._add_feed(
            kind="play_poison",
            icon="poison",
            badge=f"{chaos_prefix}暗中撒毒",
            actor=actor,
            target_text="秘密目标",
            accent="purple",
        )
        self._emit_event("card_poison", {"source_seat": actor.seat})

    def _action_play_peach_garden(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        neighbors = self._nearest_alive_neighbors(actor.seat)
        knight = self._active_dueling_knight_for(actor)
        if knight and any(n != knight.seat for n in neighbors):
            raise GameError(f"你处于与 {knight.seat}号【骑士】的决斗中，【桃园结义】会波及其他人，当前无法打出。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "peach_garden")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        healed_seats: List[int] = []
        for s in [actor.seat] + neighbors:
            p = self._player_by_seat(s)
            if p.status == "alive" and p.anti_heal_turns == 0 and p.hp < p.max_hp:
                p.hp += 1
                healed_seats.append(s)

        self._add_log(
            f"{actor.seat}号【{actor.name}】打出【桃园结义】！自身与左右相邻存活玩家各回 1 血（实际回血：{healed_seats or '均已满血或禁疗'}）。"
        )
        self._add_feed(
            kind="play_peach_garden",
            icon="peach_garden",
            badge="桃园结义",
            actor=actor,
            target_text="自己与邻座 +1♥",
            accent="green",
        )
        self._emit_event("card_peach_garden", {"source_seat": actor.seat, "healed_seats": healed_seats})

    def _action_play_chaos(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能主动对自己使用【混沌】。")
        intended = self._player_by_seat(target_seat)
        self._assert_can_target_by_card(actor, intended, poison_or_chaos=True)
        if intended.status != "alive":
            raise GameError("只能对存活玩家施加【混沌】。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "chaos")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target, shifted = self._resolve_chaos_target(actor, target_seat, allow_dying=False)
        chaos_prefix = "[混乱] " if shifted else ""
        if target.seat != actor.seat and self._is_emperor_protected_from(target, actor):
            self._add_log(
                f"{chaos_prefix}【御驾护体】{target.seat}号【御驾亲征】隔绝了来自 {actor.seat}号 的【混沌】！"
            )
            return
        target.chaos_active = True

        self._add_log(f"{chaos_prefix}{actor.seat}号【{actor.name}】悄悄放出了一缕【混沌】迷雾（目标未知）…")
        self._add_feed(
            kind="play_chaos",
            icon="chaos",
            badge=f"{chaos_prefix}暗施混沌",
            actor=actor,
            target_text="秘密目标",
            accent="purple",
        )
        self._emit_event("card_chaos", {"source_seat": actor.seat})

    def _action_end_turn(self, actor: PlayerState) -> None:
        self._require_own_action_phase(actor)
        excess = len(actor.hand) - self.settings.max_hand_size
        if excess > 0:
            self.sub_phase = "discard"
            self.discard_return_sub_phase = "end_turn"
            self._add_log(f"{actor.seat}号【{actor.name}】手牌超出上限，需弃置 {excess} 张牌。")
        else:
            self._advance_turn(actor.seat)

    def _maybe_finish_discard_phase(self) -> None:
        if self.phase != "playing" or self.active_prompt is not None or self.sub_phase != "discard":
            return
        cur = self._player_by_seat(self.current_seat)
        if len(cur.hand) <= self.settings.max_hand_size:
            if self.discard_return_sub_phase == "action":
                self.discard_return_sub_phase = "end_turn"
                self.sub_phase = "action"
                self._add_log(f"{cur.seat}号【{cur.name}】手牌已符合上限，进入出牌阶段。")
            else:
                self._add_log(f"{cur.seat}号【{cur.name}】手牌已符合上限要求，回合结束。")
                self._advance_turn(cur.seat)

    def _action_discard(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if self.phase != "playing" or self.active_prompt is not None:
            raise GameError("当前无法弃牌。")
        if self.current_seat != actor.seat or self.sub_phase != "discard":
            raise GameError("当前不在你的弃牌阶段。")

        needed = len(actor.hand) - self.settings.max_hand_size
        if needed <= 0:
            self._maybe_finish_discard_phase()
            return
        card_ids = action.get("card_ids") or []
        if (
            not isinstance(card_ids, list)
            or not all(isinstance(c, str) for c in card_ids)
            or len(card_ids) != needed
            or len(set(card_ids)) != needed
        ):
            raise GameError(f"必须准确选择 {needed} 张不同的手牌弃置。")

        for cid in card_ids:
            card = self._pop_card(actor, str(cid))
            self._discard_card(card)

        if self.discard_return_sub_phase == "action":
            self.discard_return_sub_phase = "end_turn"
            self.sub_phase = "action"
            self._add_log(f"{actor.seat}号【{actor.name}】先弃置了 {needed} 张手牌，进入出牌阶段。")
        else:
            self._add_log(f"{actor.seat}号【{actor.name}】弃置了 {needed} 张手牌，回合结束。")
            self._advance_turn(actor.seat)

    # ------------------------------------------------------------------
    # Interrupt prompt responses
    # ------------------------------------------------------------------

    def _action_respond_dodge(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        prompt = self.active_prompt
        if not prompt or prompt["type"] != "dodge" or prompt["target_seat"] != actor.seat:
            raise GameError("当前不需要你响应【闪】。")

        mode = str(action.get("response_mode") or "").strip().lower()
        if not mode:
            mode = "dodge" if bool(action.get("use_dodge", False)) else "pass"

        source_seat = prompt["source_seat"]
        kind = prompt.get("kind", "strike")
        amount = int(prompt.get("amount", 1))
        dodges_required = int(prompt.get("dodges_required", 1))
        reduce_max_hp = int(prompt.get("reduce_max_hp", 0))
        source_player = self._player_by_seat(source_seat) if source_seat else None

        if mode == "nullify":
            if not prompt.get("can_nullify") or actor.sealed_active:
                raise GameError("当前无法打出【无懈可击】。")
            match = next((c for c in actor.hand if c["type"] == "nullify"), None)
            if not match:
                raise GameError("手牌中没有【无懈可击】。")
            self.active_prompt = None
            self._discard_card(self._pop_card(actor, match["id"], "nullify"))
            self._add_log(f"{actor.seat}号【{actor.name}】打出【无懈可击】，无视了来自 {source_seat}号 的伤害！")
            self._add_feed(
                kind="nullify",
                icon="nullify",
                badge="无懈可击",
                actor=actor,
                target=source_player,
                accent="blue",
            )
            self._emit_event("card_nullify", {"seat": actor.seat, "source_seat": source_seat})
        elif mode == "cactus":
            if (
                not prompt.get("can_cactus")
                or actor.sealed_active
                or not self._has_skill(actor, "cactus")
                or (not self._is_copying_echo(actor, "cactus") and (actor.cactus_skill_used or actor.cactus_cooldown > 0))
            ):
                raise GameError("当前无法发动【仙人掌】荆棘。")
            self.active_prompt = None
            self._trigger_cactus_reflect(
                actor,
                source_seat,
                amount=amount,
                reduce_max_hp=reduce_max_hp,
                allow_self_save=True,
                force_instant_dead=False,
                damage_kind=kind,
            )
        elif mode == "dodge":
            if actor.sealed_active or not prompt.get("can_dodge", True):
                raise GameError("当前无法使用【闪】抵消本次攻击！")
            dodge_cards = [c for c in actor.hand if c["type"] == "dodge"]
            if len(dodge_cards) < dodges_required:
                raise GameError(f"手牌中需要 {dodges_required} 张【闪】方可抵消。")

            self.active_prompt = None
            req_id = action.get("card_id")
            if dodges_required == 1 and req_id:
                popped = [self._pop_card(actor, str(req_id), "dodge")]
            else:
                popped = [self._pop_card(actor, c["id"], "dodge") for c in dodge_cards[:dodges_required]]
            for c in popped:
                self._discard_card(c)

            if actor.chaos_active:
                actor.chaos_active = False
                if self.rng.random() >= 0.30:
                    self._emit_event("chaos_triggered", {"seat": actor.seat, "kind": "dodge"})
                    self._add_feed(
                        kind="dodge",
                        icon="dodge",
                        badge="[混乱] 闪失败",
                        actor=actor,
                        target=source_player,
                        accent="purple",
                    )
                    self._add_log(
                        f"[混乱] {actor.seat}号【{actor.name}】虽打出 {dodges_required} 张【闪】，但陷入混沌未能躲避成功！"
                    )
                    if kind in ("undead_slash", "undead_wine_strike"):
                        u_badge = "斩杀亡灵" if kind == "undead_slash" else "酒杀亡灵"
                        self._mark_thoroughly_dead(actor, badge=u_badge, target_text="混沌失闪彻底出局")
                    else:
                        self.effect_queue.insert(
                            0,
                            {
                                "type": "damage",
                                "target_seat": actor.seat,
                                "amount": amount,
                                "reduce_max_hp": reduce_max_hp,
                                "source_seat": source_seat,
                                "kind": kind,
                                "allow_self_save": True,
                            },
                        )
                    self._process_queue()
                    return

            self._add_log(f"{actor.seat}号【{actor.name}】打出了 {dodges_required} 张【闪】，成功规避了攻击！")
            self._add_feed(
                kind="dodge",
                icon="dodge",
                badge=f"闪×{dodges_required}" if dodges_required > 1 else "闪",
                actor=actor,
                target=source_player,
                accent="blue",
            )
            self._emit_event("card_dodge", {"seat": actor.seat, "source_seat": source_seat, "damage_kind": kind})
        else:
            self.active_prompt = None
            if kind in ("undead_slash", "undead_wine_strike"):
                if kind == "undead_slash":
                    self._add_log(f"{actor.seat}号【亡灵】未能躲避【斩】，被彻底击杀出局！")
                    self._mark_thoroughly_dead(actor, badge="斩杀亡灵", target_text="濒死被斩彻底出局")
                else:
                    self._add_log(f"{actor.seat}号【亡灵】未能躲避【酒杀】，被彻底击杀出局！")
                    self._mark_thoroughly_dead(actor, badge="酒杀亡灵", target_text="不灭被酒杀彻底出局")
            else:
                self._add_log(f"{actor.seat}号【{actor.name}】未防御，承受本次 {amount} 点伤害。")
                self.effect_queue.insert(
                    0,
                    {
                        "type": "damage",
                        "target_seat": actor.seat,
                        "amount": amount,
                        "reduce_max_hp": reduce_max_hp,
                        "source_seat": source_seat,
                        "kind": kind,
                        "allow_self_save": True,
                    },
                )

        self._process_queue()

    def _action_respond_borrow_arrows(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        prompt = self.active_prompt
        if not prompt or prompt["type"] != "borrow_arrows" or prompt["target_seat"] != actor.seat:
            raise GameError("当前不需要你响应【草船借箭】。")

        use_card = bool(action.get("use_card", False))
        aoe_ctx = prompt["aoe_ctx"]
        aoe_type = prompt["aoe_type"]
        self.active_prompt = None

        if use_card:
            if actor.sealed_active:
                raise GameError("处于【领主】领域压制状态，无法打出【草船借箭】！")
            req_id = action.get("card_id")
            if req_id:
                card = self._pop_card(actor, str(req_id), "borrow_arrows")
            else:
                match = next((c for c in actor.hand if c["type"] == "borrow_arrows"), None)
                if not match:
                    raise GameError("手牌中没有【草船借箭】。")
                card = self._pop_card(actor, match["id"], "borrow_arrows")
            self._discard_card(card)
            if actor.seat not in aoe_ctx["borrowers"]:
                aoe_ctx["borrowers"].append(actor.seat)
            self._add_log(
                f"【草船借箭】{actor.seat}号【{actor.name}】借【{CARDS[aoe_type]['name']}】之势起航，免疫本次伤害并准备收箭！"
            )
            self._add_feed(
                kind="play_borrow_arrows",
                icon="borrow_arrows",
                badge="草船借箭",
                actor=actor,
                target_text="免疫并待收牌",
                accent="blue",
            )
            self._emit_event("card_borrow_arrows", {"seat": actor.seat, "aoe_type": aoe_type})

        self._process_queue()

    def _action_respond_damage_react(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        prompt = self.active_prompt
        if not prompt or prompt["type"] != "damage_react" or prompt["target_seat"] != actor.seat:
            raise GameError("当前不需要你响应伤害防御。")

        mode = str(action.get("response_mode") or "pass").strip().lower()
        source_seat = prompt.get("source_seat")
        amount = int(prompt.get("amount", 1))
        reduce_max_hp = int(prompt.get("reduce_max_hp", 0))
        allow_self_save = bool(prompt.get("allow_self_save", True))
        force_instant_dead = bool(prompt.get("force_instant_dead", False))
        source_player = self._player_by_seat(source_seat) if source_seat else None

        if mode == "nullify":
            if not prompt.get("can_nullify") or actor.sealed_active:
                raise GameError("当前无法打出【无懈可击】。")
            match = next((c for c in actor.hand if c["type"] == "nullify"), None)
            if not match:
                raise GameError("手牌中没有【无懈可击】。")
            self.active_prompt = None
            self._discard_card(self._pop_card(actor, match["id"], "nullify"))
            self._add_log(f"{actor.seat}号【{actor.name}】打出【无懈可击】，直接无视了本次 {amount} 点伤害！")
            self._add_feed(
                kind="nullify",
                icon="nullify",
                badge="无懈可击",
                actor=actor,
                target=source_player,
                accent="blue",
            )
            self._emit_event("card_nullify", {"seat": actor.seat, "source_seat": source_seat})
        elif mode == "cactus":
            if (
                not prompt.get("can_cactus")
                or actor.sealed_active
                or not self._has_skill(actor, "cactus")
                or (not self._is_copying_echo(actor, "cactus") and (actor.cactus_skill_used or actor.cactus_cooldown > 0))
            ):
                raise GameError("当前无法发动【仙人掌】荆棘。")
            self.active_prompt = None
            self._trigger_cactus_reflect(
                actor,
                source_seat,
                amount=amount,
                reduce_max_hp=reduce_max_hp,
                allow_self_save=allow_self_save,
                force_instant_dead=force_instant_dead,
                damage_kind=prompt.get("kind"),
            )
        else:
            self.active_prompt = None
            self.effect_queue.insert(
                0,
                {
                    "type": "damage",
                    "target_seat": actor.seat,
                    "amount": amount,
                    "reduce_max_hp": reduce_max_hp,
                    "source_seat": source_seat,
                    "allow_self_save": allow_self_save,
                    "force_instant_dead": force_instant_dead,
                    "kind": prompt.get("kind"),
                },
            )

        self._process_queue()

    def _action_respond_aoe(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        prompt = self.active_prompt
        if not prompt or prompt["type"] != "aoe_respond" or prompt["target_seat"] != actor.seat:
            raise GameError("当前不需要你响应群体锦囊牌。")

        mode = str(action.get("response_mode") or "").strip().lower()
        if not mode:
            mode = "card" if bool(action.get("use_card", False)) else "pass"

        aoe_type = prompt["aoe_type"]
        needed = prompt["card_needed"]
        source_seat = prompt["source_seat"]
        aoe_ctx = prompt.get("aoe_ctx")
        source_player = self._player_by_seat(source_seat)

        need_name = CARDS[needed]["name"]
        aoe_name = CARDS[aoe_type]["name"]

        if mode == "nullify":
            if not prompt.get("can_nullify") or actor.sealed_active:
                raise GameError("当前无法打出【无懈可击】。")
            match = next((c for c in actor.hand if c["type"] == "nullify"), None)
            if not match:
                raise GameError("手牌中没有【无懈可击】。")
            self.active_prompt = None
            self._discard_card(self._pop_card(actor, match["id"], "nullify"))
            self._add_log(f"{actor.seat}号【{actor.name}】打出【无懈可击】，无视了【{aoe_name}】伤害！")
            self._add_feed(
                kind="nullify",
                icon="nullify",
                badge="无懈可击",
                actor=actor,
                target=source_player,
                accent="blue",
            )
            self._emit_event("card_nullify", {"seat": actor.seat, "source_seat": source_seat})
        elif mode == "cactus":
            if (
                not prompt.get("can_cactus")
                or actor.sealed_active
                or not self._has_skill(actor, "cactus")
                or (not self._is_copying_echo(actor, "cactus") and (actor.cactus_skill_used or actor.cactus_cooldown > 0))
            ):
                raise GameError("当前无法发动【仙人掌】荆棘。")
            self.active_prompt = None
            self._trigger_cactus_reflect(actor, source_seat, amount=1, damage_kind=aoe_type)
        elif mode == "card":
            if actor.sealed_active or not prompt.get("can_card", True):
                raise GameError(f"当前无法打出【{need_name}】！")
            card_id = action.get("card_id")
            if not card_id:
                match = next((c for c in actor.hand if c["type"] == needed), None)
                if not match:
                    raise GameError(f"手牌中没有【{need_name}】。")
                card_id = match["id"]
            self.active_prompt = None
            card = self._pop_card(actor, str(card_id), needed)
            self._discard_card(card)
            if aoe_ctx is not None:
                aoe_ctx["defended_count"] = int(aoe_ctx.get("defended_count", 0)) + 1

            if needed == "dodge" and actor.chaos_active:
                actor.chaos_active = False
                if self.rng.random() >= 0.30:
                    self._emit_event("chaos_triggered", {"seat": actor.seat, "kind": "dodge"})
                    self._add_feed(
                        kind=f"aoe_{needed}",
                        icon=needed,
                        badge="[混乱] 闪失败",
                        actor=actor,
                        target=source_player,
                        accent="purple",
                    )
                    self._add_log(f"[混乱] {actor.seat}号【{actor.name}】打出【闪】响应【{aoe_name}】，但未能闪避成功！")
                    self.effect_queue.insert(
                        0,
                        {
                            "type": "damage",
                            "target_seat": actor.seat,
                            "amount": 1,
                            "source_seat": source_seat,
                            "allow_self_save": True,
                        },
                    )
                    self._process_queue()
                    return

            self._add_log(f"{actor.seat}号【{actor.name}】打出【{need_name}】响应了【{aoe_name}】！")
            self._add_feed(
                kind=f"aoe_{needed}",
                icon=needed,
                badge=f"{need_name}·抵御",
                actor=actor,
                target=source_player,
                accent="blue",
            )
            self._emit_event(
                "card_dodge" if needed == "dodge" else "card_aoe_defend",
                {"seat": actor.seat, "source_seat": source_seat, "card_needed": needed, "aoe_type": aoe_type},
            )
        else:
            self.active_prompt = None
            self._add_log(f"{actor.seat}号【{actor.name}】未响应，承受【{aoe_name}】1点伤害！")
            self.effect_queue.insert(
                0,
                {
                    "type": "damage",
                    "target_seat": actor.seat,
                    "amount": 1,
                    "source_seat": source_seat,
                    "allow_self_save": True,
                },
            )

        self._process_queue()

    def _action_respond_self_save(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        prompt = self.active_prompt
        if not prompt or prompt["type"] != "self_save" or prompt["target_seat"] != actor.seat:
            raise GameError("当前不需要你响应自救。")

        use_peach = bool(action.get("use_peach", False))
        force_instant_dead = bool(prompt.get("force_instant_dead", False))

        if use_peach:
            if actor.sealed_active:
                raise GameError("处于【领主】领域压制状态，无法自救！")
            req_id = action.get("card_id")
            req_type = action.get("card_type")
            if req_id:
                chosen = self._pop_card(actor, str(req_id))
                if chosen["type"] not in ("peach", "wine"):
                    actor.hand.append(chosen)
                    raise GameError("只有【桃】或【酒】可用于濒死自救。")
                card = chosen
            elif req_type in ("peach", "wine"):
                match_card = next((c for c in actor.hand if c["type"] == req_type), None)
                if not match_card:
                    raise GameError(f"手牌中没有【{CARDS[req_type]['name']}】。")
                card = self._pop_card(actor, match_card["id"])
            else:
                match_card = next((c for c in actor.hand if c["type"] in ("peach", "wine")), None)
                if not match_card:
                    raise GameError("手牌中没有【桃】或【酒】。")
                card = self._pop_card(actor, match_card["id"])

            self.active_prompt = None
            self._discard_card(card)
            cname = CARDS[card["type"]]["name"]

            if actor.chaos_active:
                actor.chaos_active = False
                if self.rng.random() >= 0.50:
                    self._emit_event("chaos_triggered", {"seat": actor.seat, "kind": "self_save"})
                    self._add_feed(
                        kind="self_save",
                        icon=card["type"],
                        badge=f"[混乱] {cname}自救失败",
                        actor=actor,
                        target_text="混沌失效",
                        accent="purple",
                    )
                    self._add_log(
                        f"[混乱] {actor.seat}号【{actor.name}】在濒死瞬间尝试用【{cname}】自救失败！"
                    )
                    self._handle_zero_hp(actor, force_instant_dead=force_instant_dead)
                    self._process_queue()
                    return

            if card["type"] == "peach":
                actor.poison_stage = None
                actor.poison_ticks_remaining = 0
                actor.poison_revealed = False
                if actor.anti_heal_turns > 0:
                    if actor.miracle_heal_buff:
                        actor.anti_heal_turns = 0
                        actor.miracle_heal_buff = False
                    actor.hp = 1
                else:
                    bonus = 1 if actor.miracle_heal_buff else 0
                    if bonus:
                        actor.miracle_heal_buff = False
                    actor.hp = min(actor.max_hp, 1 + bonus)
            else:
                actor.hp = 1
            actor.status = "alive"
            self._add_log(f"{actor.seat}号【{actor.name}】在濒死瞬间使用【{cname}】自救，保留 {actor.hp} 点生命！")
            self._add_feed(
                kind="self_save",
                icon=card["type"],
                badge=f"{cname}·自救",
                actor=actor,
                target_text="保命成功",
                accent="pink" if card["type"] == "peach" else "purple",
            )
            self._emit_event(
                "card_wine" if card["type"] == "wine" else "card_peach",
                {"source_seat": actor.seat, "target_seat": actor.seat, "mode": "self_save"},
            )
            self._check_bounty_rogue(actor)
        else:
            self.active_prompt = None
            self._handle_zero_hp(actor, force_instant_dead=force_instant_dead)

        self._process_queue()

    def _action_respond_nullify_trick(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        prompt = self.active_prompt
        if not prompt or prompt["type"] != "nullify_trick" or prompt["target_seat"] != actor.seat:
            raise GameError("当前不需要你响应【无懈可击】。")

        use_nullify = bool(action.get("use_nullify", False))
        source_seat = prompt["source_seat"]
        trick_kind = prompt["trick_kind"]
        card_name = prompt.get("card_name", "锦囊牌")
        source_player = self._player_by_seat(source_seat)

        if use_nullify:
            if actor.sealed_active:
                raise GameError("处于【领主】领域压制状态，无法打出【无懈可击】！")
            match = next((c for c in actor.hand if c["type"] == "nullify"), None)
            if not match:
                raise GameError("手牌中没有【无懈可击】。")
            self.active_prompt = None
            self._discard_card(self._pop_card(actor, match["id"], "nullify"))
            self._add_log(
                f"{actor.seat}号【{actor.name}】打出【无懈可击】，抵消了 {source_seat}号 的【{card_name}】！"
            )
            self._add_feed(
                kind="nullify",
                icon="nullify",
                badge="无懈可击",
                actor=actor,
                target=source_player,
                detail=card_name,
                accent="blue",
            )
            self._emit_event("card_nullify", {"seat": actor.seat, "source_seat": source_seat, "trick_kind": trick_kind})
        else:
            self.active_prompt = None
            self._execute_trick_effect(
                {
                    "trick_kind": trick_kind,
                    "source_seat": source_seat,
                    "target_seat": actor.seat,
                    "chaos_shifted": bool(prompt.get("chaos_shifted")),
                }
            )

        self._process_queue()

    def _action_respond_pick_target_card(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        prompt = self.active_prompt
        if not prompt or prompt["type"] != "pick_target_card" or prompt["actor_seat"] != actor.seat:
            raise GameError("当前不需要你挑选目标手牌。")

        target = self._player_by_seat(prompt["target_seat"])
        trick_kind = prompt["trick_kind"]
        chaos_prefix = "[混乱] " if prompt.get("chaos_shifted") else ""
        if target.status not in ("alive", "dying") or not target.hand:
            self.active_prompt = None
            self._maybe_finish_discard_phase()
            self._process_queue()
            return

        card_id = str(action.get("card_id", ""))
        chosen = self._pop_card(target, card_id)
        self.active_prompt = None

        if trick_kind == "steal":
            actor.hand.append(chosen)
            self._add_log(
                f"{chaos_prefix}{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】使用【顺手牵羊】，挑选并拿走了 1 张手牌！"
            )
            self._add_feed(
                kind="play_steal",
                icon="steal",
                badge=f"{chaos_prefix}顺手牵羊",
                actor=actor,
                target=target,
                detail="选拿1张牌",
                accent="blue",
            )
            self._emit_event("card_steal", {"source_seat": actor.seat, "target_seat": target.seat})
        else:
            self._discard_card(chosen)
            cname = CARDS[chosen["type"]]["name"]
            self._add_log(
                f"{chaos_prefix}{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】使用【过河拆桥】，弃置了目标的【{cname}】！"
            )
            self._add_feed(
                kind="play_dismantle",
                icon="dismantle",
                badge=f"{chaos_prefix}过河拆桥",
                actor=actor,
                target=target,
                detail=f"弃【{cname}】",
                accent="orange",
            )
            self._emit_event("card_dismantle", {"source_seat": actor.seat, "target_seat": target.seat, "card_type": chosen["type"]})

        self._maybe_finish_discard_phase()
        self._process_queue()

    def _action_respond_card_duel(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        prompt = self.active_prompt
        if not prompt or prompt["type"] != "card_duel_turn" or prompt["responder_seat"] != actor.seat:
            raise GameError("当前不需要你响应【决斗】出杀。")

        use_strike = bool(action.get("use_strike", False))
        opponent_seat = int(prompt["opponent_seat"])
        opponent = self._player_by_seat(opponent_seat)
        strikes_played = int(prompt.get("strikes_played", 0))

        if use_strike:
            if actor.sealed_active:
                raise GameError("处于【领主】领域压制状态，无法在【决斗】中打出【杀】！")
            req_id = action.get("card_id")
            if req_id:
                card = self._pop_card(actor, str(req_id), "strike")
            else:
                match = next((c for c in actor.hand if c["type"] == "strike"), None)
                if not match:
                    raise GameError("手牌中没有【杀】。")
                card = self._pop_card(actor, match["id"], "strike")
            self._discard_card(card)
            strikes_played += 1
            self._add_log(
                f"【决斗第 {strikes_played} 击】{actor.seat}号【{actor.name}】打出【杀】，轮到 {opponent.seat}号【{opponent.name}】出【杀】回应！"
            )
            self._emit_event("card_duel_strike", {"seat": actor.seat, "next_seat": opponent.seat, "count": strikes_played})
            self.active_prompt = {
                "type": "card_duel_turn",
                "source_seat": prompt["source_seat"],
                "target_seat": prompt["target_seat"],
                "responder_seat": opponent.seat,
                "opponent_seat": actor.seat,
                "round": int(prompt.get("round", 1)) + 1,
                "strikes_played": strikes_played,
                "chaos_shifted": bool(prompt.get("chaos_shifted")),
            }
            return

        self.active_prompt = None
        self._add_log(
            f"【决斗落败】{actor.seat}号【{actor.name}】选择不出【杀】，受到来自 {opponent.seat}号【{opponent.name}】的 1 点伤害！"
        )
        self._add_feed(
            kind="card_duel_loss",
            icon="duel",
            badge="决斗落败 -1♥",
            actor=opponent,
            target=actor,
            detail=f"共出{strikes_played}杀",
            accent="red",
        )
        self._emit_event(
            "card_duel_resolved",
            {"winner_seat": opponent.seat, "loser_seat": actor.seat, "strikes_played": strikes_played},
        )
        self._apply_damage(actor.seat, 1, source_seat=opponent.seat, allow_self_save=True, damage_kind="card_duel")
        self._process_queue()

    def _action_respond_harvest_pick(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        prompt = self.active_prompt
        if not prompt or prompt["type"] != "harvest_pick" or prompt["picker_seat"] != actor.seat:
            raise GameError("当前不需要你在【五谷丰登】中选牌。")
        if actor.sealed_active:
            raise GameError("处于【领主】领域压制状态，跳过本次选牌。")

        card_id = str(action.get("card_id", ""))
        pool = [dict(c) for c in prompt.get("pool", [])]
        picked_idx = next((idx for idx, c in enumerate(pool) if c["id"] == card_id), -1)
        if picked_idx < 0:
            raise GameError("所选卡牌已不在【五谷丰登】牌池中。")

        chosen = pool.pop(picked_idx)
        actor.hand.append(chosen)
        cname = CARDS[chosen["type"]]["name"]
        picked = list(prompt.get("picked", []))
        picked.append({"seat": actor.seat, "name": actor.name, "card": dict(chosen)})

        self._add_log(f"【五谷丰登】{actor.seat}号【{actor.name}】选择了【{cname}】！")
        self._emit_event("card_harvest_pick", {"seat": actor.seat, "card": dict(chosen)})
        self.active_prompt = None
        self._advance_harvest_picker(
            {
                "source_seat": prompt["source_seat"],
                "pool": pool,
                "picked": picked,
                "remaining_queue": list(prompt.get("remaining_queue", [])),
            }
        )

    def _action_respond_lord_reveal(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        prompt = self.active_prompt
        if not prompt or prompt["type"] != "lord_reveal" or prompt["actor_seat"] != actor.seat:
            raise GameError("当前不是你的刺客公布身份时机。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat not in prompt["candidates"]:
            raise GameError("必须选择一名尚未暴露身份的玩家。")

        target = self._player_by_seat(target_seat)
        actor.lord_reveals_used += 1
        self.active_prompt = None

        self._add_log(
            f"【刺客遗命】{actor.seat}号公布：{target.seat}号【{target.name}】的真实身份是【{ROLES[target.role]['name']}】！"
        )
        self._add_feed(
            kind="lord_reveal",
            icon="assassin",
            badge="公开身份",
            actor=actor,
            target=target,
            detail=ROLES[target.role]["name"],
            accent="pink",
        )
        self._reveal_player(target, by_assassin=actor.seat)
        if self._check_win_conditions():
            return
        self._process_queue()

    def _action_respond_duel(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        prompt = self.active_prompt
        if not prompt or prompt["type"] != "duel":
            raise GameError("当前没有进行中的生死单挑。")
        if actor.seat not in (prompt["challenger_seat"], prompt["target_seat"]):
            raise GameError("你不是本次单挑的参与者。")

        choice = str(action.get("choice", ""))
        if choice not in RPS_CHOICES:
            raise GameError("必须出拳：rock(石头) / paper(布) / scissors(剪刀)。")

        prompt["choices"][actor.seat] = choice
        c_seat = prompt["challenger_seat"]
        t_seat = prompt["target_seat"]
        if c_seat not in prompt["choices"] or t_seat not in prompt["choices"]:
            return

        c_choice = prompt["choices"][c_seat]
        t_choice = prompt["choices"][t_seat]
        cn = {"rock": "石头", "paper": "布", "scissors": "剪刀"}

        if c_choice == t_choice:
            prompt["round"] += 1
            prompt["last_tie"] = {"round": prompt["round"] - 1, "choice": c_choice}
            prompt["choices"] = {}
            c_player = self._player_by_seat(c_seat)
            t_player = self._player_by_seat(t_seat)
            self._add_log(f"生死单挑第 {prompt['round'] - 1} 局双方同出【{cn[c_choice]}】，平局自动重猜！")
            self._add_feed(
                kind="duel_tie",
                icon="demon",
                badge="单挑平局",
                actor=c_player,
                target=t_player,
                detail=f"同出{cn[c_choice]}",
                accent="purple",
            )
            self._emit_event("duel_tie", {"challenger_seat": c_seat, "target_seat": t_seat, "choice": c_choice})
            return

        wins_against = {"rock": "scissors", "scissors": "paper", "paper": "rock"}
        if wins_against[c_choice] == t_choice:
            winner_seat, loser_seat = c_seat, t_seat
            w_choice, l_choice = c_choice, t_choice
        else:
            winner_seat, loser_seat = t_seat, c_seat
            w_choice, l_choice = t_choice, c_choice

        self.active_prompt = None
        loser = self._player_by_seat(loser_seat)
        winner = self._player_by_seat(winner_seat)
        self._add_log(
            f"生死单挑揭晓：{c_seat}号出【{cn[c_choice]}】，{t_seat}号出【{cn[t_choice]}】——{winner.seat}号获胜，{loser.seat}号落败！"
        )
        self._add_feed(
            kind="duel_win",
            icon="demon",
            badge="单挑胜",
            actor=winner,
            target=loser,
            detail=f"{cn[w_choice]} 胜 {cn[l_choice]}",
            accent="purple",
        )
        self._emit_event(
            "duel_resolved",
            {
                "challenger_seat": c_seat,
                "target_seat": t_seat,
                "challenger_choice": c_choice,
                "target_choice": t_choice,
                "winner_seat": winner_seat,
                "loser_seat": loser_seat,
            },
        )

        force_dead = not self.settings.demon_duel_revivable
        challenger = self._player_by_seat(c_seat)
        winner_is_demon = self._has_skill(winner, "demon")
        if self._is_copying_echo(challenger, "demon"):
            self._complete_echo_copy_use(challenger)
        if winner_is_demon and loser.role == "mom":
            loser.killed_by_demon_duel = True
            loser.killed_by_demon_duel_faction = winner.faction
        self._handle_zero_hp(loser, force_instant_dead=force_dead)
        self._process_queue()

    # ------------------------------------------------------------------
    # Role Skills (25 roles)
    # ------------------------------------------------------------------

    def _reveal_skill_user(self, actor: PlayerState) -> None:
        self._reveal_player(actor)

    def _action_skill_guard(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if not self._has_skill(actor, "guard"):
            raise GameError("只有【守卫】可以发动生命守护。")
        self._can_use_active_skill(actor)
        is_echo = self._is_copying_echo(actor, "guard")
        if not is_echo and actor.guard_skill_used:
            raise GameError("守卫的【生命守护】整局限使用一次。")
        if not is_echo and actor.guard_cooldown > 0:
            raise GameError(f"守卫的【生命守护】冷却中（还需等待 {actor.guard_cooldown} 个自己回合开始）。")

        target_seat = int(action.get("target_seat", 0))
        amount = int(action.get("amount", 0))
        if target_seat == actor.seat:
            raise GameError("不能把生命值转移给自己。")
        target = self._player_by_seat(target_seat)
        self._assert_can_target_by_skill(actor, target)
        if target.status != "alive":
            raise GameError("只能将生命值转移给存活的玩家。")
        if target.anti_heal_turns > 0:
            raise GameError("目标处于【禁疗】状态，无法转移生命值给他。")
        if amount < 1 or amount > actor.hp:
            raise GameError(f"转移数值必须在 1 到 {actor.hp} 之间。")

        self._mark_turn_acted(actor)
        self._reveal_skill_user(actor)
        self._consume_echo_or_role_skill(
            actor, "guard", "guard_skill_used", "guard_cooldown", self.settings.guard_cooldown_turns
        )
        actor.hp -= amount
        target.hp += amount
        self._add_log(
            f"【生命守护】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）将 {amount} 点生命守护转移给 {target.seat}号【{target.name}】（目标当前：{target.hp} 血）！"
        )
        self._add_feed(
            kind="skill_guard",
            icon="guard",
            badge=f"守护 +{amount}♥",
            actor=actor,
            target=target,
            accent="green",
        )
        self._emit_event("skill_guard", {"source_seat": actor.seat, "target_seat": target.seat, "amount": amount})

        if actor.hp <= 0:
            self._handle_zero_hp(actor, force_instant_dead=False)
        else:
            self._check_bounty_rogue(actor)
        self._process_queue()

    def _action_skill_loyalist(self, actor: PlayerState) -> None:
        if not self._has_skill(actor, "loyalist"):
            raise GameError("只有【忠臣】可以发动忠烈自爆。")
        self._can_use_active_skill(actor)
        is_echo = self._is_copying_echo(actor, "loyalist")
        if not is_echo and actor.loyalist_skill_used:
            raise GameError("忠臣的【忠烈自爆】整局限使用一次。")
        if not is_echo and actor.loyalist_cooldown > 0:
            raise GameError(f"忠臣的【忠烈自爆】冷却中（还需等待 {actor.loyalist_cooldown} 个自己回合开始）。")

        neighbors = [
            s for s in self._nearest_alive_neighbors(actor.seat)
            if not self._is_ghost_void(self._player_by_seat(s))
        ]
        knight = self._active_dueling_knight_for(actor)
        if knight and any(n != knight.seat for n in neighbors):
            raise GameError(f"你处于与 {knight.seat}号【骑士】的决斗中，自爆会波及其他人，当前无法发动。")

        base_dmg = max(1, int(self.settings.loyalist_damage or max(1, self.settings.initial_hp - 1)))
        dmg = base_dmg if is_echo else max(1, base_dmg - actor.loyalist_uses)
        if not is_echo:
            actor.loyalist_uses += 1

        self._mark_turn_acted(actor)
        self._reveal_skill_user(actor)
        self._add_log(
            f"【技能暴露】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）发动忠烈自爆，对相邻存活玩家 {neighbors} 造成 {dmg} 点不可闪避伤害{'（保留1滴血）' if is_echo else ''}！"
        )
        self._add_feed(
            kind="skill_loyalist",
            icon="loyalist",
            badge=f"自爆 -{dmg}♥",
            actor=actor,
            target_text="、".join(f"{s}号" for s in neighbors) or "无相邻目标",
            accent="gold",
        )
        self._emit_event("skill_loyalist", {"source_seat": actor.seat, "targets": neighbors, "damage": dmg})

        if is_echo:
            actor.hp = 1
            self._complete_echo_copy_use(actor)
        else:
            self._handle_zero_hp(actor, force_instant_dead=False)
            if self.phase != "playing":
                return

        for t_seat in neighbors:
            self.effect_queue.append(
                {
                    "type": "incoming_damage",
                    "target_seat": t_seat,
                    "amount": dmg,
                    "source_seat": actor.seat,
                    "kind": "loyalist_skill",
                    "can_nullify": False,
                    "can_cactus": True,
                    "allow_self_save": True,
                }
            )
        self._process_queue()

    def _action_skill_cowboy_lock(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if not self._has_skill(actor, "cowboy"):
            raise GameError("只有【牛仔】可以发动午时已到。")
        self._can_use_active_skill(actor)
        is_echo = self._is_copying_echo(actor, "cowboy")
        if (
            (not is_echo and (actor.cowboy_skill_used or actor.cowboy_cooldown > 0 or actor.cowboy_recover_turns > 0))
            or actor.cowboy_target_seat is not None
        ):
            raise GameError("牛仔的【午时已到】当前不可使用或正在冷却中。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能锁定自己。")
        target = self._player_by_seat(target_seat)
        self._assert_can_target_by_skill(actor, target)
        if target.status != "alive":
            raise GameError("只能锁定存活玩家。")

        self._mark_turn_acted(actor)
        if not is_echo and self.settings.cowboy_cooldown_turns == 0:
            actor.cowboy_skill_used = True
        actor.cowboy_target_seat = target.seat
        actor.cowboy_charge = 1
        self._reveal_skill_user(actor)

        if self.current_seat == actor.seat and self.sub_phase == "draw":
            self.sub_phase = "action"
            self.draws_remaining = 0

        self._add_log(
            f"【午时已到】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）锁定了 {target.seat}号【{target.name}】（初始蓄力 1 点）！蓄力期间无法抽牌或出牌。"
        )
        self._add_feed(
            kind="skill_cowboy_lock",
            icon="cowboy",
            badge="午时已到·锁定",
            actor=actor,
            target=target,
            detail="蓄力1点",
            accent="gold",
        )
        self._emit_event(
            "skill_cowboy_lock",
            {"source_seat": actor.seat, "target_seat": target.seat, "charge": 1},
        )

    def _action_skill_cowboy_fire(self, actor: PlayerState) -> None:
        if not self._has_skill(actor, "cowboy"):
            raise GameError("只有【牛仔】可以开枪。")
        if self.phase != "playing" or self.active_prompt is not None:
            raise GameError("当前无法开枪。")
        if actor.status != "alive":
            raise GameError("只有存活状态下才能开枪。")
        if actor.sealed_active:
            raise GameError("你当前被【领主】领域压制，无法开枪。")
        if actor.cowboy_target_seat is None:
            raise GameError("牛仔当前未在蓄力锁定状态。")

        target = self._player_by_seat(actor.cowboy_target_seat)
        if target.status != "alive":
            raise GameError("目标已不在存活状态，蓄力失效。")
        self._assert_knight_duel_target(actor, target.seat)

        charge = max(1, min(target.hp, actor.cowboy_charge))
        actor.cowboy_target_seat = None
        actor.cowboy_charge = 0
        self._consume_echo_or_role_skill(
            actor, "cowboy", "cowboy_skill_used", "cowboy_cooldown", self.settings.cowboy_cooldown_turns
        )

        self._mark_turn_acted(actor)
        self._add_log(
            f"【午时开枪】{actor.seat}号【{ROLES[actor.role]['name']}】扣动扳机，对 {target.seat}号【{target.name}】打出 {charge} 点不可闪避伤害！"
        )
        self._add_feed(
            kind="skill_cowboy_fire",
            icon="cowboy",
            badge=f"神射手 -{charge}♥",
            actor=actor,
            target=target,
            detail="不可闪避",
            accent="red",
        )
        self._emit_event(
            "skill_cowboy_fire",
            {"source_seat": actor.seat, "target_seat": target.seat, "damage": charge},
        )
        self.effect_queue.append(
            {
                "type": "incoming_damage",
                "target_seat": target.seat,
                "amount": charge,
                "source_seat": actor.seat,
                "kind": "cowboy_fire",
                "can_nullify": False,
                "can_cactus": False,
                "allow_self_save": True,
            }
        )
        self._process_queue()

    def _action_skill_knight(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if not self._has_skill(actor, "knight"):
            raise GameError("只有【骑士】可以发起骑士决斗。")
        self._can_use_active_skill(actor)
        is_echo = self._is_copying_echo(actor, "knight")
        if (
            (not is_echo and (actor.knight_skill_used or actor.knight_cooldown > 0 or actor.knight_recover_turns > 0))
            or actor.knight_duel_target_seat is not None
        ):
            raise GameError("骑士决斗当前不可使用或正在冷却中。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己发起骑士决斗。")
        target = self._player_by_seat(target_seat)
        self._assert_can_target_by_skill(actor, target, respect_emperor_ward=True)
        if target.status != "alive":
            raise GameError("只能对存活玩家发起骑士决斗。")

        self._mark_turn_acted(actor)
        if not is_echo and self.settings.knight_cooldown_turns == 0:
            actor.knight_skill_used = True
        actor.knight_duel_target_seat = target.seat
        self._reveal_skill_user(actor)

        self._add_log(
            f"【骑士决斗】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）挑战 {target.seat}号【{target.name}】！决斗结束前，目标只能对决斗发起者或自己出牌/放技能。"
        )
        self._add_feed(
            kind="skill_knight",
            icon="knight",
            badge="骑士决斗",
            actor=actor,
            target=target,
            detail="限制目标",
            accent="blue",
        )
        self._emit_event("skill_knight", {"source_seat": actor.seat, "target_seat": target.seat})

    def _action_skill_killer(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if not self._has_skill(actor, "killer"):
            raise GameError("只有【杀手】可以发动斩杀技能。")
        self._can_use_active_skill(actor)
        is_echo = self._is_copying_echo(actor, "killer")
        if not is_echo and actor.killer_skill_used:
            raise GameError("杀手的【斩杀】技能整局只能使用一次。")
        if not is_echo and actor.killer_cooldown > 0:
            raise GameError(f"杀手的【斩杀】冷却中（还需等待 {actor.killer_cooldown} 个自己回合开始）。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己发动斩杀。")
        target = self._player_by_seat(target_seat)
        self._assert_can_target_by_skill(actor, target)
        if target.status != "alive":
            raise GameError("目标必须是存活玩家。")

        self._mark_turn_acted(actor)
        self._consume_echo_or_role_skill(
            actor, "killer", "killer_skill_used", "killer_cooldown", self.settings.killer_cooldown_turns
        )
        self._reveal_skill_user(actor)

        dodge_note = "可被【闪】躲避" if self.settings.killer_skill_dodgeable else "不可被【闪】躲避"
        self._add_log(
            f"【斩杀】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）对 {target.seat}号【{target.name}】造成 1 点伤害并扣除 1 点最大生命值（{dodge_note}）！"
        )
        self._add_feed(
            kind="skill_killer",
            icon="killer",
            badge="斩杀(-1上限)",
            actor=actor,
            target=target,
            accent="red",
        )
        self._emit_event("skill_killer", {"source_seat": actor.seat, "target_seat": target.seat})

        if self.settings.killer_skill_dodgeable:
            self.effect_queue.append(
                {
                    "type": "strike_hit",
                    "target_seat": target.seat,
                    "source_seat": actor.seat,
                    "amount": 1,
                    "dodges_required": 1,
                    "reduce_max_hp": 1,
                    "can_nullify": False,
                    "kind": "killer_skill",
                }
            )
        else:
            self.effect_queue.append(
                {
                    "type": "incoming_damage",
                    "target_seat": target.seat,
                    "amount": 1,
                    "reduce_max_hp": 1,
                    "source_seat": actor.seat,
                    "kind": "killer_skill",
                    "can_nullify": False,
                    "can_cactus": True,
                    "allow_self_save": True,
                }
            )
        self._process_queue()

    def _action_skill_doctor(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if not self._has_skill(actor, "doctor"):
            raise GameError("只有【医生】可以发动起死回生。")
        self._can_use_active_skill(actor)
        is_echo = self._is_copying_echo(actor, "doctor")
        if not is_echo and actor.doctor_skill_used:
            raise GameError("医生的【起死回生】整局限使用一次。")
        if not is_echo and actor.doctor_cooldown > 0:
            raise GameError(f"医生的【起死回生】冷却中（还需等待 {actor.doctor_cooldown} 个自己回合开始）。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己使用【起死回生】。")
        target = self._player_by_seat(target_seat)
        self._assert_can_target_by_skill(actor, target)
        if target.status not in ("dead", "dying"):
            raise GameError("只能复活已出局或濒死的玩家。")

        self._mark_turn_acted(actor)
        self._consume_echo_or_role_skill(
            actor, "doctor", "doctor_skill_used", "doctor_cooldown", self.settings.doctor_cooldown_turns
        )
        self._reveal_skill_user(actor)
        previous_hp = max(0, target.hp)
        self._revive_target(target, is_peach_card=False)

        self._add_log(
            f"【技能暴露】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）施展【起死回生】，将 {target.seat}号【{target.name}】复活（恢复至 {target.hp}/{target.max_hp} 血，保留原手牌）！"
        )
        self._add_feed(
            kind="skill_doctor",
            icon="doctor",
            badge="起死回生",
            actor=actor,
            target=target,
            detail=f"复活至{target.hp}♥",
            accent="green",
        )
        self._emit_event("skill_doctor", {
            "source_seat": actor.seat, "target_seat": target.seat,
            "hp": target.hp, "restored": target.hp - previous_hp,
        })
        self._check_bounty_rogue(target)
        self._check_win_conditions()

    def _action_skill_detective(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if not self._has_skill(actor, "detective"):
            raise GameError("只有【侦探】可以发动真相大白。")
        self._can_use_active_skill(actor)
        is_echo = self._is_copying_echo(actor, "detective")
        if not is_echo and actor.detective_skill_used:
            raise GameError("侦探的【真相大白】整局限使用一次。")
        if not is_echo and actor.detective_cooldown > 0:
            raise GameError(f"侦探的【真相大白】冷却中（还需等待 {actor.detective_cooldown} 个自己回合开始）。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己使用【真相大白】。")
        target = self._player_by_seat(target_seat)
        self._assert_can_target_by_skill(actor, target)
        if target.status not in ("alive", "dying"):
            raise GameError("只能对存活或濒死玩家发动【真相大白】。")
        if target.revealed:
            raise GameError("该玩家的身份已经公开。")

        self._mark_turn_acted(actor)
        self._consume_echo_or_role_skill(
            actor, "detective", "detective_skill_used", "detective_cooldown", self.settings.detective_cooldown_turns
        )
        self._reveal_skill_user(actor)
        role_name = ROLES[target.role]["name"]

        trickster_drawn = 0
        if target.role == "trickster":
            trickster_drawn = len(self._draw_cards(target, 2))
            self._add_log(
                f"【真相大白】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）揭露 {target.seat}号【{target.name}】是【{role_name}】，欺诈师立刻抽取了 {trickster_drawn} 张牌！"
            )
        else:
            self._add_log(
                f"【技能暴露】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）发动【真相大白】，揭露 {target.seat}号【{target.name}】是【{role_name}】！"
            )
        self._add_feed(
            kind="skill_detective",
            icon="detective",
            badge="真相大白",
            actor=actor,
            target=target,
            detail=f"{role_name}" + (f" · +{trickster_drawn}牌" if trickster_drawn else ""),
            accent="blue",
        )
        self._emit_event("skill_detective", {"source_seat": actor.seat, "target_seat": target.seat, "role": target.role, "trickster_drawn": trickster_drawn})
        self._reveal_player(target, by_detective=actor.seat)
        self._check_win_conditions()

    def _action_skill_assassin(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if not self._has_skill(actor, "assassin"):
            raise GameError("只有【刺客】可以发动刺杀。")
        self._can_use_active_skill(actor)
        is_echo = self._is_copying_echo(actor, "assassin")
        if not is_echo and actor.assassin_skill_used:
            raise GameError("刺客的【刺杀】整局限使用一次。")
        if not is_echo and actor.assassin_cooldown > 0:
            raise GameError(f"刺客的【刺杀】冷却中（还需等待 {actor.assassin_cooldown} 个自己回合开始）。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能刺杀自己。")
        target = self._player_by_seat(target_seat)
        self._assert_can_target_by_skill(actor, target)
        if target.status != "alive":
            raise GameError("只能刺杀存活玩家。")
        if target.revealed:
            raise GameError("只能猜测尚未公开身份的玩家。")

        guessed_role = str(action.get("guessed_role", "")).strip()
        if guessed_role not in ROLES:
            raise GameError("请选择有效的猜测职业。")

        self._mark_turn_acted(actor)
        self._consume_echo_or_role_skill(
            actor, "assassin", "assassin_skill_used", "assassin_cooldown", self.settings.assassin_cooldown_turns
        )
        self._reveal_skill_user(actor)
        guess_name = ROLES[guessed_role]["name"]

        if target.role == guessed_role:
            target_is_undead = self._has_skill(target, "undead")
            self._reveal_player(target, by_assassin=actor.seat)
            if target.hp > 1:
                dmg = target.hp - 1
                self._add_log(
                    f"【刺杀命中！】{actor.seat}号【{actor.name}】精准猜中 {target.seat}号【{target.name}】是【{guess_name}】，公开其身份并使其重创掉至 1 血！"
                )
                self._add_feed(
                    kind="skill_assassin",
                    icon="assassin",
                    badge=f"猜中·{guess_name}",
                    actor=actor,
                    target=target,
                    detail="公开身份·1血",
                    accent="red",
                )
                self._emit_event(
                    "skill_assassin_hit",
                    {"source_seat": actor.seat, "target_seat": target.seat, "guessed_role": guessed_role, "lethal": False},
                )
                self._apply_damage(target.seat, dmg, source_seat=actor.seat, allow_self_save=False)
            else:
                self._add_log(
                    f"【刺杀毙命！】{actor.seat}号【{actor.name}】精准猜中 1 血的 {target.seat}号【{target.name}】是【{guess_name}】，公开其身份并{'令其进入亡灵濒死！' if target_is_undead else '直接将其秒杀出局！'}"
                )
                self._add_feed(
                    kind="skill_assassin",
                    icon="assassin",
                    badge=f"秒杀·{guess_name}",
                    actor=actor,
                    target=target,
                    detail="直接出局" if not target_is_undead else "打入濒死",
                    accent="red",
                )
                self._emit_event(
                    "skill_assassin_hit",
                    {"source_seat": actor.seat, "target_seat": target.seat, "guessed_role": guessed_role, "lethal": True},
                )
                self._apply_damage(
                    target.seat,
                    1,
                    source_seat=actor.seat,
                    allow_self_save=False,
                    force_instant_dead=(not target_is_undead),
                )
            self._process_queue()
        else:
            self._add_log(
                f"【刺杀落空】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）猜测 {target.seat}号【{target.name}】为【{guess_name}】失败，身份暴露！"
            )
            self._add_feed(
                kind="skill_assassin",
                icon="assassin",
                badge="刺杀猜错",
                actor=actor,
                target=target,
                detail=f"非{guess_name}",
                accent="pink",
            )
            self._emit_event(
                "skill_assassin_miss",
                {"source_seat": actor.seat, "target_seat": target.seat, "guessed_role": guessed_role},
            )
            self._process_queue()

    def _action_skill_lord(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if not self._has_skill(actor, "lord"):
            raise GameError("只有【领主】可以发动领域压制。")
        self._can_use_active_skill(actor)
        is_echo = self._is_copying_echo(actor, "lord")
        if not is_echo and actor.lord_skill_used:
            raise GameError("领主的领域压制整局限使用一次。")
        if not is_echo and actor.lord_cooldown > 0:
            raise GameError(f"领主的【领域压制】冷却中（还需等待 {actor.lord_cooldown} 个自己回合开始）。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能封锁自己。")
        target = self._player_by_seat(target_seat)
        self._assert_can_target_by_skill(actor, target)
        if target.status != "alive":
            raise GameError("只能封锁存活玩家。")

        self._mark_turn_acted(actor)
        self._consume_echo_or_role_skill(
            actor, "lord", "lord_skill_used", "lord_cooldown", self.settings.lord_cooldown_turns
        )
        self._reveal_skill_user(actor)

        deferred = (self.current_seat == target.seat and self.current_turn_acted)
        target.lord_seal_source_seat = actor.seat
        if deferred:
            target.sealed_pending = True
            self._add_log(
                f"【领域压制】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）封锁了 {target.seat}号【{target.name}】（因本回合已行动，将推迟至其下回合生效）！"
            )
            self._add_feed(
                kind="skill_lord",
                icon="lord",
                badge="压制·下轮生效",
                actor=actor,
                target=target,
                detail="本回合已行动",
                accent="red",
            )
        else:
            target.sealed_active = True
            if self.current_seat == target.seat and self.sub_phase == "draw":
                self.sub_phase = "action"
                self.draws_remaining = 0
            self._add_log(
                f"【领域压制】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）封锁了 {target.seat}号【{target.name}】！持续至其回合结束前无法抽牌、出牌、防御或自救！"
            )
            self._add_feed(
                kind="skill_lord",
                icon="lord",
                badge="领域压制",
                actor=actor,
                target=target,
                detail="禁抽禁出禁闪",
                accent="red",
            )
        self._emit_event(
            "skill_lord", {"source_seat": actor.seat, "target_seat": target.seat, "deferred": deferred}
        )
        self._check_win_conditions()

    def _action_skill_reaper(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if not self._has_skill(actor, "reaper"):
            raise GameError("只有【死神】可以发动死亡收割。")
        self._can_use_active_skill(actor)
        is_echo = self._is_copying_echo(actor, "reaper")
        if not is_echo and actor.reaper_skill_used:
            raise GameError("死神的死亡收割整局限使用一次。")
        if not is_echo and actor.reaper_cooldown > 0:
            raise GameError(f"死神的【死亡收割】冷却中（还需等待 {actor.reaper_cooldown} 个自己回合开始）。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能收割自己。")
        target = self._player_by_seat(target_seat)
        self._assert_can_target_by_skill(actor, target)
        if target.status != "alive" or target.hp != 1:
            raise GameError("死神只能收割当前仅剩 1 滴血的存活玩家。")

        self._mark_turn_acted(actor)
        self._consume_echo_or_role_skill(
            actor, "reaper", "reaper_skill_used", "reaper_cooldown", self.settings.reaper_cooldown_turns
        )
        self._reveal_skill_user(actor)

        if self._has_skill(target, "undead"):
            self._add_log(
                f"【死亡收割】{actor.seat}号【{ROLES[actor.role]['name']}】斩下镰刀！{target.seat}号【亡灵】陷入不灭濒死态！"
            )
            self._add_feed(
                kind="skill_reaper",
                icon="reaper",
                badge="收割·亡灵濒死",
                actor=actor,
                target=target,
                accent="purple",
            )
            self._emit_event("skill_reaper", {
                "source_seat": actor.seat, "target_seat": target.seat, "outcome": "dying",
            })
            self._handle_zero_hp(target, force_instant_dead=False)
        else:
            self._add_log(
                f"【死亡收割】{actor.seat}号【{ROLES[actor.role]['name']}】挥舞死神镰刀，强行收割了 1 血的 {target.seat}号【{target.name}】使其彻底出局！"
            )
            self._add_feed(
                kind="skill_reaper",
                icon="reaper",
                badge="死亡收割",
                actor=actor,
                target=target,
                detail="1血强杀",
                accent="red",
            )
            self._emit_event("skill_reaper", {
                "source_seat": actor.seat, "target_seat": target.seat, "outcome": "dead",
            })
            self._handle_zero_hp(target, force_instant_dead=True)
        self._process_queue()

    def _action_skill_madman(self, actor: PlayerState) -> None:
        if not self._has_skill(actor, "madman"):
            raise GameError("只有【疯子】可以发动疯狂抽牌。")
        self._can_use_active_skill(actor)
        is_echo = self._is_copying_echo(actor, "madman")
        if not is_echo and actor.madman_skill_used:
            raise GameError("疯子的【疯狂抽牌】整局限使用一次。")
        if not is_echo and actor.madman_cooldown > 0:
            raise GameError(f"疯子的【疯狂抽牌】冷却中（还需等待 {actor.madman_cooldown} 次回合开始）。")

        self._mark_turn_acted(actor)
        self._consume_echo_or_role_skill(
            actor, "madman", "madman_skill_used", "madman_cooldown", self.settings.madman_cooldown_turns
        )
        self._reveal_skill_user(actor)
        drawn = self._draw_cards(actor, 2)

        self._add_log(
            f"【疯狂抽牌】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）扣除 1 点生命，疯狂抽取了 {len(drawn)} 张牌！"
        )
        self._add_feed(
            kind="skill_madman",
            icon="madman",
            badge=f"狂抽 +{len(drawn)}牌",
            actor=actor,
            target_text="自扣1♥",
            accent="red",
        )
        self._emit_event("skill_madman", {"seat": actor.seat, "drawn": len(drawn)})
        self._apply_damage(actor.seat, 1, source_seat=actor.seat, allow_self_save=True)
        self._process_queue()

    def _action_skill_demon(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if not self._has_skill(actor, "demon"):
            raise GameError("只有【恶魔之子】可以发起生死单挑。")
        self._can_use_active_skill(actor)
        is_echo = self._is_copying_echo(actor, "demon")
        if not is_echo and actor.demon_skill_used:
            raise GameError("恶魔之子的【生死单挑】整局限使用一次。")
        if not is_echo and actor.demon_cooldown > 0:
            raise GameError(f"恶魔之子的【生死单挑】冷却中（还需等待 {actor.demon_cooldown} 个自己回合开始）。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己发起单挑。")
        target = self._player_by_seat(target_seat)
        self._assert_can_target_by_skill(actor, target)
        if target.status != "alive":
            raise GameError("只能对存活玩家发起生死单挑。")

        self._mark_turn_acted(actor)
        self._consume_echo_or_role_skill(
            actor, "demon", "demon_skill_used", "demon_cooldown", self.settings.demon_cooldown_turns
        )
        self._reveal_skill_user(actor)
        self._add_log(
            f"【技能暴露】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）向 {target.seat}号【{target.name}】发起生死单挑（剪刀石头布）！"
        )
        self._add_feed(
            kind="skill_demon",
            icon="demon",
            badge="生死单挑",
            actor=actor,
            target=target,
            accent="purple",
        )
        self._emit_event("skill_demon", {"source_seat": actor.seat, "target_seat": target.seat})
        self.active_prompt = {
            "type": "duel",
            "challenger_seat": actor.seat,
            "target_seat": target.seat,
            "round": 1,
            "choices": {},
            "last_tie": None,
        }
        self._check_win_conditions()

    def _action_skill_echo(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if actor.role != "echo":
            raise GameError("只有【回声】可以发动人格复制。")
        self._can_use_active_skill(actor)
        if actor.echo_copied_role is not None:
            raise GameError(f"你当前正持有复制来的【{ROLES[actor.echo_copied_role]['skill_name']}】，请先使用它。")
        if actor.echo_skill_used:
            raise GameError("回声的【人格复制】整局限使用一次。")
        if actor.echo_cooldown > 0:
            raise GameError(f"回声的【人格复制】冷却中（还需等待 {actor.echo_cooldown} 个自己回合开始）。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能复制自己。")
        target = self._player_by_seat(target_seat)
        self._assert_can_target_by_skill(actor, target, respect_emperor_ward=True)
        if target.status != "alive":
            raise GameError("只能复制存活玩家的技能。")
        if target.role in ("bounty", "trickster", "echo"):
            raise GameError(f"无法复制【{ROLES[target.role]['name']}】的技能。")

        self._mark_turn_acted(actor)
        self._reveal_skill_user(actor)
        copied_role = target.role
        actor.echo_copied_role = copied_role
        # Intentionally hide copied_role from public logs and public feed!
        self._add_log(
            f"【人格复制】{actor.seat}号【{actor.name}】（回声）公开身份并复制了 {target.seat}号【{target.name}】的能力（具体技能保密）！"
        )
        self._add_feed(
            kind="skill_echo",
            icon="echo",
            badge="人格复制",
            actor=actor,
            target=target,
            detail="复制能力(保密)",
            accent="purple",
        )
        self._emit_event("skill_echo", {"source_seat": actor.seat, "target_seat": target.seat})
        self._emit_event(
            "skill_echo_secret",
            {
                "seat": actor.seat,
                "target_seat": target.seat,
                "copied_role": copied_role,
                "copied_role_name": ROLES[copied_role]["name"],
                "copied_skill_name": ROLES[copied_role]["skill_name"],
            },
        )
        self._check_win_conditions()

    def _action_skill_vampire(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if not self._has_skill(actor, "vampire"):
            raise GameError("只有【吸血鬼】可以发动猩红注入。")
        self._can_use_active_skill(actor)
        is_echo = self._is_copying_echo(actor, "vampire")
        if actor.vampire_mark_target_seat is not None:
            raise GameError("当前已有激活的【猩红注入】标记，结束前无法再次施放。")
        if not is_echo and actor.vampire_skill_used:
            raise GameError("吸血鬼的【猩红注入】整局限使用一次。")
        if not is_echo and actor.vampire_cooldown > 0:
            raise GameError(f"吸血鬼的【猩红注入】冷却中（还需等待 {actor.vampire_cooldown} 个自己回合开始）。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己发动【猩红注入】。")
        target = self._player_by_seat(target_seat)
        self._assert_can_target_by_skill(actor, target)
        if target.status != "alive":
            raise GameError("只能对存活玩家打上【猩红注入】标记。")

        self._mark_turn_acted(actor)
        self._reveal_skill_user(actor)
        if is_echo:
            self._complete_echo_copy_use(actor)
        actor.vampire_mark_target_seat = target.seat
        actor.vampire_mark_turns = 0

        healed = self._heal_vampire_overflow(actor, 1)
        heal_note = f"，自身回复 {healed} 血（当前 {actor.hp} 血）" if healed > 0 else ""
        self._add_log(
            f"【猩红注入】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）对 {target.seat}号【{target.name}】打上猩红标记，立刻吸取 1 血{heal_note}（接下来第 1/3/5/7 回合初持续吸取）！"
        )
        self._add_feed(
            kind="skill_vampire",
            icon="vampire",
            badge="猩红注入 -1/+1♥",
            actor=actor,
            target=target,
            detail="持续8回合",
            accent="red",
        )
        self._emit_event(
            "skill_vampire",
            {"source_seat": actor.seat, "target_seat": target.seat, "healed": healed},
        )
        self._apply_damage(target.seat, 1, source_seat=actor.seat, allow_self_save=True, damage_kind="vampire_cast")
        self._process_queue()

    def _action_skill_ghost(self, actor: PlayerState) -> None:
        if not self._has_skill(actor, "ghost"):
            raise GameError("只有【幽灵】可以发动遁入虚空。")
        self._can_use_active_skill(actor, allow_while_sealed=True)
        is_echo = self._is_copying_echo(actor, "ghost")
        if not is_echo and actor.ghost_void_turns > 0:
            raise GameError("当前正处于【遁入虚空】生效期间，结束后才会开始冷却。")
        if not is_echo and actor.ghost_skill_used:
            raise GameError("幽灵的【遁入虚空】整局限使用一次。")
        if not is_echo and actor.ghost_cooldown > 0:
            raise GameError(f"幽灵的【遁入虚空】冷却中（还需等待 {actor.ghost_cooldown} 个自己回合开始）。")

        self._mark_turn_acted(actor)
        if is_echo:
            self._complete_echo_copy_use(actor)
        self._reveal_skill_user(actor)

        # Cleanse card debuffs, vampire mark, and all skill locks
        actor.anti_heal_turns = 0
        actor.poison_stage = None
        actor.poison_ticks_remaining = 0
        actor.poison_revealed = False
        actor.chaos_active = False
        self._break_vampire_marks_for(actor, reason="遁入虚空净化", start_cd=True)
        self._unlock_locks_on_target(actor, reason_label="虚空", use_initiator_cd=True)

        actor.ghost_void_turns = 2
        self._add_log(
            f"【遁入虚空】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）解除全部负面状态与锁定，进入虚空 2 回合（全免疫且不可造成伤害）！"
        )
        self._add_feed(
            kind="skill_ghost",
            icon="ghost",
            badge="遁入虚空 2回合",
            actor=actor,
            target_text="全解控·不可选中",
            accent="blue",
        )
        self._emit_event("skill_ghost", {"seat": actor.seat, "turns": 2})

    def _action_skill_succubus(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if not self._has_skill(actor, "succubus"):
            raise GameError("只有【魅魔】可以发动魅惑。")
        self._can_use_active_skill(actor)
        is_echo = self._is_copying_echo(actor, "succubus")
        if not is_echo and actor.succubus_skill_used:
            raise GameError("魅魔的【魅惑】整局限使用一次。")
        if not is_echo and actor.succubus_cooldown > 0:
            raise GameError(f"魅魔的【魅惑】冷却中（还需等待 {actor.succubus_cooldown} 个自己回合开始）。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能魅惑自己。")
        target = self._player_by_seat(target_seat)
        self._assert_can_target_by_skill(actor, target, respect_emperor_ward=True)
        if not ((target.status == "alive" and target.hp == 1) or target.status == "dying"):
            raise GameError("【魅惑】只能选择仅剩 1 滴血或处于濒死状态的玩家。")
        if target.role == "mom" and target.revealed:
            raise GameError("已公开身份的【妈妈】无法被【魅惑】选中。")

        self._mark_turn_acted(actor)
        self._consume_echo_or_role_skill(
            actor, "succubus", "succubus_skill_used", "succubus_cooldown", self.settings.succubus_cooldown_turns
        )
        self._reveal_skill_user(actor)

        if target.role == "mom":
            drawn = self._draw_cards(actor, 2)
            self._add_log(
                f"【魅惑破隐】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）对 {target.seat}号【{target.name}】发动【魅惑】，触发其身份暴露——竟然是【妈妈】！同时摸 {len(drawn)} 张牌！"
            )
            self._add_feed(
                kind="skill_succubus",
                icon="succubus",
                badge=f"魅惑·暴露妈妈 +{len(drawn)}牌",
                actor=actor,
                target=target,
                detail="真实身份:妈妈",
                accent="pink",
            )
            self._emit_event("skill_succubus", {"source_seat": actor.seat, "target_seat": target.seat, "mom_exposed": True, "drawn": len(drawn)})
            self._reveal_player(target, by_succubus=actor.seat)
            self._check_win_conditions()
            return

        was_dying = target.status == "dying"
        if was_dying:
            self._revive_target(target, is_peach_card=False, fixed_hp=1)
        target.bounty_rogue = False
        target.bounty_rogue_triggered = True
        new_faction = actor.faction if is_echo else "killer"
        if new_faction not in ("killer", "echo"):
            new_faction = "echo" if is_echo else "killer"
        if target.role == "bounty":
            target.bounty_joined_faction = new_faction
        target.faction = new_faction
        target.charmed_to_killer = (new_faction == "killer")
        target.charmed_to_echo = (new_faction == "echo")
        faction_label = FACTION_NAMES.get(new_faction, new_faction)
        # Deliberately keep target.role unrevealed and report identically regardless of original faction!
        self._add_log(
            f"【魅惑归降】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）魅惑了 {target.seat}号【{target.name}】"
            + ("（从濒死状态救起），" if was_dying else "，")
            + f"使其公开归属{faction_label}并保留原有技能（原身份保密）！"
        )
        self._add_feed(
            kind="skill_succubus",
            icon="succubus",
            badge=f"魅惑·归入{faction_label}",
            actor=actor,
            target=target,
            detail=f"已救起·{faction_label}" if was_dying else faction_label,
            accent="pink" if new_faction == "killer" else "purple",
        )
        self._emit_event(
            "skill_succubus",
            {
                "source_seat": actor.seat,
                "target_seat": target.seat,
                "mom_exposed": False,
                "revived": was_dying,
                "joined_faction": new_faction,
            },
        )
        self._check_same_faction_unlocks(target)
        self._check_locks_by_charmed_actor(target)
        self._check_win_conditions()

    def _action_skill_alchemist(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if not self._has_skill(actor, "alchemist"):
            raise GameError("只有【炼金术师】可以发动炼金术。")
        self._can_use_active_skill(actor)
        is_echo = self._is_copying_echo(actor, "alchemist")
        if not is_echo:
            if actor.alchemist_charges <= 0:
                raise GameError("【炼金术】当前没有可用充能次数。")
            if actor.alchemist_last_used_seq == self._turn_sequence:
                raise GameError("每回合最多只能发动 1 次【炼金术】。")

        card_ids = action.get("card_ids") or []
        if not isinstance(card_ids, list) or not (1 <= len(card_ids) <= 3) or len(set(card_ids)) != len(card_ids):
            raise GameError("请选择 1 到 3 张不同的手牌进行炼金转化。")
        if len(actor.hand) < len(card_ids):
            raise GameError("手牌数量不足。")

        removed_cards = [self._pop_card(actor, str(cid)) for cid in card_ids]
        for c in removed_cards:
            self._discard_card(c)

        new_cards: List[Dict[str, str]] = []
        for orig in removed_cards:
            weighted_pool = [
                ctype
                for ctype in CARD_TYPES
                if ctype != orig["type"] and self.settings.deck_weights.get(ctype, 0) > 0
            ]
            if not weighted_pool:
                weighted_pool = [ctype for ctype in CARD_TYPES if ctype != orig["type"]]
            chosen_type = self.rng.choice(weighted_pool)
            new_card = {"id": uuid.uuid4().hex[:10], "type": chosen_type}
            actor.hand.append(new_card)
            new_cards.append(new_card)

        self._mark_turn_acted(actor)
        self._reveal_skill_user(actor)
        if is_echo:
            self._complete_echo_copy_use(actor)
        else:
            actor.alchemist_charges -= 1
            actor.alchemist_last_used_seq = self._turn_sequence
            if (
                self.settings.alchemist_cooldown_turns > 0
                and actor.alchemist_charges < 2
                and actor.alchemist_recharge_turns == 0
            ):
                actor.alchemist_recharge_turns = self.settings.alchemist_cooldown_turns + 1

        self._add_log(
            f"【炼金术】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）将 {len(removed_cards)} 张手牌炼化为 {len(new_cards)} 张不同类型的随机新牌！"
        )
        self._add_feed(
            kind="skill_alchemist",
            icon="alchemist",
            badge=f"炼金 ×{len(removed_cards)}",
            actor=actor,
            target_text="转化为新牌",
            accent="gold",
        )
        self._emit_event("skill_alchemist", {"seat": actor.seat, "count": len(removed_cards)})

    def _action_skill_bishop(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if not self._has_skill(actor, "bishop"):
            raise GameError("只有【主教】可以发动赐福。")
        self._can_use_active_skill(actor)
        is_echo = self._is_copying_echo(actor, "bishop")
        if not is_echo and actor.bishop_effect_target_seat is not None:
            raise GameError("当前【赐福】效果尚未结束，结束后才会开始冷却。")
        if not is_echo and actor.bishop_skill_used:
            raise GameError("主教的【赐福】整局限使用一次。")
        if not is_echo and actor.bishop_cooldown > 0:
            raise GameError(f"主教的【赐福】冷却中（还需等待 {actor.bishop_cooldown} 个自己回合开始）。")

        raw_target = action.get("target_seat")
        target_seat = actor.seat if raw_target is None else int(raw_target)
        target = self._player_by_seat(target_seat)
        self._assert_can_target_by_skill(actor, target)
        if target.status != "alive":
            raise GameError("只能对存活玩家发动【赐福】。")

        self._mark_turn_acted(actor)
        if target.bishop_blessing_source_seat is not None:
            self._finish_bishop_effect_for(target, reason="被新赐福替换")
        if is_echo:
            self._complete_echo_copy_use(actor)
        else:
            actor.bishop_effect_target_seat = target.seat
            target.bishop_blessing_source_seat = actor.seat
        self._reveal_skill_user(actor)

        immediate_first = (target.seat == self.current_seat)
        target.bishop_blessing_turns = 2 if immediate_first else 3

        self._add_log(
            f"【圣光赐福】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）为 {target.seat}号【{target.name}】降下 3 回合神圣赐福！"
        )
        self._add_feed(
            kind="skill_bishop",
            icon="bishop",
            badge="圣光赐福 3回合",
            actor=actor,
            target=target,
            detail="每回合随机增益",
            accent="green",
        )
        self._emit_event("skill_bishop", {"source_seat": actor.seat, "target_seat": target.seat})
        if immediate_first:
            self._trigger_bishop_blessing(target)

    def _action_skill_emperor(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if not self._has_skill(actor, "emperor"):
            raise GameError("只有【皇帝】可以发动御驾亲征。")
        self._can_use_active_skill(actor)
        is_echo = self._is_copying_echo(actor, "emperor")
        if not is_echo and actor.emperor_ward_turns > 0:
            raise GameError("当前【御驾亲征】效果尚未结束，结束后才会开始冷却。")
        if not is_echo and actor.emperor_skill_used:
            raise GameError("皇帝的【御驾亲征】整局限使用一次。")
        if not is_echo and actor.emperor_cooldown > 0:
            raise GameError(f"皇帝的【御驾亲征】冷却中（还需等待 {actor.emperor_cooldown} 个自己回合开始）。")

        self._mark_turn_acted(actor)
        if is_echo:
            self._complete_echo_copy_use(actor)
        self._reveal_skill_user(actor)

        # Cleanse existing poison, anti-heal, and chaos on activation
        actor.anti_heal_turns = 0
        actor.chaos_active = False
        actor.poison_stage = None
        actor.poison_ticks_remaining = 0
        actor.poison_revealed = False

        actor.emperor_ward_target_seat = None
        actor.emperor_ward_turns = 2

        self._add_log(
            f"【御驾亲征】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）清除自身中毒/禁疗/混沌！2回合内免疫全部非伤害类效果，但可正常受到伤害！"
        )
        self._add_feed(
            kind="skill_emperor",
            icon="emperor",
            badge="御驾亲征 2回合",
            actor=actor,
            target_text="清控·免疫非伤效果",
            accent="gold",
        )
        self._emit_event("skill_emperor", {"source_seat": actor.seat, "seat": actor.seat, "turns": 2})

    def _action_skill_thief(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if not self._has_skill(actor, "thief"):
            raise GameError("只有【窃贼】可以发动盗窃。")
        self._can_use_active_skill(actor)
        is_echo = self._is_copying_echo(actor, "thief")
        if not is_echo and actor.thief_skill_used:
            raise GameError("窃贼的【盗窃】整局限使用一次。")
        if not is_echo and actor.thief_cooldown > 0:
            raise GameError(f"窃贼的【盗窃】冷却中（还需等待 {actor.thief_cooldown} 个自己回合开始）。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能盗窃自己。")
        target = self._player_by_seat(target_seat)
        self._assert_can_target_by_skill(actor, target, respect_emperor_ward=True)
        if not target.hand:
            raise GameError("目标玩家当前没有手牌，无法对其发动【盗窃】。")

        stolen = list(target.hand)
        target.hand.clear()
        actor.hand.extend(stolen)

        self._mark_turn_acted(actor)
        self._consume_echo_or_role_skill(
            actor, "thief", "thief_skill_used", "thief_cooldown", self.settings.thief_cooldown_turns
        )
        self._reveal_skill_user(actor)

        self._add_log(
            f"【妙手盗窃】{actor.seat}号【{actor.name}】（{ROLES[actor.role]['name']}）身份公开，夺走了 {target.seat}号【{target.name}】全部 {len(stolen)} 张手牌！"
        )
        self._add_feed(
            kind="skill_thief",
            icon="thief",
            badge=f"盗窃 ×{len(stolen)}牌",
            actor=actor,
            target=target,
            detail="拿走全部手牌",
            accent="purple",
        )
        self._emit_event(
            "skill_thief",
            {"source_seat": actor.seat, "target_seat": target.seat, "count": len(stolen)},
        )
        self._maybe_finish_discard_phase()

    # ------------------------------------------------------------------
    # Projected state for client rendering
    # ------------------------------------------------------------------

    def _project_prompt(self, viewer_seat: Optional[int], include_secrets: bool = False) -> Optional[Dict[str, Any]]:
        if not self.active_prompt:
            return None
        prompt_view = dict(self.active_prompt)
        prompt_view.pop("aoe_ctx", None)
        if prompt_view["type"] == "duel":
            submitted_seats = list(prompt_view["choices"].keys())
            own_choice = prompt_view["choices"].get(viewer_seat) if viewer_seat is not None else None
            prompt_view["submitted_seats"] = submitted_seats
            prompt_view["own_choice"] = own_choice
            prompt_view.pop("choices", None)
        elif prompt_view["type"] == "pick_target_card":
            raw_hand = prompt_view.get("target_hand", [])
            prompt_view["target_hand_count"] = len(raw_hand)
            if not include_secrets and viewer_seat != prompt_view.get("actor_seat"):
                prompt_view["target_hand"] = []
        return prompt_view

    def _project_player(
        self,
        p: PlayerState,
        is_self: bool,
        can_see_role: bool,
        include_hand: bool,
        god_view: bool,
        viewer_known_role: Optional[str] = None,
    ) -> Dict[str, Any]:
        # Note: if viewer peeked trickster, show disguised role unless revealed/god_view
        if god_view or is_self or p.revealed:
            role_id = p.role
            if p.charmed_to_killer:
                faction_id = "killer"
            elif p.charmed_to_echo:
                faction_id = "echo"
            elif p.role == "bounty" and not (is_self or god_view or p.bounty_rogue):
                faction_id = "third"
            else:
                faction_id = p.faction
            faction_name = FACTION_NAMES.get(faction_id, faction_id)
        elif viewer_known_role:
            role_id = viewer_known_role
            if p.charmed_to_killer:
                faction_id = "killer"
            elif p.charmed_to_echo:
                faction_id = "echo"
            else:
                faction_id = ROLES[role_id]["faction"]
            faction_name = FACTION_NAMES.get(faction_id, faction_id)
        elif p.charmed_to_killer or p.charmed_to_echo:
            role_id = None
            faction_id = "killer" if p.charmed_to_killer else "echo"
            faction_name = FACTION_NAMES.get(faction_id, faction_id)
        elif can_see_role:
            role_id = p.role
            faction_id = p.faction
            faction_name = FACTION_NAMES.get(faction_id, faction_id)
        else:
            role_id = None
            faction_id = None
            faction_name = None

        locking_cowboy = next(
            (cp for cp in self.players if self._has_skill(cp, "cowboy") and cp.cowboy_target_seat == p.seat and cp.status == "alive"),
            None,
        )
        dueling_knight = self._active_dueling_knight_for(p)
        marking_vampire = next(
            (vp for vp in self.players if vp.vampire_mark_target_seat == p.seat and vp.status == "alive"),
            None,
        )
        can_see_self_skill_state = is_self or p.revealed or god_view
        echo_copied = p.echo_copied_role if (is_self or god_view) else None

        return {
            "player_id": p.player_id,
            "name": p.name,
            "is_bot": p.is_bot,
            "seat": p.seat,
            "hp": p.hp,
            "max_hp": p.max_hp,
            "status": p.status,
            "hand_count": len(p.hand),
            "hand": list(p.hand) if include_hand else [],
            "revealed": p.revealed,
            "role": role_id,
            "role_name": ROLES[role_id]["name"] if role_id else None,
            "faction": faction_id,
            "faction_name": faction_name,
            "peeked_target": (
                p.peeked_target
                if (is_self or god_view or (self.phase != "peeking" and self.settings.show_peek_targets))
                else None
            ),
            "has_peeked": p.peeked_target is not None,
            "peeked_by": (
                list(p.peeked_by)
                if (self.phase != "peeking" and (is_self or god_view) and self.settings.notify_peeked)
                else []
            ),
            "killer_skill_used": p.killer_skill_used if (is_self or p.revealed or god_view) else False,
            "killer_cooldown": p.killer_cooldown if (is_self or p.revealed or god_view) else 0,
            "lord_reveals_used": p.lord_reveals_used if (is_self or p.revealed or god_view) else 0,
            "lord_skill_used": p.lord_skill_used if (is_self or p.revealed or god_view) else False,
            "lord_cooldown": p.lord_cooldown if (is_self or p.revealed or god_view) else 0,
            "mom_passive_used": p.mom_passive_used if (is_self or p.revealed or god_view) else False,
            "cowboy_recover_turns": p.cowboy_recover_turns if (is_self or p.revealed or god_view) else 0,
            "knight_recover_turns": p.knight_recover_turns if (is_self or p.revealed or god_view) else 0,
            "lord_recover_turns": p.lord_recover_turns if (is_self or p.revealed or god_view) else 0,
            "cowboy_skill_used": p.cowboy_skill_used if (is_self or p.revealed or god_view) else False,
            "cowboy_cooldown": p.cowboy_cooldown if (is_self or p.revealed or god_view) else 0,
            "cowboy_target_seat": p.cowboy_target_seat if (is_self or p.revealed or god_view) else None,
            "cowboy_charge": p.cowboy_charge if (is_self or p.revealed or god_view) else 0,
            "knight_skill_used": p.knight_skill_used if (is_self or p.revealed or god_view) else False,
            "knight_cooldown": p.knight_cooldown if (is_self or p.revealed or god_view) else 0,
            "knight_duel_target_seat": p.knight_duel_target_seat,
            "reaper_skill_used": p.reaper_skill_used if (is_self or p.revealed or god_view) else False,
            "reaper_cooldown": p.reaper_cooldown if (is_self or p.revealed or god_view) else 0,
            "doctor_skill_used": p.doctor_skill_used if (is_self or p.revealed or god_view) else False,
            "doctor_cooldown": p.doctor_cooldown if (is_self or p.revealed or god_view) else 0,
            "detective_skill_used": p.detective_skill_used if (is_self or p.revealed or god_view) else False,
            "detective_cooldown": p.detective_cooldown if (is_self or p.revealed or god_view) else 0,
            "guard_skill_used": p.guard_skill_used if (is_self or p.revealed or god_view) else False,
            "guard_cooldown": p.guard_cooldown if (is_self or p.revealed or god_view) else 0,
            "demon_skill_used": p.demon_skill_used if (is_self or p.revealed or god_view) else False,
            "demon_cooldown": p.demon_cooldown if (is_self or p.revealed or god_view) else 0,
            "loyalist_skill_used": p.loyalist_skill_used if (is_self or p.revealed or god_view) else False,
            "assassin_skill_used": p.assassin_skill_used if (is_self or p.revealed or god_view) else False,
            "assassin_cooldown": p.assassin_cooldown if (is_self or p.revealed or god_view) else 0,
            "loyalist_cooldown": p.loyalist_cooldown if (is_self or p.revealed or god_view) else 0,
            "loyalist_uses": p.loyalist_uses if (is_self or p.revealed or god_view) else 0,
            "cactus_skill_used": p.cactus_skill_used if (is_self or p.revealed or god_view) else False,
            "cactus_cooldown": p.cactus_cooldown if (is_self or p.revealed or god_view) else 0,
            "madman_skill_used": p.madman_skill_used if (is_self or p.revealed or god_view) else False,
            "madman_cooldown": p.madman_cooldown if (is_self or p.revealed or god_view) else 0,
            "bounty_joined_faction": p.bounty_joined_faction if (is_self or god_view) else None,
            "bounty_rogue": p.bounty_rogue,
            "sealed_active": p.sealed_active,
            "sealed_pending": p.sealed_pending,
            "undead_immortal": p.undead_immortal_revealed,
            "anti_heal_turns": p.anti_heal_turns,
            "miracle_heal_buff": p.miracle_heal_buff,
            "poison_visible": bool(p.poison_revealed or (god_view and p.poison_stage is not None)),
            "chaos_visible": bool(god_view and p.chaos_active),
            "wine_buff": p.wine_buff if (is_self or god_view) else p.wine_buff,
            "wine_used_this_turn": p.wine_used_this_turn if is_self else False,
            "locked_by_cowboy_seat": locking_cowboy.seat if locking_cowboy else None,
            "locked_by_cowboy_charge": locking_cowboy.cowboy_charge if locking_cowboy else 0,
            "dueling_knight_seat": dueling_knight.seat if dueling_knight else None,
            "dying_rounds_left": (
                0 if (self._has_skill(p, "undead") and p.undead_immortal_revealed) else (p.dying_rounds_left if p.status == "dying" else 0)
            ),
            "echo_copied_role": echo_copied,
            "echo_copied_role_name": ROLES[echo_copied]["name"] if echo_copied else None,
            "echo_copied_skill_name": ROLES[echo_copied]["skill_name"] if echo_copied else None,
            "echo_skill_used": p.echo_skill_used if can_see_self_skill_state else False,
            "echo_cooldown": p.echo_cooldown if can_see_self_skill_state else 0,
            "vampire_skill_used": p.vampire_skill_used if can_see_self_skill_state else False,
            "vampire_cooldown": p.vampire_cooldown if can_see_self_skill_state else 0,
            "vampire_mark_target_seat": p.vampire_mark_target_seat,
            "vampire_mark_turns": p.vampire_mark_turns,
            "vampire_marked_by_seat": marking_vampire.seat if marking_vampire else None,
            "ghost_skill_used": p.ghost_skill_used if can_see_self_skill_state else False,
            "ghost_cooldown": p.ghost_cooldown if can_see_self_skill_state else 0,
            "ghost_void_turns": p.ghost_void_turns,
            "succubus_skill_used": p.succubus_skill_used if can_see_self_skill_state else False,
            "succubus_cooldown": p.succubus_cooldown if can_see_self_skill_state else 0,
            "charmed_to_killer": p.charmed_to_killer,
            "charmed_to_echo": p.charmed_to_echo,
            "alchemist_charges": p.alchemist_charges if can_see_self_skill_state else 0,
            "alchemist_recharge_turns": p.alchemist_recharge_turns if can_see_self_skill_state else 0,
            "alchemist_used_this_turn": (p.alchemist_last_used_seq == self._turn_sequence) if is_self else False,
            "bishop_skill_used": p.bishop_skill_used if can_see_self_skill_state else False,
            "bishop_cooldown": p.bishop_cooldown if can_see_self_skill_state else 0,
            "bishop_blessing_turns": p.bishop_blessing_turns,
            "bishop_damage_boost": p.bishop_damage_boost if can_see_self_skill_state else 0,
            "bishop_effect_active": bool(p.bishop_effect_target_seat is not None) if can_see_self_skill_state else False,
            "bishop_effect_turns": (
                self._seat_to_player[p.bishop_effect_target_seat].bishop_blessing_turns
                if (can_see_self_skill_state and p.bishop_effect_target_seat in self._seat_to_player)
                else 0
            ),
            "emperor_skill_used": p.emperor_skill_used if can_see_self_skill_state else False,
            "emperor_cooldown": p.emperor_cooldown if can_see_self_skill_state else 0,
            "emperor_ward_target_seat": None,
            "emperor_ward_turns": p.emperor_ward_turns,
            "emperor_effect_active": bool(p.emperor_ward_turns > 0),
            "blocked_by_emperor_seat": None,
            "thief_skill_used": p.thief_skill_used if can_see_self_skill_state else False,
            "thief_cooldown": p.thief_cooldown if can_see_self_skill_state else 0,
        }

    def get_state_for(self, viewer_player_id: str) -> Dict[str, Any]:
        viewer = self._player_by_id(viewer_player_id)
        god_view = self.phase == "game_over"

        players_view: List[Dict[str, Any]] = []
        for p in self.players:
            is_self = p.player_id == viewer_player_id
            known_role = viewer.known_roles.get(p.seat)
            can_see = god_view or is_self or p.revealed or (known_role is not None)
            players_view.append(
                self._project_player(
                    p=p,
                    is_self=is_self,
                    can_see_role=can_see,
                    include_hand=is_self,
                    god_view=god_view,
                    viewer_known_role=known_role,
                )
            )

        prompt_view = self._project_prompt(viewer.seat, include_secrets=god_view)

        projected_events: List[Dict[str, Any]] = []
        for evt in self.events[-20:]:
            if evt.get("type") == "bounty_contract" and evt.get("seat") != viewer.seat:
                continue
            if evt.get("type") == "skill_echo_secret" and not god_view and evt.get("seat") != viewer.seat:
                continue
            if evt.get("type") == "card_drawn" and evt.get("seat") != viewer.seat:
                redacted = dict(evt)
                redacted["card_type"] = None
                redacted["card_id"] = None
                projected_events.append(redacted)
            elif evt.get("type") == "player_dead" and not god_view and evt.get("seat") != viewer.seat:
                d_seat = evt.get("seat")
                d_player = self._seat_to_player.get(d_seat) if isinstance(d_seat, int) else None
                if d_player and not d_player.revealed and d_seat not in viewer.known_roles:
                    redacted = dict(evt)
                    redacted["role"] = None
                    projected_events.append(redacted)
                else:
                    projected_events.append(dict(evt))
            else:
                projected_events.append(dict(evt))

        return {
            "phase": self.phase,
            "sub_phase": self.sub_phase,
            "discard_return_sub_phase": self.discard_return_sub_phase,
            "my_seat": viewer.seat,
            "player_count": self.num_players,
            "is_spectator": False,
            "follow_seat": None,
            "god_view": god_view,
            "current_seat": self.current_seat,
            "turn_number": self.turn_number,
            "attacks_used_this_turn": self.attacks_used_this_turn,
            "draws_remaining": self.draws_remaining,
            "draws_taken_this_turn": self.draws_taken_this_turn,
            "draw_pile_count": len(self.draw_pile),
            "discard_pile_count": len(self.discard_pile),
            "top_discard": self.discard_pile[-1] if self.discard_pile else None,
            "settings": self.settings.to_dict(),
            "available_roles": list(self.settings.enabled_roles),
            "players": players_view,
            "active_prompt": prompt_view,
            "winner": self.winner,
            "winner_name": FACTION_NAMES.get(self.winner, self.winner) if self.winner else None,
            "win_reason": self.win_reason,
            "feed": list(self.feed),
            "draw_feed": list(self.draw_feed),
            "logs": list(self.logs[-30:]),
            "events": projected_events,
        }

    def get_state_for_spectator(
        self, follow_seat: Optional[int] = None, god_view: bool = True
    ) -> Dict[str, Any]:
        """Project match state for a spectator or PC Spectator Host."""
        effective_god_view = bool(god_view or self.phase == "game_over")
        valid_seats = {p.seat for p in self.players}
        normalized_follow = follow_seat if follow_seat in valid_seats else None
        anchor_seat = normalized_follow if normalized_follow is not None else 1

        players_view: List[Dict[str, Any]] = []
        for p in self.players:
            is_followed = normalized_follow is not None and p.seat == normalized_follow
            can_see_role = effective_god_view or p.revealed
            players_view.append(
                self._project_player(
                    p=p,
                    is_self=False,
                    can_see_role=can_see_role,
                    include_hand=(effective_god_view and is_followed),
                    god_view=effective_god_view,
                )
            )

        prompt_view = self._project_prompt(None, include_secrets=effective_god_view)

        projected_events: List[Dict[str, Any]] = []
        for evt in self.events[-20:]:
            if evt.get("type") == "bounty_contract":
                continue
            if evt.get("type") == "skill_echo_secret" and not effective_god_view:
                continue
            if evt.get("type") == "card_drawn" and not effective_god_view:
                redacted = dict(evt)
                redacted["card_type"] = None
                redacted["card_id"] = None
                projected_events.append(redacted)
            elif evt.get("type") == "player_dead" and not effective_god_view:
                d_seat = evt.get("seat")
                d_player = self._seat_to_player.get(d_seat) if isinstance(d_seat, int) else None
                if d_player and not d_player.revealed:
                    redacted = dict(evt)
                    redacted["role"] = None
                    projected_events.append(redacted)
                else:
                    projected_events.append(dict(evt))
            else:
                projected_events.append(dict(evt))

        return {
            "phase": self.phase,
            "sub_phase": self.sub_phase,
            "discard_return_sub_phase": self.discard_return_sub_phase,
            "my_seat": anchor_seat,
            "player_count": self.num_players,
            "is_spectator": True,
            "follow_seat": normalized_follow,
            "god_view": effective_god_view,
            "current_seat": self.current_seat,
            "turn_number": self.turn_number,
            "attacks_used_this_turn": self.attacks_used_this_turn,
            "draws_remaining": self.draws_remaining,
            "draws_taken_this_turn": self.draws_taken_this_turn,
            "draw_pile_count": len(self.draw_pile),
            "discard_pile_count": len(self.discard_pile),
            "top_discard": self.discard_pile[-1] if self.discard_pile else None,
            "settings": self.settings.to_dict(),
            "available_roles": list(self.settings.enabled_roles),
            "players": players_view,
            "active_prompt": prompt_view,
            "winner": self.winner,
            "winner_name": FACTION_NAMES.get(self.winner, self.winner) if self.winner else None,
            "win_reason": self.win_reason,
            "feed": list(self.feed),
            "draw_feed": list(self.draw_feed),
            "logs": list(self.logs[-30:]),
            "events": projected_events,
        }

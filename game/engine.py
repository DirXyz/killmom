"""Authoritative 6-player card & social-deduction game engine."""

from __future__ import annotations

import random
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .constants import (
    CARDS,
    CARD_TYPES,
    FACTION_NAMES,
    ROLE_ORDER,
    ROLES,
    RPS_CHOICES,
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
    status: str = "alive"  # "alive" | "dying" | "dead"
    hand: List[Dict[str, str]] = field(default_factory=list)
    revealed: bool = False
    known_roles: Dict[int, str] = field(default_factory=dict)
    peeked_target: Optional[int] = None
    peeked_by: List[int] = field(default_factory=list)
    killer_skill_used: bool = False
    lord_reveals_used: int = 0
    dying_trigger_seat: Optional[int] = None
    dying_rounds_left: int = 0


class GameError(ValueError):
    """Raised when an invalid player action is attempted."""


class GameEngine:
    def __init__(
        self,
        player_specs: List[Dict[str, Any]],
        settings: Optional[RoomSettings] = None,
        rng: Optional[random.Random] = None,
    ) -> None:
        if len(player_specs) != 6:
            raise GameError("游戏固定需要6名玩家。")

        self.settings = settings or RoomSettings()
        self.rng = rng or random.Random()

        shuffled_specs = list(player_specs)
        self.rng.shuffle(shuffled_specs)
        shuffled_roles = list(ROLE_ORDER)
        self.rng.shuffle(shuffled_roles)

        self.players: List[PlayerState] = []
        self._id_to_player: Dict[str, PlayerState] = {}
        self._seat_to_player: Dict[int, PlayerState] = {}

        for idx, spec in enumerate(shuffled_specs):
            seat = idx + 1
            role = shuffled_roles[idx]
            faction = ROLES[role]["faction"]
            p = PlayerState(
                player_id=str(spec["player_id"]),
                name=str(spec["name"]),
                is_bot=bool(spec.get("is_bot", False)),
                seat=seat,
                role=role,
                faction=faction,
                hp=self.settings.initial_hp,
                known_roles={seat: role},
            )
            self.players.append(p)
            self._id_to_player[p.player_id] = p
            self._seat_to_player[seat] = p

        self.phase: str = "peeking"  # "peeking" | "playing" | "game_over"
        self.sub_phase: str = "peeking"  # "peeking" | "draw" | "action" | "discard"
        self.current_seat: int = 1
        self.turn_number: int = 0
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

    def _player_by_role(self, role: str) -> PlayerState:
        for p in self.players:
            if p.role == role:
                return p
        raise RuntimeError(f"Role {role} missing")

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

    def _draw_cards(self, player: PlayerState, count: int) -> List[Dict[str, str]]:
        drawn: List[Dict[str, str]] = []
        for _ in range(count):
            if not self.draw_pile:
                if not self.discard_pile:
                    break
                self.draw_pile = list(self.discard_pile)
                self.discard_pile = []
                self.rng.shuffle(self.draw_pile)
                self._add_log("牌堆已空，弃牌堆已自动洗牌重置。")
                self._emit_event("deck_reshuffled", {})
            card = self.draw_pile.pop()
            player.hand.append(card)
            drawn.append(card)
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
        for _ in range(6):
            cur = (cur % 6) + 1
            seats.append(cur)
            if cur == end_incl:
                break
        return seats

    def _nearest_alive_neighbors(self, center_seat: int) -> List[int]:
        cw_target: Optional[int] = None
        ccw_target: Optional[int] = None
        for step in range(1, 6):
            seat = ((center_seat - 1 + step) % 6) + 1
            if self._player_by_seat(seat).status == "alive":
                cw_target = seat
                break
        for step in range(1, 6):
            seat = ((center_seat - 1 - step) % 6) + 1
            if self._player_by_seat(seat).status == "alive":
                ccw_target = seat
                break
        targets: List[int] = []
        if cw_target is not None:
            targets.append(cw_target)
        if ccw_target is not None and ccw_target not in targets:
            targets.append(ccw_target)
        return targets

    def _can_use_active_skill(self, actor: PlayerState) -> None:
        if self.phase != "playing":
            raise GameError("当前不在对局阶段。")
        if self.active_prompt is not None:
            raise GameError("当前有待处理的响应，请先等待结算。")
        if actor.status != "alive":
            raise GameError("只有存活玩家才能主动发动技能。")
        if not self.settings.skills_anytime:
            if self.current_seat != actor.seat or self.sub_phase != "action":
                raise GameError("当前设置仅允许在自己出牌阶段发动技能。")

    # ------------------------------------------------------------------
    # Win conditions & dying / damage resolution
    # ------------------------------------------------------------------

    def _check_win_conditions(self) -> bool:
        if self.phase == "game_over":
            return True

        mom = self._player_by_role("mom")
        killer = self._player_by_role("killer")
        lord = self._player_by_role("lord")
        demon = self._player_by_role("demon")

        alive_others = [p for p in self.players if p.seat != demon.seat and p.status == "alive"]

        # Priority 1: Demon wins if Demon is alive and everyone else is not alive
        if demon.status == "alive" and len(alive_others) == 0:
            self._finish_game("demon", "场上除恶魔之子外已无存活玩家，恶魔之子独霸全场获胜！")
            return True

        # Priority 2: Killer faction wins if Mom is dead and at least one of Killer/Lord is alive
        killer_faction_alive = killer.status == "alive" or lord.status == "alive"
        if mom.status == "dead" and killer_faction_alive:
            self._finish_game("killer", "妈妈已死亡，且杀手阵营仍有成员存活，杀手阵营获胜！")
            return True

        # Priority 3: Mom faction wins if all non-Mom factions are eliminated
        non_mom = [killer, lord, demon]
        if all(p.status == "dead" for p in non_mom):
            self._finish_game("mom", "杀手阵营与恶魔之子已全部死亡，妈妈阵营获胜！")
            return True
        if self.settings.dying_rounds == 0 and all(p.status != "alive" for p in non_mom):
            self._finish_game("mom", "杀手阵营与恶魔之子已全部失去行动能力，妈妈阵营获胜！")
            return True

        # Priority 4: All surviving players share one faction and mutually know each other's roles
        alive_players = [p for p in self.players if p.status == "alive"]
        if alive_players:
            factions = {p.faction for p in alive_players}
            if len(factions) == 1:
                sole_faction = next(iter(factions))
                if all(self._knows_role(u, v) for u in alive_players for v in alive_players):
                    self._finish_game(
                        sole_faction,
                        f"场上存活玩家均为{FACTION_NAMES[sole_faction]}且彼此已知身份，忽略其他阵营濒死状态直接获胜！",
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
        self._add_log(f"【游戏结束】{FACTION_NAMES[winner]}获胜！{reason}")
        self._add_feed(
            kind="game_over",
            icon="system",
            badge=f"{FACTION_NAMES[winner]}获胜",
            target_text="对局结束",
            accent="gold",
        )
        self._emit_event("game_over", {"winner": winner, "reason": reason})

    def _mark_thoroughly_dead(self, target: PlayerState, badge: str, target_text: str) -> None:
        target.status = "dead"
        target.dying_trigger_seat = None
        target.dying_rounds_left = 0
        detail = ""
        if self.settings.reveal_on_death:
            if not target.revealed:
                target.revealed = True
                self._emit_event("role_revealed", {"seat": target.seat, "role": target.role, "on_death": True})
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
        if force_instant_dead:
            self._add_log(f"{target.seat}号【{target.name}】直接死亡出局！")
            self._mark_thoroughly_dead(target, badge="阵亡出局", target_text="彻底出局")
        else:
            target.status = "dying"
            target.dying_trigger_seat = self.current_seat
            target.dying_rounds_left = self.settings.dying_rounds
            rounds_text = "无限轮" if self.settings.dying_rounds == 0 else f"{self.settings.dying_rounds}轮"
            self._add_log(f"{target.seat}号【{target.name}】陷入濒死状态（持续{rounds_text}，等待【桃】救援）。")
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

        if target.role == "lord" and target.lord_reveals_used < self.settings.lord_reveal_max_uses:
            unrevealed = [p.seat for p in self.players if not p.revealed]
            if unrevealed:
                self.active_prompt = {
                    "type": "lord_reveal",
                    "actor_seat": target.seat,
                    "candidates": unrevealed,
                }
                self._add_log(f"{target.seat}号是【领主】，触发临终敕令，正在选择一名玩家公布身份！")
                self._emit_event("lord_triggered", {"seat": target.seat})

    def _apply_damage(
        self,
        target_seat: int,
        amount: int,
        source_seat: Optional[int],
        allow_self_save: bool = True,
        force_instant_dead: bool = False,
    ) -> None:
        target = self._player_by_seat(target_seat)
        if target.status != "alive" or self.phase != "playing":
            return

        target.hp -= amount
        self._emit_event(
            "damage",
            {
                "source_seat": source_seat,
                "target_seat": target_seat,
                "amount": amount,
                "hp_after": max(0, target.hp),
            },
        )
        self._add_log(f"{target.seat}号【{target.name}】受到 {amount} 点伤害（当前血量：{max(0, target.hp)}）。")

        if target.hp <= 0:
            has_peach = any(c["type"] == "peach" for c in target.hand)
            if allow_self_save and has_peach:
                self.active_prompt = {
                    "type": "self_save",
                    "target_seat": target.seat,
                    "source_seat": source_seat,
                    "force_instant_dead": force_instant_dead,
                }
                self._add_log(f"{target.seat}号【{target.name}】血量归零，可选择打出【桃】自救。")
            else:
                self._handle_zero_hp(target, force_instant_dead=force_instant_dead)

    def _process_queue(self) -> None:
        while self.phase == "playing" and self.active_prompt is None and self.effect_queue:
            eff = self.effect_queue.pop(0)
            etype = eff["type"]
            if etype == "damage":
                self._apply_damage(
                    target_seat=eff["target_seat"],
                    amount=eff["amount"],
                    source_seat=eff.get("source_seat"),
                    allow_self_save=eff.get("allow_self_save", True),
                    force_instant_dead=eff.get("force_instant_dead", False),
                )
            elif etype == "zero_hp":
                t = self._player_by_seat(eff["target_seat"])
                if t.status == "alive":
                    self._handle_zero_hp(t, force_instant_dead=eff.get("force_instant_dead", False))

        if self.phase == "playing" and self.active_prompt is None and not self.effect_queue:
            if self._check_win_conditions():
                return
            cur = self._player_by_seat(self.current_seat)
            if cur.status != "alive":
                self._advance_turn(self.current_seat)

    def _begin_turn(self, seat: int) -> None:
        if self.phase != "playing":
            return
        self.current_seat = seat
        self.turn_number += 1
        self.attacks_used_this_turn = 0
        self.draws_taken_this_turn = 0
        if self.settings.draw_per_turn > 0:
            self.sub_phase = "draw"
            self.draws_remaining = self.settings.draw_per_turn
        else:
            self.sub_phase = "action"
            self.draws_remaining = 0
        player = self._player_by_seat(seat)
        self._add_log(f"--- 第 {self.turn_number} 回合：{player.seat}号【{player.name}】回合开始 ---")
        self._emit_event(
            "turn_started",
            {"seat": seat, "turn": self.turn_number, "draws_remaining": self.draws_remaining},
        )

    def _advance_turn(self, prev_seat: int) -> None:
        if self.phase != "playing":
            return
        next_seat: Optional[int] = None
        for step in range(1, 7):
            candidate = ((prev_seat - 1 + step) % 6) + 1
            if self._player_by_seat(candidate).status == "alive":
                next_seat = candidate
                break

        if next_seat is None:
            self._check_win_conditions()
            return

        if self.settings.dying_rounds > 0:
            crossed_seats = set(self._seats_in_cw_arc(prev_seat, next_seat))
            for p in self.players:
                if p.status == "dying" and p.dying_trigger_seat in crossed_seats:
                    p.dying_rounds_left -= 1
                    if p.dying_rounds_left <= 0:
                        self._add_log(f"{p.seat}号【{p.name}】濒死救援轮数耗尽，彻底死亡出局！")
                        self._mark_thoroughly_dead(p, badge="濒死出局", target_text="救援超时阵亡")
                        if self._check_win_conditions():
                            return
                    else:
                        self._add_log(f"{p.seat}号【{p.name}】濒死剩余 {p.dying_rounds_left} 轮。")

        self._begin_turn(next_seat)

    # ------------------------------------------------------------------
    # Public action dispatcher
    # ------------------------------------------------------------------

    def perform_action(self, player_id: str, action: Dict[str, Any]) -> None:
        if self.phase == "game_over":
            raise GameError("游戏已结束。")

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
        elif atype == "end_turn":
            self._action_end_turn(actor)
        elif atype == "discard":
            self._action_discard(actor, action)
        elif atype == "respond_dodge":
            self._action_respond_dodge(actor, action)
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
        elif atype == "skill_killer":
            self._action_skill_killer(actor, action)
        elif atype == "skill_demon":
            self._action_skill_demon(actor, action)
        else:
            raise GameError(f"不支持的操作类型：{atype}")

    # ------------------------------------------------------------------
    # Action handlers
    # ------------------------------------------------------------------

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
        actor.known_roles[target_seat] = target.role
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

    def _action_draw_card(self, actor: PlayerState) -> None:
        if self.phase != "playing" or self.active_prompt is not None:
            raise GameError("当前无法抽牌。")
        if self.current_seat != actor.seat or self.sub_phase != "draw":
            raise GameError("当前不在你的抽牌阶段。")
        if actor.status != "alive":
            raise GameError("只有存活玩家才能抽牌。")
        if self.draws_remaining <= 0:
            raise GameError("本回合已达到最大抽牌数。")

        drawn = self._draw_cards(actor, 1)
        if not drawn:
            self.draws_remaining = 0
            self.sub_phase = "action"
            self._add_log("牌堆与弃牌堆均已空，进入出牌阶段。")
            return

        card = drawn[0]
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
            self.sub_phase = "action"

    def _action_finish_draw(self, actor: PlayerState) -> None:
        if self.phase != "playing" or self.active_prompt is not None:
            raise GameError("当前无法结束抽牌。")
        if self.current_seat != actor.seat or self.sub_phase != "draw":
            raise GameError("当前不在你的抽牌阶段。")
        if actor.status != "alive":
            raise GameError("只有存活玩家才能操作。")

        if self.draws_taken_this_turn == 0:
            self._add_log(f"{actor.seat}号【{actor.name}】选择不抽牌，直接进入出牌阶段。")
            self._add_draw_feed(
                actor=actor,
                kind="skip_draw",
                badge="不抽牌",
                detail="跳过摸牌",
                accent="gray",
            )
        self.draws_remaining = 0
        self.sub_phase = "action"

    def _require_own_action_phase(self, actor: PlayerState) -> None:
        if self.phase != "playing":
            raise GameError("当前不在对局阶段。")
        if self.active_prompt is not None:
            raise GameError("请先完成当前的响应。")
        if self.current_seat != actor.seat or self.sub_phase != "action":
            raise GameError("现在不是你的出牌阶段。")
        if actor.status != "alive":
            raise GameError("你当前无法出牌。")

    def _action_play_strike(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_own_action_phase(actor)
        if self.attacks_used_this_turn >= 1:
            raise GameError("每回合只能发动一次攻击（杀或斩）。")
        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己使用【杀】。")
        target = self._player_by_seat(target_seat)
        if target.status != "alive":
            raise GameError("目标不是存活状态。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "strike")
        self._discard_card(card)
        self.attacks_used_this_turn += 1

        self._add_log(f"{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】打出了【杀】！")
        self._add_feed(
            kind="play_strike",
            icon="strike",
            badge="杀",
            actor=actor,
            target=target,
            accent="red",
        )
        self._emit_event("card_strike", {"source_seat": actor.seat, "target_seat": target.seat})

        has_dodge = any(c["type"] == "dodge" for c in target.hand)
        if has_dodge:
            self.active_prompt = {
                "type": "dodge",
                "target_seat": target.seat,
                "source_seat": actor.seat,
                "kind": "strike",
            }
        else:
            self.effect_queue.append(
                {
                    "type": "damage",
                    "target_seat": target.seat,
                    "amount": 1,
                    "source_seat": actor.seat,
                    "allow_self_save": True,
                }
            )
            self._process_queue()

    def _action_play_slash(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_own_action_phase(actor)
        if self.attacks_used_this_turn >= 1:
            raise GameError("每回合只能发动一次攻击（杀或斩）。")
        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己使用【斩】。")
        target = self._player_by_seat(target_seat)
        if target.status != "alive":
            raise GameError("目标不是存活状态。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "slash")
        self._discard_card(card)
        self.attacks_used_this_turn += 1

        self._add_log(f"{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】打出【斩】（不可闪避）！")
        self._add_feed(
            kind="play_slash",
            icon="slash",
            badge="斩",
            actor=actor,
            target=target,
            accent="gold",
        )
        self._emit_event("card_slash", {"source_seat": actor.seat, "target_seat": target.seat})
        self.effect_queue.append(
            {
                "type": "damage",
                "target_seat": target.seat,
                "amount": 1,
                "source_seat": actor.seat,
                "allow_self_save": True,
            }
        )
        self._process_queue()

    def _action_play_peach_heal(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_own_action_phase(actor)
        raw_target = action.get("target_seat")
        target_seat = actor.seat if raw_target is None else int(raw_target)
        target = self._player_by_seat(target_seat)
        if target.status != "alive":
            raise GameError("只能对存活玩家使用【桃】回血（濒死玩家请使用复活）。")
        if target.hp >= self.settings.initial_hp:
            raise GameError("目标生命值已满（或已超过上限），无法用【桃】回血。")
        card = self._pop_card(actor, str(action.get("card_id", "")), "peach")
        self._discard_card(card)
        target.hp += 1
        if target.seat == actor.seat:
            self._add_log(f"{actor.seat}号【{actor.name}】使用【桃】回复 1 点生命（当前：{target.hp}）。")
            self._add_feed(
                kind="play_peach_heal",
                icon="peach",
                badge="桃 +1♥",
                actor=actor,
                target_text="回复自己",
                accent="pink",
            )
        else:
            self._add_log(f"{actor.seat}号【{actor.name}】使用【桃】为 {target.seat}号【{target.name}】回复 1 点生命（当前：{target.hp}）。")
            self._add_feed(
                kind="play_peach_heal",
                icon="peach",
                badge="桃 +1♥",
                actor=actor,
                target=target,
                accent="pink",
            )
        self._emit_event("card_peach", {"source_seat": actor.seat, "target_seat": target.seat, "mode": "heal"})

    def _action_play_peach_revive(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_own_action_phase(actor)
        target_seat = int(action.get("target_seat", 0))
        target = self._player_by_seat(target_seat)
        if target.status != "dying":
            raise GameError("只能对处于濒死状态的玩家使用【桃】复活。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "peach")
        self._discard_card(card)

        target.status = "alive"
        target.hp = min(self.settings.revive_hp, self.settings.initial_hp)
        target.dying_trigger_seat = None
        target.dying_rounds_left = 0

        self._add_log(f"{actor.seat}号【{actor.name}】使用【桃】复活了 {target.seat}号【{target.name}】（恢复至 {target.hp} 血）！")
        self._add_feed(
            kind="play_peach_revive",
            icon="peach",
            badge="桃·复活",
            actor=actor,
            target=target,
            detail=f"回{target.hp}血",
            accent="pink",
        )
        self._emit_event("card_peach", {"source_seat": actor.seat, "target_seat": target.seat, "mode": "revive"})

    def _action_end_turn(self, actor: PlayerState) -> None:
        self._require_own_action_phase(actor)
        excess = len(actor.hand) - self.settings.max_hand_size
        if excess > 0:
            self.sub_phase = "discard"
            self._add_log(f"{actor.seat}号【{actor.name}】手牌超出上限，需弃置 {excess} 张牌。")
        else:
            self._advance_turn(actor.seat)

    def _action_discard(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if self.phase != "playing" or self.active_prompt is not None:
            raise GameError("当前无法弃牌。")
        if self.current_seat != actor.seat or self.sub_phase != "discard":
            raise GameError("当前不在你的弃牌阶段。")

        needed = len(actor.hand) - self.settings.max_hand_size
        card_ids = action.get("card_ids") or []
        if not isinstance(card_ids, list) or len(card_ids) != needed or len(set(card_ids)) != needed:
            raise GameError(f"必须准确选择 {needed} 张不同的手牌弃置。")

        for cid in card_ids:
            card = self._pop_card(actor, str(cid))
            self._discard_card(card)

        self._add_log(f"{actor.seat}号【{actor.name}】弃置了 {needed} 张手牌，回合结束。")
        self._advance_turn(actor.seat)

    # ------------------------------------------------------------------
    # Interrupt prompt responses
    # ------------------------------------------------------------------

    def _action_respond_dodge(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        prompt = self.active_prompt
        if not prompt or prompt["type"] != "dodge" or prompt["target_seat"] != actor.seat:
            raise GameError("当前不需要你响应【闪】。")

        use_dodge = bool(action.get("use_dodge", False))
        source_seat = prompt["source_seat"]
        self.active_prompt = None

        if use_dodge:
            card_id = action.get("card_id")
            if not card_id:
                dodge_card = next((c for c in actor.hand if c["type"] == "dodge"), None)
                if not dodge_card:
                    raise GameError("手牌中没有【闪】。")
                card_id = dodge_card["id"]
            card = self._pop_card(actor, str(card_id), "dodge")
            self._discard_card(card)
            source_player = self._player_by_seat(source_seat)
            self._add_log(f"{actor.seat}号【{actor.name}】打出了【闪】，成功规避了攻击！")
            self._add_feed(
                kind="dodge",
                icon="dodge",
                badge="闪",
                actor=actor,
                target=source_player,
                accent="blue",
            )
            self._emit_event("card_dodge", {"seat": actor.seat, "source_seat": source_seat})
        else:
            self._add_log(f"{actor.seat}号【{actor.name}】未打出【闪】，承受本次伤害。")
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
        self.active_prompt = None

        if use_peach:
            card_id = action.get("card_id")
            if not card_id:
                peach_card = next((c for c in actor.hand if c["type"] == "peach"), None)
                if not peach_card:
                    raise GameError("手牌中没有【桃】。")
                card_id = peach_card["id"]
            card = self._pop_card(actor, str(card_id), "peach")
            self._discard_card(card)
            actor.hp = 1
            actor.status = "alive"
            self._add_log(f"{actor.seat}号【{actor.name}】在濒死瞬间使用【桃】自救，保留 1 点生命！")
            self._add_feed(
                kind="self_save",
                icon="peach",
                badge="桃·自救",
                actor=actor,
                target_text="保命成功",
                accent="pink",
            )
            self._emit_event("card_peach", {"source_seat": actor.seat, "target_seat": actor.seat, "mode": "self_save"})
        else:
            self._handle_zero_hp(actor, force_instant_dead=force_instant_dead)

        self._process_queue()

    def _action_respond_lord_reveal(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        prompt = self.active_prompt
        if not prompt or prompt["type"] != "lord_reveal" or prompt["actor_seat"] != actor.seat:
            raise GameError("当前不是你的领主公布身份时机。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat not in prompt["candidates"]:
            raise GameError("必须选择一名尚未暴露身份的玩家。")

        target = self._player_by_seat(target_seat)
        target.revealed = True
        actor.lord_reveals_used += 1
        self.active_prompt = None

        self._add_log(
            f"【领主遗命】{actor.seat}号公布：{target.seat}号【{target.name}】的真实身份是【{ROLES[target.role]['name']}】！"
        )
        self._add_feed(
            kind="lord_reveal",
            icon="lord",
            badge="公开身份",
            actor=actor,
            target=target,
            detail=ROLES[target.role]["name"],
            accent="pink",
        )
        self._emit_event("role_revealed", {"seat": target.seat, "role": target.role, "by_lord": actor.seat})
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

        # Loser cannot self-save; goes straight dead unless demon_duel_revivable is True
        force_dead = not self.settings.demon_duel_revivable
        self._handle_zero_hp(loser, force_instant_dead=force_dead)
        self._process_queue()

    # ------------------------------------------------------------------
    # Role Skills
    # ------------------------------------------------------------------

    def _reveal_skill_user(self, actor: PlayerState) -> None:
        if not actor.revealed:
            actor.revealed = True
            self._emit_event("role_revealed", {"seat": actor.seat, "role": actor.role})

    def _action_skill_guard(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if actor.role != "guard":
            raise GameError("只有【守卫】可以发动生命转移。")
        self._can_use_active_skill(actor)

        target_seat = int(action.get("target_seat", 0))
        amount = int(action.get("amount", 0))
        if target_seat == actor.seat:
            raise GameError("不能把生命值转移给自己。")
        target = self._player_by_seat(target_seat)
        if target.status != "alive":
            raise GameError("只能将生命值转移给存活的玩家。")
        if amount < 1 or amount > actor.hp:
            raise GameError(f"转移数值必须在 1 到 {actor.hp} 之间。")

        self._reveal_skill_user(actor)
        actor.hp -= amount
        target.hp += amount
        self._add_log(
            f"【技能暴露】{actor.seat}号【{actor.name}】（守卫）将 {amount} 点生命转移给 {target.seat}号【{target.name}】（目标当前：{target.hp} 血）！"
        )
        self._add_feed(
            kind="skill_guard",
            icon="guard",
            badge=f"转血 +{amount}♥",
            actor=actor,
            target=target,
            accent="green",
        )
        self._emit_event("skill_guard", {"source_seat": actor.seat, "target_seat": target.seat, "amount": amount})

        if actor.hp <= 0:
            self._handle_zero_hp(actor, force_instant_dead=False)
        self._process_queue()

    def _action_skill_loyalist(self, actor: PlayerState) -> None:
        if actor.role != "loyalist":
            raise GameError("只有【忠臣】可以发动忠烈自爆。")
        self._can_use_active_skill(actor)

        neighbors = self._nearest_alive_neighbors(actor.seat)
        dmg = max(1, int(self.settings.loyalist_damage or max(1, self.settings.initial_hp - 1)))

        self._reveal_skill_user(actor)
        self._add_log(
            f"【技能暴露】{actor.seat}号【{actor.name}】（忠臣）发动忠烈自爆，对相邻存活玩家 {neighbors} 造成 {dmg} 点不可闪避伤害！"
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

        # Self-sacrifice enters dying immediately (no self-save)
        self._handle_zero_hp(actor, force_instant_dead=False)
        if self.phase != "playing":
            return

        for t_seat in neighbors:
            self.effect_queue.append(
                {
                    "type": "damage",
                    "target_seat": t_seat,
                    "amount": dmg,
                    "source_seat": actor.seat,
                    "allow_self_save": True,
                }
            )
        self._process_queue()

    def _action_skill_killer(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if actor.role != "killer":
            raise GameError("只有【杀手】可以发动暗杀技能。")
        self._can_use_active_skill(actor)
        if actor.killer_skill_used:
            raise GameError("杀手的自爆暗杀技能整局只能使用一次。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己发动暗杀。")
        target = self._player_by_seat(target_seat)
        if target.status != "alive":
            raise GameError("目标必须是存活玩家。")

        actor.killer_skill_used = True
        self._reveal_skill_user(actor)

        dodge_note = "可被【闪】躲避" if self.settings.killer_skill_dodgeable else "不可被【闪】躲避"
        self._add_log(
            f"【技能暴露】{actor.seat}号【{actor.name}】（杀手）自爆身份对 {target.seat}号【{target.name}】打出 1 点伤害（{dodge_note}）！"
        )
        self._add_feed(
            kind="skill_killer",
            icon="killer",
            badge="暗杀",
            actor=actor,
            target=target,
            accent="red",
        )
        self._emit_event("skill_killer", {"source_seat": actor.seat, "target_seat": target.seat})

        has_dodge = any(c["type"] == "dodge" for c in target.hand)
        if self.settings.killer_skill_dodgeable and has_dodge:
            self.active_prompt = {
                "type": "dodge",
                "target_seat": target.seat,
                "source_seat": actor.seat,
                "kind": "killer_skill",
            }
            self._check_win_conditions()
        else:
            self.effect_queue.append(
                {
                    "type": "damage",
                    "target_seat": target.seat,
                    "amount": 1,
                    "source_seat": actor.seat,
                    "allow_self_save": True,
                }
            )
            self._process_queue()

    def _action_skill_demon(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if actor.role != "demon":
            raise GameError("只有【恶魔之子】可以发起生死单挑。")
        self._can_use_active_skill(actor)

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己发起单挑。")
        target = self._player_by_seat(target_seat)
        if target.status != "alive":
            raise GameError("只能对存活玩家发起生死单挑。")

        self._reveal_skill_user(actor)
        self._add_log(
            f"【技能暴露】{actor.seat}号【{actor.name}】（恶魔之子）向 {target.seat}号【{target.name}】发起生死单挑（剪刀石头布）！"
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

    # ------------------------------------------------------------------
    # Projected state for client rendering
    # ------------------------------------------------------------------

    def get_state_for(self, viewer_player_id: str) -> Dict[str, Any]:
        viewer = self._player_by_id(viewer_player_id)
        god_view = viewer.status == "dead" or self.phase == "game_over"

        players_view: List[Dict[str, Any]] = []
        for p in self.players:
            is_self = p.player_id == viewer_player_id
            can_see_role = god_view or is_self or p.revealed or (p.seat in viewer.known_roles)
            role_id = p.role if can_see_role else None
            players_view.append(
                {
                    "player_id": p.player_id,
                    "name": p.name,
                    "is_bot": p.is_bot,
                    "seat": p.seat,
                    "hp": p.hp,
                    "max_hp": self.settings.initial_hp,
                    "status": p.status,
                    "hand_count": len(p.hand),
                    "hand": list(p.hand) if is_self else [],
                    "revealed": p.revealed,
                    "role": role_id,
                    "role_name": ROLES[role_id]["name"] if role_id else None,
                    "faction": ROLES[role_id]["faction"] if role_id else None,
                    "faction_name": ROLES[role_id]["faction_name"] if role_id else None,
                    "peeked_target": p.peeked_target if is_self else None,
                    "has_peeked": p.peeked_target is not None,
                    "peeked_by": list(p.peeked_by) if (is_self and self.settings.notify_peeked) else [],
                    "killer_skill_used": p.killer_skill_used if (is_self or p.revealed or god_view) else False,
                    "lord_reveals_used": p.lord_reveals_used if (is_self or p.revealed or god_view) else 0,
                    "dying_rounds_left": p.dying_rounds_left if p.status == "dying" else 0,
                }
            )

        prompt_view: Optional[Dict[str, Any]] = None
        if self.active_prompt:
            prompt_view = dict(self.active_prompt)
            if prompt_view["type"] == "duel":
                submitted_seats = list(prompt_view["choices"].keys())
                own_choice = prompt_view["choices"].get(viewer.seat)
                prompt_view["submitted_seats"] = submitted_seats
                prompt_view["own_choice"] = own_choice
                prompt_view.pop("choices", None)

        projected_events: List[Dict[str, Any]] = []
        for evt in self.events[-20:]:
            if evt.get("type") == "card_drawn" and evt.get("seat") != viewer.seat:
                redacted = dict(evt)
                redacted["card_type"] = None
                redacted["card_id"] = None
                projected_events.append(redacted)
            else:
                projected_events.append(dict(evt))

        return {
            "phase": self.phase,
            "sub_phase": self.sub_phase,
            "my_seat": viewer.seat,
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
            "players": players_view,
            "active_prompt": prompt_view,
            "winner": self.winner,
            "winner_name": FACTION_NAMES[self.winner] if self.winner else None,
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
            can_see_role = effective_god_view or p.revealed or is_followed
            role_id = p.role if can_see_role else None
            players_view.append(
                {
                    "player_id": p.player_id,
                    "name": p.name,
                    "is_bot": p.is_bot,
                    "seat": p.seat,
                    "hp": p.hp,
                    "max_hp": self.settings.initial_hp,
                    "status": p.status,
                    "hand_count": len(p.hand),
                    "hand": list(p.hand) if (effective_god_view and is_followed) else [],
                    "revealed": p.revealed,
                    "role": role_id,
                    "role_name": ROLES[role_id]["name"] if role_id else None,
                    "faction": ROLES[role_id]["faction"] if role_id else None,
                    "faction_name": ROLES[role_id]["faction_name"] if role_id else None,
                    "peeked_target": p.peeked_target if effective_god_view else None,
                    "has_peeked": p.peeked_target is not None,
                    "peeked_by": (
                        list(p.peeked_by)
                        if (effective_god_view and self.settings.notify_peeked)
                        else []
                    ),
                    "killer_skill_used": (
                        p.killer_skill_used if (p.revealed or effective_god_view) else False
                    ),
                    "lord_reveals_used": (
                        p.lord_reveals_used if (p.revealed or effective_god_view) else 0
                    ),
                    "dying_rounds_left": p.dying_rounds_left if p.status == "dying" else 0,
                }
            )

        prompt_view: Optional[Dict[str, Any]] = None
        if self.active_prompt:
            prompt_view = dict(self.active_prompt)
            if prompt_view["type"] == "duel":
                submitted_seats = list(prompt_view["choices"].keys())
                prompt_view["submitted_seats"] = submitted_seats
                prompt_view["own_choice"] = None
                prompt_view.pop("choices", None)

        projected_events: List[Dict[str, Any]] = []
        for evt in self.events[-20:]:
            if evt.get("type") == "card_drawn" and not effective_god_view:
                redacted = dict(evt)
                redacted["card_type"] = None
                redacted["card_id"] = None
                projected_events.append(redacted)
            else:
                projected_events.append(dict(evt))

        return {
            "phase": self.phase,
            "sub_phase": self.sub_phase,
            "my_seat": anchor_seat,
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
            "players": players_view,
            "active_prompt": prompt_view,
            "winner": self.winner,
            "winner_name": FACTION_NAMES[self.winner] if self.winner else None,
            "win_reason": self.win_reason,
            "feed": list(self.feed),
            "draw_feed": list(self.draw_feed),
            "logs": list(self.logs[-30:]),
            "events": projected_events,
        }

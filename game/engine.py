"""Authoritative N-player (4~15) card & social-deduction game engine supporting 17 roles & 21 cards."""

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
    lord_reveals_used: int = 0  # Assassin (刺客) dying reveal counter
    lord_skill_used: bool = False  # New Lord (领主) seal skill
    sealed_active: bool = False
    sealed_pending: bool = False
    undead_dying_rounds_elapsed: int = 0
    undead_immortal_revealed: bool = False
    cactus_cooldown: int = 0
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
    knight_duel_target_seat: Optional[int] = None
    bounty_joined_faction: Optional[str] = None
    bounty_rogue: bool = False
    reaper_skill_used: bool = False
    doctor_skill_used: bool = False
    detective_skill_used: bool = False
    assassin_skill_used: bool = False
    wine_buff: bool = False
    wine_used_this_turn: bool = False
    dying_trigger_seat: Optional[int] = None
    dying_rounds_left: int = 0
    mom_passive_used: bool = False
    cowboy_recover_turns: int = 0
    knight_recover_turns: int = 0
    lord_recover_turns: int = 0
    lord_seal_source_seat: Optional[int] = None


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
            raise GameError("独立/第三阵营（恶魔之子、赏金猎人、欺诈师）整局最多只能启用1个。")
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
        self.current_seat: int = 1
        self.turn_number: int = 0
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
                p.role == "knight"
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

    def _clear_broken_duels_and_locks(self) -> None:
        for p in self.players:
            if p.role == "cowboy" and p.cowboy_target_seat is not None:
                tgt = self._player_by_seat(p.cowboy_target_seat)
                if p.status != "alive" or tgt.status != "alive":
                    old_seat = p.cowboy_target_seat
                    p.cowboy_target_seat = None
                    p.cowboy_charge = 0
                    self._add_log(f"{p.seat}号【牛仔】的【午时已到】锁定状态已中断。")
                    self._emit_event("cowboy_broken", {"seat": p.seat, "target_seat": old_seat})
            if p.role == "knight" and p.knight_duel_target_seat is not None:
                tgt = self._player_by_seat(p.knight_duel_target_seat)
                if p.status != "alive" or tgt.status != "alive":
                    old_seat = p.knight_duel_target_seat
                    p.knight_duel_target_seat = None
                    self._add_log(f"{p.seat}号【骑士】与 {old_seat}号 的决斗已结束。")
                    self._emit_event("knight_duel_ended", {"seat": p.seat, "target_seat": old_seat})

    def _same_faction_excl_bounty(self, a: PlayerState, b: PlayerState) -> bool:
        if a.seat == b.seat:
            return False
        if a.role == "bounty" or b.role == "bounty":
            return False
        return a.faction == b.faction and a.faction in ("mom", "killer")

    def _reveal_player(self, target: PlayerState, **event_fields: Any) -> None:
        was_revealed = target.revealed
        target.revealed = True
        if was_revealed:
            return
        self._emit_event("role_revealed", {"seat": target.seat, "role": target.role, **event_fields})

        # Same-faction reveal auto-cancel for Cowboy lock, Knight duel, and Lord seal (incl. sealed_pending)
        for cp in self.players:
            if (
                cp.role == "cowboy"
                and cp.cowboy_target_seat == target.seat
                and self._same_faction_excl_bounty(cp, target)
            ):
                cp.cowboy_target_seat = None
                cp.cowboy_charge = 0
                cp.cowboy_recover_turns = 2
                self._add_log(
                    f"【同阵营解锁】{target.seat}号【{target.name}】（{ROLES[target.role]['name']}）暴露身份并与 {cp.seat}号【牛仔】同阵营，午时蓄力自动解除，牛仔将在2回合后恢复技能！"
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
                kp.role == "knight"
                and kp.knight_duel_target_seat == target.seat
                and self._same_faction_excl_bounty(kp, target)
            ):
                kp.knight_duel_target_seat = None
                kp.knight_recover_turns = 2
                self._add_log(
                    f"【同阵营解斗】{target.seat}号【{target.name}】（{ROLES[target.role]['name']}）暴露身份并与 {kp.seat}号【骑士】同阵营，骑士决斗自动解除，骑士将在2回合后恢复技能！"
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
                lord.lord_recover_turns = 2
                self._add_log(
                    f"【同阵营解封】{target.seat}号【{target.name}】（{ROLES[target.role]['name']}）暴露身份并与 {lord.seat}号【领主】同阵营，威压封锁自动解除，领主将在2回合后恢复技能！"
                )
                self._add_feed(
                    kind="skill_lock_cancelled",
                    icon="lord",
                    badge="同阵营解封",
                    actor=lord,
                    target=target,
                    detail="2回合恢复",
                    accent="blue",
                )
                self._emit_event(
                    "skill_lock_cancelled",
                    {"source_seat": lord.seat, "target_seat": target.seat, "role": "lord"},
                )

    def _check_bounty_rogue(self, player: PlayerState) -> None:
        if (
            player.role == "bounty"
            and player.status == "alive"
            and player.hp == 1
            and not player.bounty_rogue
        ):
            player.bounty_rogue = True
            player.faction = "bounty_solo"
            self._add_log(
                f"【独狼觉醒】{player.seat}号【{player.name}】（赏金猎人）仅剩1滴血，自动暴露身份并永久退出原阵营，成为独立独狼（仅剩自己存活即获胜）！"
            )
            self._add_feed(
                kind="bounty_rogue",
                icon="bounty",
                badge="叛离成独狼",
                actor=player,
                target_text="仅剩1血·退出阵营",
                accent="purple",
            )
            self._reveal_player(player)
            self._emit_event("bounty_rogue", {"seat": player.seat})

    def _can_use_active_skill(self, actor: PlayerState) -> None:
        if self.phase != "playing":
            raise GameError("当前不在对局阶段。")
        if self.active_prompt is not None:
            raise GameError("当前有待处理的响应，请先等待结算。")
        if actor.status != "alive":
            raise GameError("只有存活玩家才能主动发动技能。")
        if actor.sealed_active:
            raise GameError("你当前被【领主】威压封锁，无法发动技能。")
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

        # Priority 1: Sole surviving independent third-faction player (Demon / Trickster / Bounty Solo)
        if len(alive_players) == 1:
            sole = alive_players[0]
            if sole.faction in INDEPENDENT_WIN_FACTIONS:
                fname = FACTION_NAMES.get(sole.faction, sole.faction)
                self._finish_game(
                    sole.faction,
                    f"场上仅剩 {sole.seat}号【{sole.name}】（{ROLES[sole.role]['name']}）独活，{fname}获胜！",
                )
                return True

        mom = self._player_by_role("mom")
        killer_alive = any(
            p.faction == "killer" and p.status == "alive" for p in self.players
        )

        # Priority 2: Killer faction wins if Mom is dead and at least one killer-faction player is alive
        if mom is not None and mom.status == "dead" and killer_alive:
            self._finish_game("killer", "妈妈已彻底死亡，且杀手阵营仍有成员存活，杀手阵营获胜！")
            return True

        # Priority 3: Mom faction wins if all non-Mom-faction players are eliminated
        non_mom = [p for p in self.players if p.faction != "mom"]
        if non_mom:
            if all(p.status == "dead" for p in non_mom):
                self._finish_game("mom", "所有敌对与第三阵营成员已全部死亡，妈妈阵营获胜！")
                return True
            # Note: Undead dying never auto-decays, so only non-undead dying count as unable to act when dying_rounds==0
            if self.settings.dying_rounds == 0 and all(
                p.status == "dead" or (p.status == "dying" and p.role != "undead")
                for p in non_mom
            ):
                self._finish_game("mom", "所有敌对阵营已全部失去行动能力，妈妈阵营获胜！")
                return True

        # Priority 4: All surviving players share one real faction (non-third-neutral) and mutually truly know roles
        if alive_players:
            factions = {p.faction for p in alive_players}
            if len(factions) == 1:
                sole_faction = next(iter(factions))
                if sole_faction != "third" and all(
                    self._truly_knows_role(u, v) for u in alive_players for v in alive_players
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
        if target.role == "undead":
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
            if target.role == "undead":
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
        if target.role == "undead":
            if target.undead_immortal_revealed or target.undead_dying_rounds_elapsed >= 1:
                target.max_hp = max(1, target.max_hp - 1)
                target.hp = target.max_hp
            else:
                bonus = 1 if (is_peach_card and target.miracle_heal_buff) else 0
                if bonus:
                    target.miracle_heal_buff = False
                base_hp = fixed_hp if fixed_hp is not None else 1
                target.hp = max(1, min(target.max_hp, base_hp + bonus))
            target.undead_dying_rounds_elapsed = 0
            target.undead_immortal_revealed = False
        else:
            bonus = 1 if (is_peach_card and target.miracle_heal_buff) else 0
            if bonus:
                target.miracle_heal_buff = False
            base_hp = fixed_hp if fixed_hp is not None else self.settings.revive_hp
            target.hp = max(1, min(target.max_hp, base_hp + bonus))
        target.status = "alive"
        target.dying_trigger_seat = None
        target.dying_rounds_left = 0
        target.poison_stage = None
        target.poison_ticks_remaining = 0
        target.poison_revealed = False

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

        if reduce_max_hp > 0:
            target.max_hp = max(1, target.max_hp - reduce_max_hp)
        target.hp -= amount
        if target.hp > target.max_hp:
            target.hp = target.max_hp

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
            if allow_self_save and can_save_cards and not target.sealed_active and target.anti_heal_turns == 0:
                self.active_prompt = {
                    "type": "self_save",
                    "target_seat": target.seat,
                    "source_seat": source_seat,
                    "force_instant_dead": force_instant_dead,
                }
                self._add_log(f"{target.seat}号【{target.name}】血量归零，可选择打出【桃】或【酒】自救。")
            else:
                if allow_self_save and target.sealed_active and can_save_cards:
                    self._add_log(f"{target.seat}号【{target.name}】处于【领主】威压封锁中，无法打出牌自救！")
                elif allow_self_save and target.anti_heal_turns > 0 and can_save_cards:
                    self._add_log(f"{target.seat}号【{target.name}】处于【禁疗】状态，无法自救！")
                self._handle_zero_hp(target, force_instant_dead=force_instant_dead)
        else:
            self._check_bounty_rogue(target)
            self._check_win_conditions()

    def _trigger_cactus_reflect(self, defender: PlayerState, source_seat: Optional[int]) -> None:
        defender.cactus_cooldown = 2
        self._reveal_skill_user(defender)
        source_player = self._player_by_seat(source_seat) if source_seat else None
        self._add_log(
            f"【尖刺反伤】{defender.seat}号【{defender.name}】（仙人掌）暴露身份并无效了本次伤害"
            + (f"，对 {source_player.seat}号【{source_player.name}】反弹 1 点不可闪避伤害！" if source_player else "！")
        )
        self._add_feed(
            kind="skill_cactus",
            icon="cactus",
            badge="尖刺反伤",
            actor=defender,
            target=source_player,
            detail="免伤反1♥",
            accent="red",
        )
        self._emit_event(
            "skill_cactus",
            {"source_seat": defender.seat, "target_seat": source_seat},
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
                if target.status != "alive":
                    continue
                source_seat = eff["source_seat"]
                dodges_required = int(eff.get("dodges_required", 1))
                is_other = source_seat is not None and source_seat != target.seat
                dodge_count = sum(1 for c in target.hand if c["type"] == "dodge")
                can_dodge = not target.sealed_active and dodge_count >= dodges_required
                can_nullify = bool(
                    eff.get("can_nullify", True)
                    and is_other
                    and not target.sealed_active
                    and any(c["type"] == "nullify" for c in target.hand)
                )
                can_cactus = bool(
                    is_other
                    and not target.sealed_active
                    and target.role == "cactus"
                    and target.cactus_cooldown == 0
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
                    and target.role == "cactus"
                    and target.cactus_cooldown == 0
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
                    and target.role == "cactus"
                    and target.cactus_cooldown == 0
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
                        f"{target.seat}号【{target.name}】处于【领主】威压封锁中，无法打出【{CARDS[needed]['name']}】或【无懈可击】响应！"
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
                    if trick_kind in ("anti_heal", "edict_anti_heal")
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
                        "anti_heal": "禁疗",
                        "edict_anti_heal": "天子敕令·禁疗",
                    }
                    self.active_prompt = {
                        "type": "nullify_trick",
                        "target_seat": target.seat,
                        "source_seat": source_seat,
                        "trick_kind": trick_kind,
                        "card_name": trick_label_map.get(trick_kind, trick_kind),
                    }
                    break
                self._execute_trick_effect(eff)
            elif etype == "advance_turn_continue":
                self._finish_advance_turn(int(eff["prev_seat"]))
                break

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
        self.current_turn_acted = False
        self.attacks_used_this_turn = 0
        self.draws_taken_this_turn = 0
        player = self._player_by_seat(seat)
        player.wine_used_this_turn = False

        # Cooldown decrements on own turn start
        if player.cactus_cooldown > 0:
            player.cactus_cooldown -= 1
            if player.cactus_cooldown == 0 and player.role == "cactus":
                self._add_log(f"{player.seat}号【仙人掌】的【尖刺反伤】冷却已重置！")
        if player.madman_cooldown > 0:
            player.madman_cooldown -= 1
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
                self._add_log(f"【技能恢复】{player.seat}号【领主】的【威压封锁】已冷却完毕，可再次使用！")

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
        if player.role == "cowboy" and player.cowboy_target_seat is not None:
            tgt = self._player_by_seat(player.cowboy_target_seat)
            if tgt.status != "alive":
                player.cowboy_target_seat = None
                player.cowboy_charge = 0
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
            self._add_log(f"--- 第 {self.turn_number} 回合：{player.seat}号【{player.name}】被【领主】威压封锁，跳过抽牌且无法出牌 ---")
        elif player.cowboy_target_seat is not None:
            self.sub_phase = "action"
            self.draws_remaining = 0
            self._add_log(f"--- 第 {self.turn_number} 回合：{player.seat}号【牛仔】蓄力锁定中，跳过抽牌且无法出牌 ---")
        elif self.settings.draw_per_turn > 0:
            self.sub_phase = "draw"
            self.draws_remaining = self.settings.draw_per_turn
            self._add_log(f"--- 第 {self.turn_number} 回合：{player.seat}号【{player.name}】回合开始 ---")
        else:
            self.sub_phase = "action"
            self.draws_remaining = 0
            self._add_log(f"--- 第 {self.turn_number} 回合：{player.seat}号【{player.name}】回合开始 ---")

        self._emit_event(
            "turn_started",
            {"seat": seat, "turn": self.turn_number, "draws_remaining": self.draws_remaining},
        )

    def _finish_advance_turn(self, prev_seat: int) -> None:
        if self.phase != "playing":
            return
        next_seat: Optional[int] = None
        for step in range(1, self.num_players + 1):
            candidate = ((prev_seat - 1 + step) % self.num_players) + 1
            if self._player_by_seat(candidate).status == "alive":
                next_seat = candidate
                break

        if next_seat is None:
            self._check_win_conditions()
            return

        crossed_seats = set(self._seats_in_cw_arc(prev_seat, next_seat))
        for p in self.players:
            if (
                self.settings.dying_rounds > 0
                and p.status == "dying"
                and p.role != "undead"
                and p.dying_trigger_seat in crossed_seats
            ):
                p.dying_rounds_left -= 1
                if p.dying_rounds_left <= 0:
                    if p.role == "mom" and not p.mom_passive_used:
                        p.mom_passive_used = True
                        p.status = "alive"
                        p.hp = 1
                        p.dying_trigger_seat = None
                        p.dying_rounds_left = 0
                        p.poison_stage = None
                        p.poison_ticks_remaining = 0
                        p.poison_revealed = False
                        self._add_log(
                            f"【母爱复苏】{p.seat}号【{p.name}】（妈妈）首次濒死救援轮数耗尽，触发被动回复 1 血复活并暴露身份！"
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
                        if self._check_win_conditions():
                            return
                    else:
                        self._add_log(f"{p.seat}号【{p.name}】濒死救援轮数耗尽，彻底死亡出局！")
                        self._mark_thoroughly_dead(p, badge="濒死出局", target_text="救援超时阵亡")
                        if self._check_win_conditions():
                            return
                else:
                    self._add_log(f"{p.seat}号【{p.name}】濒死剩余 {p.dying_rounds_left} 轮。")

            if (
                p.role == "undead"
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
                        f"【亡灵不灭】{p.seat}号【{p.name}】濒死超过 1 轮仍未消散，暴露【亡灵】身份并显现【不灭】效果（仅限【斩】击杀）！"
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

        self._begin_turn(next_seat)

    def _advance_turn(self, prev_seat: int) -> None:
        if self.phase != "playing":
            return
        prev_player = self._player_by_seat(prev_seat)
        if prev_player.sealed_active:
            prev_player.sealed_active = False
            prev_player.lord_seal_source_seat = None
            self._add_log(f"{prev_player.seat}号【{prev_player.name}】的【领主】威压封锁效果已结束。")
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

        if actor.role == "bounty" and not actor.bounty_rogue:
            joined_faction = ROLES[perceived_role]["faction"]
            if joined_faction in ("mom", "killer", "demon", "trickster"):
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

    def _action_draw_card(self, actor: PlayerState) -> None:
        if self.phase != "playing" or self.active_prompt is not None:
            raise GameError("当前无法抽牌。")
        if self.current_seat != actor.seat or self.sub_phase != "draw":
            raise GameError("当前不在你的抽牌阶段。")
        if actor.status != "alive":
            raise GameError("只有存活玩家才能抽牌。")
        if actor.sealed_active:
            raise GameError("你已被【领主】威压封锁，无法抽牌。")
        if actor.cowboy_target_seat is not None:
            raise GameError("牛仔蓄力期间无法抽牌。")
        if self.draws_remaining <= 0:
            raise GameError("本回合已达到最大抽牌数。")

        drawn = self._draw_cards(actor, 1)
        if not drawn:
            self.draws_remaining = 0
            self.sub_phase = "action"
            self._add_log("牌堆与弃牌堆均已空，进入出牌阶段。")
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

    def _require_can_play_cards(self, actor: PlayerState, allow_purify_break: bool = False) -> None:
        self._require_own_action_phase(actor)
        if actor.sealed_active and not (allow_purify_break and self.settings.purify_cleans_skills):
            raise GameError("你当前被【领主】威压封锁，本回合无法出牌！")
        if actor.cowboy_target_seat is not None and not (
            allow_purify_break and self.settings.purify_cleans_skills
        ):
            raise GameError("牛仔蓄力期间无法出牌，只能选择开枪或结束回合。")

    def _consume_wine_bonus(self, actor: PlayerState) -> int:
        if actor.wine_buff:
            actor.wine_buff = False
            return 1
        return 0

    def _resolve_chaos_target(
        self, actor: PlayerState, intended_seat: int, allow_dying: bool = False
    ) -> PlayerState:
        if not actor.chaos_active:
            return self._player_by_seat(intended_seat)
        actor.chaos_active = False
        statuses = ("alive", "dying") if allow_dying else ("alive",)
        pool = [p for p in self.players if p.status in statuses]
        if not pool:
            return self._player_by_seat(intended_seat)
        chosen = self.rng.choice(pool)
        self._add_log(f"【混沌作祟】{actor.seat}号【{actor.name}】出牌发生随机偏移！")
        self._add_feed(
            kind="chaos_triggered",
            icon="chaos",
            badge="混乱",
            actor=actor,
            target_text="出牌随机偏移",
            accent="purple",
        )
        self._emit_event("chaos_triggered", {"seat": actor.seat, "kind": "redirect"})
        return chosen

    def _action_play_strike(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        if self.attacks_used_this_turn >= 1:
            raise GameError("每回合只能发动一次攻击（杀、斩或诸葛连弩）。")
        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己使用【杀】。")
        self._assert_knight_duel_target(actor, target_seat)
        intended = self._player_by_seat(target_seat)
        if intended.status != "alive":
            raise GameError("目标不是存活状态。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "strike")
        self._discard_card(card)
        self._mark_turn_acted(actor)
        self.attacks_used_this_turn += 1
        bonus = self._consume_wine_bonus(actor)
        dmg = 1 + bonus
        dodges_required = 2 if bonus > 0 else 1

        target = self._resolve_chaos_target(actor, target_seat, allow_dying=False)

        wine_note = f"（酒+1，伤害{dmg}，需2闪）" if bonus > 0 else ""
        self._add_log(f"{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】打出了【杀】{wine_note}！")
        self._add_feed(
            kind="play_strike",
            icon="strike",
            badge=f"杀{'·酒' if bonus > 0 else ''}",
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
        self._assert_knight_duel_target(actor, target_seat)
        intended = self._player_by_seat(target_seat)

        killing_dying_undead = (
            intended.status == "dying"
            and intended.role == "undead"
            and intended.undead_immortal_revealed
        )
        if intended.status != "alive" and not killing_dying_undead:
            raise GameError("只能对存活玩家或已触发【不灭】的濒死【亡灵】使用【斩】。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "slash")
        self._discard_card(card)
        self._mark_turn_acted(actor)
        self.attacks_used_this_turn += 1
        dmg = 1  # 酒只强化【杀】，不强化【斩】

        target = self._resolve_chaos_target(actor, target_seat, allow_dying=False)

        if target.status == "dying" and target.role == "undead":
            self._add_log(
                f"{actor.seat}号【{actor.name}】对濒死的【亡灵】{target.seat}号【{target.name}】挥出【斩】（亡灵可用【闪】躲避）！"
            )
            self._add_feed(
                kind="play_slash",
                icon="slash",
                badge="斩杀亡灵",
                actor=actor,
                target=target,
                accent="gold",
            )
            self._emit_event("card_slash", {"source_seat": actor.seat, "target_seat": target.seat})
            has_dodge = any(c["type"] == "dodge" for c in target.hand)
            if has_dodge and not target.sealed_active:
                self.active_prompt = {
                    "type": "dodge",
                    "target_seat": target.seat,
                    "source_seat": actor.seat,
                    "kind": "undead_slash",
                    "amount": 1,
                    "dodges_required": 1,
                    "can_dodge": True,
                    "can_nullify": False,
                    "can_cactus": False,
                }
            else:
                self._mark_thoroughly_dead(target, badge="斩杀亡灵", target_text="濒死被斩彻底出局")
                self._process_queue()
            return

        self._add_log(f"{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】打出【斩】（不可闪避）！")
        self._add_feed(
            kind="play_slash",
            icon="slash",
            badge="斩",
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

    def _apply_peach_on_alive(self, actor: PlayerState, target: PlayerState) -> None:
        if target.status == "dying":
            if target.anti_heal_turns > 0:
                self._add_log(f"{target.seat}号【{target.name}】处于【禁疗】状态，本次【桃】未能生效！")
                return
            self._revive_target(target, is_peach_card=True)
            self._add_log(
                f"{actor.seat}号【{actor.name}】使用【桃】复活了 {target.seat}号【{target.name}】（恢复至 {target.hp}/{target.max_hp} 血）！"
            )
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
            self._add_log(f"{actor.seat}号【{actor.name}】使用【桃】解除了 {target.seat}号【{target.name}】的中毒状态{extra_note}！")
            self._add_feed(
                kind="play_peach_cure",
                icon="peach",
                badge="桃·解毒" + (f"+{heal_amt}♥" if heal_amt else ""),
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
            self._add_log(f"{actor.seat}号【{actor.name}】使用【桃】回复 {actual} 点生命（当前：{target.hp}）。")
            self._add_feed(
                kind="play_peach_heal",
                icon="peach",
                badge=f"桃 +{actual}♥",
                actor=actor,
                target_text="回复自己",
                accent="pink",
            )
        else:
            self._add_log(
                f"{actor.seat}号【{actor.name}】使用【桃】为 {target.seat}号【{target.name}】回复 {actual} 点生命（当前：{target.hp}）。"
            )
            self._add_feed(
                kind="play_peach_heal",
                icon="peach",
                badge=f"桃 +{actual}♥",
                actor=actor,
                target=target,
                accent="pink",
            )
        self._emit_event("card_peach", {"source_seat": actor.seat, "target_seat": target.seat, "mode": "heal"})

    def _action_play_peach_heal(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        raw_target = action.get("target_seat")
        target_seat = actor.seat if raw_target is None else int(raw_target)
        self._assert_knight_duel_target(actor, target_seat)
        intended = self._player_by_seat(target_seat)
        if intended.status != "alive":
            raise GameError("只能对存活玩家使用【桃】回血（濒死玩家请使用复活）。")
        if intended.hp >= intended.max_hp:
            raise GameError("目标生命值已满（或已超过上限），无法用【桃】回血或解毒。")
        if intended.anti_heal_turns > 0 and intended.poison_stage is None:
            raise GameError("目标处于【禁疗】状态，无法回复生命值。")
        card = self._pop_card(actor, str(action.get("card_id", "")), "peach")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target = self._resolve_chaos_target(actor, target_seat, allow_dying=True)
        self._apply_peach_on_alive(actor, target)

    def _action_play_peach_revive(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        target_seat = int(action.get("target_seat", 0))
        self._assert_knight_duel_target(actor, target_seat)
        intended = self._player_by_seat(target_seat)
        if intended.status != "dying":
            raise GameError("只能对处于濒死状态的玩家使用【桃】复活。")
        if intended.anti_heal_turns > 0:
            raise GameError("目标处于【禁疗】状态，当前无法对其使用【桃】复活。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "peach")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target = self._resolve_chaos_target(actor, target_seat, allow_dying=True)
        self._apply_peach_on_alive(actor, target)

    def _action_play_wine(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        if actor.wine_used_this_turn:
            raise GameError("每回合只能使用 1 张【酒】进行增伤。")
        if actor.wine_buff:
            raise GameError("你当前已带有未消耗的【酒】增伤效果（不可叠加）。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "wine")
        self._discard_card(card)
        self._mark_turn_acted(actor)
        actor.wine_buff = True
        actor.wine_used_this_turn = True
        self._add_log(f"{actor.seat}号【{actor.name}】饮下【酒】，下次【杀】伤害+1且须2张【闪】抵消（可留至下回合）！")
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
        self._assert_knight_duel_target(actor, target_seat)
        intended = self._player_by_seat(target_seat)
        if intended.status != "alive":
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
        target = self._resolve_chaos_target(actor, target_seat, allow_dying=False)
        count = len(popped_strikes)
        self._add_log(
            f"{actor.seat}号【{actor.name}】发动【诸葛连弩】，向 {target.seat}号【{target.name}】连射 {count} 张【杀】！"
        )
        self._add_feed(
            kind="play_crossbow",
            icon="crossbow",
            badge=f"连弩 ×{count}",
            actor=actor,
            target=target,
            detail="首杀带酒需2闪" if bonus > 0 else "可逐张闪避",
            accent="red",
        )
        self._emit_event(
            "card_crossbow",
            {"source_seat": actor.seat, "target_seat": target.seat, "count": count},
        )
        for idx in range(count):
            is_wine_shot = idx == 0 and bonus > 0
            self.effect_queue.append(
                {
                    "type": "strike_hit",
                    "source_seat": actor.seat,
                    "target_seat": target.seat,
                    "amount": 1 + (bonus if idx == 0 else 0),
                    "dodges_required": 2 if is_wine_shot else 1,
                    "kind": "strike",
                }
            )
        self._process_queue()

    def _execute_trick_effect(self, eff: Dict[str, Any]) -> None:
        trick_kind = eff["trick_kind"]
        actor = self._player_by_seat(eff["source_seat"])
        target = self._player_by_seat(eff["target_seat"])
        if trick_kind == "steal":
            if target.status not in ("alive", "dying") or not target.hand:
                self._add_log(f"{actor.seat}号【{actor.name}】对 {target.seat}号使用【顺手牵羊】，但目标没有手牌！")
                return
            if target.seat == actor.seat:
                self._add_log(f"{actor.seat}号【{actor.name}】在混沌影响下对自己使用【顺手牵羊】，摸了摸自己手牌。")
                return
            stolen_idx = self.rng.randrange(len(target.hand))
            stolen = target.hand.pop(stolen_idx)
            actor.hand.append(stolen)
            self._add_log(f"{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】使用【顺手牵羊】，随机偷取了 1 张手牌！")
            self._add_feed(
                kind="play_steal",
                icon="steal",
                badge="顺手牵羊",
                actor=actor,
                target=target,
                detail="获得1张牌",
                accent="blue",
            )
            self._emit_event("card_steal", {"source_seat": actor.seat, "target_seat": target.seat})
        elif trick_kind == "dismantle":
            if target.status not in ("alive", "dying") or not target.hand:
                self._add_log(f"{actor.seat}号【{actor.name}】对 {target.seat}号使用【过河拆桥】，但目标没有手牌！")
                return
            drop_idx = self.rng.randrange(len(target.hand))
            dropped = target.hand.pop(drop_idx)
            self._discard_card(dropped)
            self._add_log(
                f"{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】使用【过河拆桥】，随机弃置了【{CARDS[dropped['type']]['name']}】！"
            )
            self._add_feed(
                kind="play_dismantle",
                icon="dismantle",
                badge="过河拆桥",
                actor=actor,
                target=target,
                detail="随机弃1牌",
                accent="orange",
            )
            self._emit_event("card_dismantle", {"source_seat": actor.seat, "target_seat": target.seat})
        elif trick_kind == "swap_hand":
            if target.status not in ("alive", "dying"):
                return
            if target.seat == actor.seat:
                self._add_log(f"{actor.seat}号【{actor.name}】在混沌影响下对自己使用【偷梁换柱】，手牌毫无变化。")
                self._emit_event("card_swap_hand", {"source_seat": actor.seat, "target_seat": actor.seat})
                return
            actor.hand, target.hand = target.hand, actor.hand
            self._add_log(
                f"{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】使用【偷梁换柱】，双方互换了全部手牌！"
            )
            self._add_feed(
                kind="play_swap_hand",
                icon="swap_hand",
                badge="偷梁换柱",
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
                    f"{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】打出【禁疗】，1 回合内无法以任何形式回血！"
                )
                self._add_feed(
                    kind="play_anti_heal",
                    icon="anti_heal",
                    badge="禁疗1回合",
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
        self._assert_knight_duel_target(actor, target_seat)
        intended = self._player_by_seat(target_seat)
        if intended.status not in ("alive", "dying"):
            raise GameError("只能对存活或濒死玩家使用【顺手牵羊】。")
        if not intended.hand:
            raise GameError("目标没有手牌可供偷取。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "steal")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target = self._resolve_chaos_target(actor, target_seat, allow_dying=True)
        if target.seat == actor.seat:
            self._execute_trick_effect({"trick_kind": "steal", "source_seat": actor.seat, "target_seat": target.seat})
            return
        self.effect_queue.append({"type": "trick_effect", "trick_kind": "steal", "source_seat": actor.seat, "target_seat": target.seat})
        self._process_queue()

    def _action_play_dismantle(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己使用【过河拆桥】。")
        self._assert_knight_duel_target(actor, target_seat)
        intended = self._player_by_seat(target_seat)
        if intended.status not in ("alive", "dying"):
            raise GameError("只能对存活或濒死玩家使用【过河拆桥】。")
        if not intended.hand:
            raise GameError("目标没有手牌可被弃置。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "dismantle")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target = self._resolve_chaos_target(actor, target_seat, allow_dying=True)
        if target.seat == actor.seat:
            self._execute_trick_effect({"trick_kind": "dismantle", "source_seat": actor.seat, "target_seat": target.seat})
            return
        self.effect_queue.append({"type": "trick_effect", "trick_kind": "dismantle", "source_seat": actor.seat, "target_seat": target.seat})
        self._process_queue()

    def _action_play_aoe(
        self, actor: PlayerState, action: Dict[str, Any], card_type: str, card_needed: str
    ) -> None:
        self._require_can_play_cards(actor)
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
            s for s in cw_seats if s != actor.seat and self._player_by_seat(s).status == "alive"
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
        self._assert_knight_duel_target(actor, target_seat)
        intended = self._player_by_seat(target_seat)
        if intended.status not in ("alive", "dying"):
            raise GameError("只能与存活或濒死玩家交换手牌。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "swap_hand")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target = self._resolve_chaos_target(actor, target_seat, allow_dying=True)
        if target.seat == actor.seat:
            self._execute_trick_effect({"trick_kind": "swap_hand", "source_seat": actor.seat, "target_seat": target.seat})
            return
        self.effect_queue.append({"type": "trick_effect", "trick_kind": "swap_hand", "source_seat": actor.seat, "target_seat": target.seat})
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
            other_alive = [s for s in cw_seats if s != actor.seat and self._player_by_seat(s).status == "alive"]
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
                if p.status == "alive":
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
        self._assert_knight_duel_target(actor, target_seat)
        intended = self._player_by_seat(target_seat)
        if intended.status not in ("alive", "dying"):
            raise GameError("只能对存活或濒死玩家使用【妙手回春】。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "miracle_heal")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target = self._resolve_chaos_target(actor, target_seat, allow_dying=True)
        target.miracle_heal_buff = True
        self._add_log(
            f"{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】施展【妙手回春】！下次【桃】对其多回 1 血。"
        )
        self._add_feed(
            kind="play_miracle_heal",
            icon="miracle_heal",
            badge="妙手回春",
            actor=actor,
            target=target,
            detail="下口桃+1♥",
            accent="green",
        )
        self._emit_event("card_miracle_heal", {"source_seat": actor.seat, "target_seat": target.seat})

    def _action_play_purify(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        raw_target = action.get("target_seat")
        target_seat = actor.seat if raw_target is None else int(raw_target)
        self._require_can_play_cards(actor, allow_purify_break=(target_seat == actor.seat))
        self._assert_knight_duel_target(actor, target_seat)
        intended = self._player_by_seat(target_seat)
        can_revive_dying = (
            intended.status == "dying"
            and intended.miracle_heal_buff
            and intended.anti_heal_turns == 0
        )
        if intended.status != "alive" and not can_revive_dying:
            raise GameError("【净化】只能对存活玩家，或身上带有【妙手回春】的濒死玩家使用。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "purify")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target = self._resolve_chaos_target(actor, target_seat, allow_dying=True)
        if target.status == "dying":
            if target.miracle_heal_buff and target.anti_heal_turns == 0:
                target.miracle_heal_buff = False
                self._revive_target(target, is_peach_card=False, fixed_hp=1)
                target.anti_heal_turns = 0
                target.chaos_active = False
                if self.settings.purify_cleans_skills:
                    target.sealed_active = False
                    target.sealed_pending = False
                    target.lord_seal_source_seat = None
                self._add_log(
                    f"{actor.seat}号【{actor.name}】对濒死的 {target.seat}号【{target.name}】使用【净化】，消耗【妙手回春】将其救起（恢复至 {target.hp}/{target.max_hp} 血）！"
                )
                self._add_feed(
                    kind="play_purify",
                    icon="purify",
                    badge="净化·回春救起",
                    actor=actor,
                    target=target,
                    detail=f"回{target.hp}♥",
                    accent="green",
                )
                self._emit_event("card_purify", {"source_seat": actor.seat, "target_seat": target.seat, "seat": target.seat, "revived": True})
                self._check_bounty_rogue(target)
                self._check_win_conditions()
            else:
                self._add_log(f"{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】使用了【净化】。")
                self._add_feed(
                    kind="play_purify",
                    icon="purify",
                    badge="净化",
                    actor=actor,
                    target=target,
                    accent="green",
                )
                self._emit_event("card_purify", {"source_seat": actor.seat, "target_seat": target.seat, "seat": target.seat, "revived": False})
            return

        # Clear visible poison, anti-heal, chaos (never pending unrevealed poison, never miracle_heal_buff)
        if target.anti_heal_turns > 0:
            target.anti_heal_turns = 0
        if target.poison_revealed:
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
                if p.role == "cowboy" and p.cowboy_target_seat == target.seat:
                    p.cowboy_target_seat = None
                    p.cowboy_charge = 0
                if p.role == "knight" and p.knight_duel_target_seat == target.seat:
                    p.knight_duel_target_seat = None

        # Deliberately do NOT reveal whether any hidden state (e.g. Chaos) was actually cleansed
        self._add_log(f"{actor.seat}号【{actor.name}】对 {target.seat}号【{target.name}】打出了【净化】。")
        self._add_feed(
            kind="play_purify",
            icon="purify",
            badge="净化",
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
        self._assert_knight_duel_target(actor, target_seat)
        intended = self._player_by_seat(target_seat)
        if intended.status != "alive":
            raise GameError("只能对存活玩家使用【禁疗】。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "anti_heal")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target = self._resolve_chaos_target(actor, target_seat, allow_dying=False)
        if target.seat == actor.seat:
            self._execute_trick_effect({"trick_kind": "anti_heal", "source_seat": actor.seat, "target_seat": target.seat})
            return
        self.effect_queue.append({"type": "trick_effect", "trick_kind": "anti_heal", "source_seat": actor.seat, "target_seat": target.seat})
        self._process_queue()

    def _action_play_poison(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        self._require_can_play_cards(actor)
        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能主动对自己使用【毒药】。")
        self._assert_knight_duel_target(actor, target_seat)
        intended = self._player_by_seat(target_seat)
        if intended.status != "alive":
            raise GameError("只能对存活玩家暗中撒毒。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "poison")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target = self._resolve_chaos_target(actor, target_seat, allow_dying=False)
        target.poison_stage = "pending"
        target.poison_ticks_remaining = 2
        target.poison_revealed = False

        self._add_log(f"{actor.seat}号【{actor.name}】暗中撒出了一包【毒药】（目标未知）…")
        self._add_feed(
            kind="play_poison",
            icon="poison",
            badge="暗中撒毒",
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
        self._assert_knight_duel_target(actor, target_seat)
        intended = self._player_by_seat(target_seat)
        if intended.status != "alive":
            raise GameError("只能对存活玩家施加【混沌】。")

        card = self._pop_card(actor, str(action.get("card_id", "")), "chaos")
        self._discard_card(card)
        self._mark_turn_acted(actor)

        target = self._resolve_chaos_target(actor, target_seat, allow_dying=False)
        target.chaos_active = True

        self._add_log(f"{actor.seat}号【{actor.name}】悄悄放出了一缕【混沌】迷雾（目标未知）…")
        self._add_feed(
            kind="play_chaos",
            icon="chaos",
            badge="暗施混沌",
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
            if not prompt.get("can_cactus") or actor.sealed_active or actor.role != "cactus" or actor.cactus_cooldown > 0:
                raise GameError("当前无法发动【仙人掌】尖刺反伤。")
            self.active_prompt = None
            self._trigger_cactus_reflect(actor, source_seat)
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
                self._add_feed(
                    kind="chaos_triggered",
                    icon="chaos",
                    badge="混乱",
                    actor=actor,
                    target_text="出闪偏移",
                    accent="purple",
                )
                self._emit_event("chaos_triggered", {"seat": actor.seat, "kind": "dodge"})
                if self.rng.random() >= 0.30:
                    self._add_log(
                        f"【混沌作祟】{actor.seat}号【{actor.name}】虽打出 {dodges_required} 张【闪】，但陷入混沌未能躲避成功！"
                    )
                    if kind == "undead_slash":
                        self._mark_thoroughly_dead(actor, badge="斩杀亡灵", target_text="混沌失闪彻底出局")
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
            if kind == "undead_slash":
                self._add_log(f"{actor.seat}号【亡灵】未能打出【闪】，被【斩】彻底击杀出局！")
                self._mark_thoroughly_dead(actor, badge="斩杀亡灵", target_text="濒死被斩彻底出局")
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
                raise GameError("处于【领主】威压封锁状态，无法打出【草船借箭】！")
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
            if not prompt.get("can_cactus") or actor.sealed_active or actor.role != "cactus" or actor.cactus_cooldown > 0:
                raise GameError("当前无法发动【仙人掌】尖刺反伤。")
            self.active_prompt = None
            self._trigger_cactus_reflect(actor, source_seat)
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
            if not prompt.get("can_cactus") or actor.sealed_active or actor.role != "cactus" or actor.cactus_cooldown > 0:
                raise GameError("当前无法发动【仙人掌】尖刺反伤。")
            self.active_prompt = None
            self._trigger_cactus_reflect(actor, source_seat)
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
                self._add_feed(
                    kind="chaos_triggered",
                    icon="chaos",
                    badge="混乱",
                    actor=actor,
                    target_text="躲避失效",
                    accent="purple",
                )
                self._emit_event("chaos_triggered", {"seat": actor.seat, "kind": "dodge"})
                if self.rng.random() >= 0.30:
                    self._add_log(f"【混沌作祟】{actor.seat}号【{actor.name}】打出【闪】响应【{aoe_name}】，但未能闪避成功！")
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
                raise GameError("处于【领主】威压封锁状态，无法自救！")
            if actor.anti_heal_turns > 0:
                raise GameError("处于【禁疗】状态，无法自救！")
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
                self._add_feed(
                    kind="chaos_triggered",
                    icon="chaos",
                    badge="混乱",
                    actor=actor,
                    target_text="自救波动",
                    accent="purple",
                )
                self._emit_event("chaos_triggered", {"seat": actor.seat, "kind": "self_save"})
                if self.rng.random() >= 0.50:
                    self._add_log(
                        f"【混沌作祟】{actor.seat}号【{actor.name}】在濒死瞬间尝试用【{cname}】自救失败！"
                    )
                    self._handle_zero_hp(actor, force_instant_dead=force_instant_dead)
                    self._process_queue()
                    return

            if card["type"] == "peach":
                actor.poison_stage = None
                actor.poison_ticks_remaining = 0
                actor.poison_revealed = False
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
                raise GameError("处于【领主】威压封锁状态，无法打出【无懈可击】！")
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
            self._execute_trick_effect({"trick_kind": trick_kind, "source_seat": source_seat, "target_seat": actor.seat})

        self._process_queue()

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
        self._handle_zero_hp(loser, force_instant_dead=force_dead)
        self._process_queue()

    # ------------------------------------------------------------------
    # Role Skills (17 roles)
    # ------------------------------------------------------------------

    def _reveal_skill_user(self, actor: PlayerState) -> None:
        self._reveal_player(actor)

    def _action_skill_guard(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if actor.role != "guard":
            raise GameError("只有【守卫】可以发动生命转移。")
        self._can_use_active_skill(actor)

        target_seat = int(action.get("target_seat", 0))
        amount = int(action.get("amount", 0))
        if target_seat == actor.seat:
            raise GameError("不能把生命值转移给自己。")
        self._assert_knight_duel_target(actor, target_seat)
        target = self._player_by_seat(target_seat)
        if target.status != "alive":
            raise GameError("只能将生命值转移给存活的玩家。")
        if target.anti_heal_turns > 0:
            raise GameError("目标处于【禁疗】状态，无法转移生命值给他。")
        if amount < 1 or amount > actor.hp:
            raise GameError(f"转移数值必须在 1 到 {actor.hp} 之间。")

        self._mark_turn_acted(actor)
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
        else:
            self._check_bounty_rogue(actor)
        self._process_queue()

    def _action_skill_loyalist(self, actor: PlayerState) -> None:
        if actor.role != "loyalist":
            raise GameError("只有【忠臣】可以发动忠烈自爆。")
        self._can_use_active_skill(actor)

        neighbors = self._nearest_alive_neighbors(actor.seat)
        knight = self._active_dueling_knight_for(actor)
        if knight and any(n != knight.seat for n in neighbors):
            raise GameError(f"你处于与 {knight.seat}号【骑士】的决斗中，自爆会波及其他人，当前无法发动。")

        dmg = max(1, int(self.settings.loyalist_damage or max(1, self.settings.initial_hp - 1)))

        self._mark_turn_acted(actor)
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
        if actor.role != "cowboy":
            raise GameError("只有【牛仔】可以发动午时已到。")
        self._can_use_active_skill(actor)
        if actor.cowboy_skill_used or actor.cowboy_target_seat is not None:
            raise GameError("牛仔的【午时已到】整局限使用一次。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能锁定自己。")
        self._assert_knight_duel_target(actor, target_seat)
        target = self._player_by_seat(target_seat)
        if target.status != "alive":
            raise GameError("只能锁定存活玩家。")

        self._mark_turn_acted(actor)
        actor.cowboy_skill_used = True
        actor.cowboy_target_seat = target.seat
        actor.cowboy_charge = 1
        self._reveal_skill_user(actor)

        if self.current_seat == actor.seat and self.sub_phase == "draw":
            self.sub_phase = "action"
            self.draws_remaining = 0

        self._add_log(
            f"【午时已到】{actor.seat}号【{actor.name}】（牛仔）锁定了 {target.seat}号【{target.name}】（初始蓄力 1 点）！蓄力期间无法抽牌或出牌。"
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
        if actor.role != "cowboy":
            raise GameError("只有【牛仔】可以开枪。")
        if self.phase != "playing" or self.active_prompt is not None:
            raise GameError("当前无法开枪。")
        if actor.status != "alive":
            raise GameError("只有存活状态下才能开枪。")
        if actor.sealed_active:
            raise GameError("你当前被【领主】威压封锁，无法开枪。")
        if actor.cowboy_target_seat is None:
            raise GameError("牛仔当前未在蓄力锁定状态。")

        target = self._player_by_seat(actor.cowboy_target_seat)
        charge = max(1, min(target.hp, actor.cowboy_charge))
        actor.cowboy_target_seat = None
        actor.cowboy_charge = 0

        if target.status != "alive":
            raise GameError("目标已不在存活状态，蓄力失效。")

        self._mark_turn_acted(actor)
        self._add_log(
            f"【午时开枪】{actor.seat}号【牛仔】扣动扳机，对 {target.seat}号【{target.name}】打出 {charge} 点不可闪避伤害！"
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
        if actor.role != "knight":
            raise GameError("只有【骑士】可以发起骑士决斗。")
        self._can_use_active_skill(actor)
        if actor.knight_skill_used:
            raise GameError("骑士决斗整局限使用一次。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己发起骑士决斗。")
        self._assert_knight_duel_target(actor, target_seat)
        target = self._player_by_seat(target_seat)
        if target.status != "alive":
            raise GameError("只能对存活玩家发起骑士决斗。")

        self._mark_turn_acted(actor)
        actor.knight_skill_used = True
        actor.knight_duel_target_seat = target.seat
        self._reveal_skill_user(actor)

        self._add_log(
            f"【骑士决斗】{actor.seat}号【{actor.name}】（骑士）挑战 {target.seat}号【{target.name}】！决斗结束前，目标只能对骑士或自己出牌/放技能。"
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
        if actor.role != "killer":
            raise GameError("只有【杀手】可以发动暗杀技能。")
        self._can_use_active_skill(actor)
        if actor.killer_skill_used:
            raise GameError("杀手的自爆暗杀技能整局只能使用一次。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己发动暗杀。")
        self._assert_knight_duel_target(actor, target_seat)
        target = self._player_by_seat(target_seat)
        if target.status != "alive":
            raise GameError("目标必须是存活玩家。")

        self._mark_turn_acted(actor)
        actor.killer_skill_used = True
        self._reveal_skill_user(actor)

        dodge_note = "可被【闪】躲避" if self.settings.killer_skill_dodgeable else "不可被【闪】躲避"
        self._add_log(
            f"【技能暴露】{actor.seat}号【{actor.name}】（杀手）自爆身份对 {target.seat}号【{target.name}】造成 1 点伤害并扣除 1 点最大生命值（{dodge_note}）！"
        )
        self._add_feed(
            kind="skill_killer",
            icon="killer",
            badge="暗杀(-1上限)",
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
        if actor.role != "doctor":
            raise GameError("只有【医生】可以发动起死回生。")
        self._can_use_active_skill(actor)
        if actor.doctor_skill_used:
            raise GameError("医生的【起死回生】整局限使用一次。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己使用【起死回生】。")
        self._assert_knight_duel_target(actor, target_seat)
        target = self._player_by_seat(target_seat)
        if target.status not in ("dead", "dying"):
            raise GameError("只能复活已出局或濒死的玩家。")
        if target.anti_heal_turns > 0:
            raise GameError("目标处于【禁疗】状态，当前无法对其发动【起死回生】。")

        self._mark_turn_acted(actor)
        actor.doctor_skill_used = True
        self._reveal_skill_user(actor)
        previous_hp = max(0, target.hp)
        self._revive_target(target, is_peach_card=False)

        self._add_log(
            f"【技能暴露】{actor.seat}号【{actor.name}】（医生）施展【起死回生】，将 {target.seat}号【{target.name}】复活（恢复至 {target.hp}/{target.max_hp} 血，保留原手牌）！"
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
        if actor.role != "detective":
            raise GameError("只有【侦探】可以发动真相大白。")
        self._can_use_active_skill(actor)
        if actor.detective_skill_used:
            raise GameError("侦探的【真相大白】整局限使用一次。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己使用【真相大白】。")
        self._assert_knight_duel_target(actor, target_seat)
        target = self._player_by_seat(target_seat)
        if target.status not in ("alive", "dying"):
            raise GameError("只能对存活或濒死玩家发动【真相大白】。")
        if target.revealed:
            raise GameError("该玩家的身份已经公开。")

        self._mark_turn_acted(actor)
        actor.detective_skill_used = True
        self._reveal_skill_user(actor)
        role_name = ROLES[target.role]["name"]

        self._add_log(
            f"【技能暴露】{actor.seat}号【{actor.name}】（侦探）发动【真相大白】，揭露 {target.seat}号【{target.name}】是【{role_name}】！"
        )
        self._add_feed(
            kind="skill_detective",
            icon="detective",
            badge="真相大白",
            actor=actor,
            target=target,
            detail=role_name,
            accent="blue",
        )
        self._emit_event("skill_detective", {"source_seat": actor.seat, "target_seat": target.seat, "role": target.role})
        self._reveal_player(target, by_detective=actor.seat)
        self._check_win_conditions()

    def _action_skill_assassin(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if actor.role != "assassin":
            raise GameError("只有【刺客】可以发动精准刺杀。")
        self._can_use_active_skill(actor)
        if actor.assassin_skill_used:
            raise GameError("刺客的【精准刺杀】整局限使用一次。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能刺杀自己。")
        self._assert_knight_duel_target(actor, target_seat)
        target = self._player_by_seat(target_seat)
        if target.status != "alive":
            raise GameError("只能刺杀存活玩家。")
        if target.revealed:
            raise GameError("只能猜测尚未公开身份的玩家。")

        guessed_role = str(action.get("guessed_role", "")).strip()
        if guessed_role not in ROLES:
            raise GameError("请选择有效的猜测职业。")

        self._mark_turn_acted(actor)
        actor.assassin_skill_used = True
        self._reveal_skill_user(actor)
        guess_name = ROLES[guessed_role]["name"]

        if target.role == guessed_role:
            if target.hp > 1:
                dmg = target.hp - 1
                self._add_log(
                    f"【精准刺杀命中！】{actor.seat}号【{actor.name}】精准猜中 {target.seat}号【{target.name}】是【{guess_name}】，使其重创掉至 1 血！"
                )
                self._add_feed(
                    kind="skill_assassin",
                    icon="assassin",
                    badge=f"猜中·{guess_name}",
                    actor=actor,
                    target=target,
                    detail="降至1血",
                    accent="red",
                )
                self._emit_event(
                    "skill_assassin_hit",
                    {"source_seat": actor.seat, "target_seat": target.seat, "guessed_role": guessed_role, "lethal": False},
                )
                self._apply_damage(target.seat, dmg, source_seat=actor.seat, allow_self_save=False)
            else:
                self._add_log(
                    f"【精准刺杀毙命！】{actor.seat}号【{actor.name}】精准猜中 1 血的 {target.seat}号【{target.name}】是【{guess_name}】，{'令其进入亡灵濒死！' if target.role == 'undead' else '直接将其秒杀出局！'}"
                )
                self._add_feed(
                    kind="skill_assassin",
                    icon="assassin",
                    badge=f"秒杀·{guess_name}",
                    actor=actor,
                    target=target,
                    detail="直接出局" if target.role != "undead" else "打入濒死",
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
                    force_instant_dead=(target.role != "undead"),
                )
        else:
            self._add_log(
                f"【精准刺杀落空】{actor.seat}号【{actor.name}】（刺客）猜测 {target.seat}号【{target.name}】为【{guess_name}】失败，刺客身份暴露且技能失效！"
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
            self._check_win_conditions()

    def _action_skill_lord(self, actor: PlayerState, action: Dict[str, Any]) -> None:
        if actor.role != "lord":
            raise GameError("只有【领主】可以发动威压封锁。")
        self._can_use_active_skill(actor)
        if actor.lord_skill_used:
            raise GameError("领主的威压封锁整局限使用一次。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能封锁自己。")
        self._assert_knight_duel_target(actor, target_seat)
        target = self._player_by_seat(target_seat)
        if target.status != "alive":
            raise GameError("只能封锁存活玩家。")

        self._mark_turn_acted(actor)
        actor.lord_skill_used = True
        self._reveal_skill_user(actor)

        deferred = (self.current_seat == target.seat and self.current_turn_acted)
        target.lord_seal_source_seat = actor.seat
        if deferred:
            target.sealed_pending = True
            self._add_log(
                f"【威压封锁】{actor.seat}号【{actor.name}】（领主）封锁了 {target.seat}号【{target.name}】（因本回合已行动，将推迟至其下回合生效）！"
            )
            self._add_feed(
                kind="skill_lord",
                icon="lord",
                badge="威压·下轮生效",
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
                f"【威压封锁】{actor.seat}号【{actor.name}】（领主）封锁了 {target.seat}号【{target.name}】！持续至其回合结束前无法抽牌、出牌、防御或自救！"
            )
            self._add_feed(
                kind="skill_lord",
                icon="lord",
                badge="威压封锁",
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
        if actor.role != "reaper":
            raise GameError("只有【死神】可以发动灵魂收割。")
        self._can_use_active_skill(actor)
        if actor.reaper_skill_used:
            raise GameError("死神的灵魂收割整局限使用一次。")

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能收割自己。")
        self._assert_knight_duel_target(actor, target_seat)
        target = self._player_by_seat(target_seat)
        if target.status != "alive" or target.hp != 1:
            raise GameError("死神只能收割当前仅剩 1 滴血的存活玩家。")

        self._mark_turn_acted(actor)
        actor.reaper_skill_used = True
        self._reveal_skill_user(actor)

        if target.role == "undead":
            self._add_log(
                f"【灵魂收割】{actor.seat}号【死神】斩下镰刀！{target.seat}号【亡灵】陷入不灭濒死态！"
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
                f"【灵魂收割】{actor.seat}号【死神】挥舞死神镰刀，强行收割了 1 血的 {target.seat}号【{target.name}】使其彻底出局！"
            )
            self._add_feed(
                kind="skill_reaper",
                icon="reaper",
                badge="灵魂收割",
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
        if actor.role != "madman":
            raise GameError("只有【疯子】可以发动疯狂抽牌。")
        self._can_use_active_skill(actor)
        if actor.madman_cooldown > 0:
            raise GameError(f"疯子的【疯狂抽牌】冷却中（还需等待 {actor.madman_cooldown} 次回合开始）。")

        self._mark_turn_acted(actor)
        actor.madman_cooldown = 2
        self._reveal_skill_user(actor)
        drawn = self._draw_cards(actor, 2)

        self._add_log(
            f"【疯狂抽牌】{actor.seat}号【{actor.name}】（疯子）暴露身份并扣除 1 点生命，疯狂抽取了 {len(drawn)} 张牌！"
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
        if actor.role != "demon":
            raise GameError("只有【恶魔之子】可以发起生死单挑。")
        self._can_use_active_skill(actor)

        target_seat = int(action.get("target_seat", 0))
        if target_seat == actor.seat:
            raise GameError("不能对自己发起单挑。")
        self._assert_knight_duel_target(actor, target_seat)
        target = self._player_by_seat(target_seat)
        if target.status != "alive":
            raise GameError("只能对存活玩家发起生死单挑。")

        self._mark_turn_acted(actor)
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

    def _project_prompt(self, viewer_seat: Optional[int]) -> Optional[Dict[str, Any]]:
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
            faction_id = "third" if p.role == "bounty" and not (is_self or god_view or p.bounty_rogue) else p.faction
            faction_name = FACTION_NAMES.get(faction_id, faction_id)
        elif viewer_known_role:
            role_id = viewer_known_role
            faction_id = ROLES[role_id]["faction"]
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
            (cp for cp in self.players if cp.cowboy_target_seat == p.seat and cp.status == "alive"),
            None,
        )
        dueling_knight = self._active_dueling_knight_for(p)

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
            "lord_reveals_used": p.lord_reveals_used if (is_self or p.revealed or god_view) else 0,
            "lord_skill_used": p.lord_skill_used if (is_self or p.revealed or god_view) else False,
            "mom_passive_used": p.mom_passive_used if (is_self or p.revealed or god_view) else False,
            "cowboy_recover_turns": p.cowboy_recover_turns if (is_self or p.revealed or god_view) else 0,
            "knight_recover_turns": p.knight_recover_turns if (is_self or p.revealed or god_view) else 0,
            "lord_recover_turns": p.lord_recover_turns if (is_self or p.revealed or god_view) else 0,
            "cowboy_skill_used": p.cowboy_skill_used if (is_self or p.revealed or god_view) else False,
            "cowboy_target_seat": p.cowboy_target_seat if (is_self or p.revealed or god_view) else None,
            "cowboy_charge": p.cowboy_charge if (is_self or p.revealed or god_view) else 0,
            "knight_skill_used": p.knight_skill_used if (is_self or p.revealed or god_view) else False,
            "knight_duel_target_seat": p.knight_duel_target_seat,
            "reaper_skill_used": p.reaper_skill_used if (is_self or p.revealed or god_view) else False,
            "doctor_skill_used": p.doctor_skill_used if (is_self or p.revealed or god_view) else False,
            "detective_skill_used": p.detective_skill_used if (is_self or p.revealed or god_view) else False,
            "assassin_skill_used": p.assassin_skill_used if (is_self or p.revealed or god_view) else False,
            "cactus_cooldown": p.cactus_cooldown if (is_self or p.revealed or god_view) else 0,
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
                0 if (p.role == "undead" and p.undead_immortal_revealed) else (p.dying_rounds_left if p.status == "dying" else 0)
            ),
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

        prompt_view = self._project_prompt(viewer.seat)

        projected_events: List[Dict[str, Any]] = []
        for evt in self.events[-20:]:
            if evt.get("type") == "bounty_contract" and evt.get("seat") != viewer.seat:
                continue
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

        prompt_view = self._project_prompt(None)

        projected_events: List[Dict[str, Any]] = []
        for evt in self.events[-20:]:
            if evt.get("type") == "bounty_contract":
                continue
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

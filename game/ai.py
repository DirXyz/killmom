"""Heuristic AI driver for bot players."""

from __future__ import annotations

import random
from typing import Any, Dict, List, Optional, Tuple

from .constants import ROLES, RPS_CHOICES
from .engine import GameEngine, PlayerState


def _known_role_for(bot: PlayerState, seat: int, engine: GameEngine) -> Optional[str]:
    target = engine._player_by_seat(seat)
    if target.revealed:
        return target.role
    return bot.known_roles.get(seat)


def _is_teammate(bot: PlayerState, role: Optional[str]) -> bool:
    if not role:
        return False
    return ROLES[role]["faction"] == bot.faction and bot.faction != "demon"


def _is_enemy(bot: PlayerState, role: Optional[str]) -> bool:
    if not role:
        return False
    if bot.faction == "demon":
        return True
    return ROLES[role]["faction"] != bot.faction


def _pick_attack_target(bot: PlayerState, engine: GameEngine, rng: random.Random) -> Optional[int]:
    alive_others = [p for p in engine.players if p.status == "alive" and p.seat != bot.seat]
    if not alive_others:
        return None

    # Demon avoids killing Mom while Killer or Lord is still alive
    if bot.faction == "demon":
        killer_alive = any(
            p.role in ("killer", "lord") and p.status == "alive" for p in engine.players
        )
        non_mom = []
        for p in alive_others:
            r = _known_role_for(bot, p.seat, engine)
            if r != "mom":
                non_mom.append(p)
        if killer_alive and non_mom:
            alive_others = non_mom

    # Killer / Lord strongly prioritize known Mom
    if bot.faction == "killer":
        for p in alive_others:
            if _known_role_for(bot, p.seat, engine) == "mom":
                return p.seat

    known_enemies = [
        p for p in alive_others if _is_enemy(bot, _known_role_for(bot, p.seat, engine))
    ]
    if known_enemies:
        known_enemies.sort(key=lambda p: p.hp)
        return known_enemies[0].seat

    unknowns = [p for p in alive_others if _known_role_for(bot, p.seat, engine) is None]
    if unknowns:
        return rng.choice(unknowns).seat

    # Last resort: any alive other (should rarely happen unless only teammates left)
    non_teammates = [
        p for p in alive_others if not _is_teammate(bot, _known_role_for(bot, p.seat, engine))
    ]
    if non_teammates:
        return rng.choice(non_teammates).seat
    return None


def find_pending_bot_action(
    engine: GameEngine, rng: Optional[random.Random] = None
) -> Optional[Tuple[str, Dict[str, Any]]]:
    rng = rng or engine.rng

    if engine.phase == "game_over":
        return None

    if engine.phase == "peeking":
        for p in engine.players:
            if p.is_bot and p.peeked_target is None:
                choices = [other.seat for other in engine.players if other.seat != p.seat]
                return p.player_id, {"type": "peek", "target_seat": rng.choice(choices)}
        return None

    prompt = engine.active_prompt
    if prompt is not None:
        ptype = prompt["type"]
        if ptype == "dodge":
            target = engine._player_by_seat(prompt["target_seat"])
            if target.is_bot:
                return target.player_id, {"type": "respond_dodge", "use_dodge": True}
            return None

        if ptype == "self_save":
            target = engine._player_by_seat(prompt["target_seat"])
            if target.is_bot:
                return target.player_id, {"type": "respond_self_save", "use_peach": True}
            return None

        if ptype == "lord_reveal":
            actor = engine._player_by_seat(prompt["actor_seat"])
            if actor.is_bot:
                candidates = prompt["candidates"]
                for c in candidates:
                    if _known_role_for(actor, c, engine) == "mom":
                        return actor.player_id, {"type": "respond_lord_reveal", "target_seat": c}
                return actor.player_id, {"type": "respond_lord_reveal", "target_seat": rng.choice(candidates)}
            return None

        if ptype == "duel":
            for seat in (prompt["challenger_seat"], prompt["target_seat"]):
                p = engine._player_by_seat(seat)
                if p.is_bot and seat not in prompt["choices"]:
                    return p.player_id, {"type": "respond_duel", "choice": rng.choice(RPS_CHOICES)}
            return None

        return None

    # Active turn
    cur = engine._player_by_seat(engine.current_seat)
    if not cur.is_bot or cur.status != "alive":
        return None

    if engine.sub_phase == "draw":
        if engine.draws_remaining > 0 and len(cur.hand) < engine.settings.max_hand_size + 2:
            return cur.player_id, {"type": "draw_card"}
        return cur.player_id, {"type": "finish_draw"}

    if engine.sub_phase == "discard":
        needed = len(cur.hand) - engine.settings.max_hand_size
        priority = {"strike": 1, "slash": 2, "dodge": 3, "peach": 4}
        sorted_cards = sorted(cur.hand, key=lambda c: priority.get(c["type"], 0))
        return cur.player_id, {
            "type": "discard",
            "card_ids": [c["id"] for c in sorted_cards[:needed]],
        }

    if engine.sub_phase != "action":
        return None

    # 1. Revive dying teammate with Peach
    peach = next((c for c in cur.hand if c["type"] == "peach"), None)
    if peach:
        dying_players = [p for p in engine.players if p.status == "dying"]
        for dp in dying_players:
            r = _known_role_for(cur, dp.seat, engine)
            if _is_teammate(cur, r):
                return cur.player_id, {
                    "type": "play_peach_revive",
                    "card_id": peach["id"],
                    "target_seat": dp.seat,
                }
        # Heal known injured teammate (prioritize Mom) or self
        teammates_injured = [
            p for p in engine.players
            if p.seat != cur.seat and p.status == "alive" and p.hp < engine.settings.initial_hp
            and _is_teammate(cur, _known_role_for(cur, p.seat, engine))
        ]
        if teammates_injured:
            teammates_injured.sort(
                key=lambda p: (0 if _known_role_for(cur, p.seat, engine) == "mom" else 1, p.hp)
            )
            return cur.player_id, {
                "type": "play_peach_heal",
                "card_id": peach["id"],
                "target_seat": teammates_injured[0].seat,
            }
        if cur.hp < engine.settings.initial_hp:
            return cur.player_id, {"type": "play_peach_heal", "card_id": peach["id"]}

    # 2. Role skills (during own turn)
    if cur.role == "guard" and cur.hp >= 2:
        for p in engine.players:
            if p.seat != cur.seat and p.status == "alive":
                if _known_role_for(cur, p.seat, engine) == "mom" and p.hp <= 2:
                    return cur.player_id, {"type": "skill_guard", "target_seat": p.seat, "amount": 1}

    if cur.role == "loyalist" and cur.hp <= 1:
        neighbors = engine._nearest_alive_neighbors(cur.seat)
        if neighbors and not any(_known_role_for(cur, s, engine) == "mom" for s in neighbors):
            if any(_is_enemy(cur, _known_role_for(cur, s, engine)) for s in neighbors):
                return cur.player_id, {"type": "skill_loyalist"}

    if cur.role == "killer" and not cur.killer_skill_used:
        target_seat = _pick_attack_target(cur, engine, rng)
        if target_seat is not None:
            known_t = _known_role_for(cur, target_seat, engine)
            if known_t == "mom" or (cur.hp <= 2 and rng.random() < 0.6):
                return cur.player_id, {"type": "skill_killer", "target_seat": target_seat}

    if cur.role == "demon" and rng.random() < 0.35:
        target_seat = _pick_attack_target(cur, engine, rng)
        if target_seat is not None:
            return cur.player_id, {"type": "skill_demon", "target_seat": target_seat}

    # 3. Attack with Slash or Strike
    if engine.attacks_used_this_turn < 1:
        slash = next((c for c in cur.hand if c["type"] == "slash"), None)
        strike = next((c for c in cur.hand if c["type"] == "strike"), None)
        if slash or strike:
            target_seat = _pick_attack_target(cur, engine, rng)
            if target_seat is not None:
                if slash:
                    return cur.player_id, {
                        "type": "play_slash",
                        "card_id": slash["id"],
                        "target_seat": target_seat,
                    }
                return cur.player_id, {
                    "type": "play_strike",
                    "card_id": strike["id"],
                    "target_seat": target_seat,
                }

    return cur.player_id, {"type": "end_turn"}

"""Heuristic AI driver supporting all 25 roles, 21 cards, and 4~15 player counts."""

from __future__ import annotations

import random
from typing import Any, Dict, List, Optional, Tuple

from .constants import INDEPENDENT_WIN_FACTIONS, ROLES, RPS_CHOICES
from .engine import GameEngine, PlayerState


def _known_role_for(bot: PlayerState, seat: int, engine: GameEngine) -> Optional[str]:
    target = engine._player_by_seat(seat)
    if target.revealed:
        return target.role
    return bot.known_roles.get(seat)


def _known_faction_for(bot: PlayerState, seat: int, engine: GameEngine) -> Optional[str]:
    target = engine._player_by_seat(seat)
    if target.charmed_to_killer:
        return "killer"
    if target.charmed_to_echo:
        return "echo"
    if target.revealed:
        if target.role == "bounty" and not target.bounty_rogue:
            return "third"
        return target.faction
    role = bot.known_roles.get(seat)
    return ROLES[role]["faction"] if role else None


def _is_solo_faction(faction: str) -> bool:
    return faction in INDEPENDENT_WIN_FACTIONS


def _is_teammate(bot: PlayerState, role_or_faction: Optional[str], engine: Optional[GameEngine] = None, seat: Optional[int] = None) -> bool:
    if seat is not None and engine is not None:
        fac = _known_faction_for(bot, seat, engine)
        if not fac:
            return False
        if bot.faction == "echo":
            return fac == "echo"
        if _is_solo_faction(bot.faction):
            return False
        return fac == bot.faction
    if not role_or_faction:
        return False
    fac = ROLES[role_or_faction]["faction"] if role_or_faction in ROLES else role_or_faction
    if bot.faction == "echo":
        return fac == "echo"
    if _is_solo_faction(bot.faction):
        return False
    return fac == bot.faction


def _is_enemy(bot: PlayerState, role_or_faction: Optional[str], engine: Optional[GameEngine] = None, seat: Optional[int] = None) -> bool:
    if seat is not None and engine is not None:
        fac = _known_faction_for(bot, seat, engine)
        if not fac:
            return False
        if bot.faction == "echo":
            return fac != "echo"
        if _is_solo_faction(bot.faction):
            return True
        return fac != bot.faction
    if not role_or_faction:
        return False
    fac = ROLES[role_or_faction]["faction"] if role_or_faction in ROLES else role_or_faction
    if bot.faction == "echo":
        return fac != "echo"
    if _is_solo_faction(bot.faction):
        return True
    return fac != bot.faction


def _apply_knight_duel_filter(
    bot: PlayerState, candidates: List[PlayerState], engine: GameEngine
) -> List[PlayerState]:
    knight = engine._active_dueling_knight_for(bot)
    filtered = candidates if knight is None else [p for p in candidates if p.seat == knight.seat or p.seat == bot.seat]
    return [p for p in filtered if p.seat == bot.seat or not engine._is_ghost_void(p)]


def _apply_emperor_filter(
    bot: PlayerState, candidates: List[PlayerState], engine: GameEngine
) -> List[PlayerState]:
    return [
        p
        for p in candidates
        if p.seat == bot.seat or not engine._is_emperor_warded(p)
    ]


def _pick_attack_target(
    bot: PlayerState,
    engine: GameEngine,
    rng: random.Random,
    include_dying_undead: bool = False,
    exclude_emperor_ward: bool = False,
) -> Optional[int]:
    others = [
        p
        for p in engine.players
        if p.seat != bot.seat
        and (
            p.status == "alive"
            or (include_dying_undead and p.status == "dying" and engine._has_skill(p, "undead") and p.undead_immortal_revealed)
        )
    ]
    others = _apply_knight_duel_filter(bot, others, engine)
    if exclude_emperor_ward:
        others = _apply_emperor_filter(bot, others, engine)
    if not others:
        return None

    # Dying undead enemy kill target
    if include_dying_undead:
        dying_undead = [
            p
            for p in others
            if p.status == "dying"
            and engine._has_skill(p, "undead")
            and p.undead_immortal_revealed
            and _is_enemy(bot, None, engine, p.seat)
        ]
        if dying_undead:
            return dying_undead[0].seat

    alive_others = [p for p in others if p.status == "alive"]
    if not alive_others:
        return None

    # Independent solo avoids killing Mom while Killer faction still alive (using only visible knowledge)
    if _is_solo_faction(bot.faction):
        killer_alive = any(
            p.seat != bot.seat
            and p.status == "alive"
            and (_known_faction_for(bot, p.seat, engine) in ("killer", None))
            for p in engine.players
        )
        non_mom = [
            p for p in alive_others if _known_role_for(bot, p.seat, engine) != "mom"
        ]
        if killer_alive and non_mom:
            alive_others = non_mom

    # Killer faction strongly prioritizes known Mom
    if bot.faction == "killer":
        for p in alive_others:
            if _known_role_for(bot, p.seat, engine) == "mom":
                return p.seat

    known_enemies = [
        p for p in alive_others if _is_enemy(bot, None, engine, p.seat)
    ]
    if known_enemies:
        known_enemies.sort(key=lambda p: p.hp)
        return known_enemies[0].seat

    unknowns = [p for p in alive_others if _known_faction_for(bot, p.seat, engine) is None]
    if unknowns:
        return rng.choice(unknowns).seat

    non_teammates = [
        p for p in alive_others if not _is_teammate(bot, None, engine, p.seat)
    ]
    if non_teammates:
        return rng.choice(non_teammates).seat
    return None


def _pick_hand_disrupt_target(
    bot: PlayerState, engine: GameEngine, rng: random.Random
) -> Optional[int]:
    candidates = [
        p
        for p in engine.players
        if p.seat != bot.seat and p.status in ("alive", "dying") and len(p.hand) > 0
    ]
    candidates = _apply_emperor_filter(bot, _apply_knight_duel_filter(bot, candidates, engine), engine)
    if not candidates:
        return None
    enemies = [
        p for p in candidates if _is_enemy(bot, None, engine, p.seat)
    ]
    if enemies:
        return rng.choice(enemies).seat
    unknowns = [p for p in candidates if _known_faction_for(bot, p.seat, engine) is None]
    if unknowns:
        return rng.choice(unknowns).seat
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
                if prompt.get("can_cactus") and (prompt.get("amount", 1) >= target.hp or rng.random() < 0.75):
                    return target.player_id, {"type": "respond_dodge", "response_mode": "cactus"}
                if prompt.get("can_dodge"):
                    return target.player_id, {"type": "respond_dodge", "response_mode": "dodge"}
                if prompt.get("can_nullify"):
                    return target.player_id, {"type": "respond_dodge", "response_mode": "nullify"}
                return target.player_id, {"type": "respond_dodge", "response_mode": "pass"}
            return None

        if ptype == "borrow_arrows":
            target = engine._player_by_seat(prompt["target_seat"])
            if target.is_bot:
                return target.player_id, {"type": "respond_borrow_arrows", "use_card": True}
            return None

        if ptype == "damage_react":
            target = engine._player_by_seat(prompt["target_seat"])
            if target.is_bot:
                if prompt.get("can_cactus") and (prompt.get("amount", 1) >= target.hp or rng.random() < 0.75):
                    return target.player_id, {"type": "respond_damage_react", "response_mode": "cactus"}
                if prompt.get("can_nullify"):
                    return target.player_id, {"type": "respond_damage_react", "response_mode": "nullify"}
                return target.player_id, {"type": "respond_damage_react", "response_mode": "pass"}
            return None

        if ptype == "nullify_trick":
            target = engine._player_by_seat(prompt["target_seat"])
            if target.is_bot:
                return target.player_id, {"type": "respond_nullify_trick", "use_nullify": True}
            return None

        if ptype == "pick_target_card":
            actor = engine._player_by_seat(prompt["actor_seat"])
            if actor.is_bot:
                card_rank = {
                    "peach": 100,
                    "nullify": 90,
                    "slash": 85,
                    "ex_nihilo": 80,
                    "harvest": 75,
                    "crossbow": 70,
                    "wine": 65,
                    "dodge": 60,
                    "duel": 55,
                    "steal": 52,
                    "borrow_arrows": 50,
                    "strike": 48,
                    "swap_hand": 45,
                    "dismantle": 40,
                }
                hand = prompt.get("target_hand") or []
                if hand:
                    best = max(hand, key=lambda c: card_rank.get(c["type"], 10))
                    return actor.player_id, {"type": "respond_pick_target_card", "card_id": best["id"]}
            return None

        if ptype == "card_duel_turn":
            responder = engine._player_by_seat(prompt["responder_seat"])
            if responder.is_bot:
                strike = next((c for c in responder.hand if c["type"] == "strike"), None)
                use_strike = bool(strike and not responder.sealed_active)
                payload: Dict[str, Any] = {"type": "respond_card_duel", "use_strike": use_strike}
                if use_strike and strike:
                    payload["card_id"] = strike["id"]
                return responder.player_id, payload
            return None

        if ptype == "harvest_pick":
            picker = engine._player_by_seat(prompt["picker_seat"])
            if picker.is_bot:
                card_rank = {
                    "peach": 100,
                    "nullify": 90,
                    "ex_nihilo": 85,
                    "slash": 80,
                    "harvest": 75,
                    "dodge": 70,
                    "strike": 65,
                    "wine": 60,
                    "duel": 55,
                    "steal": 52,
                    "crossbow": 50,
                    "miracle_heal": 48,
                }
                pool = prompt.get("pool") or []
                if pool:
                    best = max(pool, key=lambda c: card_rank.get(c["type"], 15))
                    return picker.player_id, {"type": "respond_harvest_pick", "card_id": best["id"]}
            return None

        if ptype == "aoe_respond":
            target = engine._player_by_seat(prompt["target_seat"])
            if target.is_bot:
                if prompt.get("can_cactus") and (target.hp <= 2 or rng.random() < 0.7):
                    return target.player_id, {"type": "respond_aoe", "response_mode": "cactus"}
                if prompt.get("can_card"):
                    return target.player_id, {"type": "respond_aoe", "response_mode": "card"}
                if prompt.get("can_nullify"):
                    return target.player_id, {"type": "respond_aoe", "response_mode": "nullify"}
                return target.player_id, {"type": "respond_aoe", "response_mode": "pass"}
            return None

        if ptype == "self_save":
            target = engine._player_by_seat(prompt["target_seat"])
            if target.is_bot:
                return target.player_id, {
                    "type": "respond_self_save",
                    "use_peach": True,
                }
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
    if not cur.is_bot or not engine._can_take_turn(cur):
        return None

    # Immortal dying Undead AI: draw normally, only use Peach/Purify on others, discard & end turn
    if engine._is_immortal_undead_dying(cur):
        if engine.sub_phase == "draw":
            if engine.draws_remaining > 0 and len(cur.hand) < engine.settings.max_hand_size + 2:
                return cur.player_id, {"type": "draw_card"}
            return cur.player_id, {"type": "finish_draw"}
        if engine.sub_phase == "discard":
            needed = len(cur.hand) - engine.settings.max_hand_size
            return cur.player_id, {"type": "discard", "card_ids": [c["id"] for c in cur.hand[:needed]]}
        if engine.sub_phase == "action":
            purify = next((c for c in cur.hand if c["type"] == "purify"), None)
            if purify:
                dying_miracle = _apply_knight_duel_filter(
                    cur,
                    [
                        p for p in engine.players
                        if p.seat != cur.seat
                        and p.status == "dying"
                        and p.miracle_heal_buff
                        and _is_teammate(cur, _known_role_for(cur, p.seat, engine), engine, p.seat)
                    ],
                    engine,
                )
                if dying_miracle:
                    return cur.player_id, {"type": "play_purify", "card_id": purify["id"], "target_seat": dying_miracle[0].seat}
            peach = next((c for c in cur.hand if c["type"] == "peach"), None)
            if peach and engine._has_skill(cur, "undead"):
                return cur.player_id, {"type": "play_peach_revive", "card_id": peach["id"], "target_seat": cur.seat}
            if engine._has_skill(cur, "undead"):
                wine = next((c for c in cur.hand if c["type"] == "wine"), None)
                if wine:
                    return cur.player_id, {"type": "play_wine", "card_id": wine["id"]}
            if peach:
                dying_mates = _apply_knight_duel_filter(
                    cur,
                    [p for p in engine.players if p.seat != cur.seat and p.status == "dying" and _is_teammate(cur, _known_role_for(cur, p.seat, engine), engine, p.seat)],
                    engine,
                )
                if dying_mates:
                    return cur.player_id, {"type": "play_peach_revive", "card_id": peach["id"], "target_seat": dying_mates[0].seat}
                injured_mates = _apply_knight_duel_filter(
                    cur,
                    [p for p in engine.players if p.seat != cur.seat and p.status == "alive" and p.hp < p.max_hp and (p.anti_heal_turns == 0 or p.poison_revealed) and _is_teammate(cur, _known_role_for(cur, p.seat, engine), engine, p.seat)],
                    engine,
                )
                if injured_mates:
                    return cur.player_id, {"type": "play_peach_heal", "card_id": peach["id"], "target_seat": injured_mates[0].seat}
            return cur.player_id, {"type": "end_turn"}

    if cur.sealed_active:
        if engine.sub_phase == "action" and engine._has_skill(cur, "ghost") and (
            engine._is_copying_echo(cur, "ghost") or (not cur.ghost_skill_used and cur.ghost_cooldown == 0)
        ):
            return cur.player_id, {"type": "skill_ghost"}
        if engine.sub_phase == "action" and engine.settings.purify_cleans_skills:
            purify = next((c for c in cur.hand if c["type"] == "purify"), None)
            if purify:
                return cur.player_id, {"type": "play_purify", "card_id": purify["id"], "target_seat": cur.seat}
        if engine.sub_phase == "discard":
            needed = len(cur.hand) - engine.settings.max_hand_size
            return cur.player_id, {
                "type": "discard",
                "card_ids": [c["id"] for c in cur.hand[:needed]],
            }
        return cur.player_id, {"type": "end_turn"}

    # Cowboy charging restricts draw & play
    if engine._has_skill(cur, "cowboy") and cur.cowboy_target_seat is not None:
        if engine.sub_phase == "discard":
            needed = len(cur.hand) - engine.settings.max_hand_size
            return cur.player_id, {
                "type": "discard",
                "card_ids": [c["id"] for c in cur.hand[:needed]],
            }
        tgt = engine._player_by_seat(cur.cowboy_target_seat)
        if tgt.status != "alive":
            return cur.player_id, {"type": "end_turn"}
        if cur.cowboy_charge >= tgt.hp or cur.hp <= 1 or cur.cowboy_charge >= 2:
            return cur.player_id, {"type": "skill_cowboy_fire"}
        return cur.player_id, {"type": "end_turn"}

    if engine.sub_phase == "draw":
        if engine.draws_remaining > 0 and len(cur.hand) < engine.settings.max_hand_size + 2:
            return cur.player_id, {"type": "draw_card"}
        return cur.player_id, {"type": "finish_draw"}

    if engine.sub_phase == "discard":
        needed = len(cur.hand) - engine.settings.max_hand_size
        priority = {
            "dismantle": 1,
            "steal": 1,
            "savage_assault": 1,
            "arrow_barrage": 1,
            "anti_heal": 1,
            "poison": 1,
            "chaos": 1,
            "purify": 1,
            "duel": 2,
            "harvest": 2,
            "miracle_heal": 2,
            "peach_garden": 2,
            "imperial_edict": 2,
            "swap_hand": 2,
            "ex_nihilo": 2,
            "strike": 3,
            "wine": 3,
            "crossbow": 3,
            "slash": 3,
            "borrow_arrows": 4,
            "dodge": 4,
            "nullify": 5,
            "peach": 6,
        }
        sorted_cards = sorted(cur.hand, key=lambda c: priority.get(c["type"], 0))
        return cur.player_id, {
            "type": "discard",
            "card_ids": [c["id"] for c in sorted_cards[:needed]],
        }

    if engine.sub_phase != "action":
        return None

    # 0. Purify visible debuffs or revive miracle_heal teammate & Ex Nihilo draw immediately
    purify = next((c for c in cur.hand if c["type"] == "purify"), None)
    if purify:
        dying_miracle_mates = _apply_knight_duel_filter(
            cur,
            [
                p
                for p in engine.players
                if p.status == "dying"
                and p.miracle_heal_buff
                and _is_teammate(cur, _known_role_for(cur, p.seat, engine), engine, p.seat)
            ],
            engine,
        )
        if dying_miracle_mates:
            return cur.player_id, {"type": "play_purify", "card_id": purify["id"], "target_seat": dying_miracle_mates[0].seat}
        if cur.anti_heal_turns > 0 or cur.poison_revealed:
            return cur.player_id, {"type": "play_purify", "card_id": purify["id"], "target_seat": cur.seat}

    ex_nihilo = next((c for c in cur.hand if c["type"] == "ex_nihilo"), None)
    if ex_nihilo:
        return cur.player_id, {"type": "play_ex_nihilo", "card_id": ex_nihilo["id"]}

    harvest = next((c for c in cur.hand if c["type"] == "harvest"), None)
    if harvest:
        return cur.player_id, {"type": "play_harvest", "card_id": harvest["id"]}

    # 1. Revive or Heal teammates (or self) with Peach / Miracle Heal / Peach Garden
    miracle = next((c for c in cur.hand if c["type"] == "miracle_heal"), None)
    if miracle:
        m_cands = _apply_knight_duel_filter(
            cur,
            [p for p in engine.players if p.status in ("alive", "dying") and not p.miracle_heal_buff],
            engine,
        )
        m_team = [p for p in m_cands if p.seat == cur.seat or _is_teammate(cur, _known_role_for(cur, p.seat, engine), engine, p.seat)]
        if m_team and any(p.hp < p.max_hp or p.status == "dying" for p in m_team):
            m_team.sort(key=lambda p: p.hp)
            return cur.player_id, {"type": "play_miracle_heal", "card_id": miracle["id"], "target_seat": m_team[0].seat}

    peach_garden = next((c for c in cur.hand if c["type"] == "peach_garden"), None)
    if peach_garden:
        pg_neighbors = engine._nearest_alive_neighbors(cur.seat)
        duel_k = engine._active_dueling_knight_for(cur)
        if not (duel_k and any(n != duel_k.seat for n in pg_neighbors)):
            if cur.hp < cur.max_hp and cur.anti_heal_turns == 0:
                return cur.player_id, {"type": "play_peach_garden", "card_id": peach_garden["id"]}

    peach = next((c for c in cur.hand if c["type"] == "peach"), None)
    if peach:
        dying_players = _apply_knight_duel_filter(
            cur,
            [p for p in engine.players if p.status == "dying"],
            engine,
        )
        for dp in dying_players:
            r = _known_role_for(cur, dp.seat, engine)
            if _is_teammate(cur, r, engine, dp.seat):
                return cur.player_id, {
                    "type": "play_peach_revive",
                    "card_id": peach["id"],
                    "target_seat": dp.seat,
                }
        teammates_injured = _apply_knight_duel_filter(
            cur,
            [
                p
                for p in engine.players
                if p.seat != cur.seat
                and p.status == "alive"
                and p.hp < p.max_hp
                and (p.anti_heal_turns == 0 or p.poison_revealed)
                and _is_teammate(cur, _known_role_for(cur, p.seat, engine), engine, p.seat)
            ],
            engine,
        )
        if teammates_injured:
            teammates_injured.sort(
                key=lambda p: (0 if _known_role_for(cur, p.seat, engine) == "mom" else 1, p.hp)
            )
            return cur.player_id, {
                "type": "play_peach_heal",
                "card_id": peach["id"],
                "target_seat": teammates_injured[0].seat,
            }
        if cur.hp < cur.max_hp and (cur.anti_heal_turns == 0 or cur.poison_revealed):
            return cur.player_id, {"type": "play_peach_heal", "card_id": peach["id"]}

    # 2. Disrupt, Trick Cards & Sabotage
    swap_hand = next((c for c in cur.hand if c["type"] == "swap_hand"), None)
    if swap_hand:
        swap_cands = _apply_emperor_filter(
            cur,
            _apply_knight_duel_filter(
                cur,
                [
                    p
                    for p in engine.players
                    if p.seat != cur.seat
                    and p.status in ("alive", "dying")
                    and len(p.hand) > len(cur.hand)
                    and not _is_teammate(cur, _known_role_for(cur, p.seat, engine), engine, p.seat)
                ],
                engine,
            ),
            engine,
        )
        if swap_cands:
            swap_cands.sort(key=lambda p: -len(p.hand))
            return cur.player_id, {"type": "play_swap_hand", "card_id": swap_hand["id"], "target_seat": swap_cands[0].seat}

    steal = next((c for c in cur.hand if c["type"] == "steal"), None)
    if steal:
        t_seat = _pick_hand_disrupt_target(cur, engine, rng)
        if t_seat is not None:
            return cur.player_id, {"type": "play_steal", "card_id": steal["id"], "target_seat": t_seat}

    dismantle = next((c for c in cur.hand if c["type"] == "dismantle"), None)
    if dismantle:
        t_seat = _pick_hand_disrupt_target(cur, engine, rng)
        if t_seat is not None:
            return cur.player_id, {"type": "play_dismantle", "card_id": dismantle["id"], "target_seat": t_seat}

    duel_card = next((c for c in cur.hand if c["type"] == "duel"), None)
    if duel_card and not engine._is_ghost_void(cur):
        own_strikes = sum(1 for c in cur.hand if c["type"] == "strike")
        if own_strikes >= 1:
            t_seat = _pick_attack_target(cur, engine, rng)
            if t_seat is not None:
                return cur.player_id, {"type": "play_duel", "card_id": duel_card["id"], "target_seat": t_seat}

    anti_heal = next((c for c in cur.hand if c["type"] == "anti_heal"), None)
    if anti_heal:
        t_seat = _pick_attack_target(cur, engine, rng, exclude_emperor_ward=True)
        if t_seat is not None and engine._player_by_seat(t_seat).anti_heal_turns == 0:
            return cur.player_id, {"type": "play_anti_heal", "card_id": anti_heal["id"], "target_seat": t_seat}

    poison = next((c for c in cur.hand if c["type"] == "poison"), None)
    if poison:
        t_seat = _pick_attack_target(cur, engine, rng, exclude_emperor_ward=True)
        if t_seat is not None:
            return cur.player_id, {"type": "play_poison", "card_id": poison["id"], "target_seat": t_seat}

    chaos = next((c for c in cur.hand if c["type"] == "chaos"), None)
    if chaos:
        t_seat = _pick_attack_target(cur, engine, rng, exclude_emperor_ward=True)
        if t_seat is not None:
            return cur.player_id, {"type": "play_chaos", "card_id": chaos["id"], "target_seat": t_seat}

    # 2b. AOE & Edict Trick Cards (not usable while locked in Knight Duel; damage AOEs blocked in Ghost Void)
    if engine._active_dueling_knight_for(cur) is None:
        edict = next((c for c in cur.hand if c["type"] == "imperial_edict"), None)
        if edict:
            mode = "draw_all" if len(cur.hand) <= 2 else "anti_heal_others"
            return cur.player_id, {"type": "play_imperial_edict", "card_id": edict["id"], "mode": mode}
        if not engine._is_ghost_void(cur):
            savage = next((c for c in cur.hand if c["type"] == "savage_assault"), None)
            if savage:
                return cur.player_id, {"type": "play_savage_assault", "card_id": savage["id"]}
            arrow = next((c for c in cur.hand if c["type"] == "arrow_barrage"), None)
            if arrow:
                return cur.player_id, {"type": "play_arrow_barrage", "card_id": arrow["id"]}

    # 3. Role active skills (respecting Echo's active copied role cleanly)
    eff_role = engine._effective_skill_role(cur)
    is_echo_copy = cur.role == "echo" and cur.echo_copied_role is not None

    if eff_role == "echo" and not cur.echo_skill_used and cur.echo_cooldown == 0:
        copy_cands = _apply_emperor_filter(
            cur,
            _apply_knight_duel_filter(
                cur,
                [
                    p
                    for p in engine.players
                    if p.seat != cur.seat
                    and p.status == "alive"
                    and _known_role_for(cur, p.seat, engine) not in ("bounty", "trickster", "echo")
                ],
                engine,
            ),
            engine,
        )
        if copy_cands and (cur.hp <= 2 or rng.random() < 0.55):
            return cur.player_id, {"type": "skill_echo", "target_seat": rng.choice(copy_cands).seat}

    if eff_role == "ghost" and (is_echo_copy or (not cur.ghost_skill_used and cur.ghost_cooldown == 0 and cur.ghost_void_turns == 0)):
        has_debuff = (
            cur.anti_heal_turns > 0
            or cur.poison_revealed
            or cur.sealed_active
            or any(p.vampire_mark_target_seat == cur.seat for p in engine.players)
            or any(p.cowboy_target_seat == cur.seat for p in engine.players)
            or any(p.knight_duel_target_seat == cur.seat for p in engine.players)
        )
        if has_debuff or cur.hp <= 2:
            return cur.player_id, {"type": "skill_ghost"}

    if eff_role == "vampire" and cur.vampire_mark_target_seat is None and (
        is_echo_copy or (not cur.vampire_skill_used and cur.vampire_cooldown == 0)
    ):
        t_seat = _pick_attack_target(cur, engine, rng)
        if t_seat is not None:
            return cur.player_id, {"type": "skill_vampire", "target_seat": t_seat}

    if eff_role == "succubus" and (is_echo_copy or (not cur.succubus_skill_used and cur.succubus_cooldown == 0)):
        s_cands = _apply_emperor_filter(
            cur,
            _apply_knight_duel_filter(
                cur,
                [
                    p
                    for p in engine.players
                    if p.seat != cur.seat
                    and ((p.status == "alive" and p.hp == 1) or p.status == "dying")
                    and not (p.role == "mom" and p.revealed)
                ],
                engine,
            ),
            engine,
        )
        if s_cands:
            non_teammate_cands = [p for p in s_cands if not _is_teammate(cur, None, engine, p.seat)]
            dying_mate_cands = [p for p in s_cands if p.status == "dying"]
            chosen_s = non_teammate_cands[0] if non_teammate_cands else (dying_mate_cands[0] if dying_mate_cands else None)
            if chosen_s is not None:
                return cur.player_id, {"type": "skill_succubus", "target_seat": chosen_s.seat}

    if eff_role == "thief" and (is_echo_copy or (not cur.thief_skill_used and cur.thief_cooldown == 0)):
        th_cands = _apply_emperor_filter(
            cur,
            _apply_knight_duel_filter(
                cur,
                [p for p in engine.players if p.seat != cur.seat and len(p.hand) > 0],
                engine,
            ),
            engine,
        )
        non_mate_th = [p for p in th_cands if not _is_teammate(cur, None, engine, p.seat)]
        if non_mate_th:
            non_mate_th.sort(key=lambda p: -len(p.hand))
            if len(non_mate_th[0].hand) >= 2 or rng.random() < 0.5:
                return cur.player_id, {"type": "skill_thief", "target_seat": non_mate_th[0].seat}

    if eff_role == "bishop" and (is_echo_copy or (not cur.bishop_skill_used and cur.bishop_cooldown == 0 and cur.bishop_effect_target_seat is None)):
        b_cands = _apply_knight_duel_filter(
            cur,
            [p for p in engine.players if p.status == "alive"],
            engine,
        )
        b_team = [p for p in b_cands if p.seat == cur.seat or _is_teammate(cur, None, engine, p.seat)]
        if b_team:
            b_team.sort(key=lambda p: (0 if _known_role_for(cur, p.seat, engine) == "mom" else 1, p.hp))
            return cur.player_id, {"type": "skill_bishop", "target_seat": b_team[0].seat}

    if eff_role == "emperor" and (
        is_echo_copy or (not cur.emperor_skill_used and cur.emperor_cooldown == 0 and cur.emperor_ward_turns == 0)
    ):
        has_emp_debuff = cur.anti_heal_turns > 0 or cur.poison_revealed
        if has_emp_debuff or cur.hp <= 2 or rng.random() < 0.4:
            return cur.player_id, {"type": "skill_emperor"}

    if eff_role == "alchemist" and (
        is_echo_copy or (cur.alchemist_charges > 0 and cur.alchemist_last_used_seq != engine._turn_sequence)
    ) and len(cur.hand) >= 2:
        low_cards = [c for c in cur.hand if c["type"] in ("anti_heal", "poison", "chaos", "dismantle")][:2]
        if not low_cards and len(cur.hand) >= 3 and rng.random() < 0.35:
            low_cards = cur.hand[:2]
        if low_cards:
            return cur.player_id, {"type": "skill_alchemist", "card_ids": [c["id"] for c in low_cards]}

    if eff_role == "madman" and (is_echo_copy or (not cur.madman_skill_used and cur.madman_cooldown == 0)):
        if cur.hp >= 2 or any(c["type"] in ("peach", "wine") for c in cur.hand):
            return cur.player_id, {"type": "skill_madman"}

    if eff_role == "doctor" and (is_echo_copy or (not cur.doctor_skill_used and cur.doctor_cooldown == 0)):
        rev_candidates = _apply_knight_duel_filter(
            cur,
            [p for p in engine.players if p.seat != cur.seat and p.status in ("dead", "dying")],
            engine,
        )
        if rev_candidates:
            teammates = [p for p in rev_candidates if _is_teammate(cur, None, engine, p.seat)]
            chosen = teammates[0] if teammates else (rev_candidates[0] if cur.hp <= 2 else None)
            if chosen is not None:
                return cur.player_id, {"type": "skill_doctor", "target_seat": chosen.seat}

    if eff_role == "detective" and (is_echo_copy or (not cur.detective_skill_used and cur.detective_cooldown == 0)):
        det_candidates = _apply_knight_duel_filter(
            cur,
            [p for p in engine.players if p.seat != cur.seat and p.status in ("alive", "dying") and not p.revealed],
            engine,
        )
        if det_candidates and (cur.hp <= 2 or rng.random() < 0.45):
            chosen = rng.choice(det_candidates)
            return cur.player_id, {"type": "skill_detective", "target_seat": chosen.seat}

    if eff_role == "assassin" and (is_echo_copy or (not cur.assassin_skill_used and cur.assassin_cooldown == 0)):
        ass_candidates = _apply_knight_duel_filter(
            cur,
            [p for p in engine.players if p.seat != cur.seat and p.status == "alive" and not p.revealed],
            engine,
        )
        known_enemies = [
            (p, _known_role_for(cur, p.seat, engine))
            for p in ass_candidates
            if _known_role_for(cur, p.seat, engine) and _is_enemy(cur, _known_role_for(cur, p.seat, engine), engine, p.seat)
        ]
        if known_enemies:
            known_enemies.sort(key=lambda pair: (0 if pair[1] == "mom" else 1, -pair[0].hp))
            target_p, guess_r = known_enemies[0]
            return cur.player_id, {
                "type": "skill_assassin",
                "target_seat": target_p.seat,
                "guessed_role": guess_r,
            }
        if ass_candidates and cur.hp <= 1:
            revealed_roles = {p.role for p in engine.players if p.revealed} | {"assassin"}
            pool = [r for r in engine.settings.enabled_roles if r not in revealed_roles and ROLES[r]["faction"] != cur.faction]
            if pool:
                return cur.player_id, {
                    "type": "skill_assassin",
                    "target_seat": rng.choice(ass_candidates).seat,
                    "guessed_role": rng.choice(pool),
                }
    if eff_role == "reaper" and (is_echo_copy or (not cur.reaper_skill_used and cur.reaper_cooldown == 0)):
        one_hp_targets = _apply_knight_duel_filter(
            cur,
            [p for p in engine.players if p.seat != cur.seat and p.status == "alive" and p.hp == 1],
            engine,
        )
        valid_reap = [
            p for p in one_hp_targets if not _is_teammate(cur, None, engine, p.seat)
        ]
        if valid_reap:
            mom_t = next((p for p in valid_reap if _known_role_for(cur, p.seat, engine) == "mom"), None)
            chosen = mom_t or rng.choice(valid_reap)
            return cur.player_id, {"type": "skill_reaper", "target_seat": chosen.seat}

    if eff_role == "lord" and (is_echo_copy or (not cur.lord_skill_used and cur.lord_cooldown == 0)):
        target_seat = _pick_attack_target(cur, engine, rng)
        if target_seat is not None and (cur.hp <= 2 or rng.random() < 0.4):
            return cur.player_id, {"type": "skill_lord", "target_seat": target_seat}

    if eff_role == "knight" and (
        is_echo_copy or (not cur.knight_skill_used and cur.knight_cooldown == 0 and cur.knight_recover_turns == 0 and cur.knight_duel_target_seat is None)
    ):
        target_seat = _pick_attack_target(cur, engine, rng, exclude_emperor_ward=True)
        if target_seat is not None and rng.random() < 0.35:
            return cur.player_id, {"type": "skill_knight", "target_seat": target_seat}

    if eff_role == "cowboy" and (
        is_echo_copy or (not cur.cowboy_skill_used and cur.cowboy_cooldown == 0 and cur.cowboy_recover_turns == 0 and cur.cowboy_target_seat is None)
    ):
        target_seat = _pick_attack_target(cur, engine, rng)
        if target_seat is not None and (cur.hp >= 2 and rng.random() < 0.3):
            return cur.player_id, {"type": "skill_cowboy_lock", "target_seat": target_seat}

    if eff_role == "guard" and cur.hp >= 2 and (is_echo_copy or (not cur.guard_skill_used and cur.guard_cooldown == 0)):
        cand_guards = _apply_knight_duel_filter(
            cur,
            [p for p in engine.players if p.seat != cur.seat and p.status == "alive" and p.anti_heal_turns == 0],
            engine,
        )
        for p in cand_guards:
            if _known_role_for(cur, p.seat, engine) == "mom" and p.hp <= 2:
                return cur.player_id, {"type": "skill_guard", "target_seat": p.seat, "amount": 1}

    if eff_role == "loyalist" and (is_echo_copy or (not cur.loyalist_skill_used and cur.loyalist_cooldown == 0)) and (is_echo_copy or cur.hp <= 1) and engine._active_dueling_knight_for(cur) is None:
        neighbors = list(engine._nearest_alive_neighbors(cur.seat))
        if neighbors and not any(_known_role_for(cur, s, engine) == "mom" for s in neighbors):
            if any(_is_enemy(cur, None, engine, s) for s in neighbors):
                return cur.player_id, {"type": "skill_loyalist"}

    if eff_role == "killer" and (is_echo_copy or (not cur.killer_skill_used and cur.killer_cooldown == 0)):
        target_seat = _pick_attack_target(cur, engine, rng)
        if target_seat is not None:
            known_t = _known_role_for(cur, target_seat, engine)
            if known_t == "mom" or (cur.hp <= 2 and rng.random() < 0.6):
                return cur.player_id, {"type": "skill_killer", "target_seat": target_seat}

    if eff_role == "demon" and (is_echo_copy or (not cur.demon_skill_used and cur.demon_cooldown == 0)) and rng.random() < 0.35:
        target_seat = _pick_attack_target(cur, engine, rng)
        if target_seat is not None:
            return cur.player_id, {"type": "skill_demon", "target_seat": target_seat}

    # 4. Wine buff before attacking (only Strike / Crossbow benefit from Wine; not allowed in Ghost Void)
    if (
        not engine._is_ghost_void(cur)
        and engine.attacks_used_this_turn < 1
        and not cur.wine_buff
        and not cur.wine_used_this_turn
        and any(c["type"] in ("strike", "crossbow") for c in cur.hand)
        and _pick_attack_target(cur, engine, rng, include_dying_undead=True) is not None
    ):
        wine = next((c for c in cur.hand if c["type"] == "wine"), None)
        if wine:
            return cur.player_id, {"type": "play_wine", "card_id": wine["id"]}

    # 5. Attack with Crossbow, Slash, or Strike (disallowed during Ghost Void)
    if not engine._is_ghost_void(cur) and engine.attacks_used_this_turn < 1:
        crossbow = next((c for c in cur.hand if c["type"] == "crossbow"), None)
        strikes = [c for c in cur.hand if c["type"] == "strike"]
        if crossbow and strikes:
            target_seat = _pick_attack_target(cur, engine, rng, include_dying_undead=cur.wine_buff)
            if target_seat is not None:
                tgt = engine._player_by_seat(target_seat)
                max_shots = max(1, tgt.max_hp - 1)
                used = [s["id"] for s in strikes[:max_shots]]
                return cur.player_id, {
                    "type": "play_crossbow",
                    "card_id": crossbow["id"],
                    "target_seat": target_seat,
                    "strike_ids": used,
                }

        slash = next((c for c in cur.hand if c["type"] == "slash"), None)
        if slash:
            target_seat = _pick_attack_target(cur, engine, rng, include_dying_undead=True)
            if target_seat is not None:
                return cur.player_id, {
                    "type": "play_slash",
                    "card_id": slash["id"],
                    "target_seat": target_seat,
                }

        if strikes:
            target_seat = _pick_attack_target(cur, engine, rng, include_dying_undead=cur.wine_buff)
            if target_seat is not None:
                return cur.player_id, {
                    "type": "play_strike",
                    "card_id": strikes[0]["id"],
                    "target_seat": target_seat,
                }

    return cur.player_id, {"type": "end_turn"}

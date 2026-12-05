"""Heuristic AI driver supporting all 17 roles, 21 cards, and 4~15 player counts."""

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


def _is_solo_faction(faction: str) -> bool:
    return faction in INDEPENDENT_WIN_FACTIONS


def _is_teammate(bot: PlayerState, role: Optional[str]) -> bool:
    if not role:
        return False
    if _is_solo_faction(bot.faction):
        return False
    return ROLES[role]["faction"] == bot.faction


def _is_enemy(bot: PlayerState, role: Optional[str]) -> bool:
    if not role:
        return False
    if _is_solo_faction(bot.faction):
        return True
    return ROLES[role]["faction"] != bot.faction


def _apply_knight_duel_filter(
    bot: PlayerState, candidates: List[PlayerState], engine: GameEngine
) -> List[PlayerState]:
    knight = engine._active_dueling_knight_for(bot)
    if knight is None:
        return candidates
    return [p for p in candidates if p.seat == knight.seat or p.seat == bot.seat]


def _pick_attack_target(
    bot: PlayerState,
    engine: GameEngine,
    rng: random.Random,
    include_dying_undead: bool = False,
) -> Optional[int]:
    others = [
        p
        for p in engine.players
        if p.seat != bot.seat
        and (
            p.status == "alive"
            or (include_dying_undead and p.status == "dying" and p.role == "undead" and p.undead_immortal_revealed)
        )
    ]
    others = _apply_knight_duel_filter(bot, others, engine)
    if not others:
        return None

    # Dying undead enemy kill target
    if include_dying_undead:
        dying_undead = [
            p
            for p in others
            if p.status == "dying"
            and p.role == "undead"
            and p.undead_immortal_revealed
            and _is_enemy(bot, _known_role_for(bot, p.seat, engine) or "undead")
        ]
        if dying_undead:
            return dying_undead[0].seat

    alive_others = [p for p in others if p.status == "alive"]
    if not alive_others:
        return None

    # Independent solo avoids killing Mom while Killer faction still alive (Wait: killer wins if mom dies)
    if _is_solo_faction(bot.faction):
        killer_alive = any(
            p.faction == "killer" and p.status == "alive" for p in engine.players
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
        p for p in alive_others if _is_enemy(bot, _known_role_for(bot, p.seat, engine))
    ]
    if known_enemies:
        known_enemies.sort(key=lambda p: p.hp)
        return known_enemies[0].seat

    unknowns = [p for p in alive_others if _known_role_for(bot, p.seat, engine) is None]
    if unknowns:
        return rng.choice(unknowns).seat

    non_teammates = [
        p for p in alive_others if not _is_teammate(bot, _known_role_for(bot, p.seat, engine))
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
    candidates = _apply_knight_duel_filter(bot, candidates, engine)
    if not candidates:
        return None
    enemies = [
        p for p in candidates if _is_enemy(bot, _known_role_for(bot, p.seat, engine))
    ]
    if enemies:
        return rng.choice(enemies).seat
    unknowns = [p for p in candidates if _known_role_for(bot, p.seat, engine) is None]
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
                    "use_peach": target.anti_heal_turns == 0,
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
    if not cur.is_bot or cur.status != "alive":
        return None

    if cur.sealed_active:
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
    if cur.role == "cowboy" and cur.cowboy_target_seat is not None:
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
                and p.anti_heal_turns == 0
                and _is_teammate(cur, _known_role_for(cur, p.seat, engine))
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

    # 1. Revive or Heal teammates (or self) with Peach / Miracle Heal / Peach Garden
    miracle = next((c for c in cur.hand if c["type"] == "miracle_heal"), None)
    if miracle:
        m_cands = _apply_knight_duel_filter(
            cur,
            [p for p in engine.players if p.status in ("alive", "dying") and not p.miracle_heal_buff],
            engine,
        )
        m_team = [p for p in m_cands if p.seat == cur.seat or _is_teammate(cur, _known_role_for(cur, p.seat, engine))]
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
            [p for p in engine.players if p.status == "dying" and p.anti_heal_turns == 0],
            engine,
        )
        for dp in dying_players:
            r = _known_role_for(cur, dp.seat, engine)
            if _is_teammate(cur, r):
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
                and _is_teammate(cur, _known_role_for(cur, p.seat, engine))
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
        swap_cands = _apply_knight_duel_filter(
            cur,
            [
                p
                for p in engine.players
                if p.seat != cur.seat
                and p.status in ("alive", "dying")
                and len(p.hand) > len(cur.hand)
                and not _is_teammate(cur, _known_role_for(cur, p.seat, engine))
            ],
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

    anti_heal = next((c for c in cur.hand if c["type"] == "anti_heal"), None)
    if anti_heal:
        t_seat = _pick_attack_target(cur, engine, rng)
        if t_seat is not None and engine._player_by_seat(t_seat).anti_heal_turns == 0:
            return cur.player_id, {"type": "play_anti_heal", "card_id": anti_heal["id"], "target_seat": t_seat}

    poison = next((c for c in cur.hand if c["type"] == "poison"), None)
    if poison:
        t_seat = _pick_attack_target(cur, engine, rng)
        if t_seat is not None:
            return cur.player_id, {"type": "play_poison", "card_id": poison["id"], "target_seat": t_seat}

    chaos = next((c for c in cur.hand if c["type"] == "chaos"), None)
    if chaos:
        t_seat = _pick_attack_target(cur, engine, rng)
        if t_seat is not None:
            return cur.player_id, {"type": "play_chaos", "card_id": chaos["id"], "target_seat": t_seat}

    # 2b. AOE & Edict Trick Cards (not usable while locked in Knight Duel)
    if engine._active_dueling_knight_for(cur) is None:
        edict = next((c for c in cur.hand if c["type"] == "imperial_edict"), None)
        if edict:
            mode = "draw_all" if len(cur.hand) <= 2 else "anti_heal_others"
            return cur.player_id, {"type": "play_imperial_edict", "card_id": edict["id"], "mode": mode}
        savage = next((c for c in cur.hand if c["type"] == "savage_assault"), None)
        if savage:
            return cur.player_id, {"type": "play_savage_assault", "card_id": savage["id"]}
        arrow = next((c for c in cur.hand if c["type"] == "arrow_barrage"), None)
        if arrow:
            return cur.player_id, {"type": "play_arrow_barrage", "card_id": arrow["id"]}

    # 3. Role active skills
    if cur.role == "madman" and cur.madman_cooldown == 0:
        if cur.hp >= 2 or any(c["type"] in ("peach", "wine") for c in cur.hand):
            return cur.player_id, {"type": "skill_madman"}

    if cur.role == "doctor" and not cur.doctor_skill_used:
        rev_candidates = _apply_knight_duel_filter(
            cur,
            [p for p in engine.players if p.seat != cur.seat and p.status in ("dead", "dying") and p.anti_heal_turns == 0],
            engine,
        )
        if rev_candidates:
            teammates = [p for p in rev_candidates if _is_teammate(cur, _known_role_for(cur, p.seat, engine))]
            chosen = teammates[0] if teammates else (rev_candidates[0] if cur.hp <= 2 else None)
            if chosen is not None:
                return cur.player_id, {"type": "skill_doctor", "target_seat": chosen.seat}

    if cur.role == "detective" and not cur.detective_skill_used:
        det_candidates = _apply_knight_duel_filter(
            cur,
            [p for p in engine.players if p.seat != cur.seat and p.status in ("alive", "dying") and not p.revealed],
            engine,
        )
        if det_candidates and (cur.hp <= 2 or rng.random() < 0.45):
            chosen = rng.choice(det_candidates)
            return cur.player_id, {"type": "skill_detective", "target_seat": chosen.seat}

    if cur.role == "assassin" and not cur.assassin_skill_used:
        ass_candidates = _apply_knight_duel_filter(
            cur,
            [p for p in engine.players if p.seat != cur.seat and p.status == "alive" and not p.revealed],
            engine,
        )
        known_enemies = [
            (p, _known_role_for(cur, p.seat, engine))
            for p in ass_candidates
            if _is_enemy(cur, _known_role_for(cur, p.seat, engine))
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
    if cur.role == "reaper" and not cur.reaper_skill_used:
        one_hp_targets = _apply_knight_duel_filter(
            cur,
            [p for p in engine.players if p.seat != cur.seat and p.status == "alive" and p.hp == 1],
            engine,
        )
        valid_reap = [
            p for p in one_hp_targets if not _is_teammate(cur, _known_role_for(cur, p.seat, engine))
        ]
        if valid_reap:
            mom_t = next((p for p in valid_reap if _known_role_for(cur, p.seat, engine) == "mom"), None)
            chosen = mom_t or rng.choice(valid_reap)
            return cur.player_id, {"type": "skill_reaper", "target_seat": chosen.seat}

    if cur.role == "lord" and not cur.lord_skill_used:
        target_seat = _pick_attack_target(cur, engine, rng)
        if target_seat is not None and (cur.hp <= 2 or rng.random() < 0.4):
            return cur.player_id, {"type": "skill_lord", "target_seat": target_seat}

    if cur.role == "knight" and not cur.knight_skill_used:
        target_seat = _pick_attack_target(cur, engine, rng)
        if target_seat is not None and rng.random() < 0.35:
            return cur.player_id, {"type": "skill_knight", "target_seat": target_seat}

    if cur.role == "cowboy" and not cur.cowboy_skill_used and cur.cowboy_target_seat is None:
        target_seat = _pick_attack_target(cur, engine, rng)
        if target_seat is not None and (cur.hp >= 2 and rng.random() < 0.3):
            return cur.player_id, {"type": "skill_cowboy_lock", "target_seat": target_seat}

    if cur.role == "guard" and cur.hp >= 2:
        cand_guards = _apply_knight_duel_filter(
            cur,
            [p for p in engine.players if p.seat != cur.seat and p.status == "alive" and p.anti_heal_turns == 0],
            engine,
        )
        for p in cand_guards:
            if _known_role_for(cur, p.seat, engine) == "mom" and p.hp <= 2:
                return cur.player_id, {"type": "skill_guard", "target_seat": p.seat, "amount": 1}

    if cur.role == "loyalist" and cur.hp <= 1 and engine._active_dueling_knight_for(cur) is None:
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

    # 4. Wine buff before attacking (only Strike / Crossbow benefit from Wine)
    if (
        engine.attacks_used_this_turn < 1
        and not cur.wine_buff
        and not cur.wine_used_this_turn
        and any(c["type"] in ("strike", "crossbow") for c in cur.hand)
        and _pick_attack_target(cur, engine, rng) is not None
    ):
        wine = next((c for c in cur.hand if c["type"] == "wine"), None)
        if wine:
            return cur.player_id, {"type": "play_wine", "card_id": wine["id"]}

    # 5. Attack with Crossbow, Slash, or Strike
    if engine.attacks_used_this_turn < 1:
        crossbow = next((c for c in cur.hand if c["type"] == "crossbow"), None)
        strikes = [c for c in cur.hand if c["type"] == "strike"]
        if crossbow and strikes:
            target_seat = _pick_attack_target(cur, engine, rng)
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
            target_seat = _pick_attack_target(cur, engine, rng)
            if target_seat is not None:
                return cur.player_id, {
                    "type": "play_strike",
                    "card_id": strikes[0]["id"],
                    "target_seat": target_seat,
                }

    return cur.player_id, {"type": "end_turn"}

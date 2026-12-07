import random
import unittest

from game.ai import find_pending_bot_action
from game.constants import (
    ALL_ROLE_ORDER,
    CLASSIC_ROLE_ORDER,
    FACTION_NAMES,
    KILLER_POOL_ROLES,
    ROLE_ORDER,
    THIRD_FACTION_ROLES,
    RoomSettings,
)
from game.engine import GameEngine, GameError, select_roles_for_game


def classic_settings(**kwargs):
    kwargs.setdefault("role_pool_mode", "custom")
    kwargs.setdefault("enabled_roles", list(CLASSIC_ROLE_ORDER))
    return RoomSettings(**kwargs)


def make_specs(all_bots=True, count=6):
    return [{"player_id": f"p{i}", "name": f"Player{i}", "is_bot": all_bots} for i in range(1, count + 1)]


def start_playing_engine(settings=None, seed=42):
    effective = settings or classic_settings()
    eng = GameEngine(make_specs(all_bots=False, count=effective.player_count), settings=effective, rng=random.Random(seed))
    for p in eng.players:
        target = 2 if p.seat == 1 else 1
        eng.perform_action(p.player_id, {"type": "peek", "target_seat": target})
    assert eng.phase == "playing"
    if eng.sub_phase == "draw":
        s1 = eng._player_by_seat(eng.current_seat)
        while eng.sub_phase == "draw" and eng.draws_remaining > 0:
            eng.perform_action(s1.player_id, {"type": "draw_card"})
        if eng.sub_phase == "draw":
            eng.perform_action(s1.player_id, {"type": "finish_draw"})
    assert eng.sub_phase == "action"
    return eng


def seat_of(eng, role):
    return eng._player_by_role(role)


class TestGameEngineRules(unittest.TestCase):
    def test_peeking_and_notify_setting(self):
        eng = GameEngine(make_specs(False), settings=classic_settings(notify_peeked=True), rng=random.Random(1))
        self.assertEqual(len({p.role for p in eng.players}), 6)
        self.assertEqual(set(p.role for p in eng.players), set(ROLE_ORDER))
        p1 = eng._player_by_seat(1)
        p2 = eng._player_by_seat(2)
        eng.perform_action(p1.player_id, {"type": "peek", "target_seat": 2})
        self.assertEqual(p1.known_roles[2], p2.role)
        self.assertEqual(p2.peeked_by, [1])

        eng_quiet = GameEngine(make_specs(False), settings=classic_settings(notify_peeked=False), rng=random.Random(1))
        q1 = eng_quiet._player_by_seat(1)
        q2 = eng_quiet._player_by_seat(2)
        eng_quiet.perform_action(q1.player_id, {"type": "peek", "target_seat": 2})
        self.assertEqual(q2.peeked_by, [])

    def test_mom_has_dying_and_killer_wins_when_mom_dead(self):
        eng = start_playing_engine(classic_settings(initial_hp=2, dying_rounds=2))
        mom = seat_of(eng, "mom")
        mom.hand = []
        eng._apply_damage(mom.seat, 2, source_seat=None, allow_self_save=True)
        # Mom now enters dying like every other player
        self.assertEqual(mom.status, "dying")
        self.assertEqual(eng.phase, "playing")

        # When Mom becomes dead (e.g. Demon duel instant death or dying timeout), Killer wins
        eng._handle_zero_hp(mom, force_instant_dead=True)
        self.assertEqual(mom.status, "dead")
        self.assertEqual(eng.phase, "game_over")
        self.assertEqual(eng.winner, "killer")

    def test_mom_self_save_with_peach_prevents_death(self):
        eng = start_playing_engine(classic_settings(initial_hp=2))
        mom = seat_of(eng, "mom")
        mom.hand = [{"id": "c_peach", "type": "peach"}]
        eng._apply_damage(mom.seat, 2, source_seat=None, allow_self_save=True)
        self.assertEqual(eng.phase, "playing")
        self.assertEqual(eng.active_prompt["type"], "self_save")
        eng.perform_action(mom.player_id, {"type": "respond_self_save", "use_peach": True, "card_id": "c_peach"})
        self.assertEqual(mom.status, "alive")
        self.assertEqual(mom.hp, 1)

    def test_demon_beats_mom_last_wins_over_killer(self):
        eng = start_playing_engine(classic_settings(initial_hp=2))
        mom = seat_of(eng, "mom")
        demon = seat_of(eng, "demon")
        for p in eng.players:
            if p.seat not in (mom.seat, demon.seat):
                p.status = "dead"
                p.hp = 0
        mom.hand = []
        eng._apply_damage(mom.seat, 2, source_seat=demon.seat)
        self.assertEqual(eng.phase, "game_over")
        self.assertEqual(eng.winner, "demon")

    def test_killer_dead_loses_win_eligibility_when_mom_dies(self):
        eng = start_playing_engine(classic_settings(initial_hp=2))
        mom = seat_of(eng, "mom")
        killer = seat_of(eng, "killer")
        assassin = seat_of(eng, "assassin")
        killer.status = "dead"
        assassin.status = "dead"
        mom.hand = []
        eng._apply_damage(mom.seat, 2, source_seat=None)
        self.assertEqual(mom.status, "dying")
        eng._handle_zero_hp(mom, force_instant_dead=True)
        self.assertEqual(mom.status, "dead")
        # Mom dead + Killers all dead + Demon (3rd faction) alive -> Demon wins immediately!
        self.assertEqual(eng.phase, "game_over")
        self.assertEqual(eng.winner, "demon")

    def test_mom_wins_when_all_non_mom_dead(self):
        eng = start_playing_engine(classic_settings(initial_hp=2))
        for r in ("killer", "assassin"):
            p = seat_of(eng, r)
            p.status = "dead"
            p.hp = 0
        demon = seat_of(eng, "demon")
        demon.hand = []
        eng._apply_damage(demon.seat, 2, source_seat=None, force_instant_dead=True)
        self.assertEqual(eng.phase, "game_over")
        self.assertEqual(eng.winner, "mom")

    def test_guard_overmax_heal_and_suicide(self):
        eng = start_playing_engine(classic_settings(initial_hp=4, skills_anytime=True))
        guard = seat_of(eng, "guard")
        mom = seat_of(eng, "mom")
        eng.perform_action(guard.player_id, {"type": "skill_guard", "target_seat": mom.seat, "amount": 2})
        self.assertTrue(guard.revealed)
        self.assertEqual(mom.hp, 6)
        self.assertEqual(guard.hp, 2)
        eng.perform_action(guard.player_id, {"type": "skill_guard", "target_seat": mom.seat, "amount": 2})
        self.assertEqual(mom.hp, 8)
        self.assertEqual(guard.status, "dying")

    def test_loyalist_circular_neighbors_skip_dead(self):
        eng = start_playing_engine(classic_settings(initial_hp=4, skills_anytime=True))
        # Arrange seats cleanly: force seat 1 = loyalist, seat 6 = dead, seat 2 = alive, seat 5 = alive
        s1 = eng._player_by_seat(1)
        s1.role = "loyalist"
        s1.faction = "mom"
        # Ensure unique roles for win checks
        others = ["mom", "guard", "killer", "assassin", "demon"]
        for idx, seat in enumerate([2, 3, 4, 5, 6]):
            pl = eng._player_by_seat(seat)
            pl.role = others[idx]
            pl.faction = "mom" if pl.role in ("mom", "guard") else ("killer" if pl.role in ("killer", "assassin") else "demon")
            pl.hand = []

        s6 = eng._player_by_seat(6)
        s6.status = "dead"
        s6.hp = 0
        s2 = eng._player_by_seat(2)
        s5 = eng._player_by_seat(5)

        eng.perform_action(s1.player_id, {"type": "skill_loyalist"})
        self.assertEqual(s1.status, "dying")
        # Circular neighbors of 1 skipping dead 6 are 2 and 5; damage = 4 - 1 = 3
        self.assertEqual(s2.hp, 1)
        self.assertEqual(s5.hp, 1)
        hits = [e for e in eng.events if e.get("damage_kind") == "loyalist_skill"]
        self.assertEqual({e["target_seat"] for e in hits}, {2, 5})

    def test_loyalist_effect_excludes_cactus_that_reflects(self):
        # Loyalists base damage 3 -> Cactus blocks max 2 damage and takes remaining 1!
        eng = start_playing_engine(classic_settings(initial_hp=4, skills_anytime=True))
        loyalist = seat_of(eng, "loyalist")
        cactus_seat, other_seat = eng._nearest_alive_neighbors(loyalist.seat)
        cactus = eng._player_by_seat(cactus_seat)
        cactus.role = "cactus"
        cactus.hand = []
        eng._player_by_seat(other_seat).hand = []
        eng.perform_action(loyalist.player_id, {"type": "skill_loyalist"})
        self.assertEqual(eng.active_prompt["target_seat"], cactus_seat)
        eng.perform_action(cactus.player_id, {"type": "respond_damage_react", "response_mode": "cactus"})
        self.assertEqual(cactus.hp, 3)  # 3 - 2 mitigated = 1 piercing damage taken
        hits = [e for e in eng.events if e.get("damage_kind") == "loyalist_skill"]
        self.assertEqual({e["target_seat"] for e in hits}, {cactus_seat, other_seat})

        # When damage <= 2 (e.g. loyalist_damage=2), Cactus blocks all 2 damage completely!
        eng2 = start_playing_engine(classic_settings(initial_hp=4, loyalist_damage=2, skills_anytime=True))
        loy2 = seat_of(eng2, "loyalist")
        c2_seat, o2_seat = eng2._nearest_alive_neighbors(loy2.seat)
        c2 = eng2._player_by_seat(c2_seat)
        c2.role = "cactus"
        c2.hand = []
        eng2._player_by_seat(o2_seat).hand = []
        eng2.perform_action(loy2.player_id, {"type": "skill_loyalist"})
        eng2.perform_action(c2.player_id, {"type": "respond_damage_react", "response_mode": "cactus"})
        self.assertEqual(c2.hp, 4)

    def test_killer_skill_once_and_dodge_setting(self):
        eng = start_playing_engine(classic_settings(initial_hp=4, killer_skill_dodgeable=True))
        killer = seat_of(eng, "killer")
        guard = seat_of(eng, "guard")
        guard.hand = [{"id": "d1", "type": "dodge"}]
        eng.perform_action(killer.player_id, {"type": "skill_killer", "target_seat": guard.seat})
        self.assertTrue(killer.revealed)
        self.assertEqual(killer.killer_cooldown, 5)
        self.assertFalse(killer.killer_skill_used)
        self.assertEqual(eng.active_prompt["type"], "dodge")
        eng.perform_action(guard.player_id, {"type": "respond_dodge", "use_dodge": True, "card_id": "d1"})
        self.assertEqual(guard.hp, 4)
        self.assertEqual(guard.max_hp, 4)
        resolved = [e for e in eng.events if e.get("damage_kind") == "killer_skill"]
        self.assertEqual([e["type"] for e in resolved], ["card_dodge"])

        with self.assertRaises(GameError):
            eng.perform_action(killer.player_id, {"type": "skill_killer", "target_seat": guard.seat})

        # Un-dodged killer skill reduces BOTH current hp and max_hp by 1 (min 1)
        eng2 = start_playing_engine(classic_settings(initial_hp=4, killer_skill_dodgeable=False))
        k2 = seat_of(eng2, "killer")
        g2 = seat_of(eng2, "guard")
        eng2.perform_action(k2.player_id, {"type": "skill_killer", "target_seat": g2.seat})
        self.assertEqual(g2.hp, 3)
        self.assertEqual(g2.max_hp, 3)
        resolved = [e for e in eng2.events if e.get("damage_kind") == "killer_skill"]
        self.assertEqual([(e["type"], e["target_seat"]) for e in resolved], [("damage", g2.seat)])

    def test_detective_active_reveal_and_assassin_guess(self):
        roles = ["mom", "guard", "detective", "killer", "assassin", "undead"]
        eng = start_playing_engine(
            RoomSettings(player_count=6, role_pool_mode="custom", enabled_roles=roles, initial_hp=4, skills_anytime=True)
        )
        detective = seat_of(eng, "detective")
        assassin = seat_of(eng, "assassin")
        guard = seat_of(eng, "guard")
        killer = seat_of(eng, "killer")
        undead = seat_of(eng, "undead")

        # Detective actively reveals an unrevealed player while alive
        guard.revealed = False
        eng.perform_action(detective.player_id, {"type": "skill_detective", "target_seat": guard.seat})
        self.assertTrue(detective.revealed)
        self.assertTrue(detective.detective_skill_used)
        self.assertTrue(guard.revealed)
        with self.assertRaises(GameError):
            eng.perform_action(detective.player_id, {"type": "skill_detective", "target_seat": killer.seat})

        # Already revealed target cannot be guessed by Assassin
        with self.assertRaises(GameError):
            eng.perform_action(assassin.player_id, {"type": "skill_assassin", "target_seat": guard.seat, "guessed_role": "guard"})

        # Correct guess on >1 HP target reveals them & drops them to 1 HP, puts Assassin on 4-turn CD (5 decrements)
        killer.revealed = False
        eng.perform_action(assassin.player_id, {"type": "skill_assassin", "target_seat": killer.seat, "guessed_role": "killer"})
        self.assertTrue(assassin.revealed)
        self.assertEqual(assassin.assassin_cooldown, 5)
        self.assertTrue(killer.revealed)
        self.assertEqual(killer.hp, 1)
        self.assertEqual(killer.status, "alive")

        # Wrong guess reveals & enters 4-turn CD (5 decrements) without hurting Assassin
        assassin.assassin_cooldown = 0
        assassin.revealed = False
        assassin.hp = 4
        mom = seat_of(eng, "mom")
        mom.revealed = False
        eng.perform_action(assassin.player_id, {"type": "skill_assassin", "target_seat": mom.seat, "guessed_role": "guard"})
        self.assertTrue(assassin.revealed)
        self.assertEqual(assassin.assassin_cooldown, 5)
        self.assertEqual(assassin.status, "alive")
        self.assertEqual(assassin.hp, 4)

        # Correct guess on 1-HP normal player -> direct death; 1-HP undead -> dying
        assassin.assassin_cooldown = 0
        killer.hp = 1
        killer.revealed = False
        eng.perform_action(assassin.player_id, {"type": "skill_assassin", "target_seat": killer.seat, "guessed_role": "killer"})
        self.assertEqual(killer.status, "dead")

        assassin.assassin_cooldown = 0
        undead.hp = 1
        undead.revealed = False
        eng.perform_action(assassin.player_id, {"type": "skill_assassin", "target_seat": undead.seat, "guessed_role": "undead"})
        self.assertEqual(undead.status, "dying")
        self.assertTrue(undead.revealed)

    def test_demon_duel_tie_replay_and_instant_death_no_self_save(self):
        eng = start_playing_engine(classic_settings(initial_hp=3, demon_duel_revivable=False))
        demon = seat_of(eng, "demon")
        guard = seat_of(eng, "guard")
        guard.hand = [{"id": "p1", "type": "peach"}]
        eng.perform_action(demon.player_id, {"type": "skill_demon", "target_seat": guard.seat})
        # Tie
        eng.perform_action(demon.player_id, {"type": "respond_duel", "choice": "rock"})
        eng.perform_action(guard.player_id, {"type": "respond_duel", "choice": "rock"})
        self.assertEqual(eng.active_prompt["type"], "duel")
        self.assertEqual(eng.active_prompt["round"], 2)
        # Demon wins
        eng.perform_action(demon.player_id, {"type": "respond_duel", "choice": "paper"})
        eng.perform_action(guard.player_id, {"type": "respond_duel", "choice": "rock"})
        self.assertIsNone(eng.active_prompt)
        self.assertEqual(guard.status, "dead")

    def test_dying_round_countdown_and_peach_revive_keeps_hand(self):
        eng = start_playing_engine(classic_settings(initial_hp=4, dying_rounds=1, revive_hp=1))
        # Current seat is 1; kill seat 2 (make sure seat 2 is guard)
        s1 = eng._player_by_seat(1)
        s2 = eng._player_by_seat(2)
        if s2.role == "mom":
            s3 = eng._player_by_seat(3)
            s2.role, s3.role = s3.role, s2.role
            s2.faction, s3.faction = s3.faction, s2.faction
        s2.hand = [{"id": "keep1", "type": "strike"}]
        eng._apply_damage(s2.seat, 4, source_seat=s1.seat, allow_self_save=False)
        self.assertEqual(s2.status, "dying")
        self.assertEqual(s2.dying_rounds_left, 1)

        # Seat 1 ends turn -> Seat 2 skipped, Seat 3 acts and revives Seat 2
        s1.hand = []
        eng.perform_action(s1.player_id, {"type": "end_turn"})
        self.assertEqual(eng.current_seat, 3)
        s3 = eng._player_by_seat(3)
        eng.perform_action(s3.player_id, {"type": "finish_draw"})
        s3.hand = [{"id": "rev", "type": "peach"}]
        eng.perform_action(s3.player_id, {"type": "play_peach_revive", "card_id": "rev", "target_seat": s2.seat})
        self.assertEqual(s2.status, "alive")
        self.assertEqual(s2.hp, 1)
        self.assertEqual([c["id"] for c in s2.hand], ["keep1"])

    def test_god_view_projection_and_own_turn_skill_restriction(self):
        eng = start_playing_engine(classic_settings(skills_anytime=False))
        # Find an alive non-current player with an active skill
        for p in eng.players:
            if p.seat != eng.current_seat and p.role == "guard":
                with self.assertRaises(GameError):
                    eng.perform_action(p.player_id, {"type": "skill_guard", "target_seat": eng.current_seat, "amount": 1})
                # Alive or dead in-game player no longer gets god_view (spectator still does)
                v_alive = eng.get_state_for(p.player_id)
                self.assertFalse(v_alive["god_view"])
                p.status = "dead"
                v_dead = eng.get_state_for(p.player_id)
                self.assertFalse(v_dead["god_view"])
                v_spec = eng.get_state_for_spectator(god_view=True)
                self.assertTrue(v_spec["god_view"])
                self.assertTrue(all(pl["role"] is not None for pl in v_spec["players"]))
                break

    def test_optional_draw_privacy_and_csgo_feed(self):
        eng = GameEngine(make_specs(False), settings=classic_settings(draw_per_turn=2, initial_hand_size=0), rng=random.Random(7))
        for p in eng.players:
            eng.perform_action(p.player_id, {"type": "peek", "target_seat": 2 if p.seat == 1 else 1})
        self.assertEqual(eng.sub_phase, "draw")
        self.assertEqual(eng.draws_remaining, 2)

        s1 = eng._player_by_seat(1)
        s2 = eng._player_by_seat(2)
        eng.perform_action(s1.player_id, {"type": "draw_card"})
        self.assertEqual(len(s1.hand), 1)
        self.assertEqual(eng.draws_remaining, 1)
        self.assertEqual(eng.sub_phase, "draw")

        # Privacy check: s1 sees drawn card_type, s2 sees None
        st1 = eng.get_state_for(s1.player_id)
        st2 = eng.get_state_for(s2.player_id)
        d1 = [e for e in st1["events"] if e["type"] == "card_drawn"][-1]
        d2 = [e for e in st2["events"] if e["type"] == "card_drawn"][-1]
        self.assertIsNotNone(d1["card_type"])
        self.assertIsNone(d2["card_type"])

        # Stop drawing early -> transitions directly to action phase
        eng.perform_action(s1.player_id, {"type": "finish_draw"})
        self.assertEqual(eng.sub_phase, "action")

        # Strike + Dodge produces CSGO feed with defender [闪] attacker
        s1.hand = [{"id": "atk", "type": "strike"}]
        s2.hand = [{"id": "def", "type": "dodge"}]
        eng.perform_action(s1.player_id, {"type": "play_strike", "card_id": "atk", "target_seat": 2})
        eng.perform_action(s2.player_id, {"type": "respond_dodge", "use_dodge": True, "card_id": "def"})
        feed = eng.get_state_for(s1.player_id)["feed"]
        self.assertEqual(feed[-2]["icon"], "strike")
        self.assertEqual(feed[-2]["actor_seat"], 1)
        self.assertEqual(feed[-2]["target_seat"], 2)
        self.assertEqual(feed[-1]["icon"], "dodge")
        self.assertEqual(feed[-1]["actor_seat"], 2)
        self.assertEqual(feed[-1]["target_seat"], 1)

        # Next turn skipping all draws produces draw_feed entry (kept separate from combat feed)
        feed_len_before_skip = len(eng.feed)
        eng.perform_action(s1.player_id, {"type": "end_turn"})
        self.assertEqual(eng.current_seat, 2)
        self.assertEqual(eng.sub_phase, "draw")
        eng.perform_action(s2.player_id, {"type": "finish_draw"})
        self.assertEqual(eng.sub_phase, "action")
        self.assertEqual(eng.draw_feed[-1]["kind"], "skip_draw")
        self.assertEqual(len(eng.feed), feed_len_before_skip)

    def test_peach_heals_other_player_up_to_initial_hp(self):
        eng = start_playing_engine(classic_settings(initial_hp=4))
        cur = eng._player_by_seat(eng.current_seat)
        other = next(p for p in eng.players if p.seat != cur.seat)
        other.hp = 2
        cur.hand = [{"id": "p1", "type": "peach"}, {"id": "p2", "type": "peach"}, {"id": "p3", "type": "peach"}]
        eng.perform_action(cur.player_id, {"type": "play_peach_heal", "card_id": "p1", "target_seat": other.seat})
        self.assertEqual(other.hp, 3)
        eng.perform_action(cur.player_id, {"type": "play_peach_heal", "card_id": "p2", "target_seat": other.seat})
        self.assertEqual(other.hp, 4)
        with self.assertRaises(GameError):
            eng.perform_action(cur.player_id, {"type": "play_peach_heal", "card_id": "p3", "target_seat": other.seat})

    def test_mutual_knowledge_same_faction_fast_end(self):
        eng = start_playing_engine(classic_settings(initial_hp=4, dying_rounds=3))
        mom = seat_of(eng, "mom")
        guard = seat_of(eng, "guard")
        loyalist = seat_of(eng, "loyalist")
        killer = seat_of(eng, "killer")
        assassin = seat_of(eng, "assassin")
        demon = seat_of(eng, "demon")

        # Put Loyalist, Killer, Assassin, Demon in dying (not dead yet)
        for p in (loyalist, killer, assassin, demon):
            p.status = "dying"
            p.hp = 0

        # Ensure Mom and Guard do NOT mutually know each other yet
        mom.revealed = False
        guard.revealed = False
        mom.known_roles = {mom.seat: "mom"}
        guard.known_roles = {guard.seat: "guard"}
        self.assertFalse(eng._check_win_conditions())
        self.assertEqual(eng.phase, "playing")

        # Even if only one direction knows, still not mutually known
        mom.known_roles[guard.seat] = "guard"
        self.assertFalse(eng._check_win_conditions())

        # Once both know each other (e.g., Guard reveals + Mom reveals or peeks), fast-end triggers!
        guard.known_roles[mom.seat] = "mom"
        self.assertTrue(eng._check_win_conditions())
        self.assertEqual(eng.phase, "game_over")
        self.assertEqual(eng.winner, "mom")

    def test_custom_loyalist_damage_setting(self):
        eng = start_playing_engine(classic_settings(initial_hp=5, loyalist_damage=2))
        loyalist = seat_of(eng, "loyalist")
        neighbors = eng._nearest_alive_neighbors(loyalist.seat)
        for s in neighbors:
            eng._player_by_seat(s).hand = []
        eng.perform_action(loyalist.player_id, {"type": "skill_loyalist"})
        for s in neighbors:
            self.assertEqual(eng._player_by_seat(s).hp, 3)

    def test_reveal_on_death_setting(self):
        # Default reveal_on_death=False: dead player's role remains hidden to living viewers who didn't peek it
        eng_hidden = start_playing_engine(classic_settings(initial_hp=2, reveal_on_death=False))
        guard = seat_of(eng_hidden, "guard")
        mom = seat_of(eng_hidden, "mom")
        mom.known_roles = {mom.seat: "mom"}
        guard.revealed = False
        eng_hidden._handle_zero_hp(guard, force_instant_dead=True)
        self.assertEqual(guard.status, "dead")
        self.assertFalse(guard.revealed)
        v_hidden = eng_hidden.get_state_for(mom.player_id)
        guard_view_hidden = next(pl for pl in v_hidden["players"] if pl["seat"] == guard.seat)
        self.assertIsNone(guard_view_hidden["role"])

        # reveal_on_death=True: dead player's role is immediately revealed to all living viewers
        eng_open = start_playing_engine(classic_settings(initial_hp=2, reveal_on_death=True))
        guard2 = seat_of(eng_open, "guard")
        mom2 = seat_of(eng_open, "mom")
        mom2.known_roles = {mom2.seat: "mom"}
        guard2.revealed = False
        eng_open._handle_zero_hp(guard2, force_instant_dead=True)
        self.assertEqual(guard2.status, "dead")
        self.assertTrue(guard2.revealed)
        v_open = eng_open.get_state_for(mom2.player_id)
        guard_view_open = next(pl for pl in v_open["players"] if pl["seat"] == guard2.seat)
        self.assertEqual(guard_view_open["role"], "guard")

    def test_cowboy_lock_charge_block_fire_and_interrupt(self):
        roles = ["mom", "cowboy", "guard", "killer", "assassin", "reaper"]
        eng = start_playing_engine(RoomSettings(player_count=6, role_pool_mode="custom", enabled_roles=roles, initial_hp=4, skills_anytime=True))
        cowboy = seat_of(eng, "cowboy")
        killer = seat_of(eng, "killer")
        killer.hand = [{"id": "d1", "type": "dodge"}]

        # Lock onto Killer -> Cowboy exposed, charge starts at 1, cannot draw/play
        eng.perform_action(cowboy.player_id, {"type": "skill_cowboy_lock", "target_seat": killer.seat})
        self.assertTrue(cowboy.revealed)
        self.assertTrue(cowboy.cowboy_skill_used)
        self.assertEqual(cowboy.cowboy_target_seat, killer.seat)
        self.assertEqual(cowboy.cowboy_charge, 1)

        # Force turn to cowboy in draw sub_phase: draw is forbidden while charging
        eng.current_seat = cowboy.seat
        eng.sub_phase = "draw"
        eng.draws_remaining = 2
        with self.assertRaises(GameError):
            eng.perform_action(cowboy.player_id, {"type": "draw_card"})

        # Returning to cowboy turn increments charge (+1 -> 2)
        eng.sub_phase = "action"
        cowboy.hand = [{"id": "st1", "type": "strike"}]
        with self.assertRaises(GameError):
            eng.perform_action(cowboy.player_id, {"type": "play_strike", "card_id": "st1", "target_seat": killer.seat})

        # Simulate cycle back to cowboy's turn via _begin_turn
        cowboy.cowboy_charge = 1
        eng._begin_turn(cowboy.seat)
        self.assertEqual(cowboy.cowboy_charge, 2)

        # Fire! Un-dodgeable damage of 2
        eng.perform_action(cowboy.player_id, {"type": "skill_cowboy_fire"})
        self.assertEqual(killer.hp, 2)
        self.assertIsNone(cowboy.cowboy_target_seat)
        self.assertEqual(cowboy.cowboy_charge, 0)

        # Verify interrupt when target enters dying
        assassin = seat_of(eng, "assassin")
        cowboy.cowboy_skill_used = False
        eng.perform_action(cowboy.player_id, {"type": "skill_cowboy_lock", "target_seat": assassin.seat})
        self.assertEqual(cowboy.cowboy_target_seat, assassin.seat)
        assassin.hand = []
        eng._apply_damage(assassin.seat, 4, source_seat=None, allow_self_save=False)
        self.assertEqual(assassin.status, "dying")
        self.assertIsNone(cowboy.cowboy_target_seat)
        self.assertEqual(cowboy.cowboy_charge, 0)

    def test_knight_duel_restriction_and_release_on_dying(self):
        roles = ["mom", "knight", "guard", "killer", "assassin", "reaper"]
        eng = start_playing_engine(RoomSettings(player_count=6, role_pool_mode="custom", enabled_roles=roles, initial_hp=4, skills_anytime=True))
        knight = seat_of(eng, "knight")
        killer = seat_of(eng, "killer")
        mom = seat_of(eng, "mom")

        eng.perform_action(knight.player_id, {"type": "skill_knight", "target_seat": killer.seat})
        self.assertTrue(knight.revealed)
        self.assertTrue(knight.knight_skill_used)
        self.assertEqual(knight.knight_duel_target_seat, killer.seat)

        # Put turn on killer: cannot strike or skill someone other than knight/self
        eng.current_seat = killer.seat
        eng.sub_phase = "action"
        killer.hand = [{"id": "s1", "type": "strike"}, {"id": "p1", "type": "peach"}]
        with self.assertRaises(GameError):
            eng.perform_action(killer.player_id, {"type": "play_strike", "card_id": "s1", "target_seat": mom.seat})
        with self.assertRaises(GameError):
            eng.perform_action(killer.player_id, {"type": "skill_killer", "target_seat": mom.seat})

        # Targeting knight works
        knight.hand = []
        eng.perform_action(killer.player_id, {"type": "play_strike", "card_id": "s1", "target_seat": knight.seat})
        self.assertEqual(knight.hp, 3)

        # If Knight enters dying, restriction releases immediately
        eng._apply_damage(knight.seat, 3, source_seat=killer.seat, allow_self_save=False)
        self.assertEqual(knight.status, "dying")
        self.assertIsNone(knight.knight_duel_target_seat)

    def test_bounty_hunter_join_faction_and_solo_rogue(self):
        roles = ["mom", "guard", "killer", "assassin", "bounty"]
        eng = GameEngine(
            make_specs(False, count=5),
            settings=RoomSettings(player_count=5, role_pool_mode="custom", enabled_roles=roles, initial_hp=3),
            rng=random.Random(10),
        )
        bounty = seat_of(eng, "bounty")
        killer = seat_of(eng, "killer")
        self.assertEqual(bounty.faction, "third")

        # Peek everyone else; Bounty peeks Killer -> joins killer faction
        for p in eng.players:
            t = killer.seat if p.seat == bounty.seat else bounty.seat
            eng.perform_action(p.player_id, {"type": "peek", "target_seat": t})
        self.assertEqual(bounty.faction, "killer")
        self.assertEqual(bounty.bounty_joined_faction, "killer")
        own = eng.get_state_for(bounty.player_id)
        other = eng.get_state_for(killer.player_id)
        self.assertTrue(any(e["type"] == "bounty_contract" for e in own["events"]))
        self.assertFalse(any(e["type"] == "bounty_contract" for e in other["events"]))
        self.assertFalse(any(e["type"] == "bounty_contract" for e in eng.get_state_for_spectator(god_view=True)["events"]))
        self.assertFalse(any("秘密加入" in log for log in other["logs"]))

        # Drop Bounty to 1 HP -> reveals, becomes bounty_solo, cannot join again
        eng._apply_damage(bounty.seat, 2, source_seat=None, allow_self_save=False)
        self.assertEqual(bounty.hp, 1)
        self.assertTrue(bounty.revealed)
        self.assertTrue(bounty.bounty_rogue)
        self.assertEqual(bounty.faction, "bounty_solo")

        # Kill all others -> Bounty Solo wins
        for p in eng.players:
            if p.seat != bounty.seat:
                p.status = "dead"
                p.hp = 0
        self.assertTrue(eng._check_win_conditions())
        self.assertEqual(eng.winner, "bounty_solo")

    def test_undead_infinite_dying_only_slash_kills_and_revive_cap(self):
        roles = ["mom", "guard", "killer", "undead", "reaper"]
        eng = start_playing_engine(
            RoomSettings(
                player_count=5,
                role_pool_mode="custom",
                enabled_roles=roles,
                initial_hp=4,
                dying_rounds=1,
                revive_hp=1,
                undead_revive_max_hp=2,
                skills_anytime=True,
            )
        )
        undead = seat_of(eng, "undead")
        killer = seat_of(eng, "killer")
        guard = seat_of(eng, "guard")
        mom = seat_of(eng, "mom")
        undead.hand = [{"id": "d_und", "type": "dodge"}]

        # Drop Undead to 0 -> Round 1 behaves identically to normal dying (cannot be slashed yet!)
        undead.revealed = False
        eng._apply_damage(undead.seat, 4, source_seat=None, allow_self_save=False)
        self.assertEqual(undead.status, "dying")
        self.assertEqual(undead.dying_rounds_left, 1)
        self.assertFalse(undead.undead_immortal_revealed)
        mom.hand = [{"id": "sl_early", "type": "slash"}]
        with self.assertRaises(GameError):
            eng.perform_action(mom.player_id, {"type": "play_slash", "card_id": "sl_early", "target_seat": undead.seat})

        # Before 1 full round elapses, reviving keeps original max_hp (4) and recovers 1 HP
        eng.current_seat = guard.seat
        eng.sub_phase = "action"
        guard.hand = [{"id": "p_fast", "type": "peach"}]
        eng.perform_action(guard.player_id, {"type": "play_peach_revive", "card_id": "p_fast", "target_seat": undead.seat})
        self.assertEqual(undead.status, "alive")
        self.assertEqual(undead.max_hp, 4)
        self.assertEqual(undead.hp, 1)

        # Drop Undead again and advance >1 full round -> exposes Undead & shows Immortal!
        eng.current_seat = undead.seat
        eng._apply_damage(undead.seat, 1, source_seat=None, allow_self_save=False)
        self.assertEqual(undead.status, "dying")
        prev_seat = ((undead.seat - 2) % eng.num_players) + 1
        prev = eng._player_by_seat(prev_seat)
        eng.current_seat = prev.seat
        eng.sub_phase = "action"
        eng.perform_action(prev.player_id, {"type": "end_turn"})
        self.assertEqual(undead.status, "dying")
        self.assertGreaterEqual(undead.undead_dying_rounds_elapsed, 1)
        self.assertTrue(undead.revealed)
        self.assertTrue(undead.undead_immortal_revealed)
        self.assertEqual(undead.dying_rounds_left, 0)

        # Skill damage and normal Strike cannot kill dying Undead
        with self.assertRaises(GameError):
            eng.perform_action(killer.player_id, {"type": "skill_killer", "target_seat": undead.seat})
        eng.current_seat = guard.seat
        eng.sub_phase = "action"
        guard.hand = [{"id": "g_st", "type": "strike"}]
        with self.assertRaises(GameError):
            eng.perform_action(guard.player_id, {"type": "play_strike", "card_id": "g_st", "target_seat": undead.seat})
        self.assertEqual(undead.status, "dying")

        # Peach revive after >1 round reduces max_hp by 1 (4 -> 3) AND restores full 3/3 HP!
        eng.current_seat = guard.seat
        eng.sub_phase = "action"
        guard.hand = [{"id": "p_rev", "type": "peach"}]
        eng.perform_action(guard.player_id, {"type": "play_peach_revive", "card_id": "p_rev", "target_seat": undead.seat})
        self.assertEqual(undead.status, "alive")
        self.assertEqual(undead.max_hp, 3)
        self.assertEqual(undead.hp, 3)
        self.assertFalse(undead.undead_immortal_revealed)

        # Repeatable Immortal: die a 2nd time -> >1 round -> revive reduces max_hp again (3 -> 2) & full 2/2 HP!
        eng.current_seat = undead.seat
        eng._apply_damage(undead.seat, 3, source_seat=None, allow_self_save=False)
        self.assertEqual(undead.status, "dying")
        eng.current_seat = prev.seat
        eng.sub_phase = "action"
        eng.perform_action(prev.player_id, {"type": "end_turn"})
        self.assertTrue(undead.undead_immortal_revealed)
        guard.hand = [{"id": "p_rev2", "type": "peach"}]
        eng.current_seat = guard.seat
        eng.sub_phase = "action"
        eng.perform_action(guard.player_id, {"type": "play_peach_revive", "card_id": "p_rev2", "target_seat": undead.seat})
        self.assertEqual(undead.max_hp, 2)
        self.assertEqual(undead.hp, 2)

        # Drop back to dying, pass 1 round so Immortal activates, then finish with Slash
        eng.current_seat = undead.seat
        eng._apply_damage(undead.seat, 2, source_seat=None, allow_self_save=False)
        self.assertEqual(undead.status, "dying")
        eng.current_seat = prev.seat
        eng.sub_phase = "action"
        eng.perform_action(prev.player_id, {"type": "end_turn"})
        self.assertTrue(undead.undead_immortal_revealed)
        eng.current_seat = mom.seat
        eng.sub_phase = "action"
        mom.hand = [{"id": "sl1", "type": "slash"}, {"id": "sl2", "type": "slash"}]
        eng.attacks_used_this_turn = 0
        eng.perform_action(mom.player_id, {"type": "play_slash", "card_id": "sl1", "target_seat": undead.seat})
        self.assertEqual(eng.active_prompt["type"], "dodge")
        eng.perform_action(undead.player_id, {"type": "respond_dodge", "use_dodge": True, "card_id": "d_und"})
        self.assertEqual(undead.status, "dying")

        eng.attacks_used_this_turn = 0
        eng.perform_action(mom.player_id, {"type": "play_slash", "card_id": "sl2", "target_seat": undead.seat})
        self.assertIsNone(eng.active_prompt)
        self.assertEqual(undead.status, "dead")

    def test_new_lord_seal_blocks_draw_play_dodge_self_save(self):
        roles = ["mom", "guard", "killer", "lord"]
        eng = start_playing_engine(RoomSettings(player_count=4, role_pool_mode="custom", enabled_roles=roles, initial_hp=2, skills_anytime=True))
        lord = seat_of(eng, "lord")
        guard = seat_of(eng, "guard")
        killer = seat_of(eng, "killer")
        guard.hand = [
            {"id": "g_st", "type": "strike"},
            {"id": "g_dg", "type": "dodge"},
            {"id": "g_pc", "type": "peach"},
        ]

        eng.perform_action(lord.player_id, {"type": "skill_lord", "target_seat": guard.seat})
        self.assertTrue(lord.revealed)
        self.assertEqual(lord.lord_cooldown, 5)
        self.assertTrue(guard.sealed_active)

        # Sealed Guard cannot dodge Strike or self-save with Peach!
        eng.current_seat = killer.seat
        eng.sub_phase = "action"
        killer.hand = [{"id": "k_st1", "type": "strike"}, {"id": "k_st2", "type": "strike"}]
        eng.perform_action(killer.player_id, {"type": "play_strike", "card_id": "k_st1", "target_seat": guard.seat})
        self.assertIsNone(eng.active_prompt)
        self.assertEqual(guard.hp, 1)

        # During Guard's own turn, Guard cannot draw or play cards, and seal clears when Guard ends turn
        eng.current_seat = guard.seat
        eng.sub_phase = "draw"
        eng.draws_remaining = 2
        with self.assertRaises(GameError):
            eng.perform_action(guard.player_id, {"type": "draw_card"})
        eng.perform_action(guard.player_id, {"type": "finish_draw"})
        with self.assertRaises(GameError):
            eng.perform_action(guard.player_id, {"type": "play_strike", "card_id": "g_st", "target_seat": killer.seat})
        eng.perform_action(guard.player_id, {"type": "end_turn"})
        self.assertFalse(guard.sealed_active)

    def test_reaper_execute_1hp_and_undead_dying(self):
        roles = ["mom", "guard", "killer", "undead", "reaper"]
        eng = start_playing_engine(RoomSettings(player_count=5, role_pool_mode="custom", enabled_roles=roles, initial_hp=3, skills_anytime=True))
        reaper = seat_of(eng, "reaper")
        guard = seat_of(eng, "guard")
        undead = seat_of(eng, "undead")

        # Cannot reap >=2 HP
        with self.assertRaises(GameError):
            eng.perform_action(reaper.player_id, {"type": "skill_reaper", "target_seat": guard.seat})

        # Reap 1-HP normal player -> forced dead (bypass self_save), 5-turn CD (6 decrements)
        guard.hp = 1
        guard.hand = [{"id": "p1", "type": "peach"}]
        eng.perform_action(reaper.player_id, {"type": "skill_reaper", "target_seat": guard.seat})
        self.assertTrue(reaper.revealed)
        self.assertEqual(reaper.reaper_cooldown, 6)
        self.assertEqual(guard.status, "dead")

        # Reap 1-HP Undead -> dying state (with undead immortality intact)
        reaper.reaper_cooldown = 0
        undead.hp = 1
        undead.hand = [{"id": "p2", "type": "peach"}]
        eng.perform_action(reaper.player_id, {"type": "skill_reaper", "target_seat": undead.seat})
        self.assertEqual(undead.status, "dying")

    def test_trickster_disguise_peek_and_solo_win(self):
        roles = ["mom", "guard", "killer", "trickster"]
        eng = GameEngine(
            make_specs(False, count=4),
            settings=RoomSettings(player_count=4, role_pool_mode="custom", enabled_roles=roles, initial_hp=2),
            rng=random.Random(3),
        )
        mom = seat_of(eng, "mom")
        guard = seat_of(eng, "guard")
        killer = seat_of(eng, "killer")
        trickster = seat_of(eng, "trickster")

        # When Guard peeks Trickster, Guard sees a mom-faction non-mom role (NOT trickster)
        eng.perform_action(guard.player_id, {"type": "peek", "target_seat": trickster.seat})
        seen_by_guard = guard.known_roles[trickster.seat]
        self.assertNotEqual(seen_by_guard, "trickster")
        self.assertNotEqual(seen_by_guard, "mom")

        # When Killer peeks Trickster, Killer sees a killer-faction role
        eng.perform_action(killer.player_id, {"type": "peek", "target_seat": trickster.seat})
        seen_by_killer = killer.known_roles[trickster.seat]
        self.assertNotEqual(seen_by_killer, "trickster")

        def shown_role(snapshot):
            return next(p["role"] for p in snapshot["players"] if p["seat"] == trickster.seat)

        self.assertEqual(shown_role(eng.get_state_for(guard.player_id)), seen_by_guard)
        self.assertEqual(shown_role(eng.get_state_for(trickster.player_id)), "trickster")
        self.assertIsNone(shown_role(eng.get_state_for(mom.player_id)))
        self.assertIsNone(shown_role(eng.get_state_for_spectator(follow_seat=trickster.seat, god_view=False)))
        self.assertEqual(shown_role(eng.get_state_for_spectator(god_view=True)), "trickster")
        trickster.revealed = True
        self.assertEqual(shown_role(eng.get_state_for(guard.player_id)), "trickster")
        trickster.revealed = False

        # Trickster wins as "trickster" when all others die
        for p in (mom, guard, killer):
            p.status = "dead"
            p.hp = 0
        self.assertTrue(eng._check_win_conditions())
        self.assertEqual(eng.winner, "trickster")
        self.assertEqual(shown_role(eng.get_state_for(guard.player_id)), "trickster")

    def test_wine_crossbow_steal_dismantle_cards(self):
        eng = start_playing_engine(classic_settings(initial_hp=4, max_hand_size=10))
        cur = eng._player_by_seat(eng.current_seat)
        other = next(p for p in eng.players if p.seat != cur.seat and p.role != "mom")

        # Wine: max 1 per turn, carries to next turn, buffs next attack by +1
        cur.hand = [
            {"id": "w1", "type": "wine"},
            {"id": "w2", "type": "wine"},
            {"id": "cb1", "type": "crossbow"},
            {"id": "s1", "type": "strike"},
            {"id": "s2", "type": "strike"},
            {"id": "s3", "type": "strike"},
            {"id": "st", "type": "steal"},
            {"id": "dm", "type": "dismantle"},
        ]
        other.hand = [
            {"id": "od1", "type": "dodge"},
            {"id": "ox1", "type": "peach"},
            {"id": "ox2", "type": "wine"},
        ]
        eng.perform_action(cur.player_id, {"type": "play_wine", "card_id": "w1"})
        self.assertTrue(cur.wine_buff)
        with self.assertRaises(GameError):
            eng.perform_action(cur.player_id, {"type": "play_wine", "card_id": "w2"})

        # End turn and ensure wine buff carries over to cur's next turn
        eng.perform_action(cur.player_id, {"type": "end_turn"})
        eng._begin_turn(cur.seat)
        eng.perform_action(cur.player_id, {"type": "finish_draw"})
        self.assertTrue(cur.wine_buff)

        # Steal 1 card from other, Dismantle 1 card from other (free pick)
        eng.perform_action(cur.player_id, {"type": "play_steal", "card_id": "st", "target_seat": other.seat})
        self.assertEqual(eng.active_prompt["type"], "pick_target_card")
        eng.perform_action(cur.player_id, {"type": "respond_pick_target_card", "card_id": other.hand[0]["id"]})
        self.assertEqual(len(other.hand), 2)
        eng.perform_action(cur.player_id, {"type": "play_dismantle", "card_id": "dm", "target_seat": other.seat})
        self.assertEqual(eng.active_prompt["type"], "pick_target_card")
        eng.perform_action(cur.player_id, {"type": "respond_pick_target_card", "card_id": other.hand[0]["id"]})
        self.assertEqual(len(other.hand), 1)

        # Crossbow with 3 strikes against 4-HP target (max allowed = 4 - 1 = 3): strike #1 carries +1 wine buff (=2 dmg), 2 & 3 deal 1 each
        other.hand = []
        eng.perform_action(
            cur.player_id,
            {"type": "play_crossbow", "card_id": "cb1", "target_seat": other.seat, "strike_ids": ["s1", "s2", "s3"]},
        )
        self.assertFalse(cur.wine_buff)
        self.assertEqual(other.status, "dying")

        # Wine also works as self-save
        cur2 = next(p for p in eng.players if p.status == "alive" and p.seat != cur.seat)
        cur2.hp = 1
        cur2.hand = [{"id": "self_w", "type": "wine"}]
        eng.active_prompt = None
        eng._apply_damage(cur2.seat, 1, source_seat=None, allow_self_save=True)
        self.assertEqual(eng.active_prompt["type"], "self_save")
        eng.perform_action(cur2.player_id, {"type": "respond_self_save", "use_peach": True, "card_id": "self_w"})
        self.assertEqual(cur2.status, "alive")
        self.assertEqual(cur2.hp, 1)

    def test_doctor_revive_dead_and_dying_and_undead_cap(self):
        roles = ["mom", "doctor", "guard", "killer", "undead"]
        eng = start_playing_engine(
            RoomSettings(
                player_count=5,
                role_pool_mode="custom",
                enabled_roles=roles,
                initial_hp=4,
                revive_hp=2,
                undead_revive_max_hp=2,
                skills_anytime=True,
            )
        )
        doctor = seat_of(eng, "doctor")
        guard = seat_of(eng, "guard")
        undead = seat_of(eng, "undead")
        guard.hand = [{"id": "keep_g", "type": "peach"}]

        # Guard thoroughly dies -> Doctor revives Guard with 2 HP and keeps hand
        eng._apply_damage(guard.seat, 4, source_seat=None, allow_self_save=False, force_instant_dead=True)
        self.assertEqual(guard.status, "dead")
        eng.perform_action(doctor.player_id, {"type": "skill_doctor", "target_seat": guard.seat})
        self.assertTrue(doctor.revealed)
        self.assertTrue(doctor.doctor_skill_used)
        self.assertEqual(guard.status, "alive")
        self.assertEqual(guard.hp, 2)
        self.assertEqual([c["id"] for c in guard.hand], ["keep_g"])

        # Doctor reviving Undead <= 1 round keeps original max_hp=4 and heals 1 HP; >1 round reduces max_hp by 1 (4 -> 3) & full 3/3 HP
        doctor.doctor_skill_used = False
        eng._apply_damage(undead.seat, 4, source_seat=None, allow_self_save=False)
        self.assertEqual(undead.status, "dying")
        eng.perform_action(doctor.player_id, {"type": "skill_doctor", "target_seat": undead.seat})
        self.assertEqual(undead.status, "alive")
        self.assertEqual(undead.max_hp, 4)
        self.assertEqual(undead.hp, 1)

        doctor.doctor_skill_used = False
        eng._apply_damage(undead.seat, 1, source_seat=None, allow_self_save=False)
        undead.undead_dying_rounds_elapsed = 1
        undead.undead_immortal_revealed = True
        eng.perform_action(doctor.player_id, {"type": "skill_doctor", "target_seat": undead.seat})
        self.assertEqual(undead.status, "alive")
        self.assertEqual(undead.max_hp, 3)
        self.assertEqual(undead.hp, 3)

    def test_savage_assault_and_arrow_barrage_aoe(self):
        roles = ["mom", "knight", "guard", "killer", "lord"]
        eng = start_playing_engine(
            RoomSettings(player_count=5, role_pool_mode="custom", enabled_roles=roles, initial_hp=4, skills_anytime=True)
        )
        # Ensure actor is seat 1 (not Mom dying risk: clear hands cleanly)
        s1 = eng._player_by_seat(1)
        s2 = eng._player_by_seat(2)
        s3 = eng._player_by_seat(3)
        s4 = eng._player_by_seat(4)
        s5 = eng._player_by_seat(5)
        for p in eng.players:
            p.hand = []

        s1.hand = [
            {"id": "w1", "type": "wine"},
            {"id": "sa", "type": "savage_assault"},
            {"id": "ab", "type": "arrow_barrage"},
            {"id": "st1", "type": "strike"},
        ]
        s2.hand = [{"id": "s2_k", "type": "strike"}]
        s3.hand = [{"id": "s3_d", "type": "dodge"}]
        s4.sealed_active = True
        s4.hand = [{"id": "s4_k", "type": "strike"}, {"id": "s4_d", "type": "dodge"}]

        # Drink Wine first -> Savage Assault must NOT consume wine buff or attacks_used_this_turn
        eng.perform_action(s1.player_id, {"type": "play_wine", "card_id": "w1"})
        eng.perform_action(s1.player_id, {"type": "play_savage_assault", "card_id": "sa"})
        self.assertTrue(s1.wine_buff)
        self.assertEqual(eng.attacks_used_this_turn, 0)

        # Clockwise prompt #1: Seat 2 has Strike -> plays it, takes 0 damage
        self.assertEqual(eng.active_prompt["type"], "aoe_respond")
        self.assertEqual(eng.active_prompt["target_seat"], 2)
        self.assertEqual(eng.active_prompt["card_needed"], "strike")
        eng.perform_action(s2.player_id, {"type": "respond_aoe", "use_card": True, "card_id": "s2_k"})
        self.assertEqual(s2.hp, 4)

        # Seat 3 (no Strike) & Seat 4 (sealed) & Seat 5 (no Strike) take 1 dmg each automatically -> prompt clears
        self.assertIsNone(eng.active_prompt)
        self.assertEqual(s3.hp, 3)
        self.assertEqual(s4.hp, 3)
        self.assertEqual(s5.hp, 3)

        # Arrow Barrage: Seat 3 has Dodge -> can defend, others take 1 dmg
        eng.perform_action(s1.player_id, {"type": "play_arrow_barrage", "card_id": "ab"})
        self.assertEqual(eng.active_prompt["type"], "aoe_respond")
        self.assertEqual(eng.active_prompt["target_seat"], 3)
        eng.perform_action(s3.player_id, {"type": "respond_aoe", "use_card": False})
        self.assertIsNone(eng.active_prompt)
        self.assertEqual(s2.hp, 3)
        self.assertEqual(s3.hp, 2)
        self.assertEqual(s4.hp, 2)
        self.assertEqual(s5.hp, 2)

        # Wine buff still available for normal Strike!
        eng.perform_action(s1.player_id, {"type": "play_strike", "card_id": "st1", "target_seat": 2})
        self.assertFalse(s1.wine_buff)
        self.assertEqual(s2.hp, 1)  # took 2 dmg (1 + wine)

        # Knight Duel blocks AOE trick cards
        knight = seat_of(eng, "knight")
        if knight.seat != s1.seat:
            s1.hand.append({"id": "sa2", "type": "savage_assault"})
            eng.perform_action(knight.player_id, {"type": "skill_knight", "target_seat": s1.seat})
            with self.assertRaises(GameError):
                eng.perform_action(s1.player_id, {"type": "play_savage_assault", "card_id": "sa2"})

    def test_dynamic_player_count_and_third_faction_cap(self):
        rng = random.Random(99)
        for n in (4, 6, 9, 13):
            chosen = select_roles_for_game(
                n,
                RoomSettings(player_count=n, role_pool_mode="random", enabled_roles=list(ALL_ROLE_ORDER)),
                rng,
            )
            self.assertEqual(len(chosen), n)
            self.assertIn("mom", chosen)
            self.assertEqual(len(set(chosen)), n)
            third_count = sum(1 for r in chosen if r in THIRD_FACTION_ROLES)
            self.assertLessEqual(third_count, 1)
            killer_count = sum(1 for r in chosen if r in KILLER_POOL_ROLES)
            self.assertGreaterEqual(killer_count, 1)

    def test_20_full_ai_games_complete_cleanly(self):
        for seed in range(1, 21):
            rng = random.Random(seed)
            p_count = 4 + (seed % 12)  # exercises 4..15 players with random 25-role / 21-card pools
            eng = GameEngine(
                make_specs(all_bots=True, count=p_count),
                settings=RoomSettings(player_count=p_count, role_pool_mode="random", enabled_roles=list(ALL_ROLE_ORDER)),
                rng=rng,
            )
            steps = 0
            while eng.phase != "game_over" and steps < 2800:
                bot_act = find_pending_bot_action(eng, rng=rng)
                self.assertIsNotNone(bot_act, f"Stalled at seed={seed}, phase={eng.phase}, prompt={eng.active_prompt}")
                bot_id, act = bot_act
                eng.perform_action(bot_id, act)
                steps += 1
            self.assertEqual(eng.phase, "game_over", f"Game did not finish in 2800 steps (seed={seed}, players={p_count})")
            self.assertIn(eng.winner, ("mom", "killer", "demon", "trickster", "bounty_solo", "echo"))

    def test_defaults_and_trickster_no_self_role_bug(self):
        ds = RoomSettings()
        self.assertFalse(ds.killer_skill_dodgeable)
        self.assertTrue(ds.allow_dead_voice)
        self.assertFalse(ds.allow_spectator_voice)
        self.assertTrue(ds.allow_spectator_chat)
        self.assertFalse(ds.show_peek_targets)
        self.assertEqual((ds.mom_faction_count, ds.killer_faction_count, ds.third_faction_count), (3, 2, 1))
        self.assertTrue(ds.spectator_god_view)
        self.assertFalse(ds.purify_cleans_skills)

        # Across 50 seeds, Trickster never disguises as viewer's own role
        for s in range(50):
            eng = GameEngine(
                make_specs(False, count=6),
                settings=RoomSettings(player_count=6, role_pool_mode="custom", enabled_roles=["mom", "guard", "killer", "cactus", "madman", "trickster"]),
                rng=random.Random(s),
            )
            trickster = seat_of(eng, "trickster")
            for p in eng.players:
                if p.seat != trickster.seat:
                    eng.perform_action(p.player_id, {"type": "peek", "target_seat": trickster.seat})
                    self.assertNotEqual(p.known_roles[trickster.seat], p.role)
                    self.assertNotEqual(p.known_roles[trickster.seat], "trickster")

    def test_wine_only_buffs_strike_and_requires_two_dodges(self):
        eng = start_playing_engine(classic_settings(initial_hp=4))
        cur = eng._player_by_seat(eng.current_seat)
        other = next(p for p in eng.players if p.seat != cur.seat and p.role != "mom")

        # Drink wine, play Slash -> wine must NOT buff Slash or be consumed!
        cur.hand = [{"id": "w1", "type": "wine"}, {"id": "sl1", "type": "slash"}, {"id": "st1", "type": "strike"}]
        other.hand = []
        eng.perform_action(cur.player_id, {"type": "play_wine", "card_id": "w1"})
        eng.perform_action(cur.player_id, {"type": "play_slash", "card_id": "sl1", "target_seat": other.seat})
        self.assertEqual(other.hp, 3)
        self.assertTrue(cur.wine_buff)

        # Wine-buffed Strike with only 1 Dodge -> cannot dodge!
        eng.attacks_used_this_turn = 0
        other.hand = [{"id": "d1", "type": "dodge"}]
        eng.perform_action(cur.player_id, {"type": "play_strike", "card_id": "st1", "target_seat": other.seat})
        self.assertIsNone(eng.active_prompt)
        self.assertEqual(other.hp, 1)

        # Wine-buffed Strike with 2 Dodges -> consumes both Dodges cleanly!
        other.hp = 4
        other.hand = [{"id": "d2", "type": "dodge"}, {"id": "d3", "type": "dodge"}]
        cur.hand = [{"id": "w2", "type": "wine"}, {"id": "st2", "type": "strike"}]
        cur.wine_used_this_turn = False
        eng.attacks_used_this_turn = 0
        eng.perform_action(cur.player_id, {"type": "play_wine", "card_id": "w2"})
        eng.perform_action(cur.player_id, {"type": "play_strike", "card_id": "st2", "target_seat": other.seat})
        self.assertEqual(eng.active_prompt["type"], "dodge")
        self.assertEqual(eng.active_prompt["dodges_required"], 2)
        eng.perform_action(other.player_id, {"type": "respond_dodge", "response_mode": "dodge"})
        self.assertEqual(other.hp, 4)
        self.assertEqual(other.hand, [])

    def test_lord_seal_defer_when_target_already_acted(self):
        roles = ["mom", "guard", "killer", "lord"]
        eng = start_playing_engine(RoomSettings(player_count=4, role_pool_mode="custom", enabled_roles=roles, initial_hp=4, skills_anytime=True))
        lord = seat_of(eng, "lord")
        guard = seat_of(eng, "guard")
        eng.current_seat = guard.seat
        eng.sub_phase = "action"
        guard.hand = [{"id": "g_ex", "type": "ex_nihilo"}, {"id": "g_d", "type": "dodge"}]

        # Guard acts during own turn, then Lord seals Guard -> deferred to next turn!
        eng.perform_action(guard.player_id, {"type": "play_ex_nihilo", "card_id": "g_ex"})
        self.assertTrue(eng.current_turn_acted)
        eng.perform_action(lord.player_id, {"type": "skill_lord", "target_seat": guard.seat})
        self.assertFalse(guard.sealed_active)
        self.assertTrue(guard.sealed_pending)

        # Next time Guard starts turn, sealed_pending promotes to sealed_active!
        eng._begin_turn(guard.seat)
        self.assertFalse(guard.sealed_pending)
        self.assertTrue(guard.sealed_active)

    def test_cactus_and_madman_roles(self):
        roles = ["mom", "guard", "killer", "cactus", "madman", "reaper"]
        eng = start_playing_engine(RoomSettings(player_count=6, role_pool_mode="custom", enabled_roles=roles, initial_hp=4, skills_anytime=True))
        cactus = seat_of(eng, "cactus")
        madman = seat_of(eng, "madman")
        guard = seat_of(eng, "guard")
        reaper = seat_of(eng, "reaper")

        # Madman skill at 2 HP -> -1 HP & +2 cards, default cooldown = 1; can trigger at 1 HP for self-save
        madman.hp = 2
        madman.hand = []
        eng.perform_action(madman.player_id, {"type": "skill_madman"})
        self.assertTrue(madman.revealed)
        self.assertEqual(madman.hp, 1)
        self.assertEqual(len(madman.hand), 2)
        self.assertEqual(madman.madman_cooldown, 2)
        with self.assertRaises(GameError):
            eng.perform_action(madman.player_id, {"type": "skill_madman"})

        # Cactus reflects Strike damage back to Guard, puts Cactus on default 1-turn cooldown
        eng.current_seat = guard.seat
        eng.sub_phase = "action"
        guard.hand = [{"id": "gs1", "type": "strike"}]
        cactus.hand = []
        eng.perform_action(guard.player_id, {"type": "play_strike", "card_id": "gs1", "target_seat": cactus.seat})
        self.assertEqual(eng.active_prompt["type"], "dodge")
        self.assertTrue(eng.active_prompt["can_cactus"])
        eng.perform_action(cactus.player_id, {"type": "respond_dodge", "response_mode": "cactus"})
        self.assertTrue(cactus.revealed)
        self.assertEqual(cactus.hp, 4)
        self.assertEqual(cactus.cactus_cooldown, 2)
        self.assertEqual(guard.hp, 3)

        # Reaper 1-HP execution bypasses Cactus completely
        cactus.cactus_cooldown = 0
        cactus.hp = 1
        eng.perform_action(reaper.player_id, {"type": "skill_reaper", "target_seat": cactus.seat})
        self.assertIsNone(eng.active_prompt)
        self.assertEqual(cactus.status, "dead")

    def test_11_new_cards_end_to_end(self):
        roles = ["mom", "guard", "killer", "lord", "cactus", "assassin"]
        eng = start_playing_engine(
            RoomSettings(player_count=6, role_pool_mode="custom", enabled_roles=roles, initial_hp=4, skills_anytime=True, purify_cleans_skills=True)
        )
        s1 = eng._player_by_seat(1)
        s2 = eng._player_by_seat(2)
        s3 = eng._player_by_seat(3)
        for p in eng.players:
            if p.role == "mom":
                p.hp = 4
            p.hand = []

        # Ensure s1, s2, s3 are non-mom seats or safe hp
        s1.hand = [
            {"id": "swap1", "type": "swap_hand"},
            {"id": "mh1", "type": "miracle_heal"},
            {"id": "ah1", "type": "anti_heal"},
            {"id": "ed1", "type": "imperial_edict"},
            {"id": "pg1", "type": "peach_garden"},
            {"id": "sa1", "type": "savage_assault"},
            {"id": "poi1", "type": "poison"},
            {"id": "ch1", "type": "chaos"},
            {"id": "pur1", "type": "purify"},
        ]
        s2.hand = [{"id": "n1", "type": "nullify"}, {"id": "ba1", "type": "borrow_arrows"}]
        s3.hand = [{"id": "stk1", "type": "strike"}]
        eng.current_seat = s1.seat
        eng.sub_phase = "action"

        # Borrow Arrows + Nullify on Savage Assault: s2 borrows arrows & gains 1 strike from s3
        eng.perform_action(s1.player_id, {"type": "play_savage_assault", "card_id": "sa1"})
        self.assertEqual(eng.active_prompt["type"], "borrow_arrows")
        eng.perform_action(s2.player_id, {"type": "respond_borrow_arrows", "use_card": True, "card_id": "ba1"})
        while eng.active_prompt and eng.active_prompt["type"] == "aoe_respond":
            t_seat = eng.active_prompt["target_seat"]
            tp = eng._player_by_seat(t_seat)
            mode = "card" if eng.active_prompt.get("can_card") else "pass"
            eng.perform_action(tp.player_id, {"type": "respond_aoe", "response_mode": mode})
        self.assertTrue(any(c["type"] == "strike" for c in s2.hand))

        # Poison is hidden & ticks after 2nd own turn end; Miracle Heal + Peach cures & heals 1!
        eng.perform_action(s1.player_id, {"type": "play_poison", "card_id": "poi1", "target_seat": s2.seat})
        v2_before = eng.get_state_for(s2.player_id)
        p2_before = next(x for x in v2_before["players"] if x["seat"] == s2.seat)
        self.assertFalse(p2_before["poison_visible"])
        s2_hp_before = s2.hp
        eng._advance_turn(s2.seat)  # 1st end -> pending=1
        self.assertFalse(s2.poison_revealed)
        eng._advance_turn(s2.seat)  # 2nd end -> active, -1 HP, revealed!
        self.assertTrue(s2.poison_revealed)
        self.assertEqual(s2.hp, s2_hp_before - 1)

        # Miracle heal + injured Peach cures poison and restores 1 HP instead of 0
        eng.current_seat = s1.seat
        eng.sub_phase = "action"
        s1.hand.append({"id": "pc_cure", "type": "peach"})
        eng.perform_action(s1.player_id, {"type": "play_miracle_heal", "card_id": "mh1", "target_seat": s2.seat})
        eng.perform_action(s1.player_id, {"type": "play_peach_heal", "card_id": "pc_cure", "target_seat": s2.seat})
        self.assertIsNone(s2.poison_stage)
        self.assertEqual(s2.hp, s2_hp_before)

        # Anti-Heal + Purify (s2 declines Nullify, then Purify cleanses own anti_heal & seal)
        eng.perform_action(s1.player_id, {"type": "play_anti_heal", "card_id": "ah1", "target_seat": s2.seat})
        if eng.active_prompt and eng.active_prompt["type"] == "nullify_trick":
            eng.perform_action(s2.player_id, {"type": "respond_nullify_trick", "use_nullify": False})
        self.assertEqual(s2.anti_heal_turns, 1)
        s1.anti_heal_turns = 1
        s1.sealed_active = True
        eng.perform_action(s1.player_id, {"type": "play_purify", "card_id": "pur1", "target_seat": s1.seat})
        self.assertEqual(s1.anti_heal_turns, 0)
        self.assertFalse(s1.sealed_active)

        # Swap Hand
        s1_cards_before = len(s1.hand)
        s3.hand = [{"id": "gift1", "type": "dodge"}]
        eng.perform_action(s1.player_id, {"type": "play_swap_hand", "card_id": "swap1", "target_seat": s3.seat})
        self.assertEqual([c["id"] for c in s1.hand], ["gift1"])
        self.assertEqual(len(s3.hand), s1_cards_before - 1)

        # Chaos redirect + consumption
        s1.hand = [{"id": "st_c", "type": "strike"}]
        s1.chaos_active = True
        eng.attacks_used_this_turn = 0
        eng.perform_action(s1.player_id, {"type": "play_strike", "card_id": "st_c", "target_seat": s3.seat})
        self.assertFalse(s1.chaos_active)

    def test_mom_passive_first_bleed_out_revives_once_and_reveals(self):
        eng = start_playing_engine(classic_settings(initial_hp=2, dying_rounds=1))
        mom = seat_of(eng, "mom")
        mom.hand = []
        mom.revealed = False

        # Drop Mom to 0 during Mom's turn -> dying Round 1
        eng.current_seat = mom.seat
        eng._apply_damage(mom.seat, 2, source_seat=None, allow_self_save=False)
        self.assertEqual(mom.status, "dying")
        prev_seat = ((mom.seat - 2) % eng.num_players) + 1
        prev = eng._player_by_seat(prev_seat)
        eng.current_seat = prev.seat
        eng.sub_phase = "action"
        eng.perform_action(prev.player_id, {"type": "end_turn"})

        # First natural bleed-out revives Mom at 1 HP & reveals identity!
        self.assertEqual(mom.status, "alive")
        self.assertEqual(mom.hp, 1)
        self.assertTrue(mom.revealed)
        self.assertTrue(mom.mom_passive_used)
        self.assertEqual(eng.phase, "playing")

        # Second bleed-out DOES kill Mom (passive is once per game)
        eng.current_seat = mom.seat
        eng._apply_damage(mom.seat, 1, source_seat=None, allow_self_save=False)
        self.assertEqual(mom.status, "dying")
        eng.current_seat = prev.seat
        eng.sub_phase = "action"
        eng.perform_action(prev.player_id, {"type": "end_turn"})
        self.assertEqual(mom.status, "dead")
        self.assertEqual(eng.phase, "game_over")
        self.assertEqual(eng.winner, "killer")

    def test_same_faction_reveal_cancels_cowboy_knight_lord_and_recovers_in_2_turns(self):
        roles = ["mom", "cowboy", "knight", "guard", "detective", "lord", "killer", "madman", "bounty"]
        eng = start_playing_engine(
            RoomSettings(
                mom_faction_count=5,
                killer_faction_count=3,
                third_faction_count=1,
                role_pool_mode="custom",
                enabled_roles=roles,
                initial_hp=4,
                skills_anytime=True,
            )
        )
        cowboy = seat_of(eng, "cowboy")
        knight = seat_of(eng, "knight")
        guard = seat_of(eng, "guard")
        detective = seat_of(eng, "detective")
        lord = seat_of(eng, "lord")
        killer = seat_of(eng, "killer")
        madman = seat_of(eng, "madman")
        bounty = seat_of(eng, "bounty")

        # 1. Cowboy locks hidden Guard -> Guard reveals -> auto-unlock + 2-turn recovery (3 decrements)
        eng.perform_action(cowboy.player_id, {"type": "skill_cowboy_lock", "target_seat": guard.seat})
        self.assertEqual(cowboy.cowboy_target_seat, guard.seat)
        eng.perform_action(guard.player_id, {"type": "skill_guard", "target_seat": cowboy.seat, "amount": 1})
        self.assertTrue(guard.revealed)
        self.assertIsNone(cowboy.cowboy_target_seat)
        self.assertEqual(cowboy.cowboy_recover_turns, 3)
        eng._begin_turn(cowboy.seat)
        self.assertTrue(cowboy.cowboy_skill_used)
        self.assertEqual(cowboy.cowboy_recover_turns, 2)
        eng._begin_turn(cowboy.seat)
        self.assertTrue(cowboy.cowboy_skill_used)
        self.assertEqual(cowboy.cowboy_recover_turns, 1)
        eng._begin_turn(cowboy.seat)
        self.assertFalse(cowboy.cowboy_skill_used)
        self.assertEqual(cowboy.cowboy_recover_turns, 0)

        # 2. Knight duels hidden Detective -> Detective targets Knight (revealing Detective!) -> auto-cancel + 2-turn recovery
        eng.perform_action(knight.player_id, {"type": "skill_knight", "target_seat": detective.seat})
        self.assertEqual(knight.knight_duel_target_seat, detective.seat)
        knight.revealed = False
        eng.perform_action(detective.player_id, {"type": "skill_detective", "target_seat": knight.seat})
        self.assertIsNone(knight.knight_duel_target_seat)
        self.assertEqual(knight.knight_recover_turns, 3)
        eng._begin_turn(knight.seat)
        eng._begin_turn(knight.seat)
        eng._begin_turn(knight.seat)
        self.assertFalse(knight.knight_skill_used)

        # 3. Lord seals Killer with sealed_pending -> Killer reveals -> pending cleared & 2-turn recovery!
        eng.current_seat = killer.seat
        eng.sub_phase = "action"
        killer.hand = [{"id": "k_ex", "type": "ex_nihilo"}]
        eng.perform_action(killer.player_id, {"type": "play_ex_nihilo", "card_id": "k_ex"})
        eng.perform_action(lord.player_id, {"type": "skill_lord", "target_seat": killer.seat})
        self.assertTrue(killer.sealed_pending)
        eng.perform_action(killer.player_id, {"type": "skill_killer", "target_seat": detective.seat})
        self.assertFalse(killer.sealed_pending)
        self.assertFalse(killer.sealed_active)
        self.assertEqual(lord.lord_recover_turns, 3)
        eng._begin_turn(lord.seat)
        eng._begin_turn(lord.seat)
        eng._begin_turn(lord.seat)
        self.assertFalse(lord.lord_skill_used)

        # 4. Bounty Hunter joined Mom does NOT auto-cancel Cowboy lock when revealed
        bounty.faction = "mom"
        bounty.bounty_joined_faction = "mom"
        bounty.revealed = False
        eng.perform_action(cowboy.player_id, {"type": "skill_cowboy_lock", "target_seat": bounty.seat})
        eng._reveal_player(bounty)
        self.assertEqual(cowboy.cowboy_target_seat, bounty.seat)

    def test_purify_arbitrary_target_miracle_revive_and_hidden_cleanse(self):
        eng = start_playing_engine(classic_settings(initial_hp=4))
        s1 = eng._player_by_seat(1)
        s2 = eng._player_by_seat(2)
        s3 = eng._player_by_seat(3)
        eng.current_seat = s1.seat
        eng.sub_phase = "action"

        s2.anti_heal_turns = 1
        s2.chaos_active = True
        s2.poison_stage = "active"
        s2.poison_revealed = True
        s2.miracle_heal_buff = True

        s3.poison_stage = "pending"
        s3.poison_ticks_remaining = 2
        s3.poison_revealed = False

        s1.hand = [
            {"id": "pur_2", "type": "purify"},
            {"id": "pur_3", "type": "purify"},
            {"id": "pur_dying", "type": "purify"},
        ]
        eng.perform_action(s1.player_id, {"type": "play_purify", "card_id": "pur_2", "target_seat": s2.seat})
        self.assertEqual(s2.anti_heal_turns, 0)
        self.assertFalse(s2.chaos_active)
        self.assertIsNone(s2.poison_stage)
        self.assertTrue(s2.miracle_heal_buff)
        self.assertNotIn("混沌", eng.logs[-1])

        eng.perform_action(s1.player_id, {"type": "play_purify", "card_id": "pur_3", "target_seat": s3.seat})
        self.assertIsNone(s3.poison_stage)  # Purify now cleanses unrevealed pending poison too!

        s2.miracle_heal_buff = True
        eng._apply_damage(s2.seat, 4, source_seat=None, allow_self_save=False)
        self.assertEqual(s2.status, "dying")
        eng.perform_action(s1.player_id, {"type": "play_purify", "card_id": "pur_dying", "target_seat": s2.seat})
        self.assertEqual(s2.status, "alive")
        self.assertEqual(s2.hp, 1)
        self.assertFalse(s2.miracle_heal_buff)

    def test_nullify_blocks_tricks_not_skills_poison_or_chaos(self):
        roles = ["mom", "loyalist", "cowboy", "guard", "killer", "cactus"]
        eng = start_playing_engine(
            RoomSettings(player_count=6, role_pool_mode="custom", enabled_roles=roles, initial_hp=4, skills_anytime=True)
        )
        cowboy = seat_of(eng, "cowboy")
        killer = seat_of(eng, "killer")
        guard = seat_of(eng, "guard")
        eng.current_seat = guard.seat
        eng.sub_phase = "action"

        killer.hand = [
            {"id": "n1", "type": "nullify"},
            {"id": "n2", "type": "nullify"},
            {"id": "n3", "type": "nullify"},
            {"id": "n4", "type": "nullify"},
            {"id": "n5", "type": "nullify"},
        ]
        guard.hand = [
            {"id": "g_st", "type": "steal"},
            {"id": "g_dm", "type": "dismantle"},
            {"id": "g_sw", "type": "swap_hand"},
            {"id": "g_ah", "type": "anti_heal"},
            {"id": "g_ed", "type": "imperial_edict"},
            {"id": "g_poi", "type": "poison"},
            {"id": "g_ch", "type": "chaos"},
        ]
        for p in eng.players:
            if p not in (guard, killer):
                p.hand = []

        for act in (
            {"type": "play_steal", "card_id": "g_st", "target_seat": killer.seat},
            {"type": "play_dismantle", "card_id": "g_dm", "target_seat": killer.seat},
            {"type": "play_swap_hand", "card_id": "g_sw", "target_seat": killer.seat},
            {"type": "play_anti_heal", "card_id": "g_ah", "target_seat": killer.seat},
            {"type": "play_imperial_edict", "card_id": "g_ed", "mode": "anti_heal_others"},
        ):
            eng.perform_action(guard.player_id, act)
            self.assertEqual(eng.active_prompt["type"], "nullify_trick")
            eng.perform_action(killer.player_id, {"type": "respond_nullify_trick", "use_nullify": True})
        self.assertEqual(killer.anti_heal_turns, 0)
        self.assertEqual(len(killer.hand), 0)

        killer.hand = [{"id": "n_keep", "type": "nullify"}]
        eng.perform_action(guard.player_id, {"type": "play_poison", "card_id": "g_poi", "target_seat": killer.seat})
        self.assertIsNone(eng.active_prompt)
        eng.perform_action(guard.player_id, {"type": "play_chaos", "card_id": "g_ch", "target_seat": killer.seat})
        self.assertIsNone(eng.active_prompt)
        self.assertEqual(len(killer.hand), 1)

        eng.perform_action(killer.player_id, {"type": "skill_killer", "target_seat": cowboy.seat})
        self.assertIsNone(eng.active_prompt)
        self.assertEqual(cowboy.hp, 3)

        cowboy.hand = [{"id": "cn1", "type": "nullify"}]
        killer.hand = [{"id": "kn1", "type": "nullify"}]
        eng.perform_action(cowboy.player_id, {"type": "skill_cowboy_lock", "target_seat": killer.seat})
        eng.perform_action(cowboy.player_id, {"type": "skill_cowboy_fire"})
        self.assertIsNone(eng.active_prompt)
        self.assertEqual(killer.hp, 3)

    def test_faction_counts_and_peek_visibility_timing(self):
        cfg = RoomSettings(
            mom_faction_count=4,
            killer_faction_count=2,
            third_faction_count=0,
            role_pool_mode="random",
            enabled_roles=list(ALL_ROLE_ORDER),
            notify_peeked=True,
            show_peek_targets=True,
        )
        self.assertEqual(cfg.player_count, 6)
        eng = GameEngine(make_specs(all_bots=False, count=6), settings=cfg, rng=random.Random(11))
        self.assertEqual(sum(1 for p in eng.players if p.faction == "mom"), 4)
        self.assertEqual(sum(1 for p in eng.players if p.faction == "killer"), 2)
        self.assertEqual(sum(1 for p in eng.players if p.faction not in ("mom", "killer")), 0)

        p1 = eng._player_by_seat(1)
        p2 = eng._player_by_seat(2)
        eng.perform_action(p1.player_id, {"type": "peek", "target_seat": 2})
        v2_mid = eng.get_state_for(p2.player_id)
        p2_mid = next(x for x in v2_mid["players"] if x["seat"] == 2)
        p1_mid = next(x for x in v2_mid["players"] if x["seat"] == 1)
        self.assertEqual(p2_mid["peeked_by"], [])
        self.assertIsNone(p1_mid["peeked_target"])

        for p in eng.players:
            if p.peeked_target is None:
                t = (p.seat % eng.num_players) + 1
                eng.perform_action(p.player_id, {"type": "peek", "target_seat": t})
        self.assertEqual(eng.phase, "playing")
        v2_post = eng.get_state_for(p2.player_id)
        p2_post = next(x for x in v2_post["players"] if x["seat"] == 2)
        p1_post = next(x for x in v2_post["players"] if x["seat"] == 1)
        self.assertIn(1, p2_post["peeked_by"])
        self.assertEqual(p1_post["peeked_target"], 2)

    def test_v14_cooldowns_and_zero_once_mode(self):
        roles = ["mom", "guard", "killer", "lord", "assassin", "reaper"]
        eng = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=roles,
                initial_hp=4,
                skills_anytime=True,
                killer_cooldown_turns=4,
                assassin_cooldown_turns=0,
            )
        )
        killer = seat_of(eng, "killer")
        assassin = seat_of(eng, "assassin")
        guard = seat_of(eng, "guard")
        lord = seat_of(eng, "lord")
        guard.hp = 4
        eng.perform_action(killer.player_id, {"type": "skill_killer", "target_seat": guard.seat})
        self.assertEqual(killer.killer_cooldown, 5)
        for _ in range(5):
            eng._begin_turn(killer.seat)
        self.assertEqual(killer.killer_cooldown, 0)
        # Ready to use a 2nd time after 4 cooldown turns (Turn 6)!
        eng.perform_action(killer.player_id, {"type": "skill_killer", "target_seat": guard.seat})
        self.assertEqual(killer.killer_cooldown, 5)

        # CD=0 -> strictly once per match
        lord.revealed = False
        eng.perform_action(assassin.player_id, {"type": "skill_assassin", "target_seat": lord.seat, "guessed_role": "guard"})
        self.assertTrue(assassin.assassin_skill_used)
        self.assertEqual(assassin.assassin_cooldown, 0)
        eng._begin_turn(assassin.seat)
        with self.assertRaises(GameError):
            eng.perform_action(assassin.player_id, {"type": "skill_assassin", "target_seat": guard.seat, "guessed_role": "guard"})

    def test_undead_immortal_stage_draw_heal_purify_no_self_save(self):
        roles = ["mom", "guard", "killer", "undead", "reaper"]
        eng = start_playing_engine(
            RoomSettings(player_count=5, role_pool_mode="custom", enabled_roles=roles, initial_hp=4, skills_anytime=True)
        )
        undead = seat_of(eng, "undead")
        guard = seat_of(eng, "guard")
        killer = seat_of(eng, "killer")

        eng.current_seat = undead.seat
        eng._apply_damage(undead.seat, 4, source_seat=None, allow_self_save=False)
        prev_seat = ((undead.seat - 2) % eng.num_players) + 1
        eng.current_seat = prev_seat
        eng.sub_phase = "action"
        eng.perform_action(eng._player_by_seat(prev_seat).player_id, {"type": "end_turn"})
        self.assertTrue(undead.undead_immortal_revealed)
        self.assertEqual(eng.current_seat, undead.seat)  # Immortal dying Undead gets normal turn!
        self.assertEqual(eng.sub_phase, "draw")
        self.assertEqual(eng.draws_remaining, 1)  # Immortal Undead only draws 1 card

        # Draw 1 card & auto-enter action phase
        eng.perform_action(undead.player_id, {"type": "draw_card"})
        self.assertEqual(eng.sub_phase, "action")

        # Cannot play Strike or Purify self, CAN Peach-heal/Purify others AND self-revive with Peach!
        killer.hp = 2
        killer.anti_heal_turns = 1
        undead.hand = [
            {"id": "u_st", "type": "strike"},
            {"id": "u_pc1", "type": "peach"},
            {"id": "u_pc2", "type": "peach"},
            {"id": "u_pur", "type": "purify"},
        ]
        with self.assertRaises(GameError):
            eng.perform_action(undead.player_id, {"type": "play_strike", "card_id": "u_st", "target_seat": guard.seat})
        with self.assertRaises(GameError):
            eng.perform_action(undead.player_id, {"type": "play_purify", "card_id": "u_pur", "target_seat": undead.seat})

        eng.perform_action(undead.player_id, {"type": "play_purify", "card_id": "u_pur", "target_seat": killer.seat})
        self.assertEqual(killer.anti_heal_turns, 0)
        eng.perform_action(undead.player_id, {"type": "play_peach_heal", "card_id": "u_pc1", "target_seat": killer.seat})
        self.assertEqual(killer.hp, 3)
        eng.perform_action(undead.player_id, {"type": "play_peach_revive", "card_id": "u_pc2", "target_seat": undead.seat})
        self.assertEqual(undead.status, "alive")
        self.assertEqual(undead.max_hp, 3)
        self.assertEqual(undead.hp, 3)

    def test_demon_kills_mom_instant_win_and_mom_dead_blocks_mom_win(self):
        eng = start_playing_engine(classic_settings(initial_hp=2, demon_duel_revivable=False))
        mom = seat_of(eng, "mom")
        demon = seat_of(eng, "demon")
        eng.perform_action(demon.player_id, {"type": "skill_demon", "target_seat": mom.seat})
        eng.perform_action(demon.player_id, {"type": "respond_duel", "choice": "rock"})
        eng.perform_action(mom.player_id, {"type": "respond_duel", "choice": "scissors"})
        # Demon killed Mom in duel -> Demon wins directly even though Killers are alive!
        self.assertEqual(eng.phase, "game_over")
        self.assertEqual(eng.winner, "demon")

        # If Mom & all non-Mom die simultaneously, Mom faction NEVER wins!
        eng2 = start_playing_engine(classic_settings(initial_hp=2))
        for p in eng2.players:
            if p.role not in ("guard",):
                p.status = "dead"
                p.hp = 0
        self.assertTrue(eng2._check_win_conditions())
        self.assertNotEqual(eng2.winner, "mom")

    def test_loyalist_revive_cd_minus1_and_bounty_trickster_draws(self):
        roles = ["mom", "loyalist", "doctor", "detective", "killer", "bounty"]
        eng = start_playing_engine(
            RoomSettings(player_count=6, role_pool_mode="custom", enabled_roles=roles, initial_hp=4, loyalist_damage=3, skills_anytime=True)
        )
        loyalist = seat_of(eng, "loyalist")
        doctor = seat_of(eng, "doctor")
        bounty = seat_of(eng, "bounty")

        # Bounty turning rogue at 1 HP draws 2 cards
        b_before = len(bounty.hand)
        eng._apply_damage(bounty.seat, 3, source_seat=None, allow_self_save=False)
        self.assertTrue(bounty.bounty_rogue)
        self.assertEqual(len(bounty.hand), b_before + 2)

        # Trickster exposed by Detective draws 2 cards
        eng_t = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "guard", "detective", "killer", "assassin", "trickster"],
                initial_hp=4,
                skills_anytime=True,
            )
        )
        detective = seat_of(eng_t, "detective")
        trickster = seat_of(eng_t, "trickster")
        t_before = len(trickster.hand)
        trickster.revealed = False
        eng_t.perform_action(detective.player_id, {"type": "skill_detective", "target_seat": trickster.seat})
        self.assertTrue(trickster.revealed)
        self.assertEqual(len(trickster.hand), t_before + 2)

        # Loyalist revived enters 4-turn CD and deals -1 damage next explosion
        for p in eng.players:
            p.hand = []
        eng.perform_action(loyalist.player_id, {"type": "skill_loyalist"})
        self.assertEqual(loyalist.status, "dying")
        # Player with miracle_heal_buff cannot purify-save themselves (must be saved by another player)
        loyalist.miracle_heal_buff = True
        loyalist.hand = [{"id": "l_pur", "type": "purify"}]
        with self.assertRaises(GameError):
            eng.perform_action(loyalist.player_id, {"type": "play_purify", "card_id": "l_pur", "target_seat": loyalist.seat})
        loyalist.hand = []
        eng.perform_action(doctor.player_id, {"type": "skill_doctor", "target_seat": loyalist.seat})
        self.assertEqual(loyalist.status, "alive")
        self.assertEqual(loyalist.loyalist_cooldown, 5)
        with self.assertRaises(GameError):
            eng.perform_action(loyalist.player_id, {"type": "skill_loyalist"})
        for _ in range(5):
            eng._begin_turn(loyalist.seat)
        self.assertEqual(loyalist.loyalist_cooldown, 0)
        n1, _ = eng._nearest_alive_neighbors(loyalist.seat)
        n1p = eng._player_by_seat(n1)
        hp_before = n1p.hp
        n1p.hand = []
        eng.perform_action(loyalist.player_id, {"type": "skill_loyalist"})
        self.assertEqual(n1p.hp, max(0, hp_before - 2))  # 3 - 1 = 2 damage

    def test_chaos_no_false_alarm_and_merged_feed(self):
        eng = start_playing_engine(classic_settings(initial_hp=4))
        s1 = eng._player_by_seat(1)
        s2 = eng._player_by_seat(2)
        eng.current_seat = s1.seat
        eng.sub_phase = "action"

        # When Chaos RNG lands on intended seat -> NO chaos_triggered event and NO [混乱] feed badge!
        s1.chaos_active = True
        s1.hand = [{"id": "st_ok", "type": "strike"}]
        s2.hand = []
        eng.rng = random.Random(0)
        # Force rng.choice to return s2
        orig_choice = eng.rng.choice
        eng.rng.choice = lambda pool: s2 if s2 in pool else orig_choice(pool)
        eng.perform_action(s1.player_id, {"type": "play_strike", "card_id": "st_ok", "target_seat": s2.seat})
        self.assertFalse(any(e["type"] == "chaos_triggered" for e in eng.events))
        self.assertFalse(any("混乱" in f["badge"] for f in eng.feed))

        # When Chaos shifts target -> merged "[混乱] 杀" feed badge and NO separate "出牌随机偏移" item!
        s1.chaos_active = True
        eng.attacks_used_this_turn = 0
        s3 = eng._player_by_seat(3)
        s3.hand = []
        s1.hand = [{"id": "st_sh", "type": "strike"}]
        eng.rng.choice = lambda pool: s3 if s3 in pool else orig_choice(pool)
        eng.perform_action(s1.player_id, {"type": "play_strike", "card_id": "st_sh", "target_seat": s2.seat})
        self.assertTrue(any(e["type"] == "chaos_triggered" for e in eng.events))
        self.assertFalse(any(f.get("target_name") == "出牌随机偏移" for f in eng.feed))
        self.assertEqual(eng.feed[-1]["badge"], "[混乱] 杀")
        self.assertEqual(eng.feed[-1]["target_seat"], s3.seat)

    def test_echo_copy_privacy_loyalist_keep_1hp_undead_self_save_and_bounty_block(self):
        eng = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "loyalist", "undead", "guard", "killer", "echo"],
                initial_hp=4,
                dying_rounds=1,
                skills_anytime=True,
                echo_cooldown_turns=4,
            )
        )
        echo = seat_of(eng, "echo")
        loyalist = seat_of(eng, "loyalist")
        undead = seat_of(eng, "undead")
        guard = seat_of(eng, "guard")
        eng.current_seat = echo.seat
        eng.sub_phase = "action"

        # Guarded against copying Bounty or Trickster (even if coerced in custom setups)
        saved_role = guard.role
        guard.role = "bounty"
        with self.assertRaises(GameError):
            eng.perform_action(echo.player_id, {"type": "skill_echo", "target_seat": guard.seat})
        guard.role = "trickster"
        with self.assertRaises(GameError):
            eng.perform_action(echo.player_id, {"type": "skill_echo", "target_seat": guard.seat})
        guard.role = saved_role

        # Copy Loyalist -> Echo reveals immediately, secret only to Echo, Loyalist self-bomb keeps 1 HP & starts 4-turn CD
        eng.perform_action(echo.player_id, {"type": "skill_echo", "target_seat": loyalist.seat})
        self.assertTrue(echo.revealed)
        self.assertEqual(echo.echo_copied_role, "loyalist")
        self.assertFalse(loyalist.revealed)

        self_state = eng.get_state_for(echo.player_id)
        other_state = eng.get_state_for(loyalist.player_id)
        spec_state = eng.get_state_for_spectator(god_view=False)
        self_me = next(x for x in self_state["players"] if x["seat"] == echo.seat)
        other_echo = next(x for x in other_state["players"] if x["seat"] == echo.seat)
        spec_echo = next(x for x in spec_state["players"] if x["seat"] == echo.seat)
        self.assertEqual(self_me["echo_copied_role"], "loyalist")
        self.assertIsNone(other_echo["echo_copied_role"])
        self.assertIsNone(spec_echo["echo_copied_role"])
        self.assertTrue(any(e["type"] == "skill_echo_secret" for e in self_state["events"]))
        self.assertFalse(any(e["type"] == "skill_echo_secret" for e in other_state["events"]))
        self.assertFalse(any(e["type"] == "skill_echo_secret" for e in spec_state["events"]))

        # Clear hands so cactus doesn't interrupt
        for p in eng.players:
            p.hand = []
        eng.perform_action(echo.player_id, {"type": "skill_loyalist"})
        self.assertEqual(echo.status, "alive")
        self.assertEqual(echo.hp, 1)  # Echo keeps 1 HP on copied loyalist self-bomb!
        self.assertIsNone(echo.echo_copied_role)
        self.assertEqual(echo.echo_cooldown, 5)

        # Wait out 4-turn CD (5 decrements), then copy Undead
        for _ in range(5):
            eng._begin_turn(echo.seat)
        self.assertEqual(echo.echo_cooldown, 0)
        echo.hp = 4
        eng.current_seat = echo.seat
        eng.sub_phase = "action"
        eng.perform_action(echo.player_id, {"type": "skill_echo", "target_seat": undead.seat})
        self.assertEqual(echo.echo_copied_role, "undead")

        # Put Echo into dying & advance 1 full round -> enters Immortal stage without reverting copy
        eng._apply_damage(echo.seat, 4, source_seat=None, allow_self_save=False)
        self.assertEqual(echo.status, "dying")
        next_s = (echo.seat % eng.num_players) + 1
        while next_s != echo.seat:
            eng.current_seat = next_s
            eng.sub_phase = "action"
            eng._finish_advance_turn(next_s)
            next_s = eng.current_seat
            if next_s == echo.seat:
                break
        self.assertTrue(echo.undead_immortal_revealed)
        self.assertEqual(echo.echo_copied_role, "undead")  # Still not reverted before revive!
        # Immortal Echo-Undead can draw normally and self-Peach revive!
        eng.sub_phase = "action"
        echo.hand = [{"id": "echo_p", "type": "peach"}]
        eng.perform_action(echo.player_id, {"type": "play_peach_revive", "card_id": "echo_p", "target_seat": echo.seat})
        self.assertEqual(echo.status, "alive")
        self.assertIsNone(echo.echo_copied_role)
        self.assertEqual(echo.echo_cooldown, 5)

    def test_vampire_mark_ticks_1357_overflow_nullify_and_dying_break(self):
        eng = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "guard", "doctor", "vampire", "killer", "demon"],
                initial_hp=4,
                skills_anytime=True,
                vampire_cooldown_turns=5,
            )
        )
        vamp = seat_of(eng, "vampire")
        tgt = seat_of(eng, "guard")
        for p in eng.players:
            p.hand = []
        eng.current_seat = vamp.seat
        eng.sub_phase = "action"

        # Cast at 4/4 HP -> tgt 3 HP, vamp remains 4/4 (NO overflow!)
        eng.perform_action(vamp.player_id, {"type": "skill_vampire", "target_seat": tgt.seat})
        self.assertEqual(tgt.hp, 3)
        self.assertEqual(vamp.hp, 4)
        self.assertEqual(vamp.vampire_cooldown, 0)  # CD starts only after mark ends

        # Take 1 damage at 4 HP -> becomes 3 HP
        eng._apply_damage(vamp.seat, 1, source_seat=None, allow_self_save=False)
        self.assertEqual(vamp.hp, 3)

        # Turn 1 drain (+1/-1), Turn 2 skip, Turn 3 blocked by nullify, Turn 4 skip, Turn 5 with anti_heal + miracle_heal
        tgt.hp = 4
        eng._begin_turn(vamp.seat)  # Tick 1: triggers drain -> tgt 3, vamp 4 (capped at max_hp)
        self.assertEqual(tgt.hp, 3)
        self.assertEqual(vamp.hp, 4)
        eng._begin_turn(vamp.seat)  # Tick 2: no drain
        self.assertEqual(tgt.hp, 3)

        tgt.hand = [{"id": "n_drain", "type": "nullify"}]
        eng._begin_turn(vamp.seat)  # Tick 3: prompts nullify_trick for tgt
        self.assertEqual(eng.active_prompt["type"], "nullify_trick")
        eng.perform_action(tgt.player_id, {"type": "respond_nullify_trick", "use_nullify": True})
        self.assertEqual(tgt.hp, 3)
        self.assertEqual(vamp.hp, 4)

        eng._begin_turn(vamp.seat)  # Tick 4: no drain
        vamp.hp = 3
        vamp.anti_heal_turns = 2
        vamp.miracle_heal_buff = True
        eng._begin_turn(vamp.seat)  # Tick 5: drains 1 & miracle heals through anti-heal -> vamp 4 (no overflow)!
        self.assertEqual(tgt.hp, 2)
        self.assertEqual(vamp.hp, 4)
        self.assertFalse(vamp.miracle_heal_buff)

        tgt.hp = 4
        eng._begin_turn(vamp.seat)  # Tick 6
        eng._begin_turn(vamp.seat)  # Tick 7: tgt 3
        self.assertEqual(tgt.hp, 3)
        eng._begin_turn(vamp.seat)  # Tick 8: mark expires & 5-turn CD starts (6 decrements)!
        self.assertIsNone(vamp.vampire_mark_target_seat)
        self.assertEqual(vamp.vampire_cooldown, 6)

        # Verify dying breaks mark early & starts CD immediately
        for _ in range(6):
            eng._begin_turn(vamp.seat)
        self.assertEqual(vamp.vampire_cooldown, 0)
        tgt.hp = 1
        eng.current_seat = vamp.seat
        eng.sub_phase = "action"
        eng.perform_action(vamp.player_id, {"type": "skill_vampire", "target_seat": tgt.seat})
        self.assertEqual(tgt.status, "dying")
        self.assertIsNone(vamp.vampire_mark_target_seat)
        self.assertEqual(vamp.vampire_cooldown, 6)

    def test_ghost_void_cleanse_locks_immunity_and_no_outgoing_damage(self):
        eng = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "cowboy", "knight", "ghost", "lord", "demon"],
                initial_hp=4,
                skills_anytime=True,
                ghost_cooldown_turns=5,
                lord_cooldown_turns=0,
            )
        )
        ghost = seat_of(eng, "ghost")
        cowboy = seat_of(eng, "cowboy")
        knight = seat_of(eng, "knight")
        lord = seat_of(eng, "lord")
        mom = seat_of(eng, "mom")
        for p in eng.players:
            p.hand = []

        eng.current_seat = cowboy.seat
        eng.sub_phase = "action"
        eng.perform_action(cowboy.player_id, {"type": "skill_cowboy_lock", "target_seat": ghost.seat})
        eng.perform_action(knight.player_id, {"type": "skill_knight", "target_seat": ghost.seat})
        eng.perform_action(lord.player_id, {"type": "skill_lord", "target_seat": ghost.seat})
        ghost.poison_stage = "active"
        ghost.poison_ticks_remaining = 0
        ghost.anti_heal_turns = 2
        ghost.chaos_active = True

        # Ghost can cast 遁入虚空 even when sealed -> cleanses debuffs + unlocks Cowboy/Knight/Lord (all 0-CD here -> 2-turn recovery!)
        # Ghost CD does NOT start until after the 2 Void turns finish!
        eng.perform_action(ghost.player_id, {"type": "skill_ghost"})
        self.assertEqual(ghost.ghost_void_turns, 2)
        self.assertEqual(ghost.ghost_cooldown, 0)
        with self.assertRaises(GameError):
            eng.perform_action(ghost.player_id, {"type": "skill_ghost"})
        self.assertIsNone(ghost.poison_stage)
        self.assertEqual(ghost.anti_heal_turns, 0)
        self.assertFalse(ghost.chaos_active)
        self.assertFalse(ghost.sealed_active)
        self.assertIsNone(cowboy.cowboy_target_seat)
        self.assertEqual(cowboy.cowboy_recover_turns, 3)
        self.assertIsNone(knight.knight_duel_target_seat)
        self.assertEqual(knight.knight_recover_turns, 3)
        self.assertEqual(lord.lord_recover_turns, 3)

        # Others cannot target Ghost with cards/skills and AOE / Edict skips Ghost
        eng.current_seat = mom.seat
        eng.sub_phase = "action"
        mom.hand = [
            {"id": "st_g", "type": "strike"},
            {"id": "sa_g", "type": "savage_assault"},
            {"id": "ed_g", "type": "imperial_edict"},
        ]
        with self.assertRaises(GameError):
            eng.perform_action(mom.player_id, {"type": "play_strike", "card_id": "st_g", "target_seat": ghost.seat})
        eng.perform_action(mom.player_id, {"type": "play_savage_assault", "card_id": "sa_g"})
        self.assertEqual(ghost.hp, 4)  # skipped cleanly with no prompt
        eng.perform_action(mom.player_id, {"type": "play_imperial_edict", "card_id": "ed_g", "mode": "draw_all"})
        self.assertEqual(len(ghost.hand), 0)  # Ghost skipped by Imperial Edict too!

        # Ghost cannot deal damage while in Void
        eng.current_seat = ghost.seat
        eng.sub_phase = "action"
        ghost.hand = [{"id": "g_st", "type": "strike"}, {"id": "g_ex", "type": "ex_nihilo"}]
        with self.assertRaises(GameError):
            eng.perform_action(ghost.player_id, {"type": "play_strike", "card_id": "g_st", "target_seat": mom.seat})
        # Non-damage cards work normally
        eng.perform_action(ghost.player_id, {"type": "play_ex_nihilo", "card_id": "g_ex"})
        self.assertGreaterEqual(len(ghost.hand), 2)

        # Void ticks 2 -> 1 -> 0, ONLY then starts 5-turn CD, then 5 more turns resets CD to 0
        eng._begin_turn(ghost.seat)
        self.assertEqual(ghost.ghost_void_turns, 1)
        self.assertEqual(ghost.ghost_cooldown, 0)
        eng._begin_turn(ghost.seat)
        self.assertEqual(ghost.ghost_void_turns, 0)
        self.assertEqual(ghost.ghost_cooldown, 6)
        for rem in (5, 4, 3, 2, 1, 0):
            eng._begin_turn(ghost.seat)
            self.assertEqual(ghost.ghost_cooldown, rem)

    def test_succubus_charm_mom_expose_hidden_faction_convert_and_dying_revive(self):
        eng = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "guard", "doctor", "succubus", "killer", "demon"],
                initial_hp=4,
                skills_anytime=True,
                succubus_cooldown_turns=4,
            )
        )
        mom = seat_of(eng, "mom")
        guard = seat_of(eng, "guard")
        succ = seat_of(eng, "succubus")
        doc = seat_of(eng, "doctor")
        eng.current_seat = succ.seat
        eng.sub_phase = "action"

        # Hidden Mom at 1 HP -> reveals Mom without converting faction, and Succubus draws 2 cards
        mom.hp = 1
        before_hand = len(succ.hand)
        eng.perform_action(succ.player_id, {"type": "skill_succubus", "target_seat": mom.seat})
        self.assertTrue(mom.revealed)
        self.assertEqual(mom.faction, "mom")
        self.assertEqual(len(succ.hand), before_hand + 2)
        # Reset CD & verify revealed Mom CANNOT be selected
        for _ in range(5):
            eng._begin_turn(succ.seat)
        with self.assertRaises(GameError):
            eng.perform_action(succ.player_id, {"type": "skill_succubus", "target_seat": mom.seat})

        # Charm dying Guard -> revives Guard at 1 HP, converts faction to killer, keeps Guard role hidden!
        guard.status = "dying"
        guard.hp = 0
        guard.revealed = False
        doc.revealed = False
        eng.perform_action(succ.player_id, {"type": "skill_succubus", "target_seat": guard.seat})
        self.assertEqual(guard.status, "alive")
        self.assertEqual(guard.hp, 1)
        self.assertEqual(guard.faction, "killer")
        self.assertTrue(guard.charmed_to_killer)
        self.assertFalse(guard.revealed)

        # Public viewer sees killer faction on charmed player, WITHOUT knowing their original role!
        doc_view = eng.get_state_for(doc.player_id)
        doc_guard_view = next(x for x in doc_view["players"] if x["seat"] == guard.seat)
        self.assertIsNone(doc_guard_view["role"])
        self.assertEqual(doc_guard_view["faction"], "killer")
        # Charmed Guard still retains Guard active skill and can even heal Killer teammate!
        guard.hp = 2
        killer = seat_of(eng, "killer")
        killer.hp = 2
        eng.perform_action(guard.player_id, {"type": "skill_guard", "target_seat": killer.seat, "amount": 1})
        self.assertEqual(killer.hp, 3)

    def test_alchemist_charges_convert_different_type_and_zero_mode(self):
        eng = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "alchemist", "guard", "killer", "assassin", "demon"],
                initial_hp=4,
                skills_anytime=True,
                alchemist_cooldown_turns=4,
            )
        )
        alch = seat_of(eng, "alchemist")
        guard = seat_of(eng, "guard")
        eng.current_seat = alch.seat
        eng.sub_phase = "action"
        alch.hand = [
            {"id": "a1", "type": "strike"},
            {"id": "a2", "type": "strike"},
            {"id": "a3", "type": "dodge"},
        ]
        eng.perform_action(alch.player_id, {"type": "skill_alchemist", "card_ids": ["a1", "a2"]})
        self.assertEqual(alch.alchemist_charges, 1)
        self.assertEqual(alch.alchemist_recharge_turns, 5)
        self.assertEqual(len(alch.hand), 3)
        # New cards transformed from a1/a2 cannot be "strike"!
        converted = [c for c in alch.hand if c["id"] != "a3"]
        self.assertTrue(all(c["type"] != "strike" for c in converted))
        # Cannot cast a second time on the SAME player's turn
        with self.assertRaises(GameError):
            eng.perform_action(alch.player_id, {"type": "skill_alchemist", "card_ids": ["a3"]})
        # On another player's turn (with skills_anytime=True), can use 2nd charge!
        eng._begin_turn(guard.seat)
        eng.sub_phase = "action"
        eng.perform_action(alch.player_id, {"type": "skill_alchemist", "card_ids": ["a3"]})
        self.assertEqual(alch.alchemist_charges, 0)
        # 4 cooldown turns (Turn N+5) recovers 1 charge
        for _ in range(5):
            eng._begin_turn(alch.seat)
        self.assertEqual(alch.alchemist_charges, 1)

        # CD=0 mode -> starts with 2 charges and NEVER recharges
        eng0 = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "alchemist", "guard", "killer", "assassin", "demon"],
                alchemist_cooldown_turns=0,
            )
        )
        alch0 = seat_of(eng0, "alchemist")
        self.assertEqual(alch0.alchemist_charges, 2)
        eng0._begin_turn(alch0.seat)
        alch0.hand = [{"id": "z1", "type": "strike"}, {"id": "z2", "type": "dodge"}]
        eng0.sub_phase = "action"
        eng0.perform_action(alch0.player_id, {"type": "skill_alchemist", "card_ids": ["z1"]})
        self.assertEqual(alch0.alchemist_charges, 1)
        self.assertEqual(alch0.alchemist_recharge_turns, 0)

    def test_bishop_blessing_immediate_self_3_effects_and_damage_boost(self):
        eng = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "bishop", "guard", "killer", "assassin", "demon"],
                initial_hp=4,
                skills_anytime=True,
                bishop_cooldown_turns=3,
            )
        )
        bishop = seat_of(eng, "bishop")
        killer = seat_of(eng, "killer")
        for p in eng.players:
            p.hand = []
        eng.current_seat = bishop.seat
        eng.sub_phase = "action"

        # Test healing sub-branches deterministically via _trigger_bishop_blessing
        bishop.anti_heal_turns = 2
        bishop.hp = 3
        eng._trigger_bishop_blessing(bishop, effect_choice="heal")  # Cleanses anti_heal first!
        self.assertEqual(bishop.anti_heal_turns, 0)
        self.assertEqual(bishop.hp, 3)

        eng._trigger_bishop_blessing(bishop, effect_choice="heal")  # Now heals +1 to 4/4!
        self.assertEqual(bishop.hp, 4)

        eng._trigger_bishop_blessing(bishop, effect_choice="heal")  # Full HP + no anti-heal -> miracle_heal!
        self.assertTrue(bishop.miracle_heal_buff)

        # Self-cast on own turn immediately triggers 1st blessing and leaves 2; CD does NOT start yet!
        eng.perform_action(bishop.player_id, {"type": "skill_bishop", "target_seat": bishop.seat})
        self.assertEqual(bishop.bishop_blessing_turns, 2)
        self.assertEqual(bishop.bishop_effect_target_seat, bishop.seat)
        self.assertEqual(bishop.bishop_cooldown, 0)
        with self.assertRaises(GameError):
            eng.perform_action(bishop.player_id, {"type": "skill_bishop", "target_seat": killer.seat})

        # Next 2 turns finish the blessing, and ONLY when blessing ends does 3-turn CD start!
        eng._begin_turn(bishop.seat)
        self.assertEqual(bishop.bishop_blessing_turns, 1)
        self.assertEqual(bishop.bishop_cooldown, 0)
        eng._begin_turn(bishop.seat)
        self.assertEqual(bishop.bishop_blessing_turns, 0)
        self.assertIsNone(bishop.bishop_effect_target_seat)
        self.assertEqual(bishop.bishop_cooldown, 4)
        for rem in (3, 2, 1, 0):
            eng._begin_turn(bishop.seat)
            self.assertEqual(bishop.bishop_cooldown, rem)

        # +1 damage boost boosts next attack damage & expires at turn end
        eng.sub_phase = "action"
        bishop.bishop_damage_boost = 1
        killer.hp = 4
        bishop.hand = [{"id": "b_st", "type": "strike"}]
        eng.perform_action(bishop.player_id, {"type": "play_strike", "card_id": "b_st", "target_seat": killer.seat})
        self.assertEqual(killer.hp, 2)  # 1 base + 1 bishop boost = 2 dmg!
        self.assertEqual(bishop.bishop_damage_boost, 0)

    def test_emperor_decree_discard_3_and_4_turn_protection(self):
        eng = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "emperor", "guard", "killer", "assassin", "demon"],
                initial_hp=4,
                skills_anytime=True,
                emperor_cooldown_turns=4,
            )
        )
        emp = seat_of(eng, "emperor")
        killer = seat_of(eng, "killer")
        for p in eng.players:
            p.hand = []
        eng.current_seat = emp.seat
        eng.sub_phase = "action"

        # 0-hand activation allowed, cleanses poison/anti-heal/chaos, lasts 2 turns, CD starts only after 2 turns finish!
        emp.anti_heal_turns = 2
        emp.poison_stage = "active"
        emp.chaos_active = True
        eng.perform_action(emp.player_id, {"type": "skill_emperor"})
        self.assertEqual(emp.anti_heal_turns, 0)
        self.assertIsNone(emp.poison_stage)
        self.assertFalse(emp.chaos_active)
        self.assertEqual(emp.emperor_ward_turns, 2)
        self.assertEqual(emp.emperor_cooldown, 0)

        # Killer cannot poison/chaos/anti-heal/steal/dismantle Emperor, BUT CAN Duel and deal damage (Strike & AOE)!
        eng.current_seat = killer.seat
        eng.sub_phase = "action"
        killer.hand = [
            {"id": "k_st", "type": "strike"},
            {"id": "k_po", "type": "poison"},
            {"id": "k_ch", "type": "chaos"},
            {"id": "k_sw", "type": "swap_hand"},
            {"id": "k_sa", "type": "savage_assault"},
        ]
        with self.assertRaises(GameError):
            eng.perform_action(killer.player_id, {"type": "play_poison", "card_id": "k_po", "target_seat": emp.seat})
        with self.assertRaises(GameError):
            eng.perform_action(killer.player_id, {"type": "play_chaos", "card_id": "k_ch", "target_seat": emp.seat})
        with self.assertRaises(GameError):
            eng.perform_action(killer.player_id, {"type": "play_swap_hand", "card_id": "k_sw", "target_seat": emp.seat})
        # Damage works normally!
        eng.perform_action(killer.player_id, {"type": "play_strike", "card_id": "k_st", "target_seat": emp.seat})
        self.assertEqual(emp.hp, 3)
        eng.perform_action(killer.player_id, {"type": "play_savage_assault", "card_id": "k_sa"})
        self.assertEqual(emp.hp, 2)
        eng.perform_action(killer.player_id, {"type": "skill_killer", "target_seat": emp.seat})
        self.assertEqual(emp.hp, 1)

        # 2 Emperor turns tick 2 -> 1 -> 0, THEN start 4-turn CD (5 decrements)!
        eng._begin_turn(emp.seat)
        self.assertEqual(emp.emperor_ward_turns, 1)
        self.assertEqual(emp.emperor_cooldown, 0)
        eng._begin_turn(emp.seat)
        self.assertEqual(emp.emperor_ward_turns, 0)
        self.assertEqual(emp.emperor_cooldown, 5)
        for rem in (4, 3, 2, 1, 0):
            eng._begin_turn(emp.seat)
            self.assertEqual(emp.emperor_cooldown, rem)

    def test_thief_steal_all_cards_alive_dying_dead_and_empty_hand_reject(self):
        eng = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "guard", "doctor", "thief", "killer", "demon"],
                initial_hp=4,
                skills_anytime=True,
            )
        )
        self.assertEqual(eng.settings.ghost_cooldown_turns, 5)
        self.assertEqual(eng.settings.thief_cooldown_turns, 3)
        thief = seat_of(eng, "thief")
        guard = seat_of(eng, "guard")
        eng.current_seat = thief.seat
        eng.sub_phase = "action"
        thief.hand = []

        # Cannot target 0-hand player
        guard.hand = []
        with self.assertRaises(GameError):
            eng.perform_action(thief.player_id, {"type": "skill_thief", "target_seat": guard.seat})

        # Mark guard DEAD with cards remaining -> Thief still takes ALL cards, reveals identity, enters default 3-turn CD!
        guard.status = "dead"
        guard.hand = [
            {"id": "g1", "type": "peach"},
            {"id": "g2", "type": "dodge"},
            {"id": "g3", "type": "nullify"},
        ]
        eng.perform_action(thief.player_id, {"type": "skill_thief", "target_seat": guard.seat})
        self.assertTrue(thief.revealed)
        self.assertEqual(len(guard.hand), 0)
        self.assertEqual(len(thief.hand), 3)
        self.assertEqual(thief.thief_cooldown, 4)
        self.assertIn("盗窃", eng.feed[-1]["badge"])
        self.assertEqual(eng.feed[-1]["target_seat"], guard.seat)

    def test_anti_heal_does_not_block_mom_passive_or_revive_and_self_save(self):
        eng = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "guard", "doctor", "killer", "assassin", "demon"],
                initial_hp=4,
                dying_rounds=1,
                skills_anytime=True,
            )
        )
        mom = seat_of(eng, "mom")
        guard = seat_of(eng, "guard")
        doc = seat_of(eng, "doctor")
        for p in eng.players:
            p.hand = []

        # 1. Alive healing STILL blocked by anti_heal_turns
        guard.hp = 2
        guard.anti_heal_turns = 2
        eng.current_seat = mom.seat
        eng.sub_phase = "action"
        mom.hand = [{"id": "ah_p", "type": "peach"}]
        with self.assertRaises(GameError):
            eng.perform_action(mom.player_id, {"type": "play_peach_heal", "card_id": "ah_p", "target_seat": guard.seat})

        # 2. Dying self-save works even under anti_heal_turns!
        guard.hand = [{"id": "g_self_p", "type": "peach"}]
        eng._apply_damage(guard.seat, 2, source_seat=None, allow_self_save=True)
        self.assertIsNotNone(eng.active_prompt)
        self.assertEqual(eng.active_prompt["type"], "self_save")
        eng.perform_action(guard.player_id, {"type": "respond_self_save", "use_peach": True, "card_id": "g_self_p"})
        self.assertEqual(guard.status, "alive")
        self.assertEqual(guard.hp, 1)

        # 3. Teammate Peach revive works under anti_heal_turns!
        guard.status = "dying"
        guard.hp = 0
        guard.anti_heal_turns = 2
        eng.perform_action(mom.player_id, {"type": "play_peach_revive", "card_id": "ah_p", "target_seat": guard.seat})
        self.assertEqual(guard.status, "alive")

        # 4. Purify + miracle_heal_buff revive works under anti_heal_turns!
        guard.status = "dying"
        guard.hp = 0
        guard.anti_heal_turns = 2
        guard.miracle_heal_buff = True
        mom.hand = [{"id": "m_pur", "type": "purify"}]
        eng.perform_action(mom.player_id, {"type": "play_purify", "card_id": "m_pur", "target_seat": guard.seat})
        self.assertEqual(guard.status, "alive")

        # 5. Doctor revive works under anti_heal_turns!
        guard.status = "dead"
        guard.hp = 0
        guard.anti_heal_turns = 2
        eng.perform_action(doc.player_id, {"type": "skill_doctor", "target_seat": guard.seat})
        self.assertEqual(guard.status, "alive")

        # 6. Mom passive revive still triggers cleanly under anti_heal_turns!
        mom.anti_heal_turns = 2
        mom.dying_trigger_seat = mom.seat
        eng._apply_damage(mom.seat, mom.hp, source_seat=None, allow_self_save=False)
        self.assertEqual(mom.status, "dying")
        next_s = (mom.seat % eng.num_players) + 1
        while next_s != mom.seat:
            eng.current_seat = next_s
            eng.sub_phase = "action"
            eng._finish_advance_turn(next_s)
            next_s = eng.current_seat
            if next_s == mom.seat:
                break
        self.assertEqual(mom.status, "alive")
        self.assertEqual(mom.hp, 1)
        self.assertTrue(mom.mom_passive_used)

    def test_v143_patch_rules_comprehensive(self):
        # 1. Alchemist default CD == 3 & all third-party factions display "独立阵营"
        self.assertEqual(RoomSettings().alchemist_cooldown_turns, 3)
        for fid in ("demon", "trickster", "bounty_solo", "echo", "third"):
            self.assertEqual(FACTION_NAMES[fid], "独立阵营")

        # 2. Bounty charmed by Succubus NEVER re-triggers lone wolf when dropping to 1 HP again,
        #    and ALWAYS displays "杀手阵营" even if previously revealed as rogue!
        eng_b = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "guard", "succubus", "killer", "assassin", "bounty"],
                initial_hp=4,
                skills_anytime=True,
                succubus_cooldown_turns=4,
            )
        )
        bounty = seat_of(eng_b, "bounty")
        succ_b = seat_of(eng_b, "succubus")
        guard_b = seat_of(eng_b, "guard")
        eng_b._apply_damage(bounty.seat, 3, source_seat=None, allow_self_save=False)
        self.assertTrue(bounty.bounty_rogue)
        self.assertTrue(bounty.revealed)
        self.assertEqual(bounty.faction, "bounty_solo")

        eng_b.current_seat = succ_b.seat
        eng_b.sub_phase = "action"
        eng_b.perform_action(succ_b.player_id, {"type": "skill_succubus", "target_seat": bounty.seat})
        self.assertFalse(bounty.bounty_rogue)
        self.assertTrue(bounty.charmed_to_killer)
        self.assertEqual(bounty.faction, "killer")
        b_view = next(x for x in eng_b.get_state_for(guard_b.player_id)["players"] if x["seat"] == bounty.seat)
        self.assertEqual(b_view["faction"], "killer")
        self.assertEqual(b_view["faction_name"], "杀手阵营")

        bounty.hp = 3
        eng_b._apply_damage(bounty.seat, 2, source_seat=None, allow_self_save=False)
        self.assertEqual(bounty.hp, 1)
        self.assertFalse(bounty.bounty_rogue)
        self.assertEqual(bounty.faction, "killer")

        # 3. Ghost in Void cannot play Poison or Chaos
        eng_g = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "guard", "doctor", "ghost", "killer", "demon"],
                initial_hp=4,
                skills_anytime=True,
            )
        )
        ghost = seat_of(eng_g, "ghost")
        mom_g = seat_of(eng_g, "mom")
        eng_g.current_seat = ghost.seat
        eng_g.sub_phase = "action"
        eng_g.perform_action(ghost.player_id, {"type": "skill_ghost"})
        ghost.hand = [{"id": "gp", "type": "poison"}, {"id": "gc", "type": "chaos"}, {"id": "gs", "type": "strike"}]
        # Ghost in Void CAN play poison & chaos, while still blocked from dealing damage!
        eng_g.perform_action(ghost.player_id, {"type": "play_poison", "card_id": "gp", "target_seat": mom_g.seat})
        eng_g.perform_action(ghost.player_id, {"type": "play_chaos", "card_id": "gc", "target_seat": mom_g.seat})
        with self.assertRaises(GameError):
            eng_g.perform_action(ghost.player_id, {"type": "play_strike", "card_id": "gs", "target_seat": mom_g.seat})

        # 4. Immortal Undead can be killed by Wine Strike & Crossbow first Wine shot,
        #    and can defend Slash OR Wine Strike with 1 Dodge OR 1 Nullify!
        eng_u = start_playing_engine(
            RoomSettings(
                player_count=5,
                role_pool_mode="custom",
                enabled_roles=["mom", "guard", "killer", "undead", "demon"],
                initial_hp=4,
                skills_anytime=True,
            )
        )
        mom_u = seat_of(eng_u, "mom")
        guard_u = seat_of(eng_u, "guard")
        undead_u = seat_of(eng_u, "undead")
        eng_u.current_seat = undead_u.seat
        eng_u._apply_damage(undead_u.seat, 4, source_seat=None, allow_self_save=False)
        prev_u = ((undead_u.seat - 2) % eng_u.num_players) + 1
        eng_u.current_seat = prev_u
        eng_u.sub_phase = "action"
        eng_u.perform_action(eng_u._player_by_seat(prev_u).player_id, {"type": "end_turn"})
        self.assertTrue(undead_u.undead_immortal_revealed)

        # Undead defends Slash using 1 Nullify
        eng_u.current_seat = mom_u.seat
        eng_u.sub_phase = "action"
        eng_u.attacks_used_this_turn = 0
        mom_u.hand = [{"id": "msl", "type": "slash"}, {"id": "mw", "type": "wine"}, {"id": "mst", "type": "strike"}]
        undead_u.hand = [{"id": "unul", "type": "nullify"}, {"id": "udg", "type": "dodge"}]
        eng_u.perform_action(mom_u.player_id, {"type": "play_slash", "card_id": "msl", "target_seat": undead_u.seat})
        self.assertEqual(eng_u.active_prompt["type"], "dodge")
        self.assertTrue(eng_u.active_prompt["can_nullify"])
        self.assertTrue(eng_u.active_prompt["can_dodge"])
        eng_u.perform_action(undead_u.player_id, {"type": "respond_dodge", "response_mode": "nullify"})
        self.assertEqual(undead_u.status, "dying")

        # Wine Strike -> requires only 1 Dodge (or 1 Nullify) to survive; empty-handed Undead dies!
        eng_u.attacks_used_this_turn = 0
        eng_u.perform_action(mom_u.player_id, {"type": "play_wine", "card_id": "mw"})
        eng_u.perform_action(mom_u.player_id, {"type": "play_strike", "card_id": "mst", "target_seat": undead_u.seat})
        self.assertEqual(eng_u.active_prompt["kind"], "undead_wine_strike")
        self.assertEqual(eng_u.active_prompt["dodges_required"], 1)
        eng_u.perform_action(undead_u.player_id, {"type": "respond_dodge", "response_mode": "dodge"})
        self.assertEqual(undead_u.status, "dying")

        # Crossbow + Wine Strike kills defenseless Immortal Undead
        eng_u.current_seat = guard_u.seat
        eng_u.sub_phase = "action"
        eng_u.attacks_used_this_turn = 0
        undead_u.hand = []
        guard_u.hand = [
            {"id": "gw", "type": "wine"},
            {"id": "gxb", "type": "crossbow"},
            {"id": "gst", "type": "strike"},
        ]
        eng_u.perform_action(guard_u.player_id, {"type": "play_wine", "card_id": "gw"})
        eng_u.perform_action(
            guard_u.player_id,
            {"type": "play_crossbow", "card_id": "gxb", "target_seat": undead_u.seat, "strike_ids": ["gst"]},
        )
        self.assertEqual(undead_u.status, "dead")

        # 5. Echo copies Succubus -> draws 1 when exposing Mom, or charms target into Echo "echo" ("独立阵营") & shared win!
        eng_e = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "guard", "doctor", "succubus", "killer", "echo"],
                initial_hp=4,
                skills_anytime=True,
                echo_cooldown_turns=4,
            )
        )
        echo = seat_of(eng_e, "echo")
        mom_e = seat_of(eng_e, "mom")
        succ_e = seat_of(eng_e, "succubus")
        guard_e = seat_of(eng_e, "guard")
        eng_e.current_seat = echo.seat
        eng_e.sub_phase = "action"
        eng_e.perform_action(echo.player_id, {"type": "skill_echo", "target_seat": succ_e.seat})
        mom_e.hp = 1
        echo_before_hand = len(echo.hand)
        eng_e.perform_action(echo.player_id, {"type": "skill_succubus", "target_seat": mom_e.seat})
        self.assertTrue(mom_e.revealed)
        self.assertEqual(mom_e.faction, "mom")
        self.assertEqual(len(echo.hand), echo_before_hand + 2)

        # Reset Echo CD & copy Succubus again -> charm dying Guard into Echo "echo" ("独立阵营")
        for _ in range(5):
            eng_e._begin_turn(echo.seat)
        eng_e.sub_phase = "action"
        eng_e.perform_action(echo.player_id, {"type": "skill_echo", "target_seat": succ_e.seat})
        guard_e.hp = 1
        eng_e.perform_action(echo.player_id, {"type": "skill_succubus", "target_seat": guard_e.seat})
        self.assertEqual(guard_e.faction, "echo")
        self.assertTrue(guard_e.charmed_to_echo)
        g_view = next(x for x in eng_e.get_state_for(succ_e.player_id)["players"] if x["seat"] == guard_e.seat)
        self.assertIsNone(g_view["role"])
        self.assertEqual(g_view["faction"], "echo")
        self.assertEqual(g_view["faction_name"], "独立阵营")

        # Eliminate all non-echo players -> Echo & charmed Guard win together immediately!
        for p in eng_e.players:
            if p.faction != "echo":
                p.status = "dead"
                p.hp = 0
        self.assertTrue(eng_e._check_win_conditions())
        self.assertEqual(eng_e.phase, "game_over")
        self.assertEqual(eng_e.winner, "echo")
        self.assertEqual(eng_e.get_state_for(echo.player_id)["winner_name"], "独立阵营")

    def test_v144_audit_bugfixes_and_privacy(self):
        # 1. Priority 4 must NOT bypass Mom's unspent passive revive!
        eng_p4 = start_playing_engine(classic_settings(initial_hp=2, dying_rounds=1))
        mom = seat_of(eng_p4, "mom")
        guard = seat_of(eng_p4, "guard")
        killer = seat_of(eng_p4, "killer")
        assassin = seat_of(eng_p4, "assassin")
        loyalist = seat_of(eng_p4, "loyalist")
        demon = seat_of(eng_p4, "demon")
        guard.status = "dead"
        loyalist.status = "dead"
        demon.status = "dead"
        killer.known_roles[assassin.seat] = "assassin"
        assassin.known_roles[killer.seat] = "killer"
        eng_p4._apply_damage(mom.seat, mom.hp, source_seat=killer.seat, allow_self_save=False)
        self.assertEqual(mom.status, "dying")
        self.assertEqual(eng_p4.phase, "playing")  # NOT prematurely won by Priority 4!

        # 2. All-dying softlock prevention -> steps dying countdown until Mom revives cleanly
        eng_ad = start_playing_engine(classic_settings(initial_hp=2, dying_rounds=2))
        m2 = seat_of(eng_ad, "mom")
        k2 = seat_of(eng_ad, "killer")
        for p in eng_ad.players:
            if p not in (m2, k2):
                p.status = "dead"
                p.hp = 0
        eng_ad.current_seat = k2.seat
        eng_ad._handle_zero_hp(m2, force_instant_dead=False)
        eng_ad._handle_zero_hp(k2, force_instant_dead=False)
        m2.dying_rounds_left = 1
        k2.dying_rounds_left = 2
        eng_ad._advance_turn(k2.seat)
        self.assertEqual(m2.status, "alive")
        self.assertEqual(m2.hp, 1)

        # 3. Assassin killing off-turn current_seat advances turn & player_dead redacts hidden role
        eng_as = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "guard", "doctor", "killer", "assassin", "demon"],
                initial_hp=4,
                skills_anytime=True,
                reveal_on_death=False,
            )
        )
        as_p = seat_of(eng_as, "assassin")
        doc = seat_of(eng_as, "doctor")
        grd = seat_of(eng_as, "guard")
        doc.hp = 1
        doc.revealed = False
        grd.revealed = False
        eng_as.current_seat = doc.seat
        eng_as.sub_phase = "action"
        eng_as.perform_action(as_p.player_id, {"type": "skill_assassin", "target_seat": doc.seat, "guessed_role": "doctor"})
        self.assertEqual(doc.status, "dead")
        self.assertNotEqual(eng_as.current_seat, doc.seat)

        eng_pv = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "guard", "doctor", "killer", "assassin", "demon"],
                initial_hp=1,
                reveal_on_death=False,
            )
        )
        d_pv = seat_of(eng_pv, "doctor")
        g_pv = seat_of(eng_pv, "guard")
        d_pv.revealed = False
        eng_pv._mark_thoroughly_dead(d_pv, badge="阵亡", target_text="test")
        g_events = eng_pv.get_state_for(g_pv.player_id)["events"]
        dead_evts = [e for e in g_events if e["type"] == "player_dead" and e["seat"] == d_pv.seat]
        self.assertTrue(dead_evts)
        self.assertIsNone(dead_evts[-1]["role"])
        spec_events = eng_pv.get_state_for_spectator(god_view=False)["events"]
        self.assertIsNone([e for e in spec_events if e["type"] == "player_dead" and e["seat"] == d_pv.seat][-1]["role"])

        # 4. Discard phase auto-finishes if Thief reduces hand <= max_hand_size
        eng_dc = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "emperor", "thief", "killer", "assassin", "demon"],
                max_hand_size=5,
                skills_anytime=True,
            )
        )
        emp = seat_of(eng_dc, "emperor")
        thf = seat_of(eng_dc, "thief")
        eng_dc.current_seat = emp.seat
        eng_dc.sub_phase = "discard"
        emp.hand = [{"id": f"c{i}", "type": "strike"} for i in range(6)]
        eng_dc.perform_action(thf.player_id, {"type": "skill_thief", "target_seat": emp.seat})
        self.assertNotEqual(eng_dc.sub_phase, "discard")
        self.assertNotEqual(eng_dc.current_seat, emp.seat)

        # 5. Echo copying Knight keeps duel active; Echo copying Undead survives Reaper/Assassin 1-shot; Echo Demon kills Mom wins
        eng_ek = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "knight", "undead", "reaper", "killer", "echo"],
                initial_hp=4,
                skills_anytime=True,
            )
        )
        echo_k = seat_of(eng_ek, "echo")
        knight_k = seat_of(eng_ek, "knight")
        killer_k = seat_of(eng_ek, "killer")
        mom_k = seat_of(eng_ek, "mom")
        reaper_k = seat_of(eng_ek, "reaper")
        undead_k = seat_of(eng_ek, "undead")
        eng_ek.current_seat = echo_k.seat
        eng_ek.sub_phase = "action"
        eng_ek.perform_action(echo_k.player_id, {"type": "skill_echo", "target_seat": knight_k.seat})
        eng_ek.perform_action(echo_k.player_id, {"type": "skill_knight", "target_seat": killer_k.seat})
        self.assertEqual(echo_k.echo_copied_role, "knight")
        self.assertEqual(echo_k.knight_duel_target_seat, killer_k.seat)
        eng_ek.current_seat = killer_k.seat
        eng_ek.sub_phase = "action"
        killer_k.hand = [{"id": "kst", "type": "strike"}]
        with self.assertRaises(GameError):
            eng_ek.perform_action(killer_k.player_id, {"type": "play_strike", "card_id": "kst", "target_seat": mom_k.seat})

        # Echo copies Undead & survives Reaper execute (goes dying instead of instant death)
        echo_k.knight_duel_target_seat = None
        echo_k.echo_copied_role = None
        echo_k.echo_cooldown = 0
        eng_ek.current_seat = echo_k.seat
        eng_ek.perform_action(echo_k.player_id, {"type": "skill_echo", "target_seat": undead_k.seat})
        echo_k.hp = 1
        eng_ek.perform_action(reaper_k.player_id, {"type": "skill_reaper", "target_seat": echo_k.seat})
        self.assertEqual(echo_k.status, "dying")

        # 6. Chaos redirect on Poison respects reworked self-warded Emperor
        eng_cp = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "emperor", "guard", "killer", "assassin", "demon"],
                initial_hp=4,
                skills_anytime=True,
            )
        )
        emp_c = seat_of(eng_cp, "emperor")
        klr_c = seat_of(eng_cp, "killer")
        grd_c = seat_of(eng_cp, "guard")
        eng_cp.current_seat = emp_c.seat
        eng_cp.sub_phase = "action"
        eng_cp.perform_action(emp_c.player_id, {"type": "skill_emperor"})
        klr_c.chaos_active = True
        klr_c.hand = [{"id": "kp_c", "type": "poison"}]
        eng_cp.current_seat = klr_c.seat
        eng_cp.sub_phase = "action"
        # Force rng.choice to pick emp_c during chaos redirect
        orig_choice = eng_cp.rng.choice
        try:
            eng_cp.rng.choice = lambda seq: emp_c if emp_c in seq else orig_choice(seq)
            eng_cp.perform_action(klr_c.player_id, {"type": "play_poison", "card_id": "kp_c", "target_seat": grd_c.seat})
        finally:
            eng_cp.rng.choice = orig_choice
        self.assertIsNone(emp_c.poison_stage)

    def test_v150_cd_wine_steal_dismantle_duel_harvest_vampire(self):
        # 1. Exact CD rule: CD=1 -> Turn1 use -> Turn2 blocked -> Turn3 usable; CD=2 -> Turn1 use -> Turn2,3 blocked -> Turn4 usable
        eng_cd = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "cactus", "madman", "killer", "assassin", "demon"],
                initial_hp=5,
                skills_anytime=True,
                madman_cooldown_turns=1,
                killer_cooldown_turns=2,
            )
        )
        mad = seat_of(eng_cd, "madman")
        kil = seat_of(eng_cd, "killer")
        grd_alt = seat_of(eng_cd, "mom")

        # Madman CD=1: Turn 1 use -> Turn 2 blocked -> Turn 3 usable
        eng_cd._begin_turn(mad.seat)
        eng_cd.sub_phase = "action"
        eng_cd.perform_action(mad.player_id, {"type": "skill_madman"})
        self.assertEqual(mad.madman_cooldown, 2)
        eng_cd._begin_turn(mad.seat)  # Turn 2
        eng_cd.sub_phase = "action"
        self.assertEqual(mad.madman_cooldown, 1)
        with self.assertRaises(GameError):
            eng_cd.perform_action(mad.player_id, {"type": "skill_madman"})
        eng_cd._begin_turn(mad.seat)  # Turn 3
        eng_cd.sub_phase = "action"
        self.assertEqual(mad.madman_cooldown, 0)
        eng_cd.perform_action(mad.player_id, {"type": "skill_madman"})

        # Killer CD=2: Turn 1 use -> Turn 2 & Turn 3 blocked -> Turn 4 usable
        eng_cd._begin_turn(kil.seat)
        eng_cd.sub_phase = "action"
        grd_alt.hand = []
        eng_cd.perform_action(kil.player_id, {"type": "skill_killer", "target_seat": grd_alt.seat})
        self.assertEqual(kil.killer_cooldown, 3)
        eng_cd._begin_turn(kil.seat)  # Turn 2
        self.assertEqual(kil.killer_cooldown, 2)
        with self.assertRaises(GameError):
            eng_cd.perform_action(kil.player_id, {"type": "skill_killer", "target_seat": grd_alt.seat})
        eng_cd._begin_turn(kil.seat)  # Turn 3
        self.assertEqual(kil.killer_cooldown, 1)
        with self.assertRaises(GameError):
            eng_cd.perform_action(kil.player_id, {"type": "skill_killer", "target_seat": grd_alt.seat})
        eng_cd._begin_turn(kil.seat)  # Turn 4
        eng_cd.sub_phase = "action"
        self.assertEqual(kil.killer_cooldown, 0)
        eng_cd.perform_action(kil.player_id, {"type": "skill_killer", "target_seat": grd_alt.seat})

        # 2. Wine cross-turn expiration & Turn-2 consume + re-drink 2nd Wine & unlimited self-save
        eng_w = start_playing_engine(classic_settings(initial_hp=4))
        p1 = eng_w._player_by_seat(1)
        p2 = eng_w._player_by_seat(2)
        p2.hand = []
        # Scenario A: Drink Turn 1, don't strike, carry to Turn 2, don't strike -> expires at end of Turn 2
        eng_w._begin_turn(p1.seat)
        eng_w.sub_phase = "action"
        p1.hand = [{"id": "w_a", "type": "wine"}]
        eng_w.perform_action(p1.player_id, {"type": "play_wine", "card_id": "w_a"})
        self.assertTrue(p1.wine_buff)
        self.assertFalse(p1.wine_carried_from_prev_turn)
        eng_w.perform_action(p1.player_id, {"type": "end_turn"})
        eng_w._begin_turn(p1.seat)
        self.assertTrue(p1.wine_buff)
        self.assertTrue(p1.wine_carried_from_prev_turn)
        self.assertFalse(p1.wine_used_this_turn)
        eng_w.sub_phase = "action"
        eng_w.perform_action(p1.player_id, {"type": "end_turn"})
        self.assertFalse(p1.wine_buff)
        self.assertFalse(p1.wine_carried_from_prev_turn)

        # Scenario B: Drink Turn 1 -> carry to Turn 2 -> Strike consumes buff -> can STILL drink 2nd Wine on Turn 2!
        eng_w._begin_turn(p1.seat)
        eng_w.sub_phase = "action"
        p1.hand = [
            {"id": "w1", "type": "wine"},
            {"id": "w2", "type": "wine"},
            {"id": "w3", "type": "wine"},
            {"id": "s1", "type": "strike"},
        ]
        eng_w.perform_action(p1.player_id, {"type": "play_wine", "card_id": "w1"})
        eng_w.perform_action(p1.player_id, {"type": "end_turn"})
        eng_w._begin_turn(p1.seat)
        eng_w.sub_phase = "action"
        p2.hp = 4
        eng_w.perform_action(p1.player_id, {"type": "play_strike", "card_id": "s1", "target_seat": p2.seat})
        self.assertEqual(p2.hp, 2)  # carried Wine boosted Strike to 2 dmg!
        self.assertFalse(p1.wine_buff)
        # Can drink a 2nd damage Wine on Turn 2!
        eng_w.perform_action(p1.player_id, {"type": "play_wine", "card_id": "w2"})
        self.assertTrue(p1.wine_buff)
        self.assertTrue(p1.wine_used_this_turn)
        # Cannot drink a 3rd damage Wine on same Turn 2
        with self.assertRaises(GameError):
            eng_w.perform_action(p1.player_id, {"type": "play_wine", "card_id": "w3"})
        # Dying Wine self-save works unlimited times even after using damage Wine this turn
        p1.hp = 1
        p1.hand = [{"id": "w_save", "type": "wine"}]
        eng_w._apply_damage(p1.seat, 1, source_seat=None, allow_self_save=True)
        self.assertEqual(eng_w.active_prompt["type"], "self_save")
        eng_w.perform_action(p1.player_id, {"type": "respond_self_save", "use_peach": True, "card_id": "w_save"})
        self.assertEqual(p1.status, "alive")
        self.assertEqual(p1.hp, 1)

        # 3. Steal & Dismantle interactive hand reveal privacy & exact choice
        eng_sd = start_playing_engine(classic_settings(initial_hp=4))
        a = eng_sd._player_by_seat(1)
        b = eng_sd._player_by_seat(2)
        c = eng_sd._player_by_seat(3)
        eng_sd._begin_turn(a.seat)
        eng_sd.sub_phase = "action"
        a.hand = [{"id": "st1", "type": "steal"}, {"id": "dm1", "type": "dismantle"}]
        b.hand = [{"id": "bh1", "type": "peach"}, {"id": "bh2", "type": "dodge"}, {"id": "bh3", "type": "slash"}]
        eng_sd.perform_action(a.player_id, {"type": "play_steal", "card_id": "st1", "target_seat": b.seat})
        self.assertEqual(eng_sd.active_prompt["type"], "pick_target_card")
        # Privacy check: A sees full target_hand, B & C & non-god spectator see []
        a_prompt = eng_sd.get_state_for(a.player_id)["active_prompt"]
        b_prompt = eng_sd.get_state_for(b.player_id)["active_prompt"]
        c_prompt = eng_sd.get_state_for(c.player_id)["active_prompt"]
        spec_prompt = eng_sd.get_state_for_spectator(god_view=False)["active_prompt"]
        self.assertEqual([x["id"] for x in a_prompt["target_hand"]], ["bh1", "bh2", "bh3"])
        self.assertEqual(b_prompt["target_hand"], [])
        self.assertEqual(c_prompt["target_hand"], [])
        self.assertEqual(spec_prompt["target_hand"], [])
        # Actor steals bh3 (slash) specifically!
        eng_sd.perform_action(a.player_id, {"type": "respond_pick_target_card", "card_id": "bh3"})
        self.assertIn("bh3", [x["id"] for x in a.hand])
        self.assertNotIn("bh3", [x["id"] for x in b.hand])
        # Now dismantle bh1 (peach) specifically!
        eng_sd.perform_action(a.player_id, {"type": "play_dismantle", "card_id": "dm1", "target_seat": b.seat})
        eng_sd.perform_action(a.player_id, {"type": "respond_pick_target_card", "card_id": "bh1"})
        self.assertEqual([x["id"] for x in b.hand], ["bh2"])
        self.assertEqual(eng_sd.discard_pile[-1]["id"], "bh1")

        # 4. Duel card: Nullify check, alternating Strikes, no wine buff, no skills (Cactus/Nullify blocked on damage)
        eng_d = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "cactus", "guard", "killer", "assassin", "demon"],
                initial_hp=4,
                skills_anytime=True,
            )
        )
        src = seat_of(eng_d, "mom")
        cac = seat_of(eng_d, "cactus")
        grd_d = seat_of(eng_d, "guard")
        eng_d._begin_turn(src.seat)
        eng_d.sub_phase = "action"
        src.wine_buff = True  # Must NOT boost duel damage!
        src.hand = [
            {"id": "d_card1", "type": "duel"},
            {"id": "d_card2", "type": "duel"},
            {"id": "src_st", "type": "strike"},
        ]
        cac.hand = [
            {"id": "cac_null", "type": "nullify"},
            {"id": "cac_st", "type": "strike"},
        ]
        # Duel #1 cancelled by Nullify
        eng_d.perform_action(src.player_id, {"type": "play_duel", "card_id": "d_card1", "target_seat": cac.seat})
        self.assertEqual(eng_d.active_prompt["type"], "nullify_trick")
        eng_d.perform_action(cac.player_id, {"type": "respond_nullify_trick", "use_nullify": True})
        self.assertIsNone(eng_d.active_prompt)
        self.assertEqual(cac.hp, 4)

        # Duel #2: Cactus refuses Nullify -> Cactus starts -> strikes once -> Src strikes -> Cactus passes (0 strikes) -> takes 1 direct dmg (NO Cactus reflect!)
        eng_d.perform_action(src.player_id, {"type": "play_duel", "card_id": "d_card2", "target_seat": cac.seat})
        self.assertEqual(eng_d.active_prompt["type"], "card_duel_turn")
        self.assertEqual(eng_d.active_prompt["responder_seat"], cac.seat)
        # During Duel, nobody can activate skills
        with self.assertRaises(GameError):
            eng_d.perform_action(grd_d.player_id, {"type": "skill_guard", "target_seat": src.seat, "amount": 1})
        eng_d.perform_action(cac.player_id, {"type": "respond_card_duel", "use_strike": True, "card_id": "cac_st"})
        self.assertEqual(eng_d.active_prompt["responder_seat"], src.seat)
        eng_d.perform_action(src.player_id, {"type": "respond_card_duel", "use_strike": True, "card_id": "src_st"})
        self.assertEqual(eng_d.active_prompt["responder_seat"], cac.seat)
        eng_d.perform_action(cac.player_id, {"type": "respond_card_duel", "use_strike": False})
        self.assertIsNone(eng_d.active_prompt)
        self.assertEqual(cac.hp, 3)  # Took 1 direct damage, Wine did NOT add +1!
        self.assertEqual(src.hp, 4)  # Cactus could NOT reflect!
        self.assertTrue(src.wine_buff)  # Wine was NOT consumed by Duel!

        # 5. Harvest card: Ghost Void skipped, Lord sealed_active skipped, Knight duel allowed, not nullifiable, leftovers discarded
        eng_h = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "knight", "ghost", "lord", "killer", "demon"],
                initial_hp=4,
                skills_anytime=True,
            )
        )
        mom_h = seat_of(eng_h, "mom")
        kni_h = seat_of(eng_h, "knight")
        gho_h = seat_of(eng_h, "ghost")
        kil_h = seat_of(eng_h, "killer")
        for p in eng_h.players:
            p.hand = []
        # Ghost enters Void, Knight duels Mom, Killer is sealed
        eng_h._begin_turn(gho_h.seat)
        eng_h.sub_phase = "action"
        eng_h.perform_action(gho_h.player_id, {"type": "skill_ghost"})
        eng_h.perform_action(kni_h.player_id, {"type": "skill_knight", "target_seat": mom_h.seat})
        kil_h.sealed_active = True

        # Mom plays Harvest while locked in Knight duel! Other target holds Nullify (must NOT trigger nullify)
        eng_h.current_seat = mom_h.seat
        eng_h.sub_phase = "action"
        mom_h.hand = [{"id": "harv1", "type": "harvest"}]
        kni_h.hand = [{"id": "k_null", "type": "nullify"}]
        eng_h.draw_pile = [
            {"id": f"hv_{i}", "type": "peach" if i == 5 else "strike"}
            for i in range(6)
        ]
        discard_before = len(eng_h.discard_pile)
        eng_h.perform_action(mom_h.player_id, {"type": "play_harvest", "card_id": "harv1"})
        self.assertEqual(eng_h.active_prompt["type"], "harvest_pick")
        self.assertEqual(len(eng_h.active_prompt["pool"]), 6)  # 6 alive players
        seen_pickers = []
        while eng_h.active_prompt and eng_h.active_prompt["type"] == "harvest_pick":
            pk_seat = eng_h.active_prompt["picker_seat"]
            seen_pickers.append(pk_seat)
            pk = eng_h._player_by_seat(pk_seat)
            first_cid = eng_h.active_prompt["pool"][0]["id"]
            eng_h.perform_action(pk.player_id, {"type": "respond_harvest_pick", "card_id": first_cid})
        # Ghost in Void & Lord-sealed Killer skipped; remaining 4 picked; 2 leftover cards discarded!
        self.assertNotIn(gho_h.seat, seen_pickers)
        self.assertNotIn(kil_h.seat, seen_pickers)
        self.assertEqual(len(seen_pickers), 4)
        self.assertIsNone(eng_h.active_prompt)
        # discard pile increased by 1 (harvest itself) + 2 leftovers = +3
        self.assertEqual(len(eng_h.discard_pile), discard_before + 3)

    def test_v151_patch_rules(self):
        # 1. Echo & Thief default CDs are 3
        dflt = RoomSettings()
        self.assertEqual(dflt.echo_cooldown_turns, 3)
        self.assertEqual(dflt.thief_cooldown_turns, 3)

        # 2. Pre-action discard after draw phase when hand > max_hand_size
        eng_pre = start_playing_engine(classic_settings(initial_hp=4, max_hand_size=4, draw_per_turn=2))
        cur = eng_pre._player_by_seat(eng_pre.current_seat)
        cur.hand = [{"id": f"h{i}", "type": "strike"} for i in range(4)]
        eng_pre._begin_turn(cur.seat)
        self.assertEqual(eng_pre.sub_phase, "draw")
        eng_pre.perform_action(cur.player_id, {"type": "draw_card"})
        eng_pre.perform_action(cur.player_id, {"type": "draw_card"})
        self.assertEqual(len(cur.hand), 6)
        self.assertEqual(eng_pre.sub_phase, "discard")
        self.assertEqual(eng_pre.discard_return_sub_phase, "action")
        other_s = next(p.seat for p in eng_pre.players if p.seat != cur.seat)
        # Cannot play cards before discarding down to max_hand_size
        with self.assertRaises(GameError):
            eng_pre.perform_action(cur.player_id, {"type": "play_strike", "card_id": cur.hand[0]["id"], "target_seat": other_s})
        eng_pre.perform_action(cur.player_id, {"type": "discard", "card_ids": [cur.hand[0]["id"], cur.hand[1]["id"]]})
        self.assertEqual(eng_pre.sub_phase, "action")
        self.assertEqual(len(cur.hand), 4)
        # Ending turn still checks end-of-turn discard normally if hand grows via Ex Nihilo
        cur.hand.append({"id": "ex_pre", "type": "ex_nihilo"})
        eng_pre.perform_action(cur.player_id, {"type": "play_ex_nihilo", "card_id": "ex_pre"})
        self.assertEqual(len(cur.hand), 6)
        eng_pre.perform_action(cur.player_id, {"type": "end_turn"})
        self.assertEqual(eng_pre.sub_phase, "discard")
        self.assertEqual(eng_pre.discard_return_sub_phase, "end_turn")
        eng_pre.perform_action(cur.player_id, {"type": "discard", "card_ids": [cur.hand[0]["id"], cur.hand[1]["id"]]})
        self.assertNotEqual(eng_pre.current_seat, cur.seat)

        # 3. Anti-heal + Miracle Heal revive rules vs Anti-heal ONLY revive rules (incl. self-save; immortal undead stays full)
        eng_r = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "guard", "doctor", "undead", "killer", "demon"],
                initial_hp=4,
                revive_hp=3,
                skills_anytime=True,
            )
        )
        mom_r = seat_of(eng_r, "mom")
        grd_r = seat_of(eng_r, "guard")
        doc_r = seat_of(eng_r, "doctor")
        und_r = seat_of(eng_r, "undead")
        eng_r.current_seat = mom_r.seat
        eng_r.sub_phase = "action"

        # Case A: ONLY anti-heal (no miracle) -> keeps anti-heal AND revives at 1 HP even though revive_hp=3!
        grd_r.status = "dying"
        grd_r.hp = 0
        grd_r.anti_heal_turns = 2
        grd_r.miracle_heal_buff = False
        mom_r.hand = [{"id": "pr1", "type": "peach"}, {"id": "pr2", "type": "peach"}]
        eng_r.perform_action(mom_r.player_id, {"type": "play_peach_revive", "card_id": "pr1", "target_seat": grd_r.seat})
        self.assertEqual(grd_r.status, "alive")
        self.assertEqual(grd_r.hp, 1)
        self.assertEqual(grd_r.anti_heal_turns, 2)

        # Case B: anti-heal + miracle_heal -> clears anti-heal AND revives at 1 HP!
        grd_r.status = "dying"
        grd_r.hp = 0
        grd_r.anti_heal_turns = 2
        grd_r.miracle_heal_buff = True
        eng_r.perform_action(mom_r.player_id, {"type": "play_peach_revive", "card_id": "pr2", "target_seat": grd_r.seat})
        self.assertEqual(grd_r.status, "alive")
        self.assertEqual(grd_r.hp, 1)
        self.assertEqual(grd_r.anti_heal_turns, 0)
        self.assertFalse(grd_r.miracle_heal_buff)

        # Case C: Doctor revive with anti-heal + miracle -> clears anti-heal, 1 HP
        grd_r.status = "dead"
        grd_r.hp = 0
        grd_r.anti_heal_turns = 1
        grd_r.miracle_heal_buff = True
        eng_r.perform_action(doc_r.player_id, {"type": "skill_doctor", "target_seat": grd_r.seat})
        self.assertEqual(grd_r.status, "alive")
        self.assertEqual(grd_r.hp, 1)
        self.assertEqual(grd_r.anti_heal_turns, 0)

        # Case D: Instant self-save with Peach under anti-heal only vs anti-heal + miracle
        grd_r.hp = 1
        grd_r.anti_heal_turns = 2
        grd_r.miracle_heal_buff = False
        grd_r.hand = [{"id": "sp1", "type": "peach"}]
        eng_r._apply_damage(grd_r.seat, 1, source_seat=None, allow_self_save=True)
        eng_r.perform_action(grd_r.player_id, {"type": "respond_self_save", "use_peach": True, "card_id": "sp1"})
        self.assertEqual(grd_r.hp, 1)
        self.assertEqual(grd_r.anti_heal_turns, 2)

        grd_r.miracle_heal_buff = True
        grd_r.hand = [{"id": "sp2", "type": "peach"}]
        eng_r._apply_damage(grd_r.seat, 1, source_seat=None, allow_self_save=True)
        eng_r.perform_action(grd_r.player_id, {"type": "respond_self_save", "use_peach": True, "card_id": "sp2"})
        self.assertEqual(grd_r.hp, 1)
        self.assertEqual(grd_r.anti_heal_turns, 0)
        self.assertFalse(grd_r.miracle_heal_buff)

        # Case E: Immortal Undead revived under anti-heal still shrinks max_hp and fills to max_hp!
        und_r.status = "dying"
        und_r.hp = 0
        und_r.undead_immortal_revealed = True
        und_r.anti_heal_turns = 1
        mom_r.hand = [{"id": "pu", "type": "peach"}]
        eng_r.perform_action(mom_r.player_id, {"type": "play_peach_revive", "card_id": "pu", "target_seat": und_r.seat})
        self.assertEqual(und_r.status, "alive")
        self.assertEqual(und_r.max_hp, 3)
        self.assertEqual(und_r.hp, 3)

        # 4. Echo copying Undead CAN use Wine in own immortal dying turn to revive; true Undead still CANNOT!
        eng_ew = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "guard", "undead", "killer", "assassin", "echo"],
                initial_hp=4,
                skills_anytime=True,
            )
        )
        echo_w = seat_of(eng_ew, "echo")
        und_w = seat_of(eng_ew, "undead")
        eng_ew._begin_turn(echo_w.seat)
        eng_ew.sub_phase = "action"
        eng_ew.perform_action(echo_w.player_id, {"type": "skill_echo", "target_seat": und_w.seat})
        echo_w.status = "dying"
        echo_w.hp = 0
        echo_w.undead_immortal_revealed = True
        echo_w.hand = [{"id": "ew1", "type": "wine"}]
        eng_ew.perform_action(echo_w.player_id, {"type": "play_wine", "card_id": "ew1"})
        self.assertEqual(echo_w.status, "alive")
        self.assertIsNone(echo_w.echo_copied_role)
        self.assertEqual(echo_w.echo_cooldown, 4)  # Default Echo CD 3 -> 4 decrements

        und_w.status = "dying"
        und_w.hp = 0
        und_w.undead_immortal_revealed = True
        und_w.hand = [{"id": "uw1", "type": "wine"}]
        eng_ew.current_seat = und_w.seat
        eng_ew.sub_phase = "action"
        eng_ew.perform_action(und_w.player_id, {"type": "play_wine", "card_id": "uw1"})
        self.assertEqual(und_w.status, "alive")
        self.assertEqual(und_w.max_hp, 3)
        self.assertEqual(und_w.hp, 3)

        # 5. Ghost in Void CAN play anti_heal, poison, chaos (still cannot damage)
        eng_gv = start_playing_engine(
            RoomSettings(
                player_count=6,
                role_pool_mode="custom",
                enabled_roles=["mom", "guard", "ghost", "killer", "assassin", "demon"],
                initial_hp=4,
                skills_anytime=True,
            )
        )
        gh_v = seat_of(eng_gv, "ghost")
        gd_v = seat_of(eng_gv, "guard")
        gd_v.hand = []
        eng_gv._begin_turn(gh_v.seat)
        eng_gv.sub_phase = "action"
        eng_gv.perform_action(gh_v.player_id, {"type": "skill_ghost"})
        gh_v.hand = [
            {"id": "gv_ah", "type": "anti_heal"},
            {"id": "gv_po", "type": "poison"},
            {"id": "gv_ch", "type": "chaos"},
        ]
        eng_gv.perform_action(gh_v.player_id, {"type": "play_anti_heal", "card_id": "gv_ah", "target_seat": gd_v.seat})
        eng_gv.perform_action(gh_v.player_id, {"type": "play_poison", "card_id": "gv_po", "target_seat": gd_v.seat})
        eng_gv.perform_action(gh_v.player_id, {"type": "play_chaos", "card_id": "gv_ch", "target_seat": gd_v.seat})
        self.assertEqual(gd_v.anti_heal_turns, 1)
        self.assertEqual(gd_v.poison_stage, "pending")
        self.assertTrue(gd_v.chaos_active)

        # 6. Full reworked Emperor non-damage immunity matrix
        eng_em = start_playing_engine(
            RoomSettings(
                player_count=7,
                role_pool_mode="custom",
                enabled_roles=["mom", "emperor", "knight", "succubus", "thief", "echo", "killer"],
                initial_hp=4,
                skills_anytime=True,
            )
        )
        emp_m = seat_of(eng_em, "emperor")
        kni_m = seat_of(eng_em, "knight")
        suc_m = seat_of(eng_em, "succubus")
        thf_m = seat_of(eng_em, "thief")
        ech_m = seat_of(eng_em, "echo")
        for p in eng_em.players:
            p.hand = []
        eng_em._begin_turn(emp_m.seat)
        eng_em.sub_phase = "action"
        eng_em.perform_action(emp_m.player_id, {"type": "skill_emperor"})
        emp_m.hand = [{"id": "eh1", "type": "dodge"}]
        emp_m.hp = 1  # Low HP so Succubus would normally be valid
        kni_m.hand = [
            {"id": "kc_st", "type": "steal"},
            {"id": "kc_dm", "type": "dismantle"},
            {"id": "kc_sw", "type": "swap_hand"},
            {"id": "kc_ah", "type": "anti_heal"},
            {"id": "kc_ed", "type": "imperial_edict"},
            {"id": "kc_du", "type": "duel"},
            {"id": "kc_sl", "type": "slash"},
        ]
        eng_em.current_seat = kni_m.seat
        eng_em.sub_phase = "action"
        for cid, atype in [
            ("kc_st", "play_steal"),
            ("kc_dm", "play_dismantle"),
            ("kc_sw", "play_swap_hand"),
            ("kc_ah", "play_anti_heal"),
        ]:
            with self.assertRaises(GameError):
                eng_em.perform_action(kni_m.player_id, {"type": atype, "card_id": cid, "target_seat": emp_m.seat})
        eng_em.perform_action(kni_m.player_id, {"type": "play_imperial_edict", "card_id": "kc_ed", "mode": "anti_heal_others"})
        self.assertEqual(emp_m.anti_heal_turns, 0)
        with self.assertRaises(GameError):
            eng_em.perform_action(kni_m.player_id, {"type": "skill_knight", "target_seat": emp_m.seat})
        with self.assertRaises(GameError):
            eng_em.perform_action(suc_m.player_id, {"type": "skill_succubus", "target_seat": emp_m.seat})
        with self.assertRaises(GameError):
            eng_em.perform_action(thf_m.player_id, {"type": "skill_thief", "target_seat": emp_m.seat})
        with self.assertRaises(GameError):
            eng_em.perform_action(ech_m.player_id, {"type": "skill_echo", "target_seat": emp_m.seat})
        # Emperor CANNOT dodge Duel card while warded!
        emp_m.hp = 2
        eng_em.perform_action(kni_m.player_id, {"type": "play_duel", "card_id": "kc_du", "target_seat": emp_m.seat})
        self.assertEqual(eng_em.active_prompt["type"], "card_duel_turn")
        eng_em.perform_action(emp_m.player_id, {"type": "respond_card_duel", "card_id": None})
        self.assertEqual(emp_m.hp, 1)
        # Emperor CAN still take normal damage from Slash!
        eng_em.perform_action(kni_m.player_id, {"type": "play_slash", "card_id": "kc_sl", "target_seat": emp_m.seat})
        self.assertEqual(emp_m.status, "dying")

        # Verify Demon duel CAN target warded Emperor while Emperor still retains default 5-turn CD
        eng_em2 = start_playing_engine(
            RoomSettings(
                player_count=5,
                role_pool_mode="custom",
                enabled_roles=["mom", "emperor", "guard", "killer", "demon"],
                initial_hp=4,
                skills_anytime=True,
            )
        )
        self.assertEqual(eng_em2.settings.emperor_cooldown_turns, 5)
        self.assertFalse(eng_em2.settings.require_player_ready)
        emp2 = seat_of(eng_em2, "emperor")
        dem2 = seat_of(eng_em2, "demon")
        eng_em2._begin_turn(emp2.seat)
        eng_em2.sub_phase = "action"
        eng_em2.perform_action(emp2.player_id, {"type": "skill_emperor"})
        eng_em2.perform_action(dem2.player_id, {"type": "skill_demon", "target_seat": emp2.seat})
        self.assertEqual(eng_em2.active_prompt["type"], "duel")
        eng_em2.perform_action(dem2.player_id, {"type": "respond_duel", "choice": "rock"})
        eng_em2.perform_action(emp2.player_id, {"type": "respond_duel", "choice": "scissors"})
        self.assertEqual(emp2.status, "dead")

    def test_v153_patch_rules_all_7_new_cooldowns_and_succubus_2_draw(self):
        # 1. Verify defaults for the 7 newly configurable cooldowns
        defaults = RoomSettings()
        self.assertEqual(defaults.guard_cooldown_turns, -1)
        self.assertEqual(defaults.demon_cooldown_turns, -1)
        self.assertEqual(defaults.loyalist_cooldown_turns, 4)
        self.assertEqual(defaults.cowboy_cooldown_turns, 0)
        self.assertEqual(defaults.knight_cooldown_turns, 0)
        self.assertEqual(defaults.doctor_cooldown_turns, 0)
        self.assertEqual(defaults.detective_cooldown_turns, 0)

        # 2. Custom cooldown turns (1 or 2) work for Guard, Demon, Cowboy, Knight, Doctor, Detective; and 0 = once for Loyalist/Guard/Demon
        eng = start_playing_engine(
            RoomSettings(
                player_count=8,
                role_pool_mode="custom",
                enabled_roles=["mom", "guard", "cowboy", "knight", "doctor", "detective", "killer", "demon"],
                initial_hp=4,
                skills_anytime=True,
                guard_cooldown_turns=2,
                cowboy_cooldown_turns=1,
                knight_cooldown_turns=2,
                doctor_cooldown_turns=2,
                detective_cooldown_turns=1,
                demon_cooldown_turns=2,
            )
        )
        mom = seat_of(eng, "mom")
        guard = seat_of(eng, "guard")
        cowboy = seat_of(eng, "cowboy")
        knight = seat_of(eng, "knight")
        doctor = seat_of(eng, "doctor")
        detective = seat_of(eng, "detective")
        killer = seat_of(eng, "killer")
        demon = seat_of(eng, "demon")

        # Guard with CD=2 -> enters 3 decrements (2 cooldown turns)
        eng.perform_action(guard.player_id, {"type": "skill_guard", "target_seat": mom.seat, "amount": 1})
        self.assertEqual(guard.guard_cooldown, 3)
        with self.assertRaises(GameError):
            eng.perform_action(guard.player_id, {"type": "skill_guard", "target_seat": mom.seat, "amount": 1})
        for rem in (2, 1, 0):
            eng._begin_turn(guard.seat)
            self.assertEqual(guard.guard_cooldown, rem)
        eng.sub_phase = "action"
        eng.perform_action(guard.player_id, {"type": "skill_guard", "target_seat": mom.seat, "amount": 1})

        # Detective with CD=1 -> ticks 2 -> 1 -> 0
        eng.perform_action(detective.player_id, {"type": "skill_detective", "target_seat": killer.seat})
        self.assertEqual(detective.detective_cooldown, 2)
        with self.assertRaises(GameError):
            eng.perform_action(detective.player_id, {"type": "skill_detective", "target_seat": demon.seat})
        eng._begin_turn(detective.seat)
        self.assertEqual(detective.detective_cooldown, 1)
        eng._begin_turn(detective.seat)
        self.assertEqual(detective.detective_cooldown, 0)
        eng.perform_action(detective.player_id, {"type": "skill_detective", "target_seat": demon.seat})

        # Cowboy with CD=1 -> cooldown starts AFTER firing!
        eng.perform_action(cowboy.player_id, {"type": "skill_cowboy_lock", "target_seat": killer.seat})
        self.assertEqual(cowboy.cowboy_cooldown, 0)
        eng.perform_action(cowboy.player_id, {"type": "skill_cowboy_fire"})
        self.assertEqual(cowboy.cowboy_cooldown, 2)
        eng._begin_turn(cowboy.seat)
        self.assertEqual(cowboy.cowboy_cooldown, 1)
        eng._begin_turn(cowboy.seat)
        self.assertEqual(cowboy.cowboy_cooldown, 0)
        eng.perform_action(cowboy.player_id, {"type": "skill_cowboy_lock", "target_seat": demon.seat})

        # Doctor with CD=2
        killer.status = "dead"
        eng.perform_action(doctor.player_id, {"type": "skill_doctor", "target_seat": killer.seat})
        self.assertEqual(doctor.doctor_cooldown, 3)

        # Knight with CD=2 -> cooldown starts AFTER duel ends (target dies/dying)
        eng.perform_action(knight.player_id, {"type": "skill_knight", "target_seat": killer.seat})
        self.assertEqual(knight.knight_cooldown, 0)
        eng._apply_damage(killer.seat, 10, source_seat=None, allow_self_save=False)
        self.assertIsNone(knight.knight_duel_target_seat)
        self.assertEqual(knight.knight_cooldown, 3)

        # Demon with CD=2 & Guard/Demon/Loyalist with 0 = strictly once!
        eng.perform_action(demon.player_id, {"type": "skill_demon", "target_seat": mom.seat})
        self.assertEqual(demon.demon_cooldown, 3)
        eng.perform_action(demon.player_id, {"type": "respond_duel", "choice": "scissors"})
        eng.perform_action(mom.player_id, {"type": "respond_duel", "choice": "rock"})
        self.assertEqual(demon.status, "dead")

        eng_once = start_playing_engine(
            RoomSettings(
                player_count=5,
                role_pool_mode="custom",
                enabled_roles=["mom", "guard", "loyalist", "killer", "demon"],
                initial_hp=4,
                skills_anytime=True,
                guard_cooldown_turns=0,
                loyalist_cooldown_turns=0,
                demon_cooldown_turns=0,
            )
        )
        g2 = seat_of(eng_once, "guard")
        l2 = seat_of(eng_once, "loyalist")
        m2 = seat_of(eng_once, "mom")
        d2 = seat_of(eng_once, "demon")
        eng_once.perform_action(g2.player_id, {"type": "skill_guard", "target_seat": m2.seat, "amount": 1})
        self.assertTrue(g2.guard_skill_used)
        with self.assertRaises(GameError):
            eng_once.perform_action(g2.player_id, {"type": "skill_guard", "target_seat": m2.seat, "amount": 1})

        # Loyalist with CD=0 -> once revived, loyalist_skill_used=True so cannot explode a 2nd time!
        eng_once.perform_action(l2.player_id, {"type": "skill_loyalist"})
        eng_once._revive_target(l2, is_peach_card=True)
        self.assertTrue(l2.loyalist_skill_used)
        with self.assertRaises(GameError):
            eng_once.perform_action(l2.player_id, {"type": "skill_loyalist"})

        # Demon with CD=0 -> strictly once even if losing & revived (with demon_duel_revivable=True)
        eng_once.settings.demon_duel_revivable = True
        eng_once.perform_action(d2.player_id, {"type": "skill_demon", "target_seat": l2.seat})
        self.assertTrue(d2.demon_skill_used)
        eng_once.perform_action(d2.player_id, {"type": "respond_duel", "choice": "scissors"})
        eng_once.perform_action(l2.player_id, {"type": "respond_duel", "choice": "rock"})
        eng_once._revive_target(d2, is_peach_card=True)
        with self.assertRaises(GameError):
            eng_once.perform_action(d2.player_id, {"type": "skill_demon", "target_seat": l2.seat})


if __name__ == "__main__":
    unittest.main()

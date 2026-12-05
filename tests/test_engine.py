import random
import unittest

from game.ai import find_pending_bot_action
from game.constants import ALL_ROLE_ORDER, CLASSIC_ROLE_ORDER, ROLE_ORDER, RoomSettings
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
        # Guard + Loyalist + Demon still alive -> game continues!
        self.assertEqual(eng.phase, "playing")
        self.assertIsNone(eng.winner)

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
        hits = [e for e in eng.events if e.get("damage_kind") == "loyalist_skill"]
        self.assertEqual([e["target_seat"] for e in hits], [other_seat])

    def test_killer_skill_once_and_dodge_setting(self):
        eng = start_playing_engine(classic_settings(initial_hp=4, killer_skill_dodgeable=True))
        killer = seat_of(eng, "killer")
        guard = seat_of(eng, "guard")
        guard.hand = [{"id": "d1", "type": "dodge"}]
        eng.perform_action(killer.player_id, {"type": "skill_killer", "target_seat": guard.seat})
        self.assertTrue(killer.revealed)
        self.assertTrue(killer.killer_skill_used)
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

        # Correct guess on >1 HP target drops them to 1 HP
        killer.revealed = False
        eng.perform_action(assassin.player_id, {"type": "skill_assassin", "target_seat": killer.seat, "guessed_role": "killer"})
        self.assertTrue(assassin.revealed)
        self.assertTrue(assassin.assassin_skill_used)
        self.assertEqual(killer.hp, 1)
        self.assertEqual(killer.status, "alive")

        # Wrong guess reveals & expends skill without hurting Assassin
        assassin.assassin_skill_used = False
        assassin.revealed = False
        assassin.hp = 4
        mom = seat_of(eng, "mom")
        mom.revealed = False
        eng.perform_action(assassin.player_id, {"type": "skill_assassin", "target_seat": mom.seat, "guessed_role": "guard"})
        self.assertTrue(assassin.revealed)
        self.assertTrue(assassin.assassin_skill_used)
        self.assertEqual(assassin.status, "alive")
        self.assertEqual(assassin.hp, 4)

        # Correct guess on 1-HP normal player -> direct death; 1-HP undead -> dying
        assassin.assassin_skill_used = False
        killer.hp = 1
        eng.perform_action(assassin.player_id, {"type": "skill_assassin", "target_seat": killer.seat, "guessed_role": "killer"})
        self.assertEqual(killer.status, "dead")

        assassin.assassin_skill_used = False
        undead.hp = 1
        undead.revealed = False
        eng.perform_action(assassin.player_id, {"type": "skill_assassin", "target_seat": undead.seat, "guessed_role": "undead"})
        self.assertEqual(undead.status, "dying")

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
        self.assertTrue(lord.lord_skill_used)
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

        # Reap 1-HP normal player -> forced dead (bypass self_save)
        guard.hp = 1
        guard.hand = [{"id": "p1", "type": "peach"}]
        eng.perform_action(reaper.player_id, {"type": "skill_reaper", "target_seat": guard.seat})
        self.assertTrue(reaper.revealed)
        self.assertTrue(reaper.reaper_skill_used)
        self.assertEqual(guard.status, "dead")

        # Reap 1-HP Undead -> dying state (with undead immortality intact)
        reaper.reaper_skill_used = False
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
        eng = start_playing_engine(classic_settings(initial_hp=4))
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

        # Steal 1 card from other, Dismantle 1 card from other
        eng.perform_action(cur.player_id, {"type": "play_steal", "card_id": "st", "target_seat": other.seat})
        self.assertEqual(len(other.hand), 2)
        eng.perform_action(cur.player_id, {"type": "play_dismantle", "card_id": "dm", "target_seat": other.seat})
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
            third_count = sum(1 for r in chosen if r in ("demon", "bounty", "trickster"))
            self.assertLessEqual(third_count, 1)
            killer_count = sum(1 for r in chosen if r in ("killer", "assassin", "lord", "undead", "reaper"))
            self.assertGreaterEqual(killer_count, 1)

    def test_20_full_ai_games_complete_cleanly(self):
        for seed in range(1, 21):
            rng = random.Random(seed)
            p_count = 4 + (seed % 12)  # exercises 4..15 players with random 17-role / 21-card pools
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
            self.assertIn(eng.winner, ("mom", "killer", "demon", "trickster", "bounty_solo"))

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

        # Madman skill at 2 HP -> -1 HP & +2 cards, cooldown = 2; can trigger at 1 HP for self-save
        madman.hp = 2
        madman.hand = []
        eng.perform_action(madman.player_id, {"type": "skill_madman"})
        self.assertTrue(madman.revealed)
        self.assertEqual(madman.hp, 1)
        self.assertEqual(len(madman.hand), 2)
        self.assertEqual(madman.madman_cooldown, 2)
        with self.assertRaises(GameError):
            eng.perform_action(madman.player_id, {"type": "skill_madman"})

        # Cactus reflects Strike damage back to Guard, puts Cactus on 2-turn cooldown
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

        # 1. Cowboy locks hidden Guard -> Guard reveals -> auto-unlock + 2-turn recovery
        eng.perform_action(cowboy.player_id, {"type": "skill_cowboy_lock", "target_seat": guard.seat})
        self.assertEqual(cowboy.cowboy_target_seat, guard.seat)
        eng.perform_action(guard.player_id, {"type": "skill_guard", "target_seat": cowboy.seat, "amount": 1})
        self.assertTrue(guard.revealed)
        self.assertIsNone(cowboy.cowboy_target_seat)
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
        self.assertEqual(knight.knight_recover_turns, 2)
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
        self.assertEqual(lord.lord_recover_turns, 2)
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
        self.assertEqual(s3.poison_stage, "pending")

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


if __name__ == "__main__":
    unittest.main()

import random
import unittest

from game.ai import find_pending_bot_action
from game.constants import ROLE_ORDER, RoomSettings
from game.engine import GameEngine, GameError


def make_specs(all_bots=True):
    return [{"player_id": f"p{i}", "name": f"Player{i}", "is_bot": all_bots} for i in range(1, 7)]


def start_playing_engine(settings=None, seed=42):
    eng = GameEngine(make_specs(all_bots=False), settings=settings, rng=random.Random(seed))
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
        eng = GameEngine(make_specs(False), settings=RoomSettings(notify_peeked=True), rng=random.Random(1))
        self.assertEqual(len({p.role for p in eng.players}), 6)
        self.assertEqual(set(p.role for p in eng.players), set(ROLE_ORDER))
        p1 = eng._player_by_seat(1)
        p2 = eng._player_by_seat(2)
        eng.perform_action(p1.player_id, {"type": "peek", "target_seat": 2})
        self.assertEqual(p1.known_roles[2], p2.role)
        self.assertEqual(p2.peeked_by, [1])

        eng_quiet = GameEngine(make_specs(False), settings=RoomSettings(notify_peeked=False), rng=random.Random(1))
        q1 = eng_quiet._player_by_seat(1)
        q2 = eng_quiet._player_by_seat(2)
        eng_quiet.perform_action(q1.player_id, {"type": "peek", "target_seat": 2})
        self.assertEqual(q2.peeked_by, [])

    def test_mom_has_dying_and_killer_wins_when_mom_dead(self):
        eng = start_playing_engine(RoomSettings(initial_hp=2, dying_rounds=2))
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
        eng = start_playing_engine(RoomSettings(initial_hp=2))
        mom = seat_of(eng, "mom")
        mom.hand = [{"id": "c_peach", "type": "peach"}]
        eng._apply_damage(mom.seat, 2, source_seat=None, allow_self_save=True)
        self.assertEqual(eng.phase, "playing")
        self.assertEqual(eng.active_prompt["type"], "self_save")
        eng.perform_action(mom.player_id, {"type": "respond_self_save", "use_peach": True, "card_id": "c_peach"})
        self.assertEqual(mom.status, "alive")
        self.assertEqual(mom.hp, 1)

    def test_demon_beats_mom_last_wins_over_killer(self):
        eng = start_playing_engine(RoomSettings(initial_hp=2))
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
        eng = start_playing_engine(RoomSettings(initial_hp=2))
        mom = seat_of(eng, "mom")
        killer = seat_of(eng, "killer")
        lord = seat_of(eng, "lord")
        killer.status = "dead"
        lord.status = "dead"
        mom.hand = []
        eng._apply_damage(mom.seat, 2, source_seat=None)
        self.assertEqual(mom.status, "dying")
        eng._handle_zero_hp(mom, force_instant_dead=True)
        self.assertEqual(mom.status, "dead")
        # Guard + Loyalist + Demon still alive -> game continues!
        self.assertEqual(eng.phase, "playing")
        self.assertIsNone(eng.winner)

    def test_mom_wins_when_all_non_mom_dead(self):
        eng = start_playing_engine(RoomSettings(initial_hp=2))
        for r in ("killer", "lord"):
            p = seat_of(eng, r)
            p.status = "dead"
            p.hp = 0
        demon = seat_of(eng, "demon")
        demon.hand = []
        eng._apply_damage(demon.seat, 2, source_seat=None, force_instant_dead=True)
        self.assertEqual(eng.phase, "game_over")
        self.assertEqual(eng.winner, "mom")

    def test_guard_overmax_heal_and_suicide(self):
        eng = start_playing_engine(RoomSettings(initial_hp=4, skills_anytime=True))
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
        eng = start_playing_engine(RoomSettings(initial_hp=4, skills_anytime=True))
        # Arrange seats cleanly: force seat 1 = loyalist, seat 6 = dead, seat 2 = alive, seat 5 = alive
        s1 = eng._player_by_seat(1)
        s1.role = "loyalist"
        s1.faction = "mom"
        # Ensure unique roles for win checks
        others = ["mom", "guard", "killer", "lord", "demon"]
        for idx, seat in enumerate([2, 3, 4, 5, 6]):
            pl = eng._player_by_seat(seat)
            pl.role = others[idx]
            pl.faction = "mom" if pl.role in ("mom", "guard") else ("killer" if pl.role in ("killer", "lord") else "demon")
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

    def test_killer_skill_once_and_dodge_setting(self):
        eng = start_playing_engine(RoomSettings(initial_hp=4, killer_skill_dodgeable=True))
        killer = seat_of(eng, "killer")
        guard = seat_of(eng, "guard")
        guard.hand = [{"id": "d1", "type": "dodge"}]
        eng.perform_action(killer.player_id, {"type": "skill_killer", "target_seat": guard.seat})
        self.assertTrue(killer.revealed)
        self.assertTrue(killer.killer_skill_used)
        self.assertEqual(eng.active_prompt["type"], "dodge")
        eng.perform_action(guard.player_id, {"type": "respond_dodge", "use_dodge": True, "card_id": "d1"})
        self.assertEqual(guard.hp, 4)

        with self.assertRaises(GameError):
            eng.perform_action(killer.player_id, {"type": "skill_killer", "target_seat": guard.seat})

    def test_lord_reveal_prompt_and_max_uses(self):
        eng = start_playing_engine(RoomSettings(initial_hp=2, lord_reveal_max_uses=1))
        lord = seat_of(eng, "lord")
        mom = seat_of(eng, "mom")
        lord.hand = []
        eng._apply_damage(lord.seat, 2, source_seat=None)
        self.assertEqual(lord.status, "dying")
        self.assertEqual(eng.active_prompt["type"], "lord_reveal")
        eng.perform_action(lord.player_id, {"type": "respond_lord_reveal", "target_seat": mom.seat})
        self.assertTrue(mom.revealed)
        self.assertEqual(lord.lord_reveals_used, 1)

    def test_demon_duel_tie_replay_and_instant_death_no_self_save(self):
        eng = start_playing_engine(RoomSettings(initial_hp=3, demon_duel_revivable=False))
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
        eng = start_playing_engine(RoomSettings(initial_hp=4, dying_rounds=1, revive_hp=1))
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
        eng = start_playing_engine(RoomSettings(skills_anytime=False))
        # Find an alive non-current player with an active skill
        for p in eng.players:
            if p.seat != eng.current_seat and p.role == "guard":
                with self.assertRaises(GameError):
                    eng.perform_action(p.player_id, {"type": "skill_guard", "target_seat": eng.current_seat, "amount": 1})
                # Alive view hides others' roles
                v_alive = eng.get_state_for(p.player_id)
                self.assertFalse(v_alive["god_view"])
                p.status = "dead"
                v_dead = eng.get_state_for(p.player_id)
                self.assertTrue(v_dead["god_view"])
                self.assertTrue(all(pl["role"] is not None for pl in v_dead["players"]))
                break

    def test_optional_draw_privacy_and_csgo_feed(self):
        eng = GameEngine(make_specs(False), settings=RoomSettings(draw_per_turn=2, initial_hand_size=0), rng=random.Random(7))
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
        eng = start_playing_engine(RoomSettings(initial_hp=4))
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
        eng = start_playing_engine(RoomSettings(initial_hp=4, dying_rounds=3))
        mom = seat_of(eng, "mom")
        guard = seat_of(eng, "guard")
        loyalist = seat_of(eng, "loyalist")
        killer = seat_of(eng, "killer")
        lord = seat_of(eng, "lord")
        demon = seat_of(eng, "demon")

        # Put Loyalist, Killer, Lord, Demon in dying (not dead yet)
        for p in (loyalist, killer, lord, demon):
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
        eng = start_playing_engine(RoomSettings(initial_hp=5, loyalist_damage=2))
        loyalist = seat_of(eng, "loyalist")
        neighbors = eng._nearest_alive_neighbors(loyalist.seat)
        for s in neighbors:
            eng._player_by_seat(s).hand = []
        eng.perform_action(loyalist.player_id, {"type": "skill_loyalist"})
        for s in neighbors:
            self.assertEqual(eng._player_by_seat(s).hp, 3)

    def test_reveal_on_death_setting(self):
        # Default reveal_on_death=False: dead player's role remains hidden to living viewers who didn't peek it
        eng_hidden = start_playing_engine(RoomSettings(initial_hp=2, reveal_on_death=False))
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
        eng_open = start_playing_engine(RoomSettings(initial_hp=2, reveal_on_death=True))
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

    def test_20_full_ai_games_complete_cleanly(self):
        for seed in range(1, 21):
            rng = random.Random(seed)
            eng = GameEngine(make_specs(all_bots=True), settings=RoomSettings(), rng=rng)
            steps = 0
            while eng.phase != "game_over" and steps < 1200:
                bot_act = find_pending_bot_action(eng, rng=rng)
                self.assertIsNotNone(bot_act, f"Stalled at seed={seed}, phase={eng.phase}, prompt={eng.active_prompt}")
                bot_id, act = bot_act
                eng.perform_action(bot_id, act)
                steps += 1
            self.assertEqual(eng.phase, "game_over", f"Game did not finish in 1200 steps (seed={seed})")
            self.assertIn(eng.winner, ("mom", "killer", "demon"))


if __name__ == "__main__":
    unittest.main()

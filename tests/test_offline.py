import json
import unittest

from game.offline import OfflineGame


class OfflineGameTests(unittest.TestCase):
    def send(self, session, **command):
        return json.loads(session.request(json.dumps(command)))

    def test_single_player_fills_seats_and_waits_for_human(self):
        for count in (4, 15):
            with self.subTest(count=count):
                session = OfflineGame()
                game = self.send(session, type="start", name="玩家", count=count)["game"]
                self.assertEqual(len(game["players"]), count)
                self.assertEqual(sum(p["is_bot"] for p in game["players"]), count - 1)
                self.assertEqual(sum(p["role"] is not None for p in game["players"]), 1)
                my_seat = game["my_seat"]
                target_seat = 2 if my_seat == 1 else 1
                for _ in range(count - 1):
                    game = self.send(session, type="tick")["game"]
                self.assertEqual(game["phase"], "peeking")
                self.assertIsNone(self.send(session, type="tick"))
                game = self.send(
                    session, type="game_action", action={"type": "peek", "target_seat": target_seat}
                )["game"]
                self.assertEqual(game["phase"], "playing")
                self.assertIsNotNone(game["players"][target_seat - 1]["role"])
                self.assertEqual(sum(bool(p["hand"]) for p in game["players"]), 1)
                self.send(session, type="close")
                self.assertIsNone(self.send(session, type="tick"))

    def test_single_player_rejects_invalid_count_and_starts_fresh(self):
        session = OfflineGame()
        self.assertEqual(self.send(session, type="start", name="玩家", count=16)["type"], "error")
        self.send(session, type="start", name="玩家", count=4)
        self.assertIsNotNone(self.send(session, type="tick"))
        new_game = self.send(session, type="start", name="玩家", count=6)["game"]
        self.assertEqual(len(new_game["players"]), 6)
        self.assertTrue(all(not p["has_peeked"] for p in new_game["players"]))

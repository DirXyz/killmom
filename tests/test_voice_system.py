import re
import unittest
from pathlib import Path

from game.constants import ROLES, RoomSettings
from game.engine import GameEngine
from tools.generate_voices import ROLE_SPECS, render_voice_lines

REPO_ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = REPO_ROOT / "web"
VOICE_DIR = WEB_DIR / "assets" / "voice"


class TestOfflineVoiceSystem(unittest.TestCase):
    def test_all_25_roles_defined_in_voice_lines_and_audio_sfx(self):
        self.assertEqual(len(ROLES), 25)
        voice_lines_js = (WEB_DIR / "voice-lines.js").read_text(encoding="utf-8")
        for role_id in ROLES:
            self.assertRegex(
                voice_lines_js,
                rf"\b{re.escape(role_id)}\s*:\s*\{{[^}}]*skill\s*:[^}}]*death\s*:[^}}]*win\s*:",
                f"Missing voice line entry for role {role_id}",
            )
        # skill_echo_secret must NEVER be mapped to public skill voice
        self.assertNotIn("skill_echo_secret", voice_lines_js)

        audio_js = (WEB_DIR / "audio.js").read_text(encoding="utf-8")
        for sfx_key in (
            "skill_alchemist",
            "skill_bishop",
            "skill_emperor",
            "skill_vampire",
            "skill_ghost",
            "skill_succubus",
            "skill_thief",
            "skill_echo",
        ):
            self.assertIn(sfx_key, audio_js, f"Missing EVENT_SFX_MAP entry: {sfx_key}")
        # Strictly zero cloud TTS or Web Speech API calls in client audio engine
        self.assertNotIn("speechSynthesis", audio_js)
        self.assertNotIn("SpeechSynthesisUtterance", audio_js)

    def test_offline_voice_assets_match_scripts_and_fit_budget(self):
        self.assertEqual(set(ROLE_SPECS), set(ROLES))
        self.assertEqual((WEB_DIR / "voice-lines.js").read_text(encoding="utf-8"), render_voice_lines())
        total_bytes = 0
        expected_count = sum(len(spec["lines"]) for spec in ROLE_SPECS.values())
        self.assertEqual(len(list(VOICE_DIR.glob("*.ogg"))), expected_count)
        found = 0
        for role_id in ROLES:
            for kind, line in ROLE_SPECS[role_id]["lines"].items():
                p = VOICE_DIR / f"{role_id}_{kind}.ogg"
                self.assertTrue(p.is_file(), f"Missing voice asset: {p.name}")
                data = p.read_bytes()
                self.assertGreater(len(data), 2000, f"Voice asset suspiciously small: {p.name}")
                self.assertTrue(data.startswith(b"OggS"), f"Invalid OGG magic header: {p.name}")
                self.assertIn(line.encode("utf-8"), data, p.name)
                total_bytes += len(data)
                found += 1
        self.assertEqual(found, expected_count)
        self.assertLessEqual(
            total_bytes,
            int(2.5 * 1024 * 1024),
            f"Total voice asset size {total_bytes / (1024 * 1024):.2f} MB exceeds 2.5 MB budget",
        )

    def test_unrevealed_player_death_event_privacy_self_vs_others(self):
        specs = [{"player_id": f"p{i}", "name": f"玩家{i}", "is_bot": False} for i in range(6)]
        settings = RoomSettings(reveal_on_death=False)
        engine = GameEngine(specs, settings=settings)
        engine.phase = "playing"
        engine.sub_phase = "action"

        # Find a non-mom player so killing them does not trigger game_over
        victim = next(p for p in engine.players if p.role != "mom")
        bystander = next(p for p in engine.players if p.seat != victim.seat)
        victim.revealed = False
        bystander.known_roles.pop(victim.seat, None)

        engine._mark_thoroughly_dead(victim, badge="阵亡出局", target_text="彻底出局")

        # Victim's own client view MUST preserve victim's real role on player_dead event & player object
        self_state = engine.get_state_for(victim.player_id)
        self_dead_evt = next(
            e for e in reversed(self_state["events"]) if e["type"] == "player_dead" and e["seat"] == victim.seat
        )
        self.assertEqual(self_dead_evt["role"], victim.role)
        self_player_view = next(p for p in self_state["players"] if p["seat"] == victim.seat)
        self.assertEqual(self_player_view["role"], victim.role)

        # Uninformed bystander MUST NOT receive victim's role in player_dead event or player view
        other_state = engine.get_state_for(bystander.player_id)
        other_dead_evt = next(
            e for e in reversed(other_state["events"]) if e["type"] == "player_dead" and e["seat"] == victim.seat
        )
        self.assertIsNone(other_dead_evt["role"])
        other_victim_view = next(p for p in other_state["players"] if p["seat"] == victim.seat)
        self.assertFalse(other_victim_view["revealed"])
        self.assertIsNone(other_victim_view["role"])


if __name__ == "__main__":
    unittest.main()

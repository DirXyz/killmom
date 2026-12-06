import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aiohttp import web

import platform_env
from server.updater import UpdateManager, apply_mirror_prefix, generate_pc_updater_script, select_pc_asset
from version import APP_VERSION, check_version_match, compare_semver, parse_semver


class TestVersionAndUpdater(unittest.IsolatedAsyncioTestCase):
    def test_semver_and_handshake_validation(self):
        self.assertEqual(parse_semver("v1.2.3"), (1, 2, 3))
        self.assertEqual(compare_semver("1.0.0", "1.0.1"), -1)
        self.assertEqual(compare_semver("v1.0.0", "1.0.0"), 0)
        self.assertEqual(compare_semver("2.0.0", "1.9.9"), 1)

        ok, _ = check_version_match("1.0.0", 2, "v1.0.0", 2)
        self.assertTrue(ok)

        bad, msg = check_version_match("1.0.0", 2, "0.9.0", 2)
        self.assertFalse(bad)
        self.assertIn("v1.0.0", msg)
        self.assertIn("v0.9.0", msg)

        bad_proto, _ = check_version_match("1.0.0", 2, "1.0.0", 1)
        self.assertFalse(bad_proto)

    def test_mirror_and_asset_selection_and_bat_generation(self):
        self.assertEqual(
            apply_mirror_prefix("https://github.com/a/b.exe", "https://ghfast.top"),
            "https://ghfast.top/https://github.com/a/b.exe",
        )
        assets = [
            {"name": "KillMom-android.apk", "size": 100, "browser_download_url": "https://example.com/app.apk"},
            {"name": "KillMom.zip", "size": 200, "browser_download_url": "https://example.com/win.zip"},
            {"name": "KillMom.exe", "size": 300, "browser_download_url": "https://example.com/win.exe"},
        ]
        chosen = select_pc_asset(assets)
        self.assertIsNotNone(chosen)
        assert chosen is not None
        self.assertEqual(chosen["name"], "KillMom.exe")

        with tempfile.TemporaryDirectory() as tmp:
            dl = Path(tmp) / "KillMom-new.exe"
            dl.write_bytes(b"mz")
            target = Path(tmp) / "KillMom.exe"
            bat = generate_pc_updater_script(dl, target, 999999, target, parent_pid=888888)
            self.assertTrue(bat.exists())
            content = bat.read_text(encoding="utf-8")
            self.assertIn('set "_MEIPASS2="', content)
            self.assertIn('set "PYINSTALLER_RESET_ENVIRONMENT=1"', content)
            self.assertIn("ping -n 2 127.0.0.1", content)
            self.assertIn("tasklist /FI", content)
            self.assertIn("copy /Y", content)
            self.assertNotIn("timeout /t", content)
            bat.unlink(missing_ok=True)

            # Zip injection-safe env var usage & URL safety check
            zdl = Path(tmp) / "a';calc;'.zip"
            zdl.write_bytes(b"pk")
            zbat = generate_pc_updater_script(zdl, Path(tmp), 999998, target)
            zcontent = zbat.read_text(encoding="utf-8")
            self.assertIn("$env:KM_UPD_SRC", zcontent)
            zbat.unlink(missing_ok=True)

            self.assertFalse(UpdateManager._is_safe_download_url("http://127.0.0.1:8080/evil.exe"))
            self.assertFalse(UpdateManager._is_safe_download_url("file:///C:/Windows/System32/calc.exe"))
            self.assertTrue(UpdateManager._is_safe_download_url("https://github.com/DirXyz/killmom/releases/download/v1.4.4/KillMom.exe"))

    async def test_update_check_normal_and_rate_limit(self):
        mode = {"status": "update"}

        async def handle_latest(_request: web.Request) -> web.Response:
            if mode["status"] == "rate_limit":
                return web.Response(status=403, headers={"X-RateLimit-Reset": "1900000000"})
            if mode["status"] == "404":
                return web.Response(status=404)
            return web.json_response(
                {
                    "tag_name": "v9.9.9",
                    "body": "新增旁观者模式",
                    "html_url": "https://github.com/DirXyz/killmom/releases/tag/v9.9.9",
                    "assets": [
                        {
                            "name": "KillMom.exe",
                            "size": 12345,
                            "browser_download_url": "https://github.com/DirXyz/killmom/releases/download/v9.9.9/KillMom.exe",
                        }
                    ],
                }
            )

        app = web.Application()
        app.router.add_get("/repos/DirXyz/killmom/releases/latest", handle_latest)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        assert site._server and site._server.sockets
        port = int(site._server.sockets[0].getsockname()[1])
        api_url = f"http://127.0.0.1:{port}/repos/DirXyz/killmom/releases/latest"

        mgr = UpdateManager()
        try:
            res = await mgr.check_latest(api_url=api_url)
            self.assertTrue(res["ok"])
            self.assertTrue(res["has_update"])
            self.assertEqual(res["latest_version"], "9.9.9")
            self.assertEqual(res["asset"]["name"], "KillMom.exe")

            mode["status"] = "rate_limit"
            rl = await mgr.check_latest(api_url=api_url)
            self.assertFalse(rl["ok"])
            self.assertTrue(rl.get("rate_limited"))

            mode["status"] = "404"
            none_rel = await mgr.check_latest(api_url=api_url)
            self.assertTrue(none_rel["ok"])
            self.assertFalse(none_rel["has_update"])
            self.assertEqual(none_rel["current_version"], APP_VERSION)
        finally:
            await runner.cleanup()

    def test_client_config_defaults_and_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            with patch.object(platform_env, "get_config_path", return_value=cfg_path):
                initial = platform_env.load_user_config()
                # Initial default nickname MUST be empty string ""
                self.assertEqual(initial["nickname"], "")
                self.assertEqual(initial["graphics_quality"], "high")
                self.assertEqual(initial["master_volume"], 100)

                saved = platform_env.save_user_config(
                    {
                        "nickname": "  阿明  ",
                        "graphics_quality": "low",
                        "fps_limit": 60,
                        "shake_intensity": 50,
                        "master_volume": 80,
                        "bgm_volume": 30,
                        "sfx_volume": 90,
                        "joystick_mode": "floating",
                    }
                )
                self.assertEqual(saved["nickname"], "阿明")
                self.assertEqual(saved["graphics_quality"], "low")
                self.assertEqual(saved["fps_limit"], 60)
                self.assertEqual(saved["joystick_mode"], "floating")

                reloaded = platform_env.load_user_config()
                self.assertEqual(reloaded["nickname"], "阿明")
                self.assertEqual(reloaded["sfx_volume"], 90)


if __name__ == "__main__":
    unittest.main()

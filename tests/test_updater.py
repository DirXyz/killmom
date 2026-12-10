import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import aiohttp
from aiohttp import web

import platform_env
from main import DesktopControlApp
from server.updater import (
    MIN_EXE_SIZE_BYTES,
    UpdateManager,
    apply_mirror_prefix,
    generate_pc_updater_script,
    is_allowed_raw_download_url,
    is_valid_mirror_prefix,
    select_pc_asset,
)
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
            self.assertIn(".bak", content)
            self.assertIn("updater.log", content)
            self.assertIn("gtr 45", content)
            self.assertNotIn("timeout /t", content)
            bat.unlink(missing_ok=True)

            # Percent sign escaping in paths
            pct_dir = Path(tmp) / "100%safe"
            pct_dir.mkdir(exist_ok=True)
            pct_dl = pct_dir / "KillMom-new.exe"
            pct_dl.write_bytes(b"mz")
            pct_target = pct_dir / "KillMom.exe"
            pbat = generate_pc_updater_script(pct_dl, pct_target, 999997, pct_target)
            pcontent = pbat.read_text(encoding="utf-8")
            self.assertIn("100%%safe", pcontent)
            pbat.unlink(missing_ok=True)

            # Zip injection-safe env var usage & URL safety check
            zdl = Path(tmp) / "a';calc;'.zip"
            zdl.write_bytes(b"pk")
            zbat = generate_pc_updater_script(zdl, Path(tmp), 999998, target)
            zcontent = zbat.read_text(encoding="utf-8")
            self.assertIn("$env:KM_UPD_SRC", zcontent)
            self.assertIn("updater.log", zcontent)
            zbat.unlink(missing_ok=True)

            # Strict whitelist checks for raw download_url & mirror_prefix
            self.assertFalse(UpdateManager._is_safe_download_url("http://127.0.0.1:8080/evil.exe"))
            self.assertFalse(UpdateManager._is_safe_download_url("file:///C:/Windows/System32/calc.exe"))
            self.assertFalse(UpdateManager._is_safe_download_url("https://evil.example.com/KillMom.exe"))
            self.assertFalse(UpdateManager._is_safe_download_url("https://github.com/other/repo/releases/download/v1.0.0/KillMom.exe"))
            self.assertTrue(
                UpdateManager._is_safe_download_url(
                    "https://github.com/DirXyz/killmom/releases/download/v1.4.4/KillMom.exe"
                )
            )
            self.assertTrue(
                UpdateManager._is_safe_download_url(
                    "https://objects.githubusercontent.com/github-production-release-asset/12345/KillMom.exe"
                )
            )
            self.assertTrue(
                UpdateManager._is_safe_download_url(
                    "https://github.com/DirXyz/killmom/releases/download/v1.5.4/KillMom.exe",
                    "https://ghfast.top/",
                )
            )
            self.assertFalse(
                UpdateManager._is_safe_download_url(
                    "https://github.com/DirXyz/killmom/releases/download/v1.5.4/KillMom.exe",
                    "http://127.0.0.1:8080/",
                )
            )
            self.assertFalse(
                UpdateManager._is_safe_download_url(
                    "https://github.com/DirXyz/killmom/releases/download/v1.5.4/KillMom.exe",
                    "http://192.168.1.1/",
                )
            )
            self.assertFalse(is_valid_mirror_prefix("http://localhost:9000/"))
            self.assertFalse(is_allowed_raw_download_url("https://attacker.com/KillMom.exe"))

    async def test_update_check_normal_and_rate_limit_fallback(self):
        mode = {"status": "update", "fallback_ok": True}

        async def handle_latest(_request: web.Request) -> web.Response:
            if mode["status"] == "rate_limit":
                return web.Response(status=403, headers={"X-RateLimit-Reset": "1900000000"})
            if mode["status"] == "rate_limit_429":
                return web.Response(status=429)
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

        async def handle_redirect_latest(_request: web.Request) -> web.Response:
            if not mode["fallback_ok"]:
                return web.Response(status=502, text="bad gateway")
            raise web.HTTPFound("https://github.com/DirXyz/killmom/releases/tag/v9.8.7")

        app = web.Application()
        app.router.add_get("/repos/DirXyz/killmom/releases/latest", handle_latest)
        app.router.add_get("/releases/latest", handle_redirect_latest)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        assert site._server and site._server.sockets
        port = int(site._server.sockets[0].getsockname()[1])
        api_url = f"http://127.0.0.1:{port}/repos/DirXyz/killmom/releases/latest"
        fallback_url = f"http://127.0.0.1:{port}/releases/latest"

        mgr = UpdateManager()
        try:
            res = await mgr.check_latest(api_url=api_url, fallback_url=fallback_url)
            self.assertTrue(res["ok"])
            self.assertTrue(res["has_update"])
            self.assertEqual(res["latest_version"], "9.9.9")
            self.assertEqual(res["asset"]["name"], "KillMom.exe")

            # 403 rate limit falls back to releases/latest 302 redirect and discovers new version
            mode["status"] = "rate_limit"
            mode["fallback_ok"] = True
            fb403 = await mgr.check_latest(api_url=api_url, fallback_url=fallback_url)
            self.assertTrue(fb403["ok"])
            self.assertTrue(fb403["has_update"])
            self.assertTrue(fb403.get("via_fallback"))
            self.assertEqual(fb403["latest_version"], "9.8.7")
            self.assertEqual(
                fb403["asset"]["download_url"],
                "https://github.com/DirXyz/killmom/releases/download/v9.8.7/KillMom.exe",
            )

            # 429 rate limit also falls back cleanly
            mode["status"] = "rate_limit_429"
            fb429 = await mgr.check_latest(api_url=api_url, fallback_url=fallback_url)
            self.assertTrue(fb429["ok"])
            self.assertEqual(fb429["tag_name"], "v9.8.7")

            # When fallback also fails, returns rate_limited error
            mode["status"] = "rate_limit"
            mode["fallback_ok"] = False
            rl = await mgr.check_latest(api_url=api_url, fallback_url=fallback_url)
            self.assertFalse(rl["ok"])
            self.assertTrue(rl.get("rate_limited"))

            mode["status"] = "404"
            none_rel = await mgr.check_latest(api_url=api_url, fallback_url=fallback_url)
            self.assertTrue(none_rel["ok"])
            self.assertFalse(none_rel["has_update"])
            self.assertEqual(none_rel["current_version"], APP_VERSION)
        finally:
            await runner.cleanup()

    async def test_download_rejects_html_truncated_non_whitelist_and_preserves_old_exe(self):
        async def handle_html(_request: web.Request) -> web.Response:
            return web.Response(status=200, content_type="text/html", text="<html>blocked</html>")

        async def handle_truncated(_request: web.Request) -> web.Response:
            # Sends MZ payload smaller than declared expected_size (and < 1MB)
            return web.Response(status=200, content_type="application/octet-stream", body=b"MZ" + b"\x00" * 1024)

        async def handle_valid_exe(_request: web.Request) -> web.Response:
            return web.Response(
                status=200,
                content_type="application/octet-stream",
                body=b"MZ" + b"\x00" * (MIN_EXE_SIZE_BYTES + 16),
            )

        app = web.Application()
        app.router.add_get("/html.exe", handle_html)
        app.router.add_get("/trunc.exe", handle_truncated)
        app.router.add_get("/valid.exe", handle_valid_exe)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        assert site._server and site._server.sockets
        port = int(site._server.sockets[0].getsockname()[1])
        base = f"http://127.0.0.1:{port}"

        mgr = UpdateManager()
        try:
            # Non-whitelist public URL rejected immediately by start_download
            bad = mgr.start_download("https://evil.example.org/KillMom.exe", "KillMom.exe")
            self.assertFalse(bad["ok"])

            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                out_exe = tmp_path / "KillMom.exe"
                old_bytes = b"OLD_BINARY_KEEP_ME"
                out_exe.write_bytes(old_bytes)

                # 200 text/html intercept page must error and NOT overwrite old exe or leave .part
                await mgr._download_worker(f"{base}/html.exe", out_exe, expected_size=0)
                self.assertEqual(mgr.download_state.status, "error")
                self.assertIn("text/html", mgr.download_state.error or "")
                self.assertEqual(out_exe.read_bytes(), old_bytes)
                self.assertFalse(Path(f"{out_exe}.part").exists())

                # Truncated/undersized file must error, not generate target, and keep old exe intact
                new_exe = tmp_path / "KillMom-fresh.exe"
                await mgr._download_worker(
                    f"{base}/trunc.exe", new_exe, expected_size=MIN_EXE_SIZE_BYTES + 500
                )
                self.assertEqual(mgr.download_state.status, "error")
                self.assertFalse(new_exe.exists())
                self.assertFalse(Path(f"{new_exe}.part").exists())

                # Valid MZ >= 1MB exe succeeds and atomically writes target
                await mgr._download_worker(
                    f"{base}/valid.exe", new_exe, expected_size=MIN_EXE_SIZE_BYTES + 18
                )
                self.assertEqual(mgr.download_state.status, "ready")
                self.assertTrue(new_exe.exists())
                self.assertFalse(Path(f"{new_exe}.part").exists())
                self.assertEqual(new_exe.stat().st_size, MIN_EXE_SIZE_BYTES + 18)
        finally:
            await runner.cleanup()

    async def test_desktop_api_requires_session_token(self):
        web_dir = Path(__file__).resolve().parent.parent / "web"
        ctrl = DesktopControlApp(web_dir=web_dir, auto_exit=False)
        port = await ctrl.start()
        base = f"http://127.0.0.1:{port}"
        try:
            async with aiohttp.ClientSession() as session:
                # Homepage serves injected meta km-token
                async with session.get(f"{base}/") as resp:
                    self.assertEqual(resp.status, 200)
                    html = await resp.text()
                    self.assertIn(f'content="{ctrl.api_token}"', html)

                # Missing token rejected with 403
                async with session.get(f"{base}/api/app/info") as resp:
                    self.assertEqual(resp.status, 403)

                # Wrong token rejected with 403
                async with session.get(
                    f"{base}/api/app/info", headers={"X-KM-Token": "wrong-token"}
                ) as resp:
                    self.assertEqual(resp.status, 403)

                # Valid token succeeds
                async with session.get(
                    f"{base}/api/app/info", headers={"X-KM-Token": ctrl.api_token}
                ) as resp:
                    self.assertEqual(resp.status, 200)
                    data = await resp.json()
                    self.assertTrue(data["ok"])
        finally:
            await ctrl.cleanup()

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

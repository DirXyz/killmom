"""Desktop launcher and local control server for KM Card Game."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

from aiohttp import WSMsgType, web

from game.offline import OfflineGame
from platform_env import (
    get_logs_dir,
    get_user_data_dir,
    is_frozen,
    load_user_config,
    resolve_base_dir,
    save_user_config,
)
from server.protocol import (
    CLIENT_HELLO,
    FRAME_BINARY,
    FRAME_PING,
    FRAME_PONG,
    FRAME_TEXT,
    SERVER_HELLO,
    probe_km_tcp,
    read_frame,
    write_frame,
)
from server.room_server import RoomServer, get_local_ips
from server.updater import UpdateManager
from version import APP_VERSION, GITHUB_REPO, PROTOCOL_VERSION, check_version_match


def setup_logging() -> None:
    log_path = get_logs_dir() / "killmom.log"
    logging.basicConfig(
        filename=str(log_path),
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        encoding="utf-8",
    )


def find_app_browser() -> Optional[str]:
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    for name in ("msedge", "chrome", "chromium"):
        found = shutil.which(name)
        if found:
            return found
    return None


def launch_desktop_window(url: str) -> None:
    browser = find_app_browser()
    if browser:
        try:
            subprocess.Popen(
                [
                    browser,
                    f"--app={url}",
                    "--window-size=1380,860",
                    "--new-window",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
        except Exception as exc:
            logging.warning("Failed to launch app browser %s: %s", browser, exc)
    webbrowser.open(url)


class DesktopControlApp:
    def __init__(self, web_dir: Path, auto_exit: bool = True) -> None:
        self.web_dir = web_dir
        self.auto_exit = auto_exit
        self.hosted_room: Optional[RoomServer] = None
        self.offline = OfflineGame()
        self.updater = UpdateManager()
        self.api_token: str = secrets.token_urlsafe(24)
        self.local_clients: set[web.WebSocketResponse] = set()
        self.has_ever_connected = False
        self._shutdown_event = asyncio.Event()
        self._exit_timer: Optional[asyncio.Task[None]] = None
        self._runner: Optional[web.AppRunner] = None

    async def start(self) -> int:
        app = web.Application(middlewares=[self._local_origin_guard])
        app.router.add_get("/", self._handle_index)
        app.router.add_static("/static", self.web_dir, show_index=False)
        app.router.add_get("/api/app/info", self._handle_app_info)
        app.router.add_post("/api/offline", self._handle_offline)
        app.router.add_get("/api/settings/config", self._handle_get_config)
        app.router.add_post("/api/settings/config", self._handle_save_config)
        app.router.add_post("/api/settings/mirror", self._handle_save_mirror)
        app.router.add_post("/api/update/check", self._handle_update_check)
        app.router.add_post("/api/update/download", self._handle_update_download)
        app.router.add_get("/api/update/status", self._handle_update_status)
        app.router.add_post("/api/update/apply", self._handle_update_apply)
        app.router.add_get("/api/host/status", self._handle_host_status)
        app.router.add_post("/api/host/start", self._handle_host_start)
        app.router.add_post("/api/host/stop", self._handle_host_stop)
        app.router.add_post("/api/net/probe", self._handle_net_probe)
        app.router.add_get("/api/relay-ws", self._handle_relay_ws)
        app.router.add_get("/api/local-ws", self._handle_local_ws)

        self._runner = web.AppRunner(app, access_log=None)
        await self._runner.setup()
        site = web.TCPSite(self._runner, "127.0.0.1", 0)
        await site.start()
        assert site._server and site._server.sockets
        return int(site._server.sockets[0].getsockname()[1])

    @web.middleware
    async def _local_origin_guard(
        self, request: web.Request, handler: Any
    ) -> web.StreamResponse:
        if request.path.startswith("/api/"):
            origin = str(request.headers.get("Origin") or "").strip()
            if origin:
                parsed = urlparse(origin)
                if parsed.hostname not in ("127.0.0.1", "localhost"):
                    return web.json_response({"ok": False, "error": "禁止跨站调用本地接口。"}, status=403)
            header_token = str(request.headers.get("X-KM-Token") or "").strip()
            query_token = (
                str(request.query.get("token") or "").strip()
                if request.path in ("/api/relay-ws", "/api/local-ws")
                else ""
            )
            provided = header_token or query_token
            if not provided or not secrets.compare_digest(provided, self.api_token):
                return web.json_response({"ok": False, "error": "无效的本地会话令牌。"}, status=403)
        return await handler(request)

    async def run_until_closed(self) -> None:
        await self._shutdown_event.wait()
        await self.cleanup()

    async def cleanup(self) -> None:
        if self._exit_timer:
            self._exit_timer.cancel()
            self._exit_timer = None
        for ws in list(self.local_clients):
            try:
                await ws.close()
            except Exception:
                pass
        self.local_clients.clear()
        if self.hosted_room:
            await self.hosted_room.stop()
            self.hosted_room = None
        if self._runner:
            await self._runner.cleanup()
            self._runner = None

    async def _handle_index(self, _request: web.Request) -> web.Response:
        html = (self.web_dir / "index.html").read_text(encoding="utf-8")
        meta = f'<meta name="km-token" content="{self.api_token}" />'
        if "</head>" in html:
            html = html.replace("</head>", f"  {meta}\n</head>", 1)
        else:
            html = f"{meta}\n{html}"
        return web.Response(text=html, content_type="text/html", charset="utf-8")

    async def _handle_app_info(self, _request: web.Request) -> web.Response:
        cfg = load_user_config()
        return web.json_response(
            {
                "ok": True,
                "app_version": APP_VERSION,
                "protocol_version": PROTOCOL_VERSION,
                "platform": "pc",
                "offline": True,
                "frozen": is_frozen(),
                "repo": GITHUB_REPO,
                "mirror_prefix": cfg.get("github_mirror_prefix", ""),
                "config": cfg,
                "data_dir": str(get_user_data_dir()),
            }
        )

    async def _handle_offline(self, request: web.Request) -> web.Response:
        # Share the mobile rules and bot driver without opening a LAN room.
        payload = await request.text()
        return web.Response(text=self.offline.request(payload), content_type="application/json")

    async def _handle_get_config(self, _request: web.Request) -> web.Response:
        return web.json_response({"ok": True, "config": load_user_config()})

    async def _handle_save_config(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except Exception:
            body = {}
        payload = body.get("config") if isinstance(body.get("config"), dict) else body
        cfg = save_user_config(payload if isinstance(payload, dict) else {})
        return web.json_response({"ok": True, "config": cfg})

    async def _handle_save_mirror(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except Exception:
            body = {}
        cfg = save_user_config({"github_mirror_prefix": body.get("mirror_prefix", "")})
        return web.json_response({"ok": True, "mirror_prefix": cfg.get("github_mirror_prefix", "")})

    async def _handle_update_check(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except Exception:
            body = {}
        cfg = load_user_config()
        if "mirror_prefix" in body and body["mirror_prefix"] is not None:
            mirror = str(body["mirror_prefix"]).strip()
        else:
            mirror = str(cfg.get("github_mirror_prefix", "") or "").strip()
        result = await self.updater.check_latest(mirror_prefix=mirror)
        return web.json_response(result)

    async def _handle_update_download(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except Exception:
            body = {}
        url = str(body.get("download_url") or "").strip()
        filename = str(body.get("filename") or "KillMom-update.exe").strip()
        if not url:
            return web.json_response({"ok": False, "error": "缺少下载地址。"}, status=400)
        cfg = load_user_config()
        if "mirror_prefix" in body and body["mirror_prefix"] is not None:
            mirror = str(body["mirror_prefix"]).strip()
        else:
            mirror = str(cfg.get("github_mirror_prefix", "") or "").strip()
        try:
            expected_size = max(0, int(body.get("expected_size") or body.get("size") or 0))
        except (TypeError, ValueError):
            expected_size = 0
        res = self.updater.start_download(
            url, filename, mirror_prefix=mirror, expected_size=expected_size
        )
        return web.json_response(res)

    async def _handle_update_status(self, _request: web.Request) -> web.Response:
        return web.json_response(self.updater.download_state.to_dict())

    async def _handle_update_apply(self, _request: web.Request) -> web.Response:
        loop = asyncio.get_running_loop()

        def _schedule_shutdown() -> None:
            loop.call_later(0.25, self._shutdown_event.set)
            hard_exit = threading.Timer(3.0, os._exit, args=(0,))
            hard_exit.daemon = True
            hard_exit.start()

        res = self.updater.apply_and_restart(_schedule_shutdown)
        return web.json_response(res)

    async def _handle_host_status(self, _request: web.Request) -> web.Response:
        return web.json_response(
            {
                "running": self.hosted_room is not None,
                "port": self.hosted_room.bound_port if self.hosted_room else None,
                "local_ips": get_local_ips(),
            }
        )

    async def _handle_host_start(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except Exception:
            body = {}
        try:
            port = int(body.get("port", 25678))
            if port < 1024 or port > 65535:
                raise ValueError("端口号必须在 1024 到 65535 之间。")
        except (TypeError, ValueError) as exc:
            return web.json_response({"ok": False, "error": str(exc)}, status=400)

        if self.hosted_room:
            await self.hosted_room.stop()
            self.hosted_room = None

        room = RoomServer(self.web_dir, port=port, host="0.0.0.0")
        try:
            bound_port = await room.start()
        except OSError as exc:
            return web.json_response(
                {"ok": False, "error": f"端口 {port} 启动失败（可能已被占用）：{exc}"},
                status=400,
            )

        self.hosted_room = room
        return web.json_response(
            {"ok": True, "port": bound_port, "local_ips": get_local_ips()}
        )

    async def _handle_host_stop(self, _request: web.Request) -> web.Response:
        if self.hosted_room:
            await self.hosted_room.stop()
            self.hosted_room = None
        return web.json_response({"ok": True})

    @staticmethod
    def _normalize_target(raw_addr: str) -> tuple[str, str, str, int]:
        cleaned = str(raw_addr or "").strip().replace("：", ":")
        if not cleaned:
            raise ValueError("请输入房主地址（IP:端口 或 樱花映射域名:端口）。")
        use_tls = cleaned.lower().startswith(("wss://", "https://"))
        if not cleaned.lower().startswith(("ws://", "wss://", "http://", "https://")):
            cleaned = f"ws://{cleaned}"
        parsed = urlparse(cleaned)
        host = parsed.hostname or ""
        if not host:
            raise ValueError("地址格式不正确，请输入如 192.168.1.10:25678 或 frp.example.com:12345。")
        port = parsed.port or (443 if use_tls else 25678)
        ws_scheme = "wss" if use_tls else "ws"
        http_scheme = "https" if use_tls else "http"
        return (
            f"{ws_scheme}://{host}:{port}/ws",
            f"{http_scheme}://{host}:{port}/api/health",
            host,
            port,
        )

    async def _handle_net_probe(self, request: web.Request) -> web.Response:
        try:
            body = await request.json()
        except Exception:
            body = {}
        try:
            ws_url, _health_url, host, port = self._normalize_target(body.get("addr", ""))
        except ValueError as exc:
            return web.json_response({"ok": False, "detail": str(exc)}, status=400)

        try:
            data = await probe_km_tcp(host, port, timeout=4.0)
            if data.get("game") == "KillMom":
                host_ver = data.get("app_version") or "未知"
                host_proto = data.get("protocol_version")
                matched, _ = check_version_match(
                    str(host_ver),
                    int(host_proto or 0),
                    APP_VERSION,
                    PROTOCOL_VERSION,
                )
                ver_tip = "版本一致，放心开黑" if matched else f"版本对不上（你是 v{APP_VERSION}）"
                return web.json_response(
                    {
                        "ok": True,
                        "ws_url": ws_url,
                        "host_version": host_ver,
                        "version_matched": matched,
                        "detail": (
                            f"通了！房主是 v{host_ver}（{ver_tip}），"
                            f"桌上 {data.get('players', 0)}/{data.get('max_players', 6)} 人 · 围观 {data.get('spectators', 0)} 人。"
                        ),
                    }
                )
            return web.json_response(
                {"ok": False, "ws_url": ws_url, "detail": "这个端口不是 KillMom 房间，再核对下地址吧！"}
            )
        except socket.gaierror:
            return web.json_response({"ok": False, "ws_url": ws_url, "detail": f"找不到这个地址：{host}"})
        except asyncio.TimeoutError:
            return web.json_response(
                {
                    "ok": False,
                    "ws_url": ws_url,
                    "detail": f"连 {host}:{port} 超时啦！看看房主开桌没，樱花映射是不是选了 TCP 隧道。",
                }
            )
        except OSError as exc:
            return web.json_response(
                {
                    "ok": False,
                    "ws_url": ws_url,
                    "detail": f"连不上 {host}:{port}（{exc}）。喊房主确认开桌且隧道亮灯了吧！",
                }
            )
        except Exception as exc:
            return web.json_response(
                {"ok": False, "ws_url": ws_url, "detail": f"协议握手失败：{exc}"}
            )

    async def _handle_relay_ws(self, request: web.Request) -> web.WebSocketResponse:
        client_ws = web.WebSocketResponse(max_msg_size=256 * 1024, heartbeat=15.0)
        await client_ws.prepare(request)

        target_url = request.query.get("url", "").strip()
        try:
            _, _, host, port = self._normalize_target(target_url)
        except ValueError as exc:
            await client_ws.send_str(json.dumps({"type": "error", "message": str(exc)}, ensure_ascii=False))
            await client_ws.close()
            return client_ws

        up_writer: Optional[asyncio.StreamWriter] = None
        try:
            up_reader, up_writer = await asyncio.wait_for(
                asyncio.open_connection(host, port), timeout=8.0
            )
            up_writer.write(CLIENT_HELLO)
            await up_writer.drain()
            hello = await asyncio.wait_for(
                up_reader.readexactly(len(SERVER_HELLO)), timeout=5.0
            )
            if hello != SERVER_HELLO:
                raise ValueError(f"对方端口返回的不是 KillMom 协议（收到 {hello!r}）")

            write_lock = asyncio.Lock()

            async def safe_write(ftype: int, data: bytes) -> None:
                assert up_writer is not None
                async with write_lock:
                    if not up_writer.is_closing():
                        await write_frame(up_writer, ftype, data)

            async def c2u() -> None:
                async for msg in client_ws:
                    if msg.type == WSMsgType.TEXT:
                        await safe_write(FRAME_TEXT, msg.data.encode("utf-8"))
                    elif msg.type == WSMsgType.BINARY:
                        await safe_write(FRAME_BINARY, msg.data)
                    elif msg.type in (WSMsgType.CLOSE, WSMsgType.ERROR):
                        break

            async def u2c() -> None:
                while True:
                    try:
                        ftype, payload = await read_frame(up_reader)
                    except (asyncio.IncompleteReadError, ConnectionResetError, BrokenPipeError):
                        break
                    if ftype == FRAME_TEXT:
                        await client_ws.send_str(payload.decode("utf-8"))
                    elif ftype == FRAME_BINARY:
                        await client_ws.send_bytes(payload)
                    elif ftype == FRAME_PING:
                        await safe_write(FRAME_PONG, b"")

            async def keepalive() -> None:
                while True:
                    await asyncio.sleep(15.0)
                    await safe_write(FRAME_PING, b"")

            t1 = asyncio.create_task(c2u())
            t2 = asyncio.create_task(u2c())
            t3 = asyncio.create_task(keepalive())
            _, pending = await asyncio.wait(
                {t1, t2}, return_when=asyncio.FIRST_COMPLETED
            )
            for task in pending:
                task.cancel()
            t3.cancel()
            for task in (*pending, t3):
                try:
                    await task
                except Exception:
                    pass
        except Exception as exc:
            if not client_ws.closed:
                try:
                    await client_ws.send_str(
                        json.dumps(
                            {
                                "type": "error",
                                "message": f"直连目标房间失败：{exc}（若用樱花映射，请确认隧道类型为 TCP、本地IP为 127.0.0.1 且房主已开启房间）",
                            },
                            ensure_ascii=False,
                        )
                    )
                except Exception:
                    pass
        finally:
            if up_writer is not None:
                try:
                    up_writer.close()
                    await up_writer.wait_closed()
                except Exception:
                    pass
            if not client_ws.closed:
                await client_ws.close()
        return client_ws

    async def _handle_local_ws(self, request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(heartbeat=10.0)
        await ws.prepare(request)
        self.local_clients.add(ws)
        self.has_ever_connected = True
        if self._exit_timer:
            self._exit_timer.cancel()
            self._exit_timer = None

        try:
            async for msg in ws:
                if msg.type == WSMsgType.ERROR:
                    break
        finally:
            self.local_clients.discard(ws)
            if self.auto_exit and self.has_ever_connected and not self.local_clients:
                self._exit_timer = asyncio.create_task(self._delayed_exit())
        return ws

    async def _delayed_exit(self) -> None:
        try:
            await asyncio.sleep(5.0)
            if not self.local_clients:
                self._shutdown_event.set()
        except asyncio.CancelledError:
            pass


async def run_desktop(open_browser: bool = True, auto_exit: bool = True) -> None:
    web_dir = resolve_base_dir() / "web"
    ctrl = DesktopControlApp(web_dir=web_dir, auto_exit=auto_exit)
    port = await ctrl.start()
    url = f"http://127.0.0.1:{port}/"
    logging.info("Desktop UI server listening on %s", url)
    if open_browser:
        launch_desktop_window(url)
    else:
        print(f"UI listening at {url}", flush=True)

    try:
        await ctrl.run_until_closed()
    except (KeyboardInterrupt, asyncio.CancelledError):
        await ctrl.cleanup()


async def run_server_only(port: int) -> None:
    web_dir = resolve_base_dir() / "web"
    room = RoomServer(web_dir=web_dir, port=port, host="0.0.0.0")
    bound = await room.start()
    ips = get_local_ips()
    print(f"KM Server running on 0.0.0.0:{bound} (LAN IPs: {', '.join(ips)})", flush=True)
    try:
        while True:
            await asyncio.sleep(3600)
    except (KeyboardInterrupt, asyncio.CancelledError):
        await room.stop()


def main() -> None:
    setup_logging()
    parser = argparse.ArgumentParser(description="KillMom 6人暗战卡牌桌游")
    parser.add_argument("--server-only", action="store_true", help="仅启动无界面联机服务端")
    parser.add_argument("--port", type=int, default=25678, help="服务端监听端口")
    parser.add_argument("--no-browser", action="store_true", help="不自动弹出桌面窗口")
    parser.add_argument("--no-auto-exit", action="store_true", help="关闭窗口后不自动退出后台")
    args = parser.parse_args()

    try:
        if args.server_only:
            asyncio.run(run_server_only(args.port))
        else:
            asyncio.run(
                run_desktop(
                    open_browser=not args.no_browser,
                    auto_exit=not args.no_auto_exit,
                )
            )
    except KeyboardInterrupt:
        pass
    except Exception:
        logging.exception("Fatal error in KM Card Game")
        raise


if __name__ == "__main__":
    main()

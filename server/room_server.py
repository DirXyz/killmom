"""Single-port raw-binary TCP + HTTP/WebSocket multiplexed game & voice server."""

from __future__ import annotations

import asyncio
import collections
import json
import logging
import socket
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional, Protocol, Tuple, Union

logger = logging.getLogger(__name__)

from aiohttp import WSMsgType, web

from game.ai import find_pending_bot_action
from game.constants import RoomSettings
from game.engine import GameEngine, GameError
from version import APP_VERSION, PROTOCOL_VERSION, check_version_match
from .protocol import (
    CLIENT_HELLO,
    FRAME_BINARY,
    FRAME_PING,
    FRAME_PONG,
    FRAME_PROBE_REQ,
    FRAME_PROBE_RESP,
    FRAME_TEXT,
    MAGIC_PREFIX,
    SERVER_HELLO,
    read_frame,
    write_frame,
)


def get_local_ips() -> List[str]:
    ips: List[str] = []
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            if ip not in ips and not ip.startswith("127."):
                ips.insert(0, ip)
    except OSError:
        pass
    if not ips:
        ips.append("127.0.0.1")
    return ips


class ClientConn(Protocol):
    @property
    def closed(self) -> bool: ...
    async def send_str(self, data: str) -> None: ...
    async def send_bytes(self, data: bytes) -> None: ...
    async def close(self) -> None: ...


class WSClientConn:
    def __init__(self, ws: web.WebSocketResponse) -> None:
        self.ws = ws

    @property
    def closed(self) -> bool:
        return self.ws.closed

    async def send_str(self, data: str) -> None:
        if not self.ws.closed:
            await self.ws.send_str(data)

    async def send_bytes(self, data: bytes) -> None:
        if not self.ws.closed:
            await self.ws.send_bytes(data)

    async def close(self) -> None:
        if not self.ws.closed:
            await self.ws.close()


class TCPClientConn:
    def __init__(self, writer: asyncio.StreamWriter) -> None:
        self.writer = writer
        self._lock = asyncio.Lock()
        self._closed = False

    @property
    def closed(self) -> bool:
        return self._closed or self.writer.is_closing()

    async def send_str(self, data: str) -> None:
        if self.closed:
            return
        async with self._lock:
            if not self.closed:
                await write_frame(self.writer, FRAME_TEXT, data.encode("utf-8"))

    async def send_bytes(self, data: bytes) -> None:
        if self.closed:
            return
        async with self._lock:
            if not self.closed:
                await write_frame(self.writer, FRAME_BINARY, data)

    async def send_pong(self) -> None:
        if self.closed:
            return
        async with self._lock:
            if not self.closed:
                await write_frame(self.writer, FRAME_PONG, b"")

    async def send_probe_resp(self, payload: bytes) -> None:
        if self.closed:
            return
        async with self._lock:
            if not self.closed:
                await write_frame(self.writer, FRAME_PROBE_RESP, payload)

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self.writer.close()
            await self.writer.wait_closed()
        except Exception:
            pass


@dataclass
class LobbySlot:
    player_id: str
    name: str
    is_bot: bool
    is_host: bool = False
    conn: Optional[ClientConn] = None
    last_voice_ts: float = 0.0
    client_platform: str = "pc"
    client_id: str = ""
    original_name: str = ""
    disconnected_human: bool = False
    last_chat_ts: float = 0.0
    last_emoji_ts: float = 0.0
    last_interact_ts: float = 0.0
    is_ready: bool = False


@dataclass
class SpectatorSlot:
    player_id: str
    name: str
    is_host: bool = False
    conn: Optional[ClientConn] = None
    follow_seat: Optional[int] = None
    last_voice_ts: float = 0.0
    client_platform: str = "pc"
    last_chat_ts: float = 0.0


class RoomServer:
    """Runs the entire 6-player lobby, spectators, game engine, static web UI, raw TCP, and voice relay on ONE port."""

    VOICE_FRAME_MAGIC = 0x01
    VOICE_MAX_FRAMES_PER_SEC = 40
    PROMPT_TIMEOUT_SEC = 20.0
    TCP_READ_TIMEOUT_SEC = 45.0
    HTTP_PROXY_IDLE_TIMEOUT_SEC = 60.0
    HTTP_PROXY_MAX_CONCURRENT = 64

    def __init__(self, web_dir: Path, port: int = 25678, host: str = "0.0.0.0") -> None:
        self.web_dir = web_dir
        self.port = int(port)
        self.host = host

        self.settings = RoomSettings()
        self.slots: List[LobbySlot] = []
        self.spectators: List[SpectatorSlot] = []
        self.engine: Optional[GameEngine] = None

        self._conn_to_player: Dict[ClientConn, str] = {}
        self._voice_frame_times: Dict[ClientConn, Deque[float]] = {}
        self._http_proxy_sem = asyncio.Semaphore(self.HTTP_PROXY_MAX_CONCURRENT)
        self.chat_history: List[Dict[str, Any]] = []
        self._next_chat_id: int = 1
        self._prompt_id: Optional[str] = None
        self._prompt_started_at: float = 0.0

        self._runner: Optional[web.AppRunner] = None
        self._internal_http_port: int = 0
        self._tcp_servers: List[asyncio.AbstractServer] = []
        self._bg_task: Optional[asyncio.Task[None]] = None
        self._running = False
        self._cached_local_ips: List[str] = []
        self._last_ip_cache_ts: float = 0.0
        self._former_host_id: Optional[str] = None

    def _get_cached_local_ips(self) -> List[str]:
        now = time.monotonic()
        if not self._cached_local_ips or (now - self._last_ip_cache_ts) > 10.0:
            self._cached_local_ips = get_local_ips()
            self._last_ip_cache_ts = now
        return self._cached_local_ips

    @property
    def bound_port(self) -> int:
        for srv in self._tcp_servers:
            if srv.sockets:
                return int(srv.sockets[0].getsockname()[1])
        return self.port

    def _next_bot_name(self) -> str:
        zodiac = ("鼠", "牛", "虎", "兔", "龙", "蛇", "马", "羊", "猴", "鸡", "狗", "猪")
        existing = {s.name for s in self.slots}
        idx = 0
        while True:
            prefix = "小" * ((idx // len(zodiac)) + 1)
            candidate = f"{prefix}{zodiac[idx % len(zodiac)]}"
            if candidate not in existing:
                return candidate
            idx += 1

    async def start(self) -> int:
        @web.middleware
        async def cors_middleware(request: web.Request, handler: Any) -> web.StreamResponse:
            if request.method == "OPTIONS":
                return web.Response(
                    status=204,
                    headers={
                        "Access-Control-Allow-Origin": "*",
                        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                        "Access-Control-Allow-Headers": "*",
                    },
                )
            resp = await handler(request)
            if not isinstance(resp, web.WebSocketResponse):
                resp.headers["Access-Control-Allow-Origin"] = "*"
                resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
                resp.headers["Access-Control-Allow-Headers"] = "*"
            return resp

        app = web.Application(middlewares=[cors_middleware])
        app.router.add_get("/ws", self._handle_ws)
        app.router.add_get("/api/health", self._handle_health)
        app.router.add_get("/", self._handle_index)
        app.router.add_static("/static", self.web_dir, show_index=False)

        self._runner = web.AppRunner(app, access_log=None)
        await self._runner.setup()
        internal_site = web.TCPSite(self._runner, "127.0.0.1", 0, reuse_address=True)
        await internal_site.start()
        assert internal_site._server and internal_site._server.sockets
        self._internal_http_port = int(internal_site._server.sockets[0].getsockname()[1])

        self._tcp_servers = []
        primary = await asyncio.start_server(
            self._handle_raw_tcp, self.host, self.port, reuse_address=True
        )
        self._tcp_servers.append(primary)

        # Dual-stack IPv6 listener when binding all interfaces so Sakura FRP targeting ::1/localhost also works
        if self.host == "0.0.0.0":
            try:
                v6_srv = await asyncio.start_server(
                    self._handle_raw_tcp, "::", self.bound_port, reuse_address=True
                )
                self._tcp_servers.append(v6_srv)
            except OSError:
                pass

        self._running = True
        self._bg_task = asyncio.create_task(self._background_loop())
        return self.bound_port

    async def stop(self) -> None:
        self._running = False
        if self._bg_task:
            self._bg_task.cancel()
            try:
                await self._bg_task
            except asyncio.CancelledError:
                pass
            self._bg_task = None

        for conn in list(self._conn_to_player.keys()):
            try:
                await asyncio.wait_for(conn.close(), timeout=2.0)
            except Exception:
                pass
        self._conn_to_player.clear()

        for srv in self._tcp_servers:
            srv.close()
            try:
                await asyncio.wait_for(srv.wait_closed(), timeout=2.0)
            except Exception:
                pass
        self._tcp_servers = []

        if self._runner:
            await self._runner.cleanup()
            self._runner = None

    def _health_payload(self) -> Dict[str, Any]:
        return {
            "ok": True,
            "game": "KillMom",
            "app_version": APP_VERSION,
            "protocol_version": PROTOCOL_VERSION,
            "port": self.bound_port,
            "players": len(self.slots),
            "max_players": self.settings.player_count,
            "spectators": len(self.spectators),
            "max_spectators": self.settings.max_spectators,
            "in_game": self.engine is not None,
        }

    async def _handle_index(self, _request: web.Request) -> web.FileResponse:
        return web.FileResponse(self.web_dir / "index.html")

    async def _handle_health(self, _request: web.Request) -> web.Response:
        return web.json_response(self._health_payload())

    # ------------------------------------------------------------------
    # Single-Port Protocol Multiplexer (KM2026 Binary TCP vs HTTP/WS)
    # ------------------------------------------------------------------

    async def _handle_raw_tcp(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        try:
            head = await asyncio.wait_for(reader.readexactly(len(MAGIC_PREFIX)), timeout=5.0)
        except Exception:
            writer.close()
            return

        if head == MAGIC_PREFIX:
            await self._serve_km_tcp(reader, writer)
        else:
            await self._proxy_to_internal_http(head, reader, writer)

    async def _serve_km_tcp(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        conn = TCPClientConn(writer)
        player_id: Optional[str] = None
        try:
            ver = await asyncio.wait_for(reader.readexactly(2), timeout=3.0)
            if ver != CLIENT_HELLO[len(MAGIC_PREFIX):]:
                return
            writer.write(SERVER_HELLO)
            await writer.drain()

            while self._running:
                try:
                    ftype, payload = await asyncio.wait_for(
                        read_frame(reader), timeout=self.TCP_READ_TIMEOUT_SEC
                    )
                except (
                    asyncio.TimeoutError,
                    asyncio.IncompleteReadError,
                    ConnectionResetError,
                    BrokenPipeError,
                ):
                    break
                if ftype == FRAME_PROBE_REQ:
                    resp_bytes = json.dumps(
                        self._health_payload(),
                        ensure_ascii=False,
                    ).encode("utf-8")
                    await conn.send_probe_resp(resp_bytes)
                    break
                elif ftype == FRAME_PING:
                    await conn.send_pong()
                elif ftype == FRAME_TEXT:
                    try:
                        data = json.loads(payload.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        await self._send_error(conn, "无效的JSON消息格式。")
                        continue
                    if not isinstance(data, dict):
                        await self._send_error(conn, "无效的消息对象格式。")
                        continue
                    mtype = data.get("type")
                    if mtype == "join":
                        if player_id is not None or conn in self._conn_to_player:
                            await self._send_error(conn, "你已经加入房间，请勿重复加入。")
                        else:
                            player_id = await self._handle_join(conn, data)
                    elif player_id is None:
                        await self._send_error(conn, "请先输入昵称加入房间。")
                    else:
                        await self._handle_client_message(conn, player_id, data)
                elif ftype == FRAME_BINARY:
                    if player_id is not None:
                        await self._handle_voice_frame(conn, player_id, payload)
        except Exception:
            pass
        finally:
            self._voice_frame_times.pop(conn, None)
            if player_id is not None:
                await self._handle_disconnect(conn, player_id)
            await conn.close()

    async def _proxy_to_internal_http(
        self,
        initial_bytes: bytes,
        ext_reader: asyncio.StreamReader,
        ext_writer: asyncio.StreamWriter,
    ) -> None:
        acquired = False
        in_writer: Optional[asyncio.StreamWriter] = None
        try:
            await asyncio.wait_for(self._http_proxy_sem.acquire(), timeout=2.0)
            acquired = True
            in_reader, in_writer = await asyncio.wait_for(
                asyncio.open_connection("127.0.0.1", self._internal_http_port),
                timeout=5.0,
            )
            in_writer.write(initial_bytes)
            await asyncio.wait_for(in_writer.drain(), timeout=15.0)

            async def pipe(src: asyncio.StreamReader, dst: asyncio.StreamWriter) -> None:
                try:
                    while True:
                        chunk = await asyncio.wait_for(
                            src.read(65536), timeout=self.HTTP_PROXY_IDLE_TIMEOUT_SEC
                        )
                        if not chunk:
                            break
                        dst.write(chunk)
                        await asyncio.wait_for(dst.drain(), timeout=15.0)
                except Exception:
                    pass
                finally:
                    try:
                        if dst.can_write_eof():
                            dst.write_eof()
                    except Exception:
                        pass

            await asyncio.gather(
                pipe(ext_reader, in_writer),
                pipe(in_reader, ext_writer),
                return_exceptions=True,
            )
        except Exception:
            pass
        finally:
            for w in (in_writer, ext_writer):
                if w is not None:
                    try:
                        w.close()
                    except Exception:
                        pass
            if acquired:
                self._http_proxy_sem.release()

    # ------------------------------------------------------------------
    # WebSocket lifecycle & message routing
    # ------------------------------------------------------------------

    async def _handle_ws(self, request: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(max_msg_size=256 * 1024, heartbeat=15.0)
        await ws.prepare(request)
        conn = WSClientConn(ws)
        player_id: Optional[str] = None

        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT:
                    try:
                        data = json.loads(msg.data)
                    except json.JSONDecodeError:
                        await self._send_error(conn, "无效的JSON消息格式。")
                        continue
                    if not isinstance(data, dict):
                        await self._send_error(conn, "无效的消息对象格式。")
                        continue

                    mtype = data.get("type")
                    if mtype == "join":
                        if player_id is not None or conn in self._conn_to_player:
                            await self._send_error(conn, "你已经加入房间，请勿重复加入。")
                        else:
                            player_id = await self._handle_join(conn, data)
                    elif player_id is None:
                        await self._send_error(conn, "请先输入昵称加入房间。")
                    else:
                        await self._handle_client_message(conn, player_id, data)

                elif msg.type == WSMsgType.BINARY:
                    if player_id is not None:
                        await self._handle_voice_frame(conn, player_id, msg.data)

                elif msg.type == WSMsgType.ERROR:
                    break
        finally:
            if player_id is not None:
                await self._handle_disconnect(conn, player_id)

        return ws

    async def _handle_join(self, conn: ClientConn, data: Dict[str, Any]) -> Optional[str]:
        client_version = data.get("app_version")
        client_protocol = data.get("protocol_version")
        matched, err_msg = check_version_match(
            APP_VERSION, PROTOCOL_VERSION, client_version, client_protocol
        )
        if not matched:
            await self._send_json(
                conn,
                {
                    "type": "version_mismatch",
                    "code": "VERSION_MISMATCH",
                    "host_version": APP_VERSION,
                    "client_version": str(client_version or ""),
                    "host_protocol": PROTOCOL_VERSION,
                    "client_protocol": client_protocol,
                    "message": err_msg,
                },
            )
            await conn.close()
            return None

        raw_name = str(data.get("name", "")).strip()
        if len(raw_name) < 2 or len(raw_name) > 16:
            await self._send_error(conn, "先起个 2~16 字的响亮大名再进来吧！")
            return None
        name = raw_name[:16]

        client_platform = str(data.get("platform", "pc")).strip().lower() or "pc"
        client_id = str(data.get("client_id") or "").strip()[:64]
        spectator_host = bool(data.get("spectator_host", False))
        as_spectator = bool(data.get("as_spectator", False)) or spectator_host
        is_host = not self._has_any_host()
        reclaimed = False

        if spectator_host:
            if client_platform != "pc":
                await self._send_error(conn, "仅 PC 端支持以“旁观者房主（仅托管对局）”模式开房。")
                return None
            if not is_host:
                await self._send_error(conn, "房间已有房主，无法以旁观房主身份接管。")
                return None

        if as_spectator:
            cap = max(self.settings.max_spectators, 1 if spectator_host else 0)
            if len(self.spectators) >= cap:
                await self._send_error(
                    conn, f"板凳挤满啦（{len(self.spectators)}/{self.settings.max_spectators}），换个局瞧瞧？"
                )
                return None
            player_id = f"spec_{uuid.uuid4().hex[:8]}"
            spec = SpectatorSlot(
                player_id=player_id,
                name=name,
                is_host=is_host,
                conn=conn,
                follow_seat=None,
                client_platform=client_platform,
            )
            self.spectators.append(spec)
            self._conn_to_player[conn] = player_id
        else:
            if self.engine is not None:
                # Try to reclaim a disconnected human slot that fell into AI takeover
                reclaim_slot: Optional[LobbySlot] = None
                if client_id:
                    reclaim_slot = next(
                        (
                            s
                            for s in self.slots
                            if s.disconnected_human and s.conn is None and s.client_id == client_id
                        ),
                        None,
                    )
                if reclaim_slot is None and not client_id:
                    reclaim_slot = next(
                        (
                            s
                            for s in self.slots
                            if s.disconnected_human
                            and s.conn is None
                            and not s.client_id
                            and (s.original_name == name or s.name == name)
                        ),
                        None,
                    )
                if reclaim_slot is None:
                    await self._send_error(conn, "这把已经开打了！点“搬个小板凳围观”先看这局吧。")
                    return None

                reclaimed = True
                player_id = reclaim_slot.player_id
                reclaim_slot.conn = conn
                reclaim_slot.is_bot = False
                reclaim_slot.disconnected_human = False
                reclaim_slot.client_platform = client_platform
                if client_id:
                    reclaim_slot.client_id = client_id
                reclaim_slot.name = reclaim_slot.original_name or name
                if self._former_host_id == player_id:
                    for s in self.slots:
                        s.is_host = False
                    for sp in self.spectators:
                        sp.is_host = False
                    reclaim_slot.is_host = True
                    self._former_host_id = None
                elif not self._has_any_host():
                    reclaim_slot.is_host = True
                is_host = reclaim_slot.is_host
                self._conn_to_player[conn] = player_id

                ep = self.engine._id_to_player.get(player_id)
                if ep:
                    ep.is_bot = False
                    ep.name = reclaim_slot.name
                    self.engine._add_log(f"{ep.seat}号【{ep.name}】重新连回对局，已接管原AI托管席位！")
            else:
                max_p = self.settings.player_count
                if len(self.slots) >= max_p:
                    await self._send_error(
                        conn, f"桌上坐满啦（{len(self.slots)}/{max_p}人），先去旁观席蹲下局？"
                    )
                    return None
                player_id = f"p_{uuid.uuid4().hex[:8]}"
                slot = LobbySlot(
                    player_id=player_id,
                    name=name,
                    is_bot=False,
                    is_host=is_host,
                    conn=conn,
                    client_platform=client_platform,
                    client_id=client_id,
                    original_name=name,
                )
                self.slots.append(slot)
                self._conn_to_player[conn] = player_id

        await self._send_json(
            conn,
            {
                "type": "welcome",
                "player_id": player_id,
                "is_host": is_host,
                "is_spectator": as_spectator,
                "reclaimed": reclaimed,
                "role": "spectator" if as_spectator else "player",
                "port": self.bound_port,
                "local_ips": self._get_cached_local_ips(),
                "app_version": APP_VERSION,
                "protocol_version": PROTOCOL_VERSION,
            },
        )
        await self._broadcast_state()
        return player_id

    async def _handle_disconnect(self, conn: ClientConn, player_id: str) -> None:
        self._conn_to_player.pop(conn, None)
        kind, member = self._find_member(player_id)
        if not member:
            return
        member.conn = None
        member.last_voice_ts = 0.0

        if kind == "spectator":
            was_host = member.is_host
            self.spectators = [sp for sp in self.spectators if sp.player_id != player_id]
            if was_host:
                self._promote_next_host()
            await self._broadcast_state()
            return

        assert isinstance(member, LobbySlot)
        if self.engine is None:
            was_host = member.is_host
            self.slots = [s for s in self.slots if s.player_id != player_id]
            if was_host:
                self._promote_next_host()
            await self._broadcast_state()
        else:
            # Convert disconnected human mid-game to AI bot so the match doesn't stall
            if not member.original_name:
                member.original_name = member.name
            was_host = member.is_host
            member.is_host = False
            member.is_bot = True
            member.disconnected_human = True
            if was_host:
                self._former_host_id = player_id
                self._promote_next_host()
                if not self._has_any_host():
                    member.is_host = True
            ep = self.engine._id_to_player.get(player_id)
            if ep:
                ep.is_bot = True
                if not ep.name.endswith("(托管)"):
                    ep.name = f"{ep.name}(托管)"
                self.engine._add_log(f"{ep.seat}号【{ep.name}】断开连接，已转为AI自动托管。")
            await self._broadcast_state()

    async def _handle_client_message(
        self, conn: ClientConn, player_id: str, data: Dict[str, Any]
    ) -> None:
        mtype = data.get("type")
        kind, member = self._find_member(player_id)
        if not member or kind is None:
            return

        if mtype == "ping":
            await self._send_json(conn, {"type": "pong"})
            return

        if mtype == "voice_stop":
            member.last_voice_ts = 0.0
            await self._broadcast_json({"type": "voice_state", "player_id": player_id, "speaking": False})
            return

        if mtype == "chat_message":
            text = str(data.get("text") or "").strip()[:140]
            if not text:
                return
            if kind == "spectator" and not self.settings.allow_spectator_chat:
                await self._send_error(conn, "房主已关闭旁观席打字聊天权限。")
                return
            now = time.monotonic()
            if now - member.last_chat_ts < 0.6:
                await self._send_error(conn, "消息发送太快啦，稍等半秒再发！")
                return
            member.last_chat_ts = now
            sender_display = (
                member.original_name or member.name
                if isinstance(member, LobbySlot)
                else member.name
            )
            seat_num: Optional[int] = None
            if kind == "player" and self.engine is not None:
                ep = self.engine._id_to_player.get(player_id)
                if ep:
                    seat_num = ep.seat
            entry = {
                "id": self._next_chat_id,
                "player_id": player_id,
                "sender_name": sender_display,
                "seat": seat_num,
                "is_spectator": kind == "spectator",
                "text": text,
                "ts": int(time.time() * 1000),
            }
            self._next_chat_id += 1
            self.chat_history.append(entry)
            if len(self.chat_history) > 80:
                self.chat_history = self.chat_history[-80:]
            await self._broadcast_json({"type": "chat_message", "message": entry})
            return

        if mtype == "send_emoji":
            if kind == "spectator":
                await self._send_error(conn, "旁观者暂不可发送表情。")
                return
            if self.engine is None:
                return
            assert isinstance(member, LobbySlot)
            emoji = str(data.get("emoji") or "").strip()
            if emoji not in ("like", "dislike", "laugh", "cry", "angry", "shock", "question"):
                return
            now = time.monotonic()
            if now - member.last_emoji_ts < 1.0:
                await self._send_error(conn, "表情发送冷却中，稍后再发~")
                return
            ep = self.engine._id_to_player.get(player_id)
            if not ep:
                return
            member.last_emoji_ts = now
            await self._broadcast_json(
                {
                    "type": "player_emoji",
                    "seat": ep.seat,
                    "player_id": player_id,
                    "emoji": emoji,
                }
            )
            return

        if mtype == "send_interaction":
            if kind == "spectator":
                await self._send_error(conn, "旁观者暂不可发动玩家互动。")
                return
            if self.engine is None:
                return
            assert isinstance(member, LobbySlot)
            ikind = str(data.get("kind") or "").strip()
            if ikind not in ("pat", "egg", "tomato", "dislike", "like", "shit"):
                return
            try:
                target_seat = int(data.get("target_seat") or 0)
            except (TypeError, ValueError):
                return
            ep = self.engine._id_to_player.get(player_id)
            if not ep or target_seat == ep.seat or target_seat not in self.engine._seat_to_player:
                return
            now = time.monotonic()
            if now - member.last_interact_ts < 1.0:
                await self._send_error(conn, "互动冷却中，请稍后再试~")
                return
            member.last_interact_ts = now
            await self._broadcast_json(
                {
                    "type": "player_interaction",
                    "from_seat": ep.seat,
                    "target_seat": target_seat,
                    "kind": ikind,
                }
            )
            return

        if mtype == "switch_role":
            if self.engine is not None:
                await self._send_error(conn, "对局已开始，无法切换席位。")
                return
            target_role = str(data.get("target_role", "")).strip().lower()
            if target_role == "spectator" and kind == "player":
                assert isinstance(member, LobbySlot)
                if member.is_host and member.client_platform != "pc":
                    await self._send_error(conn, "仅 PC 端房主可以切换为旁观者主持。")
                    return
                if len(self.spectators) >= max(self.settings.max_spectators, 1 if member.is_host else 0):
                    await self._send_error(conn, "旁观席位已满。")
                    return
                self.slots = [s for s in self.slots if s.player_id != player_id]
                self.spectators.append(
                    SpectatorSlot(
                        player_id=member.player_id,
                        name=member.name,
                        is_host=member.is_host,
                        conn=member.conn,
                        follow_seat=None,
                        last_voice_ts=member.last_voice_ts,
                        client_platform=member.client_platform,
                    )
                )
                await self._broadcast_state()
            elif target_role == "player" and kind == "spectator":
                max_p = self.settings.player_count
                if len(self.slots) >= max_p:
                    await self._send_error(conn, f"参赛席位已满（{len(self.slots)}/{max_p}人）。")
                    return
                if member.is_host and self.settings.require_player_ready:
                    self.settings.require_player_ready = False
                    for s in self.slots:
                        if not s.is_bot:
                            s.is_ready = False
                self.spectators = [sp for sp in self.spectators if sp.player_id != player_id]
                self.slots.append(
                    LobbySlot(
                        player_id=member.player_id,
                        name=member.name,
                        is_bot=False,
                        is_host=member.is_host,
                        conn=member.conn,
                        last_voice_ts=member.last_voice_ts,
                        client_platform=member.client_platform,
                        is_ready=False,
                    )
                )
                await self._broadcast_state()
            return

        if mtype == "set_spectate_target":
            if kind != "spectator":
                return
            assert isinstance(member, SpectatorSlot)
            raw_seat = data.get("seat")
            if raw_seat is None or raw_seat == "":
                member.follow_seat = None
            else:
                try:
                    seat_num = int(raw_seat)
                except (TypeError, ValueError):
                    return
                if 1 <= seat_num <= max(self.settings.player_count, len(self.slots)):
                    member.follow_seat = seat_num
            await self._broadcast_state()
            return

        if mtype == "update_settings":
            if not member.is_host:
                await self._send_error(conn, "只有房主可以修改房间规则。")
                return
            if self.engine is not None:
                await self._send_error(conn, "对局进行中无法修改规则。")
                return
            prev_ready_req = self.settings.require_player_ready
            next_settings = RoomSettings.from_dict(data.get("settings"))
            if next_settings.require_player_ready and kind != "spectator":
                await self._send_error(conn, "只有旁观者房主可以开启玩家自准备设置。")
                next_settings.require_player_ready = False
            self.settings = next_settings
            if self.settings.require_player_ready and not prev_ready_req:
                for s in self.slots:
                    s.is_ready = bool(s.is_bot)
            while len(self.slots) > self.settings.player_count:
                bot_idx = next(
                    (idx for idx in range(len(self.slots) - 1, -1, -1) if self.slots[idx].is_bot),
                    None,
                )
                if bot_idx is None:
                    break
                self.slots.pop(bot_idx)
            await self._maybe_auto_start_if_all_ready(notify_conn=conn)
            await self._broadcast_state()
            return

        if mtype == "toggle_ready":
            if kind != "player" or self.engine is not None:
                return
            if not self.settings.require_player_ready:
                await self._send_error(conn, "当前房间未开启玩家自准备功能。")
                return
            assert isinstance(member, LobbySlot)
            member.is_ready = bool(data["ready"]) if "ready" in data else (not member.is_ready)
            await self._maybe_auto_start_if_all_ready(notify_conn=conn)
            await self._broadcast_state()
            return

        if mtype == "add_bot":
            if not member.is_host:
                await self._send_error(conn, "只有房主可以添加人机。")
                return
            if self.engine is not None:
                await self._send_error(conn, "对局已开始。")
                return
            if len(self.slots) >= self.settings.player_count:
                await self._send_error(conn, f"参赛席位已满 {self.settings.player_count} 人。")
                return
            bot_id = f"bot_{uuid.uuid4().hex[:6]}"
            bot_name = self._next_bot_name()
            self.slots.append(LobbySlot(player_id=bot_id, name=bot_name, is_bot=True, is_host=False, is_ready=True))
            await self._maybe_auto_start_if_all_ready(notify_conn=conn)
            await self._broadcast_state()
            return

        if mtype == "remove_bot":
            if not member.is_host or self.engine is not None:
                return
            target_id = data.get("player_id")
            if target_id:
                self.slots = [
                    s for s in self.slots if not (s.player_id == target_id and s.is_bot)
                ]
            else:
                for idx in range(len(self.slots) - 1, -1, -1):
                    if self.slots[idx].is_bot:
                        self.slots.pop(idx)
                        break
            await self._broadcast_state()
            return

        if mtype == "fill_bots":
            if not member.is_host or self.engine is not None:
                return
            while len(self.slots) < self.settings.player_count:
                bot_id = f"bot_{uuid.uuid4().hex[:6]}"
                bot_name = self._next_bot_name()
                self.slots.append(LobbySlot(player_id=bot_id, name=bot_name, is_bot=True, is_host=False, is_ready=True))
            await self._maybe_auto_start_if_all_ready(notify_conn=conn)
            await self._broadcast_state()
            return

        if mtype == "kick_player":
            if not member.is_host or self.engine is not None:
                return
            target_id = str(data.get("player_id") or "")
            if not target_id or target_id == player_id:
                return
            t_kind, target = self._find_member(target_id)
            if not target:
                return
            target_conn = target.conn
            if target_conn:
                self._conn_to_player.pop(target_conn, None)
            if t_kind == "player":
                self.slots = [s for s in self.slots if s.player_id != target_id]
            else:
                self.spectators = [sp for sp in self.spectators if sp.player_id != target_id]
            if target_conn:
                await self._send_error(target_conn, "房主把你请下桌了，换个房间再玩吧。")
                await target_conn.close()
            await self._broadcast_state()
            return

        if mtype == "start_game":
            if not member.is_host:
                await self._send_error(conn, "这局得等房主发牌开打。")
                return
            if len(self.slots) != self.settings.player_count:
                await self._send_error(
                    conn,
                    f"还差几位牌友凑齐 {self.settings.player_count} 人（点“AI 填满空位”最快哦）！",
                )
                return
            await self._start_match_locked(notify_conn=conn)
            await self._broadcast_state()
            return

        if mtype == "restart_lobby":
            if not member.is_host:
                await self._send_error(conn, "要等房主招呼大家回大厅哦。")
                return
            self.engine = None
            self._prompt_id = None
            self.slots = [
                s for s in self.slots if (s.conn is not None) or (s.is_bot and s.player_id.startswith("bot_"))
            ]
            for s in self.slots:
                s.is_ready = bool(s.is_bot)
            self.spectators = [sp for sp in self.spectators if sp.conn is not None]
            for sp in self.spectators:
                sp.follow_seat = None
            await self._broadcast_state()
            return

        if mtype == "game_action":
            if kind == "spectator":
                await self._send_error(conn, "观棋不语真君子，旁观者不能替人出牌哦！")
                return
            if self.engine is None:
                await self._send_error(conn, "当前没有进行中的对局。")
                return
            action = data.get("action")
            if not isinstance(action, dict):
                await self._send_error(conn, "操作请求格式无效。")
                return
            try:
                self.engine.perform_action(player_id, action)
            except (GameError, TypeError, ValueError) as exc:
                await self._send_error(conn, str(exc))
                return
            self._sync_prompt_timer()
            await self._broadcast_state()
            return

    # ------------------------------------------------------------------
    # Voice chat binary relay (same port)
    # ------------------------------------------------------------------

    async def _handle_voice_frame(
        self, sender_conn: ClientConn, player_id: str, payload: bytes
    ) -> None:
        if len(payload) < 2 or len(payload) > 65536 or payload[0] != self.VOICE_FRAME_MAGIC:
            return
        kind, member = self._find_member(player_id)
        if not member or kind is None:
            return

        if kind == "spectator":
            if (
                self.engine is not None
                and self.engine.phase in ("peeking", "playing")
                and not self.engine.settings.allow_spectator_voice
            ):
                return
            spec_idx = self._spectator_index(player_id)
            if spec_idx < 0:
                return
            voice_slot = min(255, 100 + spec_idx)
        else:
            if self.engine is not None and self.engine.phase == "playing":
                ep = self.engine._id_to_player.get(player_id)
                if ep and ep.status != "alive" and not self.engine.settings.allow_dead_voice:
                    return
            voice_slot = self._slot_index(player_id)
            if voice_slot < 0:
                return

        now = time.monotonic()
        dq = self._voice_frame_times.get(sender_conn)
        if dq is None:
            dq = collections.deque()
            self._voice_frame_times[sender_conn] = dq
        cutoff = now - 1.0
        while dq and dq[0] < cutoff:
            dq.popleft()
        if len(dq) >= self.VOICE_MAX_FRAMES_PER_SEC:
            return
        dq.append(now)

        member.last_voice_ts = now
        frame = bytes([self.VOICE_FRAME_MAGIC, voice_slot]) + payload[1:]

        recipients = [
            recipient.conn
            for recipient in (*self.slots, *self.spectators)
            if recipient.conn and recipient.conn is not sender_conn and not recipient.conn.closed
        ]
        if recipients:
            async def _send_voice(c: ClientConn) -> None:
                try:
                    await asyncio.wait_for(c.send_bytes(frame), timeout=0.25)
                except Exception:
                    pass

            await asyncio.gather(*(_send_voice(c) for c in recipients), return_exceptions=True)

    # ------------------------------------------------------------------
    # Background AI & prompt timeout loop
    # ------------------------------------------------------------------

    async def _background_loop(self) -> None:
        while self._running:
            try:
                await asyncio.sleep(0.35)
                if self.engine is None or self.engine.phase == "game_over":
                    continue

                bot_act = find_pending_bot_action(self.engine)
                if bot_act is not None:
                    await asyncio.sleep(0.55)
                    if self.engine is None or self.engine.phase == "game_over":
                        continue
                    bot_act = find_pending_bot_action(self.engine)
                    if bot_act is not None:
                        bot_id, act = bot_act
                        try:
                            self.engine.perform_action(bot_id, act)
                            self._sync_prompt_timer()
                            await self._broadcast_state()
                            continue
                        except GameError as exc:
                            logger.warning("Bot action failed in background loop: %s", exc)

                if self.engine.active_prompt and self._prompt_started_at > 0:
                    if time.monotonic() - self._prompt_started_at > self.PROMPT_TIMEOUT_SEC:
                        self._auto_resolve_timed_out_prompt()
                        self._sync_prompt_timer()
                        await self._broadcast_state()

            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning("Background loop encountered unexpected error: %s", exc, exc_info=True)

    def _sync_prompt_timer(self) -> None:
        if not self.engine or not self.engine.active_prompt:
            self._prompt_id = None
            self._prompt_started_at = 0.0
            return
        pid = json.dumps(
            {
                "obj": id(self.engine.active_prompt),
                "type": self.engine.active_prompt.get("type"),
                "target": self.engine.active_prompt.get("target_seat"),
                "actor": self.engine.active_prompt.get("actor_seat"),
                "responder": self.engine.active_prompt.get("responder_seat"),
                "picker": self.engine.active_prompt.get("picker_seat"),
                "strikes": self.engine.active_prompt.get("strikes_played"),
                "round": self.engine.active_prompt.get("round"),
            },
            sort_keys=True,
        )
        if pid != self._prompt_id:
            self._prompt_id = pid
            self._prompt_started_at = time.monotonic()

    def _auto_resolve_timed_out_prompt(self) -> None:
        if not self.engine or not self.engine.active_prompt:
            return
        p = self.engine.active_prompt
        ptype = p["type"]
        try:
            if ptype == "dodge":
                t = self.engine._player_by_seat(p["target_seat"])
                self.engine.perform_action(t.player_id, {"type": "respond_dodge", "response_mode": "pass"})
            elif ptype == "aoe_respond":
                t = self.engine._player_by_seat(p["target_seat"])
                self.engine.perform_action(t.player_id, {"type": "respond_aoe", "response_mode": "pass"})
            elif ptype == "borrow_arrows":
                t = self.engine._player_by_seat(p["target_seat"])
                self.engine.perform_action(t.player_id, {"type": "respond_borrow_arrows", "use_card": False})
            elif ptype == "damage_react":
                t = self.engine._player_by_seat(p["target_seat"])
                self.engine.perform_action(t.player_id, {"type": "respond_damage_react", "response_mode": "pass"})
            elif ptype == "nullify_trick":
                t = self.engine._player_by_seat(p["target_seat"])
                self.engine.perform_action(t.player_id, {"type": "respond_nullify_trick", "use_nullify": False})
            elif ptype == "pick_target_card":
                a = self.engine._player_by_seat(p["actor_seat"])
                hand = p.get("target_hand") or []
                cid = hand[0]["id"] if hand else ""
                self.engine.perform_action(a.player_id, {"type": "respond_pick_target_card", "card_id": cid})
            elif ptype == "card_duel_turn":
                r = self.engine._player_by_seat(p["responder_seat"])
                self.engine.perform_action(r.player_id, {"type": "respond_card_duel", "use_strike": False})
            elif ptype == "harvest_pick":
                pk = self.engine._player_by_seat(p["picker_seat"])
                pool = p.get("pool") or []
                cid = pool[0]["id"] if pool else ""
                self.engine.perform_action(pk.player_id, {"type": "respond_harvest_pick", "card_id": cid})
            elif ptype == "self_save":
                t = self.engine._player_by_seat(p["target_seat"])
                self.engine.perform_action(t.player_id, {"type": "respond_self_save", "use_peach": False})
            elif ptype == "lord_reveal":
                a = self.engine._player_by_seat(p["actor_seat"])
                self.engine.perform_action(
                    a.player_id, {"type": "respond_lord_reveal", "target_seat": p["candidates"][0]}
                )
            elif ptype == "duel":
                existing = list(p["choices"].values())
                for seat in (p["challenger_seat"], p["target_seat"]):
                    if seat not in p["choices"]:
                        opts = [c for c in ("rock", "paper", "scissors") if c not in existing]
                        pick = opts[0] if opts else "rock"
                        existing.append(pick)
                        pl = self.engine._player_by_seat(seat)
                        self.engine.perform_action(pl.player_id, {"type": "respond_duel", "choice": pick})
        except Exception as exc:
            logger.warning(
                "Auto-resolve timed out prompt (%s) failed: %s", ptype, exc, exc_info=True
            )
            if self.engine and self.engine.active_prompt is p:
                self.engine.active_prompt = None
                try:
                    self.engine._check_win_conditions()
                except Exception:
                    pass
            self._prompt_id = None
            self._prompt_started_at = 0.0

    # ------------------------------------------------------------------
    # Helpers & broadcasting
    # ------------------------------------------------------------------

    async def _start_match_locked(self, notify_conn: Optional[ClientConn] = None) -> bool:
        if self.engine is not None or len(self.slots) != self.settings.player_count:
            return False
        specs = [
            {"player_id": s.player_id, "name": s.name, "is_bot": s.is_bot}
            for s in self.slots
        ]
        try:
            self.engine = GameEngine(specs, settings=self.settings)
        except GameError as exc:
            if notify_conn is not None:
                await self._send_error(notify_conn, str(exc))
            return False
        self.chat_history = []
        self._next_chat_id = 1
        self._sync_prompt_timer()
        return True

    async def _maybe_auto_start_if_all_ready(self, notify_conn: Optional[ClientConn] = None) -> None:
        if self.engine is not None or not self.settings.require_player_ready:
            return
        if len(self.slots) != self.settings.player_count:
            return
        if not self.slots or not all(s.is_bot or s.is_ready for s in self.slots):
            return
        started = await self._start_match_locked(notify_conn=notify_conn)
        if not started and self.settings.require_player_ready:
            for s in self.slots:
                if not s.is_bot:
                    s.is_ready = False

    def _has_any_host(self) -> bool:
        return any(s.is_host for s in self.slots) or any(sp.is_host for sp in self.spectators)

    def _promote_next_host(self) -> None:
        next_human = next((s for s in self.slots if not s.is_bot and not s.disconnected_human), None)
        if next_human:
            next_human.is_host = True
            if self.settings.require_player_ready:
                self.settings.require_player_ready = False
                for s in self.slots:
                    s.is_ready = bool(s.is_bot)
            return
        next_pc_spec = next((sp for sp in self.spectators if sp.client_platform == "pc"), None)
        if next_pc_spec:
            next_pc_spec.is_host = True
            return
        if self.spectators:
            self.spectators[0].is_host = True

    def _find_slot(self, player_id: str) -> Optional[LobbySlot]:
        for s in self.slots:
            if s.player_id == player_id:
                return s
        return None

    def _find_spectator(self, player_id: str) -> Optional[SpectatorSlot]:
        for sp in self.spectators:
            if sp.player_id == player_id:
                return sp
        return None

    def _find_member(
        self, player_id: str
    ) -> Tuple[Optional[str], Optional[Union[LobbySlot, SpectatorSlot]]]:
        slot = self._find_slot(player_id)
        if slot is not None:
            return "player", slot
        spec = self._find_spectator(player_id)
        if spec is not None:
            return "spectator", spec
        return None, None

    def _slot_index(self, player_id: str) -> int:
        for idx, s in enumerate(self.slots):
            if s.player_id == player_id:
                return idx
        return -1

    def _spectator_index(self, player_id: str) -> int:
        for idx, sp in enumerate(self.spectators):
            if sp.player_id == player_id:
                return idx
        return -1

    async def _send_json(self, conn: ClientConn, payload: Dict[str, Any]) -> None:
        if not conn.closed:
            await conn.send_str(json.dumps(payload, ensure_ascii=False))

    async def _send_error(self, conn: ClientConn, message: str) -> None:
        await self._send_json(conn, {"type": "error", "message": message})

    async def _broadcast_json(self, payload: Dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False)
        for member in (*self.slots, *self.spectators):
            if member.conn and not member.conn.closed:
                try:
                    await member.conn.send_str(raw)
                except Exception:
                    pass

    async def _broadcast_state(self) -> None:
        now = time.monotonic()
        lobby_players = [
            {
                "slot_index": idx,
                "player_id": s.player_id,
                "name": s.name,
                "is_bot": s.is_bot,
                "is_host": s.is_host,
                "is_ready": bool(s.is_bot or s.is_ready),
                "platform": s.client_platform,
                "connected": s.is_bot or (s.conn is not None and not s.conn.closed),
                "speaking": (now - s.last_voice_ts) < 0.45,
            }
            for idx, s in enumerate(self.slots)
        ]
        lobby_spectators = [
            {
                "spectator_index": idx,
                "player_id": sp.player_id,
                "name": sp.name,
                "is_host": sp.is_host,
                "platform": sp.client_platform,
                "follow_seat": sp.follow_seat,
                "connected": sp.conn is not None and not sp.conn.closed,
                "speaking": (now - sp.last_voice_ts) < 0.45,
            }
            for idx, sp in enumerate(self.spectators)
        ]
        lobby_base = {
            "players": lobby_players,
            "spectators": lobby_spectators,
            "max_spectators": self.settings.max_spectators,
            "settings": self.settings.to_dict(),
            "port": self.bound_port,
            "local_ips": get_local_ips(),
            "app_version": APP_VERSION,
            "protocol_version": PROTOCOL_VERSION,
            "in_game": self.engine is not None,
            "chat_history": list(self.chat_history),
        }

        for idx, s in enumerate(self.slots):
            if not s.conn or s.conn.closed:
                continue
            payload: Dict[str, Any] = {
                "type": "state",
                "you": {
                    "player_id": s.player_id,
                    "name": s.name,
                    "is_host": s.is_host,
                    "is_ready": bool(s.is_ready),
                    "is_spectator": False,
                    "slot_index": idx,
                    "spectator_index": -1,
                    "follow_seat": None,
                    "platform": s.client_platform,
                },
                "lobby": lobby_base,
                "game": self.engine.get_state_for(s.player_id) if self.engine else None,
            }
            try:
                await self._send_json(s.conn, payload)
            except Exception:
                pass

        for idx, sp in enumerate(self.spectators):
            if not sp.conn or sp.conn.closed:
                continue
            spec_payload: Dict[str, Any] = {
                "type": "state",
                "you": {
                    "player_id": sp.player_id,
                    "name": sp.name,
                    "is_host": sp.is_host,
                    "is_spectator": True,
                    "slot_index": -1,
                    "spectator_index": idx,
                    "follow_seat": sp.follow_seat,
                    "platform": sp.client_platform,
                },
                "lobby": lobby_base,
                "game": (
                    self.engine.get_state_for_spectator(
                        follow_seat=sp.follow_seat,
                        god_view=self.settings.spectator_god_view,
                    )
                    if self.engine
                    else None
                ),
            }
            try:
                await self._send_json(sp.conn, spec_payload)
            except Exception:
                pass

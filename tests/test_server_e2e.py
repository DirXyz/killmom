import asyncio
import json
import unittest
from pathlib import Path

import aiohttp

from server.protocol import (
    CLIENT_HELLO,
    FRAME_BINARY,
    FRAME_TEXT,
    SERVER_HELLO,
    probe_km_tcp,
    read_frame,
    write_frame,
)
from server.room_server import RoomServer
from version import APP_VERSION, PROTOCOL_VERSION


class TestRoomServerE2E(unittest.IsolatedAsyncioTestCase):
    async def test_single_port_lobby_game_and_voice_relay(self):
        async def _run_scenario():
            web_dir = Path(__file__).resolve().parent.parent / "web"
            srv = RoomServer(web_dir=web_dir, port=0, host="127.0.0.1")
            port = await srv.start()
            base_http = f"http://127.0.0.1:{port}"
            ws_url = f"ws://127.0.0.1:{port}/ws"

            try:
                timeout = aiohttp.ClientTimeout(total=5)
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    # 1. Static index + JS served on the same single port
                    async with session.get(f"{base_http}/") as resp:
                        self.assertEqual(resp.status, 200)
                        text = await resp.text()
                        self.assertIn("KillMom", text)

                    async with session.get(f"{base_http}/api/health") as resp:
                        self.assertEqual(resp.status, 200)
                        hdata = await resp.json()
                        self.assertEqual(hdata["game"], "KillMom")

                    async with session.get(f"{base_http}/static/app.js") as resp:
                        self.assertEqual(resp.status, 200)

                    # 2. Two human clients connect via WebSocket on the same port
                    async with session.ws_connect(ws_url) as ws1, session.ws_connect(ws_url) as ws2:
                        await ws1.send_str(
                            json.dumps(
                                {
                                    "type": "join",
                                    "name": "房主测试",
                                    "app_version": APP_VERSION,
                                    "protocol_version": PROTOCOL_VERSION,
                                    "platform": "pc",
                                }
                            )
                        )
                        w1_msg = json.loads(await asyncio.wait_for(ws1.receive_str(), timeout=5.0))
                        self.assertEqual(w1_msg["type"], "welcome")
                        self.assertTrue(w1_msg["is_host"])

                        await ws2.send_str(
                            json.dumps(
                                {
                                    "type": "join",
                                    "name": "朋友测试",
                                    "app_version": APP_VERSION,
                                    "protocol_version": PROTOCOL_VERSION,
                                    "platform": "android",
                                }
                            )
                        )
                        w2_msg = json.loads(await asyncio.wait_for(ws2.receive_str(), timeout=5.0))
                        self.assertEqual(w2_msg["type"], "welcome")
                        self.assertFalse(w2_msg["is_host"])

                        # 3. Binary voice frame sent by ws1 is relayed to ws2 on the same port
                        await ws1.send_bytes(b"\x01\x10\x20\x30\x40")
                        got_voice = False
                        for _ in range(10):
                            msg = await asyncio.wait_for(ws2.receive(), timeout=2.0)
                            if msg.type == aiohttp.WSMsgType.BINARY:
                                self.assertEqual(msg.data[:2], b"\x01\x00")
                                self.assertEqual(msg.data[2:], b"\x10\x20\x30\x40")
                                got_voice = True
                                break
                        self.assertTrue(got_voice)

                        # 4. Fill remaining 4 seats with bots and start game
                        await ws1.send_str(json.dumps({"type": "fill_bots"}))
                        await asyncio.sleep(0.1)
                        await ws1.send_str(json.dumps({"type": "start_game"}))

                        game_state = None
                        for _ in range(15):
                            raw = await asyncio.wait_for(ws1.receive(), timeout=3.0)
                            if raw.type == aiohttp.WSMsgType.TEXT:
                                parsed = json.loads(raw.data)
                                if parsed.get("type") == "state" and parsed.get("game"):
                                    game_state = parsed["game"]
                                    break
                        self.assertIsNotNone(game_state)
                        self.assertEqual(game_state["phase"], "peeking")
                        self.assertEqual(len(game_state["players"]), 6)
            finally:
                await asyncio.wait_for(srv.stop(), timeout=5.0)

        await asyncio.wait_for(_run_scenario(), timeout=15.0)

    async def test_raw_tcp_km_protocol_and_bot_numbering_reuse(self):
        async def _run_raw_tcp():
            web_dir = Path(__file__).resolve().parent.parent / "web"
            srv = RoomServer(web_dir=web_dir, port=0, host="127.0.0.1")
            port = await srv.start()
            w1 = None
            w2 = None
            try:
                # 1. Raw TCP probe works with zero HTTP headers
                probe = await probe_km_tcp("127.0.0.1", port, timeout=4.0)
                self.assertTrue(probe["ok"])
                self.assertEqual(probe["game"], "KillMom")
                self.assertEqual(probe["port"], port)

                # 2. Two raw binary KM2026 TCP clients connect on the same port
                r1, w1 = await asyncio.open_connection("127.0.0.1", port)
                w1.write(CLIENT_HELLO)
                await w1.drain()
                self.assertEqual(await r1.readexactly(len(SERVER_HELLO)), SERVER_HELLO)

                r2, w2 = await asyncio.open_connection("127.0.0.1", port)
                w2.write(CLIENT_HELLO)
                await w2.drain()
                self.assertEqual(await r2.readexactly(len(SERVER_HELLO)), SERVER_HELLO)

                await write_frame(
                    w1,
                    FRAME_TEXT,
                    json.dumps(
                        {
                            "type": "join",
                            "name": "TCP房主",
                            "app_version": APP_VERSION,
                            "protocol_version": PROTOCOL_VERSION,
                            "platform": "pc",
                        }
                    ).encode("utf-8"),
                )
                ft, pl = await asyncio.wait_for(read_frame(r1), timeout=4.0)
                self.assertEqual(ft, FRAME_TEXT)
                self.assertEqual(json.loads(pl.decode("utf-8"))["type"], "welcome")

                await write_frame(
                    w2,
                    FRAME_TEXT,
                    json.dumps(
                        {
                            "type": "join",
                            "name": "TCP朋友",
                            "app_version": APP_VERSION,
                            "protocol_version": PROTOCOL_VERSION,
                            "platform": "android",
                        }
                    ).encode("utf-8"),
                )
                ft2, pl2 = await asyncio.wait_for(read_frame(r2), timeout=4.0)
                self.assertEqual(ft2, FRAME_TEXT)
                self.assertEqual(json.loads(pl2.decode("utf-8"))["type"], "welcome")

                # 3. Zodiac bot naming reuse: add 3 bots -> 小鼠, 小牛, 小虎; remove 小牛; add bot -> 小牛
                for _ in range(3):
                    await write_frame(w1, FRAME_TEXT, json.dumps({"type": "add_bot"}).encode("utf-8"))
                    await asyncio.sleep(0.03)

                latest_lobby = None
                for _ in range(10):
                    ft, pl = await asyncio.wait_for(read_frame(r1), timeout=3.0)
                    if ft == FRAME_TEXT:
                        msg = json.loads(pl.decode("utf-8"))
                        if msg.get("type") == "state":
                            latest_lobby = msg["lobby"]
                            if len(latest_lobby["players"]) == 5:
                                break
                self.assertIsNotNone(latest_lobby)
                bot_names = [p["name"] for p in latest_lobby["players"] if p["is_bot"]]
                self.assertEqual(bot_names, ["小鼠", "小牛", "小虎"])

                bot2 = next(p for p in latest_lobby["players"] if p["name"] == "小牛")
                await write_frame(
                    w1,
                    FRAME_TEXT,
                    json.dumps({"type": "remove_bot", "player_id": bot2["player_id"]}).encode("utf-8"),
                )
                await asyncio.sleep(0.05)
                await write_frame(w1, FRAME_TEXT, json.dumps({"type": "add_bot"}).encode("utf-8"))

                for _ in range(10):
                    ft, pl = await asyncio.wait_for(read_frame(r1), timeout=3.0)
                    if ft == FRAME_TEXT:
                        msg = json.loads(pl.decode("utf-8"))
                        if msg.get("type") == "state":
                            names = [p["name"] for p in msg["lobby"]["players"] if p["is_bot"]]
                            if len(names) == 3 and "小牛" in names:
                                latest_lobby = msg["lobby"]
                                break
                self.assertIn("小牛", [p["name"] for p in latest_lobby["players"] if p["is_bot"]])

                # Verify >12 bots prefix expansion -> 小小鼠
                srv.settings.player_count = 15
                while len(srv.slots) < 15:
                    srv.slots.append(
                        type(srv.slots[0])(
                            player_id=f"extra_{len(srv.slots)}",
                            name=srv._next_bot_name(),
                            is_bot=True,
                        )
                    )
                self.assertIn("小小鼠", [s.name for s in srv.slots])

                # 4. Binary voice relay works over raw TCP
                await write_frame(w1, FRAME_BINARY, b"\x01\xaa\xbb\xcc")
                got_voice = False
                for _ in range(10):
                    ft, pl = await asyncio.wait_for(read_frame(r2), timeout=3.0)
                    if ft == FRAME_BINARY:
                        self.assertEqual(pl[:2], b"\x01\x00")
                        self.assertEqual(pl[2:], b"\xaa\xbb\xcc")
                        got_voice = True
                        break
                self.assertTrue(got_voice)
            finally:
                for w in (w1, w2):
                    if w:
                        w.close()
                await asyncio.wait_for(srv.stop(), timeout=5.0)

        await asyncio.wait_for(_run_raw_tcp(), timeout=15.0)

    async def test_version_mismatch_rejection_and_pc_spectator_host_flow(self):
        async def _run():
            web_dir = Path(__file__).resolve().parent.parent / "web"
            srv = RoomServer(web_dir=web_dir, port=0, host="127.0.0.1")
            port = await srv.start()
            ws_url = f"ws://127.0.0.1:{port}/ws"

            try:
                timeout = aiohttp.ClientTimeout(total=8)
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    # 1. Version mismatch handshake rejection
                    async with session.ws_connect(ws_url) as bad_ws:
                        await bad_ws.send_str(
                            json.dumps(
                                {
                                    "type": "join",
                                    "name": "旧版本玩家",
                                    "app_version": "0.0.1",
                                    "protocol_version": PROTOCOL_VERSION,
                                    "platform": "android",
                                }
                            )
                        )
                        reject = json.loads(await asyncio.wait_for(bad_ws.receive_str(), timeout=4.0))
                        self.assertEqual(reject["type"], "version_mismatch")
                        self.assertEqual(reject["code"], "VERSION_MISMATCH")
                        self.assertEqual(reject["host_version"], APP_VERSION)
                        self.assertEqual(reject["client_version"], "0.0.1")

                    # 2. PC Spectator Host creates room without occupying 6 player slots
                    async with session.ws_connect(ws_url) as host_ws, session.ws_connect(ws_url) as mob_ws:
                        await host_ws.send_str(
                            json.dumps(
                                {
                                    "type": "join",
                                    "name": "PC旁观房主",
                                    "app_version": APP_VERSION,
                                    "protocol_version": PROTOCOL_VERSION,
                                    "platform": "pc",
                                    "spectator_host": True,
                                    "as_spectator": True,
                                }
                            )
                        )
                        hw = json.loads(await asyncio.wait_for(host_ws.receive_str(), timeout=4.0))
                        self.assertEqual(hw["type"], "welcome")
                        self.assertTrue(hw["is_host"])
                        self.assertTrue(hw["is_spectator"])

                        # Android player joins battle seat #1
                        await mob_ws.send_str(
                            json.dumps(
                                {
                                    "type": "join",
                                    "name": "手机主力",
                                    "app_version": APP_VERSION,
                                    "protocol_version": PROTOCOL_VERSION,
                                    "platform": "android",
                                    "as_spectator": False,
                                }
                            )
                        )
                        mw = json.loads(await asyncio.wait_for(mob_ws.receive_str(), timeout=4.0))
                        self.assertEqual(mw["type"], "welcome")
                        self.assertFalse(mw["is_host"])
                        self.assertFalse(mw["is_spectator"])

                        # Wait for state sync & verify PC host is in spectators, mobile is player 1/6
                        await host_ws.send_str(json.dumps({"type": "fill_bots"}))
                        await asyncio.sleep(0.1)
                        await host_ws.send_str(json.dumps({"type": "start_game"}))

                        host_game = None
                        for _ in range(20):
                            msg = await asyncio.wait_for(host_ws.receive(), timeout=3.0)
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                parsed = json.loads(msg.data)
                                if parsed.get("type") == "state" and parsed.get("game"):
                                    host_game = parsed["game"]
                                    break
                        self.assertIsNotNone(host_game)
                        self.assertTrue(host_game["is_spectator"])
                        self.assertTrue(host_game["god_view"])
                        self.assertEqual(len(host_game["players"]), 6)

                        # 3. Spectator sending game_action must be rejected server-side
                        await host_ws.send_str(
                            json.dumps({"type": "game_action", "action": {"type": "end_turn"}})
                        )
                        err_msg = None
                        for _ in range(10):
                            msg = await asyncio.wait_for(host_ws.receive(), timeout=3.0)
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                parsed = json.loads(msg.data)
                                if parsed.get("type") == "error":
                                    err_msg = parsed["message"]
                                    break
                        self.assertIsNotNone(err_msg)
                        self.assertIn("旁观者", err_msg)

                        # 4. Spectator follow seat switching updates state.game.follow_seat & exposes hand in god_view
                        await host_ws.send_str(json.dumps({"type": "set_spectate_target", "seat": 2}))
                        follow_game = None
                        for _ in range(10):
                            msg = await asyncio.wait_for(host_ws.receive(), timeout=3.0)
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                parsed = json.loads(msg.data)
                                if parsed.get("type") == "state" and parsed.get("game", {}).get("follow_seat") == 2:
                                    follow_game = parsed["game"]
                                    break
                        self.assertIsNotNone(follow_game)
                        seat2 = next(p for p in follow_game["players"] if p["seat"] == 2)
                        self.assertEqual(len(seat2["hand"]), seat2["hand_count"])
            finally:
                await asyncio.wait_for(srv.stop(), timeout=5.0)

        await asyncio.wait_for(_run(), timeout=15.0)

    async def test_custom_player_count_and_role_pool_e2e(self):
        async def _run():
            web_dir = Path(__file__).resolve().parent.parent / "web"
            srv = RoomServer(web_dir=web_dir, port=0, host="127.0.0.1")
            port = await srv.start()
            ws_url = f"ws://127.0.0.1:{port}/ws"
            try:
                timeout = aiohttp.ClientTimeout(total=5)
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    async with session.ws_connect(ws_url) as ws1:
                        await ws1.send_str(
                            json.dumps(
                                {
                                    "type": "join",
                                    "name": "四人房主",
                                    "app_version": APP_VERSION,
                                    "protocol_version": PROTOCOL_VERSION,
                                    "platform": "pc",
                                }
                            )
                        )
                        w1 = json.loads(await asyncio.wait_for(ws1.receive_str(), timeout=4.0))
                        self.assertEqual(w1["type"], "welcome")

                        await ws1.send_str(
                            json.dumps(
                                {
                                    "type": "update_settings",
                                    "settings": {
                                        "player_count": 4,
                                        "role_pool_mode": "random",
                                    },
                                }
                            )
                        )
                        await asyncio.sleep(0.05)
                        await ws1.send_str(json.dumps({"type": "fill_bots"}))
                        await asyncio.sleep(0.1)
                        await ws1.send_str(json.dumps({"type": "start_game"}))

                        game_state = None
                        for _ in range(20):
                            msg = await asyncio.wait_for(ws1.receive(), timeout=3.0)
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                parsed = json.loads(msg.data)
                                if parsed.get("type") == "state" and parsed.get("game"):
                                    game_state = parsed["game"]
                                    break
                        self.assertIsNotNone(game_state)
                        self.assertEqual(len(game_state["players"]), 4)
            finally:
                await asyncio.wait_for(srv.stop(), timeout=5.0)

        await asyncio.wait_for(_run(), timeout=15.0)

    async def test_reconnect_reclaim_ai_takeover_and_social_chat_emoji_interact(self):
        async def _run():
            web_dir = Path(__file__).resolve().parent.parent / "web"
            srv = RoomServer(web_dir=web_dir, port=0, host="127.0.0.1")
            port = await srv.start()
            ws_url = f"ws://127.0.0.1:{port}/ws"
            try:
                timeout = aiohttp.ClientTimeout(total=5)
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    ws1 = await session.ws_connect(ws_url)
                    await ws1.send_str(
                        json.dumps(
                            {
                                "type": "join",
                                "name": "掉线重连侠",
                                "client_id": "cid_reclaim_001",
                                "app_version": APP_VERSION,
                                "protocol_version": PROTOCOL_VERSION,
                                "platform": "pc",
                            }
                        )
                    )
                    w1 = json.loads(await asyncio.wait_for(ws1.receive_str(), timeout=4.0))
                    self.assertEqual(w1["type"], "welcome")
                    orig_pid = w1["player_id"]

                    ws_spec = await session.ws_connect(ws_url)
                    await ws_spec.send_str(
                        json.dumps(
                            {
                                "type": "join",
                                "name": "围观打字员",
                                "app_version": APP_VERSION,
                                "protocol_version": PROTOCOL_VERSION,
                                "platform": "pc",
                                "as_spectator": True,
                            }
                        )
                    )
                    w_spec = json.loads(await asyncio.wait_for(ws_spec.receive_str(), timeout=4.0))
                    self.assertTrue(w_spec["is_spectator"])

                    await ws1.send_str(json.dumps({"type": "fill_bots"}))
                    await asyncio.sleep(0.08)
                    await ws1.send_str(json.dumps({"type": "start_game"}))
                    await asyncio.sleep(0.12)

                    # Drain initial messages and confirm game started
                    self.assertIsNotNone(srv.engine)
                    my_seat = srv.engine._player_by_id(orig_pid).seat
                    other_seat = 2 if my_seat != 2 else 1

                    # Chat allowed for both player & spectator (default True)
                    await ws1.send_str(json.dumps({"type": "chat_message", "text": "大家好"}))
                    await ws_spec.send_str(json.dumps({"type": "chat_message", "text": "旁观加油"}))
                    # Emoji & interaction work for player, rejected for spectator
                    await ws1.send_str(json.dumps({"type": "send_emoji", "emoji": "laugh"}))
                    await ws1.send_str(json.dumps({"type": "send_interaction", "target_seat": other_seat, "kind": "pat"}))
                    await ws_spec.send_str(json.dumps({"type": "send_emoji", "emoji": "like"}))

                    seen_types = set()
                    chat_texts = []
                    deadline = asyncio.get_running_loop().time() + 3.0
                    while asyncio.get_running_loop().time() < deadline and (
                        "player_emoji" not in seen_types
                        or "player_interaction" not in seen_types
                        or len(chat_texts) < 2
                    ):
                        msg = await asyncio.wait_for(ws_spec.receive(), timeout=2.5)
                        if msg.type == aiohttp.WSMsgType.TEXT:
                            d = json.loads(msg.data)
                            seen_types.add(d.get("type"))
                            if d.get("type") == "chat_message":
                                chat_texts.append(d["message"]["text"])
                    self.assertIn("大家好", chat_texts)
                    self.assertIn("旁观加油", chat_texts)
                    self.assertIn("player_emoji", seen_types)
                    self.assertIn("player_interaction", seen_types)

                    # Simulate mid-game disconnect -> AI takeover
                    await ws1.close()
                    await asyncio.sleep(0.12)
                    ep = srv.engine._player_by_id(orig_pid)
                    self.assertTrue(ep.is_bot)
                    self.assertIn("(托管)", ep.name)

                    # Reconnect with same client_id -> reclaims exact seat & clears AI takeover!
                    async with session.ws_connect(ws_url) as ws1_back:
                        await ws1_back.send_str(
                            json.dumps(
                                {
                                    "type": "join",
                                    "name": "改名也认出",
                                    "client_id": "cid_reclaim_001",
                                    "app_version": APP_VERSION,
                                    "protocol_version": PROTOCOL_VERSION,
                                    "platform": "pc",
                                }
                            )
                        )
                        w_back = json.loads(await asyncio.wait_for(ws1_back.receive_str(), timeout=4.0))
                        self.assertEqual(w_back["type"], "welcome")
                        self.assertTrue(w_back.get("reclaimed"))
                        self.assertEqual(w_back["player_id"], orig_pid)
                        self.assertFalse(ep.is_bot)
                        self.assertEqual(ep.name, "掉线重连侠")

                        # Test voice_stop clears last_voice_ts & broadcasts speaking=False
                        srv._find_member(orig_pid)[1].last_voice_ts = 999999999.0
                        await ws1_back.send_str(json.dumps({"type": "voice_stop"}))
                        v_msg = None
                        deadline_v = asyncio.get_running_loop().time() + 2.0
                        while asyncio.get_running_loop().time() < deadline_v:
                            m = await asyncio.wait_for(ws_spec.receive(), timeout=2.0)
                            if m.type == aiohttp.WSMsgType.TEXT:
                                d = json.loads(m.data)
                                if d.get("type") == "voice_state":
                                    v_msg = d
                                    break
                        self.assertIsNotNone(v_msg)
                        self.assertFalse(v_msg["speaking"])
                        self.assertEqual(srv._find_member(orig_pid)[1].last_voice_ts, 0.0)

                        # Test start_game resets chat history
                        srv.engine = None
                        self.assertGreaterEqual(len(srv.chat_history), 2)
                        await ws1_back.send_str(json.dumps({"type": "start_game"}))
                        await asyncio.sleep(0.12)
                        self.assertEqual(srv.chat_history, [])

                    await ws_spec.close()
            finally:
                await asyncio.wait_for(srv.stop(), timeout=5.0)

        await asyncio.wait_for(_run(), timeout=15.0)

    async def test_spectator_host_require_player_ready_auto_start(self):
        async def _run():
            web_dir = Path(__file__).resolve().parent.parent / "web"
            srv = RoomServer(web_dir=web_dir, port=0, host="127.0.0.1")
            port = await srv.start()
            ws_url = f"ws://127.0.0.1:{port}/ws"
            try:
                timeout = aiohttp.ClientTimeout(total=5)
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    async with session.ws_connect(ws_url) as host_ws, session.ws_connect(ws_url) as p_ws:
                        await host_ws.send_str(json.dumps({
                            "type": "join",
                            "name": "旁观房主",
                            "app_version": APP_VERSION,
                            "protocol_version": PROTOCOL_VERSION,
                            "platform": "pc",
                        }))
                        w_host = json.loads(await asyncio.wait_for(host_ws.receive_str(), timeout=4.0))
                        self.assertEqual(w_host["type"], "welcome")

                        # Player-host cannot turn on require_player_ready
                        await host_ws.send_str(json.dumps({
                            "type": "update_settings",
                            "settings": {"require_player_ready": True},
                        }))
                        await asyncio.sleep(0.08)
                        self.assertFalse(srv.settings.require_player_ready)

                        # Switch host to spectator -> now enabling require_player_ready succeeds!
                        await host_ws.send_str(json.dumps({"type": "switch_role", "target_role": "spectator"}))
                        await asyncio.sleep(0.06)
                        await host_ws.send_str(json.dumps({
                            "type": "update_settings",
                            "settings": {"player_count": 4, "require_player_ready": True},
                        }))
                        await asyncio.sleep(0.08)
                        self.assertEqual(srv.settings.player_count, 4)
                        self.assertTrue(srv.settings.require_player_ready)

                        # Join 1 human player & fill remaining 3 slots with bots (bots auto-ready; human not yet)
                        await p_ws.send_str(json.dumps({
                            "type": "join",
                            "name": "参赛玩家",
                            "app_version": APP_VERSION,
                            "protocol_version": PROTOCOL_VERSION,
                            "platform": "pc",
                        }))
                        w_p = json.loads(await asyncio.wait_for(p_ws.receive_str(), timeout=4.0))
                        self.assertEqual(w_p["type"], "welcome")
                        await host_ws.send_str(json.dumps({"type": "fill_bots"}))
                        await asyncio.sleep(0.1)
                        self.assertEqual(len(srv.slots), 4)
                        self.assertIsNone(srv.engine)  # Waiting for human player to click Ready!
                        self.assertFalse(srv.slots[0].is_ready)
                        self.assertTrue(all(s.is_ready for s in srv.slots[1:]))

                        # Human player toggles ready -> game auto-starts!
                        await p_ws.send_str(json.dumps({"type": "toggle_ready"}))
                        game_state = None
                        for _ in range(25):
                            msg = await asyncio.wait_for(p_ws.receive(), timeout=3.0)
                            if msg.type == aiohttp.WSMsgType.TEXT:
                                parsed = json.loads(msg.data)
                                if parsed.get("type") == "state" and parsed.get("game"):
                                    game_state = parsed["game"]
                                    break
                        self.assertIsNotNone(game_state)
                        self.assertIsNotNone(srv.engine)
                        self.assertEqual(len(game_state["players"]), 4)

                        # Switching spectator host back to player (after freeing a slot) resets require_player_ready -> False
                        await host_ws.send_str(json.dumps({"type": "restart_lobby"}))
                        await asyncio.sleep(0.08)
                        await host_ws.send_str(json.dumps({"type": "remove_bot"}))
                        await asyncio.sleep(0.06)
                        await host_ws.send_str(json.dumps({"type": "switch_role", "target_role": "player"}))
                        await asyncio.sleep(0.08)
                        self.assertFalse(srv.settings.require_player_ready)
            finally:
                await asyncio.wait_for(srv.stop(), timeout=5.0)

        await asyncio.wait_for(_run(), timeout=15.0)


if __name__ == "__main__":
    unittest.main()

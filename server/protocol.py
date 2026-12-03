"""Minecraft-style raw binary TCP framing protocol for KillMom (bypasses Sakura FRP HTTP 501)."""

from __future__ import annotations

import asyncio
import json
import struct
from typing import Any, Dict, Tuple

MAGIC_PREFIX = b"KM2026"
CLIENT_HELLO = b"KM2026\x01\x00"
SERVER_HELLO = b"KM2026\x01\x01"

FRAME_TEXT = 0x01
FRAME_BINARY = 0x02
FRAME_PING = 0x03
FRAME_PONG = 0x04
FRAME_PROBE_REQ = 0x05
FRAME_PROBE_RESP = 0x06

MAX_FRAME_SIZE = 512 * 1024
_HEADER_STRUCT = struct.Struct("!BI")


async def write_frame(
    writer: asyncio.StreamWriter, frame_type: int, payload: bytes
) -> None:
    if len(payload) > MAX_FRAME_SIZE:
        raise ValueError("Frame payload exceeds maximum allowed size.")
    writer.write(_HEADER_STRUCT.pack(frame_type, len(payload)) + payload)
    await writer.drain()


async def read_frame(reader: asyncio.StreamReader) -> Tuple[int, bytes]:
    header = await reader.readexactly(_HEADER_STRUCT.size)
    frame_type, length = _HEADER_STRUCT.unpack(header)
    if length > MAX_FRAME_SIZE:
        raise ValueError(f"Frame too large: {length}")
    payload = await reader.readexactly(length) if length > 0 else b""
    return frame_type, payload


async def probe_km_tcp(host: str, port: int, timeout: float = 4.0) -> Dict[str, Any]:
    reader, writer = await asyncio.wait_for(
        asyncio.open_connection(host, port), timeout=timeout
    )
    try:
        writer.write(CLIENT_HELLO)
        await writer.drain()
        hello = await asyncio.wait_for(reader.readexactly(len(SERVER_HELLO)), timeout=timeout)
        if hello != SERVER_HELLO:
            raise ValueError(f"目标端口返回的不是 KillMom 房间协议（收到 {hello!r}）。")
        await write_frame(writer, FRAME_PROBE_REQ, b"")
        ftype, payload = await asyncio.wait_for(read_frame(reader), timeout=timeout)
        if ftype != FRAME_PROBE_RESP:
            raise ValueError(f"未知的探测响应帧类型：{ftype}")
        return json.loads(payload.decode("utf-8"))
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass

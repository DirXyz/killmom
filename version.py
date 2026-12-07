"""Application version, network protocol version, and strict SemVer validation helpers."""

from __future__ import annotations

import re
from typing import Any, Tuple

APP_VERSION = "1.5.3"
PROTOCOL_VERSION = 2
GITHUB_REPO = "DirXyz/killmom"
GITHUB_RELEASES_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
GITHUB_RELEASES_PAGE = f"https://github.com/{GITHUB_REPO}/releases"

_SEMVER_RE = re.compile(r"^[vV]?(\d+)\.(\d+)\.(\d+)(?:[-+].*)?$")


def parse_semver(version_str: str) -> Tuple[int, int, int]:
    """Parse a SemVer string (with optional leading 'v' and suffix) into (major, minor, patch)."""
    raw = str(version_str or "").strip()
    match = _SEMVER_RE.match(raw)
    if not match:
        raise ValueError(f"无效的语义化版本号格式：{version_str!r}")
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def normalize_semver(version_str: str) -> str:
    """Return canonical 'major.minor.patch' representation."""
    major, minor, patch = parse_semver(version_str)
    return f"{major}.{minor}.{patch}"


def compare_semver(v1: str, v2: str) -> int:
    """Compare two SemVer strings; returns -1 if v1 < v2, 0 if equal, 1 if v1 > v2."""
    t1 = parse_semver(v1)
    t2 = parse_semver(v2)
    if t1 < t2:
        return -1
    if t1 > t2:
        return 1
    return 0


def check_version_match(
    host_version: str,
    host_protocol: int,
    client_version: Any,
    client_protocol: Any,
) -> Tuple[bool, str]:
    """Strictly verify that client app_version and protocol_version match the host."""
    raw_cv = str(client_version or "").strip()
    if not raw_cv:
        return (
            False,
            f"版本对不上号！房主是 v{host_version}，你这边没报出版本号，快去更一下再上桌！",
        )

    try:
        norm_host = normalize_semver(host_version)
        norm_client = normalize_semver(raw_cv)
    except ValueError:
        return (
            False,
            f"版本对不上号！房主是 v{host_version}，你的版本号有点怪（{raw_cv}），快去更一下吧！",
        )

    try:
        parsed_proto = int(client_protocol)
    except (TypeError, ValueError):
        return (
            False,
            f"版本对不上号！房主是 v{norm_host}，你还是 v{norm_client}（老协议），去更新就能一起玩！",
        )

    if norm_client != norm_host or parsed_proto != int(host_protocol):
        return (
            False,
            f"版本对不上号！房主是 v{norm_host}，你还是 v{norm_client}，快去更一下再上桌！",
        )

    return True, "ok"

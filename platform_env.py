"""Cross-platform path isolation, user sandbox data directories, and persistent config."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict

DEFAULT_CONFIG: Dict[str, Any] = {
    "github_mirror_prefix": "",
    "nickname": "",
    "graphics_quality": "high",
    "fps_limit": 0,
    "shake_intensity": 100,
    "master_volume": 100,
    "bgm_volume": 45,
    "sfx_volume": 85,
    "voice_volume": 100,
    "muted": False,
    "bgm_enabled": True,
    "sfx_enabled": True,
    "voice_enabled": True,
    "voice_subtitles": True,
    "pc_sensitivity": 100,
    "key_ptt": "v",
    "key_confirm": "Enter",
    "key_cancel": "Escape",
    "key_end_turn": " ",
    "joystick_mode": "auto",
    "joystick_size": 100,
    "joystick_opacity": 85,
    "haptic_enabled": True,
}


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def resolve_base_dir() -> Path:
    if is_frozen() and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent


def resolve_exe_dir() -> Path:
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def get_user_data_dir() -> Path:
    """Return platform-appropriate writable user data directory with portable fallback."""
    candidates = []
    if sys.platform.startswith("win"):
        local_app_data = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        if local_app_data:
            candidates.append(Path(local_app_data) / "KillMom")
    elif sys.platform == "darwin":
        candidates.append(Path.home() / "Library" / "Application Support" / "KillMom")
    else:
        xdg_data = os.environ.get("XDG_DATA_HOME")
        if xdg_data:
            candidates.append(Path(xdg_data) / "KillMom")
        candidates.append(Path.home() / ".local" / "share" / "KillMom")

    candidates.append(resolve_exe_dir() / "userdata")

    for cand in candidates:
        try:
            cand.mkdir(parents=True, exist_ok=True)
            probe = cand / ".write_test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            return cand
        except OSError:
            continue

    fallback = resolve_exe_dir()
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


def get_logs_dir() -> Path:
    logs_dir = get_user_data_dir() / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    return logs_dir


def get_updates_dir() -> Path:
    updates_dir = get_user_data_dir() / "updates"
    updates_dir.mkdir(parents=True, exist_ok=True)
    return updates_dir


def get_config_path() -> Path:
    return get_user_data_dir() / "config.json"


def _sanitize_config(cfg: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(DEFAULT_CONFIG)
    for key, val in cfg.items():
        if key in DEFAULT_CONFIG:
            out[key] = val
    out["github_mirror_prefix"] = str(out.get("github_mirror_prefix") or "").strip()
    if out["github_mirror_prefix"] and not out["github_mirror_prefix"].startswith(("https://", "http://")):
        out["github_mirror_prefix"] = ""
    out["nickname"] = str(out.get("nickname") or "").strip()[:16]
    if out.get("graphics_quality") not in ("low", "medium", "high"):
        out["graphics_quality"] = "high"
    try:
        fps = int(out.get("fps_limit", 0))
        out["fps_limit"] = fps if fps in (0, 30, 60, 120) else 0
    except (TypeError, ValueError):
        out["fps_limit"] = 0
    for pct_key, default_v, lo, hi in (
        ("shake_intensity", 100, 0, 100),
        ("master_volume", 100, 0, 100),
        ("bgm_volume", 45, 0, 100),
        ("sfx_volume", 85, 0, 100),
        ("voice_volume", 100, 0, 100),
        ("pc_sensitivity", 100, 50, 200),
        ("joystick_size", 100, 70, 140),
        ("joystick_opacity", 85, 30, 100),
    ):
        try:
            out[pct_key] = max(lo, min(hi, int(out.get(pct_key, default_v))))
        except (TypeError, ValueError):
            out[pct_key] = default_v
    for bool_key in ("muted", "bgm_enabled", "sfx_enabled", "voice_enabled", "voice_subtitles", "haptic_enabled"):
        out[bool_key] = bool(out.get(bool_key, DEFAULT_CONFIG[bool_key]))
    if out.get("joystick_mode") not in ("auto", "fixed", "floating", "off"):
        out["joystick_mode"] = "auto"
    for kkey in ("key_ptt", "key_confirm", "key_cancel", "key_end_turn"):
        raw = str(out.get(kkey) or DEFAULT_CONFIG[kkey])
        out[kkey] = raw[:12] if raw else DEFAULT_CONFIG[kkey]
    return out


def load_user_config() -> Dict[str, Any]:
    path = get_config_path()
    raw_cfg: Dict[str, Any] = {}
    if path.exists():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                raw_cfg = raw
        except Exception:
            pass
    return _sanitize_config(raw_cfg)


def save_user_config(updates: Dict[str, Any]) -> Dict[str, Any]:
    cfg = load_user_config()
    if isinstance(updates, dict):
        cfg.update(updates)
    cfg = _sanitize_config(cfg)
    path = get_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return cfg

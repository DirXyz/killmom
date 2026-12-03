"""Cross-platform path isolation, user sandbox data directories, and persistent config."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict

DEFAULT_CONFIG: Dict[str, Any] = {
    "github_mirror_prefix": "",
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


def load_user_config() -> Dict[str, Any]:
    path = get_config_path()
    cfg = dict(DEFAULT_CONFIG)
    if path.exists():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for key, val in raw.items():
                    cfg[key] = val
        except Exception:
            pass
    cfg["github_mirror_prefix"] = str(cfg.get("github_mirror_prefix") or "").strip()
    return cfg


def save_user_config(updates: Dict[str, Any]) -> Dict[str, Any]:
    cfg = load_user_config()
    cfg.update(updates)
    cfg["github_mirror_prefix"] = str(cfg.get("github_mirror_prefix") or "").strip()
    path = get_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return cfg

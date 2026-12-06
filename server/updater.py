"""GitHub Releases auto-updater and Windows external self-updater script generator."""

from __future__ import annotations

import asyncio
import ipaddress
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import urlparse

import aiohttp

from platform_env import get_updates_dir, is_frozen, resolve_exe_dir
from version import (
    APP_VERSION,
    GITHUB_RELEASES_API,
    GITHUB_RELEASES_PAGE,
    PROTOCOL_VERSION,
    compare_semver,
    normalize_semver,
)


def apply_mirror_prefix(url: str, mirror_prefix: str = "") -> str:
    """Prepend an optional acceleration mirror prefix to a GitHub URL."""
    clean_url = str(url or "").strip()
    clean_mirror = str(mirror_prefix or "").strip()
    if not clean_mirror:
        return clean_url
    if not clean_mirror.endswith("/"):
        clean_mirror = f"{clean_mirror}/"
    return f"{clean_mirror}{clean_url}"


def select_pc_asset(assets: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Select the best matching Windows/PC asset (.exe preferred over .zip)."""
    if not isinstance(assets, list):
        return None
    normalized: List[Dict[str, Any]] = []
    for raw in assets:
        if not isinstance(raw, dict):
            continue
        name = str(raw.get("name") or "")
        url = str(raw.get("browser_download_url") or "")
        if not name or not url:
            continue
        normalized.append(
            {
                "name": name,
                "size": int(raw.get("size") or 0),
                "download_url": url,
            }
        )

    for item in normalized:
        lower = item["name"].lower()
        if lower.endswith(".exe"):
            return item
    for item in normalized:
        lower = item["name"].lower()
        if lower.endswith(".zip") and "android" not in lower:
            return item
    return None


def generate_pc_updater_script(
    downloaded_file: Path,
    target_path: Path,
    pid: int,
    restart_exe: Path,
    extra_args: Optional[List[str]] = None,
    parent_pid: Optional[int] = None,
) -> Path:
    """Generate a Windows batch script that cleanly exits PyInstaller onefile, overwrites binary/zip, and relaunches."""
    updates_dir = get_updates_dir()
    script_path = updates_dir / f"apply_update_{pid}.bat"
    src = str(downloaded_file.resolve())
    dst = str(target_path.resolve())
    relaunch = str(restart_exe.resolve())
    restart_dir = str(restart_exe.resolve().parent)
    arg_str = " ".join(f'"{a}"' for a in (extra_args or []))
    is_zip = downloaded_file.suffix.lower() == ".zip"

    parent_wait_block = ""
    if parent_pid and int(parent_pid) > 0 and int(parent_pid) != int(pid):
        ppid = int(parent_pid)
        parent_wait_block = (
            f"set /a ptries=0\r\n"
            f":waitparent\r\n"
            f"set /a ptries+=1\r\n"
            f"if %ptries% gtr 20 goto waitparentdone\r\n"
            f'tasklist /FI "PID eq {ppid}" /NH 2>nul | findstr /C:"{ppid}" >nul\r\n'
            f"if not errorlevel 1 (\r\n"
            f"  ping -n 2 127.0.0.1 >nul\r\n"
            f"  goto waitparent\r\n"
            f")\r\n"
            f":waitparentdone\r\n"
        )

    if is_zip:
        extract_dir = str(target_path.resolve())
        safe_src = src.replace('"', "")
        safe_dir = extract_dir.replace('"', "")
        replace_cmd = (
            f'set "KM_UPD_SRC={safe_src}"\r\n'
            f'set "KM_UPD_DST={safe_dir}"\r\n'
            'powershell -NoProfile -ExecutionPolicy Bypass -Command '
            '"Expand-Archive -LiteralPath $env:KM_UPD_SRC -DestinationPath $env:KM_UPD_DST -Force"'
        )
    else:
        safe_src = src.replace('"', "")
        safe_dst = dst.replace('"', "")
        replace_cmd = f'copy /Y "{safe_src}" "{safe_dst}" >nul'

    script_content = (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        "setlocal\r\n"
        'set "_MEIPASS2="\r\n'
        'set "_MEIPASS="\r\n'
        'set "PYINSTALLER_RESET_ENVIRONMENT=1"\r\n'
        "set /a tries=0\r\n"
        ":waitloop\r\n"
        "set /a tries+=1\r\n"
        "if %tries% gtr 20 goto waitdone\r\n"
        f'tasklist /FI "PID eq {int(pid)}" /NH 2>nul | findstr /C:"{int(pid)}" >nul\r\n'
        "if not errorlevel 1 (\r\n"
        "  ping -n 2 127.0.0.1 >nul\r\n"
        "  goto waitloop\r\n"
        ")\r\n"
        ":waitdone\r\n"
        f"{parent_wait_block}"
        "ping -n 2 127.0.0.1 >nul\r\n"
        "set /a copy_tries=0\r\n"
        ":copyloop\r\n"
        "set /a copy_tries+=1\r\n"
        f"{replace_cmd}\r\n"
        "if errorlevel 1 (\r\n"
        "  if %copy_tries% lss 15 (\r\n"
        "    ping -n 2 127.0.0.1 >nul\r\n"
        "    goto copyloop\r\n"
        "  )\r\n"
        "  exit /b 1\r\n"
        ")\r\n"
        "ping -n 2 127.0.0.1 >nul\r\n"
        f'start "" /D "{restart_dir}" "{relaunch}" {arg_str}\r\n'
        'del "%~f0"\r\n'
    )
    script_path.write_text(script_content, encoding="utf-8")
    return script_path


@dataclass
class DownloadState:
    status: str = "idle"
    percent: int = 0
    downloaded_bytes: int = 0
    total_bytes: int = 0
    file_path: Optional[str] = None
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "percent": self.percent,
            "downloaded_bytes": self.downloaded_bytes,
            "total_bytes": self.total_bytes,
            "file_path": self.file_path,
            "error": self.error,
        }


@dataclass
class UpdateManager:
    download_state: DownloadState = field(default_factory=DownloadState)
    _download_task: Optional[asyncio.Task[None]] = None

    async def check_latest(
        self,
        mirror_prefix: str = "",
        api_url: str = GITHUB_RELEASES_API,
        timeout_sec: float = 12.0,
    ) -> Dict[str, Any]:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": f"KillMom-Desktop/{APP_VERSION}",
        }
        timeout = aiohttp.ClientTimeout(total=timeout_sec)
        try:
            async with aiohttp.ClientSession(timeout=timeout, trust_env=False) as session:
                async with session.get(api_url, headers=headers) as resp:
                    if resp.status in (403, 429):
                        reset_ts = resp.headers.get("X-RateLimit-Reset")
                        reset_tip = f"（重置时间戳：{reset_ts}）" if reset_ts else ""
                        return {
                            "ok": False,
                            "rate_limited": True,
                            "html_url": GITHUB_RELEASES_PAGE,
                            "error": f"GitHub 有点忙（限流 HTTP {resp.status}{reset_tip}），稍等会儿再试，或在设置里挑个加速镜像！",
                        }
                    if resp.status == 404:
                        return {
                            "ok": True,
                            "current_version": APP_VERSION,
                            "latest_version": APP_VERSION,
                            "tag_name": f"v{APP_VERSION}",
                            "has_update": False,
                            "release_notes": "仓库里还没有发布新版本呢。",
                            "html_url": GITHUB_RELEASES_PAGE,
                            "asset": None,
                        }
                    if resp.status < 200 or resp.status >= 300:
                        return {
                            "ok": False,
                            "html_url": GITHUB_RELEASES_PAGE,
                            "error": f"GitHub 没接住请求：HTTP {resp.status}",
                        }
                    payload = await resp.json()
        except asyncio.TimeoutError:
            return {
                "ok": False,
                "html_url": GITHUB_RELEASES_PAGE,
                "error": "去 GitHub 瞄新版超时了，换个加速镜像再试一下吧！",
            }
        except Exception as exc:
            return {
                "ok": False,
                "html_url": GITHUB_RELEASES_PAGE,
                "error": f"检查更新卡壳了：{exc}（可以试试配置加速镜像）",
            }

        tag_name = str(payload.get("tag_name") or "").strip()
        try:
            latest_ver = normalize_semver(tag_name)
            has_update = compare_semver(APP_VERSION, latest_ver) < 0
        except ValueError:
            latest_ver = tag_name.lstrip("vV")
            has_update = False

        asset = select_pc_asset(payload.get("assets") or [])
        return {
            "ok": True,
            "current_version": APP_VERSION,
            "protocol_version": PROTOCOL_VERSION,
            "latest_version": latest_ver,
            "tag_name": tag_name,
            "has_update": has_update,
            "release_notes": str(payload.get("body") or "").strip(),
            "html_url": str(payload.get("html_url") or GITHUB_RELEASES_PAGE),
            "asset": asset,
            "mirror_prefix": mirror_prefix,
        }

    @staticmethod
    def _is_safe_download_url(raw_url: str) -> bool:
        try:
            parsed = urlparse(str(raw_url or "").strip())
        except Exception:
            return False
        if parsed.scheme not in ("https", "http"):
            return False
        host = (parsed.hostname or "").strip().lower()
        if not host or host in ("localhost",):
            return False
        try:
            ip = ipaddress.ip_address(host)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                return False
        except ValueError:
            pass
        return True

    def start_download(
        self, download_url: str, filename: str, mirror_prefix: str = ""
    ) -> Dict[str, Any]:
        if self._download_task and not self._download_task.done():
            return {"ok": True, **self.download_state.to_dict()}

        final_url = apply_mirror_prefix(download_url, mirror_prefix)
        if not self._is_safe_download_url(final_url):
            return {"ok": False, "error": "不允许的更新包下载地址。"}

        raw_name = Path(str(filename or "KillMom-update.exe")).name
        safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", raw_name).strip(".")
        if not safe_name or safe_name in (".", ".."):
            safe_name = "KillMom-update.exe"
        out_path = get_updates_dir() / safe_name
        self.download_state = DownloadState(
            status="downloading",
            percent=0,
            downloaded_bytes=0,
            total_bytes=0,
            file_path=str(out_path),
            error=None,
        )
        self._download_task = asyncio.create_task(self._download_worker(final_url, out_path))
        return {"ok": True, **self.download_state.to_dict()}

    async def _download_worker(self, url: str, out_path: Path) -> None:
        timeout = aiohttp.ClientTimeout(total=300, sock_connect=15, sock_read=30)
        headers = {"User-Agent": f"KillMom-Desktop/{APP_VERSION}"}
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            async with aiohttp.ClientSession(timeout=timeout, trust_env=False) as session:
                async with session.get(url, headers=headers, allow_redirects=True) as resp:
                    if resp.status < 200 or resp.status >= 300:
                        self.download_state.status = "error"
                        self.download_state.error = f"下载失败：HTTP {resp.status}"
                        return
                    total = int(resp.headers.get("Content-Length") or 0)
                    self.download_state.total_bytes = total
                    downloaded = 0
                    with out_path.open("wb") as fp:
                        async for chunk in resp.content.iter_chunked(32 * 1024):
                            fp.write(chunk)
                            downloaded += len(chunk)
                            self.download_state.downloaded_bytes = downloaded
                            if total > 0:
                                self.download_state.percent = min(100, int((downloaded * 100) / total))

            self.download_state.total_bytes = max(self.download_state.total_bytes, downloaded)
            self.download_state.percent = 100
            self.download_state.file_path = str(out_path)
            self.download_state.status = "ready"
        except Exception as exc:
            self.download_state.status = "error"
            self.download_state.error = f"下载更新包出错：{exc}"

    def apply_and_restart(self, on_shutdown_cb: Callable[[], None]) -> Dict[str, Any]:
        if self.download_state.status != "ready" or not self.download_state.file_path:
            return {"ok": False, "error": "更新包尚未下载完成。"}

        downloaded = Path(self.download_state.file_path)
        if not downloaded.exists():
            return {"ok": False, "error": "更新文件不存在，请重新下载。"}

        if not is_frozen():
            return {
                "ok": False,
                "error": f"当前为源码运行环境，更新包已保存至 {downloaded}；打包为 KillMom.exe 后将支持全自动覆盖重启。",
            }

        exe_path = Path(sys.executable).resolve()
        target_path = resolve_exe_dir() if downloaded.suffix.lower() == ".zip" else exe_path
        script_path = generate_pc_updater_script(
            downloaded_file=downloaded,
            target_path=target_path,
            pid=os.getpid(),
            restart_exe=exe_path,
            parent_pid=os.getppid(),
        )

        clean_env = os.environ.copy()
        for k in ("_MEIPASS2", "_MEIPASS", "TCL_LIBRARY", "TK_LIBRARY"):
            clean_env.pop(k, None)
        clean_env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"

        creation_flags = 0
        if sys.platform.startswith("win"):
            creation_flags = (
                getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
                | subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
            )
        subprocess.Popen(
            ["cmd.exe", "/c", str(script_path)],
            creationflags=creation_flags,
            env=clean_env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
        )
        on_shutdown_cb()
        return {"ok": True, "message": "更新程序已启动，游戏正在关闭并自动重启…"}

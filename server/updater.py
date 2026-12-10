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
from urllib.parse import urljoin, urlparse

import aiohttp

from platform_env import get_logs_dir, get_updates_dir, is_frozen, resolve_exe_dir
from version import (
    APP_VERSION,
    GITHUB_RELEASES_API,
    GITHUB_RELEASES_PAGE,
    GITHUB_REPO,
    PROTOCOL_VERSION,
    compare_semver,
    normalize_semver,
)

GITHUB_RELEASES_LATEST_PAGE = f"https://github.com/{GITHUB_REPO}/releases/latest"
ALLOWED_DOWNLOAD_PREFIXES = (
    f"https://github.com/{GITHUB_REPO}/releases/download/",
    "https://objects.githubusercontent.com/",
)
ALLOWED_DOWNLOAD_HOSTS = ("github.com", "objects.githubusercontent.com")
MIN_EXE_SIZE_BYTES = 1024 * 1024  # 1 MB
_TAG_FROM_URL_RE = re.compile(r"/releases/tag/([^/?#]+)")


def _escape_batch_value(val: str) -> str:
    """Escape percent signs and strip quotes so values are safe inside cmd.exe batch files."""
    return str(val or "").replace('"', "").replace("%", "%%")


def _is_public_http_url(raw_url: str) -> bool:
    """Verify URL uses http/https and points to a public (non-localhost, non-private) host."""
    cleaned = str(raw_url or "").strip()
    if not cleaned or any(ch.isspace() for ch in cleaned):
        return False
    try:
        parsed = urlparse(cleaned)
    except Exception:
        return False
    if parsed.scheme not in ("https", "http"):
        return False
    if parsed.username or parsed.password:
        return False
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host or host == "localhost" or host.endswith(".localhost") or host == "localhost.localdomain":
        return False
    try:
        ip = ipaddress.ip_address(host)
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            return False
    except ValueError:
        pass
    return True


def is_valid_mirror_prefix(mirror_prefix: str) -> bool:
    """Empty string (direct) is valid; non-empty must be a public http/https URL."""
    clean = str(mirror_prefix or "").strip()
    if not clean:
        return True
    return _is_public_http_url(clean)


def is_allowed_raw_download_url(raw_url: str) -> bool:
    """Raw download URL must strictly belong to this repo's GitHub Releases or GitHub release storage."""
    clean = str(raw_url or "").strip()
    if not clean or any(ch.isspace() for ch in clean):
        return False
    try:
        parsed = urlparse(clean)
    except Exception:
        return False
    if parsed.scheme != "https" or parsed.username or parsed.password:
        return False
    host = (parsed.hostname or "").strip().lower()
    if host not in ALLOWED_DOWNLOAD_HOSTS:
        return False
    return any(clean.startswith(prefix) for prefix in ALLOWED_DOWNLOAD_PREFIXES)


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
    """Generate a Windows batch script that cleanly exits PyInstaller onefile, backs up & overwrites binary/zip, and relaunches."""
    updates_dir = get_updates_dir()
    log_path = get_logs_dir() / "updater.log"
    script_path = updates_dir / f"apply_update_{pid}.bat"
    src = str(downloaded_file.resolve())
    dst = str(target_path.resolve())
    relaunch = str(restart_exe.resolve())
    restart_dir = str(restart_exe.resolve().parent)
    safe_log = _escape_batch_value(str(log_path.resolve()))
    safe_relaunch = _escape_batch_value(relaunch)
    safe_restart_dir = _escape_batch_value(restart_dir)
    arg_str = " ".join(f'"{_escape_batch_value(a)}"' for a in (extra_args or []))
    is_zip = downloaded_file.suffix.lower() == ".zip"

    parent_wait_block = ""
    if parent_pid and int(parent_pid) > 0 and int(parent_pid) != int(pid):
        ppid = int(parent_pid)
        parent_wait_block = (
            f"set /a ptries=0\r\n"
            f":waitparent\r\n"
            f"set /a ptries+=1\r\n"
            f"if %ptries% gtr 45 goto waitparentdone\r\n"
            f'tasklist /FI "PID eq {ppid}" /NH 2>nul | findstr /C:"{ppid}" >nul\r\n'
            f"if not errorlevel 1 (\r\n"
            f"  ping -n 2 127.0.0.1 >nul\r\n"
            f"  goto waitparent\r\n"
            f")\r\n"
            f":waitparentdone\r\n"
        )

    if is_zip:
        extract_dir = str(target_path.resolve())
        safe_src = _escape_batch_value(src)
        safe_dir = _escape_batch_value(extract_dir)
        backup_cmd = f'echo [%date% %time%] Extracting ZIP update "{safe_src}" to "{safe_dir}" >> "{safe_log}" 2>&1'
        replace_cmd = (
            f'set "KM_UPD_SRC={safe_src}"\r\n'
            f'set "KM_UPD_DST={safe_dir}"\r\n'
            f'powershell -NoProfile -ExecutionPolicy Bypass -Command '
            f'"Expand-Archive -LiteralPath $env:KM_UPD_SRC -DestinationPath $env:KM_UPD_DST -Force" >> "{safe_log}" 2>&1'
        )
        rollback_cmd = (
            f'echo [%date% %time%] ZIP update failed after retries, relaunching existing binary >> "{safe_log}" 2>&1\r\n'
            f'start "" /D "{safe_restart_dir}" "{safe_relaunch}" {arg_str}'
        )
        cleanup_bak_cmd = f'echo [%date% %time%] ZIP update succeeded >> "{safe_log}" 2>&1'
    else:
        safe_src = _escape_batch_value(src)
        safe_dst = _escape_batch_value(dst)
        safe_bak = f"{safe_dst}.bak"
        backup_cmd = (
            f'echo [%date% %time%] Backing up "{safe_dst}" to "{safe_bak}" >> "{safe_log}" 2>&1\r\n'
            f'if exist "{safe_dst}" copy /Y "{safe_dst}" "{safe_bak}" >> "{safe_log}" 2>&1'
        )
        replace_cmd = f'copy /Y "{safe_src}" "{safe_dst}" >> "{safe_log}" 2>&1'
        rollback_cmd = (
            f'echo [%date% %time%] Copy failed after retries, restoring backup "{safe_bak}" >> "{safe_log}" 2>&1\r\n'
            f'if exist "{safe_bak}" copy /Y "{safe_bak}" "{safe_dst}" >> "{safe_log}" 2>&1\r\n'
            f'start "" /D "{safe_restart_dir}" "{safe_relaunch}" {arg_str}'
        )
        cleanup_bak_cmd = (
            f'if exist "{safe_bak}" del /F /Q "{safe_bak}" >> "{safe_log}" 2>&1\r\n'
            f'echo [%date% %time%] EXE update succeeded >> "{safe_log}" 2>&1'
        )

    script_content = (
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        "setlocal\r\n"
        'set "_MEIPASS2="\r\n'
        'set "_MEIPASS="\r\n'
        'set "PYINSTALLER_RESET_ENVIRONMENT=1"\r\n'
        f'echo [%date% %time%] KillMom updater started for PID {int(pid)} >> "{safe_log}" 2>&1\r\n'
        "set /a tries=0\r\n"
        ":waitloop\r\n"
        "set /a tries+=1\r\n"
        "if %tries% gtr 45 goto waitdone\r\n"
        f'tasklist /FI "PID eq {int(pid)}" /NH 2>nul | findstr /C:"{int(pid)}" >nul\r\n'
        "if not errorlevel 1 (\r\n"
        "  ping -n 2 127.0.0.1 >nul\r\n"
        "  goto waitloop\r\n"
        ")\r\n"
        ":waitdone\r\n"
        f"{parent_wait_block}"
        "ping -n 2 127.0.0.1 >nul\r\n"
        f"{backup_cmd}\r\n"
        "set /a copy_tries=0\r\n"
        ":copyloop\r\n"
        "set /a copy_tries+=1\r\n"
        f"{replace_cmd}\r\n"
        "if errorlevel 1 (\r\n"
        "  if %copy_tries% lss 15 (\r\n"
        "    ping -n 2 127.0.0.1 >nul\r\n"
        "    goto copyloop\r\n"
        "  )\r\n"
        f"  {rollback_cmd}\r\n"
        "  exit /b 1\r\n"
        ")\r\n"
        f"{cleanup_bak_cmd}\r\n"
        "ping -n 2 127.0.0.1 >nul\r\n"
        f'start "" /D "{safe_restart_dir}" "{safe_relaunch}" {arg_str}\r\n'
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

    async def _check_latest_via_redirect(
        self,
        mirror_prefix: str = "",
        latest_page_url: str = GITHUB_RELEASES_LATEST_PAGE,
        timeout_sec: float = 12.0,
    ) -> Optional[Dict[str, Any]]:
        """Rate-limit-free fallback: follow releases/latest redirect and parse /releases/tag/<tag>."""
        clean_mirror = str(mirror_prefix or "").strip()
        if clean_mirror and not is_valid_mirror_prefix(clean_mirror):
            clean_mirror = ""
        target_url = apply_mirror_prefix(latest_page_url, clean_mirror)
        headers = {
            "User-Agent": f"KillMom-Desktop/{APP_VERSION}",
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
        }
        timeout = aiohttp.ClientTimeout(total=timeout_sec)
        tag_name = ""
        try:
            async with aiohttp.ClientSession(timeout=timeout, trust_env=True) as session:
                current_url = target_url
                for _ in range(6):
                    async with session.get(current_url, headers=headers, allow_redirects=False) as resp:
                        loc = str(resp.headers.get("Location") or "").strip()
                        if resp.status in (301, 302, 303, 307, 308) and loc:
                            resolved = urljoin(current_url, loc)
                            match = _TAG_FROM_URL_RE.search(resolved)
                            if match:
                                tag_name = match.group(1)
                                break
                            current_url = resolved
                            continue
                        final_url = str(resp.url)
                        match = _TAG_FROM_URL_RE.search(final_url)
                        if match:
                            tag_name = match.group(1)
                        break
        except Exception:
            return None

        if not tag_name:
            return None

        try:
            latest_ver = normalize_semver(tag_name)
            has_update = compare_semver(APP_VERSION, latest_ver) < 0
        except ValueError:
            latest_ver = tag_name.lstrip("vV")
            has_update = False

        asset = {
            "name": "KillMom.exe",
            "size": 0,
            "download_url": f"https://github.com/{GITHUB_REPO}/releases/download/{tag_name}/KillMom.exe",
        }
        return {
            "ok": True,
            "current_version": APP_VERSION,
            "protocol_version": PROTOCOL_VERSION,
            "latest_version": latest_ver,
            "tag_name": tag_name,
            "has_update": has_update,
            "release_notes": "已通过 GitHub Releases 重定向通道检测到最新版本（无 API 限流降级）。",
            "html_url": f"https://github.com/{GITHUB_REPO}/releases/tag/{tag_name}",
            "asset": asset,
            "mirror_prefix": clean_mirror,
            "via_fallback": True,
        }

    async def check_latest(
        self,
        mirror_prefix: str = "",
        api_url: str = GITHUB_RELEASES_API,
        timeout_sec: float = 12.0,
        fallback_url: str = GITHUB_RELEASES_LATEST_PAGE,
    ) -> Dict[str, Any]:
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": f"KillMom-Desktop/{APP_VERSION}",
        }
        timeout = aiohttp.ClientTimeout(total=timeout_sec)
        fallback_err: Optional[Dict[str, Any]] = None
        payload: Optional[Dict[str, Any]] = None

        try:
            async with aiohttp.ClientSession(timeout=timeout, trust_env=True) as session:
                async with session.get(api_url, headers=headers) as resp:
                    if resp.status in (403, 429):
                        reset_ts = resp.headers.get("X-RateLimit-Reset")
                        reset_tip = f"（重置时间戳：{reset_ts}）" if reset_ts else ""
                        fallback_err = {
                            "ok": False,
                            "rate_limited": True,
                            "html_url": GITHUB_RELEASES_PAGE,
                            "error": f"GitHub 有点忙（限流 HTTP {resp.status}{reset_tip}），稍等会儿再试，或在设置里挑个加速镜像！",
                        }
                    elif resp.status == 404:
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
                    elif resp.status < 200 or resp.status >= 300:
                        return {
                            "ok": False,
                            "html_url": GITHUB_RELEASES_PAGE,
                            "error": f"GitHub 没接住请求：HTTP {resp.status}",
                        }
                    else:
                        payload = await resp.json()
        except asyncio.TimeoutError:
            fallback_err = {
                "ok": False,
                "html_url": GITHUB_RELEASES_PAGE,
                "error": "去 GitHub 瞄新版超时了，换个加速镜像再试一下吧！",
            }
        except Exception as exc:
            fallback_err = {
                "ok": False,
                "html_url": GITHUB_RELEASES_PAGE,
                "error": f"检查更新卡壳了：{exc}（可以试试配置加速镜像）",
            }

        if fallback_err is not None:
            if fallback_url:
                fb_res = await self._check_latest_via_redirect(
                    mirror_prefix=mirror_prefix,
                    latest_page_url=fallback_url,
                    timeout_sec=timeout_sec,
                )
                if fb_res is not None:
                    return fb_res
            return fallback_err

        assert payload is not None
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
    def _is_safe_download_url(raw_url: str, mirror_prefix: str = "") -> bool:
        """Verify raw download URL matches GitHub Releases whitelist and mirror prefix is public http/https."""
        if not is_allowed_raw_download_url(raw_url):
            return False
        if not is_valid_mirror_prefix(mirror_prefix):
            return False
        final_url = apply_mirror_prefix(raw_url, mirror_prefix)
        return _is_public_http_url(final_url)

    def start_download(
        self,
        download_url: str,
        filename: str,
        mirror_prefix: str = "",
        expected_size: int = 0,
    ) -> Dict[str, Any]:
        if self._download_task and not self._download_task.done():
            return {"ok": True, **self.download_state.to_dict()}

        clean_mirror = str(mirror_prefix or "").strip()
        if not self._is_safe_download_url(download_url, clean_mirror):
            return {"ok": False, "error": "不允许的更新包下载地址或镜像地址。"}

        final_url = apply_mirror_prefix(download_url, clean_mirror)
        raw_name = Path(str(filename or "KillMom-update.exe")).name
        safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", raw_name).strip(".")
        if not safe_name or safe_name in (".", ".."):
            safe_name = "KillMom-update.exe"
        out_path = get_updates_dir() / safe_name
        exp_size = max(0, int(expected_size or 0))
        self.download_state = DownloadState(
            status="downloading",
            percent=0,
            downloaded_bytes=0,
            total_bytes=exp_size,
            file_path=str(out_path),
            error=None,
        )
        self._download_task = asyncio.create_task(
            self._download_worker(final_url, out_path, expected_size=exp_size)
        )
        return {"ok": True, **self.download_state.to_dict()}

    async def _download_worker(
        self, url: str, out_path: Path, expected_size: int = 0
    ) -> None:
        timeout = aiohttp.ClientTimeout(total=300, sock_connect=15, sock_read=30)
        headers = {"User-Agent": f"KillMom-Desktop/{APP_VERSION}"}
        part_path = Path(f"{out_path}.part")
        try:
            out_path.parent.mkdir(parents=True, exist_ok=True)
            part_path.unlink(missing_ok=True)
            async with aiohttp.ClientSession(timeout=timeout, trust_env=True) as session:
                async with session.get(url, headers=headers, allow_redirects=True) as resp:
                    if resp.status < 200 or resp.status >= 300:
                        self.download_state.status = "error"
                        self.download_state.file_path = None
                        self.download_state.error = f"下载失败：HTTP {resp.status}"
                        return
                    content_type = str(resp.headers.get("Content-Type") or "").lower()
                    if "text/html" in content_type:
                        self.download_state.status = "error"
                        self.download_state.file_path = None
                        self.download_state.error = "镜像返回了网页拦截页（text/html）而非安装包，请更换镜像或直连 GitHub。"
                        return

                    header_total = int(resp.headers.get("Content-Length") or 0)
                    total = header_total if header_total > 0 else max(0, int(expected_size or 0))
                    self.download_state.total_bytes = total
                    downloaded = 0
                    with part_path.open("wb") as fp:
                        async for chunk in resp.content.iter_chunked(32 * 1024):
                            fp.write(chunk)
                            downloaded += len(chunk)
                            self.download_state.downloaded_bytes = downloaded
                            if total > 0:
                                self.download_state.percent = min(100, int((downloaded * 100) / total))

            if header_total > 0 and downloaded != header_total:
                raise ValueError(f"文件下载不完整（收到 {downloaded} / {header_total} 字节）")
            if expected_size > 0 and downloaded != expected_size:
                raise ValueError(f"文件大小与发布清单不符（收到 {downloaded} / 预期 {expected_size} 字节）")

            with part_path.open("rb") as fp:
                magic = fp.read(4)
            suffix = out_path.suffix.lower()
            if suffix == ".exe":
                if not magic.startswith(b"MZ"):
                    raise ValueError("更新包校验失败：非有效的 Windows 可执行文件（缺少 MZ 头）。")
                if downloaded < MIN_EXE_SIZE_BYTES:
                    raise ValueError(f"更新包体积异常过小（{downloaded} 字节），已拒绝覆盖。")
            elif suffix == ".zip":
                if not magic.startswith(b"PK\x03\x04"):
                    raise ValueError("更新包校验失败：非有效的 ZIP 压缩包。")

            part_path.replace(out_path)
            self.download_state.total_bytes = max(self.download_state.total_bytes, downloaded)
            self.download_state.percent = 100
            self.download_state.file_path = str(out_path)
            self.download_state.status = "ready"
        except Exception as exc:
            part_path.unlink(missing_ok=True)
            self.download_state.status = "error"
            self.download_state.file_path = None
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
        log_path = get_logs_dir() / "updater.log"
        log_fp = log_path.open("ab")
        try:
            subprocess.Popen(
                ["cmd.exe", "/c", str(script_path)],
                creationflags=creation_flags,
                env=clean_env,
                stdin=subprocess.DEVNULL,
                stdout=log_fp,
                stderr=log_fp,
                close_fds=True,
            )
        finally:
            log_fp.close()
        on_shutdown_cb()
        return {"ok": True, "message": "更新程序已启动，游戏正在关闭并自动重启…"}

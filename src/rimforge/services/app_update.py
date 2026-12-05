"""应用自更新：检查 GitHub Releases、下载安装包、启动安装器。

发布约定（与 package.ps1 / Inno Setup 一致）：
- 仓库 ``YGHHT/rimforge`` 的 release tag 形如 ``v1.0.0`` / ``v1.0.0-beta``；
- 资产名形如 ``RimForge-1.0.0-Setup.exe``，带 ``sha256:`` digest 时强校验；
- 下载落到 ``data/updates/``，启动安装器时用 Inno Setup 的静默参数。
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .. import __version__

REPO = "YGHHT/rimforge"
RELEASES_API = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASE_PAGE = f"https://github.com/{REPO}/releases"
USER_AGENT = f"RimForge/{__version__} (+https://github.com/{REPO})"
CHECK_TTL = 300.0  # 同一进程内 5 分钟内复用结果，避开匿名 API 限流
CHUNK = 256 * 1024
# GitHub 直连回退镜像（与 DB 下载同一套，SJMCL fallbackUrls 语义）
MIRRORS = ("https://ghfast.top/{url}", "https://gh-proxy.com/{url}")


def parse_version(text: str) -> tuple[tuple[int, int, int], int, tuple[Any, ...]]:
    """把 ``v1.0.0-beta.2`` 拆成可比较的键。

    返回 ``(数字段, 是否正式版, 预发布段)``：数字段逐位比较；同版本号时
    正式版(1) > 预发布(0)；预发布段按数字/字符串分段比较。
    """
    raw = str(text or "").strip().lower()
    if raw.startswith("v"):
        raw = raw[1:]
    core, _, pre = raw.partition("-")
    numbers = [int(part) for part in re.findall(r"\d+", core)[:3]]
    while len(numbers) < 3:
        numbers.append(0)
    pre_parts: list[Any] = []
    for part in re.split(r"[.\-+]", pre):
        if not part:
            continue
        pre_parts.append((0, int(part)) if part.isdigit() else (1, part))
    return (tuple(numbers), 0 if pre else 1, tuple(pre_parts))


def is_newer(candidate: str, current: str) -> bool:
    return parse_version(candidate) > parse_version(current)


def _pick_asset(assets: list[dict[str, Any]]) -> dict[str, Any] | None:
    """优先 ``RimForge-*-Setup.exe``，其次任意 Setup.exe，最后任意 .exe。"""
    executables = [asset for asset in assets if str(asset.get("name", "")).lower().endswith(".exe")]
    for asset in executables:
        name = str(asset.get("name", "")).lower()
        if name.startswith("rimforge") and "setup" in name:
            return asset
    for asset in executables:
        if "setup" in str(asset.get("name", "")).lower():
            return asset
    return executables[0] if executables else None


def _safe_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(str(name)).name)
    return cleaned or "RimForge-Setup.exe"


class AppUpdater:
    """GitHub Releases 客户端；只认本仓库的 release 资产。"""

    def __init__(self, data_dir: Path) -> None:
        self.dir = data_dir / "updates"
        self._cached: dict[str, Any] | None = None
        self._cached_at = 0.0

    def check(self, *, force: bool = False) -> dict[str, Any]:
        now = time.monotonic()
        if not force and self._cached is not None and now - self._cached_at < CHECK_TTL:
            return self._cached
        request = urllib.request.Request(
            RELEASES_API,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/vnd.github+json",
            },
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
        tag = str(payload.get("tag_name") or "")
        asset = _pick_asset(list(payload.get("assets") or []))
        info: dict[str, Any] = {
            "current": __version__,
            "tag": tag,
            "latest": tag[1:] if tag[:1] in ("v", "V") else tag,
            "is_newer": bool(tag) and is_newer(tag, __version__),
            "name": payload.get("name") or tag,
            "notes": payload.get("body") or "",
            "published_at": payload.get("published_at") or "",
            "html_url": payload.get("html_url") or RELEASE_PAGE,
            "release_url": RELEASE_PAGE,
            "asset": (
                {
                    "name": asset.get("name") or "",
                    "url": asset.get("browser_download_url") or "",
                    "size": int(asset.get("size") or 0),
                    "digest": asset.get("digest") or "",
                }
                if asset
                else None
            ),
        }
        self._cached, self._cached_at = info, now
        return info

    def download(
        self,
        asset: dict[str, Any],
        progress: Callable[[int, int], None] | None = None,
    ) -> dict[str, Any]:
        url = str(asset.get("url") or "")
        if not url.startswith("https://github.com/"):
            raise ValueError("unexpected download host")
        dest = self.dir / _safe_name(str(asset.get("name") or "RimForge-Setup.exe"))
        self.dir.mkdir(parents=True, exist_ok=True)
        errors: list[str] = []
        # 直连优先；github.com 资产 CDN 在部分网络下 TLS 握手失败/限速，
        # 依次回退 ghfast / gh-proxy 镜像。每个候选一次机会，避免失败时久等。
        candidates = [url, *(template.format(url=url) for template in MIRRORS)]
        for candidate in candidates:
            try:
                return self._download_once(candidate, asset, dest, progress)
            except Exception as exc:  # 每个候选都要单独兜底
                errors.append(f"{candidate}: {exc}")
                time.sleep(0.6)
        raise ValueError("download failed: " + " | ".join(errors))

    def _download_once(
        self,
        url: str,
        asset: dict[str, Any],
        dest: Path,
        progress: Callable[[int, int], None] | None,
    ) -> dict[str, Any]:
        expected = int(asset.get("size") or 0)
        digest = str(asset.get("digest") or "")
        part = dest.with_suffix(dest.suffix + ".part")
        sha = hashlib.sha256()
        total = 0
        request = urllib.request.Request(
            url,
            headers={"User-Agent": USER_AGENT, "Accept": "application/octet-stream"},
        )
        with urllib.request.urlopen(request, timeout=60) as response, part.open("wb") as handle:
            while True:
                chunk = response.read(CHUNK)
                if not chunk:
                    break
                handle.write(chunk)
                sha.update(chunk)
                total += len(chunk)
                if progress is not None:
                    progress(total, expected)
        if expected and total != expected:
            part.unlink(missing_ok=True)
            raise ValueError(f"size mismatch: got {total}, expected {expected}")
        if digest.startswith("sha256:") and sha.hexdigest().lower() != digest[7:].lower():
            part.unlink(missing_ok=True)
            raise ValueError("sha256 mismatch")
        part.replace(dest)
        return {"path": str(dest), "size": total, "sha256": sha.hexdigest()}

    def install(self, path: str) -> None:
        """启动 Inno Setup 安装器；调用方负责随后退出应用。"""
        installer = Path(path).resolve()
        if installer.suffix.lower() != ".exe" or not installer.exists():
            raise ValueError("installer not found")
        subprocess.Popen(
            [
                str(installer),
                "/SILENT",
                "/SUPPRESSMSGBOXES",
                "/CLOSEAPPLICATIONS",
                "/RESTARTAPPLICATIONS",
            ],
            close_fds=True,
        )

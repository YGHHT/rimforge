"""SteamCMD manager (RimSort's steamcmd wrapper semantics).

Downloads the official SteamCMD binary into ``data/steamcmd/``, then runs
anonymous workshop downloads:

    steamcmd +login anonymous +workshop_download_item 294100 <id> +quit

Output lines are parsed into per-item results. SteamCMD itself is a free
Valve-distributed binary; nothing here touches the Steam client.
"""

from __future__ import annotations

import io
import re
import shutil
import subprocess
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

from ..core.errors import ErrorCode, RimForgeError
from ..core.platform import CREATE_NO_WINDOW

STEAMCMD_URL = "https://steamcdn-a.akamaihd.net/client/installer/steamcmd.zip"
APP_ID = 294100
_DOWNLOAD_OK = re.compile(r'Success\. Downloaded item (\d+) to "(.+?)"', re.IGNORECASE)
_ERROR = re.compile(r"Error\!?\s+(.*)", re.IGNORECASE)


class SteamCmdService:
    """Download, locate and drive the SteamCMD binary."""

    def __init__(self, data_root: Path) -> None:
        self._dir = data_root / "steamcmd"
        self._exe = self._dir / "steamcmd.exe"

    def status(self) -> dict[str, Any]:
        return {
            "installed": self._exe.exists(),
            "path": str(self._exe) if self._exe.exists() else "",
        }

    def download(self, *, timeout: float = 120.0) -> dict[str, Any]:
        try:
            with urllib.request.urlopen(STEAMCMD_URL, timeout=timeout) as response:
                data = response.read()
        except (OSError, ValueError) as exc:
            raise RimForgeError(ErrorCode.IO_ERROR, f"steamcmd download failed: {exc}") from exc
        self._dir.mkdir(parents=True, exist_ok=True)
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                archive.extractall(self._dir)
        except zipfile.BadZipFile as exc:
            raise RimForgeError(ErrorCode.IO_ERROR, f"steamcmd zip invalid: {exc}") from exc
        if not self._exe.exists():
            raise RimForgeError(ErrorCode.NOT_FOUND, "steamcmd.exe not found after extract")
        return self.status()

    def download_workshop_items(
        self, workshop_ids: list[str], *, timeout: float = 1800.0
    ) -> dict[str, Any]:
        """Run anonymous workshop downloads; returns per-id success paths/errors."""
        if not self._exe.exists():
            raise RimForgeError(
                ErrorCode.NOT_FOUND, "SteamCMD 未安装——先在工具页下载 steamcmd"
            )
        commands: list[str] = ["+login", "anonymous", "+force_install_dir", str(self._dir / "content")]
        for wid in workshop_ids:
            commands += ["+workshop_download_item", str(APP_ID), str(wid)]
        commands.append("+quit")
        try:
            completed = subprocess.run(
                [str(self._exe), *commands],
                capture_output=True,
                text=True,
                errors="ignore",
                timeout=timeout,
                creationflags=CREATE_NO_WINDOW,
            )
        except subprocess.TimeoutExpired as exc:
            raise RimForgeError(ErrorCode.IO_ERROR, "steamcmd 超时") from exc
        output = completed.stdout + "\n" + completed.stderr
        items: dict[str, dict[str, Any]] = {wid: {"ok": False, "path": "", "error": "no result"} for wid in workshop_ids}
        for match in _DOWNLOAD_OK.finditer(output):
            wid, path = match.group(1), match.group(2)
            if wid in items:
                items[wid] = {"ok": True, "path": path, "error": ""}
        for wid in items:
            if not items[wid]["ok"]:
                for line in output.splitlines():
                    if wid in line and _ERROR.search(line):
                        items[wid]["error"] = _ERROR.search(line).group(1)[:200]  # type: ignore[union-attr]
                        break
        return {"ok": True, "items": items, "output_tail": output[-2000:]}

    def content_dir(self) -> Path:
        return self._dir / "content" / "steamapps" / "workshop" / "content" / str(APP_ID)

    def import_downloaded(self, workshop_dir: Path | None) -> dict[str, Any]:
        """Move freshly downloaded items from the steamcmd content dir into the game's workshop dir."""
        source = self.content_dir()
        if not source.exists():
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "steamcmd 内容目录为空"}}
        if workshop_dir is None or not workshop_dir.exists():
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "游戏 Workshop 目录未配置"}}
        moved: list[str] = []
        for item_dir in source.iterdir():
            if not item_dir.is_dir() or not item_dir.name.isdigit():
                continue
            target = workshop_dir / item_dir.name
            if target.exists():
                shutil.rmtree(target, ignore_errors=True)
            shutil.move(str(item_dir), str(target))
            moved.append(item_dir.name)
        return {"ok": True, "moved": moved}

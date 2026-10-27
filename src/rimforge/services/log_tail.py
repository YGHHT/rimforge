"""Incremental log tailing (RimSort's watchdog player-log tab semantics).

A daemon thread polls mtime/size and hands newly appended text to a callback;
no third-party dependency. The bridge feeds those chunks into the UI and MCP
``read_log_blocks`` grows a ``since_token`` (byte offset) so external AI can
read only the tail.
"""

from __future__ import annotations

import contextlib
import threading
from collections.abc import Callable
from pathlib import Path


class LogTail:
    """Poll one file for appends; invoke ``on_append`` with the new text."""

    def __init__(self, path: Path, on_append: Callable[[str], None], *, interval: float = 1.0) -> None:
        self.path = path
        self.on_append = on_append
        self.interval = interval
        self._offset = 0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_size = -1

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        if self.running:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="rimforge-logtail", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        # 首轮记录当前大小，避免把历史日志整段当作“新增”
        try:
            self._last_size = self.path.stat().st_size
            self._offset = self._last_size
        except OSError:
            self._last_size = 0
        while not self._stop.wait(self.interval):
            try:
                size = self.path.stat().st_size
            except OSError:
                continue
            if size == self._last_size:
                continue
            if size < self._last_size:
                # 日志被清空/轮转：从头开始
                self._offset = 0
            self._last_size = size
            try:
                with self.path.open("r", encoding="utf-8", errors="ignore") as handle:
                    handle.seek(self._offset)
                    chunk = handle.read()
                    self._offset = handle.tell()
            except OSError:
                continue
            if chunk:
                with contextlib.suppress(Exception):  # 回调异常不能杀死 tail 线程
                    self.on_append(chunk)

    def read_since(self, since: int = 0) -> tuple[str, int]:
        """One-shot incremental read: return (text, new_offset)."""
        try:
            with self.path.open("r", encoding="utf-8", errors="ignore") as handle:
                handle.seek(max(0, since))
                text = handle.read()
                return text, handle.tell()
        except OSError:
            return "", since

"""MCP 连接层事件日志(Cherry Studio ServerLogBuffer 语义)。

环形缓冲记录「连接层」事件——服务启停、端口占用、客户端被拒(401)——
与审计表(mcp_audit.json 记工具调用)互补;内存态,随应用生命周期。
"""

from __future__ import annotations

import threading
from datetime import datetime
from typing import Any

MAX_ENTRIES = 200


class McpEventLog:
    """Thread-safe capped ring of connection-layer events."""

    def __init__(self, max_entries: int = MAX_ENTRIES) -> None:
        self._max = max_entries
        self._lock = threading.Lock()
        self._items: list[dict[str, Any]] = []

    def append(self, level: str, message: str) -> None:
        with self._lock:
            self._items.append(
                {"ts": datetime.now().isoformat(timespec="seconds"), "level": level, "message": message}
            )
            if len(self._items) > self._max:
                del self._items[: len(self._items) - self._max]

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._items)

    def clear(self) -> None:
        with self._lock:
            self._items.clear()

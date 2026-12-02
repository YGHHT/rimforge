"""MCP call audit: the most recent calls, persisted to ``data/mcp_audit.json``."""

from __future__ import annotations

import json
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

MAX_ENTRIES = 500


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


class AuditStore:
    """Append-only ring of the last MAX_ENTRIES tool calls."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()

    def _load(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return raw.get("calls", []) if isinstance(raw, dict) else []

    def _save(self, calls: list[dict[str, Any]]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"calls": calls[-MAX_ENTRIES:]}, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def record(
        self,
        tool: str,
        key: str,
        started: float,
        ok: bool,
        error: str = "",
        args: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        entry = {
            "ts": _utc_now(),
            "tool": tool,
            "key": key or "anonymous",
            "ms": round((time.perf_counter() - started) * 1000, 1),
            "ok": ok,
            "error": error[:120],
            # 只记参数名不记值:能看出"带了哪些入参",又不把排序/规则内容落进审计文件
            "args": sorted(str(name) for name in (args or {})),
        }
        with self._lock:
            calls = self._load()
            calls.append(entry)
            self._save(calls)
        return entry

    def last(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock:
            return list(reversed(self._load()))[:limit]

    def search(self, limit: int = 50, query: str = "") -> list[dict[str, Any]]:
        """Latest calls, optionally filtered by tool/key substring (case-insensitive)."""
        q = (query or "").strip().lower()
        with self._lock:
            calls = list(reversed(self._load()))
        if q:
            calls = [
                call
                for call in calls
                if q in str(call.get("tool", "")).lower() or q in str(call.get("key", "")).lower()
            ]
        return calls[: max(1, min(limit, MAX_ENTRIES))]

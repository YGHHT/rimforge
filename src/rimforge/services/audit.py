"""MCP call audit: the most recent calls, persisted to ``data/mcp_audit.json``."""

from __future__ import annotations

import json
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

MAX_ENTRIES = 100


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

    def record(self, tool: str, key: str, started: float, ok: bool, error: str = "") -> dict[str, Any]:
        entry = {
            "ts": _utc_now(),
            "tool": tool,
            "key": key or "anonymous",
            "ms": round((time.perf_counter() - started) * 1000, 1),
            "ok": ok,
            "error": error[:120],
        }
        with self._lock:
            calls = self._load()
            calls.append(entry)
            self._save(calls)
        return entry

    def last(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock:
            return list(reversed(self._load()))[:limit]

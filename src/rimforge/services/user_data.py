"""Per-mod user data: aliases, tags, colours, notes, custom type.

Schema (``data/user_data.json``), lower-cased package id keys::

    {package_id: {"alias": "", "tags": [], "color": "", "note": "", "custom_type": ""}}

RimCrow exposes this to its AI layer as ``get_mod_user_data``; RimForge's MCP
read tools share the same semantics so external assistants understand how the
player organises mods.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

_FIELDS = ("alias", "tags", "color", "note", "custom_type")
_LIST_FIELDS = ("tags",)


class UserDataStore:
    """JSON-backed per-mod user data with atomic writes."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()

    def _load(self) -> dict[str, dict[str, Any]]:
        if not self.path.exists():
            return {}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return raw if isinstance(raw, dict) else {}

    def _save(self, data: dict[str, dict[str, Any]]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def _normalise(self, package_id: str) -> str:
        return package_id.strip().lower()

    def get(self, package_id: str) -> dict[str, Any]:
        with self._lock:
            return dict(self._load().get(self._normalise(package_id), {}))

    def all(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            return {pid: dict(payload) for pid, payload in self._load().items()}

    def update(self, package_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        """Merge the given fields into one mod's record and return it."""
        clean: dict[str, Any] = {}
        for key, value in fields.items():
            if key not in _FIELDS:
                raise ValueError(f"unknown user data field: {key}")
            if key in _LIST_FIELDS:
                clean[key] = [str(item) for item in value] if isinstance(value, list) else []
            else:
                clean[key] = str(value) if value is not None else ""
        pid = self._normalise(package_id)
        if not pid:
            raise ValueError("package id is required")
        with self._lock:
            data = self._load()
            record = data.setdefault(pid, {})
            record.update(clean)
            record = {key: value for key, value in record.items() if value not in ("", [], None)}
            if record:
                data[pid] = record
            else:
                data.pop(pid, None)
            self._save(data)
            return dict(record)

    def remove(self, package_id: str) -> bool:
        pid = self._normalise(package_id)
        with self._lock:
            data = self._load()
            if pid not in data:
                return False
            del data[pid]
            self._save(data)
            return True

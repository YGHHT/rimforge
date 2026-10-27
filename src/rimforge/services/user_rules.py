"""User-defined rules persisted as ``data/user_rules.json``.

Schema: ``{package_id: {loadAfter: [pid], loadBefore: [pid], incompatibleWith: [pid]}}``.
User rules merge between dynamic and community strength (see core.rules).
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

from ..core.errors import ErrorCode, RimForgeError

VALID_TYPES = ("loadAfter", "loadBefore", "incompatibleWith")


class UserRulesStore:
    """JSON-backed user rules with atomic writes."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()

    def _load(self) -> dict[str, dict[str, list[str]]]:
        if not self.path.exists():
            return {}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        data: dict[str, dict[str, list[str]]] = {}
        for owner, payload in raw.items():
            if not isinstance(payload, dict):
                continue
            data[str(owner).lower()] = {
                kind: [str(item).lower() for item in payload.get(kind, [])]
                for kind in VALID_TYPES
                if isinstance(payload.get(kind), list)
            }
        return data

    def _save(self, data: dict[str, dict[str, list[str]]]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def all(self) -> dict[str, dict[str, list[str]]]:
        with self._lock:
            return self._load()

    def add(self, owner: str, rule_type: str, target: str) -> None:
        owner_key = owner.strip().lower()
        target_key = target.strip().lower()
        if not owner_key or not target_key:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "模组与目标都不能为空")
        if rule_type not in VALID_TYPES:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"未知规则类型: {rule_type}")
        with self._lock:
            data = self._load()
            bucket = data.setdefault(owner_key, {kind: [] for kind in VALID_TYPES})
            targets = bucket.setdefault(rule_type, [])
            if target_key not in targets:
                targets.append(target_key)
            self._save(data)

    def remove(self, owner: str, rule_type: str, target: str) -> bool:
        with self._lock:
            data = self._load()
            bucket = data.get(owner.strip().lower())
            if not bucket:
                return False
            targets = bucket.get(rule_type, [])
            target_key = target.strip().lower()
            if target_key not in targets:
                return False
            targets.remove(target_key)
            if not any(bucket.values()):
                data.pop(owner.strip().lower(), None)
            self._save(data)
            return True

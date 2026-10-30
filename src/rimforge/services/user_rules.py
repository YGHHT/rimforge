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

    # ---- meta(origin / reason / comment;独立文件,键 owner|type|target) ----

    def _meta_path(self) -> Path:
        return self.path.with_name(self.path.stem + "_meta.json")

    def _load_meta(self) -> dict[str, dict[str, str]]:
        if not self._meta_path().exists():
            return {}
        try:
            payload = json.loads(self._meta_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return payload if isinstance(payload, dict) else {}

    def _save_meta(self, data: dict[str, dict[str, str]]) -> None:
        self._meta_path().parent.mkdir(parents=True, exist_ok=True)
        tmp = self._meta_path().with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self._meta_path())

    def set_meta(self, owner: str, rule_type: str, target: str, meta: dict[str, str]) -> None:
        key = f"{owner.strip().lower()}|{rule_type}|{target.strip().lower()}"
        with self._lock:
            data = self._load_meta()
            data[key] = {str(k): str(v) for k, v in meta.items() if str(v).strip()}
            self._save_meta(data)

    def get_meta(self, owner: str, rule_type: str, target: str) -> dict[str, str]:
        key = f"{owner.strip().lower()}|{rule_type}|{target.strip().lower()}"
        with self._lock:
            return self._load_meta().get(key, {})

    def get_meta_all(self) -> dict[str, dict[str, str]]:
        with self._lock:
            return self._load_meta()

    def drop_meta(self, owner: str, rule_type: str, target: str) -> None:
        key = f"{owner.strip().lower()}|{rule_type}|{target.strip().lower()}"
        with self._lock:
            data = self._load_meta()
            if data.pop(key, None) is not None:
                self._save_meta(data)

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
        self.drop_meta(owner.strip().lower(), rule_type, target_key)
        return True

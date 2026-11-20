"""Interlocked mods: a chain that must move as one atomic group."""

from __future__ import annotations

import builtins
import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from ..core.errors import ErrorCode, RimForgeError


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


@dataclass(slots=True)
class Interlock:
    id: str
    name: str
    chain: list[str] = field(default_factory=list)
    created_at: str = ""

    def to_public(self) -> dict[str, object]:
        return {
            "id": self.id,
            "name": self.name,
            "chain": list(self.chain),
            "count": len(self.chain),
            "created_at": self.created_at,
        }


class InterlockStore:
    """JSON-backed interlock store with atomic writes.

    A package id may belong to at most one chain; chains never contain the
    same id twice. The store is intentionally small: the sorter consumes the
    chains, the UI creates and removes them.
    """

    def __init__(self, path: Path) -> None:
        self.path = path

    def _load(self) -> builtins.list[Interlock]:
        if not self.path.exists():
            return []
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        items = []
        for item in raw.get("interlocks", []):
            try:
                items.append(Interlock(**item))
            except TypeError:
                continue
        return items

    def _save(self, items: builtins.list[Interlock]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"interlocks": [asdict(item) for item in items]}
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def list(self) -> builtins.list[Interlock]:
        return self._load()

    def chains(self) -> builtins.list[builtins.list[str]]:
        return [list(item.chain) for item in self._load() if len(item.chain) >= 2]

    def create(self, name: str, chain: builtins.list[str]) -> Interlock:
        clean_name = name.strip() or "联锁"
        members = [str(pid).strip().lower() for pid in chain if str(pid).strip()]
        if len(members) < 2:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "联锁至少需要 2 个模组")
        if len(set(members)) != len(members):
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "联锁里不能有重复模组")
        items = self._load()
        used = {pid for item in items for pid in item.chain}
        clash = [pid for pid in members if pid in used]
        if clash:
            raise RimForgeError(
                ErrorCode.INVALID_ARGUMENT,
                f"这些模组已在其他联锁里：{', '.join(clash)}",
            )
        item = Interlock(
            id=uuid.uuid4().hex[:12],
            name=clean_name,
            chain=members,
            created_at=_utc_now(),
        )
        items.append(item)
        self._save(items)
        return item

    def remove(self, interlock_id: str) -> bool:
        items = self._load()
        kept = [item for item in items if item.id != interlock_id]
        if len(kept) == len(items):
            return False
        self._save(kept)
        return True

    def for_mod(self, package_id: str) -> Interlock | None:
        lowered = package_id.lower()
        for item in self._load():
            if lowered in item.chain:
                return item
        return None

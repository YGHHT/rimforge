"""Named mod groups: a reusable subset of the active list."""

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
class ModGroup:
    id: str
    name: str
    ids: list[str] = field(default_factory=list)
    created_at: str = ""

    def to_public(self) -> dict[str, object]:
        return {
            "id": self.id,
            "name": self.name,
            "ids": list(self.ids),
            "count": len(self.ids),
            "created_at": self.created_at,
        }


class GroupStore:
    """JSON-backed group store with atomic writes."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def _load(self) -> builtins.list[ModGroup]:
        if not self.path.exists():
            return []
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        groups = []
        for item in raw.get("groups", []):
            try:
                groups.append(ModGroup(**item))
            except TypeError:
                continue
        return groups

    def _save(self, groups: builtins.list[ModGroup]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"groups": [asdict(group) for group in groups]}
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def list(self) -> builtins.list[ModGroup]:
        return self._load()

    def create(self, name: str, ids: builtins.list[str]) -> ModGroup:
        clean = name.strip()
        if not clean:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "group name is required")
        groups = self._load()
        group = ModGroup(
            id=uuid.uuid4().hex[:12],
            name=clean,
            ids=[str(pid) for pid in ids],
            created_at=_utc_now(),
        )
        groups.append(group)
        self._save(groups)
        return group

    def remove(self, group_id: str) -> bool:
        groups = self._load()
        kept = [group for group in groups if group.id != group_id]
        if len(kept) == len(groups):
            return False
        self._save(kept)
        return True

    def update_ids(self, group_id: str, ids: builtins.list[str]) -> bool:
        groups = self._load()
        for group in groups:
            if group.id == group_id:
                group.ids = [str(pid) for pid in ids]
                self._save(groups)
                return True
        return False

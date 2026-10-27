"""Locally packaged mod collections.

A collection is a user-curated list of mods stored in RimForge itself; it is
independent from saving a load order (``ModsConfig.xml``) and can be exported
as a portable ``.rfcollection.json`` file.
"""

from __future__ import annotations

import builtins
import json
import re
import uuid
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from ..core.errors import ErrorCode, RimForgeError

SCHEMA = "rimforge.collection/v1"


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    return cleaned[:60] or "collection"


@dataclass(slots=True)
class CollectionMod:
    package_id: str
    name: str = ""
    source: str = ""
    workshop_id: str = ""
    version: str = ""


@dataclass(slots=True)
class Collection:
    id: str
    name: str
    description: str = ""
    created_at: str = ""
    mods: list[CollectionMod] = field(default_factory=list)

    def to_public(self) -> dict[str, object]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "created_at": self.created_at,
            "count": len(self.mods),
            "mods": [asdict(mod) for mod in self.mods],
        }

    def to_payload(self) -> dict[str, object]:
        return {
            "schema": SCHEMA,
            "name": self.name,
            "description": self.description,
            "created_at": self.created_at,
            "mods": [asdict(mod) for mod in self.mods],
        }


class CollectionStore:
    """JSON-backed collection store with atomic writes."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def _load(self) -> builtins.list[Collection]:
        if not self.path.exists():
            return []
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        collections = []
        for item in raw.get("collections", []):
            try:
                mods = [CollectionMod(**mod) for mod in item.pop("mods", [])]
                collections.append(Collection(mods=mods, **item))
            except TypeError:
                continue
        return collections

    def _save(self, collections: builtins.list[Collection]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"collections": [asdict(collection) for collection in collections]}
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def list(self) -> builtins.list[Collection]:
        return self._load()

    def get(self, collection_id: str) -> Collection | None:
        return next((item for item in self._load() if item.id == collection_id), None)

    def create(self, name: str, description: str, mods: builtins.list[CollectionMod]) -> Collection:
        clean = name.strip()
        if not clean:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "collection name is required")
        collections = self._load()
        collection = Collection(
            id=uuid.uuid4().hex[:12],
            name=clean,
            description=description.strip(),
            created_at=_utc_now(),
            mods=list(mods),
        )
        collections.append(collection)
        self._save(collections)
        return collection

    def remove(self, collection_id: str) -> bool:
        collections = self._load()
        kept = [item for item in collections if item.id != collection_id]
        if len(kept) == len(collections):
            return False
        self._save(kept)
        return True

    def import_payload(self, payload: dict[str, object]) -> Collection:
        """Validate and store an exported collection payload."""
        if not isinstance(payload, dict):
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "collection payload must be an object")
        schema = str(payload.get("schema") or "")
        if schema and schema != SCHEMA:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"unsupported collection schema: {schema}")
        name = str(payload.get("name") or "").strip()
        if not name:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "collection name is required")
        mods: list[CollectionMod] = []
        raw_mods = payload.get("mods")
        for item in (raw_mods if isinstance(raw_mods, list) else []):
            if not isinstance(item, dict):
                continue
            package_id = str(item.get("package_id") or item.get("packageId") or "").strip()
            if not package_id:
                continue
            mods.append(
                CollectionMod(
                    package_id=package_id,
                    name=str(item.get("name") or ""),
                    source=str(item.get("source") or ""),
                    workshop_id=str(item.get("workshop_id") or item.get("workshopId") or ""),
                    version=str(item.get("version") or ""),
                )
            )
        if not mods:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "collection contains no mods")
        return self.create(name, str(payload.get("description") or ""), mods)

    def export_path(self, export_dir: Path, collection: Collection) -> Path:
        export_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{_safe_filename(collection.name)}-{collection.id}.rfcollection.json"
        path = export_dir / filename
        path.write_text(
            json.dumps(collection.to_payload(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return path

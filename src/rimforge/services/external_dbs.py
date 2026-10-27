"""External community ZIP databases (RimSort database family).

One generic downloader serves the whole family: Steam Workshop Database,
Use This Instead, No Version Warning and RimWorld Versions — each is a GitHub
repo ZIP with a JSON document keyed by packageId. Downloads land under
``data/dbs/<name>/`` with expiry metadata, mirroring RulesDbService.
"""

from __future__ import annotations

import io
import json
import time
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..core.errors import ErrorCode, RimForgeError

_EXPIRY_SECONDS = 7 * 24 * 3600

DATABASES: dict[str, str] = {
    "workshop_db": "https://github.com/RimSort/Steam-Workshop-Database/archive/refs/heads/main.zip",
    "use_this_instead": "https://github.com/RimSort/Use-This-Instead-Database/archive/refs/heads/main.zip",
    "no_version_warning": "https://github.com/RimSort/No-Version-Warning-Database/archive/refs/heads/main.zip",
    "rimworld_versions": "https://github.com/RimSort/RimWorld-Versions-Database/archive/refs/heads/main.zip",
}


@dataclass(slots=True)
class ExternalDbStatus:
    name: str
    installed: bool
    entry_count: int
    updated_at: float | None
    url: str
    stale: bool

    def to_public(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "installed": self.installed,
            "entry_count": self.entry_count,
            "updated_at": self.updated_at,
            "url": self.url,
            "stale": self.stale,
        }


class ExternalZipDb:
    """Download / parse / serve one packageId-keyed ZIP database."""

    def __init__(self, name: str, url: str, data_root: Path) -> None:
        self.name = name
        self.url = url
        self._dir = data_root / "dbs" / name
        self._data_path = self._dir / "data.json"
        self._meta_path = self._dir / "meta.json"
        self._cache: dict[str, Any] | None = None

    def status(self) -> ExternalDbStatus:
        meta = self._read_meta()
        entries = 0
        if self._data_path.exists():
            entries = len(self.load())
        updated = meta.get("updated_at")
        return ExternalDbStatus(
            name=self.name,
            installed=self._data_path.exists(),
            entry_count=entries,
            updated_at=float(updated) if isinstance(updated, (int, float)) else None,
            url=str(meta.get("url") or self.url),
            stale=bool(meta.get("expires_at") and time.time() > float(meta["expires_at"])),
        )

    def load(self) -> dict[str, Any]:
        """Return the raw document keyed by lower-case package id."""
        if self._cache is not None:
            return self._cache
        if not self._data_path.exists():
            return {}
        try:
            payload = json.loads(self._data_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        payload = payload.get("database", payload) if isinstance(payload, dict) else {}
        cache: dict[str, Any] = {
            str(key).lower(): value for key, value in payload.items() if isinstance(value, dict)
        }
        self._cache = cache
        return cache

    def entries_for(self, package_id: str) -> dict[str, Any]:
        entry: dict[str, Any] = self.load().get(package_id.strip().lower(), {})
        return entry

    def needs_update(self) -> bool:
        status = self.status()
        return not status.installed or status.stale

    def update(self, *, timeout: float = 60.0) -> ExternalDbStatus:
        try:
            with urllib.request.urlopen(self.url, timeout=timeout) as response:
                data = response.read()
        except (OSError, ValueError) as exc:
            raise RimForgeError(ErrorCode.IO_ERROR, f"{self.name} download failed: {exc}") from exc
        payload = self._extract(data)
        self._install(payload)
        return self.status()

    def _extract(self, data: bytes) -> dict[str, Any]:
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                for name in archive.namelist():
                    if not name.lower().endswith(".json"):
                        continue
                    try:
                        parsed = json.loads(archive.read(name).decode("utf-8"))
                    except ValueError:
                        continue
                    if isinstance(parsed, dict) and ("database" in parsed or self._looks_like_db(parsed)):
                        return parsed
        except zipfile.BadZipFile as exc:
            raise RimForgeError(ErrorCode.IO_ERROR, f"{self.name} zip invalid: {exc}") from exc
        raise RimForgeError(ErrorCode.NOT_FOUND, f"{self.name}: no database document in archive")

    @staticmethod
    def _looks_like_db(payload: dict[str, Any]) -> bool:
        sample = next(iter(payload.values()), None)
        return isinstance(sample, dict)

    def _install(self, payload: dict[str, Any]) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        self._data_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        now = time.time()
        self._meta_path.write_text(
            json.dumps({"url": self.url, "updated_at": now, "expires_at": now + _EXPIRY_SECONDS}),
            encoding="utf-8",
        )
        self._cache = None

    def _read_meta(self) -> dict[str, Any]:
        if not self._meta_path.exists():
            return {}
        try:
            meta = json.loads(self._meta_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return meta if isinstance(meta, dict) else {}


class ExternalDbManager:
    """All external ZIP databases by name."""

    def __init__(self, data_root: Path) -> None:
        self._dbs = {
            name: ExternalZipDb(name, url, data_root) for name, url in DATABASES.items()
        }

    def get(self, name: str) -> ExternalZipDb:
        db = self._dbs.get(name)
        if db is None:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"unknown database: {name}")
        return db

    def status_all(self) -> list[dict[str, Any]]:
        return [db.status().to_public() for db in self._dbs.values()]

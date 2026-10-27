"""External community rules database (RimSort Community-Rules-Database format).

The DB ships as a ZIP of a JSON document keyed by packageId. RimForge downloads
it from a configurable URL (default: the RimSort community repo), unpacks it
under ``data/dbs/community_rules/`` and tracks expiry so the app can refresh it
on startup. Format compatibility means the community-maintained rule set is
usable with zero local curation.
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
from ..core.models import ModRule

DEFAULT_RULES_URL = (
    "https://github.com/RimSort/Community-Rules-Database/archive/refs/heads/main.zip"
)
DB_DIR_NAME = "dbs"
RULES_DIR_NAME = "community_rules"
META_FILE = "meta.json"
RULES_FILE = "rules.json"

_EXPIRY_SECONDS = 7 * 24 * 3600


@dataclass(slots=True)
class RulesDbStatus:
    installed: bool
    entry_count: int
    updated_at: float | None
    expires_at: float | None
    url: str
    stale: bool

    def to_public(self) -> dict[str, object]:
        return {
            "installed": self.installed,
            "entry_count": self.entry_count,
            "updated_at": self.updated_at,
            "expires_at": self.expires_at,
            "url": self.url,
            "stale": self.stale,
        }


class RulesDbService:
    """Download / parse / serve the external community rules database."""

    def __init__(self, data_root: Path, url: str = DEFAULT_RULES_URL) -> None:
        self.url = url
        self._dir = data_root / DB_DIR_NAME / RULES_DIR_NAME
        self._rules_path = self._dir / RULES_FILE
        self._meta_path = self._dir / META_FILE
        self._cache: dict[str, list[ModRule]] | None = None

    # ---- queries ----

    def status(self) -> RulesDbStatus:
        meta = self._read_meta()
        entries = len(self.load()) if self._rules_path.exists() else 0
        raw_updated = meta.get("updated_at")
        raw_expires = meta.get("expires_at")
        updated = float(raw_updated) if isinstance(raw_updated, (int, float)) else None
        expires = float(raw_expires) if isinstance(raw_expires, (int, float)) else None
        return RulesDbStatus(
            installed=self._rules_path.exists(),
            entry_count=entries,
            updated_at=updated,
            expires_at=expires,
            url=str(meta.get("url") or self.url),
            stale=bool(expires and time.time() > expires),
        )

    def load(self) -> dict[str, list[ModRule]]:
        """Return parsed rules keyed by lower-case package id."""
        if self._cache is not None:
            return self._cache
        if not self._rules_path.exists():
            return {}
        try:
            payload = json.loads(self._rules_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        from ..core.rules import parse_community_rules

        try:
            self._cache = parse_community_rules(payload)
        except RimForgeError:
            self._cache = {}
        return self._cache

    def rules_for(self, package_id: str) -> list[ModRule]:
        return self.load().get(package_id.strip().lower(), [])

    def needs_update(self) -> bool:
        status = self.status()
        return not status.installed or status.stale

    # ---- mutation ----

    def update(self, *, timeout: float = 30.0) -> dict[str, Any]:
        """Download and install the DB; returns a public status payload."""
        try:
            with urllib.request.urlopen(self.url, timeout=timeout) as response:
                data = response.read()
        except (OSError, ValueError) as exc:
            raise RimForgeError(
                ErrorCode.IO_ERROR, f"community rules download failed: {exc}"
            ) from exc
        payload = self._extract_rules(data)
        parsed = self._install(payload)
        return self.status().to_public() | {"entries_parsed": len(parsed)}

    def _extract_rules(self, data: bytes) -> dict[str, object]:
        """Find the first JSON document inside the ZIP that looks like rules."""
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                for name in archive.namelist():
                    if not name.lower().endswith(".json"):
                        continue
                    candidate = archive.read(name)
                    try:
                        parsed = json.loads(candidate.decode("utf-8"))
                    except ValueError:
                        continue
                    if isinstance(parsed, dict) and (
                        "rules" in parsed or self._looks_like_rules(parsed)
                    ):
                        return parsed
        except zipfile.BadZipFile as exc:
            raise RimForgeError(ErrorCode.IO_ERROR, f"community rules zip invalid: {exc}") from exc
        raise RimForgeError(ErrorCode.NOT_FOUND, "no rules document found in archive")

    @staticmethod
    def _looks_like_rules(payload: dict[str, object]) -> bool:
        sample = next(iter(payload.values()), None)
        return isinstance(sample, dict) and any(
            key in sample for key in ("loadAfter", "loadBefore", "incompatibleWith")
        )

    def _install(self, payload: dict[str, object]) -> dict[str, list[ModRule]]:
        self._dir.mkdir(parents=True, exist_ok=True)
        self._rules_path.write_text(
            json.dumps(payload, ensure_ascii=False), encoding="utf-8"
        )
        now = time.time()
        self._meta_path.write_text(
            json.dumps(
                {
                    "url": self.url,
                    "updated_at": now,
                    "expires_at": now + _EXPIRY_SECONDS,
                }
            ),
            encoding="utf-8",
        )
        self._cache = None
        return self.load()

    def _read_meta(self) -> dict[str, object]:
        if not self._meta_path.exists():
            return {}
        try:
            meta = json.loads(self._meta_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return meta if isinstance(meta, dict) else {}

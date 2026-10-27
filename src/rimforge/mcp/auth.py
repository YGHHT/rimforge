"""Per-client pairing keys for MCP access."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import uuid
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..core.errors import ErrorCode, RimForgeError

SCOPES_READ: frozenset[str] = frozenset({"read"})
SCOPES_READ_WRITE: frozenset[str] = frozenset({"read", "write"})

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_KEY_BYTES = 32


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _hash_key(plaintext: str, salt: bytes) -> str:
    digest = hashlib.scrypt(
        plaintext.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_KEY_BYTES,
    )
    return digest.hex()


@dataclass(slots=True)
class ClientKey:
    """A stored client key. The plaintext key is never persisted."""

    id: str
    name: str
    salt: str
    key_hash: str
    scopes: list[str]
    created_at: str
    last_used_at: str | None = None
    revoked_at: str | None = None

    @property
    def active(self) -> bool:
        return self.revoked_at is None

    def allows(self, scope: str) -> bool:
        return self.active and scope in self.scopes

    def to_public(self) -> dict[str, Any]:
        """Return a redacted view for the UI."""
        return {
            "id": self.id,
            "name": self.name,
            "scopes": list(self.scopes),
            "created_at": self.created_at,
            "last_used_at": self.last_used_at,
            "revoked_at": self.revoked_at,
            "active": self.active,
        }


class KeyStore:
    """JSON-backed key store with scrypt hashing and atomic writes."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def _load(self) -> list[ClientKey]:
        if not self.path.exists():
            return []
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        return [ClientKey(**item) for item in raw.get("keys", [])]

    def _save(self, keys: list[ClientKey]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"keys": [asdict(key) for key in keys]}
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def create(
        self,
        name: str,
        scopes: frozenset[str] = SCOPES_READ,
        *,
        store: bool = True,
    ) -> tuple[ClientKey, str]:
        """Create a key and return (record, plaintext). Plaintext is shown once."""
        clean_name = name.strip()
        if not clean_name:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "client name is required")
        plaintext = "rfk_" + secrets.token_urlsafe(32)
        salt = secrets.token_bytes(16)
        key = ClientKey(
            id=uuid.uuid4().hex,
            name=clean_name,
            salt=salt.hex(),
            key_hash=_hash_key(plaintext, salt),
            scopes=sorted(scopes),
            created_at=_utc_now(),
        )
        if store:
            keys = self._load()
            keys.append(key)
            self._save(keys)
        return key, plaintext

    def verify(self, plaintext: str) -> ClientKey | None:
        """Return the matching active key, or None."""
        if not plaintext:
            return None
        for key in self._load():
            if not key.active:
                continue
            candidate = _hash_key(plaintext, bytes.fromhex(key.salt))
            if hmac.compare_digest(candidate, key.key_hash):
                key.last_used_at = _utc_now()
                keys = [key if item.id == key.id else item for item in self._load()]
                self._save(keys)
                return key
        return None

    def revoke(self, key_id: str) -> bool:
        """Mark a key as revoked."""
        keys = self._load()
        changed = False
        for key in keys:
            if key.id == key_id and key.active:
                key.revoked_at = _utc_now()
                changed = True
        if changed:
            self._save(keys)
        return changed

    def list(self) -> list[ClientKey]:
        return self._load()

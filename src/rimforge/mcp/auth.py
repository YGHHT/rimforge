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
# 可由客户端密钥持有的全部 scope。``admin`` 是预留层(应用/回滚/写规则),
# 只走 UI bridge,KeyStore 拒绝为它签发密钥。
ISSUABLE_SCOPES: frozenset[str] = SCOPES_READ_WRITE

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_KEY_BYTES = 32

# 已吊销密钥的保留期：给 UI 一段确认时间，过期后任何一次访问都会物理删除。
REVOKED_TTL_SECONDS = 60


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _revoked_age_seconds(iso: str, now: datetime) -> float:
    """Age of a revocation timestamp; unparseable values return negative and are kept."""
    try:
        revoked = datetime.fromisoformat(iso)
    except ValueError:
        return -1.0
    if revoked.tzinfo is None:
        revoked = revoked.replace(tzinfo=UTC)
    return (now - revoked).total_seconds()


def _purge_expired(keys: list[ClientKey], now: datetime) -> tuple[list[ClientKey], bool]:
    kept: list[ClientKey] = []
    changed = False
    for key in keys:
        if key.revoked_at is not None and _revoked_age_seconds(key.revoked_at, now) >= REVOKED_TTL_SECONDS:
            changed = True
            continue
        kept.append(key)
    return kept, changed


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
    """A stored client key.

    plaintext 随记录落盘(本机数据目录,与 settings/ModsConfig 同一信任域):
    UI 列表随时可复制重发,互通不再断在「原文丢失只能吊销重建」。verify() 仍走
    scrypt 哈希比对,并在成功验证时给旧格式(无明文)密钥自愈回填。
    """

    id: str
    name: str
    salt: str
    key_hash: str
    scopes: list[str]
    created_at: str
    plaintext: str = ""
    last_used_at: str | None = None
    revoked_at: str | None = None

    @property
    def active(self) -> bool:
        return self.revoked_at is None

    def allows(self, scope: str) -> bool:
        return self.active and scope in self.scopes

    def to_public(self) -> dict[str, Any]:
        """Return the UI view, including the persisted plaintext for re-copy."""
        return {
            "id": self.id,
            "name": self.name,
            "scopes": list(self.scopes),
            "created_at": self.created_at,
            "last_used_at": self.last_used_at,
            "revoked_at": self.revoked_at,
            "active": self.active,
            "plaintext": self.plaintext,
        }


class KeyStore:
    """JSON-backed key store with scrypt hashing and atomic writes."""

    def __init__(self, path: Path) -> None:
        self.path = path
        # True = 明文随记录落盘,UI 可随时重发;False = 只显示一次(安全默认)。
        # Bridge 按 settings.mcp_keep_plaintext 覆盖;CLI 直接构造时保持兼容。
        self.keep_plaintext = True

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

    def _purged(self) -> list[ClientKey]:
        """Load keys, dropping revoked entries past the TTL; persists the cleanup."""
        keys = self._load()
        kept, changed = _purge_expired(keys, datetime.now(UTC))
        if changed:
            self._save(kept)
        return kept

    def create(
        self,
        name: str,
        scopes: frozenset[str] = SCOPES_READ,
        *,
        store: bool = True,
    ) -> tuple[ClientKey, str]:
        """Create a key and return (record, plaintext).

        ``plaintext`` is always returned so the caller can show it once; the copy
        stored in the record is only kept when ``keep_plaintext`` is enabled.
        """
        clean_name = name.strip()
        if not clean_name:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "client name is required")
        unknown = set(scopes) - ISSUABLE_SCOPES
        if unknown:
            raise RimForgeError(
                ErrorCode.INVALID_ARGUMENT,
                f"scopes not issuable to MCP clients: {sorted(unknown)}",
            )
        plaintext = "rfk_" + secrets.token_urlsafe(32)
        salt = secrets.token_bytes(16)
        key = ClientKey(
            id=uuid.uuid4().hex,
            name=clean_name,
            salt=salt.hex(),
            key_hash=_hash_key(plaintext, salt),
            scopes=sorted(scopes),
            created_at=_utc_now(),
            plaintext=plaintext if self.keep_plaintext else "",
        )
        if store:
            keys = self._purged()
            keys.append(key)
            self._save(keys)
        return key, plaintext

    def verify(self, plaintext: str) -> ClientKey | None:
        """Return the matching active key, or None; backfills legacy plaintext on match."""
        if not plaintext:
            return None
        for key in self._purged():
            if not key.active:
                continue
            candidate = _hash_key(plaintext, bytes.fromhex(key.salt))
            if hmac.compare_digest(candidate, key.key_hash):
                key.last_used_at = _utc_now()
                if self.keep_plaintext and key.plaintext != plaintext:
                    key.plaintext = plaintext
                keys = [key if item.id == key.id else item for item in self._purged()]
                self._save(keys)
                return key
        return None

    def revoke(self, key_id: str) -> bool:
        """Mark a key as revoked; it is physically deleted REVOKED_TTL_SECONDS later."""
        keys = self._purged()
        changed = False
        for key in keys:
            if key.id == key_id and key.active:
                key.revoked_at = _utc_now()
                changed = True
        if changed:
            self._save(keys)
        return changed

    def list(self) -> list[ClientKey]:
        return self._purged()

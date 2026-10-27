from __future__ import annotations

from pathlib import Path

from rimforge.mcp.auth import SCOPES_READ, SCOPES_READ_WRITE, KeyStore


def test_create_returns_plaintext_once(tmp_path: Path) -> None:
    store = KeyStore(tmp_path / "keys.json")
    record, plaintext = store.create("cursor", SCOPES_READ_WRITE)
    assert plaintext.startswith("rfk_")
    assert record.scopes == ["read", "write"]
    assert store.path.exists()
    assert plaintext not in store.path.read_text(encoding="utf-8")


def test_verify_active_key(tmp_path: Path) -> None:
    store = KeyStore(tmp_path / "keys.json")
    record, plaintext = store.create("cursor")
    matched = store.verify(plaintext)
    assert matched is not None
    assert matched.id == record.id
    assert matched.last_used_at is not None


def test_verify_wrong_key(tmp_path: Path) -> None:
    store = KeyStore(tmp_path / "keys.json")
    store.create("cursor")
    assert store.verify("rfk_wrong") is None


def test_revoke(tmp_path: Path) -> None:
    store = KeyStore(tmp_path / "keys.json")
    record, plaintext = store.create("cursor")
    assert store.revoke(record.id) is True
    assert store.verify(plaintext) is None
    assert store.revoke(record.id) is False


def test_scope_helpers() -> None:
    store = KeyStore(Path("unused.json"))
    record, _ = store.create("readonly", SCOPES_READ, store=False)
    assert record.allows("read")
    assert not record.allows("write")

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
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


def test_revoked_key_purged_after_ttl(tmp_path: Path) -> None:
    store = KeyStore(tmp_path / "keys.json")
    record, plaintext = store.create("cursor")
    store.revoke(record.id)
    # 保留期内仍出现在列表（供 UI 确认），但 verify 已拒绝
    assert [key.id for key in store.list()] == [record.id]
    assert store.verify(plaintext) is None

    # 把 revoked_at 回拨到 TTL 之外：任意一次访问都应物理删除并落盘
    expired = (datetime.now(UTC) - timedelta(seconds=61)).isoformat(timespec="seconds")
    raw = json.loads(store.path.read_text(encoding="utf-8"))
    raw["keys"][0]["revoked_at"] = expired
    store.path.write_text(json.dumps(raw), encoding="utf-8")

    assert store.list() == []
    assert store.list() == []
    assert "cursor" not in store.path.read_text(encoding="utf-8")


def test_revoked_key_unparseable_timestamp_kept(tmp_path: Path) -> None:
    store = KeyStore(tmp_path / "keys.json")
    record, _ = store.create("cursor")
    store.revoke(record.id)
    raw = json.loads(store.path.read_text(encoding="utf-8"))
    raw["keys"][0]["revoked_at"] = "not-a-date"
    store.path.write_text(json.dumps(raw), encoding="utf-8")
    # 无法解析的时间戳不删除，避免误清数据
    assert [key.id for key in store.list()] == [record.id]

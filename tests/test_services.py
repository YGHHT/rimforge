"""Tests for the P5/P6 services: user rules, profiles, share codes, audit."""

from __future__ import annotations

import pytest

from rimforge.core.errors import RimForgeError
from rimforge.services.audit import AuditStore
from rimforge.services.groups import GroupStore
from rimforge.services.profiles import InstanceStore
from rimforge.services.share_code import decode as decode_share_code
from rimforge.services.share_code import encode as encode_share_code
from rimforge.services.user_rules import UserRulesStore


def test_user_rules_add_remove(tmp_path) -> None:
    store = UserRulesStore(tmp_path / "user_rules.json")
    store.add("UnlimitedHugs.HugsLib", "loadAfter", "brrainz.harmony")
    data = store.all()
    assert data["unlimitedhugs.hugslib"]["loadAfter"] == ["brrainz.harmony"]
    assert store.remove("unlimitedhugs.hugslib", "loadAfter", "brrainz.harmony")
    assert store.all() == {}


def test_user_rules_rejects_bad_type(tmp_path) -> None:
    store = UserRulesStore(tmp_path / "user_rules.json")
    with pytest.raises(RimForgeError):
        store.add("a.b", "forceLoadAfter", "c.d")


def test_share_code_roundtrip() -> None:
    ids = ["ludeon.rimworld.official", "brrainz.harmony", "unlimitedhugs.hugslib"]
    code = encode_share_code(ids)
    assert code.startswith("RC-")
    assert decode_share_code(code) == ids


def test_share_code_rejects_garbage() -> None:
    with pytest.raises(RimForgeError):
        decode_share_code("hello world")


def test_instance_store(tmp_path) -> None:
    store = InstanceStore(tmp_path / "profiles.json")
    default = store.ensure_default("默认环境", tmp_path / "ModsConfig.xml")
    assert store.ensure_default("默认环境", tmp_path / "ModsConfig.xml").id == default.id
    added = store.add("1.5 环境", r"C:\backup\ModsConfig.xml")
    assert [item.name for item in store.list()] == ["默认环境", "1.5 环境"]
    assert store.remove(added.id)
    assert len(store.list()) == 1


def test_group_store(tmp_path) -> None:
    store = GroupStore(tmp_path / "groups.json")
    group = store.create("生存整合", ["a.b", "c.d"])
    assert len(group.ids) == 2
    assert [item.name for item in store.list()] == ["生存整合"]
    assert store.update_ids(group.id, ["c.d"])
    assert store.list()[0].ids == ["c.d"]
    assert store.remove(group.id)
    assert store.list() == []
    with pytest.raises(RimForgeError):
        store.create("  ", [])


def test_audit_ring(tmp_path) -> None:
    import time

    store = AuditStore(tmp_path / "mcp_audit.json")
    for index in range(120):
        store.record("ping", f"client-{index}", time.perf_counter() - 0.001, True)
    recent = store.last(20)
    assert len(recent) == 20
    # 最近的一条在最前
    assert recent[0]["key"] == "client-119"
    assert all(item["ok"] for item in recent)

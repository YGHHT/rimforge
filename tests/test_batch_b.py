"""Batch B services: rules_db, user_data, formats, search, residue, conflicts, history, write tools."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from rimforge.core.errors import ErrorCode, RimForgeError
from rimforge.core.models import ModRule, RuleSource, RuleType
from rimforge.core.rules_conflicts import detect_rule_conflicts
from rimforge.services.error_history import ErrorHistoryStore
from rimforge.services.file_search import search_mod_content
from rimforge.services.load_order_formats import (
    detect_format,
    export_load_order,
    import_load_order,
)
from rimforge.services.residue import scan_residue
from rimforge.services.rules_db import RulesDbService
from rimforge.services.user_data import UserDataStore

# ---- log_setup ----


def test_log_setup_creates_file(tmp_path: Path) -> None:
    from rimforge.core.log_setup import setup_logging

    log_path = setup_logging(tmp_path, debug=False)
    import logging

    logging.getLogger("test.logger").info("hello rimforge")
    assert log_path.exists()
    assert "rimforge.log" in str(log_path)


# ---- rules_db ----


def _rules_zip_bytes(payload: dict) -> bytes:
    import io
    import zipfile

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("Community-Rules-Database-main/rules.json", json.dumps(payload))
    return buffer.getvalue()


def test_rules_db_install_and_load(tmp_path: Path) -> None:
    service = RulesDbService(tmp_path)
    payload = {
        "rules": {
            "author.moda": {"loadAfter": {"brrainz.harmony": {"comment": "core lib"}}},
            "author.modb": {"loadTop": {"value": True}},
        }
    }
    service._install(payload)
    rules = service.load()
    assert "author.moda" in rules
    kinds = {rule.rule_type for rule in rules["author.moda"]}
    assert RuleType.LOAD_AFTER in kinds
    assert service.rules_for("Author.ModA")
    status = service.status()
    assert status.installed and status.entry_count == 2 and not status.stale


def test_rules_db_extract_requires_rules_document(tmp_path: Path) -> None:
    service = RulesDbService(tmp_path)
    with pytest.raises(RimForgeError):
        service._extract_rules(_rules_zip_bytes({"unrelated": 1}))
    parsed = service._extract_rules(_rules_zip_bytes({"author.x": {"loadAfter": {"a.b": {}}}}))
    assert "author.x" in parsed


# ---- user_data ----


def test_user_data_roundtrip(tmp_path: Path) -> None:
    store = UserDataStore(tmp_path / "user_data.json")
    record = store.update("Author.ModA", {"alias": "HugsLib", "tags": ["library", "core"], "note": "前置"})
    assert record["alias"] == "HugsLib"
    assert store.get("author.moda")["tags"] == ["library", "core"]
    store.update("author.moda", {"tags": []})
    assert "tags" not in store.get("author.moda")
    with pytest.raises(ValueError):
        store.update("author.moda", {"bogus": "x"})
    assert store.remove("author.moda")
    assert store.get("author.moda") == {}


# ---- load order formats ----


def test_modlist_xml_roundtrip() -> None:
    ids = ["a.b", "c.d"]
    text = export_load_order("modlist_xml", ids)
    assert "<ModsConfigData>" in text
    assert import_load_order("modlist_xml", text) == ids
    assert detect_format(text) == "modlist_xml"


def test_all_six_formats_roundtrip() -> None:
    ids = ["author.moda", "author.modb"]
    for fmt in ("modlist_xml", "rimpy_xml", "rimsort_json", "workshop_ids", "text"):
        assert import_load_order(fmt, export_load_order(fmt, ids)) == ids
    code = export_load_order("share_code", ids)
    assert code.startswith("RC-")
    assert import_load_order("share_code", code) == ids
    assert detect_format('{"activeMods": {"ids": ["a.b"]}}') == "rimsort_json"
    assert detect_format("RC-abc") == "share_code"
    assert detect_format("<loadOrder/>") == "rimpy_xml"


# ---- file search ----


def test_search_mod_content(tmp_path: Path) -> None:
    mod_a = tmp_path / "ModA"
    (mod_a / "Defs").mkdir(parents=True)
    (mod_a / "Defs" / "Things.xml").write_text("<Defs><Thing>helicopter</Thing></Defs>", encoding="utf-8")
    (mod_a / "Textures").mkdir()
    (mod_a / "Textures" / "logo.png").write_bytes(b"\x89PNG")
    outcome = search_mod_content({"author.moda": mod_a}, "helicopter")
    assert outcome.hits and outcome.hits[0].package_id == "author.moda"
    assert outcome.hits[0].file.endswith("Things.xml")
    empty = search_mod_content({"author.moda": mod_a}, "不存在的东西")
    assert not empty.hits


# ---- residue ----


def test_scan_residue_categories(tmp_path: Path) -> None:
    mods_dir = tmp_path / "Mods"
    good = mods_dir / "GoodMod" / "About"
    good.mkdir(parents=True)
    (good / "About.xml").write_text(
        "<ModData><name>G</name><packageId>author.good</packageId></ModData>", encoding="utf-8"
    )
    orphan = mods_dir / "OrphanJunk"
    orphan.mkdir()
    workshop_dir = tmp_path / "Workshop"
    dup = workshop_dir / "123456" / "About"
    dup.mkdir(parents=True)
    (dup / "About.xml").write_text(
        "<ModData><name>G</name><packageId>Author.Good</packageId></ModData>", encoding="utf-8"
    )
    report = scan_residue(mods_dir, workshop_dir)
    assert len(report.orphans) == 1 and "OrphanJunk" in report.orphans[0].path
    assert len(report.coexisting) == 2  # local + workshop copies of author.good


# ---- rule conflicts ----


def test_detect_cycle_and_mutual_incompatible() -> None:
    def rule(owner: str, kind: RuleType, target: str) -> ModRule:
        return ModRule(target_id=target, rule_type=kind, source=RuleSource.USER)

    graph = {
        "a.x": [rule("a.x", RuleType.LOAD_AFTER, "b.y")],
        "b.y": [rule("b.y", RuleType.LOAD_AFTER, "a.x")],
        "c.z": [rule("c.z", RuleType.INCOMPATIBLE, "d.w")],
        "d.w": [rule("d.w", RuleType.INCOMPATIBLE, "c.z")],
    }
    issues = detect_rule_conflicts(graph)
    kinds = {issue.type for issue in issues}
    assert "rule_cycle" in kinds
    assert "mutual_incompatible" in kinds


# ---- error history ----


def test_error_history_aggregate(tmp_path: Path) -> None:
    store = ErrorHistoryStore(tmp_path / "error_history.jsonl")
    store.record(["author.moda", "author.modb"], "xml_error")
    store.record(["author.moda"], "dll_stack_frame")
    agg = store.aggregate()
    assert agg["events"] == 2
    assert agg["by_mod"]["author.moda"] == 2
    assert agg["by_pattern"]["xml_error"] == 1
    store.clear()
    assert store.aggregate()["events"] == 0


# ---- write tools: add_user_rules / remove_user_rules ----


def _mods_config(tmp_path: Path) -> Path:
    config = tmp_path / "ModsConfig.xml"
    config.write_text(
        '<?xml version="1.0" encoding="utf-8"?><ModsConfigData><version>1.6</version>'
        "<activeMods></activeMods></ModsConfigData>",
        encoding="utf-8",
    )
    return config


def _write_registry(tmp_path: Path):
    from rimforge.core.models import Mod, ModSource
    from rimforge.services.load_order import LoadOrderStore
    from rimforge.services.snapshots import SnapshotService
    from rimforge.services.user_rules import UserRulesStore
    from rimforge.tools.registry import ToolRegistry
    from rimforge.tools.write import WriteContext, register_write_tools

    mods = {"author.moda": Mod(package_id="author.moda", name="A", source=ModSource.LOCAL)}
    context = WriteContext(
        mods=mods,
        store=LoadOrderStore(_mods_config(tmp_path)),
        snapshots=SnapshotService(tmp_path / "backups"),
        rules_store=UserRulesStore(tmp_path / "user_rules.json"),
    )
    registry = ToolRegistry()
    register_write_tools(registry, context)
    return registry


def test_add_user_rules_requires_confirm(tmp_path: Path) -> None:
    from rimforge.tools.registry import ToolScope

    registry = _write_registry(tmp_path)
    args = {"constraints": [{"package_id": "author.moda", "loadAfter": ["brrainz.harmony"]}]}
    with pytest.raises(RimForgeError) as excinfo:
        registry.call("add_user_rules", args, granted_scopes=frozenset({ToolScope.READ, ToolScope.WRITE}))
    assert excinfo.value.to_envelope().code == ErrorCode.TOOL_NEEDS_CONFIRMATION


def test_add_and_remove_user_rules(tmp_path: Path) -> None:
    from rimforge.tools.registry import ToolScope

    scopes = frozenset({ToolScope.READ, ToolScope.WRITE})
    registry = _write_registry(tmp_path)
    args = {
        "constraints": [
            {"package_id": "author.moda", "loadAfter": ["brrainz.harmony"]},
            {"package_id": "ghost.mod", "loadBefore": ["x.y"]},
        ],
        "confirm": True,
    }
    result = registry.call("add_user_rules", args, granted_scopes=scopes)
    assert result["applied"] == 2
    assert result["rules"]["author.moda"]["loadAfter"] == ["brrainz.harmony"]
    assert any("ghost.mod" in warning for warning in result["warnings"])

    removed = registry.call(
        "remove_user_rules",
        {"constraints": [{"package_id": "author.moda", "loadAfter": ["brrainz.harmony"]}], "confirm": True},
        granted_scopes=scopes,
    )
    assert removed["removed"] == 1
    assert "author.moda" not in removed["rules"]

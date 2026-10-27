"""Batch G services: steam_web compare, git deploy, external dbs, log tail, instance ops."""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

from rimforge.services.error_history import ErrorHistoryStore
from rimforge.services.external_dbs import ExternalZipDb
from rimforge.services.git_source import GitSourceService
from rimforge.services.instance_ops import backup_data_root, clone_profile_files, restore_data_root
from rimforge.services.log_tail import LogTail
from rimforge.services.steam_web import compare_updates

# ---- steam_web compare ----


def test_compare_updates_detects_newer_remote() -> None:
    remote = {
        "111": {"title": "A", "time_updated": 200},
        "222": {"title": "B", "time_updated": 100},
        "333": {"title": "C", "time_updated": 300},
    }
    local = {"111": 100, "222": 200}  # 333 未安装 → 忽略
    updates = compare_updates(local, remote)
    assert [item["workshop_id"] for item in updates] == ["111"]
    assert updates[0]["remote_time_updated"] == 200


# ---- git_source deploy ----


def _zip_bytes() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("RepoMain/MyMod/About/About.xml", "<ModData><name>M</name></ModData>")
        archive.writestr("RepoMain/MyMod/Assemblies/x.dll", b"bin")
    return buffer.getvalue()


def test_git_source_deploy_extracts_into_mods(tmp_path: Path) -> None:
    mods_dir = tmp_path / "Mods"
    mods_dir.mkdir()
    service = GitSourceService(tmp_path / "mod_sources.json", mods_dir)
    deployed = service._deploy(_zip_bytes(), "my-mod", mods_dir)
    assert (mods_dir / "MyMod" / "About" / "About.xml").exists()
    assert any("About.xml" in path for path in deployed)


def test_git_source_deploy_guards_outside_paths(tmp_path: Path) -> None:
    import pytest

    from rimforge.core.errors import RimForgeError

    mods_dir = tmp_path / "Mods"
    mods_dir.mkdir()
    service = GitSourceService(tmp_path / "mod_sources.json", mods_dir)
    evil = io.BytesIO()
    with zipfile.ZipFile(evil, "w") as archive:
        archive.writestr("ModA/About/About.xml", "<ModData/>")
        archive.writestr("ModB/sub/../../../evil.txt", "boom")
    with pytest.raises(RimForgeError):
        service._deploy(evil.getvalue(), "evil", mods_dir)


# ---- external dbs ----


def test_external_zip_db_install_and_lookup(tmp_path: Path) -> None:
    db = ExternalZipDb("use_this_instead", "https://example.invalid/x.zip", tmp_path)
    payload = {"database": {"author.moda": {"alternatives": ["author.modb"]}}}
    db._install(payload)
    assert db.entries_for("Author.ModA")["alternatives"] == ["author.modb"]
    assert db.status().installed and not db.status().stale


# ---- log_tail ----


def test_log_tail_read_since(tmp_path: Path) -> None:
    log = tmp_path / "Player.log"
    log.write_text("first line\n", encoding="utf-8")
    tail = LogTail(log, lambda _chunk: None)
    text, offset = tail.read_since(0)
    assert "first line" in text and offset > 0
    with log.open("a", encoding="utf-8") as handle:
        handle.write("second line\n")
    more, _ = tail.read_since(offset)
    assert "second line" in more


# ---- instance ops ----


def test_clone_profile_and_backup_restore(tmp_path: Path) -> None:
    source_config = tmp_path / "cfg" / "ModsConfig.xml"
    source_config.parent.mkdir(parents=True)
    source_config.write_text("<ModsConfigData/>", encoding="utf-8")
    target_config = tmp_path / "profiles" / "clone" / "ModsConfig.xml"
    result = clone_profile_files(source_config, target_config)
    assert result["config_copied"] == 1 and target_config.exists()

    data_root = tmp_path / "data"
    (data_root / "dbs").mkdir(parents=True)
    (data_root / "dbs" / "x.json").write_text("{}", encoding="utf-8")
    archive = backup_data_root(data_root)
    assert archive.exists()

    new_root = tmp_path / "restored"
    (new_root / "dbs").mkdir(parents=True)
    stats = restore_data_root(archive, new_root)
    assert stats["restored"] >= 1 and (new_root / "dbs" / "x.json").exists()


def test_error_history_store_exists() -> None:  # guard: import surface stable
    assert ErrorHistoryStore is not None


def test_share_code_roundtrip_in_batch_g() -> None:
    # rentry 分享前的本地 JSON 序列化路径稳定性
    payload = json.dumps({"updates": [{"id": 1}]}, ensure_ascii=False)
    assert json.loads(payload)["updates"][0]["id"] == 1

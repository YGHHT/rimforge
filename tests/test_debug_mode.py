"""Debug mode toggle: normal run + all debug content overlaid (docs/debug-mode.md)."""

from __future__ import annotations

import pytest

from rimforge.api import bridge as bridge_mod


@pytest.fixture(autouse=True)
def _isolated_from_local_game(monkeypatch):
    """测试机可能装了 RimWorld：默认强制无游戏初始化，需要真实检测的用例传 overrides。"""
    real_detect = bridge_mod.detect_game_paths
    monkeypatch.setattr(
        bridge_mod,
        "detect_game_paths",
        lambda overrides=None: real_detect(overrides) if overrides else None,
    )


def _make_game(tmp_path):
    game = tmp_path / "steamapps" / "common" / "RimWorld"
    (game / "Mods").mkdir(parents=True)
    (game / "Data").mkdir()
    mod = game / "Mods" / "TestMod"
    (mod / "About").mkdir(parents=True)
    (mod / "About" / "About.xml").write_text(
        "<ModData><name>Test Mod</name><packageId>test.mod</packageId><author>x</author></ModData>",
        encoding="utf-8",
    )
    return game


def _write_debug_log(root, name="dropped.log", text="XML error: dropped line"):
    folder = root / "data" / "debug"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(text, encoding="utf-8")
    return folder / name


def test_debug_mode_off_keeps_empty_state(tmp_path) -> None:
    bridge = bridge_mod.Bridge(data_root=tmp_path)
    assert bridge.mode == "debug"
    assert bridge.log_files == {}


def test_debug_mode_on_imports_external_folder(tmp_path) -> None:
    _write_debug_log(tmp_path)
    bridge = bridge_mod.Bridge(data_root=tmp_path)

    res = bridge.set_debug_mode(True)
    assert res["ok"] and res["debug"] is True
    assert "dropped.log" in bridge.log_files
    assert "XML error" in bridge.log_files["dropped.log"]
    assert bridge.get_setting("debug") is True


def test_debug_mode_never_injects_builtin_log(tmp_path) -> None:
    """规则：调试日志只来自 data/debug/，无外部文件就是空状态，绝不写入演示日志。"""
    bridge = bridge_mod.Bridge(data_root=tmp_path)
    bridge.set_debug_mode(True)
    assert bridge.log_files == {}
    assert bridge.log_paths == {}


def test_debug_mode_off_removes_only_debug_logs(tmp_path) -> None:
    _write_debug_log(tmp_path)
    bridge = bridge_mod.Bridge(data_root=tmp_path)
    bridge.set_debug_mode(True)
    assert "dropped.log" in bridge.log_files

    bridge.set_debug_mode(False)
    assert "dropped.log" not in bridge.log_files
    assert bridge.log_files == {}
    assert bridge.get_setting("debug") is False


def test_debug_mode_overlays_real_run_without_detaching(tmp_path) -> None:
    """核心规则：调试模式包含真实游戏运行，唯一区别是叠加所有调试内容。"""
    game = _make_game(tmp_path)
    config = tmp_path / "cfg" / "ModsConfig.xml"
    config.parent.mkdir(parents=True)
    config.write_text(
        '<?xml version="1.0" encoding="utf-8"?>'
        "<ModsConfigData><version>1.6</version>"
        "<activeMods><li>test.mod</li></activeMods></ModsConfigData>",
        encoding="utf-8",
    )
    appdata = tmp_path / "appdata"
    _write_debug_log(appdata)

    bridge = bridge_mod.Bridge(data_root=appdata)
    assert bridge.apply_paths({"config_path": str(config), "game_dir": str(game)})["ok"]
    assert bridge.mode == "real"
    assert "test.mod" in bridge.mods

    assert bridge.set_debug_mode(True)["ok"]
    # 正常运行一切照常：不脱离游戏、不切换环境、不清空模组
    assert bridge.mode == "real"
    assert "test.mod" in bridge.mods
    assert bridge.active_ids == ["test.mod"]
    assert bridge.paths is not None
    # 唯一区别：叠加调试内容（外部日志）
    assert "dropped.log" in bridge.log_files
    assert bridge.get_setting("debug") is True

    assert bridge.set_debug_mode(False)["ok"]
    # 关闭仅移除调试内容，真实数据原样保留
    assert bridge.mode == "real"
    assert "test.mod" in bridge.mods
    assert "dropped.log" not in bridge.log_files


def test_debug_mode_survives_instance_switch(tmp_path) -> None:
    _write_debug_log(tmp_path)
    bridge = bridge_mod.Bridge(data_root=tmp_path)
    bridge.set_debug_mode(True)
    assert "dropped.log" in bridge.log_files

    instance = bridge.instances.ensure_default("调试环境", bridge.root / "data" / "ModsConfig.xml")
    bridge.switch_instance(instance.id)
    # 游戏未接入 → 空状态；外部调试日志随之重新并入
    assert bridge.mode == "debug"
    assert "dropped.log" in bridge.log_files

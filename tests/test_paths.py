"""Path detection overrides and real-mode switching."""

from __future__ import annotations

from rimforge.api import bridge as bridge_mod
from rimforge.services.game_paths import detect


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


def test_detect_uses_overrides(tmp_path) -> None:
    game = _make_game(tmp_path)
    config = tmp_path / "cfg" / "ModsConfig.xml"
    config.parent.mkdir(parents=True)
    config.write_text("<ModsConfigData/>", encoding="utf-8")
    paths = detect({"config_path": str(config), "game_dir": str(game)})
    assert paths is not None
    assert paths.found and paths.usable
    assert paths.game_dir == game
    assert paths.mods_dir == game / "Mods"


def test_detect_synthesizes_config_when_game_known(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    game = _make_game(tmp_path)
    paths = detect({"game_dir": str(game)})
    assert paths is not None
    assert paths.game_dir == game
    assert not paths.found  # 配置尚未创建
    assert paths.usable  # 但已可接入
    assert str(paths.config_path).endswith("ModsConfig.xml")


def test_apply_paths_switches_to_real_mode(tmp_path, monkeypatch) -> None:
    real_detect = bridge_mod.detect_game_paths

    def fake_detect(overrides=None):
        # 初始化时强制进入调试模式，避免读取本机真实安装
        return real_detect(overrides) if overrides else None

    monkeypatch.setattr(bridge_mod, "detect_game_paths", fake_detect)

    game = _make_game(tmp_path)
    config = tmp_path / "cfg" / "ModsConfig.xml"
    config.parent.mkdir(parents=True)
    config.write_text(
        '<?xml version="1.0" encoding="utf-8"?>'
        "<ModsConfigData><version>1.6</version>"
        "<activeMods><li>test.mod</li></activeMods></ModsConfigData>",
        encoding="utf-8",
    )

    bridge = bridge_mod.Bridge(data_root=tmp_path / "appdata")
    assert bridge.mode == "debug"

    result = bridge.apply_paths({"config_path": str(config), "game_dir": str(game)})
    assert result["ok"], result
    assert bridge.mode == "real"
    assert "test.mod" in bridge.mods
    assert bridge.active_ids == ["test.mod"]

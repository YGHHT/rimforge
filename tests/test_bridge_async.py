"""Bridge initialization must not block on the mod scan."""

from __future__ import annotations

import time

from rimforge.api import bridge as bridge_mod
from rimforge.services.game_paths import GamePaths


def test_init_does_not_block_on_scan(tmp_path, monkeypatch) -> None:
    config = tmp_path / "ModsConfig.xml"
    config.write_text(
        '<?xml version="1.0" encoding="utf-8"?>'
        "<ModsConfigData><version>1.6</version>"
        "<activeMods><li>a.b</li></activeMods></ModsConfigData>",
        encoding="utf-8",
    )
    paths = GamePaths(config_path=config, config_dir=tmp_path, log_dir=tmp_path)
    monkeypatch.setattr(bridge_mod, "detect_game_paths", lambda overrides=None: paths)

    def slow_scan(*args, **kwargs):
        time.sleep(0.4)
        return (
            {
                "a.b": {
                    "package_id": "a.b",
                    "name": "Mod A",
                    "author": "",
                    "version": "1.0",
                    "source": "local",
                    "dependencies": [],
                    "load_after": [],
                    "load_before": [],
                    "incompatible_with": [],
                    "path": None,
                }
            },
            [],
        )

    monkeypatch.setattr(bridge_mod, "scan_mods", slow_scan)

    started = time.perf_counter()
    bridge = bridge_mod.Bridge(data_root=tmp_path)
    elapsed = time.perf_counter() - started
    assert elapsed < 0.35, f"init blocked on scan for {elapsed:.2f}s"
    assert bridge.scan_state == "scanning"

    deadline = time.time() + 5
    while bridge.scan_state == "scanning" and time.time() < deadline:
        time.sleep(0.05)
    assert bridge.scan_state == "ready"
    assert "a.b" in bridge.mods
    assert bridge.active_ids == ["a.b"]


def _force_real(tmp_path, monkeypatch, config_text: str | None = None):
    config = tmp_path / "ModsConfig.xml"
    config.write_text(
        config_text
        or ('<?xml version="1.0" encoding="utf-8"?>'
            "<ModsConfigData><version>1.6</version>"
            "<activeMods><li>a.b</li></activeMods></ModsConfigData>"),
        encoding="utf-8",
    )
    paths = GamePaths(config_path=config, config_dir=tmp_path, log_dir=tmp_path)
    monkeypatch.setattr(bridge_mod, "detect_game_paths", lambda overrides=None: paths)
    monkeypatch.setattr(
        bridge_mod,
        "scan_mods",
        lambda *args, **kwargs: (
            {
                "a.b": {
                    "package_id": "a.b",
                    "name": "Mod A",
                    "author": "",
                    "version": "1.0",
                    "source": "local",
                    "dependencies": [],
                    "load_after": [],
                    "load_before": [],
                    "incompatible_with": [],
                    "path": None,
                }
            },
            [],
        ),
    )
    return config


def test_auto_scan_disabled_skips_startup_scan(tmp_path, monkeypatch) -> None:
    _force_real(tmp_path, monkeypatch)
    settings_dir = tmp_path / "data"
    settings_dir.mkdir()
    (settings_dir / "settings.json").write_text('{"auto_scan": false}', encoding="utf-8")

    bridge = bridge_mod.Bridge(data_root=tmp_path)
    assert bridge.scan_state == "ready"
    assert bridge.mods == {}


def test_auto_scan_default_enabled(tmp_path, monkeypatch) -> None:
    _force_real(tmp_path, monkeypatch)
    bridge = bridge_mod.Bridge(data_root=tmp_path)
    assert bridge.scan_state == "scanning"

    deadline = time.time() + 5
    while bridge.scan_state == "scanning" and time.time() < deadline:
        time.sleep(0.05)
    assert bridge.scan_state == "ready"

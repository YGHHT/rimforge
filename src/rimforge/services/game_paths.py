"""RimWorld installation detection: config, game, local mods, workshop.

Order of preference:
1. RIMFORGE_CONFIG_PATH / RIMFORGE_STEAM_PATH environment overrides.
2. Windows registry ``Software\\Valve\\Steam`` → SteamPath.
3. Common default install locations.

The newest ModsConfig.xml across ``LocalLow/Ludeon Studios/RimWorld*/Config``
wins, so version folders do not fight each other.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class GamePaths:
    """Detected RimWorld locations. ``game_dir`` may be None (config-only)."""

    config_path: Path
    config_dir: Path
    log_dir: Path
    game_dir: Path | None = None
    mods_dir: Path | None = None
    workshop_dir: Path | None = None

    @property
    def found(self) -> bool:
        return self.config_path.exists()

    @property
    def usable(self) -> bool:
        """Real mode is possible: a config exists, or the game install is known."""
        return self.found or self.game_dir is not None

    def game_exe(self) -> Path | None:
        if self.game_dir is None:
            return None
        for name in ("RimWorldWin64.exe", "RimWorldLinux", "RimWorldMac.app"):
            candidate = self.game_dir / name
            if candidate.exists():
                return candidate
        return None


def _default_config_path() -> Path:
    """Default to install data/ when user leaves ModsConfig.xml empty."""
    # 优先使用安装目录下的 data/ModsConfig.xml（便携/免安装语义）
    try:
        import sys

        if getattr(sys, "frozen", False):
            base = Path(sys.executable).resolve().parent
        else:
            base = Path.cwd()
        data_path = base / "data" / "ModsConfig.xml"
        # 始终返回 data/ 路径，由调用方负责创建
        return data_path
    except Exception:
        profile = Path(os.environ.get("USERPROFILE", str(Path.home())))
        return (
            profile
            / "AppData"
            / "LocalLow"
            / "Ludeon Studios"
            / "RimWorld by Ludeon Studios"
            / "Config"
            / "ModsConfig.xml"
        )


def _steam_roots() -> list[Path]:
    roots: list[Path] = []
    env = os.environ.get("RIMFORGE_STEAM_PATH")
    if env:
        roots.append(Path(env))
    try:
        import winreg

        for view in (winreg.KEY_READ, winreg.KEY_READ | winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", 0, view) as key:
                    value = winreg.QueryValueEx(key, "SteamPath")[0]
                    roots.append(Path(str(value)))
                    break
            except OSError:
                continue
    except ImportError:
        pass
    for candidate in (
        r"C:\Program Files (x86)\Steam",
        r"D:\Steam",
        r"D:\SteamLibrary",
        r"E:\Steam",
        r"E:\SteamLibrary",
    ):
        roots.append(Path(candidate))
    seen: set[str] = set()
    unique: list[Path] = []
    for root in roots:
        key = str(root).lower()
        if key not in seen and root.exists():
            seen.add(key)
            unique.append(root)
    return unique


def _steam_libraries(steam_root: Path) -> list[Path]:
    libraries = [steam_root]
    vdf = steam_root / "steamapps" / "libraryfolders.vdf"
    if vdf.exists():
        try:
            text = vdf.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            text = ""
        for match in re.finditer(r'"path"\s+"([^"]+)"', text):
            libraries.append(Path(match.group(1).replace("\\\\", "\\")))
    return [lib for lib in libraries if (lib / "steamapps").exists()]


def detect(overrides: dict[str, str] | None = None) -> GamePaths | None:
    """Detect the RimWorld installation, honouring manual overrides.

    ``overrides`` accepts ``config_path`` / ``game_dir`` / ``mods_dir`` /
    ``workshop_dir`` (already validated as strings by the caller). When the
    game install is known but ModsConfig.xml has never been created (the game
    was not launched yet), the default config path is returned so the caller
    can initialise it.
    """
    overrides = overrides or {}
    candidates: list[Path] = []
    if overrides.get("config_path"):
        candidates.append(Path(overrides["config_path"]))
    env_config = os.environ.get("RIMFORGE_CONFIG_PATH")
    if env_config:
        candidates.append(Path(env_config))
    profile = Path(os.environ.get("USERPROFILE", str(Path.home())))
    local_low = profile / "AppData" / "LocalLow" / "Ludeon Studios"
    if local_low.exists():
        found = list(local_low.glob("RimWorld*/Config/ModsConfig.xml"))
        found.sort(key=lambda path: path.stat().st_mtime, reverse=True)
        candidates.extend(found)

    config_path = next((path for path in candidates if path.exists()), None)

    game_dir: Path | None = None
    workshop_dir: Path | None = None
    if overrides.get("game_dir"):
        candidate = Path(overrides["game_dir"])
        if candidate.exists():
            game_dir = candidate
            workshop_dir = _workshop_from_game_dir(candidate)
    if game_dir is None:
        for steam in _steam_roots():
            for library in _steam_libraries(steam):
                game = library / "steamapps" / "common" / "RimWorld"
                if game.exists():
                    game_dir = game
                    workshop_dir = library / "steamapps" / "workshop" / "content" / "294100"
                    break
            if game_dir is not None:
                break

    if overrides.get("workshop_dir"):
        candidate = Path(overrides["workshop_dir"])
        if candidate.exists():
            workshop_dir = candidate

    mods_dir: Path | None = None
    if overrides.get("mods_dir"):
        candidate = Path(overrides["mods_dir"])
        if candidate.exists():
            mods_dir = candidate
    if mods_dir is None and game_dir is not None:
        mods_dir = game_dir / "Mods"

    if config_path is None:
        if game_dir is None:
            return None
        config_path = _default_config_path()

    return GamePaths(
        config_path=config_path,
        config_dir=config_path.parent,
        log_dir=config_path.parent.parent,
        game_dir=game_dir,
        mods_dir=mods_dir,
        workshop_dir=workshop_dir,
    )


def _workshop_from_game_dir(game_dir: Path) -> Path | None:
    """Derive .../steamapps/workshop/content/294100 from .../steamapps/common/RimWorld."""
    try:
        library = game_dir.parents[1]  # common -> steamapps -> library root
        workshop = library / "workshop" / "content" / "294100"
        return workshop if workshop.exists() else None
    except IndexError:
        return None

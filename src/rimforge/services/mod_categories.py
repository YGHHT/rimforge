"""Best-effort mod categories derived from what a mod ships, not its name."""

from __future__ import annotations

from pathlib import Path
from typing import Any

CATEGORIES = {
    "loaders": "框架/加载器",
    "game": "本体/DLC",
    "libraries": "库/前置",
    "content": "内容",
    "patches": "补丁",
    "textures": "贴图",
    "interface": "界面",
    "performance": "性能",
}

_LOADER_IDS = {
    "brrainz.harmony",
    "o21s.prepatcher",
    "unlimitedhugs.hugslib",
    "ilyvion.loadingprogress",
    "sarg.kraf.moremods",
}
_PERFORMANCE_WORDS = ("performance", "analyzer", "rocketman", "fps", "optimiz", "startup impact")
_INTERFACE_WORDS = ("interface", "hud", "ui ", " ui", "menu", "tooltip", "portrait", "camera")
_LIBRARY_WORDS = ("library", "framework", "api", "core", "common", "extension", "utility")


def classify_mod(mod: Any) -> str:
    pid = str(getattr(mod, "package_id", "") or "").lower()
    name = str(getattr(mod, "name", "") or "").lower()
    description = str(getattr(mod, "description", "") or "").lower()
    text = f"{pid} {name} {description}"
    if pid.startswith("ludeon.") or name in {"core", "royalty", "ideology", "biotech", "anomaly", "odyssey"}:
        return "game"
    if pid in _LOADER_IDS or "harmony" in name or "hugslib" in name or "prepatcher" in name:
        return "loaders"
    if any(word in text for word in _PERFORMANCE_WORDS):
        return "performance"
    path = getattr(mod, "path", None)
    if path is not None:
        root = Path(path)
        assemblies = (root / "Assemblies").exists()
        patches = (root / "Patches").exists()
        textures = (root / "Textures").exists()
        if patches and not assemblies:
            return "patches"
        if textures and not assemblies and not patches:
            return "textures"
        if assemblies and not patches and not textures:
            return "libraries" if any(word in text for word in _LIBRARY_WORDS) else "content"
    if any(word in text for word in _INTERFACE_WORDS):
        return "interface"
    if any(word in text for word in _LIBRARY_WORDS):
        return "libraries"
    return "content"


def classify_mods(mods: dict[str, Any]) -> dict[str, str]:
    return {pid: classify_mod(mod) for pid, mod in mods.items()}

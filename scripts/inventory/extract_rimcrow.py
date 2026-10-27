"""Extract RimCrow's public surface (MIT reference implementation)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from common import PROJECTS, py_modules, read


def _api_methods(root: Path) -> list[dict[str, Any]]:
    text = read(root / "backend" / "api.py")
    pattern = re.compile(r"^    def ([A-Za-z][A-Za-z0-9_]*)\(self\b", re.M)
    return [
        {"name": match.group(1), "line": text[: match.start()].count("\n") + 1}
        for match in pattern.finditer(text)
    ]


def _frontend_calls(root: Path) -> list[str]:
    calls: set[str] = set()
    pattern = re.compile(r"window\.pywebview\.api\.([A-Za-z_][A-Za-z0-9_]*)")
    for path in (root / "frontend" / "src").rglob("*"):
        if path.suffix in {".js", ".vue", ".ts"}:
            calls.update(pattern.findall(read(path)))
    return sorted(calls)


def _ai_tools(root: Path) -> list[str]:
    text = read(root / "backend" / "ai" / "ai_tools.py")
    return sorted(set(re.findall(r'"([a-z_]+)":\s*ToolDefinition\(', text)))


def _settings_classes(root: Path) -> list[dict[str, Any]]:
    text = read(root / "backend" / "settings.py")
    pattern = re.compile(r"^class ([A-Za-z0-9_]+Config)\b", re.M)
    return [
        {"name": match.group(1), "line": text[: match.start()].count("\n") + 1}
        for match in pattern.finditer(text)
    ]


def _parsers(root: Path) -> list[str]:
    text = read(root / "backend" / "load_order" / "parsers.py")
    return sorted(set(re.findall(r"^def ([a-z_]+)\(", text, re.M)))


def extract() -> dict[str, Any]:
    root = PROJECTS["RimCrow"]
    vue_files = sorted((root / "frontend" / "src").rglob("*.vue"))
    return {
        "project": "RimCrow",
        "license": "MIT",
        "root": str(root),
        "api_methods": _api_methods(root),
        "frontend_api_calls": _frontend_calls(root),
        "managers": py_modules(root / "backend" / "managers"),
        "settings_classes": _settings_classes(root),
        "ai_tools": _ai_tools(root),
        "parsers": _parsers(root),
        "vue_component_count": len(vue_files),
        "feature_dirs": sorted(
            path.name for path in (root / "frontend" / "src" / "features").iterdir() if path.is_dir()
        ),
        "formats": [
            "ModsConfig.xml",
            "ModList.xml",
            ".rml",
            "RimPy XML",
            "RimSort JSON",
            "RimCrow JSON",
            "plain text",
            "Workshop ID list",
            "share code (RC-)",
            ".rws savegame",
        ],
    }

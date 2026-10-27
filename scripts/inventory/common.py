"""Shared helpers for the read-only inventory extractors."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

RIM_ROOT = Path("E:/code_projects/rim")
PROJECTS: dict[str, Path] = {
    "RimCrow": RIM_ROOT / "RimCrow",
    "RimSort": RIM_ROOT / "RimSort",
    "BetterModSort": RIM_ROOT / "BetterModSort",
}
RIMFORGE_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = RIMFORGE_ROOT / "inventory"
DOCS_DIR = RIMFORGE_ROOT / "docs" / "features"


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def write_json(name: str, payload: Any) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    target = OUT_DIR / name
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def py_modules(directory: Path) -> list[str]:
    if not directory.exists():
        return []
    return sorted(
        path.stem for path in directory.glob("*.py") if path.stem != "__init__"
    )


def dir_names(directory: Path) -> list[str]:
    if not directory.exists():
        return []
    return sorted(path.name for path in directory.iterdir() if path.is_dir())


def file_names(directory: Path, suffix: str) -> list[str]:
    if not directory.exists():
        return []
    return sorted(path.stem for path in directory.glob(f"*{suffix}"))

"""Extract RimSort's module surface (GPL-3.0: behaviour reference only)."""

from __future__ import annotations

from typing import Any

from common import PROJECTS, file_names, py_modules, read


def extract() -> dict[str, Any]:
    root = PROJECTS["RimSort"]
    license_text = read(root / "LICENSE.md")
    return {
        "project": "RimSort",
        "license": "GPL-3.0" if "GNU GENERAL PUBLIC LICENSE" in license_text else "unknown",
        "root": str(root),
        "views": py_modules(root / "app" / "views"),
        "controllers": py_modules(root / "app" / "controllers"),
        "services": py_modules(root / "app" / "services"),
        "sort": py_modules(root / "app" / "sort"),
        "cli": file_names(root / "app" / "cli", ".py"),
        "reuse_policy": "behaviour and formats only; never copy source",
    }

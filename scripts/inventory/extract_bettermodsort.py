"""Extract BetterModSort's error-attribution surface (Apache-2.0)."""

from __future__ import annotations

from typing import Any

from common import PROJECTS, file_names, read


def extract() -> dict[str, Any]:
    root = PROJECTS["BetterModSort"]
    license_text = read(root / "LICENSE")
    return {
        "project": "BetterModSort",
        "license": "Apache-2.0" if "Apache License" in license_text else "unknown",
        "root": str(root),
        "hooks": file_names(root / "Hooks", ".cs"),
        "enrichers": file_names(root / "Core" / "ErrorAnalysis" / "Enrichers", ".cs"),
        "error_analysis": file_names(root / "Core" / "ErrorAnalysis", ".cs"),
        "ai": file_names(root / "AI", ".cs"),
        "reuse_policy": "enricher logic and error schema only; no in-game hooks",
    }

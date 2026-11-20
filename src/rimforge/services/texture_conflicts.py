"""Find textures that two active mods both ship at the same relative path."""

from __future__ import annotations

import base64
import io
from pathlib import Path
from typing import Any

TEXTURE_SUFFIXES = {".png", ".dds", ".jpg", ".jpeg"}


def find_texture_conflicts(mods: dict[str, Any], limit: int = 200) -> list[dict[str, Any]]:
    """Group same-path textures across active mods.

    ``mods`` maps package id -> domain Mod (objects with ``path``/``name``).
    Only ``Textures/`` trees are inspected; the first ``limit`` conflicts are
    returned, heaviest first.
    """
    index: dict[str, list[dict[str, Any]]] = {}
    for package_id, mod in mods.items():
        mod_path = getattr(mod, "path", None)
        if mod_path is None:
            continue
        textures = Path(mod_path) / "Textures"
        if not textures.is_dir():
            continue
        for file in textures.rglob("*"):
            if not file.is_file() or file.suffix.lower() not in TEXTURE_SUFFIXES:
                continue
            rel = file.relative_to(textures).as_posix().lower()
            index.setdefault(rel, []).append(
                {
                    "package_id": package_id,
                    "name": getattr(mod, "name", package_id) or package_id,
                    "path": str(file),
                    "size": file.stat().st_size,
                }
            )
    conflicts: list[dict[str, Any]] = [
        {"rel_path": rel, "mods": items, "count": len(items)}
        for rel, items in index.items()
        if len(items) > 1
    ]
    conflicts.sort(
        key=lambda item: (
            int(item["count"]),
            max(int(mod["size"]) for mod in item["mods"]),
        ),
        reverse=True,
    )
    return conflicts[:limit]


def preview_data_url(path: Path, max_size: int = 256) -> str:
    """Return a small PNG data URL for a texture, or an empty string."""
    try:
        from PIL import Image
    except ImportError:
        return ""
    try:
        with Image.open(path) as image:
            converted = image.convert("RGBA")
            converted.thumbnail((max_size, max_size))
            buffer = io.BytesIO()
            converted.save(buffer, format="PNG")
            return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
    except (OSError, ValueError):
        return ""

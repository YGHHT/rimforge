"""Mod preview images (``About/Preview.png``).

The detail panel shows the original file at full resolution; a downscaled
thumbnail is only useful for dense list rows. RimWorld mods are not consistent
about filename case or location, so the lookup is case-insensitive and also
accepts ``Preview.*`` in the mod root (same fallback RimSort/RimModManager use).
"""

from __future__ import annotations

from pathlib import Path

PREVIEW_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


def find_preview_image(mod_path: Path) -> Path | None:
    """Return the first ``Preview.*`` image under ``About/`` or the mod root."""
    folders: list[Path] = []
    try:
        for entry in mod_path.iterdir():
            if entry.is_dir() and entry.name.lower() == "about":
                folders.append(entry)
    except OSError:
        pass
    if not folders:
        folders.append(mod_path / "About")
    folders.append(mod_path)
    for folder in folders:
        try:
            entries = list(folder.iterdir())
        except OSError:
            continue
        for entry in entries:
            if (
                entry.is_file()
                and entry.suffix.lower() in PREVIEW_SUFFIXES
                and entry.stem.lower() == "preview"
            ):
                return entry
    return None

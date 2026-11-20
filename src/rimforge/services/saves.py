"""RimWorld savegames: read the mod list a save was played with."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# The meta block sits at the top of the .rws file; parsing 20 MB of map data
# just to list saves is wasteful, so the first chunk is enough.
_META_HEAD_BYTES = 512 * 1024


def _as_list(root: ET.Element, path: str) -> list[str]:
    node = root.find(path)
    if node is None:
        return []
    return [
        (item.text or "").strip()
        for item in node.iter("li")
        if (item.text or "").strip()
    ]


def _parse_meta_head(text: str) -> ET.Element | None:
    end = text.find("</meta>")
    if end < 0:
        return None
    snippet = text[: end + len("</meta>")] + "</savegame>"
    try:
        return ET.fromstring(snippet.lstrip("\ufeff \t\r\n"))
    except ET.ParseError:
        return None


def read_save_meta(path: Path) -> dict[str, Any]:
    """Read only the savegame's meta block (fast for large maps)."""
    with path.open("rb") as handle:
        raw = handle.read(_META_HEAD_BYTES)
    root = _parse_meta_head(raw.decode("utf-8", errors="replace"))
    if root is None:
        try:
            root = ET.parse(path).getroot()
        except (OSError, ET.ParseError):
            root = None
    if root is None:
        return {"mod_ids": [], "mod_names": [], "game_version": ""}
    meta = root.find("meta")
    source = meta if meta is not None else root
    return {
        "game_version": (source.findtext("gameVersion") or "").strip(),
        "mod_ids": _as_list(source, "modIds"),
        "mod_names": _as_list(source, "modNames"),
    }


def list_saves(saves_dir: Path, limit: int = 50) -> list[dict[str, Any]]:
    if not saves_dir.exists():
        return []
    files = sorted(saves_dir.glob("*.rws"), key=lambda item: item.stat().st_mtime, reverse=True)
    items = []
    for path in files[:limit]:
        stat = path.stat()
        meta = read_save_meta(path)
        items.append(
            {
                "name": path.stem,
                "path": str(path),
                "size": stat.st_size,
                "modified_at": datetime.fromtimestamp(stat.st_mtime, UTC).isoformat(timespec="seconds"),
                "game_version": meta["game_version"],
                "mod_count": len(meta["mod_ids"]),
                "mod_ids": meta["mod_ids"],
                "mod_names": meta["mod_names"],
            }
        )
    return items

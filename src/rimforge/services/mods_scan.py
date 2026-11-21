"""Scan mod directories and parse About/About.xml metadata.

Covers the game's ``Data`` folder (Core + DLC), the local ``Mods`` folder and
the Steam workshop ``content/294100`` folder. Malformed About files are
reported instead of aborting the scan — real workshop mods are frequently
slightly invalid and RimWorld tolerates them.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

_WS = re.compile(r"\s+")


def _text(root: ET.Element, tag: str) -> str:
    return _WS.sub(" ", (root.findtext(tag) or "").strip())


def _items(root: ET.Element, tag: str) -> list[str]:
    values = []
    for item in root.findall(f"./{tag}/li"):
        text = _WS.sub(" ", (item.text or "").strip())
        if text:
            values.append(text)
    return values


def _referenced(root: ET.Element, tag: str) -> list[str]:
    """Parse rule lists whose entries are either <li>text</li> or <li><packageId>x</packageId></li>."""
    values = []
    for item in root.findall(f"./{tag}/li"):
        text = (item.findtext("packageId") or item.text or "").strip()
        if text:
            values.append(text.lower())
    return values


def _normalize_url(url: str) -> str:
    """Convert steam://url/CommunityFilePage/<id> to an openable https link."""
    match = re.match(r"^steam://url/CommunityFilePage/(\d+)", url, re.IGNORECASE)
    if match:
        return f"https://steamcommunity.com/sharedfiles/filedetails/?id={match.group(1)}"
    return url


def _dependency_details(root: ET.Element) -> dict[str, dict[str, str]]:
    """Display name / workshop URL declared for each dependency, keyed by lowercase id."""
    details: dict[str, dict[str, str]] = {}
    for item in root.findall("./modDependencies/li"):
        package_id = (item.findtext("packageId") or "").strip().lower()
        if not package_id:
            continue
        name = _WS.sub(" ", (item.findtext("displayName") or "").strip())
        url = _WS.sub(
            " ",
            (item.findtext("steamWorkshopUrl") or item.findtext("downloadUrl") or "").strip(),
        )
        details[package_id] = {"name": name, "url": _normalize_url(url)}
    return details


def parse_about(about_path: Path, source: str) -> dict[str, object] | None:
    """Parse one About.xml into a mod dict, or None when unusable."""
    try:
        root = ET.parse(about_path).getroot()
    except (ET.ParseError, OSError):
        return None
    package_id = _text(root, "packageId")
    if not package_id:
        return None
    versions = _items(root, "supportedVersions")
    return {
        "package_id": package_id.lower(),
        "name": _text(root, "name") or about_path.parent.parent.name,
        "author": _text(root, "author"),
        "version": versions[-1] if versions else "",
        "supported_versions": versions,
        "description": _text(root, "description"),
        "source": source,
        "dependencies": _referenced(root, "modDependencies"),
        "dependency_details": _dependency_details(root),
        "load_after": _referenced(root, "loadAfter"),
        "load_before": _referenced(root, "loadBefore"),
        "incompatible_with": _referenced(root, "incompatibleWith"),
        "path": str(about_path.parent.parent),
        "preview_path": _preview_path(about_path.parent.parent),
    }


def _preview_path(mod_root: Path) -> str:
    """Return About/Preview.png when present; empty string otherwise."""
    for name in ("Preview.png", "preview.png"):
        candidate = mod_root / "About" / name
        if candidate.exists():
            return str(candidate)
    return ""


def scan_mods(
    data_dir: Path | None,
    local_dir: Path | None,
    workshop_dir: Path | None,
) -> tuple[dict[str, dict[str, object]], list[str]]:
    """Return (mods by lowercase packageId, skipped folders)."""
    mods: dict[str, dict[str, object]] = {}
    broken: list[str] = []

    def scan_dir(base: Path | None, source: str, max_depth: int = 0) -> None:
        if base is None or not base.exists():
            return
        for folder in sorted(base.iterdir()):
            if not folder.is_dir():
                continue
            about = folder / "About" / "About.xml"
            mod = parse_about(about, source) if about.exists() else None
            if mod is not None:
                # 本地模组没有 ACF 元数据:目录 mtime 充当「修改时间」(RimSort 列头语义);
                # 工坊模组由 _workspace_mod 里的 ACF timeupdated 优先覆盖。
                try:
                    mod["updated_at"] = int(folder.stat().st_mtime)
                except OSError:
                    mod["updated_at"] = 0
                mods[str(mod["package_id"])] = mod
            elif max_depth > 0:
                scan_dir(folder, source, max_depth - 1)
            else:
                broken.append(str(folder))

    scan_dir(data_dir, "core")
    scan_dir(local_dir, "local")
    scan_dir(workshop_dir, "workshop")
    return mods, broken

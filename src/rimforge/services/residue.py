"""Mod residue scanning: orphan folders, duplicate package ids, coexisting versions.

Behaviours follow RimCrow's ``mgr_mod_residue``:
- **orphan**  folders inside the mods roots that do not scan into a mod
              (missing/broken About.xml, junk directories);
- **duplicate**  two or more folders exposing the same package id;
- **coexisting**  the same package id present as both local and workshop copies.

The scanner is read-only; deletion is a separate confirmed bridge call.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .mods_scan import parse_about


@dataclass(slots=True)
class ResidueItem:
    kind: str
    path: str
    package_id: str = ""
    detail: str = ""

    def to_public(self) -> dict[str, object]:
        return {"kind": self.kind, "path": self.path, "package_id": self.package_id, "detail": self.detail}


@dataclass(slots=True)
class ResidueReport:
    orphans: list[ResidueItem] = field(default_factory=list)
    duplicates: list[ResidueItem] = field(default_factory=list)
    coexisting: list[ResidueItem] = field(default_factory=list)

    def to_public(self) -> dict[str, object]:
        return {
            "orphans": [item.to_public() for item in self.orphans],
            "duplicates": [item.to_public() for item in self.duplicates],
            "coexisting": [item.to_public() for item in self.coexisting],
            "total": len(self.orphans) + len(self.duplicates) + len(self.coexisting),
        }


def _scan_root(root: Path, source: str) -> tuple[list[dict[str, object]], list[Path]]:
    mods: list[dict[str, object]] = []
    broken: list[Path] = []
    if not root.exists():
        return mods, broken
    for folder in sorted(root.iterdir()):
        if not folder.is_dir():
            continue
        mod = parse_about(folder / "About" / "About.xml", source)
        if mod is not None:
            mods.append(mod)
        else:
            broken.append(folder)
    return mods, broken


def scan_residue(mods_dir: Path | None, workshop_dir: Path | None) -> ResidueReport:
    """Scan the local mods dir and the workshop dir independently."""
    report = ResidueReport()
    copies: dict[str, list[tuple[str, Path, str]]] = {}
    for source, root in (("local", mods_dir), ("workshop", workshop_dir)):
        if root is None:
            continue
        mods, broken = _scan_root(root, source)
        for folder in broken:
            report.orphans.append(
                ResidueItem(kind="orphan", path=str(folder), detail="目录未包含有效 About.xml")
            )
        for mod in mods:
            copies.setdefault(str(mod["package_id"]).lower(), []).append(
                (source, Path(str(mod["path"])), str(mod.get("version") or ""))
            )
    for package_id, entries in copies.items():
        if len(entries) < 2:
            continue
        origins = {origin for origin, _, _ in entries}
        if origins == {"local", "workshop"}:
            kind, label = "coexisting", "本地与工坊同时存在"
        else:
            kind, label = "duplicate", "同来源存在多份"
        for origin, path, version in entries:
            report.coexisting.append(
                ResidueItem(
                    kind=kind,
                    path=str(path),
                    package_id=package_id,
                    detail=f"{label}（来源 {origin}，版本 {version or '未知'}）",
                )
            )
    return report

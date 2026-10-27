"""Load-order file services: ModsConfig.xml read/write with atomic replacement."""

from __future__ import annotations

import hashlib
import os
import tempfile
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from ...core.errors import ErrorCode, RimForgeError
from ...core.models import LoadOrder


@dataclass(slots=True)
class ParsedModsConfig:
    """Parsed contents of a ModsConfig.xml file."""

    version: str
    active_ids: list[str]
    known_expansions: list[str]


def _parse(root: ET.Element) -> ParsedModsConfig:
    version = root.findtext("version") or ""
    active = [lid.text.strip().lower() for lid in root.findall("./activeMods/li") if lid.text]
    expansions = [
        eid.text.strip() for eid in root.findall("./knownExpansions/li") if eid.text
    ]
    return ParsedModsConfig(version=version, active_ids=active, known_expansions=expansions)


def read_mods_config(path: Path) -> ParsedModsConfig:
    """Read and validate a ModsConfig.xml file."""
    if not path.exists():
        raise RimForgeError(ErrorCode.NOT_FOUND, f"ModsConfig.xml not found: {path}")
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        raise RimForgeError(ErrorCode.IO_ERROR, f"corrupt ModsConfig.xml: {exc}") from exc
    return _parse(root)


def version_token(active_ids: list[str]) -> str:
    """Compute an optimistic-concurrency token from the order."""
    digest = hashlib.sha256("\n".join(active_ids).encode("utf-8")).hexdigest()
    return digest[:16]


def write_mods_config(
    path: Path,
    active_ids: list[str],
    version: str = "",
    known_expansions: list[str] | None = None,
) -> None:
    """Atomically write a ModsConfig.xml file."""
    expansions = known_expansions if known_expansions is not None else _existing_expansions(path)
    root = ET.Element("ModsConfigData")
    ET.SubElement(root, "version").text = version or _existing_version(path)
    active = ET.SubElement(root, "activeMods")
    for package_id in active_ids:
        ET.SubElement(active, "li").text = package_id
    if expansions:
        known = ET.SubElement(root, "knownExpansions")
        for expansion in expansions:
            ET.SubElement(known, "li").text = expansion
    _atomic_write_xml(path, root)


def _existing_expansions(path: Path) -> list[str]:
    if not path.exists():
        return []
    try:
        return _parse(ET.parse(path).getroot()).known_expansions
    except ET.ParseError:
        return []


def _existing_version(path: Path) -> str:
    if not path.exists():
        return ""
    try:
        return _parse(ET.parse(path).getroot()).version
    except ET.ParseError:
        return ""


def _atomic_write_xml(path: Path, root: ET.Element) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=".modsconfig", suffix=".tmp")
    tmp = Path(tmp_name)
    try:
        with os.fdopen(handle, "wb") as stream:
            ET.indent(root, space="  ")
            stream.write(b'<?xml version="1.0" encoding="utf-8"?>\n')
            stream.write(ET.tostring(root, encoding="utf-8"))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    except OSError as exc:
        tmp.unlink(missing_ok=True)
        raise RimForgeError(ErrorCode.IO_ERROR, f"failed to write {path}: {exc}") from exc


@dataclass(slots=True)
class LoadOrderStore:
    """Read/write the active load order for one profile."""

    mods_config_path: Path

    def read(self) -> LoadOrder:
        parsed = read_mods_config(self.mods_config_path)
        return LoadOrder(
            active_ids=parsed.active_ids,
            version_token=version_token(parsed.active_ids),
        )

    def write(self, active_ids: list[str]) -> LoadOrder:
        write_mods_config(self.mods_config_path, active_ids)
        return LoadOrder(active_ids=active_ids, version_token=version_token(active_ids))


@dataclass(slots=True)
class RmlSnapshotData:
    """A parsed RML (RimWorld Mod List) snapshot."""

    version: str
    active_ids: list[str]


def serialize_rml(active_ids: list[str], version: str = "") -> str:
    """Serialize an order to the RML XML format."""
    root = ET.Element("saveable_data")
    mods = ET.SubElement(root, "meta", {"name": "ModList"})
    ET.SubElement(mods, "version").text = version
    active = ET.SubElement(mods, "activeMods")
    for package_id in active_ids:
        li = ET.SubElement(active, "li")
        ET.SubElement(li, "modId").text = package_id
        ET.SubElement(li, "status").text = "OK"
    ET.indent(root, space="  ")
    body = ET.tostring(root, encoding="unicode")
    return f'<?xml version="1.0" encoding="utf-8"?>\n{body}\n'


def parse_rml(text: str) -> RmlSnapshotData:
    """Parse an RML snapshot back into an order."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"corrupt RML: {exc}") from exc
    version = root.findtext("./meta/version") or ""
    active = [mod.text.strip().lower() for mod in root.findall("./meta/activeMods/li/modId") if mod.text]
    return RmlSnapshotData(version=version, active_ids=active)


def new_snapshot_id() -> str:
    return uuid.uuid4().hex

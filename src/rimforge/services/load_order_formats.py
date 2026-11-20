"""Load-order import/export in seven interchange formats, plus savegame import.

Formats (behaviour-compatible with RimCrow's parsers):
- ``modlist_xml``   RimWorld ModList.xml
- ``rml``           RimWorld ``.rml`` saved mod list (``modList/ids`` preferred)
- ``savegame``      RimWorld ``.rws`` savegame ``meta/modIds`` (import only)
- ``rimpy_xml``     RimPy-style XML rule/list export
- ``rimsort_json``  RimSort JSON (``{"activeMods": {"ids": [...]}}``)
- ``workshop_ids``  plain Workshop publishedfileid lines
- ``text``          one package id per line (``#``/``//`` comments allowed)
- ``share_code``    RimCrow ``RC-`` compressed code

Each writer returns a string; each reader returns ordered package ids plus any
unknown entries it skipped. Detection lives in :func:`detect_format`.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from ..core.errors import ErrorCode, RimForgeError
from .share_code import decode as decode_share_code
from .share_code import encode as encode_share_code

FORMATS = ("modlist_xml", "rml", "rimpy_xml", "rimsort_json", "workshop_ids", "text", "share_code")
IMPORT_FORMATS = (*FORMATS, "savegame")

_XML_COMMENT = re.compile(r"^\s*(#|//)")


# ---- writers ----


def write_modlist_xml(active_ids: list[str]) -> str:
    root = ET.Element("ModsConfigData")
    version = ET.SubElement(root, "version")
    version.text = "1.6"
    active = ET.SubElement(root, "activeMods")
    for pid in active_ids:
        item = ET.SubElement(active, "li")
        item.text = pid
    ET.indent(root)
    return ET.tostring(root, encoding="unicode", xml_declaration=True) + "\n"


def write_rml(active_ids: list[str]) -> str:
    """Write a RimWorld ``.rml`` saved mod list.

    Names default to the package id and Workshop ids to ``0`` because the
    writer only receives ids; the reader never depends on either.
    """
    root = ET.Element("savedModList")
    meta = ET.SubElement(root, "meta")
    ET.SubElement(meta, "gameVersion")
    meta_ids = ET.SubElement(meta, "modIds")
    meta_steam_ids = ET.SubElement(meta, "modSteamIds")
    meta_names = ET.SubElement(meta, "modNames")
    mod_list = ET.SubElement(root, "modList")
    list_ids = ET.SubElement(mod_list, "ids")
    list_names = ET.SubElement(mod_list, "names")
    for pid in active_ids:
        ET.SubElement(meta_ids, "li").text = pid
        ET.SubElement(meta_steam_ids, "li").text = "0"
        ET.SubElement(meta_names, "li").text = pid
        ET.SubElement(list_ids, "li").text = pid
        ET.SubElement(list_names, "li").text = pid
    ET.indent(root)
    return ET.tostring(root, encoding="unicode", xml_declaration=True) + "\n"


def write_rimpy_xml(active_ids: list[str]) -> str:
    root = ET.Element("loadOrder")
    for pid in active_ids:
        item = ET.SubElement(root, "mod")
        item.set("packageId", pid)
    ET.indent(root)
    return ET.tostring(root, encoding="unicode", xml_declaration=True) + "\n"


def write_rimsort_json(active_ids: list[str]) -> str:
    return json.dumps(
        {"activeMods": {"ids": list(active_ids), "version": ""}},
        ensure_ascii=False,
        indent=2,
    ) + "\n"


def write_workshop_ids(active_ids: list[str]) -> str:
    return "\n".join(active_ids) + "\n"


def write_text(active_ids: list[str]) -> str:
    return write_workshop_ids(active_ids)


def write_share_code(active_ids: list[str]) -> str:
    return encode_share_code(active_ids)


WRITERS = {
    "modlist_xml": write_modlist_xml,
    "rml": write_rml,
    "rimpy_xml": write_rimpy_xml,
    "rimsort_json": write_rimsort_json,
    "workshop_ids": write_workshop_ids,
    "text": write_text,
    "share_code": write_share_code,
}


# ---- readers ----


def read_modlist_xml(text: str) -> list[str]:
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"ModList XML invalid: {exc}") from exc
    container = root.find("activeMods")
    if container is None:
        container = root
    return [
        (item.text or "").strip()
        for item in container.iter("li")
        if (item.text or "").strip()
    ]


def _read_rml_list(root: ET.Element, path: str) -> list[str]:
    node = root.find(path)
    if node is None:
        return []
    return [
        (item.text or "").strip()
        for item in node.iter("li")
        if (item.text or "").strip()
    ]


def read_rml(text: str) -> list[str]:
    """Read RimWorld ``.rml`` saved mod lists.

    ``modList/ids`` is the current order; ``meta/modIds`` is the exported
    snapshot and only serves as a fallback when the former is absent.
    """
    try:
        root = ET.fromstring(text.lstrip("\ufeff \t\r\n"))
    except ET.ParseError as exc:
        raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"RML XML invalid: {exc}") from exc
    return (
        _read_rml_list(root, "modList/ids")
        or _read_rml_list(root, "meta/modIds")
        or _read_rml_list(root, "ids")
    )


def read_savegame(text: str) -> list[str]:
    """Read the mod list a RimWorld ``.rws`` savegame was played with."""
    try:
        root = ET.fromstring(text.lstrip("\ufeff \t\r\n"))
    except ET.ParseError as exc:
        raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"Savegame XML invalid: {exc}") from exc
    return _read_rml_list(root, "meta/modIds") or _read_rml_list(root, "modIds")


def read_rimpy_xml(text: str) -> list[str]:
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"RimPy XML invalid: {exc}") from exc
    return [
        (item.get("packageId") or item.text or "").strip()
        for item in root.iter("mod")
        if (item.get("packageId") or item.text or "").strip()
    ]


def read_rimsort_json(text: str) -> list[str]:
    try:
        payload = json.loads(text)
    except ValueError as exc:
        raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"JSON invalid: {exc}") from exc
    if not isinstance(payload, dict):
        raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "RimSort JSON must be an object")
    container = payload.get("activeMods")
    if isinstance(container, dict):
        ids = container.get("ids", [])
    elif isinstance(container, list):
        ids = container
    else:
        ids = payload.get("activeModList", [])
    return [str(item).strip() for item in ids if str(item).strip()]


def read_line_list(text: str) -> list[str]:
    ids: list[str] = []
    for line in text.splitlines():
        clean = line.strip()
        if not clean or _XML_COMMENT.match(clean):
            continue
        ids.append(clean)
    return ids


def read_share_code(text: str) -> list[str]:
    code = text.strip()
    if not code.startswith("RC-"):
        raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "不是 RC- 分享码")
    return decode_share_code(code)


READERS = {
    "modlist_xml": read_modlist_xml,
    "rml": read_rml,
    "savegame": read_savegame,
    "rimpy_xml": read_rimpy_xml,
    "rimsort_json": read_rimsort_json,
    "workshop_ids": read_line_list,
    "text": read_line_list,
    "share_code": read_share_code,
}


def detect_format(text: str) -> str:
    """Best-effort format sniffing for the import drop zone."""
    clean = text.lstrip("\ufeff").strip()
    if clean.startswith("RC-"):
        return "share_code"
    if clean.startswith("{") or clean.startswith("["):
        return "rimsort_json"
    if clean.startswith("<"):
        lowered = clean[:600].lower()
        if "savegame" in lowered:
            return "savegame"
        if "savedmodlist" in lowered or "modsteamids" in lowered:
            return "rml"
        return "modlist_xml" if "modsconfigdata" in lowered or "activemods" in lowered else "rimpy_xml"
    return "text"


def export_load_order(fmt: str, active_ids: list[str]) -> str:
    writer = WRITERS.get(fmt)
    if writer is None:
        raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"unknown format: {fmt}")
    return writer(active_ids)


def import_load_order(fmt: str, text: str) -> list[str]:
    reader = READERS.get(fmt)
    if reader is None:
        raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"unknown format: {fmt}")
    return reader(text)


def export_to_file(fmt: str, active_ids: list[str], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(export_load_order(fmt, active_ids), encoding="utf-8")
    return path

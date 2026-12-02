"""Read Harmony patch targets out of a mod's compiled DLLs.

This is a read-only introspection pass: it never loads or runs mod code. It
uses ``dnfile`` to walk .NET metadata, then:

1. finds ``[HarmonyPatch]`` attributes and ``[HarmonyPrefix/Postfix/...]``
   methods, producing a list of patched game types/methods;
2. maps each target type back to the mod that defines it (when that type is
   shipped by another mod's assembly);
3. emits low-confidence ``loadAfter`` hints for the sorter and a list of
   methods patched by more than one active mod.

The rules are deliberately conservative: only a target that resolves to
another mod's assembly produces a hint, and they are merged at the weakest
non-builtin source strength by the caller.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, cast

_SKIP_DLL_PREFIXES = (
    "0harmony",
    "monomod.",
    "mono.cecil",
    "system.",
    "microsoft.",
    "newtonsoft.",
    "jetbrains.",
)
_SKIP_DLL_NAMES = {"0harmony.dll", "0harmony20.dll"}

_KIND_NAMES = {
    "HarmonyPrefix": "prefix",
    "HarmonyPostfix": "postfix",
    "HarmonyTranspiler": "transpiler",
    "HarmonyFinalizer": "finalizer",
}


def _text(value: Any) -> str:
    return str(value) if value is not None else ""


def _table_name(row: Any) -> str:
    table = getattr(row, "table", None)
    return table.__class__.__name__ if table is not None else ""


def _attr_type_name(pe: Any, attribute_row: Any) -> str:
    """Resolve a CustomAttribute's constructor to ``Namespace.Type``."""
    table_name = _table_name(attribute_row.Type)
    index = getattr(attribute_row.Type, "row_index", None)
    if not table_name or not index:
        return ""
    tables = pe.net.mdtables
    if table_name == "MemberRef":
        member = tables.MemberRef.rows[index - 1]
        class_name = _table_name(member.Class)
        class_index = getattr(member.Class, "row_index", None)
        if not class_name or not class_index:
            return ""
        if class_name == "TypeRef":
            ref = tables.TypeRef.rows[class_index - 1]
            return f"{_text(ref.TypeNamespace)}.{_text(ref.TypeName)}".strip(".")
        if class_name == "TypeDef":
            definition = tables.TypeDef.rows[class_index - 1]
            return f"{_text(definition.TypeNamespace)}.{_text(definition.TypeName)}".strip(".")
    if table_name == "MethodDef":
        # Harmony attributes are normally MemberRefs; a MethodDef ctor means
        # the attribute type lives in this assembly, which is not a Harmony
        # patch marker we can price without more metadata.
        return ""
    return ""


def _read_ser_string(data: bytes, offset: int) -> tuple[str, int] | None:
    if offset >= len(data):
        return None
    first = data[offset]
    if first == 0xFF:
        return ("", offset + 1)
    if first & 0x80 == 0:
        length, used = first, 1
    elif first & 0xC0 == 0x80:
        if offset + 1 >= len(data):
            return None
        length, used = ((first & 0x3F) << 8) | data[offset + 1], 2
    elif first & 0xE0 == 0xC0:
        if offset + 3 >= len(data):
            return None
        length = ((first & 0x1F) << 24) | (data[offset + 1] << 16) | (data[offset + 2] << 8) | data[offset + 3]
        used = 4
    else:
        return None
    start = offset + used
    end = start + length
    if end > len(data):
        return None
    return (data[start:end].decode("utf-8", errors="replace"), end)


def parse_harmony_patch_blob(blob: bytes) -> list[str]:
    """Return the strings carried by a HarmonyPatch custom-attribute blob."""
    if len(blob) < 2 or blob[:2] != b"\x01\x00":
        return []
    values: list[str] = []
    offset = 2
    while offset < len(blob) and len(values) < 4:
        parsed = _read_ser_string(blob, offset)
        if parsed is None:
            break
        text, offset = parsed
        if text:
            values.append(text)
    return values


def _clean_type(value: str) -> str:
    return value.split(",", 1)[0].strip()


def _assembly_of(value: str) -> str:
    parts = value.split(",", 1)
    return parts[1].split(",", 1)[0].strip() if len(parts) > 1 else ""


def _method_rows(pe: Any, type_row: Any) -> list[Any]:
    rows = []
    for index in getattr(type_row, "MethodList", []) or []:
        row = getattr(index, "row", None)
        if row is not None:
            rows.append((getattr(index, "row_index", 0), row))
    return rows


def scan_assembly(path: Path, mod_id: str) -> dict[str, Any]:
    """Return patches/types/assembly info from one DLL."""
    import dnfile

    pe = dnfile.dnPE(str(path))  # type: ignore[no-untyped-call]
    if not pe.net:
        return {"assembly": "", "types": {}, "patches": []}
    tables: Any = cast(Any, pe.net.mdtables)
    assembly = ""
    if getattr(tables, "Assembly", None) and tables.Assembly.rows:
        assembly = _text(tables.Assembly.rows[0].Name)
    type_rows = getattr(getattr(tables, "TypeDef", None), "rows", []) or []
    attribute_rows = getattr(getattr(tables, "CustomAttribute", None), "rows", []) or []
    types: dict[str, str] = {}
    for row in type_rows:
        namespace = _text(row.TypeNamespace)
        name = _text(row.TypeName)
        full = f"{namespace}.{name}".strip(".")
        if full:
            types[full] = mod_id
    # Group attributes by their parent row.
    type_attrs: dict[int, list[Any]] = {}
    method_attrs: dict[int, list[Any]] = {}
    for attribute in attribute_rows:
        table_name = _table_name(attribute.Parent)
        index = getattr(attribute.Parent, "row_index", None)
        if not index:
            continue
        target = type_attrs if table_name == "TypeDef" else method_attrs if table_name == "MethodDef" else None
        if target is not None:
            target.setdefault(index, []).append(attribute)

    patches: list[dict[str, Any]] = []
    for type_index, type_row in enumerate(type_rows, 1):
        type_attributes = type_attrs.get(type_index, [])
        target_strings: list[str] = []
        for attribute in type_attributes:
            if _attr_type_name(pe, attribute).endswith("HarmonyPatch"):
                values = parse_harmony_patch_blob(getattr(attribute.Value, "value", b"") or b"")
                target_strings.extend(values)
        if not target_strings:
            continue
        target_type = _clean_type(target_strings[0])
        target_method = target_strings[1] if len(target_strings) > 1 else ""
        kinds: set[str] = set()
        for _method_index, method_row in _method_rows(pe, type_row):
            method_name = _text(method_row.Name)
            for attribute in method_attrs.get(_method_index, []):
                attr_name = _attr_type_name(pe, attribute).split(".")[-1]
                kind = _KIND_NAMES.get(attr_name)
                if kind:
                    kinds.add(kind)
            lowered = method_name.lower()
            for marker in ("prefix", "postfix", "transpiler", "finalizer"):
                if marker in lowered:
                    kinds.add(marker)
        if not kinds:
            kinds.add("patch")
        patches.append(
            {
                "mod_id": mod_id,
                "target_type": target_type,
                "target_method": target_method,
                "kinds": sorted(kinds),
                "assembly": assembly,
            }
        )
    return {"assembly": assembly, "types": types, "patches": patches}


def scan_mods(mods: dict[str, Any], time_budget: float = 45.0) -> dict[str, Any]:
    """Scan the active mods' DLLs and return patches, conflicts and hints."""
    try:
        import dnfile  # noqa: F401
    except ImportError:
        return {
            "ok": False,
            "error": {"code": "INTERNAL", "message": "dnfile is not installed; run: uv sync --all-extras"},
            "patches": [],
            "conflicts": [],
            "rules": [],
        }
    deadline = time.monotonic() + time_budget
    type_owner: dict[str, str] = {}
    assembly_owner: dict[str, str] = {}
    patches: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    scanned_dlls = 0
    scanned_mods = 0
    for mod_id, mod in mods.items():
        mod_path = getattr(mod, "path", None)
        if mod_path is None:
            continue
        assemblies = Path(mod_path) / "Assemblies"
        if not assemblies.is_dir():
            continue
        mod_dlls = [
            dll for dll in assemblies.rglob("*.dll")
            if dll.name.lower() not in _SKIP_DLL_NAMES
            and not dll.name.lower().startswith(_SKIP_DLL_PREFIXES)
        ]
        if not mod_dlls:
            continue
        scanned_mods += 1
        for dll in mod_dlls:
            if time.monotonic() > deadline:
                errors.append({"path": str(dll), "error": "time budget exceeded"})
                break
            try:
                info = scan_assembly(dll, mod_id)
            except Exception as exc:  # pragma: no cover - malformed third-party DLLs
                errors.append({"path": str(dll), "error": str(exc)[:200]})
                continue
            scanned_dlls += 1
            for full, owner in info["types"].items():
                type_owner.setdefault(full, owner)
            assembly = str(info["assembly"]).lower()
            if assembly:
                assembly_owner.setdefault(assembly, mod_id)
            patches.extend(info["patches"])

    rules: dict[str, dict[str, Any]] = {}
    for patch in patches:
        base_type = patch["target_type"]
        owner = type_owner.get(base_type)
        if owner is None:
            assembly = _assembly_of(patch["target_type"]).lower()
            owner = assembly_owner.get(assembly) if assembly else None
        if owner and owner != patch["mod_id"]:
            key = f"{patch['mod_id']}|{owner}"
            rules.setdefault(
                key,
                {
                    "package_id": patch["mod_id"],
                    "target_id": owner,
                    "reason": f"Harmony patches {base_type} from {owner}",
                },
            )

    conflicts: dict[str, dict[str, set[str]]] = {}
    for patch in patches:
        if not patch["target_method"]:
            continue
        key = f"{patch['target_type']}.{patch['target_method']}"
        by_mod = conflicts.setdefault(key, {})
        by_mod.setdefault(patch["mod_id"], set()).update(patch["kinds"])
    conflict_items = [
        {
            "target": target,
            "mods": sorted(by_mod),
            # 每家的补丁类型:两个 postfix 通常叠加执行,含 prefix/transpiler 才更值得警惕
            "kinds": {mod_id: sorted(kinds) for mod_id, kinds in by_mod.items()},
        }
        for target, by_mod in conflicts.items()
        if len(by_mod) > 1
    ]
    conflict_items.sort(key=lambda item: (-len(item["mods"]), item["target"]))
    return {
        "ok": True,
        "patches": patches,
        "conflicts": conflict_items,
        "rules": list(rules.values()),
        "scanned_mods": scanned_mods,
        "scanned_dlls": scanned_dlls,
        "errors": errors[:30],
    }

"""Game-log parsing, block folding and error attribution.

Parsing/folding behaviour follows RimCrow's block model; attribution patterns
follow BetterModSort's enricher families, applied to log text only (no in-game
hooks).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar

from ...core.models import LogBlock, LogLevel

PACKAGE_ID_PATTERN = re.compile(r"\[([A-Za-z0-9\-_]{2,}\.[A-Za-z0-9\-_]{2,})\]")
FILE_PATTERN = re.compile(r"([\w./\\-]+\.(?:xml|cs|dll))", re.IGNORECASE)
NAMESPACE_PATTERN = re.compile(r"\b([A-Z][A-Za-z0-9]*\.[A-Z][A-Za-z0-9]*(?:\.[A-Za-z0-9]+)*)\b")


@dataclass(slots=True)
class Attribution:
    """One attribution result attached to a log block."""

    kind: str
    evidence: str
    suspect_mods: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "kind": self.kind,
            "evidence": self.evidence,
            "suspect_mods": self.suspect_mods,
        }


def _level_for(line: str) -> LogLevel:
    if line.startswith(("EXCEPTION", "Exception")):
        return LogLevel.EXCEPTION
    if "error" in line.lower()[:60]:
        return LogLevel.ERROR
    if "warning" in line.lower()[:60]:
        return LogLevel.WARNING
    return LogLevel.UNKNOWN


class Enricher:
    """Base class: test a block's text and return an attribution or None."""

    kind: ClassVar[str] = "generic"

    def match(self, message: str, details: str) -> Attribution | None:  # pragma: no cover
        raise NotImplementedError


class DefConfigErrorEnricher(Enricher):
    kind = "def_config_error"

    _pattern = re.compile(r"Config error in ([^:]+): (.*)")

    def match(self, message: str, details: str) -> Attribution | None:
        found = self._pattern.search(message)
        if not found:
            return None
        return Attribution(kind=self.kind, evidence=found.group(0)[:200], suspect_mods=_mods_in(message + details))


class XmlErrorEnricher(Enricher):
    kind = "xml_error"

    _pattern = re.compile(r"XML error|XML syntax|Malformed", re.IGNORECASE)

    def match(self, message: str, details: str) -> Attribution | None:
        if not self._pattern.search(message):
            return None
        files = FILE_PATTERN.findall(details or message)[:3]
        return Attribution(kind=self.kind, evidence="; ".join(files), suspect_mods=_mods_in(message + details))


class CrossReferenceErrorEnricher(Enricher):
    kind = "cross_reference_missing"

    _pattern = re.compile(r"Could not resolve cross-reference|cross-reference", re.IGNORECASE)

    def match(self, message: str, details: str) -> Attribution | None:
        if not self._pattern.search(message):
            return None
        return Attribution(kind=self.kind, evidence=message[:200], suspect_mods=_mods_in(message + details))


class FilePathEnricher(Enricher):
    kind = "file_path"

    def match(self, message: str, details: str) -> Attribution | None:
        files = FILE_PATTERN.findall(details or message)
        if not files:
            return None
        namespaces = NAMESPACE_PATTERN.findall(details or message)[:3]
        return Attribution(
            kind=self.kind,
            evidence="; ".join([*files[:3], *namespaces]),
            suspect_mods=_mods_in(message + details),
        )


def build_assembly_index(mods: dict[str, Any]) -> dict[str, str]:
    """Map lower-case assembly (DLL) names to owning package ids.

    Behaviour follows BetterModSort's ``DllLookupTool`` (Apache-2.0): scan each
    installed mod's ``Assemblies/`` folder so error stack frames can be mapped
    back to the mod that shipped the DLL.
    """
    index: dict[str, str] = {}
    for package_id, mod in mods.items():
        mod_path = getattr(mod, "path", None) or (mod.get("path") if isinstance(mod, dict) else None)
        if not mod_path:
            continue
        assemblies_dir = Path(mod_path) / "Assemblies"
        if not assemblies_dir.exists():
            continue
        try:
            for dll in assemblies_dir.glob("*.dll"):
                index.setdefault(dll.stem.lower(), package_id)
        except OSError:
            continue
    return index


class AssemblyNameEnricher(Enricher):
    """Attribute errors via DLL/assembly names found in stack traces."""

    kind = "dll_stack_frame"

    def __init__(self, assembly_index: dict[str, str]) -> None:
        self._index = {name.lower(): pid for name, pid in assembly_index.items()}

    def match(self, message: str, details: str) -> Attribution | None:
        if not self._index:
            return None
        text = message + "\n" + (details or "")
        suspects: list[str] = []
        evidence: list[str] = []
        for token in set(ASSEMBLY_TOKEN.findall(text)):
            pid = self._index.get(token.lower())
            if pid and pid not in suspects:
                suspects.append(pid)
                evidence.append(token)
        if not suspects:
            return None
        return Attribution(
            kind=self.kind,
            evidence="; ".join(evidence[:5]),
            suspect_mods=suspects[:10],
        )


ASSEMBLY_TOKEN = re.compile(r"\b([A-Za-z_][A-Za-z0-9_.]{2,48}\.(?:dll|exe))\b")


class CombatExtendedErrorEnricher(Enricher):
    kind = "combat_extended"

    _pattern = re.compile(r"CombatExtended|Combat Extended", re.IGNORECASE)

    def match(self, message: str, details: str) -> Attribution | None:
        text = message + details
        if not self._pattern.search(text):
            return None
        return Attribution(kind=self.kind, evidence=message[:200], suspect_mods=_mods_in(text))


DEFAULT_ENRICHERS: list[Enricher] = [
    DefConfigErrorEnricher(),
    XmlErrorEnricher(),
    CrossReferenceErrorEnricher(),
    CombatExtendedErrorEnricher(),
    FilePathEnricher(),
]


def _mods_in(text: str) -> list[str]:
    return sorted({match.lower() for match in PACKAGE_ID_PATTERN.findall(text)})[:10]


def parse_log_text(
    text: str,
    enrichers: list[Enricher] | None = None,
) -> list[LogBlock]:
    """Parse raw log text into folded, attributed blocks."""
    active_enrichers = enrichers if enrichers is not None else DEFAULT_ENRICHERS
    lines = text.splitlines()
    blocks: list[LogBlock] = []
    current_lines: list[str] = []
    current_level: LogLevel = LogLevel.UNKNOWN

    def flush() -> None:
        if not current_lines:
            return
        message = current_lines[0]
        details = "\n".join(current_lines[1:])
        fingerprint = _fingerprint(message)
        for block in blocks:
            if block.message == fingerprint:
                block.count += 1
                block.raw_lines.extend(_line_numbers(current_lines, lines))
                return
        mods = _mods_in(message + details)
        files = FILE_PATTERN.findall(details or message)[:10]
        namespaces = NAMESPACE_PATTERN.findall(details or message)[:10]
        attributions = [
            enrichment.to_dict()
            for enrichment in (
                enricher.match(message, details) for enricher in active_enrichers
            )
            if enrichment is not None
        ]
        known = attributions[0]["kind"] if attributions else None
        blocks.append(
            LogBlock(
                id=f"block-{len(blocks)}",
                level=current_level,
                message=message[:300],
                details=details[:4000],
                count=1,
                raw_lines=_line_numbers(current_lines, lines),
                target_line=_line_numbers(current_lines, lines)[0] if current_lines else 0,
                related_mods=mods,
                related_files=files,
                related_namespaces=namespaces,
                known_pattern=str(known) if known else None,
                diagnosis="; ".join(str(item["kind"]) for item in attributions),
            )
        )

    for line in lines:
        stripped = line.rstrip()
        if not stripped:
            continue
        is_head = _is_block_head(stripped)
        if is_head:
            flush()
            current_lines = [stripped]
            current_level = _level_for(stripped)
        else:
            if not current_lines:
                current_lines = [stripped]
                current_level = _level_for(stripped)
            else:
                current_lines.append(stripped)
    flush()
    return blocks


def _is_block_head(line: str) -> bool:
    return bool(re.match(r"^(EXCEPTION|Exception|Could not|XML|Config error|Error|Warning)", line))


def _fingerprint(message: str) -> str:
    return re.sub(r"\d+", "N", message.strip())[:300]


def _line_numbers(block_lines: list[str], all_lines: list[str]) -> list[int]:
    if not block_lines:
        return []
    head = block_lines[0]
    for index, line in enumerate(all_lines, start=1):
        if line.rstrip() == head:
            return [index]
    return [0]


def summarize_errors(blocks: list[LogBlock]) -> dict[str, object]:
    """Aggregate blocks by level and pattern for a compact summary."""
    by_level: dict[str, int] = {}
    by_pattern: dict[str, int] = {}
    suspect_mods: dict[str, int] = {}
    for block in blocks:
        by_level[block.level.value] = by_level.get(block.level.value, 0) + block.count
        if block.known_pattern:
            by_pattern[block.known_pattern] = by_pattern.get(block.known_pattern, 0) + block.count
        for mod in block.related_mods:
            suspect_mods[mod] = suspect_mods.get(mod, 0) + block.count
    return {
        "total_blocks": len(blocks),
        "total_repeat_count": sum(by_level.values()),
        "by_level": by_level,
        "by_pattern": dict(sorted(by_pattern.items(), key=lambda kv: -kv[1])),
        "suspect_mods": dict(sorted(suspect_mods.items(), key=lambda kv: -kv[1])[:20]),
    }

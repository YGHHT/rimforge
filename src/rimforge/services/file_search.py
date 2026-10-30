"""Content search across installed mod folders (RimCrow FileSearch semantics).

Scans text files under the mods roots for a query, honouring an extension
whitelist and skip-list so binary assets never enter the scan. Results are
capped on both file count and total characters so huge workshops stay snappy.
"""

from __future__ import annotations

import fnmatch
import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

TEXT_EXTENSIONS = {
    ".xml", ".json", ".cs", ".txt", ".md", ".log", ".yaml", ".yml", ".ini",
    ".cfg", ".toml", ".def", ".props", ".shader", ".vsh", ".psh", ".html", ".js",
}
BINARY_NAMES = {"thumbs.db", "desktop.ini"}

DEFAULT_TIME_BUDGET = 8.0
DEFAULT_IGNORE_FILE = "search_ignore.json"


def load_ignore_rules(data_root: Path) -> list[str]:
    """读 data/search_ignore.json;不存在 = 空列表,不创建文件(§10)。

    字符串数组;含 ``*``/``**`` 视为 glob,否则视为相对 Mods 根的目录前缀;
    大小写统一不敏感。
    """
    path = Path(data_root) / "data" / DEFAULT_IGNORE_FILE
    if not path.exists():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(payload, list):
        return []
    return [str(entry) for entry in payload if str(entry).strip()]


def is_ignored(rel_path: str, rules: list[str]) -> bool:
    """rel_path 为相对模组根的 posix 路径;先目录前缀再 glob,统一小写比较。"""
    normalized = rel_path.replace("\\", "/").lower()
    for rule in rules:
        rule_norm = rule.replace("\\", "/").lower().strip("/")
        if "*" in rule or "?" in rule:
            if fnmatch.fnmatch(normalized, rule_norm) or fnmatch.fnmatch(
                normalized, f"{rule_norm}/*"
            ):
                return True
        elif normalized.startswith(f"{rule_norm}/") or normalized == rule_norm:
            return True
    return False
DEFAULT_FILE_CAP = 30_000
DEFAULT_FILE_SIZE = 512_000
DEFAULT_HITS_CAP = 400


@dataclass(slots=True)
class SearchHit:
    package_id: str
    file: str
    line: int
    text: str

    def to_public(self) -> dict[str, object]:
        return {"package_id": self.package_id, "file": self.file, "line": self.line, "text": self.text}


@dataclass(slots=True)
class SearchOutcome:
    hits: list[SearchHit] = field(default_factory=list)
    files_scanned: int = 0
    truncated: bool = False

    def to_public(self) -> dict[str, object]:
        return {
            "items": [hit.to_public() for hit in self.hits],
            "total": len(self.hits),
            "files_scanned": self.files_scanned,
            "truncated": self.truncated,
        }


def search_mod_content(
    mods: dict[str, Path],
    query: str,
    *,
    scope_ids: list[str] | None = None,
    extensions: list[str] | None = None,
    regex: bool = False,
    case_sensitive: bool = False,
    time_budget: float = DEFAULT_TIME_BUDGET,
    ignore_rules: list[str] | None = None,
) -> SearchOutcome:
    """Search file contents; ``mods`` maps package id → mod folder path."""
    needle = query.strip()
    if not needle:
        return SearchOutcome()
    wanted = {ext.lower() for ext in (extensions or []) if ext.strip()}
    if not wanted:
        wanted = TEXT_EXTENSIONS
    matcher: Callable[[str], bool]
    if regex:
        flags = 0 if case_sensitive else re.IGNORECASE
        try:
            pattern = re.compile(needle, flags)
        except re.error as exc:
            raise ValueError(f"invalid regex: {exc}") from exc
        matcher = lambda text: bool(pattern.search(text))  # noqa: E731
    elif case_sensitive:
        matcher = lambda text: needle in text  # noqa: E731
    else:
        lowered = needle.lower()
        matcher = lambda text: lowered in text.lower()  # noqa: E731

    selected = (
        {pid: path for pid, path in mods.items() if pid in set(scope_ids or [])}
        if scope_ids
        else mods
    )
    outcome = SearchOutcome()
    deadline = time.monotonic() + time_budget
    for package_id, root in selected.items():
        if time.monotonic() > deadline or outcome.truncated:
            break
        if root is None or not root.exists():
            continue
        try:
            iterator = root.rglob("*")
            for path in iterator:
                if time.monotonic() > deadline:
                    outcome.truncated = True
                    break
                if path.suffix.lower() not in wanted or path.name.lower() in BINARY_NAMES:
                    continue
                if ignore_rules and is_ignored(str(path.relative_to(root)), ignore_rules):
                    continue  # 先 ext 筛再 ignore 筛(§10 实现注)
                try:
                    if path.stat().st_size > DEFAULT_FILE_SIZE:
                        continue
                    outcome.files_scanned += 1
                    if outcome.files_scanned > DEFAULT_FILE_CAP:
                        outcome.truncated = True
                        break
                    text = path.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                for number, line in enumerate(text.splitlines(), start=1):
                    if matcher(line):
                        outcome.hits.append(
                            SearchHit(
                                package_id=package_id,
                                file=str(path.relative_to(root)),
                                line=number,
                                text=line.strip()[:300],
                            )
                        )
                        if len(outcome.hits) >= DEFAULT_HITS_CAP:
                            outcome.truncated = True
                            return outcome
        except OSError:
            continue
    return outcome


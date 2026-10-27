"""Read tools: load order, mods, rules, conflicts, diagnostics, log errors."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from ...core.diagnosis import diagnose_load_order
from ...core.errors import ErrorCode, RimForgeError
from ...core.models import EffectiveRules, Mod, ModRule
from ...core.rules import merge_rules, rules_from_mod
from ...core.sorter import build_issues_payload, sort_mods
from ...core.tokens import normalize_package_id
from ...services.logs import parse_log_text, summarize_errors
from ...services.snapshots import SnapshotService


class GetActiveModListArgs(BaseModel):
    pass


class GetLoadOrderArgs(BaseModel):
    pass


class SearchModsArgs(BaseModel):
    query: str = ""
    limit: int = 50


class GetModInfoArgs(BaseModel):
    package_id: str


class GetModRulesArgs(BaseModel):
    package_id: str


class DiagnoseLoadOrderArgs(BaseModel):
    include_sort_preview: bool = False


class ListLogFilesArgs(BaseModel):
    pass


class ReadLogBlocksArgs(BaseModel):
    file: str
    levels: list[str] = Field(default_factory=list)
    limit: int = 50


class GetErrorSummaryArgs(BaseModel):
    file: str


class GetGroupModsArgs(BaseModel):
    group_name: str


class ReadContext:
    """Everything read tools need to answer queries."""

    def __init__(
        self,
        mods: dict[str, Mod],
        active_ids: list[str],
        log_files: dict[str, str] | None = None,
        snapshots: SnapshotService | None = None,
        user_rules: dict[str, list[ModRule]] | None = None,
        rules_db: Any | None = None,
        user_data: Any | None = None,
        groups: Any | None = None,
    ) -> None:
        self.mods = mods
        self.active_ids = active_ids
        self.log_files = log_files or {}
        self.snapshots = snapshots
        self.user_rules = user_rules or {}
        self.rules_db = rules_db
        self.user_data = user_data
        self.groups = groups

    def merged_rules(self, mods: dict[str, Mod] | None = None) -> dict[str, EffectiveRules]:
        """Per-mod rules including persisted user rules."""
        mods = mods if mods is not None else self.mods
        rules: dict[str, EffectiveRules] = {}
        for pid, mod in mods.items():
            lists = [rules_from_mod(mod)]
            extra = self.user_rules.get(pid)
            if extra:
                lists.append(extra)
            rules[pid] = merge_rules(pid, lists)
        return rules


def _effective_rules(context: ReadContext, package_id: str) -> EffectiveRules:
    mod = context.mods.get(normalize_package_id(package_id))
    if mod is None:
        raise RimForgeError(ErrorCode.NOT_FOUND, f"unknown mod: {package_id}")
    lists = [rules_from_mod(mod)]
    extra = context.user_rules.get(mod.package_id)
    if extra:
        lists.append(extra)
    return merge_rules(mod.package_id, lists)


def build_read_tools() -> list[tuple[str, str, Any, type[BaseModel] | None, Any]]:
    """Return (name, description, handler, input_model, factory) tuples."""
    return []


def register_read_tools(
    registry: Any,
    context: ReadContext,
) -> None:
    """Register every read tool bound to a context."""
    from ..registry import ToolScope, ToolSpec

    def get_active_mod_list() -> dict[str, Any]:
        return {
            "active_ids": context.active_ids,
            "count": len(context.active_ids),
        }

    def get_load_order() -> dict[str, Any]:
        return {
            "active_ids": context.active_ids,
            "version_token": str(len(context.active_ids)),
        }

    def search_mods(query: str = "", limit: int = 50) -> dict[str, Any]:
        normalized = query.strip().lower()
        matches = [
            {
                "package_id": mod.package_id,
                "name": mod.name,
                "author": mod.author,
                "version": mod.version,
                "source": mod.source.value,
                "enabled": mod.enabled,
            }
            for mod in context.mods.values()
            if not normalized
            or normalized in mod.package_id.lower()
            or normalized in mod.name.lower()
        ]
        return {"items": matches[:limit], "total": len(matches)}

    def get_mod_info(package_id: str) -> dict[str, Any]:
        mod = context.mods.get(normalize_package_id(package_id))
        if mod is None:
            raise RimForgeError(ErrorCode.NOT_FOUND, f"unknown mod: {package_id}")
        dumped: dict[str, Any] = mod.model_dump(mode="json")
        return dumped

    def get_mod_rules(package_id: str) -> dict[str, Any]:
        effective = _effective_rules(context, package_id)
        dumped: dict[str, Any] = effective.model_dump(mode="json")
        return dumped

    def get_conflicts() -> dict[str, Any]:
        issues = diagnose_load_order(context.active_ids, context.mods, context.merged_rules())
        return {"items": [issue.model_dump(mode="json") for issue in issues]}

    def diagnose_order(include_sort_preview: bool = False) -> dict[str, Any]:
        rules = context.merged_rules()
        payload: dict[str, Any] = {
            "issues": [issue.model_dump(mode="json") for issue in diagnose_load_order(context.active_ids, context.mods, rules)]
        }
        if include_sort_preview:
            active_mods = {pid: context.mods[pid] for pid in context.active_ids if pid in context.mods}
            result = sort_mods(active_mods, rules)
            payload["sort_preview"] = build_issues_payload(result)
        return payload

    def list_log_files() -> dict[str, Any]:
        return {
            "items": [
                {"name": name, "size_chars": len(text)}
                for name, text in sorted(context.log_files.items())
            ]
        }

    def read_log_blocks(file: str, levels: list[str], limit: int = 50) -> dict[str, Any]:
        text = context.log_files.get(file)
        if text is None:
            raise RimForgeError(ErrorCode.NOT_FOUND, f"unknown log file: {file}")
        blocks = parse_log_text(text)
        if levels:
            wanted = {level.upper() for level in levels}
            blocks = [block for block in blocks if block.level.value in wanted]
        return {"items": [block.model_dump(mode="json") for block in blocks[:limit]]}

    def get_error_summary(file: str) -> dict[str, Any]:
        text = context.log_files.get(file)
        if text is None:
            raise RimForgeError(ErrorCode.NOT_FOUND, f"unknown log file: {file}")
        return summarize_errors(parse_log_text(text))

    def get_rules_db_status() -> dict[str, Any]:
        if context.rules_db is None:
            return {"installed": False, "entry_count": 0}
        return dict(context.rules_db.status().to_public())

    def get_mod_user_data(package_id: str) -> dict[str, Any]:
        pid = normalize_package_id(package_id)
        payload: dict[str, Any] = {"package_id": pid}
        if context.user_data is not None:
            payload.update(context.user_data.get(pid))
        member_groups = [
            group.name
            for group in (context.groups.list() if context.groups is not None else [])
            if pid in [str(item).lower() for item in getattr(group, "package_ids", [])]
        ]
        payload["groups"] = member_groups
        return payload

    def get_group_mods(group_name: str) -> dict[str, Any]:
        if context.groups is None:
            raise RimForgeError(ErrorCode.NOT_FOUND, "groups are not wired into this context")
        wanted = group_name.strip().lower()
        for group in context.groups.list():
            if str(getattr(group, "name", "")).strip().lower() == wanted:
                members = [str(item).lower() for item in getattr(group, "package_ids", [])]
                return {"group": group.name, "package_ids": members, "count": len(members)}
        raise RimForgeError(ErrorCode.NOT_FOUND, f"unknown group: {group_name}")

    read_only = frozenset({ToolScope.READ})
    specs = [
        ToolSpec(name="get_active_mod_list", description="Return the ordered active mod list.", handler=get_active_mod_list, scopes=read_only),
        ToolSpec(name="get_load_order", description="Return the load order with a version token.", handler=get_load_order, scopes=read_only),
        ToolSpec(name="search_mods", description="Search mods by package id or name.", handler=search_mods, input_model=SearchModsArgs, scopes=read_only),
        ToolSpec(name="get_mod_info", description="Return metadata for one mod.", handler=get_mod_info, input_model=GetModInfoArgs, scopes=read_only),
        ToolSpec(name="get_mod_rules", description="Return merged effective rules for one mod.", handler=get_mod_rules, input_model=GetModRulesArgs, scopes=read_only),
        ToolSpec(name="get_conflicts", description="List conflicts, missing dependencies and violations.", handler=get_conflicts, scopes=read_only),
        ToolSpec(name="diagnose_load_order", description="Diagnose the active load order; optionally include a sort preview.", handler=diagnose_order, input_model=DiagnoseLoadOrderArgs, scopes=read_only),
        ToolSpec(name="list_log_files", description="List available game log files.", handler=list_log_files, scopes=read_only),
        ToolSpec(name="read_log_blocks", description="Read folded, attributed error blocks from a log file.", handler=read_log_blocks, input_model=ReadLogBlocksArgs, scopes=read_only),
        ToolSpec(name="get_error_summary", description="Aggregate a log file's errors by level, pattern and suspect mods.", handler=get_error_summary, input_model=GetErrorSummaryArgs, scopes=read_only),
        ToolSpec(name="get_rules_db_status", description="Return community rules database status (installed, entries, freshness).", handler=get_rules_db_status, scopes=read_only),
        ToolSpec(name="get_mod_user_data", description="Return per-mod user data: alias, tags, color, note, custom type and groups.", handler=get_mod_user_data, input_model=GetModInfoArgs, scopes=read_only),
        ToolSpec(name="get_group_mods", description="Return the mod list of one user group.", handler=get_group_mods, input_model=GetGroupModsArgs, scopes=read_only),
    ]

    for spec in specs:
        registry.register(spec)

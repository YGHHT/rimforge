"""Write tools: the AI submission loop (submit -> user confirm in UI -> apply).

Whitelist (docs/mcp-sort-transfer.md §7.4, extended 2026-11 by user decision):
the AI-facing write tools are ``submit_load_order`` and ``submit_alias_draft`` —
both produce DRAFTS and never write. plan/alias apply, rollback and rule writes
are UI bridge actions; ``list_snapshots`` is read semantics and stays registered
for convenience.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from ...core.diagnosis import diagnose_load_order
from ...core.errors import ErrorCode, RimForgeError
from ...core.models import EffectiveRules, Mod, ModRule
from ...core.plan import (
    MAX_SUBMIT_ENTRIES,
    PlanStore,
    constraint_conflicts,
    constraints_to_rules,
)
from ...core.rules import merge_rules, rules_from_mod
from ...core.sorter import sort_mods
from ...core.tokens import normalize_package_id
from ...services.alias_drafts import MAX_ALIAS_ITEMS, AliasDraftItem, AliasDraftStore
from ...services.load_order import LoadOrderStore
from ...services.snapshots import SnapshotService

MAX_NOTE_CHARS = 200


class SubmitLoadOrderArgs(BaseModel):
    """§7.5: order (resolved full order) and/or constraints (BMS contract)."""

    order: list[str] = Field(default_factory=list)
    constraints: list[dict[str, Any]] = Field(default_factory=list)
    strategy: str = "weighted-topological"
    note: str = Field(default="", max_length=MAX_NOTE_CHARS)
    reasons: list[dict[str, str]] = Field(default_factory=list)
    source_model: str = ""


class SubmitAliasDraftArgs(BaseModel):
    """AI alias batch generation results (RimCrow mod_alias_generation contract)."""

    items: list[AliasDraftItem] = Field(default_factory=list)
    note: str = Field(default="", max_length=MAX_NOTE_CHARS)
    source_model: str = ""


class ListSnapshotsArgs(BaseModel):
    limit: int = 50


class WriteContext:
    """Everything write tools need: current order, mods, snapshot store."""

    def __init__(
        self,
        mods: dict[str, Mod],
        store: LoadOrderStore,
        snapshots: SnapshotService,
        plan_store: PlanStore | None = None,
        user_rules: dict[str, list[ModRule]] | None = None,
        rules_store: Any | None = None,
        tier_zero_extra: Any | None = None,
        alias_drafts: AliasDraftStore | None = None,
    ) -> None:
        self.mods = mods
        self.store = store
        self.snapshots = snapshots
        self.plan_store = plan_store or PlanStore()
        self.user_rules = user_rules or {}
        self.rules_store = rules_store
        self.tier_zero_extra = tier_zero_extra
        self.alias_drafts = alias_drafts or AliasDraftStore()

    def merged_rules(
        self,
        mods: dict[str, Mod] | None = None,
        extra: dict[str, list[ModRule]] | None = None,
    ) -> dict[str, EffectiveRules]:
        """Per-mod rules: native + optional draft constraints + persisted user rules."""
        mods = mods if mods is not None else self.mods
        extra = extra or {}
        rules: dict[str, EffectiveRules] = {}
        for pid, mod in mods.items():
            lists: list[list[ModRule]] = [rules_from_mod(mod)]
            draft = extra.get(pid)
            if draft:
                lists.append(draft)
            persisted = self.user_rules.get(pid)
            if persisted:
                lists.append(persisted)
            rules[pid] = merge_rules(pid, lists)
        return rules


def _resolve_entry(raw: str, mods: dict[str, Mod]) -> str | None:
    """R8 loose parsing: normalized packageId or mod name -> canonical pid."""
    candidate = normalize_package_id(raw)
    if candidate in mods:
        return candidate
    lowered = raw.strip().lower()
    for pid, mod in mods.items():
        if pid.lower() == lowered or mod.name.lower() == lowered:
            return pid
    return None


def register_write_tools(registry: Any, context: WriteContext) -> None:
    """Register the submission-loop write tools (whitelist per §7.4)."""
    from ..registry import ToolScope, ToolSpec

    write_scope = frozenset({ToolScope.READ, ToolScope.WRITE})

    def submit_load_order(
        order: list[str] | None = None,
        constraints: list[dict[str, Any]] | None = None,
        strategy: str = "weighted-topological",
        note: str = "",
        reasons: list[dict[str, str]] | None = None,
        source_model: str = "",
    ) -> dict[str, Any]:
        """Submit an AI-sorted load order or soft constraints as a DRAFT plan.

        Never writes ModsConfig.xml: the user confirms (or ignores) the plan in
        the RimForge UI (R1–R3). Unknown entries never reject; they land in
        ``unknown_ids`` and one summary warning line (§7.5).
        """
        entries = [str(item) for item in (order or [])]
        constraint_list = list(constraints or [])
        if not entries and not constraint_list:
            raise RimForgeError(
                ErrorCode.INVALID_ARGUMENT,
                "order and constraints cannot both be empty",
            )
        if len(entries) > MAX_SUBMIT_ENTRIES:
            raise RimForgeError(
                ErrorCode.INVALID_ARGUMENT,
                f"order exceeds {MAX_SUBMIT_ENTRIES} entries",
            )
        if len(set(entries)) != len(entries):
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "order contains duplicate entries")

        current = context.store.read()
        before = [pid for pid in current.active_ids if pid in context.mods]

        warnings: list[str] = []
        unknown_ids: list[str] = []
        unknown_from_input: list[str] = []
        resolved: list[str] = []
        seen: set[str] = set()
        for raw in entries:
            pid = _resolve_entry(raw, context.mods)
            if pid is None:
                unknown_from_input.append(raw)
                candidate = normalize_package_id(raw) or raw
                if candidate not in unknown_ids:
                    unknown_ids.append(candidate)
                continue
            if pid in seen:
                continue
            seen.add(pid)
            resolved.append(pid)

        extra_rules, constraint_unknown = constraints_to_rules(constraint_list, context.mods)
        for pid in constraint_unknown:
            if pid not in unknown_ids:
                unknown_ids.append(pid)

        if entries:
            # order wins; constraints are archived for the user to adopt (§7.5)
            after = resolved
            if constraint_list:
                warnings.extend(constraint_conflicts(resolved, constraint_list))
        else:
            # constraints-only: inject constraints, internal sorter does the sort (BMS)
            active_mods = {pid: context.mods[pid] for pid in before}
            rules = context.merged_rules(active_mods, extra=extra_rules)
            tier_extra_fn = getattr(context, "tier_zero_extra", None)
            result = sort_mods(
                active_mods, rules, strategy=strategy,
                tier_zero_extra=tier_extra_fn() if tier_extra_fn else None,
            )
            after = list(result.sorted_ids)

        if unknown_ids:
            warnings.append(f"本次提交含 {len(unknown_ids)} 个未知模组,见 unknown_ids")

        issues = (
            diagnose_load_order(after, context.mods, context.merged_rules(extra=extra_rules))
            if after
            else []
        )
        plan = context.plan_store.create(
            source="mcp",
            before=before,
            after=after,
            note=note,
            reasons=reasons or [],
            constraints=constraint_list,
            warnings=warnings,
            unknown_ids=unknown_ids,
            unknown_from_input=unknown_from_input,
            issues=issues,
        )
        return {
            "plan_id": plan.plan_id,
            "base_fingerprint": plan.base_fingerprint,
            "before": plan.before,
            "after": plan.after,
            "changes": plan.changes,
            "warnings": plan.warnings,
            "unknown_ids": plan.unknown_ids,
            "issues": [issue.model_dump(mode="json") for issue in plan.issues],
        }

    def list_snapshots(limit: int = 50) -> dict[str, Any]:
        return {
            "items": [vars(snapshot) for snapshot in context.snapshots.list(limit=limit)]
        }

    def submit_alias_draft(
        items: list[AliasDraftItem] | None = None,
        note: str = "",
        source_model: str = "",
    ) -> dict[str, Any]:
        """Submit AI-generated aliases/notes as a DRAFT (RimCrow review-modal flow).

        Never writes user data: the user reviews, edits and applies the draft in
        the RimForge UI. Unknown package ids are kept in ``unknown_ids`` and never
        reject the whole submission; empty alias/note are preserved so the reviewer
        can see where the AI had insufficient information.
        """
        draft_items = [AliasDraftItem.model_validate(item) for item in (items or [])]
        if not draft_items:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "items cannot be empty")
        if len(draft_items) > MAX_ALIAS_ITEMS:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"items exceed {MAX_ALIAS_ITEMS} entries")

        unknown_ids: list[str] = []
        resolved_items: list[AliasDraftItem] = []
        seen: set[str] = set()
        for item in draft_items:
            pid = _resolve_entry(item.package_id, context.mods)
            if pid is None:
                candidate = normalize_package_id(item.package_id) or item.package_id
                if candidate not in unknown_ids:
                    unknown_ids.append(candidate)
                continue
            if pid in seen:
                continue
            seen.add(pid)
            resolved_items.append(
                AliasDraftItem(
                    package_id=pid,
                    alias=item.alias.strip(),
                    note=item.note.strip(),
                )
            )
        if not resolved_items and not unknown_ids:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "no usable items in submission")
        draft = context.alias_drafts.create(
            items=resolved_items,
            unknown_ids=unknown_ids,
            note=note,
            source_model=source_model,
        )
        return {
            "draft_id": draft.draft_id,
            "item_count": len(draft.items),
            "unknown_ids": draft.unknown_ids,
            "message": "草稿已提交，等待用户在 RimForge UI 中审阅应用",
        }

    specs = [
        ToolSpec(
            name="submit_load_order",
            description=(
                "Submit an AI-sorted load order and/or soft constraints as a DRAFT plan. "
                "Never writes; the user confirms in the RimForge UI."
            ),
            handler=submit_load_order,
            input_model=SubmitLoadOrderArgs,
            scopes=write_scope,
            read_only=False,
            idempotent=False,
        ),
        ToolSpec(
            name="submit_alias_draft",
            description=(
                "Submit AI-generated mod aliases/notes as a DRAFT. Never writes user data; "
                "the user reviews and applies the draft in the RimForge UI. Each item needs "
                "package_id (from get_alias_brief) plus optional alias and note — empty strings "
                "mean 'insufficient information' and are shown to the reviewer as empty. "
                "Unknown package ids land in unknown_ids and never reject the submission."
            ),
            handler=submit_alias_draft,
            input_model=SubmitAliasDraftArgs,
            scopes=write_scope,
            read_only=False,
            idempotent=False,
        ),
        ToolSpec(
            name="list_snapshots",
            description="List stored load-order snapshots.",
            handler=list_snapshots,
            input_model=ListSnapshotsArgs,
            scopes=frozenset({ToolScope.READ}),
        ),
    ]
    for spec in specs:
        registry.register(spec)

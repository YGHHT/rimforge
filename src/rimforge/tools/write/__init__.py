"""Write tools: the sorting loop (sort -> preview -> apply -> rollback)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from ...core.errors import ErrorCode, RimForgeError
from ...core.models import EffectiveRules, Mod, ModRule
from ...core.plan import PlanPayload, PlanStore
from ...core.rules import merge_rules, rules_from_mod
from ...core.sorter import build_issues_payload, sort_mods
from ...core.tokens import normalize_package_id
from ...services.load_order import LoadOrderStore
from ...services.snapshots import SnapshotService


class SortLoadOrderArgs(BaseModel):
    strategy: str = "weighted-topological"
    apply: bool = False
    confirm: bool = False


class ApplyFixArgs(BaseModel):
    plan_id: str
    confirm: bool = False


class RollbackArgs(BaseModel):
    snapshot_id: str
    confirm: bool = False


class ListSnapshotsArgs(BaseModel):
    limit: int = 50


class AddUserRulesArgs(BaseModel):
    constraints: list[dict[str, Any]] = Field(default_factory=list)
    confirm: bool = False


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
    ) -> None:
        self.mods = mods
        self.store = store
        self.snapshots = snapshots
        self.plan_store = plan_store or PlanStore()
        self.user_rules = user_rules or {}
        self.rules_store = rules_store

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


def register_write_tools(
    registry: Any,
    context: WriteContext,
) -> None:
    """Register the sorting-loop write tools."""
    from ..registry import ToolScope, ToolSpec

    write_scope = frozenset({ToolScope.READ, ToolScope.WRITE})

    def sort_load_order(
        strategy: str = "weighted-topological",
        apply: bool = False,
        confirm: bool = False,
    ) -> dict[str, Any]:
        current = context.store.read()
        active_mods = {
            pid: context.mods[pid] for pid in current.active_ids if pid in context.mods
        }
        rules = context.merged_rules(active_mods)
        result = sort_mods(active_mods, rules, strategy=strategy)
        payload = build_issues_payload(result)
        payload["before"] = current.active_ids
        if not apply:
            payload["mode"] = "dry-run"
            return payload
        if not confirm:
            raise RimForgeError(
                ErrorCode.TOOL_NEEDS_CONFIRMATION,
                "sort_load_order requires confirm=true to write",
            )
        snapshot = context.snapshots.create(
            context.store.mods_config_path, reason="sort_load_order", source="mcp"
        )
        context.store.write(result.sorted_ids)
        payload["mode"] = "applied"
        payload["snapshot_id"] = snapshot.snapshot_id
        return payload

    def preview_fix(actions: list[dict[str, Any]], source: str = "user") -> dict[str, Any]:
        if not actions:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "actions must not be empty")
        current = context.store.read()
        after = list(current.active_ids)
        for action in actions:
            action_type = str(action.get("type", ""))
            package_id = normalize_package_id(str(action.get("package_id", "")))
            if action_type == "enable_mod":
                if package_id in context.mods and package_id not in after:
                    after.append(package_id)
            elif action_type == "disable_mod":
                after = [pid for pid in after if pid != package_id]
            else:
                raise RimForgeError(
                    ErrorCode.INVALID_ARGUMENT,
                    f"unsupported action type: {action_type}",
                )
        snapshot = context.snapshots.create(
            context.store.mods_config_path, reason=f"preview_fix:{source}", source=source
        )
        plan = context.plan_store.create(
            before=current.active_ids,
            after=after,
            snapshot_id=snapshot.snapshot_id,
        )
        return PlanPayload(
            plan_id=plan.plan_id,
            snapshot_id=plan.snapshot_id,
            before=plan.before,
            after=plan.after,
            changes=plan.changes,
            warnings=[issue.model_dump(mode="json") for issue in plan.warnings],
        ).model_dump(mode="json")

    def apply_fix(plan_id: str, confirm: bool = False) -> dict[str, Any]:
        if not confirm:
            raise RimForgeError(
                ErrorCode.TOOL_NEEDS_CONFIRMATION,
                "apply_fix requires confirm=true",
            )
        try:
            plan = context.plan_store.get(plan_id)
        except KeyError as exc:
            raise RimForgeError(ErrorCode.NOT_FOUND, f"unknown plan: {plan_id}") from exc
        try:
            plan = context.plan_store.consume(plan_id, plan.snapshot_id)
        except ValueError as exc:
            raise RimForgeError(ErrorCode.PLAN_MISMATCH, str(exc)) from exc
        snapshot = context.snapshots.create(
            context.store.mods_config_path,
            reason=f"apply_fix:{plan.plan_id}",
            source="mcp",
        )
        context.store.write(plan.after)
        return {
            "applied": True,
            "plan_id": plan.plan_id,
            "snapshot_id": snapshot.snapshot_id,
            "changes": plan.changes,
        }

    def rollback(snapshot_id: str, confirm: bool = False) -> dict[str, Any]:
        if not confirm:
            raise RimForgeError(
                ErrorCode.TOOL_NEEDS_CONFIRMATION,
                "rollback requires confirm=true",
            )
        target = context.snapshots.get(snapshot_id)
        safety = context.snapshots.restore(snapshot_id, context.store.mods_config_path)
        return {
            "restored_snapshot_id": target.snapshot_id,
            "safety_snapshot_id": safety.snapshot_id,
        }

    def add_user_rules(
        constraints: list[dict[str, Any]], confirm: bool = False
    ) -> dict[str, Any]:
        """Apply AI-suggested soft constraints (BetterModSort contract).

        Each constraint: ``{package_id, loadBefore?, loadAfter?, incompatibleWith?}``.
        Unknown package ids land in ``warnings`` but never block; rules persist
        in ``data/user_rules.json`` and merge below native rules.
        """
        if context.rules_store is None:
            raise RimForgeError(
                ErrorCode.INVALID_ARGUMENT, "user rules store is not wired into this context"
            )
        if not constraints:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "constraints must not be empty")
        if not confirm:
            raise RimForgeError(
                ErrorCode.TOOL_NEEDS_CONFIRMATION,
                "add_user_rules requires confirm=true",
            )
        applied = 0
        warnings: list[str] = []
        for constraint in constraints:
            owner = normalize_package_id(str(constraint.get("package_id", "")))
            if not owner:
                warnings.append("constraint missing package_id, skipped")
                continue
            if owner not in context.mods:
                warnings.append(f"unknown mod: {owner}（规则已写入，排序时不生效）")
            for key in ("loadBefore", "loadAfter", "incompatibleWith"):
                targets = constraint.get(key) or []
                if isinstance(targets, str):
                    targets = [targets]
                for target in targets:
                    clean = normalize_package_id(str(target))
                    if not clean:
                        continue
                    context.rules_store.add(owner, key, clean)
                    applied += 1
        return {
            "applied": applied,
            "warnings": warnings,
            "rules": context.rules_store.all(),
        }

    def remove_user_rules(
        constraints: list[dict[str, Any]], confirm: bool = False
    ) -> dict[str, Any]:
        """Remove soft constraints previously added by add_user_rules."""
        if context.rules_store is None:
            raise RimForgeError(
                ErrorCode.INVALID_ARGUMENT, "user rules store is not wired into this context"
            )
        if not constraints:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "constraints must not be empty")
        if not confirm:
            raise RimForgeError(
                ErrorCode.TOOL_NEEDS_CONFIRMATION,
                "remove_user_rules requires confirm=true",
            )
        removed = 0
        for constraint in constraints:
            owner = normalize_package_id(str(constraint.get("package_id", "")))
            if not owner:
                continue
            for key in ("loadBefore", "loadAfter", "incompatibleWith"):
                targets = constraint.get(key) or []
                if isinstance(targets, str):
                    targets = [targets]
                for target in targets:
                    clean = normalize_package_id(str(target))
                    if clean and context.rules_store.remove(owner, key, clean):
                        removed += 1
        return {"removed": removed, "rules": context.rules_store.all()}

    def list_snapshots(limit: int = 50) -> dict[str, Any]:
        return {
            "items": [vars(snapshot) for snapshot in context.snapshots.list(limit=limit)]
        }

    specs = [
        ToolSpec(
            name="sort_load_order",
            description="Sort the active load order. Dry-run by default; apply=true + confirm=true writes after a snapshot.",
            handler=sort_load_order,
            input_model=SortLoadOrderArgs,
            scopes=write_scope,
            read_only=False,
        ),
        ToolSpec(
            name="preview_fix",
            description="Build a dry-run change plan from actions (enable_mod / disable_mod). Returns plan_id + snapshot_id + diff.",
            handler=preview_fix,
            scopes=write_scope,
            read_only=False,
        ),
        ToolSpec(
            name="apply_fix",
            description="Apply a plan from preview_fix. Requires confirm=true; snapshots before writing.",
            handler=apply_fix,
            input_model=ApplyFixArgs,
            scopes=write_scope,
            read_only=False,
            destructive=True,
            idempotent=False,
        ),
        ToolSpec(
            name="rollback",
            description="Restore a snapshot; the current state is snapshotted first so restores are reversible.",
            handler=rollback,
            input_model=RollbackArgs,
            scopes=write_scope,
            read_only=False,
            destructive=True,
            idempotent=False,
        ),
        ToolSpec(
            name="add_user_rules",
            description="Add AI-suggested soft constraints (loadBefore/loadAfter/incompatibleWith) for a package. Requires confirm=true.",
            handler=add_user_rules,
            input_model=AddUserRulesArgs,
            scopes=write_scope,
            read_only=False,
        ),
        ToolSpec(
            name="remove_user_rules",
            description="Remove user rules previously added. Requires confirm=true.",
            handler=remove_user_rules,
            input_model=AddUserRulesArgs,
            scopes=write_scope,
            read_only=False,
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



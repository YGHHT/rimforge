"""Change plans: draft tickets between a proposal (AI or UI) and user-confirmed apply.

Lifecycle (docs/mcp-sort-transfer.md §7.1):
``proposed → reviewed → applied → rolled_back``. Plans live in memory only;
a consumed plan that applied successfully is kept in history for audit
chaining and the toast undo button. Nothing here ever writes ModsConfig.xml.
"""

from __future__ import annotations

import hashlib
import json
import threading
import uuid
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from .errors import ErrorCode, RimForgeError
from .models import Issue, Mod, ModRule, RuleSource, RuleType
from .tokens import normalize_package_id

MAX_SUBMIT_ENTRIES = 4096


class PlanStatus(StrEnum):
    """Draft plan lifecycle (§7.1)."""

    PROPOSED = "proposed"
    REVIEWED = "reviewed"
    APPLIED = "applied"
    ROLLED_BACK = "rolled_back"


class ChangePlan(BaseModel):
    """A pending (or applied) change plan; applying it is always a separate step."""

    plan_id: str
    status: PlanStatus = PlanStatus.PROPOSED
    kind: str = "sort"  # "sort" = AI 交卷(排序页横幅);"fix" = 诊断页引导修复(就地确认)
    source: str = "ui"  # "mcp" = AI submission, "ui" = user action
    note: str = ""
    reasons: list[dict[str, str]] = Field(default_factory=list)
    constraints: list[dict[str, Any]] = Field(default_factory=list)
    # Anchor: order of resolved mods at submission time (unknown items excluded, §7.5).
    before: list[str] = Field(default_factory=list)
    after: list[str] = Field(default_factory=list)
    changes: list[dict[str, Any]] = Field(default_factory=list)
    # Submission-level soft notices, one sentence each (§7.5).
    warnings: list[str] = Field(default_factory=list)
    unknown_ids: list[str] = Field(default_factory=list)
    unknown_from_input: list[str] = Field(default_factory=list)
    issues: list[Issue] = Field(default_factory=list)
    base_fingerprint: str = ""
    created_at: datetime
    applied_snapshot_id: str | None = None
    applied_at: datetime | None = None


def order_fingerprint(order: list[str]) -> str:
    """Stable short hash of a resolved order; stale detection only (§7.5)."""
    return hashlib.sha256(json.dumps(order).encode("utf-8")).hexdigest()[:16]


def diff_orders(before: list[str], after: list[str]) -> list[dict[str, Any]]:
    """Diff two resolved orders into ``changes[]`` entries (§7.5)."""
    before_set = set(before)
    after_set = set(after)
    moves = [
        {"package_id": package_id, "from": before.index(package_id), "to": after.index(package_id)}
        for package_id in after
        if package_id in before_set and before.index(package_id) != after.index(package_id)
    ]
    return [
        *({"op": "add", "package_id": package_id} for package_id in sorted(after_set - before_set)),
        *(
            {"op": "remove", "package_id": package_id}
            for package_id in sorted(before_set - after_set)
        ),
        *({"op": "move", **move} for move in moves),
    ]


def constraints_to_rules(
    constraints: list[dict[str, Any]],
    mods: dict[str, Mod],
) -> tuple[dict[str, list[ModRule]], list[str]]:
    """Parse BMS-shaped soft constraints into per-mod user rules (§7.5).

    Unknown package ids never raise; they are collected into the unresolved
    list so callers can surface them (loose parsing, R5/R8).
    """
    extra: dict[str, list[ModRule]] = {}
    unresolved: list[str] = []
    seen: set[str] = set()
    for constraint in constraints:
        owner = normalize_package_id(str(constraint.get("package_id", "")))
        if not owner:
            continue
        if owner not in mods and owner not in seen:
            unresolved.append(owner)
            seen.add(owner)
        rule_list = extra.setdefault(owner, [])
        for key, rule_type in (
            ("loadBefore", RuleType.LOAD_BEFORE),
            ("loadAfter", RuleType.LOAD_AFTER),
            ("incompatibleWith", RuleType.INCOMPATIBLE),
        ):
            targets = constraint.get(key) or []
            if isinstance(targets, str):
                targets = [targets]
            for target in targets:
                clean = normalize_package_id(str(target))
                if not clean:
                    continue
                if clean not in mods and clean not in seen:
                    unresolved.append(clean)
                    seen.add(clean)
                rule_list.append(
                    ModRule(target_id=clean, rule_type=rule_type, source=RuleSource.USER)
                )
    return extra, unresolved


def constraint_conflicts(order: list[str], constraints: list[dict[str, Any]]) -> list[str]:
    """One warning line per constraint that contradicts the submitted order (§7.5 note ①)."""
    out: list[str] = []
    index = {pid: i for i, pid in enumerate(order)}
    for constraint in constraints:
        owner = normalize_package_id(str(constraint.get("package_id", "")))
        if owner not in index:
            continue
        for target_raw in constraint.get("loadBefore") or []:
            target = normalize_package_id(str(target_raw))
            if target in index and index[target] < index[owner]:
                out.append(f"约束冲突:{owner} 要求在 {target} 之前,但提交顺序相反")
        for target_raw in constraint.get("loadAfter") or []:
            target = normalize_package_id(str(target_raw))
            if target in index and index[owner] < index[target]:
                out.append(f"约束冲突:{owner} 要求在 {target} 之后,但提交顺序相反")
        for target_raw in constraint.get("incompatibleWith") or []:
            target = normalize_package_id(str(target_raw))
            if target in index and target != owner:
                out.append(f"约束冲突:{owner} 与 {target} 标记互斥,但提交顺序同时启用")
    return out


class PlanStore:
    """In-memory store of pending change plans plus applied history.

    Thread-safe: the MCP HTTP server shares this instance with the UI bridge
    in one process (§7.4); concurrent confirms of the same plan resolve to
    exactly one winner via atomic consume (§7.5 implementation note ④).
    """

    def __init__(self) -> None:
        self._pending: dict[str, ChangePlan] = {}
        self._history: dict[str, ChangePlan] = {}
        self._lock = threading.Lock()

    def create(
        self,
        *,
        source: str,
        before: list[str],
        after: list[str],
        kind: str = "sort",
        note: str = "",
        reasons: list[dict[str, str]] | None = None,
        constraints: list[dict[str, Any]] | None = None,
        warnings: list[str] | None = None,
        unknown_ids: list[str] | None = None,
        unknown_from_input: list[str] | None = None,
        issues: list[Issue] | None = None,
    ) -> ChangePlan:
        """Create a draft plan in the ``proposed`` state."""
        plan = ChangePlan(
            plan_id=uuid.uuid4().hex,
            status=PlanStatus.PROPOSED,
            kind=kind,
            source=source,
            note=note,
            reasons=reasons or [],
            constraints=constraints or [],
            before=list(before),
            after=list(after),
            changes=diff_orders(before, after),
            warnings=warnings or [],
            unknown_ids=unknown_ids or [],
            unknown_from_input=unknown_from_input or [],
            issues=issues or [],
            base_fingerprint=order_fingerprint(before),
            created_at=datetime.now(UTC),
        )
        with self._lock:
            self._pending[plan.plan_id] = plan
        return plan

    def get_pending(self, plan_id: str) -> ChangePlan:
        """Return a pending plan or raise ``PLAN_NOT_FOUND`` (§7.5 error table)."""
        with self._lock:
            plan = self._pending.get(plan_id)
        if plan is None:
            raise RimForgeError(
                ErrorCode.PLAN_NOT_FOUND,
                f"plan not found or already consumed: {plan_id}",
            )
        return plan

    def find(self, plan_id: str) -> ChangePlan | None:
        """Return a pending or historical plan; ``None`` when unknown."""
        with self._lock:
            return self._pending.get(plan_id) or self._history.get(plan_id)

    def mark_reviewed(self, plan_id: str) -> None:
        """UI opened the detail overlay: ``proposed → reviewed`` (§7.1)."""
        with self._lock:
            plan = self._pending.get(plan_id)
            if plan is not None and plan.status is PlanStatus.PROPOSED:
                plan.status = PlanStatus.REVIEWED

    def consume(self, plan_id: str) -> ChangePlan:
        """Atomically pop a pending plan for apply/reject.

        A second concurrent confirm of the same plan gets ``PLAN_NOT_FOUND``
        because the plan is already gone (§7.5 implementation note ④).
        """
        with self._lock:
            try:
                return self._pending.pop(plan_id)
            except KeyError as exc:
                raise RimForgeError(
                    ErrorCode.PLAN_NOT_FOUND,
                    f"plan not found or already consumed: {plan_id}",
                ) from exc

    def restore(self, plan: ChangePlan) -> None:
        """Put back a consumed plan whose apply failed before anything was written."""
        with self._lock:
            self._pending[plan.plan_id] = plan

    def complete(self, plan: ChangePlan, applied_snapshot_id: str) -> ChangePlan:
        """Record a successful apply into history (consume no longer means gone, §7.1)."""
        plan.status = PlanStatus.APPLIED
        plan.applied_snapshot_id = applied_snapshot_id
        plan.applied_at = datetime.now(UTC)
        with self._lock:
            self._history[plan.plan_id] = plan
        return plan

    def pending(self) -> list[ChangePlan]:
        with self._lock:
            return sorted(self._pending.values(), key=lambda p: p.created_at)

    def history(self) -> list[ChangePlan]:
        with self._lock:
            return sorted(
                self._history.values(),
                key=lambda p: (p.applied_at or p.created_at),
                reverse=True,
            )

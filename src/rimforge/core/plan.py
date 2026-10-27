"""Change plans: dry-run ticketing between preview and apply."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field

from .models import ChangePlan, Issue


class PreviewRequest(BaseModel):
    """Request payload for previewing a set of actions."""

    actions: list[dict[str, Any]]
    source: str = "user"


class PlanStore:
    """In-memory store of pending change plans."""

    def __init__(self) -> None:
        self._plans: dict[str, ChangePlan] = {}

    def create(
        self,
        before: list[str],
        after: list[str],
        snapshot_id: str,
        warnings: list[Issue] | None = None,
    ) -> ChangePlan:
        plan = ChangePlan(
            plan_id=uuid.uuid4().hex,
            snapshot_id=snapshot_id,
            before=list(before),
            after=list(after),
            changes=_diff(before, after),
            warnings=warnings or [],
            created_at=datetime.now(UTC),
        )
        self._plans[plan.plan_id] = plan
        return plan

    def get(self, plan_id: str) -> ChangePlan:
        try:
            return self._plans[plan_id]
        except KeyError as exc:
            raise KeyError(f"unknown plan: {plan_id}") from exc

    def consume(self, plan_id: str, snapshot_id: str) -> ChangePlan:
        plan = self.get(plan_id)
        if plan.snapshot_id != snapshot_id:
            raise ValueError(f"plan {plan_id} is not bound to snapshot {snapshot_id}")
        del self._plans[plan_id]
        return plan


def _diff(before: list[str], after: list[str]) -> list[dict[str, Any]]:
    """Describe the difference between two orders."""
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


class PlanPayload(BaseModel):
    """Serialized plan returned to clients."""

    plan_id: str
    snapshot_id: str
    before: list[str] = Field(default_factory=list)
    after: list[str] = Field(default_factory=list)
    changes: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[dict[str, Any]] = Field(default_factory=list)

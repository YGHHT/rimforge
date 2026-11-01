"""AI 别名草稿存储 —— PlanStore 生命周期语义的别名版。

MCP ``submit_alias_draft`` 产草稿(proposed),用户在 UI 审阅后应用(写
user_data.alias/note)或忽略;AI 永不直接写用户数据。线程安全:MCP HTTP
server 与 UI bridge 共享同一实例。
"""

from __future__ import annotations

import threading
import uuid
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class AliasDraftStatus(StrEnum):
    PROPOSED = "proposed"
    APPLIED = "applied"
    REJECTED = "rejected"


class AliasDraftItem(BaseModel):
    """单条别名建议;alias/note 允许为空(AI 信息不足时可留空)。"""

    package_id: str
    alias: str = Field(default="", max_length=80)
    note: str = Field(default="", max_length=300)


class AliasDraft(BaseModel):
    draft_id: str
    status: AliasDraftStatus = AliasDraftStatus.PROPOSED
    source: str = "mcp"
    note: str = ""
    source_model: str = ""
    created_at: str = ""
    items: list[AliasDraftItem] = Field(default_factory=list)
    unknown_ids: list[str] = Field(default_factory=list)


MAX_ALIAS_ITEMS = 500


class AliasDraftStore:
    """In-memory 草稿池:proposed → (applied | rejected);consume 原子取走。"""

    def __init__(self) -> None:
        self._pending: dict[str, AliasDraft] = {}
        self._history: dict[str, AliasDraft] = {}
        self._lock = threading.Lock()

    def create(
        self,
        *,
        items: list[AliasDraftItem],
        unknown_ids: list[str] | None = None,
        source: str = "mcp",
        note: str = "",
        source_model: str = "",
    ) -> AliasDraft:
        draft = AliasDraft(
            draft_id=uuid.uuid4().hex,
            source=source,
            note=note,
            source_model=source_model,
            created_at=datetime.now(UTC).isoformat(),
            items=list(items),
            unknown_ids=list(unknown_ids or []),
        )
        with self._lock:
            self._pending[draft.draft_id] = draft
        return draft

    def get_pending(self, draft_id: str) -> AliasDraft:
        with self._lock:
            draft = self._pending.get(draft_id)
        if draft is None:
            from ..core.errors import ErrorCode, RimForgeError

            raise RimForgeError(ErrorCode.PLAN_NOT_FOUND, f"unknown alias draft: {draft_id}")
        return draft

    def find(self, draft_id: str) -> AliasDraft | None:
        with self._lock:
            return self._pending.get(draft_id) or self._history.get(draft_id)

    def pending(self) -> list[AliasDraft]:
        with self._lock:
            return sorted(self._pending.values(), key=lambda draft: draft.created_at)

    def history(self) -> list[AliasDraft]:
        with self._lock:
            return sorted(self._history.values(), key=lambda draft: draft.created_at)

    def consume(self, draft_id: str) -> AliasDraft:
        """原子取出 pending 草稿(并发应用同一草稿只有一个赢家)。"""
        with self._lock:
            draft = self._pending.pop(draft_id, None)
        if draft is None:
            from ..core.errors import ErrorCode, RimForgeError

            raise RimForgeError(ErrorCode.PLAN_NOT_FOUND, f"unknown alias draft: {draft_id}")
        return draft

    def mark_applied(self, draft: AliasDraft) -> AliasDraft:
        draft.status = AliasDraftStatus.APPLIED
        with self._lock:
            self._history[draft.draft_id] = draft
        return draft

    def mark_rejected(self, draft: AliasDraft) -> AliasDraft:
        draft.status = AliasDraftStatus.REJECTED
        with self._lock:
            self._history[draft.draft_id] = draft
        return draft

    def dump(self, draft: AliasDraft) -> dict[str, Any]:
        payload = draft.model_dump(mode="json")
        payload["item_count"] = len(draft.items)
        return payload

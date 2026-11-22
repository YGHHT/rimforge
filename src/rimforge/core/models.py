"""Domain models shared by the tool layer, MCP server and UI bridge."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class ModSource(StrEnum):
    """Where a mod instance comes from."""

    WORKSHOP = "workshop"
    LOCAL = "local"
    SELF = "self"
    CORE = "core"


class Mod(BaseModel):
    """A mod instance visible in a profile."""

    package_id: str
    name: str
    author: str = ""
    version: str = ""
    description: str = ""
    source: ModSource = ModSource.LOCAL
    path: Path | None = None
    preview_path: str = ""
    dependencies: list[str] = Field(default_factory=list)
    # 依赖的展示信息(声明里的 displayName / 工坊地址),用于把诊断消息写成人话。
    dependency_details: dict[str, dict[str, str]] = Field(default_factory=dict)
    load_after: list[str] = Field(default_factory=list)
    load_before: list[str] = Field(default_factory=list)
    incompatible_with: list[str] = Field(default_factory=list)
    supported_versions: list[str] = Field(default_factory=list)
    enabled: bool = False


class RuleType(StrEnum):
    """Rule kinds supported by the sorter."""

    LOAD_AFTER = "loadAfter"
    LOAD_BEFORE = "loadBefore"
    INCOMPATIBLE = "incompatibleWith"
    TOP = "top"
    BOTTOM = "bottom"
    FORCE_AFTER = "forceLoadAfter"
    FORCE_BEFORE = "forceLoadBefore"


class RuleSource(StrEnum):
    """Origin of a rule, ordered from weakest to strongest."""

    BUILTIN = "builtin"
    WORKSHOP = "workshop"
    DYNAMIC = "dynamic"
    USER = "user"
    COMMUNITY = "community"
    NATIVE = "native"


class ModRule(BaseModel):
    """A single effective rule entry."""

    target_id: str
    rule_type: RuleType
    source: RuleSource
    version_requirement: str | None = None
    is_force: bool = False
    comment: str = ""


class EffectiveRules(BaseModel):
    """Merged rules for one mod, including weight information."""

    package_id: str
    rules: list[ModRule] = Field(default_factory=list)
    base_weight: int = 500
    weight_shift: int = 0
    absolute: str | None = None


class LoadOrder(BaseModel):
    """The ordered active mod list plus an optimistic-concurrency token."""

    active_ids: list[str] = Field(default_factory=list)
    version_token: str = ""


class LogLevel(StrEnum):
    """Normalized game-log severity."""

    ERROR = "ERROR"
    WARNING = "WARNING"
    EXCEPTION = "EXCEPTION"
    UNKNOWN = "UNKNOWN"


class LogBlock(BaseModel):
    """A deduplicated log error block."""

    id: str
    level: LogLevel
    message: str
    details: str = ""
    count: int = 1
    raw_lines: list[int] = Field(default_factory=list)
    target_line: int = 0
    related_mods: list[str] = Field(default_factory=list)
    related_files: list[str] = Field(default_factory=list)
    related_namespaces: list[str] = Field(default_factory=list)
    known_pattern: str | None = None
    diagnosis: str = ""


class IssueSeverity(StrEnum):
    """Severity of a diagnostic issue."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class Issue(BaseModel):
    """A diagnostic issue with optional suggested actions."""

    id: str
    severity: IssueSeverity
    type: str
    mods: list[str] = Field(default_factory=list)
    message: str
    evidence: str = ""
    suggested_actions: list[str] = Field(default_factory=list)
    # 软警告:仍是 warning,但前端按低强度渲染——Waylith(1.7+)官方对 1.6 模组
    # 有向后兼容,声明过 ≥1.6 的版本不匹配属于「大概率没事」(RimSort #2615 语义)
    soft: bool = False


class PlanAction(BaseModel):
    """One action inside a change plan."""

    type: str
    payload: dict[str, Any] = Field(default_factory=dict)


class ChangePlan(BaseModel):
    """A dry-run change plan bound to a snapshot."""

    plan_id: str
    snapshot_id: str
    before: list[str] = Field(default_factory=list)
    after: list[str] = Field(default_factory=list)
    changes: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[Issue] = Field(default_factory=list)
    created_at: datetime

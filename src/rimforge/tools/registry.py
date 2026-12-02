"""ToolLayer: the single business entry point shared by the UI and MCP."""

from __future__ import annotations

import builtins
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from pydantic import BaseModel

from ..core.errors import ErrorCode, RimForgeError


class ToolScope(StrEnum):
    """Permission scope required to call a tool.

    ``ADMIN`` is reserved for apply/rollback-style operations that touch disk or
    user data. No tool uses it today and MCP keys are never issued with it — the
    UI bridge is the only caller. It exists so a future admin tool cannot be
    smuggled in under the ``write`` (draft-only) scope.
    """

    READ = "read"
    WRITE = "write"
    ADMIN = "admin"


@dataclass(frozen=True, slots=True)
class ToolSpec:
    """A declarative tool definition."""

    name: str
    description: str
    handler: Callable[..., Any]
    input_model: type[BaseModel] | None = None
    scopes: frozenset[ToolScope] = frozenset({ToolScope.READ})
    read_only: bool = True
    destructive: bool = False
    idempotent: bool = True

    @property
    def tier(self) -> ToolScope:
        """Highest scope this tool needs; used for catalog grouping/UX."""
        if ToolScope.ADMIN in self.scopes:
            return ToolScope.ADMIN
        if ToolScope.WRITE in self.scopes:
            return ToolScope.WRITE
        return ToolScope.READ

    def input_schema(self) -> dict[str, Any]:
        """Return a JSON schema for the tool arguments."""
        if self.input_model is None:
            return {"type": "object", "properties": {}, "additionalProperties": False}
        schema = self.input_model.model_json_schema()
        schema.pop("title", None)
        return schema


class ToolRegistry:
    """In-memory registry of tool specs."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        """Register a tool; duplicate names are a programming error."""
        if spec.name in self._tools:
            raise ValueError(f"duplicate tool: {spec.name}")
        self._tools[spec.name] = spec

    def get(self, name: str) -> ToolSpec:
        """Return a tool or raise a structured NOT_FOUND error."""
        try:
            return self._tools[name]
        except KeyError as exc:
            raise RimForgeError(ErrorCode.NOT_FOUND, f"unknown tool: {name}") from exc

    def list(self) -> builtins.list[ToolSpec]:
        """Return tools sorted by name for stable output."""
        return [self._tools[name] for name in sorted(self._tools)]

    def names(self) -> builtins.list[str]:
        return sorted(self._tools)

    def call(
        self,
        name: str,
        arguments: dict[str, Any] | None = None,
        granted_scopes: frozenset[ToolScope] | None = None,
    ) -> Any:
        """Validate arguments and invoke a tool."""
        spec = self.get(name)
        if granted_scopes is not None and not spec.scopes.issubset(granted_scopes):
            raise RimForgeError(
                ErrorCode.FORBIDDEN,
                f"tool requires scopes: {sorted(scope.value for scope in spec.scopes)}",
            )
        payload = arguments or {}
        if spec.input_model is None:
            validated: dict[str, Any] = {}
        else:
            validated = spec.input_model.model_validate(payload).model_dump()
        return spec.handler(**validated)

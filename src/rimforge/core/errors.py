"""Structured error contract shared by the tool layer and MCP server."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel


class ErrorCode(StrEnum):
    """Stable machine-readable error codes."""

    INVALID_ARGUMENT = "INVALID_ARGUMENT"
    NOT_FOUND = "NOT_FOUND"
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    CONFLICT = "CONFLICT"
    TOOL_NEEDS_CONFIRMATION = "TOOL_NEEDS_CONFIRMATION"
    PLAN_MISMATCH = "PLAN_MISMATCH"
    PLAN_NOT_FOUND = "PLAN_NOT_FOUND"
    SNAPSHOT_FAILED = "SNAPSHOT_FAILED"
    IO_ERROR = "IO_ERROR"
    INTERNAL = "INTERNAL"


class ErrorEnvelope(BaseModel):
    """Error payload returned to clients; never contains a traceback."""

    code: str
    message: str
    detail: str = ""


class RimForgeError(Exception):
    """Domain error carrying a stable code."""

    def __init__(self, code: ErrorCode, message: str, detail: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.detail = detail

    def to_envelope(self) -> ErrorEnvelope:
        return ErrorEnvelope(code=self.code.value, message=self.message, detail=self.detail)

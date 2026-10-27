from __future__ import annotations

from typing import Any

import pytest
from pydantic import BaseModel

from rimforge.core.errors import ErrorCode, RimForgeError
from rimforge.tools.registry import ToolRegistry, ToolScope, ToolSpec


class EchoArgs(BaseModel):
    message: str


def echo(message: str) -> dict[str, Any]:
    return {"echo": message}


def test_register_and_call() -> None:
    registry = ToolRegistry()
    registry.register(
        ToolSpec(
            name="echo",
            description="echo",
            handler=echo,
            input_model=EchoArgs,
        )
    )
    assert registry.names() == ["echo"]
    assert registry.call("echo", {"message": "hi"}) == {"echo": "hi"}


def test_duplicate_registration_rejected() -> None:
    registry = ToolRegistry()
    spec = ToolSpec(name="echo", description="echo", handler=echo, input_model=EchoArgs)
    registry.register(spec)
    with pytest.raises(ValueError):
        registry.register(spec)


def test_unknown_tool() -> None:
    registry = ToolRegistry()
    with pytest.raises(RimForgeError) as exc:
        registry.get("nope")
    assert exc.value.code is ErrorCode.NOT_FOUND


def test_scope_enforced() -> None:
    registry = ToolRegistry()
    registry.register(
        ToolSpec(
            name="write_tool",
            description="write",
            handler=lambda: None,
            scopes=frozenset({ToolScope.READ, ToolScope.WRITE}),
            read_only=False,
            destructive=True,
        )
    )
    with pytest.raises(RimForgeError) as exc:
        registry.call("write_tool", {}, granted_scopes=frozenset({ToolScope.READ}))
    assert exc.value.code is ErrorCode.FORBIDDEN


def test_input_schema() -> None:
    registry = ToolRegistry()
    registry.register(
        ToolSpec(name="echo", description="echo", handler=echo, input_model=EchoArgs)
    )
    schema = registry.get("echo").input_schema()
    assert schema["type"] == "object"
    assert "message" in schema["properties"]

from __future__ import annotations

from rimforge.tools.builtin import build_registry


def test_builtin_registry() -> None:
    registry = build_registry()
    assert registry.names() == ["get_capabilities", "ping"]


def test_ping() -> None:
    registry = build_registry()
    assert registry.call("ping", {"message": "hello"})["pong"] == "hello"


def test_capabilities() -> None:
    registry = build_registry()
    payload = registry.call("get_capabilities", {})
    assert payload["name"] == "rimforge-mcp"
    assert "stdio" in payload["transports"]

"""Built-in tool catalogue.

P0 exposes two diagnostic tools so MCP connectivity can be verified end to end.
Domain tools are added in P4 (read) and P5 (write).
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from .. import __version__
from .registry import ToolRegistry, ToolScope, ToolSpec


class PingArgs(BaseModel):
    """Arguments for the health-check tool."""

    message: str = "ping"


def ping(message: str = "ping") -> dict[str, Any]:
    """Return a pong payload."""
    return {"pong": message, "version": __version__}


def get_capabilities() -> dict[str, Any]:
    """Describe the current server surface."""
    return {
        "name": "rimforge-mcp",
        "version": __version__,
        "phase": "P0",
        "transports": ["stdio", "streamable-http"],
        "scopes": ["read", "write"],
        "read_tools": ["ping", "get_capabilities"],
        "write_tools": [],
        "notes": "Domain read tools land in P4; sorting write tools land in P5.",
    }


def build_registry() -> ToolRegistry:
    """Create the default tool registry."""
    registry = ToolRegistry()
    registry.register(
        ToolSpec(
            name="ping",
            description="Health check. Returns pong and the server version.",
            handler=ping,
            input_model=PingArgs,
            scopes=frozenset({ToolScope.READ}),
        )
    )
    registry.register(
        ToolSpec(
            name="get_capabilities",
            description="Describe the MCP server surface and implemented phase.",
            handler=get_capabilities,
            scopes=frozenset({ToolScope.READ}),
        )
    )
    return registry

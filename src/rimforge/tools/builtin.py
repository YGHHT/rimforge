"""Built-in tool catalogue.

``ping`` proves connectivity end to end; ``get_capabilities`` is the machine
readable permission map (derived from the registry, never hardcoded).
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


def get_capabilities(registry: ToolRegistry) -> dict[str, Any]:
    """Describe the live server surface — counts and names come from the registry."""
    tiers: dict[str, list[str]] = {"read": [], "write": [], "admin": []}
    for spec in registry.list():
        tiers[spec.tier.value].append(spec.name)
    return {
        "name": "rimforge-mcp",
        "version": __version__,
        "transports": ["stdio", "streamable-http"],
        "scopes": ["read", "write", "admin"],
        "tiers": {
            "read": {
                "description": "Read-only queries. The default on every transport.",
                "tools": tiers["read"],
            },
            "write": {
                "description": (
                    "Draft submission only. These tools never write files or user data; "
                    "the user reviews and applies the draft in the RimForge UI."
                ),
                "tools": tiers["write"],
            },
            "admin": {
                "description": (
                    "Reserved for apply/rollback/rule writes. Never issued to MCP clients; "
                    "only the UI bridge can call these."
                ),
                "tools": tiers["admin"],
            },
        },
        "counts": {name: len(items) for name, items in tiers.items()},
        "read_tools": tiers["read"],
        "write_tools": tiers["write"],
        "notes": (
            "stdio never receives write scope. HTTP without a key is read-only and only "
            "while no key has ever been issued. Key scopes are resolved per request and "
            "filter tools/list."
        ),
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
            description=(
                "Describe the MCP server surface: per-tier tool names and counts "
                "(read / write drafts / reserved admin)."
            ),
            handler=lambda: get_capabilities(registry),
            scopes=frozenset({ToolScope.READ}),
        )
    )
    return registry

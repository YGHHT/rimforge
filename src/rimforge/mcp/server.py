"""MCP server construction and transports (mcp SDK 2.x API).

The tool catalogue comes from :class:`rimforge.tools.registry.ToolRegistry`, so
the MCP server never duplicates business logic.
"""

from __future__ import annotations

import contextvars
import json
from contextlib import suppress
from typing import Any

from pydantic import BaseModel

from ..core.errors import RimForgeError
from ..tools.registry import ToolRegistry, ToolScope

SERVER_NAME = "rimforge-mcp"
INSTRUCTIONS = (
    "RimForge is a RimWorld mod manager. Tools expose the active load order, "
    "mod metadata, effective rules, game-log errors, load-order diagnostics, "
    "texture pipeline status and translation language packs. Read-only access "
    "is the default; the two write tools require a client key with the 'write' "
    "scope and both produce DRAFTS for the user to confirm in the RimForge UI — "
    "they never write files or user data directly.\n\n"
    "Recommended sorting loop: get_sort_brief (one-shot overview) → "
    "get_error_summary (attributed to mods) → get_mod_rules for suspects → "
    "submit_load_order with the full resolved order and/or pairwise soft "
    "constraints → the user reviews and applies the draft in the UI.\n\n"
    "Alias workflow (RimCrow semantics): get_alias_brief returns the mod "
    "inventory with current user alias/note → generate friendly aliases and "
    "newbie-oriented notes per package_id (keep [author]/(Continued) style "
    "metadata brackets, skip mods that already have an alias, never fabricate) "
    "→ submit_alias_draft with one item per mod. Empty alias/note fields mean "
    "'insufficient information'.\n\n"
    "Unknown package ids are reported in warnings/unknown_ids and never block "
    "a submission."
)

# Per-request scopes / key name for transports that authenticate per call (HTTP).
REQUEST_SCOPES: contextvars.ContextVar[frozenset[ToolScope] | None] = contextvars.ContextVar(
    "rimforge_request_scopes", default=None
)
REQUEST_KEY: contextvars.ContextVar[str] = contextvars.ContextVar("rimforge_request_key", default="")


def shape_result(result: Any) -> dict[str, Any]:
    """Apply the stable result contract: object, items, or value."""
    if isinstance(result, BaseModel):
        return {"value": result.model_dump(mode="json")}
    if isinstance(result, dict):
        return result
    if isinstance(result, (list, tuple)):
        return {
            "items": [
                item.model_dump(mode="json") if isinstance(item, BaseModel) else item
                for item in result
            ]
        }
    return {"value": result}


def _tool_payload(spec: Any) -> Any:
    from mcp.types import Tool, ToolAnnotations

    # 注解以 ToolSpec 声明为准,不靠工具名前缀猜:
    # name-heuristic 曾把 search_mods 标成非只读、把 submit_* 标成幂等。
    annotations = ToolAnnotations(
        read_only_hint=spec.read_only,
        destructive_hint=spec.destructive,
        idempotent_hint=spec.idempotent,
    )
    return Tool(
        name=spec.name,
        description=spec.description,
        input_schema=spec.input_schema(),
        annotations=annotations,
    )


def build_server(
    registry: ToolRegistry,
    granted_scopes: frozenset[ToolScope] | None = None,
    audit_hook: Any = None,
) -> Any:
    """Build an MCP server exposing the registry (mcp SDK 2.x callbacks).

    ``audit_hook(tool, key_name, started, ok, error)`` runs after every call.
    """
    import time as _time

    from mcp.server import Server
    from mcp.types import CallToolResult, ListToolsResult, TextContent

    def _scopes() -> frozenset[ToolScope]:
        scopes = granted_scopes
        if scopes is None:
            scopes = REQUEST_SCOPES.get()
        return scopes or frozenset({ToolScope.READ})

    async def on_list_tools(ctx: Any, params: Any) -> ListToolsResult:
        # 按本次请求的 scopes 过滤(HTTP 每个 Bearer key 不同),只读 key 看不到写工具,
        # 而不是等调用时才 FORBIDDEN。
        scopes = _scopes()
        return ListToolsResult(
            tools=[
                _tool_payload(spec) for spec in registry.list() if spec.scopes.issubset(scopes)
            ]
        )

    async def on_call_tool(ctx: Any, params: Any) -> CallToolResult:
        def error_result(code: str, message: str) -> CallToolResult:
            payload = {"error": {"code": code, "message": message}}
            return CallToolResult(
                content=[TextContent(type="text", text=json.dumps(payload, ensure_ascii=False))],
                is_error=True,
            )

        started = _time.perf_counter()
        ok = True
        error = ""
        try:
            result = registry.call(params.name, dict(params.arguments or {}), granted_scopes=_scopes())
        except RimForgeError as exc:
            ok = False
            envelope = exc.to_envelope()
            code = envelope.code.value if hasattr(envelope.code, "value") else str(envelope.code)
            error = f"{code}: {envelope.message}"
            return error_result(code, envelope.message)
        except Exception as exc:  # a broken handler must not kill the session
            ok = False
            error = f"INTERNAL: {exc}"
            return error_result("INTERNAL", str(exc))
        finally:
            if audit_hook is not None:
                with suppress(Exception):  # audit must never break the call path
                    audit_hook(
                        params.name,
                        REQUEST_KEY.get(),
                        started,
                        ok,
                        error,
                        dict(params.arguments or {}),
                    )
        payload = shape_result(result)
        return CallToolResult(
            content=[TextContent(type="text", text=json.dumps(payload, ensure_ascii=False))],
            is_error=False,
        )

    return Server(
        SERVER_NAME,
        instructions=INSTRUCTIONS,
        on_list_tools=on_list_tools,
        on_call_tool=on_call_tool,
    )


async def run_stdio(
    registry: ToolRegistry,
    granted_scopes: frozenset[ToolScope] | None = None,
    audit_hook: Any = None,
) -> None:
    """Serve MCP over stdio."""
    from mcp.server.stdio import stdio_server

    server = build_server(registry, granted_scopes, audit_hook)
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


def build_http_app(
    registry: ToolRegistry,
    granted_scopes: frozenset[ToolScope] | None = None,
    keystore: Any = None,
    audit_hook: Any = None,
    required_key: str | None = None,
    event_hook: Any = None,
) -> Any:
    """Streamable HTTP transport on ``/mcp``, bound to 127.0.0.1 by the caller.

    ``keystore`` enables per-request key auth: clients present their pairing
    key as ``Authorization: Bearer rfk_...`` and the key's scopes decide what
    the session may call. ``required_key`` (CLI ``--key``) demands exactly that
    key on every request instead. Without either, ``granted_scopes`` applies
    to every request (read-only when omitted). Runs stateless with plain JSON
    responses so per-request scope context propagates reliably.
    ``event_hook(level, message)`` receives connection-layer events (401
    rejections) for the GUI's event ring buffer.
    """
    server = build_server(registry, None if keystore is not None else granted_scopes, audit_hook)
    inner = server.streamable_http_app(json_response=True, stateless_http=True, host="127.0.0.1")

    def _bearer(scope: dict[str, Any]) -> str:
        for name, value in scope.get("headers", []):
            if name == b"authorization":
                text = str(value.decode("latin-1")).strip()
                if text.lower().startswith("bearer "):
                    return text[7:].strip()
        return ""

    def _resolve_scopes(token: str) -> tuple[frozenset[ToolScope] | None, str]:
        """(scopes, key_name); scopes None to reject."""
        if required_key is not None:
            import hmac as _hmac

            if token and _hmac.compare_digest(token, required_key):
                return (granted_scopes if granted_scopes is not None else frozenset({ToolScope.READ}), "--key")
            return (None, "")
        if keystore is None:
            return (granted_scopes if granted_scopes is not None else frozenset({ToolScope.READ}), "")
        if not token:
            # No key presented: allow anonymous read-only only while no key
            # has ever been issued, so first-run pairing stays possible.
            if any(key.active for key in keystore.list()):
                return (None, "")
            return (frozenset({ToolScope.READ}), "anonymous")
        record = keystore.verify(token)
        if record is None:
            return (None, "")
        try:
            return (frozenset(ToolScope(item) for item in record.scopes), record.name)
        except ValueError:
            # 篡改过的密钥文件里出现未知 scope:整把拒绝,而不是静默升级权限
            return (None, "")

    async def app(scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") == "http" and str(scope.get("path", "")).startswith("/mcp"):
            token = _bearer(scope)
            resolved, key_name = _resolve_scopes(token)
            if resolved is None:
                if event_hook is not None:
                    with suppress(Exception):  # event logging must never break the call path
                        reason = "未携带密钥" if not token else "密钥无效或已吊销"
                        event_hook("warn", f"HTTP 客户端被拒绝:{reason}")
                body = b'{"error":{"code":"UNAUTHORIZED","message":"missing or invalid MCP key"}}'
                await send(
                    {
                        "type": "http.response.start",
                        "status": 401,
                        "headers": [
                            (b"content-type", b"application/json"),
                            (b"content-length", str(len(body)).encode("ascii")),
                        ],
                    }
                )
                await send({"type": "http.response.body", "body": body})
                return
            REQUEST_SCOPES.set(resolved)
            REQUEST_KEY.set(key_name)
        await inner(scope, receive, send)

    return app


def make_http_server(
    registry: ToolRegistry,
    granted_scopes: frozenset[ToolScope] | None = None,
    host: str = "127.0.0.1",
    port: int = 18971,
    keystore: Any = None,
    audit_hook: Any = None,
    required_key: str | None = None,
    event_hook: Any = None,
) -> tuple[Any, Any]:
    """Build an (uvicorn server, thread) pair for GUI-managed serving."""
    import threading

    import uvicorn

    app = build_http_app(registry, granted_scopes, keystore, audit_hook, required_key, event_hook)
    config = uvicorn.Config(app, host=host, port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, name="rimforge-mcp-http", daemon=True)
    return server, thread


def run_http(
    registry: ToolRegistry,
    granted_scopes: frozenset[ToolScope] | None = None,
    host: str = "127.0.0.1",
    port: int = 18971,
    keystore: Any = None,
    audit_hook: Any = None,
    required_key: str | None = None,
    event_hook: Any = None,
) -> None:
    """Serve MCP over Streamable HTTP; blocks until interrupted."""
    import uvicorn

    app = build_http_app(registry, granted_scopes, keystore, audit_hook, required_key, event_hook)
    uvicorn.run(app, host=host, port=port, log_level="warning")

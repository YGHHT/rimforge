"""Smoke test for the MCP Streamable HTTP transport.

Starts the server on a scratch port, exercises initialize / tools/list /
tools/call over raw JSON-RPC, then shuts down. Run from the repo root:

    uv run python scripts/smoke_http.py
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from rimforge.api.bridge import Bridge
from rimforge.mcp import server as mcp_server

PORT = 18999


def main() -> int:
    bridge = Bridge()
    print("mode:", bridge.mode)
    registry = bridge.build_live_registry()
    server, thread = mcp_server.make_http_server(registry, port=PORT, keystore=bridge.keystore)
    thread.start()
    for _ in range(50):
        time.sleep(0.2)
        if getattr(server, "started", False):
            break

    def post(payload: dict) -> tuple[int, str]:
        request = urllib.request.Request(
            f"http://127.0.0.1:{PORT}/mcp",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, response.read().decode()

    failures = 0
    try:
        print("bridge mcp_status:", bridge.mcp_status())
        status, _ = post(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "smoke", "version": "0"},
                },
            }
        )
        print("initialize:", status)

        try:
            _, body = post({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            names = [tool["name"] for tool in json.loads(body).get("result", {}).get("tools", [])]
            print(f"tools/list: {len(names)} tools ->", names[:6], "...")
            if len(names) < 5:
                failures += 1
        except urllib.error.HTTPError as exc:
            failures += 1
            print("tools/list FAILED:", exc.code, exc.read().decode()[:300])

        try:
            _, body = post(
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "ping", "arguments": {}}}
            )
            content = json.loads(body).get("result", {}).get("content", [])
            print("tools/call ping:", content[0]["text"][:80] if content else "(empty)")
        except urllib.error.HTTPError as exc:
            failures += 1
            print("tools/call FAILED:", exc.code, exc.read().decode()[:300])

        try:
            _, body = post(
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {"name": "get_active_mod_list", "arguments": {}},
                }
            )
            text = json.loads(body).get("result", {}).get("content", [{}])[0].get("text", "")
            print("get_active_mod_list:", text[:120])
        except urllib.error.HTTPError as exc:
            failures += 1
            print("get_active_mod_list FAILED:", exc.code, exc.read().decode()[:300])
    finally:
        server.should_exit = True
        thread.join(timeout=10)

    print("SMOKE", "PASS" if failures == 0 else f"FAIL ({failures})")
    return failures


if __name__ == "__main__":
    raise SystemExit(min(main(), 1))

"""Presence files for stdio MCP clients.

The desktop UI and a Claude Desktop stdio bridge are separate processes. The
UI cannot see the stdio server's in-memory state, so each stdio server writes a
small heartbeat file under ``data/mcp_stdio/<pid>.json``. The bridge scans the
directory, drops files whose PID is gone, and reports the rest as connected
clients.
"""

from __future__ import annotations

import ctypes
import json
import os
import signal
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if sys.platform == "win32":
        process_query_limited_information = 0x1000
        kernel32 = ctypes.windll.kernel32
        kernel32.OpenProcess.restype = ctypes.c_void_p
        kernel32.OpenProcess.argtypes = (ctypes.c_uint, ctypes.c_int, ctypes.c_uint)
        kernel32.CloseHandle.argtypes = (ctypes.c_void_p,)
        handle = kernel32.OpenProcess(process_query_limited_information, False, pid)
        if not handle:
            return False
        kernel32.CloseHandle(handle)
        return True
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _read(path: Path) -> dict[str, Any] | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None


def global_status_directory() -> Path:
    """A per-user directory shared by every RimForge copy on this machine."""
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Caches"
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache"))
    return base / "RimForge" / "mcp_stdio"


def read_clients(root: Path, include_global: bool = True) -> list[dict[str, Any]]:
    """Return live stdio client records; stale PID files are removed."""
    directories = [root / "data" / "mcp_stdio"]
    if include_global:
        directories.append(global_status_directory())
    clients: dict[int, dict[str, Any]] = {}
    for directory in directories:
        if not directory.is_dir():
            continue
        for path in directory.glob("*.json"):
            payload = _read(path)
            if payload is None:
                path.unlink(missing_ok=True)
                continue
            try:
                pid = int(payload.get("pid") or 0)
            except (TypeError, ValueError):
                pid = 0
            if not pid_alive(pid):
                path.unlink(missing_ok=True)
                continue
            record = {
                "pid": pid,
                "started_at": str(payload.get("started_at") or ""),
                "last_seen": str(payload.get("last_seen") or ""),
                "calls": int(payload.get("calls") or 0),
                "last_tool": str(payload.get("last_tool") or ""),
            }
            previous = clients.get(pid)
            if previous is None or record["last_seen"] > previous["last_seen"]:
                clients[pid] = record
    return sorted(clients.values(), key=lambda item: item["last_seen"], reverse=True)


def _terminate_if_same(pid: int, expected: set[str]) -> bool:
    """Terminate ``pid`` only when it runs one of the allowed executables.

    A heartbeat proves the PID was a RimForge stdio server, but PIDs can be
    recycled; checking the image path keeps the GUI from killing an unrelated
    process. ``expected`` includes the venv shim and the base interpreter
    because Windows venv ``python.exe`` launches the real Python as a child.
    """
    if sys.platform == "win32":
        process_query_limited_information = 0x1000
        process_terminate = 0x0001
        kernel32 = ctypes.windll.kernel32
        kernel32.OpenProcess.restype = ctypes.c_void_p
        kernel32.OpenProcess.argtypes = (ctypes.c_uint, ctypes.c_int, ctypes.c_uint)
        kernel32.CloseHandle.argtypes = (ctypes.c_void_p,)
        kernel32.QueryFullProcessImageNameW.argtypes = (
            ctypes.c_void_p,
            ctypes.c_uint,
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_uint),
        )
        kernel32.QueryFullProcessImageNameW.restype = ctypes.c_int
        kernel32.TerminateProcess.argtypes = (ctypes.c_void_p, ctypes.c_uint)
        handle = kernel32.OpenProcess(
            process_query_limited_information | process_terminate, False, pid
        )
        if not handle:
            return False
        try:
            buffer = ctypes.create_unicode_buffer(32768)
            size = ctypes.c_uint(len(buffer))
            if not kernel32.QueryFullProcessImageNameW(
                handle, 0, ctypes.cast(buffer, ctypes.c_void_p), ctypes.byref(size)
            ):
                return False
            actual = os.path.normcase(os.path.realpath(buffer.value))
            if actual not in expected:
                return False
            return bool(kernel32.TerminateProcess(handle, 0))
        finally:
            kernel32.CloseHandle(handle)
    try:
        actual = Path(os.readlink(f"/proc/{pid}/exe"))
    except OSError:
        return False
    if os.path.normcase(os.path.realpath(str(actual))) not in expected:
        return False
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        return False
    return True


def stop_clients(root: Path, executable: Path) -> list[int]:
    """Stop stdio servers that belong to this installation (same exe path)."""
    candidates = {str(executable), str(getattr(sys, "_base_executable", "") or "")}
    expected = {
        os.path.normcase(os.path.realpath(path)) for path in candidates if path
    }
    stopped: list[int] = []
    for record in read_clients(root, include_global=False):
        pid = int(record.get("pid") or 0)
        if pid <= 0 or pid == os.getpid():
            continue
        if _terminate_if_same(pid, expected):
            stopped.append(pid)
            for directory in (root / "data" / "mcp_stdio", global_status_directory()):
                (directory / f"{pid}.json").unlink(missing_ok=True)
    return stopped


class StdioStatus:
    """Heartbeat for one stdio server process."""

    def __init__(self, root: Path) -> None:
        self.directories = [root / "data" / "mcp_stdio", global_status_directory()]
        self.pid = os.getpid()
        self.started_at = _now()
        self.calls = 0

    def start(self) -> None:
        self._write(last_tool="", last_ok=True)

    def touch(self, tool: str, key_name: str, started: float, ok: bool, error: str) -> None:
        _ = (key_name, started, error)
        self.calls += 1
        self._write(last_tool=tool, last_ok=ok)

    def stop(self) -> None:
        for directory in self.directories:
            (directory / f"{self.pid}.json").unlink(missing_ok=True)

    def _write(self, *, last_tool: str, last_ok: bool) -> None:
        payload = {
            "pid": self.pid,
            "started_at": self.started_at,
            "last_seen": _now(),
            "calls": self.calls,
            "last_tool": last_tool,
            "last_ok": bool(last_ok),
        }
        for directory in self.directories:
            try:
                directory.mkdir(parents=True, exist_ok=True)
                path = directory / f"{self.pid}.json"
                tmp = path.with_suffix(".tmp")
                tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
                tmp.replace(path)
            except OSError:
                continue

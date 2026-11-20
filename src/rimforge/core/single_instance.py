"""One desktop instance per user session."""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

_handle: object | None = None
_lock_file: object | None = None


def acquire_single_instance(name: str = "RimForge") -> bool:
    """Return True when this process owns the desktop lock.

    Windows uses a named mutex (no stale files); other platforms use an
    advisory lock on a file in the temp directory. The handle is kept alive
    for the lifetime of the process.
    """
    global _handle, _lock_file
    if _handle is not None or _lock_file is not None:
        return True
    if sys.platform == "win32":
        kernel32 = ctypes.windll.kernel32
        kernel32.CreateMutexW.restype = ctypes.c_void_p
        kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p)
        kernel32.CloseHandle.argtypes = (ctypes.c_void_p,)
        handle = kernel32.CreateMutexW(None, False, f"Local\\{name}")
        if not handle:
            return True
        if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            kernel32.CloseHandle(handle)
            return False
        _handle = handle
        return True
    import fcntl

    lock_path = Path(os.environ.get("TMPDIR", "/tmp")) / f"{name.lower()}.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    handle = lock_path.open("a+")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return False
    _lock_file = handle
    return True

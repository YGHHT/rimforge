"""Desktop shell: pywebview window over the built frontend."""

from __future__ import annotations

import logging
import os
import sys
import threading
from contextlib import suppress
from pathlib import Path
from typing import Any

from ..core.errors import ErrorCode, RimForgeError
from .bridge import Bridge

logger = logging.getLogger(__name__)


def _find_ui_dir() -> Path | None:
    """Locate ui/dist in dev repo, PyInstaller _MEIPASS, and Nuitka layouts."""
    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "ui" / "dist")      # PyInstaller data root
    candidates += [
        Path(__file__).resolve().parents[3] / "ui" / "dist",  # src/rimforge/api -> repo root
        Path(__file__).resolve().parents[2] / "ui" / "dist",  # Nuitka dist keeps package tree
        Path(__file__).resolve().parent / "ui" / "dist",      # bundled next to module
    ]
    for candidate in candidates:
        if (candidate / "index.html").exists():
            return candidate
    return None


def run_desktop(debug: bool = False) -> int:
    """Open the desktop window. Blocks until the window closes."""
    try:
        import webview
    except ImportError as exc:
        raise RimForgeError(
            ErrorCode.INTERNAL,
            "pywebview is not installed; run: uv sync --all-extras",
        ) from exc

    ui_dir = _find_ui_dir()
    bridge = Bridge()
    from ..core.log_setup import setup_logging

    setup_logging(bridge.root / "data", debug=debug)
    # MCP HTTP 常驻开关(SJMCL 语义):开了就随应用自动拉起;失败只记录不打断启动
    bridge.mcp_autostart_service()
    # WebView2 会因注册表缺失 .js/.css 的 MIME 类型（按 text/plain 返回）拒绝执行脚本；
    # file:// 入口路径含中文/空格/#/% 时解析也不稳定，统一用 as_uri() 规范编码。
    import mimetypes

    mimetypes.add_type("application/javascript", ".js")
    mimetypes.add_type("text/css", ".css")
    mimetypes.add_type("image/svg+xml", ".svg")
    kwargs: dict[str, Any] = {"js_api": bridge}
    if ui_dir is not None:
        kwargs["url"] = (ui_dir / "index.html").absolute().as_uri()
    else:
        kwargs["html"] = (
            "<body style='font-family:sans-serif;background:#14161a;color:#f0e9dd;"
            "display:flex;height:100vh;align-items:center;justify-content:center'>"
            "<div>ui/dist 未找到：先在 ui/ 目录运行 npm run build，"
            "或把 ui/dist 放到 exe 同目录。</div></body>"
        )

    window = webview.create_window(
        "RimForge",
        width=1280,
        height=800,
        min_size=(960, 640),
        **kwargs,
    )

    shutdown_started = threading.Event()

    def _stop_background() -> None:
        if shutdown_started.is_set():
            return
        shutdown_started.set()
        with suppress(Exception):
            bridge.shutdown()

    def _force_exit(*, watchdog: bool = False) -> None:
        if watchdog:
            logger.warning("desktop shutdown watchdog fired; forcing process exit")
        else:
            logger.info("desktop shutdown: process exit")
        # FileHandler flushes on emit; don't run a global logging teardown or
        # touch possible console pipes here, either can block the exit.
        os._exit(0)

    def _on_closing() -> None:
        # Fires before pywebview disposes WebView2. Its teardown waits up to
        # 3 s for the browser process; if that or .NET cleanup ever hangs,
        # this daemon watchdog guarantees the process still goes away.
        logger.info("desktop window close requested")
        timer = threading.Timer(5.0, _force_exit, kwargs={"watchdog": True})
        timer.daemon = True
        timer.start()

    def _on_closed() -> None:
        _stop_background()
        logger.info("desktop window closed; background services stopped")
        # The window is already gone here. Exit the process immediately on
        # Windows so PyInstaller's bootloader and WebView2 helpers cannot be
        # left behind as a windowless RimForge.exe in Task Manager.
        if sys.platform == "win32":
            _force_exit()

    if window is not None:
        window.events.closing += _on_closing
        window.events.closed += _on_closed

    def _notify_ready() -> None:
        import time

        time.sleep(1.0)
        if window is not None:
            with suppress(Exception):  # pragma: no cover - window may already be closed
                window.evaluate_js("window.dispatchEvent(new CustomEvent('rimforge-ready'))")

    if debug:
        threading.Thread(target=_notify_ready, daemon=True).start()

    # WebView2 默认 private_mode 每次启动换一个临时 profile，localStorage
    # (主题、列宽、教程完成标记) 全部丢失，教程就会每次重弹。改用安装目录
    # 下的持久 profile；mkdir 失败时退回 pywebview 默认的 %APPDATA%\pywebview。
    storage_dir = bridge.root / "data" / "webview"
    with suppress(OSError):
        storage_dir.mkdir(parents=True, exist_ok=True)
    start_kwargs: dict[str, Any] = {"debug": debug, "private_mode": False}
    if storage_dir.is_dir():
        start_kwargs["storage_path"] = str(storage_dir)

    try:
        webview.start(**start_kwargs)
    finally:
        _stop_background()
        with suppress(Exception):
            logging.shutdown()

    # Normal close: don't let PyInstaller's bootloader or a stray non-daemon
    # thread keep the process in Task Manager.
    if sys.platform == "win32":
        os._exit(0)
    return 0

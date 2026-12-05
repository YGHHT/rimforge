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
from .tray import TrayController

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
    # 过期数据库后台静默更新(RimSort update_databases_on_startup 语义):
    # 只更 github/url 模式的 stale 库,local 用户手抄规则绝不覆盖
    bridge.auto_update_databases()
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

    # 调试模式(data/settings.json 的 debug)同样开整会话 DevTools:F12 原生可用;
    # 不自动弹窗(pywebview 默认 debug 即弹),按需打开——F12 或 设置→高级 按钮。
    webview.settings["OPEN_DEVTOOLS_IN_DEBUG"] = False
    debug_session = debug or bool(bridge.get_setting("debug"))

    window = webview.create_window(
        "RimForge",
        width=1280,
        height=800,
        min_size=(960, 640),
        **kwargs,
    )

    shutdown_started = threading.Event()
    tray = TrayController(window, bridge)

    def _stop_background() -> None:
        if shutdown_started.is_set():
            return
        shutdown_started.set()
        tray.stop()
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

    def _on_closing() -> bool | None:
        # 「关闭到托盘」开着且托盘图标真的活着,才拦截 ✕:隐藏窗口并取消关闭,
        # 进程与 MCP 服务常驻;托盘菜单「显示主窗口」恢复。托盘没起来时
        # 绝不能藏窗口(那会成为永远无法恢复的僵尸),直接走真正的关闭。
        if not tray.exiting and tray.can_hide_to_tray:
            logger.info("desktop window close intercepted; hiding to tray")
            tray.minimize_to_tray()
            return False  # pywebview: closing 事件返回 False 取消关闭
        # Fires before pywebview disposes WebView2. Its teardown waits up to
        # 3 s for the browser process; if that or .NET cleanup ever hangs,
        # this daemon watchdog guarantees the process still goes away.
        logger.info("desktop window close requested")
        timer = threading.Timer(5.0, _force_exit, kwargs={"watchdog": True})
        timer.daemon = True
        timer.start()
        return None

    def _on_closed() -> None:
        _stop_background()
        logger.info("desktop window closed; background services stopped")
        # The window is already gone here. Exit the process immediately on
        # Windows so PyInstaller's bootloader and WebView2 helpers cannot be
        # left behind as a windowless RimForge.exe in Task Manager.
        if sys.platform == "win32":
            _force_exit()

    if window is not None:
        # 自更新安装后由 bridge 调用：正常走窗口关闭 → 停后台 → 进程退出
        bridge.quit_callback = window.destroy
        window.events.closing += _on_closing
        window.events.closed += _on_closed

    tray.start()

    def _notify_ready() -> None:
        import time

        time.sleep(1.0)
        if window is not None:
            with suppress(Exception):  # pragma: no cover - window may already be closed
                window.evaluate_js("window.dispatchEvent(new CustomEvent('rimforge-ready'))")

    if debug:
        threading.Thread(target=_notify_ready, daemon=True).start()

    def _repaint_nudge() -> None:
        """启动后主动踢两次全屏重绘。

        全新安装后的首启,WebView2 profile 刚创建、首帧合成偶发与窗口 DPI 不同步,
        表现为页面错位/发滞,任何全屏重绘(切页、截图工具)后才恢复。这里在
        1.5s/3.0s 各做一次 translateZ(0)+resize 的无害重绘提示,把环境性问题
        压成不可感知;评估失败(窗口已关)直接忽略。
        """
        import time

        nudge = (
            "document.documentElement.style.transform='translateZ(0)';"
            "requestAnimationFrame(()=>{document.documentElement.style.transform='';"
            "window.dispatchEvent(new Event('resize'))})"
        )
        for _ in range(2):
            time.sleep(1.5)
            if window is not None:
                with suppress(Exception):
                    window.evaluate_js(nudge)

    threading.Thread(target=_repaint_nudge, daemon=True).start()

    # WebView2 默认 private_mode 每次启动换一个临时 profile，localStorage
    # (主题、列宽、教程完成标记) 全部丢失，教程就会每次重弹。改用安装目录
    # 下的持久 profile；mkdir 失败时退回 pywebview 默认的 %APPDATA%\pywebview。
    storage_dir = bridge.root / "data" / "webview"
    with suppress(OSError):
        storage_dir.mkdir(parents=True, exist_ok=True)
    start_kwargs: dict[str, Any] = {"debug": debug_session, "private_mode": False}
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

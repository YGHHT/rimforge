"""系统托盘(pystray):托盘角标 + 菜单,支持「关闭到托盘」常驻。

参考项目 RimSort 本身没有托盘实现(全仓无 QSystemTrayIcon/pystray,closeEvent
直接清理退出),这里按 RimPy 等同类桌面工具的惯例补齐:

- 菜单:显示主窗口 / 启动游戏 / 关闭到托盘(勾选) / 退出
- 「关闭到托盘」开着时点 ✕ = 隐藏窗口,进程与 MCP 服务继续常驻;
  从托盘菜单「显示主窗口」恢复,「退出」才真正退出。
- pystray 惰性导入并 run_detached:托盘起不来(无桌面会话/平台不支持)只记录
  警告,主窗口不受影响。图标优先用 assets/rimforge.ico,缺失时用 Pillow 现画。
"""

from __future__ import annotations

import logging
import sys
from contextlib import suppress
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_ASSET_RELATIVE = Path("assets") / "rimforge.ico"


def _icon_candidates() -> list[Path]:
    """rimforge.ico 的可能位置:开发仓库 / PyInstaller _MEIPASS / Nuitka 包树。"""
    here = Path(__file__).resolve()
    candidates = [
        here.parents[3] / _ASSET_RELATIVE,  # src/rimforge/api -> 仓库根
        here.parents[2] / _ASSET_RELATIVE,  # Nuitka dist 保留包树
    ]
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / _ASSET_RELATIVE)
    return candidates


def _fallback_image() -> Any:
    """没有 ico 资产时现画一枚:圆角深底 + RF 字样,保证托盘永远有图标。"""
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle([3, 3, 61, 61], radius=14, fill=(42, 52, 70, 255))
    with suppress(Exception):  # 字体不可用时退化为纯色块
        font = ImageFont.load_default(size=26)
        left, top, right, bottom = draw.textbbox((0, 0), "RF", font=font)
        draw.text(
            (32 - (right - left) / 2 - left, 32 - (bottom - top) / 2 - top),
            "RF",
            font=font,
            fill=(240, 233, 221, 255),
        )
    return image


def load_tray_image() -> Any:
    """PIL Image for the tray icon; asset missing/corrupt → drawn fallback."""
    from PIL import Image

    for candidate in _icon_candidates():
        try:
            if candidate.exists():
                with Image.open(candidate) as loaded:
                    return loaded.convert("RGBA").copy()
        except Exception:
            logger.warning("托盘图标读取失败:%s", candidate, exc_info=True)
    return _fallback_image()


class TrayController:
    """Owns the pystray icon and mediates between tray menu and window/bridge."""

    def __init__(self, window: Any, bridge: Any) -> None:
        self.window = window
        self.bridge = bridge
        self.icon: Any = None
        self.exiting = False
        self._notified_hidden = False

    # ---- 状态 ----

    @property
    def hide_on_close(self) -> bool:
        """设置页/托盘菜单都能改;每次关闭时实时读,不改就得重启托盘。"""
        return bool(self.bridge.get_setting("close_to_tray"))

    # ---- 动作(托盘菜单线程) ----

    def show_window(self, icon: Any = None, item: Any = None) -> None:
        with suppress(Exception):
            self.window.show()

    def launch_game(self, icon: Any = None, item: Any = None) -> None:
        with suppress(Exception):
            self.bridge.launch_game()

    def toggle_close_to_tray(self, icon: Any = None, item: Any = None) -> None:
        with suppress(Exception):
            self.bridge.save_settings({"close_to_tray": not self.hide_on_close})

    def quit(self, icon: Any = None, item: Any = None) -> None:
        self.exiting = True
        self.stop()
        with suppress(Exception):
            self.window.destroy()

    def minimize_to_tray(self) -> None:
        """点 ✕ 时由 desktop._on_closing 调用:隐藏窗口,首次附带气泡提示。"""
        self.window.hide()
        if not self._notified_hidden and self.icon is not None:
            self._notified_hidden = True
            with suppress(Exception):  # 气泡失败无所谓
                self.icon.notify("RimForge 已最小化到托盘", "RimForge")

    # ---- 生命周期 ----

    def start(self) -> None:
        try:
            import pystray  # type: ignore[import-untyped]
        except ImportError:
            logger.warning("pystray 未安装,托盘不可用(仅影响托盘,主窗口正常)")
            return
        try:
            menu = pystray.Menu(
                pystray.MenuItem("显示主窗口", self.show_window, default=True),
                pystray.MenuItem("启动游戏", self.launch_game),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(
                    "关闭到托盘",
                    self.toggle_close_to_tray,
                    checked=lambda item: self.hide_on_close,
                    dynamic=True,
                ),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("退出", self.quit),
            )
            self.icon = pystray.Icon("RimForge", load_tray_image(), "RimForge", menu)
            self.icon.run_detached()
            with suppress(Exception):
                self.icon.visible = True
        except Exception:
            logger.warning("系统托盘启动失败,已跳过", exc_info=True)
            self.icon = None

    def stop(self) -> None:
        if self.icon is None:
            return
        with suppress(Exception):
            self.icon.stop()
        self.icon = None

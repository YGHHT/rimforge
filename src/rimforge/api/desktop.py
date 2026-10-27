"""Desktop shell: pywebview window over the built frontend."""

from __future__ import annotations

import sys
import threading
from pathlib import Path
from typing import Any

from ..core.errors import RimForgeError
from .bridge import Bridge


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
        import webview  # type: ignore[import-untyped]
    except ImportError as exc:
        raise RimForgeError(
            "INTERNAL",
            "pywebview is not installed; run: uv sync --all-extras",
        ) from exc

    ui_dir = _find_ui_dir()
    bridge = Bridge()
    kwargs: dict[str, Any] = {"js_api": bridge}
    if ui_dir is not None:
        kwargs["url"] = str(ui_dir / "index.html")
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

    def _notify_ready() -> None:
        import time

        time.sleep(1.0)
        try:
            window.evaluate_js(
                "window.dispatchEvent(new CustomEvent('rimforge-ready'))"
            )
        except Exception:  # pragma: no cover - window may already be closed
            pass

    if debug:
        threading.Thread(target=_notify_ready, daemon=True).start()

    webview.start(debug=debug)
    return 0

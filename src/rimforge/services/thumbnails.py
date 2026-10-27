"""Mod preview thumbnails (``About/Preview.png``).

The bridge serves data URLs to the web view; generating a uniform thumbnail
size once per scan keeps the mod lists light. Pillow does the resize; when a
preview is missing the caller falls back to a client-side placeholder.
"""

from __future__ import annotations

import base64
import io
import threading
from pathlib import Path

from PIL import Image

THUMB_SIZE = 96
_CACHE_MAX = 4096


class ThumbnailService:
    """Lazily renders and caches ``About/Preview.png`` as data URLs."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cache: dict[str, str] = {}

    def data_url(self, package_id: str, preview_path: str) -> str:
        pid = package_id.strip().lower()
        if not pid:
            return ""
        with self._lock:
            cached = self._cache.get(pid)
        if cached is not None:
            return cached
        rendered = self._render(preview_path)
        with self._lock:
            if len(self._cache) >= _CACHE_MAX:
                self._cache.clear()
            self._cache[pid] = rendered
        return rendered

    def _render(self, preview_path: str) -> str:
        if not preview_path:
            return ""
        source = Path(preview_path)
        if not source.exists():
            return ""
        try:
            with Image.open(source) as image:
                converted = image.convert("RGBA")
                converted.thumbnail((THUMB_SIZE, THUMB_SIZE))
                buffer = io.BytesIO()
                converted.save(buffer, format="PNG")
        except (OSError, ValueError):
            return ""
        return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()

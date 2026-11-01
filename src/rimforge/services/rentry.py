"""rentry.org paste sharing (RimSort's rentry utils semantics).

POSTs plain text to ``https://rentry.co/api/new`` and returns the public URL
plus the edit code. No credentials required.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Any

from .. import __version__
from ..core.errors import ErrorCode, RimForgeError

API_NEW = "https://rentry.co/api/new"
USER_AGENT = f"RimForge/{__version__} (mod manager)"
MAX_TEXT = 500_000


def share_text(text: str, *, edit_code: str = "", timeout: float = 30.0) -> dict[str, Any]:
    """Upload markdown/plain text; returns {url, edit_code}."""
    payload = (text or "").strip()
    if not payload:
        raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "分享内容为空")
    if len(payload) > MAX_TEXT:
        payload = payload[:MAX_TEXT]
    fields: list[tuple[str, str]] = [("text", payload)]
    if edit_code.strip():
        fields.append(("edit_code", edit_code.strip()))
    request = urllib.request.Request(
        API_NEW,
        data=urllib.parse.urlencode(fields).encode("utf-8"),
        headers={
            "User-Agent": USER_AGENT,
            "Content-Type": "application/x-www-form-urlencoded",
            "Referer": "https://rentry.co",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError) as exc:
        raise RimForgeError(ErrorCode.IO_ERROR, f"rentry 上传失败: {exc}") from exc
    if str(result.get("status")) != "200":
        raise RimForgeError(ErrorCode.IO_ERROR, f"rentry 返回异常: {result.get('status')!s}")
    return {"url": str(result.get("url") or ""), "edit_code": str(result.get("edit_code") or "")}


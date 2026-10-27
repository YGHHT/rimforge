"""RC- share codes: a compact, URL-safe encoding of a load order.

Format: ``RC-`` + urlsafe-base64(zlib-compressed JSON ``{"v":1,"ids":[...]}``).
Self-contained and dependency-free; importing resolves ids against the scanned
mods so unknown entries are reported instead of silently dropped.
"""

from __future__ import annotations

import base64
import json
import zlib

from ..core.errors import ErrorCode, RimForgeError

PREFIX = "RC-"


def encode(active_ids: list[str]) -> str:
    payload = json.dumps({"v": 1, "ids": list(active_ids)}, separators=(",", ":")).encode("utf-8")
    encoded = base64.urlsafe_b64encode(zlib.compress(payload, 9)).decode("ascii").rstrip("=")
    return PREFIX + encoded


def decode(code: str) -> list[str]:
    text = (code or "").strip()
    if not text.startswith(PREFIX):
        raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "不是 RC- 分享码")
    body = text[len(PREFIX):]
    padded = body + "=" * (-len(body) % 4)
    try:
        raw = zlib.decompress(base64.urlsafe_b64decode(padded))
        data = json.loads(raw)
    except (ValueError, zlib.error) as exc:
        raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"分享码损坏: {exc}") from exc
    ids = data.get("ids") if isinstance(data, dict) else None
    if not isinstance(ids, list):
        raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "分享码中没有模组清单")
    return [str(item) for item in ids]

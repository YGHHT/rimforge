"""Small urllib wrapper with retry, backoff and a per-host minimum interval."""

from __future__ import annotations

import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

_last_request: dict[str, float] = {}


def _wait_for_slot(host: str, min_interval: float) -> None:
    if min_interval <= 0:
        return
    last = _last_request.get(host, 0.0)
    delay = last + min_interval - time.monotonic()
    if delay > 0:
        time.sleep(delay)
    _last_request[host] = time.monotonic()


def fetch(
    url: str,
    *,
    data: bytes | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 30.0,
    retries: int = 2,
    backoff: float = 0.8,
    min_interval: float = 0.0,
) -> bytes:
    """Fetch ``url``, retrying transient network/5xx/429 failures.

    Raises the final ``urllib``/``OSError`` error after the retry budget.
    """
    body, _headers = fetch_with_headers(
        url, data=data, headers=headers, timeout=timeout,
        retries=retries, backoff=backoff, min_interval=min_interval,
    )
    return body


def fetch_with_headers(
    url: str,
    *,
    data: bytes | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 30.0,
    retries: int = 2,
    backoff: float = 0.8,
    min_interval: float = 0.0,
    opener: Any = None,
) -> tuple[bytes, dict[str, str]]:
    """Like :func:`fetch`, also returning the response headers.

    Databases use ``ETag`` / ``Last-Modified`` for conditional GETs (RimSort
    ``.http_cache.json`` semantics): a 304 means the cached copy is still
    current and must be kept untouched. Callers pass ``If-None-Match`` and
    check the returned status via :class:`NotModified`.
    """
    host = urllib.parse.urlsplit(url).netloc.lower()
    request = urllib.request.Request(url, data=data, headers=headers or {})
    do_open = opener or urllib.request.urlopen
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        _wait_for_slot(host, min_interval)
        try:
            with do_open(request, timeout=timeout) as response:
                raw_headers = getattr(response, "headers", {}) or {}
                return bytes(response.read()), {str(k).lower(): str(v) for k, v in raw_headers.items()}
        except urllib.error.HTTPError as exc:
            if exc.code == 304:
                # 条件请求命中:不是错误,交给调用方跳过安装
                return b"", {"status": "304"}
            last_error = exc
            if exc.code not in (429, 500, 502, 503, 504) or attempt >= retries:
                raise
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            if attempt >= retries:
                raise
        time.sleep(backoff * (2**attempt))
    if last_error is not None:
        raise last_error
    raise OSError("request failed without an error")

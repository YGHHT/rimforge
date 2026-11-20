"""Small urllib wrapper with retry, backoff and a per-host minimum interval."""

from __future__ import annotations

import time
import urllib.error
import urllib.parse
import urllib.request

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
    host = urllib.parse.urlsplit(url).netloc.lower()
    request = urllib.request.Request(url, data=data, headers=headers or {})
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        _wait_for_slot(host, min_interval)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return bytes(response.read())
        except urllib.error.HTTPError as exc:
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

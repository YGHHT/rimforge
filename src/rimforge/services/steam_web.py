"""Steam Web API (anonymous) — workshop metadata and update detection.

Behaviour follows RimSort's webapi wrapper without the API-key path: the
``ISteamRemoteStorage/GetPublishedFileDetails`` endpoint accepts anonymous
batched POSTs (up to 100 ids per call) and returns ``time_updated`` among the
fields. Combined with the local ``appworkshop_294100.acf`` ``timeupdated``
values (parsed in the bridge) this yields a full update check with zero
credentials.
"""

from __future__ import annotations

import json
import urllib.parse
from typing import Any

from .http_client import fetch

API_URL = "https://api.steampowered.com/ISteamRemoteStorage/GetPublishedFileDetails/v1/"
BATCH_SIZE = 100


def query_published_files(
    workshop_ids: list[str], *, timeout: float = 30.0
) -> dict[str, dict[str, Any]]:
    """Return {publishedfileid: {title, time_updated, file_size, ...}} for ids."""
    result: dict[str, dict[str, Any]] = {}
    clean = [str(wid).strip() for wid in workshop_ids if str(wid).strip().isdigit()]
    for offset in range(0, len(clean), BATCH_SIZE):
        batch = clean[offset : offset + BATCH_SIZE]
        fields: list[tuple[str, str]] = [("itemcount", str(len(batch)))]
        for index, wid in enumerate(batch):
            fields.append((f"publishedfileids[{index}]", wid))
        data = urllib.parse.urlencode(fields).encode("ascii")
        try:
            raw = fetch(
                API_URL,
                data=data,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                timeout=timeout,
                retries=2,
                backoff=0.8,
                min_interval=3.0,
            )
            payload = json.loads(raw.decode("utf-8"))
        except (OSError, ValueError):
            continue
        for item in payload.get("response", {}).get("publishedfiledetails", []):
            wid = str(item.get("publishedfileid") or "")
            if not wid:
                continue
            result[wid] = {
                "title": item.get("title", ""),
                "time_updated": int(item.get("time_updated") or 0),
                "file_size": int(item.get("file_size") or 0),
                "owner": item.get("creator", ""),
                "description": (item.get("short_description") or "")[:200],
                "unavailable": bool(item.get("unavailable", False)),
            }
    return result


def compare_updates(
    local: dict[str, int], remote: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    """Diff local ACF ``timeupdated`` values against remote ``time_updated``.

    ``local`` maps workshop id → local timestamp; an id missing locally but
    present remotely is ignored (that means "not installed").
    """
    updates: list[dict[str, Any]] = []
    for wid, meta in remote.items():
        local_time = local.get(wid)
        if local_time is None:
            continue
        remote_time = int(meta.get("time_updated") or 0)
        if remote_time > int(local_time):
            updates.append(
                {
                    "workshop_id": wid,
                    "title": meta.get("title", wid),
                    "local_timeupdated": int(local_time),
                    "remote_time_updated": remote_time,
                    "file_size": meta.get("file_size", 0),
                    "url": f"https://steamcommunity.com/sharedfiles/filedetails/?id={wid}",
                }
            )
    updates.sort(key=lambda item: -item["remote_time_updated"])
    return updates


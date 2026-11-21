"""Snapshot service: mandatory, reversible backups for every write."""

from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from ...core.errors import ErrorCode, RimForgeError
from ..load_order import new_snapshot_id, read_mods_config, serialize_rml

TODAY = "today"
EARLIER = "earlier"
OTHER = "other"
LATEST_NAME = "Latest_ModList.rml"
META_NAME = "snapshots.json"


# No slots=True: _save_meta and the bridge call vars() on instances.
@dataclass
class Snapshot:
    """One stored snapshot of the load order."""

    snapshot_id: str
    created_at: str
    reason: str
    source: str
    file: str
    active_ids: list[str]


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class SnapshotService:
    """Create, list and restore RML snapshots under a backup root."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self._lock = threading.Lock()
        self.last_backup_error: str | None = None

    def _meta_path(self) -> Path:
        return self.root / META_NAME

    def _load_meta(self) -> list[Snapshot]:
        path = self._meta_path()
        if not path.exists():
            return []
        raw = json.loads(path.read_text(encoding="utf-8"))
        return [Snapshot(**item) for item in raw.get("snapshots", [])]

    def _save_meta(self, snapshots: list[Snapshot]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        payload = {"snapshots": [vars(snapshot) for snapshot in snapshots]}
        tmp = self._meta_path().with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self._meta_path())

    def create(
        self,
        mods_config: Path,
        reason: str,
        source: str = "user",
    ) -> Snapshot:
        """Snapshot the current order before any write; never silently skip."""
        try:
            parsed = read_mods_config(mods_config)
        except RimForgeError as exc:
            self.last_backup_error = exc.message
            raise
        snapshot = Snapshot(
            snapshot_id=new_snapshot_id(),
            created_at=_utc_now(),
            reason=reason,
            source=source,
            file="",
            active_ids=parsed.active_ids,
        )
        name = f"ModList_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}_{snapshot.snapshot_id[:6]}.rml"
        target_dir = self.root / TODAY
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / name
        content = serialize_rml(parsed.active_ids, parsed.version)
        tmp = target.with_suffix(".tmp")
        tmp.write_text(content, encoding="utf-8")
        os.replace(tmp, target)
        latest = self.root / LATEST_NAME
        latest.write_text(content, encoding="utf-8")
        snapshot.file = str(name)
        with self._lock:
            snapshots = self._load_meta()
            snapshots.append(snapshot)
            self._save_meta(snapshots)
        # 环形保留:14 天 + 最多 20 份,先到先淘汰最旧(docs/mcp-sort-transfer.md §7.1)
        self.rotate()
        return snapshot

    def list(self, limit: int = 200) -> list[Snapshot]:
        snapshots = sorted(self._load_meta(), key=lambda s: s.created_at, reverse=True)
        return snapshots[:limit]

    def get(self, snapshot_id: str) -> Snapshot:
        for snapshot in self._load_meta():
            if snapshot.snapshot_id == snapshot_id:
                return snapshot
        raise RimForgeError(ErrorCode.NOT_FOUND, f"unknown snapshot: {snapshot_id}")

    def restore_preview(self, snapshot_id: str) -> dict[str, object]:
        """Return the diff a restore would apply, without touching disk."""
        snapshot = self.get(snapshot_id)
        current = read_mods_config(self._current_target())
        removed = [pid for pid in current.active_ids if pid not in snapshot.active_ids]
        added = [pid for pid in snapshot.active_ids if pid not in current.active_ids]
        return {"snapshot_id": snapshot_id, "removed": removed, "added": added}

    def restore(self, snapshot_id: str, mods_config: Path) -> Snapshot:
        """Restore a snapshot; the current state is snapshotted first."""
        snapshot = self.get(snapshot_id)
        safety = self.create(mods_config, reason=f"restore:{snapshot_id}", source="restore")
        from ..load_order import write_mods_config

        write_mods_config(mods_config, snapshot.active_ids)
        return safety

    def _current_target(self) -> Path:
        latest = self.root / LATEST_NAME
        if latest.exists():
            return _pseudo_config_from_latest(latest)
        raise RimForgeError(ErrorCode.NOT_FOUND, "no latest snapshot to compare against")

    def rotate(self, keep_days: int = 14, keep_count: int | None = 20) -> int:
        """环形保留(docs/mcp-sort-transfer.md §7.1):超期淘汰 + 超量淘汰最旧。

        双闸:超过 ``keep_days`` 天的必删;给了 ``keep_count`` 时,只保留最新
        N 份,多出的按 created_at 从旧到新淘汰。返回删除份数。
        """
        removed = 0
        earlier_dir = self.root / EARLIER
        earlier_dir.mkdir(parents=True, exist_ok=True)
        with self._lock:
            snapshots = self._load_meta()
            now = datetime.now(UTC)
            kept: list[Snapshot] = []
            dropped: list[Snapshot] = []
            for snapshot in snapshots:
                created = datetime.fromisoformat(snapshot.created_at)
                if (now - created).days > keep_days:
                    dropped.append(snapshot)
                else:
                    kept.append(snapshot)
            if keep_count is not None and len(kept) > keep_count:
                kept.sort(key=lambda s: s.created_at, reverse=True)
                dropped.extend(kept[keep_count:])
                kept = kept[:keep_count]
            for snapshot in dropped:
                for sub in (TODAY, EARLIER):
                    (self.root / sub / snapshot.file).unlink(missing_ok=True)
                removed += 1
            if dropped:
                self._save_meta(kept)
        return removed


def _pseudo_config_from_latest(latest: Path) -> Path:
    """The restore preview only needs active ids; reuse the latest RML."""
    return latest

"""I/O layer: database, files, logs, snapshots, settings."""

from __future__ import annotations

from pathlib import Path

DATA_DIR_NAME = "data"
SNAPSHOT_DIR_NAME = "backups"


def data_dir(root: Path) -> Path:
    """Return the writable data directory for a given installation root."""
    return root / DATA_DIR_NAME


def snapshot_dir(root: Path) -> Path:
    """Return the snapshot root for a given installation root."""
    return root / SNAPSHOT_DIR_NAME

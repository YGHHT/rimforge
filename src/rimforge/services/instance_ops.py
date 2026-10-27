"""Instance (environment) clone / backup / restore — RimSort's InstanceService semantics.

RimForge profiles are light (one ModsConfig.xml each). A "clone" copies the
selected source profile's config into a new profile and optionally copies the
local Mods directory and workshop-mod references. Backup archives the whole
RimForge data root (settings/snapshots/rules/keys) into a timestamped zip;
restore unpacks it with path guarding.
"""

from __future__ import annotations

import shutil
import time
import zipfile
from pathlib import Path

from ..core.errors import ErrorCode, RimForgeError

_ARCHIVE_NAME = "rimforge-backup-{stamp}.zip"


def clone_profile_files(
    source_config: Path,
    target_config: Path,
    *,
    include_local_mods: bool = False,
    local_mods_dir: Path | None = None,
    target_mods_dir: Path | None = None,
) -> dict[str, int]:
    """Copy a profile's ModsConfig.xml and optionally the local Mods tree."""
    if not source_config.exists():
        raise RimForgeError(ErrorCode.NOT_FOUND, f"源配置不存在: {source_config}")
    target_config.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source_config, target_config)
    copied_mods = 0
    if include_local_mods:
        if local_mods_dir is None or target_mods_dir is None or not local_mods_dir.exists():
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "本地 Mods 目录未配置，无法复制模组")
        target_mods_dir.mkdir(parents=True, exist_ok=True)
        for item in local_mods_dir.iterdir():
            target = target_mods_dir / item.name
            if target.exists():
                continue
            if item.is_dir():
                shutil.copytree(item, target)
                copied_mods += 1
            elif item.is_file():
                shutil.copy2(item, target)
                copied_mods += 1
    return {"config_copied": 1, "mods_copied": copied_mods}


def backup_data_root(data_root: Path, out_dir: Path | None = None) -> Path:
    """Zip the data root (excluding backups dir and steamcmd) into a timestamped archive."""
    out_dir = out_dir or data_root / "backups"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    archive_path = out_dir / _ARCHIVE_NAME.format(stamp=stamp)
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for item in sorted(data_root.rglob("*")):
            rel = item.relative_to(data_root)
            if rel.parts and rel.parts[0] in ("backups", "steamcmd"):
                continue
            if item.is_file():
                archive.write(item, arcname=str(rel))
    return archive_path


def restore_data_root(archive_path: Path, data_root: Path) -> dict[str, int]:
    """Unpack a backup archive into the data root with path guarding."""
    if not archive_path.exists():
        raise RimForgeError(ErrorCode.NOT_FOUND, f"备份不存在: {archive_path}")
    root_resolved = data_root.resolve()
    restored = 0
    try:
        with zipfile.ZipFile(archive_path) as archive:
            for member in archive.namelist():
                target = (data_root / member).resolve()
                if not target.is_relative_to(root_resolved):
                    raise RimForgeError(ErrorCode.FORBIDDEN, f"越界路径已拒绝: {member}")
                if member.endswith("/"):
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(member) as source_file, target.open("wb") as target_file:
                    shutil.copyfileobj(source_file, target_file)
                restored += 1
    except zipfile.BadZipFile as exc:
        raise RimForgeError(ErrorCode.IO_ERROR, f"备份归档无效: {exc}") from exc
    return {"restored": restored}

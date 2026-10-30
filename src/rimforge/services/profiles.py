"""Named RimWorld instances persisted as ``data/profiles.json``.

Each instance points at one ModsConfig.xml. The auto-detected installation is
the default instance; users can add more (e.g. another RimWorld version folder
or a backup config) and switch between them.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path


@dataclass(slots=True)
class Instance:
    id: str
    name: str
    config_path: str
    created_at: str

    def to_public(self) -> dict[str, object]:
        return asdict(self)


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class InstanceStore:
    """JSON-backed named instances with atomic writes."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def _load(self) -> list[Instance]:
        if not self.path.exists():
            return []
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return [
            Instance(
                id=str(item.get("id") or uuid.uuid4().hex),
                name=str(item.get("name") or "未命名"),
                config_path=str(item.get("config_path") or ""),
                created_at=str(item.get("created_at") or _utc_now()),
            )
            for item in raw.get("instances", [])
        ]

    def _save(self, instances: list[Instance]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps({"instances": [asdict(item) for item in instances]}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        tmp.replace(self.path)

    def list(self) -> list[Instance]:
        return self._load()

    def ensure_default(self, name: str, config_path: Path) -> Instance:
        """Create the default instance once, matched by config path."""
        instances = self._load()
        for item in instances:
            if item.config_path.lower() == str(config_path).lower():
                return item
        default = Instance(id=uuid.uuid4().hex, name=name, config_path=str(config_path), created_at=_utc_now())
        instances.insert(0, default)
        self._save(instances)
        return default

    def add(self, name: str, config_path: str) -> Instance:
        clean_name = name.strip()
        clean_path = config_path.strip()
        if not clean_name:
            raise ValueError("实例名称不能为空")
        if not clean_path:
            raise ValueError("ModsConfig.xml 路径不能为空")
        instances = self._load()
        instance = Instance(id=uuid.uuid4().hex, name=clean_name, config_path=clean_path, created_at=_utc_now())
        instances.append(instance)
        self._save(instances)
        return instance

    def remove(self, instance_id: str) -> bool:
        instances = self._load()
        # 调试环境（data/ModsConfig.xml）不允许删除，始终保留可切换
        for item in instances:
            if item.id == instance_id and (
                item.config_path.lower().endswith("data/modsconfig.xml")
                or item.config_path.lower().endswith("data\\modsconfig.xml")
            ):
                return False
        remaining = [item for item in instances if item.id != instance_id]
        if len(remaining) == len(instances):
            return False
        self._save(remaining)
        return True

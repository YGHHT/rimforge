"""扫描忽略清单(RimSort ignore list 语义,行为参考未复制源码)。

重复包 / 共存版本的 package_id 忽略后不再出现在残留报告;
清单持久化在 data/scan_ignore.json,UI 可逐条撤销。
"""

from __future__ import annotations

import json
from pathlib import Path


class ScanIgnoreStore:
    """package_id 级忽略清单;写入带原子替换语义的落盘。"""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._items: list[str] = []
        self._load()

    def _load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self._items = [str(entry) for entry in data if str(entry).strip()]
        except (OSError, ValueError):
            self._items = []

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self._items, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    @property
    def items(self) -> list[str]:
        return list(self._items)

    def ignored(self, package_id: str) -> bool:
        lowered = package_id.lower()
        return any(entry.lower() == lowered for entry in self._items)

    def add(self, package_id: str) -> None:
        if not package_id or self.ignored(package_id):
            return
        self._items.append(package_id)
        self._save()

    def remove(self, package_id: str) -> None:
        lowered = package_id.lower()
        kept = [entry for entry in self._items if entry.lower() != lowered]
        if kept != self._items:
            self._items = kept
            self._save()

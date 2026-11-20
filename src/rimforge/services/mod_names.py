"""模组译名库的个人覆盖层。

共享译名走 ExternalZipDb 家族(name = "mod_names",六库之一,数据形如
``{packageId: {"name": 中文名}}``);本文件只管**个人覆盖层**:
别名保存时回填的条目持久化在 ``data/mod_names_overlay.json``,
优先级永远高于共享库——共享库日后切到 GitHub 远程源,个人条目不丢。
"""

from __future__ import annotations

import json
import os
from pathlib import Path


class ModNamesOverlay:
    """package_id → 中文名 的个人覆盖;写入带原子替换语义。"""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._items: dict[str, str] = {}
        self._load()

    def _load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        self._items = {
            str(key).lower(): str(value).strip()
            for key, value in data.items()
            if str(value).strip()
        }

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(self._items, ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        os.replace(tmp, self.path)

    def get(self, package_id: str) -> str:
        return self._items.get(package_id.strip().lower(), "")

    def put(self, package_id: str, name: str) -> None:
        """空名 = 删除条目(别名清空时同步清理覆盖层)。"""
        lowered = package_id.strip().lower()
        if not lowered:
            return
        clean = name.strip()
        if clean:
            self._items[lowered] = clean
        else:
            self._items.pop(lowered, None)
        self._save()

    def count(self) -> int:
        return len(self._items)

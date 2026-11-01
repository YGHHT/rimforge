"""RimWorld Multiplayer 联机兼容检测 (RimCrow mgr_multiplayer_compat 语义)。

两个数据源:

1. 官方兼容表: bot.rimworldmultiplayer.com 的 mod-compatibility 元数据,
   保存到 ``data/multiplayer/official.json``,按 workshopId / 模组名给出 1-4 状态。
2. ``MpCompatFor`` 源码注解: 下载 rwmt/Multiplayer-Compatibility 源码 zip,
   正则扫描 ``MpCompatFor("package.id")`` 声明;官方表未收录的纯 XML 模组
   视为「完全可用」(xml_only),有兼容补丁声明的标 ``has_patch``。

状态: 0 未知 / 1 不兼容 / 2 勉强可用 / 3 基本可用 / 4 完全可用。
功能开关默认关闭(settings.multiplayer_compat_enabled),且仅当
Multiplayer 模组本身已安装时才出徽标——不联机的玩家完全不受打扰。
"""

from __future__ import annotations

import io
import json
import os
import re
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

from ..core.errors import ErrorCode, RimForgeError

MP_PACKAGE_ID = "rwmt.multiplayer"
MP_COMPAT_PACKAGE_ID = "rwmt.multiplayercompatibility"
OFFICIAL_URL = "https://bot.rimworldmultiplayer.com/mod-compatibility?version=1.1&format=metadata"
SOURCE_URL = "https://github.com/rwmt/Multiplayer-Compatibility/archive/refs/heads/master.zip"
HTTP_TIMEOUT = 30.0

MP_COMPAT_FOR_RE = re.compile(r'MpCompatFor\s*\(\s*@?"((?:[^"\\]|\\.)*)"')

STATUS_LABELS = {
    0: "未知",
    1: "不兼容",
    2: "勉强可用",
    3: "基本可用",
    4: "完全可用",
}

STATUS_DESCRIPTIONS = {
    0: "官方兼容表暂无明确结论。",
    1: "官方兼容表标记为无法正常联机使用。",
    2: "官方兼容表标记为可运行，但较多或重要功能不可用。",
    3: "官方兼容表标记为可运行，但少量功能可能不可用。",
    4: "官方兼容表标记为功能可正常使用。",
}

_BADGE_CLASS = {
    1: "text-accent-danger bg-accent-danger/15",
    2: "text-accent-warn bg-accent-warn/15",
    3: "text-accent-cool bg-accent-cool/15",
    4: "text-accent-success bg-accent-success/15",
}


def normalize_mp_package_id(value: Any) -> str:
    """RimCrow 语义:小写并剥掉 _steam/_local 实例后缀。"""
    return (
        str(value or "")
        .strip()
        .lower()
        .removesuffix("_steam")
        .removesuffix("_local")
    )


def normalize_status(value: Any) -> int:
    """官方表状态归一到 0-4;越界/非法值一律按未知处理。"""
    try:
        status = int(value)
    except (TypeError, ValueError):
        return 0
    return status if status in (1, 2, 3, 4) else 0


def badge_class(status: int) -> str:
    """前端徽标配色;0(未知)不展示徽标,由调用方保证。"""
    return _BADGE_CLASS.get(status, "")


def _decode_csharp_string(value: str) -> str:
    try:
        return bytes(str(value or ""), "utf-8").decode("unicode_escape")
    except Exception:
        return str(value or "")


def extract_mp_compat_package_ids(archive_bytes: bytes) -> set[str]:
    """Scan ``MpCompatFor("package.id")`` inside the compat mod's C# sources."""
    package_ids: set[str] = set()
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        for name in archive.namelist():
            normalized = name.replace("\\", "/")
            if not normalized.lower().endswith(".cs"):
                continue
            marker = f"/{normalized}"
            if "/Source/" not in marker and "/Source_Referenced/" not in marker:
                continue
            try:
                source = archive.read(name).decode("utf-8-sig")
            except UnicodeDecodeError:
                source = archive.read(name).decode("utf-8", errors="ignore")
            for match in MP_COMPAT_FOR_RE.finditer(source):
                package_id = normalize_mp_package_id(_decode_csharp_string(match.group(1)))
                if package_id:
                    package_ids.add(package_id)
    return package_ids


class MultiplayerCompatService:
    """Official compatibility table + MpCompatFor source scan, per-mod status."""

    def __init__(self, data_root: Path) -> None:
        self._dir = data_root / "multiplayer"
        self._official_path = self._dir / "official.json"
        self._ids_path = self._dir / "mp_compat_package_ids.json"

    # ---- 状态与更新 ----

    def status(self) -> dict[str, Any]:
        official = self._read_json(self._official_path)
        records = official.get("mods") if isinstance(official, dict) else official
        ids = self._read_json(self._ids_path)
        id_values = ids.get("package_ids") if isinstance(ids, dict) else ids
        return {
            "official_installed": bool(records),
            "official_entries": len(records) if isinstance(records, list) else 0,
            "source_ids": len(id_values) if isinstance(id_values, list) else 0,
            "updated_at": int(self._updated_at()),
        }

    def _updated_at(self) -> float:
        stamps = [path.stat().st_mtime for path in (self._official_path, self._ids_path) if path.exists()]
        return max(stamps) if stamps else 0.0

    def update(self, *, timeout: float = 120.0) -> dict[str, Any]:
        """拉取官方兼容表 + 扫描兼容模组源码,两份本地缓存都刷新。"""
        official_bytes = self._fetch(OFFICIAL_URL, timeout)
        self._dir.mkdir(parents=True, exist_ok=True)
        payload = json.loads(official_bytes.decode("utf-8-sig"))
        # 下载源通常是压缩 JSON;保存为稳定缩进,便于人工检查与差异比较
        self._official_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        source_bytes = self._fetch(SOURCE_URL, timeout)
        package_ids = sorted(extract_mp_compat_package_ids(source_bytes))
        self._ids_path.write_text(
            json.dumps({"package_ids": package_ids, "updated_at": int(time.time())}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return self.status()

    @staticmethod
    def _fetch(url: str, timeout: float) -> bytes:
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "RimForge"})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                data: bytes = response.read()
                return data
        except (OSError, ValueError) as exc:
            raise RimForgeError(ErrorCode.IO_ERROR, f"多人兼容数据下载失败: {exc}") from exc

    # ---- 逐模组状态 ----

    def enrich(
        self,
        mods: list[dict[str, Any]],
        active_ids: list[str],
        *,
        feature_enabled: bool,
    ) -> dict[str, Any]:
        """RimCrow enrich_mods 语义:返回表头 + 每模组 multiplayer_compat 状态。"""
        inventory_ids = {normalize_mp_package_id(mod.get("package_id")) for mod in mods}
        multiplayer_installed = MP_PACKAGE_ID in inventory_ids
        active_set = {normalize_mp_package_id(pid) for pid in active_ids}
        multiplayer_active = MP_PACKAGE_ID in active_set
        mp_compat_active = MP_COMPAT_PACKAGE_ID in active_set
        enabled = feature_enabled and multiplayer_installed

        official_by_workshop: dict[str, dict[str, Any]] = {}
        official_by_name: dict[str, dict[str, Any]] = {}
        source_ids: set[str] = set()
        if enabled:
            official_by_workshop, official_by_name = self._load_official_records()
            source_ids = self._load_source_ids()

        items: dict[str, dict[str, Any]] = {}
        for mod in mods:
            package_id = normalize_mp_package_id(mod.get("package_id"))
            status = self._build_status(
                mod,
                package_id=package_id,
                enabled=enabled,
                active_set=active_set,
                mp_compat_active=mp_compat_active,
                official_by_workshop=official_by_workshop,
                official_by_name=official_by_name,
                source_ids=source_ids,
            )
            if status is not None:
                items[package_id] = status
        return {
            "enabled": enabled,
            "feature_enabled": feature_enabled,
            "multiplayer_installed": multiplayer_installed,
            "multiplayer_active": multiplayer_active,
            "items": items,
        }

    def _build_status(
        self,
        mod: dict[str, Any],
        *,
        package_id: str,
        enabled: bool,
        active_set: set[str],
        mp_compat_active: bool,
        official_by_workshop: dict[str, dict[str, Any]],
        official_by_name: dict[str, dict[str, Any]],
        source_ids: set[str],
    ) -> dict[str, Any] | None:
        if not enabled:
            return None
        path = str(mod.get("path") or "")
        workshop_id = Path(path).name if path and mod.get("source") == "workshop" else ""
        official = official_by_workshop.get(workshop_id) if workshop_id else None
        official = official or official_by_name.get(str(mod.get("name") or "").strip().lower()) or {}
        official_status = normalize_status(official.get("status"))
        xml_only = not self._has_dll(Path(path)) if path else False

        effective = official_status if official_status else (4 if xml_only else 0)
        status_source = "official" if official_status else ("xml_only" if xml_only else "unknown")
        has_patch = package_id in source_ids
        patch_effective = has_patch and package_id in active_set and mp_compat_active
        return {
            "status": effective,
            "label": STATUS_LABELS.get(effective, "未知"),
            "description": STATUS_DESCRIPTIONS.get(effective, STATUS_DESCRIPTIONS[0]),
            "source": status_source,
            "has_patch": has_patch,
            "patch_effective": patch_effective,
            "badge_class": badge_class(effective),
        }

    def _load_official_records(self) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
        """官方表按 workshopId 与模组名两路索引(名字为小写兜底匹配)。"""
        payload = self._read_json(self._official_path)
        records = payload.get("mods") if isinstance(payload, dict) else payload
        by_workshop: dict[str, dict[str, Any]] = {}
        by_name: dict[str, dict[str, Any]] = {}
        if not isinstance(records, list):
            return by_workshop, by_name
        for item in records:
            if not isinstance(item, dict):
                continue
            record: dict[str, Any] = {
                "status": normalize_status(item.get("status")),
                "name": str(item.get("name") or "").strip(),
                "notes": str(item.get("notes") or "").strip(),
            }
            workshop_id = str(item.get("workshopId") or item.get("workshop_id") or "").strip()
            if workshop_id:
                by_workshop[workshop_id] = record
            name_key = record["name"].lower()
            if name_key:
                by_name[name_key] = record
        return by_workshop, by_name

    def _load_source_ids(self) -> set[str]:
        payload = self._read_json(self._ids_path)
        values: list[Any] = []
        if isinstance(payload, list):
            values = payload
        elif isinstance(payload, dict):
            for key in ("package_ids", "packageIds", "packages", "mods"):
                if isinstance(payload.get(key), list):
                    values.extend(payload[key])
            database = payload.get("database")
            if isinstance(database, dict):
                values.extend(database.keys())
        ids: set[str] = set()
        for item in values:
            if isinstance(item, str):
                normalized = normalize_mp_package_id(item)
            elif isinstance(item, dict):
                normalized = normalize_mp_package_id(
                    item.get("package_id") or item.get("packageId") or item.get("id")
                )
            else:
                continue
            if normalized:
                ids.add(normalized)
        return ids

    @staticmethod
    def _has_dll(mod_path: Path) -> bool:
        """XML-only 判定(RimCrow 语义:没有程序集 = 纯 XML 模组),命中即短路。"""
        for _current, dirs, files in os.walk(mod_path):
            if any(name.lower().endswith(".dll") for name in files):
                return True
            # Assemblies 之外不需要深挖;Source 是作者工程,直接剪枝
            dirs[:] = [name for name in dirs if name.lower() != "source"]
        return False

    @staticmethod
    def _read_json(path: Path) -> Any:
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return None

"""Steam Workshop DB 构建器 (RimSort database_builder 语义,家在补全页)。

- compare: 两份工坊 DB(A=待更新 / B=比较源)按 dependencies 出差异报告
- merge:   A ← B 递归更新产出 C;例外键整键替换不递归,purge 键丢弃
- build:   从已装工坊模组构建 DB 草稿(依赖来自现有扫描的 About.xml 解析)

RimSort 的 DB 形状:{"database": {packageId: {name/url/dependencies/...}}}。
依赖字段兼容 list 与 dict(取键集),与 RimSort _extract_dependencies 一致。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..core.errors import ErrorCode, RimForgeError

# RimSort app/constants.py:这些键不递归,直接用 B 的值整键替换
DB_BUILDER_RECURSE_EXCEPTIONS = (
    "incompatibleWith",
    "loadBefore",
    "loadAfter",
    "loadTop",
    "loadBottom",
)
# 下载源带的时间戳合并无意义,合并结果里丢弃
DB_BUILDER_PURGE_KEYS = ("external_time_created", "external_time_updated")


def _unwrap(payload: dict[str, Any]) -> dict[str, Any]:
    """兼容 {"database": {...}} 包裹与裸 packageId 映射两种输入。"""
    database = payload.get("database") if isinstance(payload, dict) else None
    return database if isinstance(database, dict) else (payload if isinstance(payload, dict) else {})


def extract_dependencies(database: dict[str, Any]) -> dict[str, set[str]]:
    """{packageId: 依赖键集};list/dict 依赖字段统一取键集。"""
    dependencies: dict[str, set[str]] = {}
    for mod_id, mod_data in database.items():
        if not isinstance(mod_data, dict):
            continue
        deps = mod_data.get("dependencies") or {}
        if isinstance(deps, dict):
            dependencies[str(mod_id)] = {str(key) for key in deps}
        elif isinstance(deps, list):
            dependencies[str(mod_id)] = {str(item) for item in deps}
        else:
            dependencies[str(mod_id)] = set()
    return dependencies


def compare_databases(payload_a: dict[str, Any], payload_b: dict[str, Any]) -> dict[str, Any]:
    """RimSort _compare_dependencies 语义 + 反向差异,产出对比报告。"""
    db_a = _unwrap(payload_a)
    db_b = _unwrap(payload_b)
    deps_a = extract_dependencies(db_a)
    deps_b = extract_dependencies(db_b)
    details: list[dict[str, Any]] = []
    for mod_id in sorted(set(deps_a) | set(deps_b)):
        set_a = deps_a.get(mod_id, set())
        set_b = deps_b.get(mod_id, set())
        if set_a == set_b:
            continue
        details.append(
            {
                "package_id": mod_id,
                "only_in_a": sorted(set_a - set_b),
                "only_in_b": sorted(set_b - set_a),
            }
        )
    return {
        "entries_a": len(db_a),
        "entries_b": len(db_b),
        "discrepancy_count": len(details),
        "details": details,
    }


def _deep_merge(node_a: dict[str, Any], node_b: dict[str, Any]) -> dict[str, Any]:
    # purge 键两侧都丢弃(下载源时间戳合并无意义)
    merged = {key: value for key, value in node_a.items() if key not in DB_BUILDER_PURGE_KEYS}
    for key, value in node_b.items():
        if key in DB_BUILDER_PURGE_KEYS:
            continue
        if key in DB_BUILDER_RECURSE_EXCEPTIONS or not (
            isinstance(value, dict) and isinstance(merged.get(key), dict)
        ):
            merged[key] = value
        else:
            merged[key] = _deep_merge(merged[key], value)
    return merged


def merge_databases(payload_a: dict[str, Any], payload_b: dict[str, Any]) -> dict[str, Any]:
    """RimSort _do_merge_databases 语义:递归更新 A ← B,产出 C;顶层 purge 键丢弃。"""
    if not isinstance(payload_a, dict) or not isinstance(payload_b, dict):
        raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "两份 DB 都必须是 JSON 对象")
    merged = _deep_merge(payload_a, payload_b)
    merged.pop("timestamp", None)
    return merged


def build_from_installed(mods: list[dict[str, Any]]) -> dict[str, Any]:
    """从已装工坊模组构建 DB 草稿:packageId → {name, url, steamId, dependencies}。

    mods 条目:{package_id, name, path, source, dependencies};workshop 模组以
    目录名作 workshop id(RimForge get_workshop_items 同一约定)。
    """
    database: dict[str, dict[str, Any]] = {}
    for mod in mods:
        if str(mod.get("source") or "") != "workshop":
            continue
        package_id = str(mod.get("package_id") or "").strip()
        if not package_id:
            continue
        path = str(mod.get("path") or "")
        workshop_id = Path(path).name if path else ""
        deps = {str(dep): "" for dep in (mod.get("dependencies") or [])}
        database[package_id] = {
            "name": str(mod.get("name") or package_id),
            "url": (
                f"https://steamcommunity.com/sharedfiles/filedetails/?id={workshop_id}"
                if workshop_id
                else ""
            ),
            "steamId": workshop_id,
            "steamAuthor": str(mod.get("author") or ""),
            "unpublished": False,
            "dependencies": deps,
        }
    return {"database": database, "timestamp": 0}


def load_database_file(path_text: str) -> dict[str, Any]:
    """读取一份 DB JSON 文件;路径与格式都校验。"""
    path = Path(str(path_text or "").strip().strip('"'))
    if not path.is_file():
        raise RimForgeError(ErrorCode.NOT_FOUND, f"文件不存在: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise RimForgeError(ErrorCode.IO_ERROR, f"读取失败 {path.name}: {exc}") from exc
    if not isinstance(payload, dict) or not _unwrap(payload):
        raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"{path.name} 不是工坊 DB(缺 database 键)")
    return payload

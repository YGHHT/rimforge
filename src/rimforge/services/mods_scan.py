"""Scan mod directories and parse About/About.xml metadata.

Covers the game's ``Data`` folder (Core + DLC), the local ``Mods`` folder and
the Steam workshop ``content/294100`` folder. Malformed About files are
reported instead of aborting the scan — real workshop mods are frequently
slightly invalid and RimWorld tolerates them.
"""

from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from pathlib import Path

logger = logging.getLogger(__name__)

_WS = re.compile(r"\s+")
# 作者手写的字面转义(两个字符的 \n),不是真正的换行
_ESCAPED_NEWLINE = re.compile(r"\\r\\n|\\n|\\r")


def _text(root: ET.Element, tag: str) -> str:
    return _WS.sub(" ", (root.findtext(tag) or "").strip())


def _description(root: ET.Element, tag: str = "description") -> str:
    """Normalize a description, keeping paragraph breaks.

    Workshop authors frequently write literal ``\\n`` instead of real newlines,
    so the raw text is de-escaped first. ``_text`` would flatten everything to
    one line, which loses the paragraphs the UI wants to render.
    """
    raw = _ESCAPED_NEWLINE.sub("\n", root.findtext(tag) or "")
    lines = [line.strip() for line in raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _items(root: ET.Element, tag: str) -> list[str]:
    values = []
    for item in root.findall(f"./{tag}/li"):
        text = _WS.sub(" ", (item.text or "").strip())
        if text:
            values.append(text)
    return values


def _referenced(root: ET.Element, tag: str) -> list[str]:
    """Parse rule lists whose entries are either <li>text</li> or <li><packageId>x</packageId></li>."""
    values = []
    for item in root.findall(f"./{tag}/li"):
        text = (item.findtext("packageId") or item.text or "").strip()
        if text:
            values.append(text.lower())
    return values


def _version_key(version: str) -> tuple[int, ...]:
    """'1.7.5014' → (1, 7, 5014),只取数字段用于版本比较。"""
    parts = []
    for chunk in version.split("."):
        digits = re.match(r"\d+", chunk)
        parts.append(int(digits.group()) if digits else 0)
    return tuple(parts) or (0,)


def _pick_version_block(root: ET.Element, tag: str, game_version: str) -> ET.Element | None:
    """挑 ``<tag><v1.6>…</v1.6><v1.7>…</v1.7></tag>`` 里匹配游戏版本的块。

    精确命中 → 取 ≤ 游戏版本的最高版 → 兜底取已声明的最高版。
    没有这个按版本包装就返回 None,调用方退回老式平铺标签。
    """
    wrapper = root.find(tag)
    if wrapper is None:
        return None
    blocks: dict[tuple[int, ...], ET.Element] = {}
    for child in wrapper:
        name = child.tag.lower().lstrip("v")
        if re.fullmatch(r"\d+(\.\d+)*", name):
            blocks[_version_key(name)] = child
    if not blocks:
        return None
    game = _version_key(game_version) if game_version else None
    if game is not None and game in blocks:
        return blocks[game]
    if game is not None:
        lower = [key for key in blocks if key <= game]
        if lower:
            return blocks[max(lower)]
    return blocks[max(blocks)]


def _referenced_block(block: ET.Element) -> list[str]:
    """从已选出的版本块里取 packageId 列表(结构与平铺标签的 li 相同)。"""
    values = []
    for item in block.findall("./li"):
        text = (item.findtext("packageId") or item.text or "").strip()
        if text:
            values.append(text.lower())
    return values


def _dependency_details_from(block: ET.Element) -> dict[str, dict[str, str]]:
    """版本块内的依赖展示信息(displayName / 工坊地址),与 _dependency_details 同构。"""
    details: dict[str, dict[str, str]] = {}
    for item in block.findall("./li"):
        package_id = (item.findtext("packageId") or "").strip().lower()
        if not package_id:
            continue
        name = _WS.sub(" ", (item.findtext("displayName") or "").strip())
        url = _WS.sub(
            " ",
            (item.findtext("steamWorkshopUrl") or item.findtext("downloadUrl") or "").strip(),
        )
        details[package_id] = {"name": name, "url": _normalize_url(url)}
    return details


def _versioned_list(root: ET.Element, base_tag: str, game_version: str) -> list[str] | None:
    """按版本包装优先(<baseTag>ByVersion),没有就 None 退回平铺 <baseTag>。"""
    block = _pick_version_block(root, f"{base_tag}ByVersion", game_version)
    return _referenced_block(block) if block is not None else None


def _normalize_url(url: str) -> str:
    """Convert steam://url/CommunityFilePage/<id> to an openable https link."""
    match = re.match(r"^steam://url/CommunityFilePage/(\d+)", url, re.IGNORECASE)
    if match:
        return f"https://steamcommunity.com/sharedfiles/filedetails/?id={match.group(1)}"
    return url


def _dependency_details(root: ET.Element) -> dict[str, dict[str, str]]:
    """Display name / workshop URL declared for each dependency, keyed by lowercase id."""
    details: dict[str, dict[str, str]] = {}
    for item in root.findall("./modDependencies/li"):
        package_id = (item.findtext("packageId") or "").strip().lower()
        if not package_id:
            continue
        name = _WS.sub(" ", (item.findtext("displayName") or "").strip())
        url = _WS.sub(
            " ",
            (item.findtext("steamWorkshopUrl") or item.findtext("downloadUrl") or "").strip(),
        )
        details[package_id] = {"name": name, "url": _normalize_url(url)}
    return details


def parse_about(about_path: Path, source: str, game_version: str = "") -> dict[str, object] | None:
    """Parse one About.xml into a mod dict, or None when unusable."""
    try:
        root = ET.parse(about_path).getroot()
    except (ET.ParseError, OSError):
        return None
    package_id = _text(root, "packageId")
    if not package_id:
        return None
    versions = _items(root, "supportedVersions")
    # 1.7 允许按游戏版本分包声明(modDependenciesByVersion 等):命中就用对应版本块,
    # 否则退回平铺标签。AncientCorps 这类模组只在版本块里声明依赖,漏解析会静默
    # 丢掉全部硬依赖,诊断就再也不报"缺少前置"。
    deps_block = _pick_version_block(root, "modDependenciesByVersion", game_version)
    if deps_block is not None:
        deps = _referenced_block(deps_block)
        dep_details = _dependency_details_from(deps_block)
        # 版本块命中是静默丢依赖的头号嫌疑(AncientCorps 回归):选了哪个块、
        # 拿到几条依赖,调试模式下必须能对出来
        logger.debug(
            "版本化依赖 %s:命中 <%s> 块,依赖 %d 项",
            package_id.lower(), deps_block.tag, len(deps),
        )
    else:
        deps = _referenced(root, "modDependencies")
        dep_details = _dependency_details(root)
    return {
        "package_id": package_id.lower(),
        "name": _text(root, "name") or about_path.parent.parent.name,
        "author": _text(root, "author"),
        "version": versions[-1] if versions else "",
        "supported_versions": versions,
        "description": _description(root),
        "source": source,
        "dependencies": deps,
        "dependency_details": dep_details,
        "load_after": _versioned_list(root, "loadAfter", game_version) or _referenced(root, "loadAfter"),
        "load_before": _versioned_list(root, "loadBefore", game_version) or _referenced(root, "loadBefore"),
        "incompatible_with": _versioned_list(root, "incompatibleWith", game_version) or _referenced(root, "incompatibleWith"),
        "path": str(about_path.parent.parent),
        "preview_path": _preview_path(about_path.parent.parent),
    }


def _preview_path(mod_root: Path) -> str:
    """Return About/Preview.png when present; empty string otherwise."""
    for name in ("Preview.png", "preview.png"):
        candidate = mod_root / "About" / name
        if candidate.exists():
            return str(candidate)
    return ""


def scan_mods(
    data_dir: Path | None,
    local_dir: Path | None,
    workshop_dir: Path | None,
    game_version: str = "",
) -> tuple[dict[str, dict[str, object]], list[str]]:
    """Return (mods by lowercase packageId, skipped folders)."""
    mods: dict[str, dict[str, object]] = {}
    broken: list[str] = []
    counts: dict[str, int] = {}

    def scan_dir(base: Path | None, source: str, max_depth: int = 0) -> None:
        if base is None or not base.exists():
            return
        for folder in sorted(base.iterdir()):
            if not folder.is_dir():
                continue
            about = folder / "About" / "About.xml"
            mod = parse_about(about, source, game_version) if about.exists() else None
            if mod is not None:
                # 本地模组没有 ACF 元数据:目录 mtime 充当「修改时间」(RimSort 列头语义);
                # 工坊模组由 _workspace_mod 里的 ACF timeupdated 优先覆盖。
                try:
                    mod["updated_at"] = int(folder.stat().st_mtime)
                except OSError:
                    mod["updated_at"] = 0
                mods[str(mod["package_id"])] = mod
                counts[source] = counts.get(source, 0) + 1
            elif max_depth > 0:
                scan_dir(folder, source, max_depth - 1)
            else:
                broken.append(str(folder))

    scan_dir(data_dir, "core")
    scan_dir(local_dir, "local")
    scan_dir(workshop_dir, "workshop")
    logger.info(
        "模组扫描完成:本体 %d / 本地 %d / 工坊 %d,损坏目录 %d,游戏版本 %s",
        counts.get("core", 0), counts.get("local", 0), counts.get("workshop", 0),
        len(broken), game_version or "未知",
    )
    if broken:
        logger.debug("模组扫描跳过(无有效 About.xml): %s", broken)
    return mods, broken

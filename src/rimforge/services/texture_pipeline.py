"""Full DDS/ZSTD texture pipeline (RimCrow semantics, adapted to rimforge).

Pipeline per mod:

    scan ``Textures/**.png`` → bucket (mask / min-clarity / scale fallback)
    → todds.exe encodes BC1/BC7 ``.dds`` (+ optional mipmaps / scaling)
    → optional ``zstandard`` pass writes ``.dds.zstd``
    → verify outputs → per-run history record

Original PNGs are never modified: every output is a sibling file
(``Tex.png`` → ``Tex.dds`` or ``Tex.dds.zstd``). The external encoder is
todds (https://github.com/todds-encoder/todds), downloaded automatically
from GitHub Releases on Windows, same as RimCrow's texture center.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import struct
import subprocess
import tempfile
import threading
import time
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from ..core.errors import ErrorCode, RimForgeError
from ..core.platform import CREATE_NO_WINDOW

TODDS_GITHUB_API = "https://api.github.com/repos/todds-encoder/todds/releases/latest"
TODDS_ASSET_PREFIX = "todds_Windows_"
TODDS_FALLBACK_VERSION = "0.4.1"
TODDS_FALLBACK_URL = (
    "https://github.com/todds-encoder/todds/releases/download/"
    f"v{TODDS_FALLBACK_VERSION}/{TODDS_ASSET_PREFIX}{TODDS_FALLBACK_VERSION}.zip"
)
TODDS_HTTP_TIMEOUT = 30.0

TEXTURE_DDS_EXT = ".dds"
TEXTURE_ZSTD_EXT = ".dds.zstd"
SOURCE_EXT = ".png"
MASK_SUFFIX = "_m"

# RimCrow SCALE_STEP_SEQUENCE: todds needs exact integer division, so each
# step carries its reduced rational (numerator, denominator).
SCALE_STEPS: tuple[int, ...] = (20, 25, 40, 50, 60, 75, 80)
SCALE_RATIONALS: dict[int, tuple[int, int]] = {
    20: (1, 5),
    25: (1, 4),
    40: (2, 5),
    50: (1, 2),
    60: (3, 5),
    75: (3, 4),
    80: (4, 5),
}
ENCODE_BATCH_SIZE = 10_000
RETRY_BATCH_SIZE = 64
HISTORY_LIMIT = 3
TASK_LOG_CAP = 400
ZSTD_RETRY_DELAYS = (0.1, 0.3)
PROCESS_MODES = ("all_overwrite", "scaled_only_overwrite", "all_skip_existing")

DEFAULT_OPTIONS: dict[str, Any] = {
    "output_format": "dds",  # dds | zstd
    "generate_mipmaps": True,
    "scale_factor": 1.0,  # 1.0 = 不缩放; 0.2..0.8 = SCALE_STEPS
    "max_size": 128,  # 最小清晰度:缩放后最短边不低于该值
    "process_mode": "scaled_only_overwrite",
    "skip_small_textures": True,
    "min_dimension": 128,
    "max_source_dimension": 2048,
    "encode_batch_timeout_seconds": 600,
    "dry_run": False,  # 试运行(RimSort todds_dry_run 语义):只扫描报告,不写任何文件
}

_TODDS_PROGRESS = re.compile(r"Progress:\s*(\d+)\s*/\s*(\d+)", re.IGNORECASE)


def _gcd(a: int, b: int) -> int:
    while b:
        a, b = b, a % b
    return a


def sanitize_options(raw: dict[str, Any] | None) -> dict[str, Any]:
    """Validate user options; unknown keys and bad values fall back to defaults."""
    merged = {key: value for key, value in (raw or {}).items() if key in DEFAULT_OPTIONS}
    merged = {**DEFAULT_OPTIONS, **merged}
    merged["output_format"] = "zstd" if str(merged.get("output_format")) == "zstd" else "dds"
    mode = str(merged.get("process_mode") or "")
    merged["process_mode"] = mode if mode in PROCESS_MODES else DEFAULT_OPTIONS["process_mode"]
    try:
        merged["generate_mipmaps"] = bool(merged.get("generate_mipmaps"))
        merged["skip_small_textures"] = bool(merged.get("skip_small_textures"))
        merged["dry_run"] = bool(merged.get("dry_run"))
        merged["max_size"] = max(0, int(merged.get("max_size") or 0))
        merged["min_dimension"] = max(0, int(merged.get("min_dimension") or 0))
        merged["max_source_dimension"] = max(0, int(merged.get("max_source_dimension") or 0))
        merged["encode_batch_timeout_seconds"] = max(
            60, int(merged.get("encode_batch_timeout_seconds") or 600)
        )
        merged["scale_factor"] = float(merged.get("scale_factor") or 1.0)
    except (TypeError, ValueError):
        return dict(DEFAULT_OPTIONS)
    scale_factor = float(merged["scale_factor"])
    if scale_factor <= 0.0 or scale_factor > 1.0 or abs(scale_factor - 1.0) <= 1e-6 or round(scale_factor * 100) not in SCALE_STEPS:
        merged["scale_factor"] = 1.0
    return merged


def preferred_scale_percent(options: dict[str, Any]) -> int | None:
    """Preferred scale as an exact percent; None means 原尺寸."""
    scale_factor = float(options.get("scale_factor") or 1.0)
    if scale_factor <= 0.0 or scale_factor > 1.0 or abs(scale_factor - 1.0) <= 1e-6:
        return None
    percent: int = round(scale_factor * 100)
    return percent if percent in SCALE_STEPS else None


def scale_step_candidates(options: dict[str, Any]) -> tuple[int, ...]:
    """Fallback ladder: preferred step first, then progressively milder steps."""
    preferred = preferred_scale_percent(options)
    if preferred is None:
        return ()
    index = SCALE_STEPS.index(preferred)
    return SCALE_STEPS[index:]


def supported_scale_percents(width: int, height: int) -> tuple[int, ...]:
    """Steps whose exact division todds can perform on this image size."""
    supported: list[int] = []
    for step in SCALE_STEPS:
        numerator, denominator = SCALE_RATIONALS[step]
        divisor = (4 * denominator) // _gcd(numerator, 4 * denominator)
        if width % divisor == 0 and height % divisor == 0:
            supported.append(step)
    return tuple(supported)


def pick_scale_percent(
    width: int,
    height: int,
    candidates: tuple[int, ...],
    min_output_size: int,
) -> int | None:
    """First fallback step whose shortest edge stays above the clarity floor."""
    shortest = min(width, height)
    for step in candidates:
        numerator, denominator = SCALE_RATIONALS[step]
        if (shortest * numerator) < (min_output_size * denominator):
            continue
        return step
    return None


def outside_recommended_range(
    width: int,
    height: int,
    *,
    skip_small: bool,
    min_dimension: int,
    max_source_dimension: int,
) -> bool:
    """超范围:过小或过大的源图保留原尺寸(RimCrow skip_small_textures 语义)。"""
    if not skip_small:
        return False
    if width < min_dimension or height < min_dimension:
        return True
    return max_source_dimension > 0 and max(width, height) > max_source_dimension


def output_suffix(options: dict[str, Any]) -> str:
    return TEXTURE_ZSTD_EXT if str(options.get("output_format")) == "zstd" else TEXTURE_DDS_EXT


def entry_needs_action(entry: dict[str, Any], process_mode: str) -> bool:
    """增量/覆盖判定(RimCrow _entry_needs_action 语义)。"""
    if process_mode == "all_skip_existing":
        return not bool(entry.get("output_exists"))
    if process_mode == "scaled_only_overwrite":
        if bool(entry.get("is_mask")):
            return True
        return entry.get("scale_percent") is not None
    return True


def build_batches(
    entries: list[dict[str, Any]], batch_size: int = ENCODE_BATCH_SIZE
) -> list[dict[str, Any]]:
    """Group pending entries into todds batches by (overwrite, scale_percent)."""
    grouped: dict[tuple[bool, int | None], list[dict[str, Any]]] = {}
    for entry in entries:
        if not bool(entry.get("needs_action")):
            continue
        key = (bool(entry.get("overwrite_existing")), entry.get("scale_percent"))
        grouped.setdefault(key, []).append(entry)
    ordered = sorted(
        grouped.items(),
        key=lambda item: (
            item[0][1] is not None,  # 原尺寸批次先行
            item[0][1] or 999,
            not item[0][0],  # 覆盖批次优先
        ),
    )
    batches: list[dict[str, Any]] = []
    for (overwrite_existing, scale_percent), batch_entries in ordered:
        for offset in range(0, len(batch_entries), batch_size):
            batches.append(
                {
                    "overwrite_existing": overwrite_existing,
                    "scale_percent": scale_percent,
                    "entries": batch_entries[offset : offset + batch_size],
                }
            )
    return batches


def iter_texture_roots(mod_path: Path) -> list[Path]:
    """Every ``Textures/`` directory in the mod; ``Source/`` is never touched."""
    roots: list[Path] = []
    stack = [mod_path]
    while stack:
        current = stack.pop()
        try:
            children = sorted(current.iterdir())
        except OSError:
            continue
        for child in children:
            if not child.is_dir():
                continue
            name = child.name.lower()
            if name == "textures":
                roots.append(child)
            elif name != "source":
                stack.append(child)
    return roots


def inspect_png_header(path: Path) -> dict[str, Any] | None:
    """Fast IHDR/tRNS parse: width/height/has_alpha without decoding pixels."""
    try:
        with path.open("rb") as handle:
            if handle.read(8) != b"\x89PNG\r\n\x1a\n":
                return None
            has_trns = False
            width = height = 0
            color_type: int | None = None
            while True:
                length_bytes = handle.read(4)
                if len(length_bytes) < 4:
                    return None
                (chunk_length,) = struct.unpack(">I", length_bytes)
                chunk_type = handle.read(4)
                if len(chunk_type) < 4:
                    return None
                chunk_data = handle.read(chunk_length)
                if len(chunk_data) < chunk_length or len(handle.read(4)) < 4:
                    return None
                if chunk_type == b"IHDR":
                    if len(chunk_data) < 13:
                        return None
                    width, height = struct.unpack(">II", chunk_data[0:8])
                    color_type = chunk_data[9]
                elif chunk_type == b"tRNS":
                    has_trns = True
                elif chunk_type == b"IDAT":
                    if not width or not height or color_type is None:
                        return None
                    return {
                        "width": width,
                        "height": height,
                        "has_alpha": color_type in (4, 6) or has_trns,
                        "image_format": "PNG",
                    }
                if chunk_type == b"IEND":
                    return None
    except OSError:
        return None


def inspect_source_image(path: Path) -> dict[str, Any]:
    """Header-first inspect with Pillow fallback (precise_alpha=False 语义)。"""
    if path.suffix.lower() == SOURCE_EXT:
        fast = inspect_png_header(path)
        if fast is not None:
            return fast
    try:
        from PIL import Image
    except ImportError as exc:  # pragma: no cover - pillow is a hard dependency
        raise RimForgeError(ErrorCode.INTERNAL, "缺少 Pillow（uv add pillow）") from exc
    try:
        with Image.open(path) as image:
            has_alpha = False
            if image.mode in ("RGBA", "LA"):
                has_alpha = True
            elif image.mode == "P":
                has_alpha = "transparency" in image.info
            return {
                "width": int(image.size[0]),
                "height": int(image.size[1]),
                "has_alpha": has_alpha,
                "image_format": str(image.format or "").upper(),
            }
    except Exception as exc:
        raise RimForgeError(ErrorCode.IO_ERROR, f"贴图无法解析: {path.name}: {exc}") from exc


@dataclass
class TextureTask:
    """One pipeline run: progress, log lines, per-mod stats, cancel event."""

    task_id: str
    package_ids: list[str]
    options: dict[str, Any]
    status: str = "running"  # running | done | failed | cancelled
    progress: int = 0
    message: str = ""
    logs: list[str] = field(default_factory=list)
    per_mod: list[dict[str, Any]] = field(default_factory=list)
    totals: dict[str, Any] = field(default_factory=dict)
    failures: list[dict[str, str]] = field(default_factory=list)
    started_at: float = field(default_factory=time.time)
    finished_at: float = 0.0
    cancel_event: threading.Event = field(default_factory=threading.Event, repr=False)

    def log(self, message: str) -> None:
        self.logs.append(message)
        if len(self.logs) > TASK_LOG_CAP:
            del self.logs[: len(self.logs) - TASK_LOG_CAP]

    def to_payload(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "status": self.status,
            "progress": self.progress,
            "message": self.message,
            "logs": list(self.logs[-80:]),
            "per_mod": list(self.per_mod),
            "totals": dict(self.totals),
            "failures": list(self.failures[-40:]),
            "running": self.status == "running",
        }


class TexturePipeline:
    """todds-backed DDS/ZSTD pipeline with RimCrow bucketing semantics."""

    def __init__(self, data_root: Path) -> None:
        self._tools_dir = data_root / "texture-tools"
        self._history_dir = data_root / "texture" / "history"
        self._lock = threading.RLock()
        self._task: TextureTask | None = None

    # ---- todds 工具管理 ----

    @property
    def todds_exe(self) -> Path:
        return self._tools_dir / "todds.exe"

    def todds_status(self) -> dict[str, Any]:
        exe = self.todds_exe
        info: dict[str, Any] = {}
        marker = self._tools_dir / "todds.json"
        if marker.exists():
            with contextlib.suppress(OSError, ValueError):
                info = json.loads(marker.read_text(encoding="utf-8"))
        return {
            "installed": exe.exists(),
            "path": str(exe) if exe.exists() else "",
            "version": str(info.get("version") or ""),
            "downloaded_at": int(info.get("downloaded_at") or 0),
        }

    def download_todds(self, *, timeout: float = 180.0) -> dict[str, Any]:
        """Download the latest todds Windows release and extract todds.exe."""
        if os.name != "nt":
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "todds 自动下载目前仅支持 Windows")
        archive_bytes, version = self._fetch_todds_archive(timeout=timeout)
        self._tools_dir.mkdir(parents=True, exist_ok=True)
        try:
            with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
                for member in archive.namelist():
                    if Path(member).name.lower() in ("todds.exe", "todds"):
                        archive.extract(member, self._tools_dir)
        except zipfile.BadZipFile as exc:
            raise RimForgeError(ErrorCode.IO_ERROR, f"todds 压缩包无效: {exc}") from exc
        if not self.todds_exe.exists():
            raise RimForgeError(ErrorCode.NOT_FOUND, "压缩包内未找到 todds.exe")
        marker = {"version": version, "downloaded_at": int(time.time())}
        (self._tools_dir / "todds.json").write_text(
            json.dumps(marker, ensure_ascii=False), encoding="utf-8"
        )
        return self.todds_status()

    def _fetch_todds_archive(self, *, timeout: float) -> tuple[bytes, str]:
        """Latest release asset by name prefix; fixed fallback URL on any failure."""
        asset_url = ""
        version = TODDS_FALLBACK_VERSION
        try:
            request = urllib.request.Request(
                TODDS_GITHUB_API,
                headers={"User-Agent": "RimForge", "Accept": "application/vnd.github+json"},
            )
            with urllib.request.urlopen(request, timeout=TODDS_HTTP_TIMEOUT) as response:
                release = json.loads(response.read().decode("utf-8"))
            for asset in release.get("assets") or []:
                name = str(asset.get("name") or "")
                if name.startswith(TODDS_ASSET_PREFIX) and name.endswith(".zip"):
                    asset_url = str(asset.get("browser_download_url") or "")
                    version = name.removeprefix(TODDS_ASSET_PREFIX).removesuffix(".zip")
                    break
        except (OSError, ValueError):
            asset_url = ""
        if not asset_url:
            asset_url = TODDS_FALLBACK_URL
            version = TODDS_FALLBACK_VERSION
        try:
            request = urllib.request.Request(asset_url, headers={"User-Agent": "RimForge"})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read(), version
        except (OSError, ValueError) as exc:
            raise RimForgeError(ErrorCode.IO_ERROR, f"todds 下载失败: {exc}") from exc

    # ---- 扫描 ----

    def collect_source_files(self, mod_path: Path) -> list[tuple[Path, str, os.stat_result]]:
        """``Textures/**.png`` sources with rel paths and stat snapshots."""
        sources: list[tuple[Path, str, os.stat_result]] = []
        for root in iter_texture_roots(mod_path):
            for current, dirs, files in os.walk(root):
                dirs.sort()
                for name in sorted(files):
                    if Path(name).suffix.lower() != SOURCE_EXT:
                        continue
                    source = Path(current) / name
                    try:
                        sources.append(
                            (source, source.relative_to(mod_path).as_posix(), source.stat())
                        )
                    except OSError:
                        continue
        return sources

    def collect_output_stats(self, mod_path: Path) -> dict[str, dict[str, Any]]:
        """Existing ``.dds`` / ``.dds.zstd`` outputs keyed by rel path."""
        stats: dict[str, dict[str, Any]] = {}
        for root in iter_texture_roots(mod_path):
            for current, _dirs, files in os.walk(root):
                for name in files:
                    lower = name.lower()
                    if lower.endswith(TEXTURE_ZSTD_EXT):
                        output_format = "zstd"
                    elif lower.endswith(TEXTURE_DDS_EXT):
                        output_format = "dds"
                    else:
                        continue
                    path = Path(current) / name
                    try:
                        stat = path.stat()
                    except OSError:
                        continue
                    stats[path.relative_to(mod_path).as_posix()] = {
                        "path": str(path),
                        "size": int(stat.st_size),
                        "mtime_ns": int(stat.st_mtime_ns),
                        "format": output_format,
                    }
        return stats

    def mod_texture_stats(self, mod_path: Path) -> dict[str, int]:
        """Light rglob counts for the metrics card (no image decoding)."""
        png_count = dds_count = zstd_count = 0
        source_bytes = output_bytes = 0
        for root in iter_texture_roots(mod_path):
            for current, _dirs, files in os.walk(root):
                for name in files:
                    lower = name.lower()
                    path = Path(current) / name
                    try:
                        size = path.stat().st_size
                    except OSError:
                        continue
                    if lower.endswith(TEXTURE_ZSTD_EXT):
                        zstd_count += 1
                        output_bytes += size
                    elif lower.endswith(TEXTURE_DDS_EXT):
                        dds_count += 1
                        output_bytes += size
                    elif lower.endswith(SOURCE_EXT):
                        png_count += 1
                        source_bytes += size
        return {
            "png_count": png_count,
            "dds_count": dds_count,
            "zstd_count": zstd_count,
            "source_bytes": source_bytes,
            "output_bytes": output_bytes,
        }

    # ---- 计划(纯逻辑,可单测) ----

    def project_entries(
        self,
        sources: list[tuple[Path, str, os.stat_result]],
        mod_path: Path,
        options: dict[str, Any],
        output_stats: dict[str, dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """RimCrow _project_mod_index 语义:分桶 + needs_action + 输出状态。"""
        suffix = output_suffix(options)
        preferred = preferred_scale_percent(options)
        candidates = scale_step_candidates(options)
        min_output_size = max(1, int(options.get("max_size") or 0)) if preferred is not None else 0
        process_mode = str(options.get("process_mode"))
        entries: list[dict[str, Any]] = []
        for source, rel_path, source_stat in sources:
            entry: dict[str, Any] = {
                "source_path": str(source),
                "rel_path": rel_path,
                "source_size": int(source_stat.st_size),
                "source_mtime_ns": int(source_stat.st_mtime_ns),
                "output_rel_path": str(PurePosixPath(rel_path).with_suffix(suffix)),
                "width": 0,
                "height": 0,
                "has_alpha": False,
                "is_mask": rel_path.lower().endswith(f"{MASK_SUFFIX}{SOURCE_EXT}"),
                "scale_percent": None,
                "plan_kind": "keep_original",
                "plan_label": "原尺寸",
                "engine_unsupported": False,
                "needs_action": False,
                "overwrite_existing": process_mode != "all_skip_existing",
            }
            output_rel = str(entry["output_rel_path"])
            output_info = output_stats.get(output_rel) or {}
            entry["output_path"] = str(mod_path / PurePosixPath(output_rel))
            entry["output_exists"] = bool(output_info)
            entry["output_size"] = int(output_info.get("size") or 0)
            entry["output_mtime_ns"] = int(output_info.get("mtime_ns") or 0)
            try:
                info = inspect_source_image(source)
            except RimForgeError as exc:
                entry["engine_unsupported"] = True
                entry["plan_label"] = exc.message
                entries.append(entry)
                continue
            width = int(info["width"])
            height = int(info["height"])
            entry["width"] = width
            entry["height"] = height
            entry["has_alpha"] = bool(info.get("has_alpha"))
            if info.get("image_format") not in ("", "PNG"):
                entry["engine_unsupported"] = True
                entry["plan_label"] = "扩展名为 PNG 但内容不是 PNG"
                entries.append(entry)
                continue
            oversize = outside_recommended_range(
                width,
                height,
                skip_small=bool(options.get("skip_small_textures", True)),
                min_dimension=int(options.get("min_dimension") or 0),
                max_source_dimension=int(options.get("max_source_dimension") or 0),
            )
            scale: int | None = None
            if preferred is not None and not oversize and not entry["is_mask"]:
                scale = pick_scale_percent(width, height, candidates, min_output_size)
            if oversize:
                entry["plan_label"] = "超范围不缩放"
            elif entry["is_mask"]:
                entry["plan_label"] = "遮罩贴图不缩放"
            elif scale is not None:
                entry["scale_percent"] = scale
                entry["plan_kind"] = "scaled" if scale == preferred else "fallback"
                entry["plan_label"] = f"{scale}%"
            entry["needs_action"] = entry_needs_action(entry, process_mode)
            entries.append(entry)
        return entries

    # ---- 生成任务 ----

    def start_generate(
        self,
        package_ids: list[str],
        resolve_dir: Callable[[str], Path | None],
        options: dict[str, Any],
    ) -> dict[str, Any]:
        """Start one pipeline run in a daemon thread; returns the task payload."""
        with self._lock:
            if self._task is not None and self._task.status == "running":
                raise RimForgeError(ErrorCode.CONFLICT, "已有贴图任务在运行，请先等待完成或取消")
            task = TextureTask(
                task_id=f"tex-{int(time.time() * 1000)}",
                package_ids=list(package_ids),
                options=sanitize_options(options),
            )
            self._task = task
        thread = threading.Thread(target=self._run_task, args=(task, resolve_dir), daemon=True)
        thread.start()
        return task.to_payload()

    def run_blocking(
        self,
        package_ids: list[str],
        resolve_dir: Callable[[str], Path | None],
        options: dict[str, Any],
    ) -> dict[str, Any]:
        """Synchronous pipeline run (RimSort auto_run_todds_before_launch 语义)。"""
        with self._lock:
            if self._task is not None and self._task.status == "running":
                raise RimForgeError(ErrorCode.CONFLICT, "已有贴图任务在运行")
            task = TextureTask(
                task_id=f"tex-{int(time.time() * 1000)}",
                package_ids=list(package_ids),
                options=sanitize_options(options),
            )
            self._task = task
        self._run_task(task, resolve_dir)
        return task.to_payload()

    def cancel_generate(self) -> dict[str, Any]:
        with self._lock:
            task = self._task
        if task is None or task.status != "running":
            return {"ok": False, "message": "没有正在运行的贴图任务"}
        task.cancel_event.set()
        return {"ok": True}

    def task_status(self) -> dict[str, Any] | None:
        with self._lock:
            task = self._task
        return task.to_payload() if task else None

    def _run_task(self, task: TextureTask, resolve_dir: Callable[[str], Path | None]) -> None:
        totals: dict[str, Any] = {
            "generated": 0,
            "zstd": 0,
            "failed": 0,
            "skipped": 0,
            "output_bytes": 0,
        }
        if not self.todds_exe.exists():
            task.status = "failed"
            task.message = "未找到 todds.exe，请先在贴图页下载工具"
            task.log(task.message)
            self._finish_task(task, totals)
            return
        try:
            self._generate(task, resolve_dir, totals)
        except RimForgeError as exc:
            task.status = "failed"
            task.message = exc.message
            task.log(f"失败:{exc.message}")
        except Exception as exc:
            task.status = "failed"
            task.message = f"贴图管线异常: {exc}"
            task.log(task.message)
        if task.cancel_event.is_set() and task.status == "running":
            task.status = "cancelled"
            task.message = "已取消(软停:当前模组跑完即止)"
        self._finish_task(task, totals)

    def _finish_task(self, task: TextureTask, totals: dict[str, Any]) -> None:
        task.finished_at = time.time()
        task.totals = {**totals, "elapsed_seconds": round(task.finished_at - task.started_at, 1)}
        self._history_append(task)

    def _generate(
        self,
        task: TextureTask,
        resolve_dir: Callable[[str], Path | None],
        totals: dict[str, Any],
    ) -> None:
        options = task.options
        zstd_mode = str(options["output_format"]) == "zstd"
        targets: list[tuple[str, Path]] = []
        for package_id in task.package_ids:
            directory = resolve_dir(package_id)
            if directory is not None and directory.exists():
                targets.append((package_id, directory))
            else:
                task.log(f"跳过 {package_id}:没有本地目录")
        if not targets:
            task.status = "failed"
            task.message = "没有可处理的模组目录"
            return
        task.message = f"扫描 {len(targets)} 个模组的贴图…"
        batches: list[dict[str, Any]] = []
        batch_mods: list[str] = []
        for index, (package_id, directory) in enumerate(targets):
            if task.cancel_event.is_set():
                return
            sources = self.collect_source_files(directory)
            output_stats = self.collect_output_stats(directory)
            entries = self.project_entries(sources, directory, options, output_stats)
            pending = [entry for entry in entries if entry["needs_action"]]
            task.per_mod.append(
                {
                    "package_id": package_id,
                    "png_count": len(sources),
                    "pending": len(pending),
                    "up_to_date": len(entries) - len(pending),
                    "fallback": sum(1 for entry in entries if entry["plan_kind"] == "fallback"),
                }
            )
            totals["skipped"] += len(entries) - len(pending)
            for batch in build_batches(pending):
                batches.append(batch)
                batch_mods.append(package_id)
            task.progress = 5 + int((index + 1) / len(targets) * 15)
            task.message = f"扫描完成:{package_id}({len(sources)} 张,待处理 {len(pending)})"
        if not batches:
            task.message = "全部输出已是最新,无需生成"
            task.status = "done"
            task.progress = 100
            return
        if bool(options.get("dry_run")):
            # RimSort todds_dry_run 语义:扫描阶段已算出待处理清单,到此为止,不碰 todds
            pending_total = sum(int(item.get("pending") or 0) for item in task.per_mod)
            task.message = f"试运行:待生成 {pending_total} 张输出,未写入任何文件"
            task.log(task.message)
            task.status = "done"
            task.progress = 100
            return
        generated_by_mod: dict[str, int] = {package_id: 0 for package_id, _dir in targets}
        batch_total = len(batches)
        done_entries = 0
        for batch_index, batch in enumerate(batches):
            if task.cancel_event.is_set():
                return
            scale_percent = batch["scale_percent"]
            scale_label = f"{scale_percent}%" if scale_percent is not None else "原尺寸"
            task.message = f"生成 DDS:第 {batch_index + 1}/{batch_total} 批({scale_label})"
            entries = list(batch["entries"])
            failures = self._encode_batch(entries, options, task, batch["overwrite_existing"])
            if failures:
                task.log(f"第 {batch_index + 1} 批 {len(failures)} 项失败,重试一次…")
                retry = [entry for entry, _exc in failures]
                failures = self._encode_batch(
                    retry,
                    options,
                    task,
                    batch["overwrite_existing"],
                    batch_size=RETRY_BATCH_SIZE,
                )
            failed_ids = {id(entry) for entry, _exc in failures}
            succeeded = [entry for entry in entries if id(entry) not in failed_ids]
            dds_success_count = len(succeeded)
            if zstd_mode and succeeded:
                ok_entries, zstd_failures = self._finalize_zstd(succeeded)
                totals["zstd"] += len(ok_entries)
                for entry, exc in zstd_failures:
                    task.log(f"ZSTD 压缩失败:{Path(entry['source_path']).name}:{exc}(保留 .dds)")
                succeeded = ok_entries
                failures = failures + list(zstd_failures)
            totals["generated"] += dds_success_count
            for entry in succeeded:
                totals["output_bytes"] += int(entry.get("output_size") or 0)
            if task.cancel_event.is_set():
                totals["skipped"] += len(succeeded) + len(failures)
            else:
                totals["generated"] += len(succeeded)
                totals["failed"] += len(failures)
                generated_by_mod[batch_mods[batch_index]] += len(succeeded)
                for entry, exc in failures:
                    task.failures.append({"source": entry["rel_path"], "error": str(exc)})
            for stat in task.per_mod:
                if stat["package_id"] == batch_mods[batch_index]:
                    stat["generated"] = generated_by_mod[batch_mods[batch_index]]
            done_entries += len(entries)
            task.progress = 20 + int((batch_index + 1) / batch_total * 78)
            task.message = f"已处理 {done_entries} 张(第 {batch_index + 1}/{batch_total} 批)"
        task.status = "done"
        task.progress = 100
        task.message = (
            f"完成:生成 {totals['generated']} 张 DDS"
            + (f"、{totals['zstd']} 个 ZSTD" if zstd_mode else "")
            + (f"、失败 {totals['failed']}" if totals["failed"] else "")
        )

    # ---- todds 编码 ----

    def _encode_batch(
        self,
        entries: list[dict[str, Any]],
        options: dict[str, Any],
        task: TextureTask,
        overwrite_existing: bool,
        *,
        batch_size: int = ENCODE_BATCH_SIZE,
    ) -> list[tuple[dict[str, Any], Exception]]:
        """Run todds on the batch file list; returns (entry, error) failures."""
        failures: list[tuple[dict[str, Any], Exception]] = []
        for offset in range(0, len(entries), batch_size):
            chunk = entries[offset : offset + batch_size]
            if task.cancel_event.is_set():
                failures.extend(
                    (entry, RimForgeError(ErrorCode.INTERNAL, "已取消")) for entry in chunk
                )
                continue
            failures.extend(self._encode_chunk(chunk, options, task, overwrite_existing))
        return failures

    def _encode_chunk(
        self,
        entries: list[dict[str, Any]],
        options: dict[str, Any],
        task: TextureTask,
        overwrite_existing: bool,
    ) -> list[tuple[dict[str, Any], Exception]]:
        scale_percent = entries[0].get("scale_percent")
        command = [
            str(self.todds_exe),
            "-f",
            "BC1",
            "-af",
            "BC7",
            "-o" if overwrite_existing else "-on",
            "-vf",
            "-r",
            "Textures",
            "-t",
            "-p",
        ]
        if not bool(options.get("generate_mipmaps", True)):
            command.append("-nm")
        if scale_percent is None:
            command.append("-fs")
        else:
            command.extend(["-sc", str(int(scale_percent))])
            max_size = int(options.get("max_size") or 0)
            if max_size > 0:
                command.extend(["-ms", str(max_size)])
        file_list: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", newline="\n", delete=False, suffix=".txt"
            ) as handle:
                file_list = Path(handle.name)
                for entry in entries:
                    handle.write(f"{entry['source_path']}\n")
            command.append(str(file_list))
            timeout = max(300, int(options.get("encode_batch_timeout_seconds") or 600))
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=CREATE_NO_WINDOW,
            )
            assert process.stdout is not None
            self._pump_todds_output(process, task, timeout)
            returncode = process.wait(timeout=10)
            if returncode != 0:
                raise RimForgeError(ErrorCode.IO_ERROR, f"todds 退出码 {returncode}")
        except subprocess.TimeoutExpired:
            process.kill()
            return [(entry, RimForgeError(ErrorCode.IO_ERROR, f"todds 超时({timeout}s)")) for entry in entries]
        except RimForgeError as exc:
            with contextlib.suppress(Exception):
                if process.poll() is None:
                    process.kill()
            return [(entry, exc) for entry in entries]
        except OSError as exc:
            return [
                (entry, RimForgeError(ErrorCode.IO_ERROR, f"todds 启动失败: {exc}"))
                for entry in entries
            ]
        finally:
            if file_list is not None:
                with contextlib.suppress(OSError):
                    file_list.unlink()
        return self._verify_generated(entries)

    def _pump_todds_output(
        self, process: subprocess.Popen[str], task: TextureTask, timeout: float
    ) -> None:
        """Consume todds stdout until EOF; enforces the timeout and cancel."""
        stdout = process.stdout
        if stdout is None:  # pragma: no cover - Popen(stdout=PIPE) 恒有流
            return
        deadline = time.monotonic() + timeout
        for line in stdout:
            if task.cancel_event.is_set():
                process.kill()
                raise RimForgeError(ErrorCode.INTERNAL, "已取消")
            if time.monotonic() > deadline:
                process.kill()
                raise subprocess.TimeoutExpired(cmd="todds", timeout=timeout)
            match = _TODDS_PROGRESS.search(line)
            if match:
                task.log(f"todds 进度 {match.group(1)}/{match.group(2)}")

    def _verify_generated(
        self,
        entries: list[dict[str, Any]],
    ) -> list[tuple[dict[str, Any], Exception]]:
        """Confirm each expected .dds exists with non-zero size."""
        failures: list[tuple[dict[str, Any], Exception]] = []
        for entry in entries:
            dds_path = Path(entry["source_path"]).with_suffix(TEXTURE_DDS_EXT)
            entry["dds_path"] = str(dds_path)
            try:
                stat = dds_path.stat()
            except OSError as exc:
                failures.append(
                    (entry, RimForgeError(ErrorCode.IO_ERROR, f"生成结果未写出: {dds_path.name}({exc})"))
                )
                continue
            if stat.st_size <= 0:
                failures.append(
                    (entry, RimForgeError(ErrorCode.IO_ERROR, f"生成结果为空: {dds_path.name}"))
                )
                continue
            entry["output_size"] = int(stat.st_size)
        return failures

    # ---- ZSTD ----

    def _finalize_zstd(
        self, entries: list[dict[str, Any]]
    ) -> tuple[list[dict[str, Any]], list[tuple[dict[str, Any], Exception]]]:
        """Compress verified .dds files to .dds.zstd and remove intermediates."""
        try:
            import zstandard
        except ImportError as exc:
            raise RimForgeError(
                ErrorCode.INTERNAL, "缺少 zstandard,无法生成 ZSTD 贴图(uv add zstandard)"
            ) from exc
        compressor = zstandard.ZstdCompressor(level=0)
        succeeded: list[dict[str, Any]] = []
        failures: list[tuple[dict[str, Any], Exception]] = []
        for entry in entries:
            dds_path = Path(entry.get("dds_path") or "")
            zstd_path = Path(entry["source_path"]).with_suffix(TEXTURE_ZSTD_EXT)
            try:
                self._compress_one(compressor, dds_path, zstd_path)
                entry["output_size"] = int(zstd_path.stat().st_size)
                with contextlib.suppress(OSError):
                    dds_path.unlink()
                entry["output_path"] = str(zstd_path)
                succeeded.append(entry)
            except Exception as exc:
                failures.append((entry, exc))
        return succeeded, failures

    @staticmethod
    def _compress_one(compressor: Any, dds_path: Path, zstd_path: Path) -> None:
        last_error: OSError | None = None
        for delay in (0.0, *ZSTD_RETRY_DELAYS):
            if delay:
                time.sleep(delay)
            try:
                with dds_path.open("rb") as source, zstd_path.open("wb") as target:
                    compressor.copy_stream(source, target)
                return
            except OSError as exc:
                last_error = exc
        assert last_error is not None
        raise last_error

    # ---- 清理 ----

    def clean_preview(
        self,
        resolve_dirs: list[Path],
        *,
        include_zstd: bool = True,
        orphans_only: bool = False,
    ) -> dict[str, Any]:
        """List generated outputs that would be deleted, grouped per file."""
        items: list[dict[str, Any]] = []
        total_bytes = 0
        for mod_path in resolve_dirs:
            outputs = self.collect_output_stats(mod_path)
            for rel_path, info in sorted(outputs.items()):
                if info["format"] == "zstd" and not include_zstd:
                    continue
                if orphans_only and self._has_source(mod_path, rel_path):
                    continue
                items.append(
                    {
                        "mod_path": str(mod_path),
                        "mod_name": mod_path.name,
                        "rel_path": rel_path,
                        "format": info["format"],
                        "bytes": int(info["size"]),
                    }
                )
                total_bytes += int(info["size"])
        return {"items": items, "count": len(items), "bytes": total_bytes}

    @staticmethod
    def _has_source(mod_path: Path, output_rel_path: str) -> bool:
        for suffix in (TEXTURE_ZSTD_EXT, TEXTURE_DDS_EXT):
            if output_rel_path.lower().endswith(suffix):
                stem = output_rel_path[: -len(suffix)] + SOURCE_EXT
                return (mod_path / PurePosixPath(stem)).exists()
        return False

    def clean_execute(
        self,
        resolve_dirs: list[Path],
        *,
        include_zstd: bool = True,
        orphans_only: bool = False,
    ) -> dict[str, Any]:
        preview = self.clean_preview(
            resolve_dirs, include_zstd=include_zstd, orphans_only=orphans_only
        )
        deleted = 0
        freed = 0
        failures: list[str] = []
        for item in preview["items"]:
            path = Path(item["mod_path"]) / PurePosixPath(item["rel_path"])
            try:
                path.unlink()
                deleted += 1
                freed += int(item["bytes"])
            except OSError as exc:
                failures.append(f"{path.name}: {exc}")
        return {"ok": True, "deleted": deleted, "freed_bytes": freed, "failures": failures}

    # ---- 历史 ----

    def history_list(self, limit: int = HISTORY_LIMIT) -> dict[str, Any]:
        records: list[dict[str, Any]] = []
        if self._history_dir.exists():
            for path in sorted(self._history_dir.glob("run-*.json"), reverse=True)[:limit]:
                with contextlib.suppress(OSError, ValueError):
                    payload = json.loads(path.read_text(encoding="utf-8"))
                    payload["file"] = path.name
                    records.append(payload)
        return {"items": records}

    def _history_append(self, task: TextureTask) -> None:
        try:
            self._history_dir.mkdir(parents=True, exist_ok=True)
            record = {
                "started_at": int(task.started_at),
                "finished_at": int(task.finished_at),
                "status": task.status,
                "options": dict(task.options),
                "package_ids": list(task.package_ids),
                "totals": dict(task.totals),
                "per_mod": list(task.per_mod),
                "message": task.message,
            }
            path = self._history_dir / f"run-{int(task.finished_at * 1000)}.json"
            path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
            stale = sorted(self._history_dir.glob("run-*.json"))[:-HISTORY_LIMIT]
            for old in stale:
                with contextlib.suppress(OSError):
                    old.unlink()
        except OSError:
            pass

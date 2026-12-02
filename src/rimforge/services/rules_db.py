"""External community rules database (RimSort Community-Rules-Database format).

The DB ships as a ZIP of a JSON document keyed by packageId. RimForge downloads
it from a configurable URL (default: the RimSort community repo), unpacks it
under ``data/dbs/community_rules/`` and tracks expiry so the app can refresh it
on startup. Format compatibility means the community-maintained rule set is
usable with zero local curation.
"""

from __future__ import annotations

import hashlib
import io
import json
import time
import urllib.request  # noqa: F401  # tests patch this urlopen for download fallback
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..core.errors import ErrorCode, RimForgeError
from ..core.models import ModRule
from .external_dbs import normalize_local_path, resolve_local_path
from .http_client import fetch_with_headers

DEFAULT_RULES_URL = (
    "https://github.com/RimSort/Community-Rules-Database/archive/refs/heads/main.zip"
)
DB_DIR_NAME = "dbs"
RULES_DIR_NAME = "community_rules"
META_FILE = "meta.json"
RULES_FILE = "rules.json"

_EXPIRY_SECONDS = 7 * 24 * 3600


@dataclass(slots=True)
class RulesDbStatus:
    installed: bool
    entry_count: int
    updated_at: float | None
    expires_at: float | None
    url: str
    stale: bool
    content_hash: str = ""
    content_verified: bool = False

    def to_public(self) -> dict[str, object]:
        return {
            "installed": self.installed,
            "entry_count": self.entry_count,
            "updated_at": self.updated_at,
            "expires_at": self.expires_at,
            "url": self.url,
            "stale": self.stale,
            "content_hash": self.content_hash,
            "content_verified": self.content_verified,
        }


class RulesDbService:
    """Download / parse / serve the external community rules database."""

    def __init__(self, data_root: Path, url: str = DEFAULT_RULES_URL) -> None:
        self.default_url = url
        self._config_path = data_root / "db_sources.json"
        self._data_root = data_root
        self._dir = data_root / DB_DIR_NAME / RULES_DIR_NAME
        self._rules_path = self._dir / RULES_FILE
        self._meta_path = self._dir / META_FILE
        self._cache: dict[str, list[ModRule]] | None = None
        # 来源四模式(对齐 ExternalZipDb):none/github/url/local,配置并入 db_sources.json
        self.mode = "url"
        self.url = url
        self.repo = ""
        self.local_path = ""
        self.fallbacks: list[str] | None = None
        self.apply_source()
        self.migrate_legacy_local_path()

    def configure(self, mode: str, url: str = "", repo: str = "", local_path: str = "", fallbacks: list[str] | None = None) -> dict[str, Any]:
        """保存社区规则库来源;配置与外部 DB 同文件(db_sources.json),键 = community_rules。"""
        if mode not in ("none", "github", "url", "local"):
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"未知来源模式: {mode}")
        try:
            configs = json.loads(self._config_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            configs = {}
        if not isinstance(configs, dict):
            configs = {}
        entry: dict[str, Any] = {
            "mode": mode,
            "url": url.strip(),
            "repo": repo.strip(),
            "local": normalize_local_path(local_path, self._data_root),
        }
        if fallbacks is not None:
            entry["fallbacks"] = [str(f).strip() for f in fallbacks if str(f).strip()]
        configs["community_rules"] = entry
        self._config_path.parent.mkdir(parents=True, exist_ok=True)
        self._config_path.write_text(json.dumps(configs, ensure_ascii=False, indent=2), encoding="utf-8")
        return self.apply_source()

    def apply_source(self) -> dict[str, Any]:
        try:
            configs = json.loads(self._config_path.read_text(encoding="utf-8"))
            config = configs.get("community_rules") if isinstance(configs, dict) else None
        except (OSError, ValueError):
            config = None
        config = config if isinstance(config, dict) else {}
        self.mode = str(config.get("mode") or "url")
        self.url = str(config.get("url") or "").strip() or self.default_url
        self.repo = str(config.get("repo") or "").strip()
        self.local_path = str(config.get("local") or "").strip()
        self.fallbacks = config.get("fallbacks") if isinstance(config.get("fallbacks"), list) else None
        if self.mode == "github" and self.repo:
            repo = self.repo.strip()
            if repo.startswith(("http://", "https://")):
                self.url = repo
            else:
                owner, _, name = repo.partition("/")
                self.url = f"https://github.com/{owner}/{name}/archive/refs/heads/main.zip"
        return {
            "name": "community_rules", "mode": self.mode, "url": self.url,
            "repo": self.repo, "local": self.local_path,
            # github 模式没填仓库 = 用内置默认源(UI 显示中性徽标,不暴露具体仓库名)
            "is_default": self.mode == "github" and not self.repo,
        }

    def _resolve_fallbacks(self) -> list[str]:
        raw = self.fallbacks if self.fallbacks is not None else [
            f"https://ghfast.top/{self.url}",
            f"https://gh-proxy.com/{self.url}",
        ]
        out: list[str] = []
        for entry in raw:
            entry = str(entry).strip()
            if not entry:
                continue
            if "{url}" in entry:
                out.append(entry.replace("{url}", self.url))
            elif entry.endswith("/"):
                out.append(entry + self.url)
            else:
                out.append(entry)
        return [url for url in out if url and url != self.url]

    def migrate_legacy_local_path(self) -> bool:
        """老配置一次性迁移:安装目录内的绝对 local 改存相对路径(幂等,启动时调)。"""
        try:
            configs = json.loads(self._config_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        if not isinstance(configs, dict):
            return False
        entry = configs.get("community_rules")
        if not isinstance(entry, dict) or not entry.get("local"):
            return False
        normalized = normalize_local_path(str(entry["local"]), self._data_root)
        if normalized == str(entry["local"]):
            return False
        entry["local"] = normalized
        self._config_path.parent.mkdir(parents=True, exist_ok=True)
        self._config_path.write_text(json.dumps(configs, ensure_ascii=False, indent=2), encoding="utf-8")
        self.apply_source()
        return True

    def _local_payload(self) -> dict[str, object]:
        """本地来源:.json 直读(communityRules 文档);.zip 走 _extract_rules。"""
        path = resolve_local_path(self.local_path, self._data_root)
        if not path.exists():
            raise RimForgeError(ErrorCode.NOT_FOUND, f"本地文件不存在: {path}")
        if path.suffix.lower() == ".json":
            try:
                parsed = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise RimForgeError(ErrorCode.IO_ERROR, f"community rules 本地 JSON 无效: {exc}") from exc
            if isinstance(parsed, dict) and ("rules" in parsed or self._looks_like_rules(parsed)):
                return parsed
            raise RimForgeError(ErrorCode.IO_ERROR, "community rules: 本地 JSON 不是规则文档")
        return self._extract_rules(path.read_bytes())

    # ---- queries ----

    def _active_path(self) -> Path | None:
        """当前来源实际生效的数据文件:local=用户手抄文件,其他=下载缓存。"""
        if self.mode == "local" and self.local_path:
            path = resolve_local_path(self.local_path, self._data_root)
            return path if path.exists() else None
        return self._rules_path if self._rules_path.exists() else None

    def _active_source_exists(self) -> bool:
        return self._active_path() is not None

    def _file_hash(self) -> str:
        """生效文件内容 sha256 前 12 位,用户可直接拿去核对文件。"""
        path = self._active_path()
        if path is None:
            return ""
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(65536), b""):
                digest.update(chunk)
        return digest.hexdigest()[:12]

    def status(self) -> RulesDbStatus:
        meta = self._read_meta()
        entries = len(self.load()) if self._active_source_exists() else 0
        raw_updated = meta.get("updated_at")
        raw_expires = meta.get("expires_at")
        updated = float(raw_updated) if isinstance(raw_updated, (int, float)) else None
        expires = float(raw_expires) if isinstance(raw_expires, (int, float)) else None
        current_hash = self._file_hash()
        recorded_hash = str(meta.get("content_hash") or "")
        # 老库升级前没有指纹基线:首次 status() 顺手补写当前文件指纹,
        # 避免把"历史上下载过但没记录"误报成"有改动"。
        active = self._active_path()
        if active is not None and self.mode != "local" and not recorded_hash and current_hash:
            preserved = {key: meta.get(key) for key in ("updated_at", "expires_at")}
            self._write_meta(content_hash=current_hash)
            backfilled = self._read_meta()
            for key, value in preserved.items():
                if value is not None:
                    backfilled[key] = value
                else:
                    backfilled.pop(key, None)
            self._meta_path.write_text(json.dumps(backfilled, ensure_ascii=False), encoding="utf-8")
            recorded_hash = current_hash
        return RulesDbStatus(
            installed=self._active_source_exists(),
            entry_count=entries,
            updated_at=updated,
            expires_at=expires,
            url=str(meta.get("url") or self.url),
            stale=bool(expires and time.time() > expires),
            content_hash=current_hash,
            # local 模式:每次读的就是手抄文件本身,内容即真相,视为已校验
            # 下载模式:必须与 meta 记录一致才算校验通过(304 不改文件也不会变)
            content_verified=bool(
                current_hash and (self.mode == "local" or current_hash == recorded_hash)
            ),
        )

    def _source_signature(self) -> tuple[Any, ...]:
        """当前来源指纹:排序每次都查,用户改本地 JSON/切来源后必须重新解析。"""
        try:
            path = resolve_local_path(self.local_path, self._data_root)
            stat = path.stat()
            local_sig = (str(path), stat.st_mtime_ns, stat.st_size)
        except (OSError, ValueError):
            local_sig = (self.local_path, None, None)
        return (self.mode, self.url, local_sig, self._rules_path.stat().st_mtime_ns if self._rules_path.exists() else None)

    def load(self) -> dict[str, list[ModRule]]:
        """Return parsed rules keyed by lower-case package id.

        按来源配置读取:local 模式直接读用户配置的 JSON(图中 `数据库/communityRules.json`),
        其他模式读下载缓存 `_rules_path`。指纹变了(用户改文件/切来源)自动重建,
        使「直接编辑规则文件 → 点自动排序」立即生效。
        """
        signature = self._source_signature()
        if self._cache is not None and getattr(self, "_cache_sig", None) == signature:
            return self._cache
        payload: dict[str, object] | None = None
        if self.mode == "local" and self.local_path:
            try:
                payload = self._local_payload()
            except RimForgeError:
                payload = None
        if payload is None and self._rules_path.exists():
            try:
                payload = json.loads(self._rules_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                payload = None
        if payload is None:
            self._cache = {}
        else:
            from ..core.rules import parse_community_rules

            try:
                self._cache = parse_community_rules(payload)
            except RimForgeError:
                self._cache = {}
        self._cache_sig = signature
        return self._cache

    def rules_for(self, package_id: str) -> list[ModRule]:
        return self.load().get(package_id.strip().lower(), [])

    def needs_update(self) -> bool:
        status = self.status()
        return not status.installed or status.stale

    # ---- mutation ----

    def _request_headers(self) -> dict[str, str]:
        """条件 GET 头(ETag/Last-Modified),命中 304 时跳过安装。"""
        meta = self._read_meta()
        headers: dict[str, str] = {"User-Agent": "RimForge/0.9"}
        if meta.get("etag"):
            headers["If-None-Match"] = str(meta["etag"])
        if meta.get("last_modified"):
            headers["If-Modified-Since"] = str(meta["last_modified"])
        return headers

    def _write_meta(self, etag: str = "", last_modified: str = "", content_hash: str | None = None) -> None:
        """写来源元数据;content_hash=None 保留旧值,显式串写新内容指纹。"""
        meta = self._read_meta()
        now = time.time()
        meta["url"] = self.url
        meta["updated_at"] = now
        meta["expires_at"] = now + _EXPIRY_SECONDS
        if etag:
            meta["etag"] = etag
        if last_modified:
            meta["last_modified"] = last_modified
        if content_hash is not None:
            meta["content_hash"] = content_hash
        self._meta_path.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")

    def _touch_fresh(self, response_headers: dict[str, str]) -> None:
        """304:数据未变。只刷新过期时间,不改 updated_at、不换内容指纹。"""
        original = self._read_meta()
        updated = original.get("updated_at")
        self._write_meta(
            str(response_headers.get("etag") or original.get("etag") or ""),
            str(response_headers.get("last-modified") or original.get("last_modified") or ""),
            content_hash=None,
        )
        if updated is not None:
            restored = self._read_meta()
            restored["updated_at"] = updated
            self._meta_path.write_text(json.dumps(restored, ensure_ascii=False), encoding="utf-8")

    def update(self, *, timeout: float = 30.0) -> dict[str, Any]:
        """按来源配置安装;返回公开状态 payload。

        多源下载回退(SJMCL fallbackUrls 语义):主源 + 内置 GitHub 镜像逐个尝试;
        local 模式 .json 直读 / .zip 解包;none = 停用。
        条件 GET(ETag/Last-Modified):304 命中则保留旧数据只刷新过期时间。
        """
        if self.mode == "none":
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "社区规则库来源为 none(已停用),先在设置页应用其他模式")
        result_label = "reloaded"
        response_headers: dict[str, str] = {}
        if self.mode == "local":
            payload = self._local_payload()
        else:
            data: bytes | None = None
            last_error: Exception | None = None
            headers = self._request_headers()
            for url in [self.url, *self._resolve_fallbacks()]:
                try:
                    data, response_headers = fetch_with_headers(url, headers=headers, timeout=timeout, retries=0)
                    if response_headers.get("status") == "304":
                        self._touch_fresh(response_headers)
                        return self.status().to_public() | {"up_to_date": True, "update_result": "up_to_date"}
                    self.url = url
                    break
                except (OSError, ValueError) as exc:
                    last_error = exc
            if data is None:
                raise RimForgeError(
                    ErrorCode.IO_ERROR, f"community rules download failed({len(self._resolve_fallbacks()) + 1} sources): {last_error}"
                )
            payload = self._extract_rules(data)
            result_label = "downloaded"
        parsed = self._install(payload, response_headers if self.mode != "local" else None)
        return self.status().to_public() | {"entries_parsed": len(parsed), "update_result": result_label}

    def _extract_rules(self, data: bytes) -> dict[str, object]:
        """Find the first JSON document inside the ZIP that looks like rules."""
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                for name in archive.namelist():
                    if not name.lower().endswith(".json"):
                        continue
                    candidate = archive.read(name)
                    try:
                        parsed = json.loads(candidate.decode("utf-8"))
                    except ValueError:
                        continue
                    if isinstance(parsed, dict) and (
                        "rules" in parsed or self._looks_like_rules(parsed)
                    ):
                        return parsed
        except zipfile.BadZipFile as exc:
            raise RimForgeError(ErrorCode.IO_ERROR, f"community rules zip invalid: {exc}") from exc
        raise RimForgeError(ErrorCode.NOT_FOUND, "no rules document found in archive")

    @staticmethod
    def _looks_like_rules(payload: dict[str, object]) -> bool:
        sample = next(iter(payload.values()), None)
        return isinstance(sample, dict) and any(
            key in sample for key in ("loadAfter", "loadBefore", "incompatibleWith")
        )

    def _install(self, payload: dict[str, object], response_headers: dict[str, str] | None = None) -> dict[str, list[ModRule]]:
        self._dir.mkdir(parents=True, exist_ok=True)
        headers = response_headers or {}
        if self.mode == "local":
            # local 模式数据就是用户手抄文件,不写 _rules_path、不刷 meta 日期
            self._cache = None
            return self.load()
        self._rules_path.write_text(
            json.dumps(payload, ensure_ascii=False), encoding="utf-8"
        )
        self._write_meta(
            str(headers.get("etag") or ""),
            str(headers.get("last-modified") or ""),
            content_hash=self._file_hash(),
        )
        self._cache = None
        return self.load()

    def _read_meta(self) -> dict[str, object]:
        if not self._meta_path.exists():
            return {}
        try:
            meta = json.loads(self._meta_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return meta if isinstance(meta, dict) else {}

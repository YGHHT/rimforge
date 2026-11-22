"""External community rules database (RimSort Community-Rules-Database format).

The DB ships as a ZIP of a JSON document keyed by packageId. RimForge downloads
it from a configurable URL (default: the RimSort community repo), unpacks it
under ``data/dbs/community_rules/`` and tracks expiry so the app can refresh it
on startup. Format compatibility means the community-maintained rule set is
usable with zero local curation.
"""

from __future__ import annotations

import io
import json
import time
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..core.errors import ErrorCode, RimForgeError
from ..core.models import ModRule
from .external_dbs import normalize_local_path, resolve_local_path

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

    def to_public(self) -> dict[str, object]:
        return {
            "installed": self.installed,
            "entry_count": self.entry_count,
            "updated_at": self.updated_at,
            "expires_at": self.expires_at,
            "url": self.url,
            "stale": self.stale,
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
            owner, _, repo = self.repo.partition("/")
            self.url = f"https://github.com/{owner}/{repo}/archive/refs/heads/main.zip"
        return {"name": "community_rules", "mode": self.mode, "url": self.url, "repo": self.repo, "local": self.local_path}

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

    def status(self) -> RulesDbStatus:
        meta = self._read_meta()
        entries = len(self.load()) if self._rules_path.exists() else 0
        raw_updated = meta.get("updated_at")
        raw_expires = meta.get("expires_at")
        updated = float(raw_updated) if isinstance(raw_updated, (int, float)) else None
        expires = float(raw_expires) if isinstance(raw_expires, (int, float)) else None
        return RulesDbStatus(
            installed=self._rules_path.exists(),
            entry_count=entries,
            updated_at=updated,
            expires_at=expires,
            url=str(meta.get("url") or self.url),
            stale=bool(expires and time.time() > expires),
        )

    def load(self) -> dict[str, list[ModRule]]:
        """Return parsed rules keyed by lower-case package id."""
        if self._cache is not None:
            return self._cache
        if not self._rules_path.exists():
            return {}
        try:
            payload = json.loads(self._rules_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        from ..core.rules import parse_community_rules

        try:
            self._cache = parse_community_rules(payload)
        except RimForgeError:
            self._cache = {}
        return self._cache

    def rules_for(self, package_id: str) -> list[ModRule]:
        return self.load().get(package_id.strip().lower(), [])

    def needs_update(self) -> bool:
        status = self.status()
        return not status.installed or status.stale

    # ---- mutation ----

    def update(self, *, timeout: float = 30.0) -> dict[str, Any]:
        """按来源配置安装;返回公开状态 payload。

        多源下载回退(SJMCL fallbackUrls 语义):主源 + 内置 GitHub 镜像逐个尝试;
        local 模式 .json 直读 / .zip 解包;none = 停用。
        """
        if self.mode == "none":
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "社区规则库来源为 none(已停用),先在设置页应用其他模式")
        if self.mode == "local":
            payload = self._local_payload()
        else:
            data: bytes | None = None
            last_error: Exception | None = None
            for url in [self.url, *self._resolve_fallbacks()]:
                try:
                    with urllib.request.urlopen(url, timeout=timeout) as response:
                        data = response.read()
                    self.url = url
                    break
                except (OSError, ValueError) as exc:
                    last_error = exc
            if data is None:
                raise RimForgeError(
                    ErrorCode.IO_ERROR, f"community rules download failed({len(self._resolve_fallbacks()) + 1} sources): {last_error}"
                )
            payload = self._extract_rules(data)
        parsed = self._install(payload)
        return self.status().to_public() | {"entries_parsed": len(parsed)}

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

    def _install(self, payload: dict[str, object]) -> dict[str, list[ModRule]]:
        self._dir.mkdir(parents=True, exist_ok=True)
        self._rules_path.write_text(
            json.dumps(payload, ensure_ascii=False), encoding="utf-8"
        )
        now = time.time()
        self._meta_path.write_text(
            json.dumps(
                {
                    "url": self.url,
                    "updated_at": now,
                    "expires_at": now + _EXPIRY_SECONDS,
                }
            ),
            encoding="utf-8",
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

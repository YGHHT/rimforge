"""External community ZIP databases (RimSort database family).

One generic downloader serves the whole family: Steam Workshop Database,
Use This Instead, No Version Warning and RimWorld Versions — each is a GitHub
repo ZIP with a JSON document keyed by packageId. Downloads land under
``data/dbs/<name>/`` with expiry metadata, mirroring RulesDbService.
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

_EXPIRY_SECONDS = 7 * 24 * 3600

DATABASES: dict[str, str] = {
    "workshop_db": "https://github.com/RimSort/Steam-Workshop-Database/archive/refs/heads/main.zip",
    "use_this_instead": "https://github.com/RimSort/Use-This-Instead-Database/archive/refs/heads/main.zip",
    "no_version_warning": "https://github.com/RimSort/No-Version-Warning-Database/archive/refs/heads/main.zip",
    "rimworld_versions": "https://github.com/RimSort/RimWorld-Versions-Database/archive/refs/heads/main.zip",
}


@dataclass(slots=True)
class ExternalDbStatus:
    name: str
    installed: bool
    entry_count: int
    updated_at: float | None
    url: str
    stale: bool

    def to_public(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "installed": self.installed,
            "entry_count": self.entry_count,
            "updated_at": self.updated_at,
            "url": self.url,
            "stale": self.stale,
        }


VALID_SOURCE_MODES = ("none", "github", "url", "local")


class ExternalZipDb:
    """Download / parse / serve one packageId-keyed ZIP database.

    来源四模式(J 批,R13):none = 库视为不存在(已下载数据保留,load() 返回空);
    github = owner/repo 归档;url = 直链;local = 本地 zip 路径。配置存
    ``data/db_sources.json``,"应用"=写配置,"立即更新"=按配置触发下载——两个独立动作。
    """

    def __init__(self, name: str, url: str, data_root: Path, config_path: Path | None = None) -> None:
        self.name = name
        self.default_url = url
        self._config_path = config_path or data_root / "db_sources.json"
        self.mode = "url"
        self.url = url
        self.repo = ""
        self.local_path = ""
        self._dir = data_root / "dbs" / name
        self._data_path = self._dir / "data.json"
        self._meta_path = self._dir / "meta.json"
        self._cache: dict[str, Any] | None = None
        self.apply_source()

    def _read_configs(self) -> dict[str, dict[str, Any]]:
        try:
            payload = json.loads(self._config_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return payload if isinstance(payload, dict) else {}

    def configure(self, mode: str, url: str = "", repo: str = "", local_path: str = "") -> dict[str, Any]:
        """保存来源配置;**不触发下载**(与 apply/update 分离,§7 拍板)。"""
        if mode not in VALID_SOURCE_MODES:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"未知来源模式: {mode}")
        configs = self._read_configs()
        configs[self.name] = {"mode": mode, "url": url.strip(), "repo": repo.strip(), "local": local_path.strip()}
        self._config_path.parent.mkdir(parents=True, exist_ok=True)
        self._config_path.write_text(json.dumps(configs, ensure_ascii=False, indent=2), encoding="utf-8")
        return self.apply_source()

    def apply_source(self) -> dict[str, Any]:
        """把已保存配置生效到本对象(刷新 mode/url 等)。"""
        config = self._read_configs().get(self.name, {})
        self.mode = str(config.get("mode") or "url")
        self.url = str(config.get("url") or "").strip() or self.default_url
        self.repo = str(config.get("repo") or "").strip()
        self.local_path = str(config.get("local") or "").strip()
        if self.mode == "github" and self.repo:
            owner, _, repo = self.repo.partition("/")
            self.url = f"https://github.com/{owner}/{repo}/archive/refs/heads/main.zip"
        return self.source_info()

    def source_info(self) -> dict[str, Any]:
        return {"name": self.name, "mode": self.mode, "url": self.url, "repo": self.repo, "local": self.local_path}

    def _local_zip_payload(self) -> bytes:
        path = Path(self.local_path)
        if not path.exists():
            raise RimForgeError(ErrorCode.NOT_FOUND, f"本地文件不存在: {path}")
        return path.read_bytes()

    def status(self) -> ExternalDbStatus:
        meta = self._read_meta()
        entries = 0
        if self._data_path.exists():
            entries = len(self.load())
        updated = meta.get("updated_at")
        return ExternalDbStatus(
            name=self.name,
            installed=self._data_path.exists(),
            entry_count=entries,
            updated_at=float(updated) if isinstance(updated, (int, float)) else None,
            url=str(meta.get("url") or self.url),
            stale=bool(meta.get("expires_at") and time.time() > float(meta["expires_at"])),
        )

    def load(self) -> dict[str, Any]:
        """Return the raw document keyed by lower-case package id."""
        if self._cache is not None:
            return self._cache
        if not self._data_path.exists():
            return {}
        try:
            payload = json.loads(self._data_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        payload = payload.get("database", payload) if isinstance(payload, dict) else {}
        cache: dict[str, Any] = {
            str(key).lower(): value for key, value in payload.items() if isinstance(value, dict)
        }
        self._cache = cache
        return cache

    def entries_for(self, package_id: str) -> dict[str, Any]:
        entry: dict[str, Any] = self.load().get(package_id.strip().lower(), {})
        return entry

    def needs_update(self) -> bool:
        status = self.status()
        return not status.installed or status.stale

    def update(self, *, timeout: float = 60.0) -> ExternalDbStatus:
        if self.mode == "none":
            # none = 库视为不存在:不下载、不加载;已下载数据保留(§7 拍板)
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"{self.name} 来源为 none(已停用),先在补全页应用其他模式")
        try:
            if self.mode == "local":
                data = self._local_zip_payload()
            else:
                with urllib.request.urlopen(self.url, timeout=timeout) as response:
                    data = response.read()
        except (OSError, ValueError) as exc:
            raise RimForgeError(ErrorCode.IO_ERROR, f"{self.name} download failed: {exc}") from exc
        payload = self._extract(data)
        self._install(payload)
        return self.status()

    def _extract(self, data: bytes) -> dict[str, Any]:
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                for name in archive.namelist():
                    if not name.lower().endswith(".json"):
                        continue
                    try:
                        parsed = json.loads(archive.read(name).decode("utf-8"))
                    except ValueError:
                        continue
                    if isinstance(parsed, dict) and ("database" in parsed or self._looks_like_db(parsed)):
                        return parsed
        except zipfile.BadZipFile as exc:
            raise RimForgeError(ErrorCode.IO_ERROR, f"{self.name} zip invalid: {exc}") from exc
        raise RimForgeError(ErrorCode.NOT_FOUND, f"{self.name}: no database document in archive")

    @staticmethod
    def _looks_like_db(payload: dict[str, Any]) -> bool:
        sample = next(iter(payload.values()), None)
        return isinstance(sample, dict)

    def _install(self, payload: dict[str, Any]) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        self._data_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        now = time.time()
        self._meta_path.write_text(
            json.dumps({"url": self.url, "updated_at": now, "expires_at": now + _EXPIRY_SECONDS}),
            encoding="utf-8",
        )
        self._cache = None

    def _read_meta(self) -> dict[str, Any]:
        if not self._meta_path.exists():
            return {}
        try:
            meta = json.loads(self._meta_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return meta if isinstance(meta, dict) else {}


class ExternalDbManager:
    """All external ZIP databases by name."""

    def __init__(self, data_root: Path) -> None:
        config_path = data_root / "db_sources.json"
        self._dbs = {
            name: ExternalZipDb(name, url, data_root, config_path=config_path)
            for name, url in DATABASES.items()
        }

    def configure(self, name: str, mode: str, url: str = "", repo: str = "", local_path: str = "") -> dict[str, Any]:
        db = self.get(name)
        return db.configure(mode, url=url, repo=repo, local_path=local_path)

    def apply_source(self, name: str) -> dict[str, Any]:
        return self.get(name).apply_source()

    def sources(self) -> list[dict[str, Any]]:
        return [db.source_info() for db in self._dbs.values()]

    def get(self, name: str) -> ExternalZipDb:
        db = self._dbs.get(name)
        if db is None:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"unknown database: {name}")
        return db

    def status_all(self) -> list[dict[str, Any]]:
        return [db.status().to_public() for db in self._dbs.values()]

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
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..core.errors import ErrorCode, RimForgeError

_EXPIRY_SECONDS = 7 * 24 * 3600

# 内置 GitHub 直连回退镜像(SJMCL fallbackUrls 语义):主源失败按序尝试;
# "{url}" 替换为完整 URL。镜像时效性强,可用 db_sources.json 的
# "fallbacks" 键整体覆盖(空数组 = 关闭回退)。
DEFAULT_FALLBACK_TEMPLATES = (
    "https://ghfast.top/{url}",
    "https://gh-proxy.com/{url}",
)

DATABASES: dict[str, str] = {
    "workshop_db": "https://github.com/RimSort/Steam-Workshop-Database/archive/refs/heads/main.zip",
    "use_this_instead": "https://github.com/RimSort/Use-This-Instead-Database/archive/refs/heads/main.zip",
    "no_version_warning": "https://github.com/RimSort/No-Version-Warning-Database/archive/refs/heads/main.zip",
    "rimworld_versions": "https://github.com/RimSort/RimWorld-Versions-Database/archive/refs/heads/main.zip",
    # 模组译名库(第六库):社区仓库暂未建立,默认走本地种子文件(用户 数据库 目录);
    # 这里只是占位直链,github 模式启用前需先建库。
    "mod_names": "https://github.com/RimForgeCN/Mod-Names-Database/archive/refs/heads/main.zip",
}

# 缺省本地来源:未在 db_sources.json 配置过的库落到这里(相对 data_root)
DEFAULT_LOCAL_SOURCES: dict[str, str] = {
    "mod_names": "数据库/modNames.json",
}


def normalize_local_path(path: str, data_root: Path) -> str:
    """持久化本地库路径:安装目录内的绝对路径转存相对(如 ``数据库/steamDB.json``)。

    用户安装后 db_sources.json 里不再固化 ``D:\\...`` 这类盘符绝对路径——
    安装目录整体搬家/换机重装,随包的种子文件依然可用;安装目录之外
    (用户自定义外部库)保持绝对路径原样。
    """
    raw = str(path).strip()
    if not raw:
        return ""
    candidate = Path(raw)
    if not candidate.is_absolute():
        return raw
    try:
        return candidate.resolve().relative_to(data_root.resolve()).as_posix()
    except ValueError:
        return raw


def resolve_local_path(path: str, data_root: Path) -> Path:
    """还原本地库路径:相对路径以 data_root(安装目录的 data/)为基准解析。"""
    candidate = Path(str(path).strip())
    if candidate.is_absolute():
        return candidate
    return data_root / candidate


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
        self._data_root = data_root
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

    def configure(self, mode: str, url: str = "", repo: str = "", local_path: str = "", fallbacks: list[str] | None = None) -> dict[str, Any]:
        """保存来源配置;**不触发下载**(与 apply/update 分离,§7 拍板)。"""
        if mode not in VALID_SOURCE_MODES:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"未知来源模式: {mode}")
        configs = self._read_configs()
        entry: dict[str, Any] = {
            "mode": mode,
            "url": url.strip(),
            "repo": repo.strip(),
            "local": normalize_local_path(local_path, self._data_root),
        }
        if fallbacks is not None:
            entry["fallbacks"] = [str(f).strip() for f in fallbacks if str(f).strip()]
        configs[self.name] = entry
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
        # fallbacks 缺省 = 内置 GitHub 镜像链;显式配置(可空数组)则完全覆盖
        self.fallbacks = config.get("fallbacks") if isinstance(config.get("fallbacks"), list) else None
        if self.mode == "github" and self.repo:
            owner, _, repo = self.repo.partition("/")
            self.url = f"https://github.com/{owner}/{repo}/archive/refs/heads/main.zip"
        return self.source_info()

    def _resolve_fallbacks(self) -> list[str]:
        """展开回退候选(SJMCL fallbackUrls 语义):模板含 {url} 替换;以 / 结尾作前缀拼接。"""
        raw = self.fallbacks if self.fallbacks is not None else DEFAULT_FALLBACK_TEMPLATES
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

    def source_info(self) -> dict[str, Any]:
        return {"name": self.name, "mode": self.mode, "url": self.url, "repo": self.repo, "local": self.local_path}

    def migrate_legacy_local_path(self) -> bool:
        """老配置一次性迁移:安装目录内的绝对 local 改存相对路径(幂等)。"""
        configs = self._read_configs()
        entry = configs.get(self.name)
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

    def _local_payload(self) -> dict[str, Any]:
        """本地来源:.zip 走解包抽取;.json 直读(用户自定义数据库目录存裸 JSON)。"""
        path = resolve_local_path(self.local_path, self._data_root)
        if not path.exists():
            raise RimForgeError(ErrorCode.NOT_FOUND, f"本地文件不存在: {path}")
        if path.suffix.lower() == ".json":
            try:
                parsed = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise RimForgeError(ErrorCode.IO_ERROR, f"{self.name} 本地 JSON 无效: {exc}") from exc
            if isinstance(parsed, dict) and ("database" in parsed or self._looks_like_db(parsed)):
                return parsed
            raise RimForgeError(ErrorCode.IO_ERROR, f"{self.name}: 本地 JSON 不是 packageId 键的数据库文档")
        return self._extract(path.read_bytes())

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
        if self.mode == "local":
            payload = self._local_payload()
            self._install(payload)
            return self.status()
        # 多源下载回退(SJMCL fallbackUrls 语义):主源 + 镜像逐个尝试
        candidates = [self.url, *self._resolve_fallbacks()]
        last_error: Exception | None = None
        for url in candidates:
            try:
                with urllib.request.urlopen(url, timeout=timeout) as response:
                    data = response.read()
                payload = self._extract(data)
            except (OSError, ValueError, RimForgeError) as exc:
                last_error = exc
                continue
            self.url = url  # 成功的源记入 meta,便于排障
            self._install(payload)
            return self.status()
        raise RimForgeError(ErrorCode.IO_ERROR, f"{self.name} 全部来源失败({len(candidates)} 个): {last_error}")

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
        # 缺省本地来源:未配置过的库自动落到本地种子文件(存相对路径,随安装目录走);
        # 本地文件存在则每次启动同步进缓存(译名种子可能被外部脚本更新,启动即生效;
        # 本地 json 秒级,不拖启动)
        for name, relative in DEFAULT_LOCAL_SOURCES.items():
            db = self._dbs.get(name)
            if db is None:
                continue
            if not db._read_configs().get(name):
                db.configure("local", local_path=relative)
            if db.mode == "local" and db.local_path and resolve_local_path(db.local_path, data_root).exists():
                with suppress(RimForgeError):
                    db.update()
        # 旧版 db_sources.json 里固化的安装目录绝对路径,启动时一次性转相对
        for db in self._dbs.values():
            db.migrate_legacy_local_path()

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

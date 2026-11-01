"""Git-hosted mod sources: GitHub / GitLab / GitGud subscriptions and zip URLs.

Behaviour follows RimCrow's ``mgr_github``/``mgr_download`` family:
- subscribe to a repository (owner/name) or a direct zip URL;
- resolve the latest release asset (GitHub API / GitLab API; GitGud is GitLab);
- download + extract the archive into the local mods directory;
- persist deployment records so updates can be detected later.

Nothing here clones git history — releases/tags are fetched as zip archives,
matching RimCrow's zero-dependency approach.
"""

from __future__ import annotations

import builtins
import io
import json
import shutil
import threading
import time
import urllib.parse
import urllib.request
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .. import __version__
from ..core.errors import ErrorCode, RimForgeError

USER_AGENT = f"RimForge/{__version__} (mod manager)"


@dataclass(slots=True)
class DeployedSource:
    name: str
    kind: str  # github | gitlab | gitgud | url
    repo: str = ""  # owner/name, or the full url for kind=url
    resolved_tag: str = ""
    asset: str = ""
    deployed_at: float = 0.0
    deployed_paths: list[str] = field(default_factory=list)

    def to_public(self) -> dict[str, Any]:
        return asdict(self)


def _safe_dir_name(name: str) -> str:
    cleaned = "".join(ch if ch not in '<>:"/\\|?*' else "_" for ch in name).strip(" .")
    return cleaned[:60] or "mod-source"


class GitSourceService:
    """Subscribe, install and track git-hosted mod archives."""

    def __init__(self, records_path: Path, mods_dir: Path | None) -> None:
        self.records_path = records_path
        self.mods_dir = mods_dir
        self._lock = threading.Lock()

    # ---- records ----

    def _load(self) -> builtins.list[DeployedSource]:
        if not self.records_path.exists():
            return []
        try:
            raw = json.loads(self.records_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return [DeployedSource(**item) for item in raw.get("sources", []) if isinstance(item, dict)]

    def _save(self, sources: builtins.list[DeployedSource]) -> None:
        self.records_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"sources": [asdict(source) for source in sources]}
        tmp = self.records_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.records_path)

    def list(self) -> builtins.list[dict[str, Any]]:
        with self._lock:
            return [source.to_public() for source in self._load()]

    # ---- resolution ----

    @staticmethod
    def resolve_latest(kind: str, repo: str, *, timeout: float = 30.0) -> tuple[str, str, str]:
        """Return (tag, asset_name, asset_url) for the newest release."""
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        if kind == "github":
            url = f"https://api.github.com/repos/{repo}/releases/latest"
        elif kind in ("gitlab", "gitgud"):
            host = "gitlab.com" if kind == "gitlab" else "gitgud.io"
            project = urllib.parse.quote(repo, safe="")
            url = f"https://{host}/api/v4/projects/{project}/releases"
        else:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, f"unknown source kind: {kind}")
        request = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (OSError, ValueError) as exc:
            raise RimForgeError(ErrorCode.IO_ERROR, f"release lookup failed: {exc}") from exc

        release = payload[0] if kind in ("gitlab", "gitgud") and isinstance(payload, list) and payload else payload
        if not isinstance(release, dict):
            raise RimForgeError(ErrorCode.NOT_FOUND, f"{repo} 没有发布任何 release")
        tag = str(release.get("tag_name") or release.get("name") or "")
        asset_url = ""
        asset_name = ""
        for asset in release.get("assets") or []:
            candidate = asset.get("browser_download_url") or asset.get("direct_asset_url") or ""
            if candidate.lower().endswith(".zip"):
                asset_url = candidate
                asset_name = str(asset.get("name") or "")
                break
        if not asset_url:
            raise RimForgeError(ErrorCode.NOT_FOUND, f"{repo} 的最新 release 没有 zip 资产")
        return tag, asset_name, asset_url

    # ---- install ----

    def install(
        self,
        name: str,
        kind: str,
        repo: str,
        *,
        zip_url: str = "",
        mods_dir: Path | None = None,
        timeout: float = 120.0,
    ) -> dict[str, Any]:
        """Download the archive and deploy it into the local mods directory."""
        mods_dir = mods_dir or self.mods_dir
        if mods_dir is None or not mods_dir.exists():
            raise RimForgeError(ErrorCode.NOT_FOUND, "本地 Mods 目录未配置")
        clean_name = name.strip()
        if not clean_name:
            raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "source name is required")
        if kind == "url":
            tag, asset_name, asset_url = "direct", clean_name, zip_url.strip()
            if not asset_url:
                raise RimForgeError(ErrorCode.INVALID_ARGUMENT, "zip_url is required for kind=url")
        else:
            tag, asset_name, asset_url = self.resolve_latest(kind, repo, timeout=timeout)

        request = urllib.request.Request(asset_url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                data = response.read()
        except (OSError, ValueError) as exc:
            raise RimForgeError(ErrorCode.IO_ERROR, f"archive download failed: {exc}") from exc

        deployed = self._deploy(data, clean_name, mods_dir)
        record = DeployedSource(
            name=clean_name,
            kind=kind,
            repo=repo,
            resolved_tag=tag,
            asset=asset_name or asset_url.rsplit("/", 1)[-1],
            deployed_at=time.time(),
            deployed_paths=deployed[:200],
        )
        with self._lock:
            sources = [s for s in self._load() if s.name != record.name]
            sources.append(record)
            self._save(sources)
        return record.to_public()

    def _deploy(self, data: bytes, name: str, mods_dir: Path) -> builtins.list[str]:
        """Extract into the mods dir with layout detection and path guarding."""
        mods_root = mods_dir
        mods_root_resolved = mods_root.resolve()
        deployed: list[str] = []
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = [n for n in archive.namelist() if not n.endswith("/")]
            if not names:
                return deployed
            # 归一层：GitHub 源码 zip 总有一个仓库根目录；全部成员共享时剥掉它
            first_root = names[0].split("/", 1)[0] + "/"
            stripped = (
                [n[len(first_root):] for n in names]
                if all(n.startswith(first_root) for n in names)
                else list(names)
            )
            # 归档根层直接是 About/About.xml → 整个归档是一个 mod，部署到 mods/<name>/
            # 否则视为 mod 文件夹集合（含多个 <Mod>/About/About.xml），按原结构展开
            single_mod = "About/About.xml" in stripped
            deploy_root = mods_root / _safe_dir_name(name) if single_mod else mods_root
            for member, rel in zip(names, stripped, strict=False):
                if not rel:
                    continue
                target = deploy_root / rel
                resolved = target.resolve()
                if not resolved.is_relative_to(mods_root_resolved):
                    raise RimForgeError(ErrorCode.FORBIDDEN, f"越界路径已拒绝: {member}")
                resolved.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(member) as source_file, resolved.open("wb") as target_file:
                    shutil.copyfileobj(source_file, target_file)
                deployed.append(str(resolved))
        return deployed

    def remove(self, name: str, *, delete_files: bool = False) -> bool:
        with self._lock:
            sources = self._load()
            kept = [source for source in sources if source.name != name]
            if len(kept) == len(sources):
                return False
            self._save(kept)
        if delete_files:
            for source in sources:
                if source.name != name:
                    continue
                for path_text in source.deployed_paths:
                    target = Path(path_text)
                    try:
                        if target.is_file():
                            target.unlink()
                        elif target.is_dir():
                            shutil.rmtree(target, ignore_errors=True)
                    except OSError:
                        continue
        return True

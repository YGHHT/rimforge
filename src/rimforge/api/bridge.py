"""JS API exposed to the frontend as ``window.pywebview.api.*``.

Every method is thin: it delegates to the tool layer / services and returns
plain JSON-serializable dicts. When a real RimWorld installation is detected
the bridge serves live data (real ModsConfig.xml, scanned mods, Player.log);
otherwise it serves an empty state and every diagnostic runs on real rules
against that data.

Debug mode (``debug`` setting or ``RIMFORGE_DEBUG=1``) never changes that
data: it only overlays debug content on top — logs dropped into
``data/debug/``, the builtin sample when no logs exist, and verbose logging.
See docs/debug-mode.md for the rules.

The live registry for MCP shares the same state: context objects hold the
same ``mods`` dict / ``active_ids`` list the bridge mutates, so MCP tools and
the UI always see one source of truth.
"""

from __future__ import annotations

import base64
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
import zipfile
from pathlib import Path
from typing import Any

from .. import __version__
from ..core.diagnosis import diagnose_load_order
from ..core.errors import ErrorCode, RimForgeError
from ..core.models import EffectiveRules, Mod, ModRule, ModSource, RuleSource, RuleType
from ..core.plan import ChangePlan, PlanStatus, PlanStore, diff_orders
from ..core.rules import merge_rules, parse_community_rules, rules_from_mod
from ..core.rules_conflicts import detect_rule_conflicts
from ..core.sorter import build_issues_payload, sort_mods
from ..mcp.auth import SCOPES_READ, SCOPES_READ_WRITE, KeyStore
from ..services import instance_ops
from ..services.alias_drafts import AliasDraftStore
from ..services.audit import AuditStore
from ..services.collections import CollectionMod, CollectionStore
from ..services.db_builder import (
    build_from_installed,
    compare_databases,
    load_database_file,
    merge_databases,
)
from ..services.error_history import ErrorHistoryStore
from ..services.external_dbs import ExternalDbManager
from ..services.file_search import search_mod_content
from ..services.game_paths import GamePaths
from ..services.game_paths import detect as detect_game_paths
from ..services.git_source import GitSourceService
from ..services.groups import GroupStore
from ..services.language_packs import LanguagePackService, tighten_language_packs
from ..services.load_order import LoadOrderStore, read_mods_config, version_token, write_mods_config
from ..services.load_order_formats import export_load_order as export_order_text
from ..services.load_order_formats import import_load_order as import_order_text
from ..services.log_tail import LogTail
from ..services.logs import (
    DEFAULT_ENRICHERS,
    AssemblyNameEnricher,
    build_assembly_index,
    parse_log_text,
    summarize_errors,
)
from ..services.mods_scan import scan_mods
from ..services.multiplayer_compat import MultiplayerCompatService
from ..services.profiles import InstanceStore
from ..services.rentry import share_text
from ..services.residue import scan_residue
from ..services.rules_db import RulesDbService
from ..services.share_code import decode as decode_share_code
from ..services.share_code import encode as encode_share_code
from ..services.snapshots import SnapshotService
from ..services.steam_web import compare_updates, query_published_files
from ..services.steamcmd import SteamCmdService
from ..services.texture_pipeline import TexturePipeline, sanitize_options
from ..services.user_data import UserDataStore
from ..services.user_rules import UserRulesStore
from ..tools.read import ReadContext, register_read_tools
from ..tools.write import WriteContext, register_write_tools

LOG_READ_CAP = 2_000_000
SEARCH_TIME_BUDGET = 8.0
SEARCH_FILE_CAP = 30_000
SEARCH_FILE_SIZE = 512_000


def _app_root() -> Path:
    """Writable base for data/: next to the exe when frozen, cwd in dev."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path.cwd()


def _to_int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _parse_workshop_acf(workshop_dir: Path) -> dict[str, dict[str, str]]:
    """Parse ``appworkshop_294100.acf`` into {workshop_id: fields}.

    Layout: steamapps/workshop/content/294100 -> acf sits two levels up.
    """
    acf = workshop_dir.parent.parent / "appworkshop_294100.acf"
    try:
        text = acf.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return {}
    result: dict[str, dict[str, str]] = {}
    for match in re.finditer(r'"(\d+)"\s*\{([^{}]*)\}', text):
        workshop_id, body = match.group(1), match.group(2)
        fields = dict(re.findall(r'"([^"]+)"\s*"([^"]*)"', body))
        if fields:
            # Same id appears in WorkshopItemsInstalled (has size) and
            # WorkshopItemDetails (has latest_*); merge instead of overwrite.
            result.setdefault(workshop_id, {}).update(fields)
    return result


def _read_log(path: Path, cap: int = LOG_READ_CAP) -> str:
    try:
        with path.open("rb") as handle:
            handle.seek(max(0, path.stat().st_size - cap))
            return handle.read().decode("utf-8", errors="ignore")
    except OSError:
        return ""


def _debug_forced() -> bool:
    """RIMFORGE_DEBUG=1 forces debug mode on at startup (developer convenience)."""
    return os.environ.get("RIMFORGE_DEBUG", "").strip().lower() in ("1", "true", "yes")


def _empty_dataset() -> tuple[dict[str, dict[str, Any]], list[str]]:
    """Empty dataset when no real game install is detected."""
    return {}, []


EMPTY_MODS_CONFIG_XML = (
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<ModsConfigData><version>1.6</version><activeMods></activeMods></ModsConfigData>'
)


class Bridge:
    """The object handed to pywebview as ``js_api``."""

    def __init__(self, data_root: Path | None = None) -> None:
        self.root = data_root or _app_root()
        self.settings_path = self.root / "data" / "settings.json"
        self.paths: GamePaths | None = detect_game_paths(self.get_setting("paths") or None)
        self.broken_mods: list[str] = []
        self.keystore = KeyStore(self.root / "data" / "mcp_keys.json")
        self.user_rules = UserRulesStore(self.root / "data" / "user_rules.json")
        self.instances = InstanceStore(self.root / "data" / "profiles.json")
        self.groups = GroupStore(self.root / "data" / "groups.json")
        self.collections = CollectionStore(self.root / "data" / "collections.json")
        self.audit = AuditStore(self.root / "data" / "mcp_audit.json")
        self.rules_db = RulesDbService(self.root / "data")
        self.user_data = UserDataStore(self.root / "data" / "user_data.json")
        self.error_history = ErrorHistoryStore(self.root / "data" / "logs" / "error_history.jsonl")
        self.external_dbs = ExternalDbManager(self.root / "data")
        self.git_sources = GitSourceService(self.root / "data" / "mod_sources.json", self.paths.mods_dir if self.paths else None)
        self.steamcmd = SteamCmdService(self.root / "data")
        self.texture = TexturePipeline(self.root / "data")
        self.multiplayer = MultiplayerCompatService(self.root / "data")
        self.language_packs = LanguagePackService(self.root / "data")
        self.alias_drafts = AliasDraftStore()
        self._log_tails: dict[str, LogTail] = {}
        self.log_paths: dict[str, Path] = {}
        self._debug_log_names: set[str] = set()
        self.mcp_server: Any = None
        self.mcp_thread: Any = None
        self.mcp_port = 18971
        self._preview_cache: dict[str, dict[str, Any]] = {}
        self.lock = threading.RLock()
        self.scan_state = "ready"  # pending | scanning | ready
        self._write_generation = 0

        if self.paths is not None and self.paths.usable:
            self.mode = "real"
            self.mods_config = self.paths.config_path
            if not self.mods_config.exists():
                # 游戏已安装但从未启动：在标准位置初始化配置，游戏首次启动直接读取
                self.mods_config.parent.mkdir(parents=True, exist_ok=True)
                write_mods_config(self.mods_config, [], version="")
            self.snapshots = SnapshotService(self.root / "data" / "backups")
            self.order_store = LoadOrderStore(self.mods_config)
            self.mods: dict[str, dict[str, Any]] = {}
            self.active_ids: list[str] = []
            # 快速预读：先按 ModsConfig 条目占位，窗口立即可开；模组扫描在后台线程。
            try:
                parsed = read_mods_config(self.mods_config)
                self.active_ids.extend(parsed.active_ids)
            except Exception:
                pass
            self.log_files: dict[str, str] = {}
            for name in ("Player.log", "Player-prev.log"):
                text = _read_log(self.paths.log_dir / name)
                if text:
                    self.log_files[name] = text
            if not self.log_files:
                self.log_files = {}
            self.scan_state = "scanning"
        else:
            self.mode = "debug"
            self.paths = None
            # 调试模式：所有内容运行在调试状态（外部 data/debug/ 日志 + 详细日志）；
            # 关闭调试时保持干净的调试环境空状态。诊断始终按真实规则运行。
            debug_on = _debug_forced() or bool(self.get_setting("debug"))
            if debug_on:
                from ..core.log_setup import setup_logging as _setup_logging

                _setup_logging(self.root / "data", debug=True)
            self.mods_config = self.root / "data" / "ModsConfig.xml"
            self.mods_config.parent.mkdir(parents=True, exist_ok=True)
            if not self.mods_config.exists():
                self.mods_config.write_text(EMPTY_MODS_CONFIG_XML, encoding="utf-8")
            self.order_store = LoadOrderStore(self.mods_config)
            self.snapshots = SnapshotService(self.root / "data" / "backups")
            self.mods, initial = _empty_dataset()
            self.active_ids = list(initial)
            if debug_on:
                self.log_files, self.log_paths = self._debug_log_entries()
                self._debug_log_names = set(self.log_files)
            else:
                self.log_files = {}
                self.log_paths = {}

        # Live state shared with the MCP tool layer: contexts must hold these
        # exact objects, so mutations stay visible to both UI and MCP.
        self.domain_mods: dict[str, Mod] = {
            pid: _to_domain_mod(raw) for pid, raw in self.mods.items()
        }
        self.plans = PlanStore()
        # 始终确保调试环境存在（data/ModsConfig.xml），可随时切换回空状态测试
        debug_config = self.root / "data" / "ModsConfig.xml"
        debug_config.parent.mkdir(parents=True, exist_ok=True)
        if not debug_config.exists():
            debug_config.write_text(EMPTY_MODS_CONFIG_XML, encoding="utf-8")
        if _debug_forced() and self.get_setting("debug") is None:
            self.save_settings({"debug": True})
        self.instances.ensure_default("调试环境", debug_config)
        default_instance = self.instances.ensure_default(
            "默认环境" if self.mode == "real" else "调试环境", self.mods_config
        )
        self.active_instance_id = str(self.get_setting("active_instance", default_instance.id))
        if self.get_setting("debug"):
            # 调试模式持久化：重启后仍在正常运行之上叠加所有调试内容
            from ..core.log_setup import set_debug as _set_debug

            _set_debug(True)
            self._attach_debug_logs()
        if self.mode == "real":
            if self.get_setting("auto_scan", True):
                threading.Thread(target=self._background_scan, name="rimforge-scan", daemon=True).start()
            else:
                # 用户关闭启动扫描：保持空库就绪，等排序页手动 rescan
                self.scan_state = "ready"

    def _background_scan(self) -> None:
        """Initial scan off the UI thread; never clobbers an order saved meanwhile."""
        generation = self._write_generation
        try:
            self._scan_mods_only()
            if self._write_generation == generation:
                self._load_active_from_config()
                self._clear_previous_temp()
        except Exception:
            pass
        finally:
            self.scan_state = "ready"

    def _clear_previous_temp(self) -> None:
        """RimCrow semantics: mods marked temporary last session are dropped now."""
        if self.mode != "real":
            return
        stored = [str(pid) for pid in (self.get_setting("temp_ids") or [])]
        if not stored:
            return
        with self.lock:
            removed = [pid for pid in stored if pid in self.active_ids]
            if removed:
                self.active_ids[:] = [pid for pid in self.active_ids if pid not in removed]
                with contextlib.suppress(Exception):
                    self.snapshots.create(self.mods_config, reason="clear_temp", source="startup")
                try:
                    write_mods_config(self.mods_config, self.active_ids)
                except OSError:
                    return
                self._write_generation += 1
        self.save_settings({"temp_ids": []})

    # ---- settings ----

    def get_settings(self) -> dict[str, Any]:
        try:
            payload: dict[str, Any] = json.loads(self.settings_path.read_text(encoding="utf-8"))
            return payload
        except (OSError, ValueError):
            return {}

    def get_setting(self, key: str, default: Any = None) -> Any:
        return self.get_settings().get(key, default)

    def save_settings(self, payload: dict[str, Any]) -> dict[str, Any]:
        data = self.get_settings()
        for key, value in (payload or {}).items():
            if key == "active_instance":
                self.active_instance_id = str(value)
            data[key] = value
        self.settings_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.settings_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.settings_path)
        if "debug" in (payload or {}):
            from ..core.log_setup import set_debug

            set_debug(bool(payload["debug"]))
        return {"ok": True, "settings": data}

    # ---- debug mode（调试模式） ----
    #
    # 规则（docs/debug-mode.md）：调试模式 = 正常运行 + 所有调试内容。
    # 真实游戏接入、模组、排序、MCP 一切照常；唯一区别是额外叠加调试内容
    # （外部日志、内置样本、详细日志）。开关实时生效，无需重启。

    def _debug_dir(self) -> Path:
        return self.root / "data" / "debug"

    def _debug_log_entries(self) -> tuple[dict[str, str], dict[str, Path]]:
        """外部调试日志：data/debug/ 下的 .log/.txt，按文件名显示。

        不注入任何内置/演示日志：没有外部文件就是没有日志，诊断页显示空状态。
        """
        folder = self._debug_dir()
        files: dict[str, str] = {}
        paths: dict[str, Path] = {}
        if folder.is_dir():
            for item in sorted(folder.iterdir()):
                if item.is_file() and item.suffix.lower() in (".log", ".txt"):
                    text = _read_log(item)
                    if text:
                        files[item.name] = text
                        paths[item.name] = item
        return files, paths

    def _attach_debug_logs(self) -> None:
        """并入外部调试日志（仅 data/debug/ 文件夹里的真实文件）。"""
        files, paths = self._debug_log_entries()
        with self.lock:
            self._debug_log_names = set(files)
            self.log_files.update(files)
            self.log_paths.update(paths)

    def _detach_debug_logs(self) -> None:
        """移除调试日志，只留真实日志。"""
        with self.lock:
            for name in self._debug_log_names:
                self.log_files.pop(name, None)
                self.log_paths.pop(name, None)
            self._debug_log_names = set()

    def set_debug_mode(self, enabled: bool) -> dict[str, Any]:
        """切换调试模式：正常运行之上叠加所有调试内容（实时生效，无需重启）。

        开启不脱离真实游戏、不切换环境、不清空模组；关闭后仅移除调试内容。
        """
        enabled = bool(enabled)
        self.save_settings({"debug": enabled})
        if enabled:
            self._attach_debug_logs()
        else:
            self._detach_debug_logs()
        return {"ok": True, "mode": self.mode, "debug": enabled}

    def open_debug_folder(self) -> dict[str, Any]:
        """打开调试文件夹：外部日志放这里，调试模式下诊断页直接可查。"""
        folder = self._debug_dir()
        folder.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(folder))
        except OSError as exc:
            return {"ok": False, "error": {"code": "IO_ERROR", "message": str(exc)}}
        return {"ok": True, "path": str(folder)}

    # ---- user rules ----

    def _user_rule_lists(self) -> dict[str, list[ModRule]]:

        out: dict[str, list[ModRule]] = {}
        for owner, bucket in self.user_rules.all().items():
            rules = [
                ModRule(target_id=target, rule_type=RuleType(kind), source=RuleSource.USER)
                for kind in ("loadAfter", "loadBefore", "incompatibleWith")
                for target in bucket.get(kind, [])
            ]
            if rules:
                out[owner] = rules
        return out

    def _merged_rules(self, mods: dict[str, Mod] | None = None) -> dict[str, EffectiveRules]:
        mods = mods if mods is not None else self.domain_mods
        user = self._user_rule_lists()
        rules: dict[str, EffectiveRules] = {}
        for pid, mod in mods.items():
            lists = [rules_from_mod(mod)]
            if pid in user:
                lists.append(user[pid])
            rules[pid] = merge_rules(pid, lists)
        return rules

    def get_user_rules(self) -> dict[str, Any]:
        meta_all = self.user_rules.get_meta_all()
        items = []
        for owner, bucket in self.user_rules.all().items():
            for kind, targets in bucket.items():
                for target in targets:
                    meta = meta_all.get(f"{owner}|{kind}|{target}", {})
                    items.append(
                        {
                            "owner": owner,
                            "type": kind,
                            "target": target,
                            "origin": meta.get("origin", "manual"),
                            "reason": meta.get("reason", ""),
                            "comment": meta.get("comment", ""),
                        }
                    )
        return {"items": items, "count": len(items)}

    def add_user_rule(self, owner: str, rule_type: str, target: str, comment: str = "") -> dict[str, Any]:
        self.user_rules.add(owner, rule_type, target)
        meta: dict[str, str] = {"origin": "manual"}
        if comment.strip():
            meta["comment"] = comment.strip()
        self.user_rules.set_meta(owner, rule_type, target, meta)
        return {"ok": True}

    def set_user_rule_meta(self, owner: str, rule_type: str, target: str, comment: str) -> dict[str, Any]:
        """编辑器一期:更新用户规则的 comment(不动 origin,保留 ai_draft 标记)。"""
        existing = self.user_rules.get_meta(owner, rule_type, target)
        meta = {"origin": existing.get("origin", "manual")}
        if existing.get("reason"):
            meta["reason"] = existing["reason"]
        if comment.strip():
            meta["comment"] = comment.strip()
        self.user_rules.set_meta(owner, rule_type, target, meta)
        return {"ok": True}

    def remove_user_rule(self, owner: str, rule_type: str, target: str) -> dict[str, Any]:
        return {"ok": self.user_rules.remove(owner, rule_type, target)}

    # ---- state helpers ----

    def _set_active(self, ids: list[str]) -> None:
        self.active_ids[:] = ids

    def _refresh_domain_mods(self) -> None:
        self.domain_mods.clear()
        for pid, raw in self.mods.items():
            self.domain_mods[pid] = _to_domain_mod(raw)

    def _resolve_entry(self, entry: str) -> str | None:
        """Map a ModsConfig entry (packageId or path) to a scanned package id."""
        lowered = entry.lower()
        with self.lock:
            if lowered in self.mods:
                return lowered
            if "/" in entry or "\\" in entry:
                for pid, raw in self.mods.items():
                    raw_path = str(raw.get("path") or "")
                    if raw_path and raw_path.lower().rstrip("\\/").endswith(entry.lower().rstrip("\\/")):
                        return pid
        return None

    def build_live_registry(self) -> Any:
        """Tool registry bound to this bridge's live state (UI == MCP)."""
        from ..tools.builtin import build_registry
        from ..tools.registry import ToolRegistry

        registry: ToolRegistry = build_registry()
        read_context = ReadContext(
            mods=self.domain_mods,
            active_ids=self.active_ids,
            log_files=self.log_files,
            snapshots=self.snapshots,
            user_rules=self._user_rule_lists(),
            rules_db=self.rules_db,
            user_data=self.user_data,
            groups=self.groups,
            texture=self.texture,
            language_packs=self.language_packs,
        )
        register_read_tools(registry, read_context)
        write_context = WriteContext(
            mods=self.domain_mods,
            store=self.order_store,
            snapshots=self.snapshots,
            plan_store=self.plans,
            user_rules=self._user_rule_lists(),
            rules_store=self.user_rules,
            tier_zero_extra=self._tier_zero_extra,
            alias_drafts=self.alias_drafts,
        )
        register_write_tools(registry, write_context)
        return registry

    # ---- meta ----

    def get_meta(self) -> dict[str, Any]:
        """Frontend bootstraps from this once."""
        return {
            "version": __version__,
            "mode": self.mode,
            "scan_state": self.scan_state,
            "mcp": self.mcp_status(),
            "paths": self.path_info(),
            "temp_ids": [str(pid) for pid in (self.get_setting("temp_ids") or [])],
        }

    def path_info(self) -> dict[str, Any]:
        if self.paths is None:
            return {"found": False, "config_exists": False}
        return {
            "found": True,
            "config_exists": self.paths.config_path.exists(),
            "config": str(self.paths.config_path),
            "game_dir": str(self.paths.game_dir) if self.paths.game_dir else "",
            "mods_dir": str(self.paths.mods_dir) if self.paths.mods_dir else "",
            "workshop_dir": str(self.paths.workshop_dir) if self.paths.workshop_dir else "",
            "game_exe": str(self.paths.game_exe() or ""),
            "mods_scanned": len(self.mods),
            "broken": len(self.broken_mods),
        }

    def apply_paths(self, overrides: dict[str, Any]) -> dict[str, Any]:
        """Persist manual path overrides and switch to them immediately."""
        clean = {
            key: str(value).strip()
            for key, value in (overrides or {}).items()
            if key in ("config_path", "game_dir", "mods_dir", "workshop_dir")
            and isinstance(value, str)
            and str(value).strip()
        }
        self.save_settings({"paths": clean})
        paths = detect_game_paths(clean or None)
        if paths is None or not paths.usable:
            return {
                "ok": False,
                "error": {
                    "code": "NOT_FOUND",
                    "message": "未找到游戏：请填写游戏目录（含 RimWorldWin64.exe）或 ModsConfig.xml 路径",
                },
                "paths": self.path_info(),
            }
        self.paths = paths
        self.mode = "real"
        self.mods_config = paths.config_path
        if not self.mods_config.exists():
            self.mods_config.parent.mkdir(parents=True, exist_ok=True)
            write_mods_config(self.mods_config, [], version="")
        self.order_store = LoadOrderStore(self.mods_config)
        # 诊断页只吃真实日志：游戏还没跑过就没有 Player.log，保持空即可
        self.log_files = {}
        for name in ("Player.log", "Player-prev.log"):
            text = _read_log(paths.log_dir / name)
            if text:
                self.log_files[name] = text
        # 调试模式开启时，重新并入调试日志
        if self.get_setting("debug"):
            self._attach_debug_logs()
        self.rescan()
        instance = self.instances.ensure_default("默认环境", self.mods_config)
        known_ids = {item.id for item in self.instances.list()}
        if self.active_instance_id not in known_ids:
            self.active_instance_id = instance.id
            self.save_settings({"active_instance": instance.id})
        return {"ok": True, "paths": self.path_info()}

    # ---- scanning / game launch ----

    def rescan(self) -> dict[str, Any]:
        """Rescan mod directories and reload ModsConfig.xml.

        Entries that resolve to no scanned mod (broken About.xml, missing dir)
        are KEPT verbatim at the end of the list so a save can never silently
        drop mods from ModsConfig.xml.
        """
        if self.paths is None:
            with self.lock:
                empty, initial = _empty_dataset()
                # 原地清空：MCP context 持有同一 dict/list 引用，不能重新绑定
                self.mods.clear()
                self.mods.update(empty)
                self.broken_mods = []
                self._refresh_domain_mods()
                self._set_active(list(initial))
            return {
                "ok": True,
                "mods": len(self.mods),
                "broken": 0,
                "active": len(self.active_ids),
            }
        broken_count = self._scan_mods_only()
        self._load_active_from_config()
        return {
            "ok": True,
            "mods": len(self.mods),
            "broken": broken_count,
            "active": len(self.active_ids),
        }

    def _scan_mods_only(self) -> int:
        """Scan mod directories into the shared dicts (thread-safe, in place)."""
        if self.paths is None:
            return 0
        mods, broken = scan_mods(
            self.paths.game_dir / "Data" if self.paths.game_dir else None,
            self.paths.mods_dir,
            self.paths.workshop_dir,
        )
        with self.lock:
            self.mods.clear()
            self.mods.update(mods)
            self.broken_mods = broken
            self.domain_mods.clear()
            for pid, raw in self.mods.items():
                self.domain_mods[pid] = _to_domain_mod(raw)
            self._preview_cache = {}
        return len(broken)

    def _load_active_from_config(self) -> None:
        resolved: list[str] = []
        try:
            parsed = read_mods_config(self.mods_config)
        except Exception:
            return
        for entry in parsed.active_ids:
            pid = self._resolve_entry(entry)
            resolved.append(pid if pid else entry)
        with self.lock:
            self._set_active(resolved)

    def _game_process_running(self) -> bool:
        """Windows tasklist 检测 RimWorld 进程(非 Windows / 未配置路径恒 False)。"""
        if os.name != "nt" or self.paths is None:
            return False
        exe = self.paths.game_exe()
        if exe is None:
            return False
        name = Path(exe).name
        try:
            output = subprocess.run(
                ["tasklist", "/FI", f"IMAGENAME eq {name}", "/NH"],
                capture_output=True,
                text=True,
                timeout=5,
            ).stdout
        except (OSError, subprocess.TimeoutExpired, ValueError):
            return False
        return name.lower() in (output or "").lower()

    def system_status(self) -> dict[str, Any]:
        """Footer 轮询:游戏进程 / 后台活动 / 扫描状态,替代静态占位文案。"""
        task = self.texture.task_status()
        texture_running = bool(task and task.get("running"))
        if self.scan_state == "scanning":
            activity = "scanning"
        elif texture_running:
            activity = "texture"
        else:
            activity = "idle"
        return {
            "ok": True,
            "game_running": self._game_process_running(),
            "activity": activity,
            "scan_state": self.scan_state,
        }

    # ---- 多人联机兼容检测(RimCrow 语义,默认关闭) ----

    def multiplayer_status(self) -> dict[str, Any]:
        return {
            "ok": True,
            "feature_enabled": bool(self.get_setting("multiplayer_compat_enabled")),
            **self.multiplayer.status(),
        }

    def multiplayer_update(self) -> dict[str, Any]:
        try:
            return {"ok": True, **self.multiplayer.update()}
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}

    def multiplayer_mods(self) -> dict[str, Any]:
        with self.lock:
            snapshot = [
                {
                    "package_id": pid,
                    "name": raw.get("name", pid),
                    "source": raw.get("source", ""),
                    "path": raw.get("path") or "",
                }
                for pid, raw in self.mods.items()
            ]
            active_ids = list(self.active_ids)
        return self.multiplayer.enrich(
            snapshot, active_ids, feature_enabled=bool(self.get_setting("multiplayer_compat_enabled"))
        )

    def multiplayer_set_enabled(self, enabled: bool) -> dict[str, Any]:
        self.save_settings({"multiplayer_compat_enabled": bool(enabled)})
        return self.multiplayer_status()

    # ---- AI 别名草稿 (RimCrow mod_alias_generation 语义,MCP 提交 → UI 审阅应用) ----

    def alias_draft_list(self) -> dict[str, Any]:
        return {
            "items": [self.alias_drafts.dump(draft) for draft in self.alias_drafts.pending()],
            "history_count": len(self.alias_drafts.history()),
        }

    def alias_draft_apply(self, draft_id: str, items: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """应用别名草稿到 user_data;items 为 None 时用草稿原条目(UI 审阅可先编辑)。

        RimCrow 语义:空 alias/note 不写回(避免清空用户已有别名),两者都空的
        条目与未知模组跳过并报告。
        """
        draft = self.alias_drafts.get_pending(draft_id)
        source_items = items if items is not None else [item.model_dump() for item in draft.items]
        applied = 0
        skipped: list[str] = []
        for item in source_items:
            if not isinstance(item, dict):
                continue
            pid = str(item.get("package_id") or "").strip().lower()
            alias = str(item.get("alias") or "").strip()
            note = str(item.get("note") or "").strip()
            if pid not in self.domain_mods or (not alias and not note):
                if pid:
                    skipped.append(pid)
                continue
            fields: dict[str, Any] = {}
            if alias:
                fields["alias"] = alias
            if note:
                fields["note"] = note
            self.user_data.update(pid, fields)
            applied += 1
        consumed = self.alias_drafts.consume(draft_id)
        self.alias_drafts.mark_applied(consumed)
        self._audit_ui(f"alias_draft_apply:{draft_id}")
        return {"ok": True, "applied": applied, "skipped": skipped}

    def alias_draft_discard(self, draft_id: str) -> dict[str, Any]:
        consumed = self.alias_drafts.consume(draft_id)
        self.alias_drafts.mark_rejected(consumed)
        self._audit_ui(f"alias_draft_discard:{draft_id}")
        return {"ok": True, "rejected": draft_id}

    # ---- 翻译语言包 (RimCrow language_pack_ownership 语义) ----

    def language_packs_list(self) -> dict[str, Any]:
        raw = self._language_pack_raw_mods()
        packs = self.language_packs.scan(raw)
        items: list[dict[str, Any]] = []
        for pack in packs.values():
            owners = []
            for owner in pack.get("owners", []):
                owner_pid = str(owner.get("package_id") or "")
                owner_mod = self.domain_mods.get(owner_pid)
                owners.append({**owner, "name": owner_mod.name if owner_mod is not None else ""})
            items.append({**pack, "owners": owners})
        return {"items": items, "count": len(items)}

    def language_pack_override_set(self, package_id: str, owners: list[str], replace: bool = True) -> dict[str, Any]:
        self.language_packs.set_override(package_id, owners or [], replace=bool(replace))
        return {"ok": True}

    def language_pack_override_clear(self, package_id: str) -> dict[str, Any]:
        return {"ok": self.language_packs.clear_override(package_id)}

    # ---- Steam Workshop DB 构建器(RimSort database_builder 语义,归补全页) ----

    def db_builder_compare(self, path_a: str, path_b: str) -> dict[str, Any]:
        payload_a = load_database_file(path_a)
        payload_b = load_database_file(path_b)
        return {"ok": True, "report": compare_databases(payload_a, payload_b)}

    def db_builder_merge(self, path_a: str, path_b: str) -> dict[str, Any]:
        merged = merge_databases(load_database_file(path_a), load_database_file(path_b))
        exports = self.root / "data" / "exports"
        exports.mkdir(parents=True, exist_ok=True)
        output = exports / f"workshop-db-merged-{time.strftime('%Y%m%d-%H%M%S')}.json"
        output.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
        entries = merged.get("database", merged)
        return {
            "ok": True,
            "output_path": str(output),
            "entries": len(entries) if isinstance(entries, dict) else 0,
        }

    def db_builder_build(self) -> dict[str, Any]:
        with self.lock:
            snapshot = [dict(raw) for raw in self.mods.values()]
        database = build_from_installed(snapshot)
        entry_count = len(database.get("database", {}))
        if not entry_count:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "没有已安装的工坊模组可构建"}}
        exports = self.root / "data" / "exports"
        exports.mkdir(parents=True, exist_ok=True)
        output = exports / f"workshop-db-built-{time.strftime('%Y%m%d-%H%M%S')}.json"
        output.write_text(json.dumps(database, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"ok": True, "output_path": str(output), "entries": entry_count}

    def launch_game(self) -> dict[str, Any]:
        if self.paths is None:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "未检测到游戏"}}
        exe = self.paths.game_exe()
        if exe is None:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "未找到 RimWorldWin64.exe"}}
        # 启动前自动补齐贴图输出(可选开关;同步执行完再启动,避免游戏读文件时 todds 同时写)
        texture_run = self._texture_auto_before_launch()
        subprocess.Popen([str(exe)], cwd=str(self.paths.game_dir))
        result: dict[str, Any] = {"ok": True, "exe": str(exe)}
        if texture_run is not None:
            result["texture_run"] = {
                "status": texture_run.get("status"),
                "message": texture_run.get("message"),
            }
        return result

    # ---- sorting page ----

    def get_workspace(self) -> dict[str, Any]:
        from ..core.tokens import to_token

        items: list[dict[str, Any]] = []
        with self.lock:
            for index, pid in enumerate(self.active_ids):
                mod = self.mods.get(pid) or {}
                items.append(
                    {
                        "packageId": pid,
                        "name": mod.get("name", pid),
                        "author": mod.get("author", ""),
                        "version": mod.get("version", ""),
                        "source": mod.get("source", "local"),
                        "path": mod.get("path", ""),
                        "dependencies": mod.get("dependencies", []),
                        "loadAfter": mod.get("load_after", []),
                        "loadBefore": mod.get("load_before", []),
                        "incompatibleWith": mod.get("incompatible_with", []),
                        "position": index + 1,
                        "token": to_token(pid, mod.get("source", "local")),
                        "errorCount": 0,
                        "warningCount": 0,
                    }
                )
        return {"items": items, "count": len(items)}

    def get_inactive_mods(self) -> dict[str, Any]:
        """Installed mods that are not in the active list."""
        with self.lock:
            active = set(self.active_ids)
            items = [
                {
                    "packageId": pid,
                    "name": raw.get("name", pid),
                    "author": raw.get("author", ""),
                    "version": raw.get("version", ""),
                    "source": raw.get("source", "local"),
                    "path": raw.get("path", ""),
                    "dependencies": raw.get("dependencies", []),
                    "loadAfter": raw.get("load_after", []),
                    "loadBefore": raw.get("load_before", []),
                    "incompatibleWith": raw.get("incompatible_with", []),
                }
                for pid, raw in sorted(self.mods.items())
                if pid not in active
            ]
        return {"items": items, "count": len(items)}

    # ---- inventory: workshop ----

    def get_workshop_items(self) -> dict[str, Any]:
        """Installed workshop mods enriched with appworkshop_294100.acf data."""
        if self.paths is None or self.paths.workshop_dir is None:
            return {"items": [], "total": 0, "has_acf": False}
        acf = _parse_workshop_acf(self.paths.workshop_dir)
        items: list[dict[str, Any]] = []
        with self.lock:
            for pid, raw in self.mods.items():
                if raw.get("source") != "workshop":
                    continue
                path = str(raw.get("path") or "")
                workshop_id = Path(path).name if path else ""
                meta = acf.get(workshop_id, {})
                items.append(
                    {
                        "packageId": pid,
                        "name": raw.get("name", pid),
                        "author": raw.get("author", ""),
                        "version": raw.get("version", ""),
                        "workshopId": workshop_id,
                        "size": _to_int(meta.get("size")),
                        "updatedAt": _to_int(meta.get("timeupdated")),
                        "dependencies": raw.get("dependencies", []),
                        "loadAfter": raw.get("load_after", []),
                        "url": (
                            f"https://steamcommunity.com/sharedfiles/filedetails/?id={workshop_id}"
                            if workshop_id
                            else ""
                        ),
                        "path": path,
                    }
                )
        items.sort(key=lambda item: str(item["name"]).lower())
        return {"items": items, "total": len(items), "has_acf": bool(acf)}

    def open_external(self, url: str) -> dict[str, Any]:
        text = str(url or "").strip()
        if not re.match(r"^https?://", text, re.IGNORECASE):
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": "只允许打开 http/https 链接"}}
        webbrowser.open(text)
        return {"ok": True, "url": text}

    # ---- collections (本地合集) ----

    def list_collections(self) -> dict[str, Any]:
        return {"items": [collection.to_public() for collection in self.collections.list()]}

    def create_collection(self, name: str, description: str = "") -> dict[str, Any]:
        mods: list[CollectionMod] = []
        with self.lock:
            for pid in self.active_ids:
                raw = self.mods.get(pid) or {}
                path = str(raw.get("path") or "")
                mods.append(
                    CollectionMod(
                        package_id=pid,
                        name=str(raw.get("name") or pid),
                        source=str(raw.get("source") or ""),
                        workshop_id=(
                            Path(path).name if raw.get("source") == "workshop" and path else ""
                        ),
                        version=str(raw.get("version") or ""),
                    )
                )
        try:
            collection = self.collections.create(name, description, mods)
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}
        return {"ok": True, "collection": collection.to_public()}

    def delete_collection(self, collection_id: str) -> dict[str, Any]:
        return {"ok": self.collections.remove(collection_id)}

    def apply_collection(self, collection_id: str) -> dict[str, Any]:
        collection = self.collections.get(collection_id)
        if collection is None:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "合集不存在"}}
        known = set(self.mods) | set(self.active_ids)
        seen: set[str] = set()
        ids: list[str] = []
        missing: list[str] = []
        for mod in collection.mods:
            pid = mod.package_id
            if pid not in known:
                missing.append(pid)
            elif pid not in seen:
                seen.add(pid)
                ids.append(pid)
        return {"ok": True, "ids": ids, "missing": missing, "collection": collection.to_public()}

    def export_collection(self, collection_id: str) -> dict[str, Any]:
        collection = self.collections.get(collection_id)
        if collection is None:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "合集不存在"}}
        try:
            path = self.collections.export_path(self.root / "data" / "exports", collection)
        except OSError as exc:
            return {"ok": False, "error": {"code": "IO_ERROR", "message": str(exc)}}
        return {"ok": True, "path": str(path)}

    def import_collection(self, payload: Any) -> dict[str, Any]:
        try:
            data = json.loads(payload) if isinstance(payload, str) else payload
            collection = self.collections.import_payload(data)
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}
        except (TypeError, ValueError) as exc:
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": f"JSON 解析失败：{exc}"}}
        return {"ok": True, "collection": collection.to_public()}

    def open_logs_dir(self) -> dict[str, Any]:
        path = self.root / "data" / "logs"
        path.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(path))
        except OSError as exc:
            return {"ok": False, "error": {"code": "IO_ERROR", "message": str(exc)}}
        return {"ok": True, "path": str(path)}

    def open_exports_dir(self) -> dict[str, Any]:
        path = self.root / "data" / "exports"
        path.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(path))
        except OSError as exc:
            return {"ok": False, "error": {"code": "IO_ERROR", "message": str(exc)}}
        return {"ok": True, "path": str(path)}

    def _tier_zero_extra(self) -> list[str]:
        """设置 tier_zero_extra(逗号分隔或列表)合并内置 tier zero 清单(R10)。"""
        raw = self.get_setting("tier_zero_extra", "")
        if isinstance(raw, list):
            return [str(item).strip() for item in raw if str(item).strip()]
        return [item.strip() for item in str(raw).split(",") if item.strip()]

    def auto_sort(self) -> dict[str, Any]:
        with self.lock:
            active_mods = {pid: self.domain_mods[pid] for pid in self.active_ids if pid in self.domain_mods}
            rules = self._merged_rules(active_mods)
        strategy = str(self.get_setting("sort_strategy", "weighted-topological"))
        result = sort_mods(active_mods, rules, strategy=strategy, tier_zero_extra=self._tier_zero_extra())
        payload = build_issues_payload(result)
        payload["before"] = list(self.active_ids)
        # 语言包贴边 (RimCrow language_packs_follow_targets 语义,设置默认关)
        if self.get_setting("language_packs_follow_targets"):
            order, moved = self._tighten_with_language_packs(result.sorted_ids)
            if moved:
                payload["sorted_ids"] = order
                payload["language_packs_moved"] = moved
        return payload

    def _language_pack_raw_mods(self) -> dict[str, dict[str, Any]]:
        with self.lock:
            return {
                pid: {
                    "package_id": mod.package_id,
                    "name": mod.name,
                    "path": str(mod.path) if mod.path is not None else "",
                    "dependencies": list(mod.dependencies),
                    "load_after": list(mod.load_after),
                    "load_before": list(mod.load_before),
                }
                for pid, mod in self.domain_mods.items()
            }

    def _tighten_with_language_packs(self, order: list[str]) -> tuple[list[str], list[dict[str, Any]]]:
        raw = self._language_pack_raw_mods()
        packs = self.language_packs.scan(raw)
        return tighten_language_packs(order, packs, raw)

    def apply_sort(self, sorted_ids: list[str]) -> dict[str, Any]:
        if self.order_store is None or self.snapshots is None:
            return {"ok": False, "error": {"code": "IO_ERROR", "message": "no ModsConfig.xml available"}}
        snapshot = self.snapshots.create(self.mods_config, reason="apply_sort", source="ui")
        self.order_store.write(sorted_ids)
        with self.lock:
            self._write_generation += 1
            self._set_active(sorted_ids)
        return {"ok": True, "snapshot_id": snapshot.snapshot_id}

    def get_issues(self) -> list[dict[str, Any]]:
        with self.lock:
            rules = self._merged_rules()
            issues = diagnose_load_order(self.active_ids, self.domain_mods, rules)
        return [issue.model_dump(mode="json") for issue in issues]

    # ---- diagnostics page ----

    def get_log_files(self) -> list[dict[str, Any]]:
        return [{"name": name, "size_chars": len(text)} for name, text in sorted(self.log_files.items())]

    def _log_enrichers(self) -> list[Any]:
        enrichers: list[Any] = list(DEFAULT_ENRICHERS)
        with self.lock:
            index = build_assembly_index(self.domain_mods)
        if index:
            enrichers.insert(0, AssemblyNameEnricher(index))
        return enrichers

    def read_log_blocks(self, file: str, levels: list[str] | None = None, limit: int = 50) -> dict[str, Any]:
        text = self.log_files.get(file)
        if text is None:
            return {"items": []}
        blocks = parse_log_text(text, enrichers=self._log_enrichers())
        if levels:
            wanted = {level.upper() for level in levels}
            blocks = [block for block in blocks if block.level.value in wanted]
        for block in blocks:
            if block.level.value in ("ERROR", "EXCEPTION"):
                self.error_history.record(block.related_mods, block.known_pattern)
        return {"items": [block.model_dump(mode="json") for block in blocks[:limit]]}

    def get_error_summary(self, file: str) -> dict[str, Any]:
        text = self.log_files.get(file)
        if text is None:
            return {}
        blocks = parse_log_text(text, enrichers=self._log_enrichers())
        summary = summarize_errors(blocks)
        summary["error_history"] = self.error_history.aggregate()
        return summary

    def get_error_history(self) -> dict[str, Any]:
        return self.error_history.aggregate()

    # ---- data page ----

    def list_snapshots(self) -> dict[str, Any]:
        if self.snapshots is None:
            return {"items": []}
        return {"items": [vars(snapshot) for snapshot in self.snapshots.list()]}

    def restore_snapshot(self, snapshot_id: str) -> dict[str, Any]:
        if self.order_store is None or self.snapshots is None:
            return {"ok": False, "error": {"code": "IO_ERROR", "message": "no snapshot store"}}
        safety = self.snapshots.restore(snapshot_id, self.mods_config)
        parsed = read_mods_config(self.mods_config)
        self._set_active(parsed.active_ids)
        return {"ok": True, "safety_snapshot_id": safety.snapshot_id, "active_ids": list(self.active_ids)}

    # ---- AI draft plans (docs/mcp-sort-transfer.md §7.6; UI-only actions) ----

    def _audit_ui(self, tool: str) -> None:
        """Audit a user-side plan action (same store as MCP, source=ui via tool name)."""
        self.audit.record(tool=tool, key="ui", started=time.perf_counter(), ok=True)

    def _plan_dump(self, plan: ChangePlan) -> dict[str, Any]:
        return plan.model_dump(mode="json")

    def list_plans(self, include_history: bool = False) -> dict[str, Any]:
        """Pending AI drafts for the sorting-page banner; applied history on demand."""
        plans = [self._plan_dump(plan) for plan in self.plans.pending()]
        result: dict[str, Any] = {"ok": True, "plans": plans, "pending": len(plans)}
        if include_history:
            result["history"] = [self._plan_dump(plan) for plan in self.plans.history()]
        return result

    def get_plan(self, plan_id: str) -> dict[str, Any]:
        """Plan detail for the confirmation overlay; opening it marks it reviewed."""
        plan = self.plans.find(plan_id)
        if plan is None:
            return {
                "ok": False,
                "error": {"code": ErrorCode.PLAN_NOT_FOUND.value, "message": "计划不存在或已失效"},
            }
        self.plans.mark_reviewed(plan_id)
        return {"ok": True, "plan": self._plan_dump(plan)}

    def confirm_plan(
        self,
        plan_id: str,
        current_order: list[str] | None = None,
        confirm_overwrite: bool = False,
    ) -> dict[str, Any]:
        """Two-stage UI confirm (§7.6): stale gate first, apply only on overwrite ack.

        Returns the bridge payload ``{applied, snapshot_id, applied_order_len}``;
        ``snapshot_id`` is the pre-apply snapshot the success-toast undo uses.
        """
        if self.order_store is None or self.snapshots is None:
            return {"ok": False, "error": {"code": "IO_ERROR", "message": "未接入游戏,无法应用"}}
        try:
            plan = self.plans.get_pending(plan_id)
        except RimForgeError as exc:
            return {"ok": False, "error": {"code": exc.code.value, "message": exc.message}}

        current = self.order_store.read()
        saved = [pid for pid in current.active_ids if pid in self.mods]
        working = (
            [pid for pid in current_order if pid in self.mods]
            if current_order is not None
            else saved
        )
        manual_changes = diff_orders(plan.before, working)
        if manual_changes and not confirm_overwrite:
            self.plans.mark_reviewed(plan_id)
            return {"ok": True, "stale": True, "manual_changes": len(manual_changes)}

        try:
            consumed = self.plans.consume(plan_id)
        except RimForgeError as exc:
            # 并发输家:计划刚被另一个确认消费掉(§7.5 实现注 ④)
            return {"ok": False, "error": {"code": exc.code.value, "message": exc.message}}
        try:
            snapshot = self.snapshots.create(
                self.mods_config, reason=f"confirm_plan:{plan_id}", source="ui"
            )
            self.order_store.write(consumed.after)
            # 内存态同步:UI 各处(activeMods/徽标)立即反映新顺序
            parsed = read_mods_config(self.mods_config)
            self._set_active(parsed.active_ids)
        except Exception:
            # nothing was applied; give the draft back so the user can retry
            self.plans.restore(consumed)
            raise
        self.plans.complete(consumed, snapshot.snapshot_id)
        self._audit_ui(f"confirm_plan:{plan_id}")
        return {
            "ok": True,
            "applied": True,
            "snapshot_id": snapshot.snapshot_id,
            "applied_order_len": len(consumed.after),
            "changes": consumed.changes,
        }

    def reject_plan(self, plan_id: str) -> dict[str, Any]:
        """Ignore/dismiss a draft: remove from the store, audit, never touch disk."""
        try:
            self.plans.consume(plan_id)
        except RimForgeError as exc:
            return {"ok": False, "error": {"code": exc.code.value, "message": exc.message}}
        self._audit_ui(f"reject_plan:{plan_id}")
        return {"ok": True, "rejected": plan_id}

    def create_fix_plan(self, package_id: str) -> dict[str, Any]:
        """诊断页引导修复(J 批):missing_dependency(已装未启用)→ 传递依赖闭包 enable。

        v1 白名单只有 enable_mod;复用 plan 创建管线(kind='fix'),不进排序页横幅。
        """
        if self.order_store is None:
            return {"ok": False, "error": {"code": "IO_ERROR", "message": "未接入游戏,无法修复"}}
        with self.lock:
            mods = dict(self.domain_mods)
            active = list(self.active_ids)
        if package_id not in mods:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "模组未安装,去补全页获取来源建议"}}
        if package_id in active:
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": "该模组已启用,无需修复"}}
        # 传递依赖闭包:已装未启用的依赖一并 enable;未装依赖进提示不阻塞(宽松)
        to_enable: list[str] = []
        missing: list[str] = []
        seen: set[str] = set()
        queue = [package_id]
        while queue:
            pid = queue.pop(0)
            if pid in seen:
                continue
            seen.add(pid)
            mod = mods.get(pid)
            if mod is None:
                if pid not in missing:
                    missing.append(pid)
                continue
            if pid not in active and pid not in to_enable:
                to_enable.append(pid)
            for dep in getattr(mod, "dependencies", None) or []:
                if dep not in active:
                    queue.append(dep)
        if not to_enable:
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": "没有可启用的已装依赖"}}
        after = [*active, *to_enable]
        note = f"引导修复:启用 {package_id}" + (f" 及其已装依赖(未装 {len(missing)} 个,去补全页)" if missing else " 及其依赖")
        plan = self.plans.create(source="ui", kind="fix", before=active, after=after, note=note)
        payload = self._plan_dump(plan)
        payload["missing"] = missing
        return {"ok": True, "plan": payload, "to_enable": to_enable}

    def undo_plan_apply(self, plan_id: str) -> dict[str, Any]:
        """应用成功 toast 的「撤销」(§7.6):按 applied_snapshot_id 恢复,先快照,审计带 plan_id。"""
        if self.order_store is None or self.snapshots is None:
            return {"ok": False, "error": {"code": "IO_ERROR", "message": "未接入游戏,无法撤销"}}
        plan = self.plans.find(plan_id)
        if plan is None or plan.applied_snapshot_id is None:
            return {
                "ok": False,
                "error": {"code": ErrorCode.PLAN_NOT_FOUND.value, "message": "计划不存在或尚未应用"},
            }
        try:
            target = self.snapshots.get(plan.applied_snapshot_id)
        except RimForgeError:
            return {
                "ok": False,
                "error": {"code": "NOT_FOUND", "message": "原快照已过期,可在备份页签查看历史"},
            }
        safety = self.snapshots.restore(plan.applied_snapshot_id, self.mods_config)
        parsed = read_mods_config(self.mods_config)
        self._set_active(parsed.active_ids)
        plan.status = PlanStatus.ROLLED_BACK
        self._audit_ui(f"undo_plan_apply:{plan_id}")
        return {
            "ok": True,
            "restored_snapshot_id": target.snapshot_id,
            "safety_snapshot_id": safety.snapshot_id,
            "active_ids": list(self.active_ids),
        }

    def adopt_plan_constraints(self, plan_id: str) -> dict[str, Any]:
        """「采纳为规则」: persist a draft's soft constraints into user rules (§7.5)."""
        plan = self.plans.find(plan_id)
        if plan is None:
            return {
                "ok": False,
                "error": {"code": ErrorCode.PLAN_NOT_FOUND.value, "message": "计划不存在或已失效"},
            }
        applied = 0
        warnings: list[str] = []
        for constraint in plan.constraints:
            owner = str(constraint.get("package_id", "")).strip()
            if not owner:
                continue
            for key in ("loadBefore", "loadAfter", "incompatibleWith"):
                targets = constraint.get(key) or []
                if isinstance(targets, str):
                    targets = [targets]
                for target in targets:
                    clean = str(target).strip()
                    if not clean:
                        continue
                    self.user_rules.add(owner, key, clean)
                    # origin/reason(§7.5 实现注):采纳的规则可追溯,reason 仅互斥有意义
                    meta = {"origin": "ai_draft"}
                    if key == "incompatibleWith":
                        reason = str(constraint.get("incompatibleReason", "")).strip()
                        if reason:
                            meta["reason"] = reason
                    self.user_rules.set_meta(owner, key, clean, meta)
                    applied += 1
            if owner not in self.mods:
                warnings.append(f"未知模组:{owner}(规则已写入,排序时不生效)")
        return {"ok": True, "applied": applied, "warnings": warnings}

    def import_order(self, text: str) -> dict[str, Any]:
        """Parse a pasted order. Accepts JSON, numbered CSV lines or plain packageIds."""
        import json as jsonlib

        raw = (text or "").strip()
        if not raw:
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": "内容为空"}}
        if raw.startswith("{") or raw.startswith("["):
            data = jsonlib.loads(raw)
            entries = data.get("activeMods") if isinstance(data, dict) else data
            if not isinstance(entries, list):
                return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": "JSON 中没有模组清单"}}
        else:
            entries = []
            for line in raw.splitlines():
                line = line.strip()
                if not line:
                    continue
                entries.append(line.split(",", 1)[-1].strip() if line[:1].isdigit() else line)
        resolved: list[str] = []
        unknown: list[str] = []
        for entry in entries:
            entry = str(entry).strip()
            if not entry:
                continue
            pid = self._resolve_entry(entry)
            if pid and pid not in resolved:
                resolved.append(pid)
            elif not pid:
                unknown.append(entry)
        if not resolved and unknown:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": f"没有可识别的模组（{len(unknown)} 项未知）"}}
        self._set_active(resolved)
        return {"ok": True, "applied": len(resolved), "unknown": unknown}

    # ---- rules page ----

    def get_community_rules(self) -> dict[str, Any]:
        return {"items": []}

    def import_community_rules(self, payload: dict[str, Any]) -> dict[str, Any]:
        parsed = parse_community_rules(payload)
        return {"ok": True, "packages": len(parsed)}

    # ---- instances (环境) ----

    def list_instances(self) -> dict[str, Any]:
        return {
            "items": [instance.to_public() for instance in self.instances.list()],
            "active_id": self.active_instance_id,
        }

    def create_instance(self, name: str, config_path: str) -> dict[str, Any]:
        clean_path = config_path.strip()
        if not clean_path:
            # 未填写路径：在 RimForge 数据目录生成一份独立的空配置（便携语义）
            slug = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in name.strip())[:40] or "env"
            default_path = self.root / "data" / "profiles" / slug / "ModsConfig.xml"
            if not default_path.exists():
                default_path.parent.mkdir(parents=True, exist_ok=True)
                default_path.write_text(
                    '<?xml version="1.0" encoding="utf-8"?>' + "\n"
                    "<ModsConfigData><version>1.6</version><activeMods></activeMods></ModsConfigData>",
                    encoding="utf-8",
                )
            clean_path = str(default_path)
        try:
            instance = self.instances.add(name, clean_path)
        except ValueError as exc:
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": str(exc)}}
        return {"ok": True, "instance": instance.to_public()}

    def delete_instance(self, instance_id: str) -> dict[str, Any]:
        if instance_id == self.active_instance_id:
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": "不能删除当前使用的环境"}}
        return {"ok": self.instances.remove(instance_id)}

    def switch_instance(self, instance_id: str) -> dict[str, Any]:
        instance = next((item for item in self.instances.list() if item.id == instance_id), None)
        if instance is None:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "环境不存在"}}
        config = Path(instance.config_path)
        # 调试环境的 xml 在安装目录 data/ 下，始终确保存在
        if not config.exists():
            try:
                config.parent.mkdir(parents=True, exist_ok=True)
                config.write_text(
                    '<?xml version="1.0" encoding="utf-8"?>\n<ModsConfigData><version>1.6</version>'
                    "<activeMods></activeMods></ModsConfigData>",
                    encoding="utf-8",
                )
            except OSError:
                return {"ok": False, "error": {"code": "NOT_FOUND", "message": f"ModsConfig.xml 不存在: {instance.config_path}"}}
        self.mods_config = config
        self.order_store = LoadOrderStore(config)
        # 切换后重新检测路径可用性，更新 mode（mode 只反映游戏接入状态）
        detected = detect_game_paths(self.get_setting("paths") or None)
        if detected and detected.usable:
            self.paths = detected
            self.mode = "real"
            self.log_files = {}
            for name in ("Player.log", "Player-prev.log"):
                text = _read_log(detected.log_dir / name)
                if text:
                    self.log_files[name] = text
        else:
            # 游戏未接入：空状态运行（调试环境的空 ModsConfig 也可用于空状态测试）
            self.paths = None
            self.mode = "debug"
            self.log_files = {}
            self.log_paths = {}
        # 调试模式开启时，日志刷新后重新并入调试内容
        if self.get_setting("debug"):
            self._attach_debug_logs()
        self.save_settings({"active_instance": instance.id})
        self.rescan()
        return {"ok": True, "instance": instance.to_public()}

    # ---- groups (分组) ----

    def list_groups(self) -> dict[str, Any]:
        return {"items": [group.to_public() for group in self.groups.list()]}

    def create_group(self, name: str, ids: list[str] | None = None) -> dict[str, Any]:
        try:
            group = self.groups.create(name, list(ids) if ids is not None else list(self.active_ids))
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}
        return {"ok": True, "group": group.to_public()}

    def delete_group(self, group_id: str) -> dict[str, Any]:
        return {"ok": self.groups.remove(group_id)}

    def apply_group(self, group_id: str) -> dict[str, Any]:
        """Return the group's installed mods in group order; the UI applies it."""
        group = next((item for item in self.groups.list() if item.id == group_id), None)
        if group is None:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "分组不存在"}}
        known = set(self.mods) | set(self.active_ids)
        seen: set[str] = set()
        ids: list[str] = []
        missing: list[str] = []
        for pid in group.ids:
            if pid not in known:
                missing.append(pid)
            elif pid not in seen:
                seen.add(pid)
                ids.append(pid)
        return {"ok": True, "ids": ids, "missing": missing, "group": group.to_public()}

    # ---- temporary mods (临时) ----

    def get_temp_ids(self) -> dict[str, Any]:
        return {"items": [str(pid) for pid in (self.get_setting("temp_ids") or [])]}

    def set_temp_ids(self, ids: list[str]) -> dict[str, Any]:
        clean: list[str] = []
        for pid in ids or []:
            text = str(pid)
            if text and text not in clean:
                clean.append(text)
        self.save_settings({"temp_ids": clean})
        return {"ok": True, "items": clean}

    # ---- share codes ----

    def make_share_code(self) -> dict[str, Any]:
        code = encode_share_code(self.active_ids)
        return {"code": code, "count": len(self.active_ids)}

    def apply_share_code(self, code: str) -> dict[str, Any]:
        try:
            entries = decode_share_code(code)
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}
        resolved: list[str] = []
        unknown: list[str] = []
        for entry in entries:
            pid = self._resolve_entry(entry)
            if pid and pid not in resolved:
                resolved.append(pid)
            elif not pid:
                unknown.append(entry)
        if not resolved and unknown:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "分享码中的模组都不在已扫描列表中"}}
        self._set_active(resolved)
        return {"ok": True, "applied": len(resolved), "unknown": unknown}

    # ---- MCP audit ----

    def audit_hook(self, tool: str, key: str, started: float, ok: bool, error: str = "") -> None:
        with contextlib.suppress(OSError):
            self.audit.record(tool, key, started, ok, error)

    def mcp_get_audit(self, limit: int = 20) -> dict[str, Any]:
        return {"items": self.audit.last(limit)}

    # ---- tool: file content search ----

    def search_files(self, query: str, pattern: str = "*.xml", limit: int = 50) -> dict[str, Any]:
        normalized = (query or "").strip().lower()
        if not normalized:
            return {"items": [], "total": 0, "note": "空查询"}
        roots: list[Path | None] = (
            [self.paths.mods_dir, self.paths.workshop_dir] if self.paths else [self.root / "data"]
        )
        items: list[dict[str, Any]] = []
        examined = 0
        deadline = time.perf_counter() + SEARCH_TIME_BUDGET
        timed_out = False
        for root in roots:
            if root is None or not root.exists():
                continue
            for path in root.rglob(pattern):
                if len(items) >= limit:
                    break
                if time.perf_counter() > deadline or examined >= SEARCH_FILE_CAP:
                    timed_out = True
                    break
                try:
                    if path.stat().st_size > SEARCH_FILE_SIZE:
                        continue
                    examined += 1
                    with path.open("r", encoding="utf-8", errors="ignore") as handle:
                        for line_no, line in enumerate(handle, 1):
                            if normalized in line.lower():
                                items.append({"path": str(path), "line": line_no, "text": line.strip()[:200]})
                                if len(items) >= limit:
                                    break
                except OSError:
                    continue
            if len(items) >= limit or timed_out:
                break
        return {"items": items, "total": len(items), "examined": examined, "timed_out": timed_out}

    # ---- tool: texture metrics + lossless optimize ----

    def _mod_dir(self, package_id: str) -> Path | None:
        with self.lock:
            raw = self.mods.get(package_id) or {}
        path = raw.get("path")
        return Path(path) if path else None

    def get_mod_preview(self, package_id: str) -> dict[str, Any]:
        """Return the mod's About/Preview image as a data URL (cached)."""
        with self.lock:
            cached: dict[str, Any] | None = self._preview_cache.get(package_id)
            if cached is not None:
                return cached
        base = self._mod_dir(package_id)
        result: dict[str, Any] = {"ok": False, "note": "该模组没有本地目录"}
        if base is not None:
            about = base / "About"
            for name in ("Preview.png", "Preview.jpg", "Preview.jpeg"):
                candidate = about / name
                if not candidate.exists():
                    continue
                try:
                    size = candidate.stat().st_size
                    if size > 8_000_000:
                        result = {"ok": False, "note": "预览图过大"}
                        break
                    mime = "image/png" if candidate.suffix.lower() == ".png" else "image/jpeg"
                    encoded = base64.b64encode(candidate.read_bytes()).decode("ascii")
                    result = {"ok": True, "data_url": f"data:{mime};base64,{encoded}"}
                except OSError:
                    result = {"ok": False, "note": "读取失败"}
                break
            else:
                result = {"ok": False, "note": "无预览图"}
        # use-this-instead 替代建议(K 批):独立小卡数据,不进诊断 Issue(§7.2 出口边界)
        alternatives = self._mod_alternatives(package_id)
        if alternatives:
            result["alternatives"] = alternatives
        with self.lock:
            if not hasattr(self, "_preview_cache"):
                self._preview_cache = {}
            self._preview_cache[package_id] = result
        return result

    def _mod_alternatives(self, package_id: str) -> list[dict[str, Any]]:
        """use_this_instead 库命中该包时的替代建议(多候选);DB 未加载/无命中 = 空。"""
        try:
            entry = self.external_dbs.get("use_this_instead").entries_for(package_id)
        except RimForgeError:
            return []
        if not isinstance(entry, dict) or not entry:
            return []
        candidates = entry.get("suggestions") or entry.get("alternatives") or [entry]
        if not isinstance(candidates, list):
            candidates = [candidates]
        items: list[dict[str, Any]] = []
        for candidate in candidates:
            if not isinstance(candidate, dict):
                continue
            name = str(
                candidate.get("name")
                or candidate.get("ModName")
                or candidate.get("packageId")
                or ""
            ).strip()
            if not name:
                continue
            workshop_id = str(
                candidate.get("steamId")
                or candidate.get("publishedfileid")
                or candidate.get("workshopId")
                or ""
            ).strip()
            url = str(candidate.get("url") or candidate.get("steamUrl") or "").strip()
            items.append({"name": name, "workshop_id": workshop_id, "url": url})
        return items

    def get_search_ignore(self) -> dict[str, Any]:
        """忽略规则配置(data/search_ignore.json 字符串数组;不存在 = 空)。"""
        from ..services.file_search import load_ignore_rules

        return {"ok": True, "items": load_ignore_rules(self.root)}

    def save_search_ignore(self, entries: list[str] | None = None) -> dict[str, Any]:
        """保存忽略规则;保留用户原始顺序(不排序不去重,§10)。"""
        import json as jsonlib

        path = self.root / "data" / "search_ignore.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        clean = [str(entry) for entry in (entries or []) if str(entry).strip()]
        path.write_text(jsonlib.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"ok": True, "items": clean}

    # ---- 贴图优化(完整 DDS/ZSTD 管线,RimCrow 语义) ----

    def _texture_options(self) -> dict[str, Any]:
        return sanitize_options(self.get_setting("texture_options") or {})

    def texture_options_get(self) -> dict[str, Any]:
        return {
            "ok": True,
            "options": self._texture_options(),
            "auto_before_launch": bool(self.get_setting("texture_auto_before_launch")),
        }

    def texture_options_set(
        self,
        options: dict[str, Any] | None = None,
        auto_before_launch: bool | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        if options is not None:
            payload["texture_options"] = sanitize_options(options)
        if auto_before_launch is not None:
            payload["texture_auto_before_launch"] = bool(auto_before_launch)
        if payload:
            self.save_settings(payload)
        return self.texture_options_get()

    def texture_todds_status(self) -> dict[str, Any]:
        return self.texture.todds_status()

    def texture_todds_download(self) -> dict[str, Any]:
        try:
            return {"ok": True, **self.texture.download_todds()}
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}

    def texture_metrics(self, limit: int = 20) -> dict[str, Any]:
        """轻量统计:rglob 计数,不解码图片;状态由实际输出推导。"""
        per_mod: list[dict[str, Any]] = []
        deadline = time.perf_counter() + 10.0
        with self.lock:
            snapshot = list(self.mods.items())
        history_items = self.texture.history_list(limit=1).get("items") or [{}]
        failed_mods = int((history_items[0].get("totals") or {}).get("failed") or 0)
        for pid, raw in snapshot:
            if time.perf_counter() > deadline:
                break
            base = raw.get("path")
            if not base:
                continue
            stats = self.texture.mod_texture_stats(Path(base))
            if stats["png_count"] == 0 and stats["dds_count"] == 0 and stats["zstd_count"] == 0:
                continue
            outputs = stats["dds_count"] + stats["zstd_count"]
            if outputs == 0:
                status, label = "pending", "待处理"
            elif outputs >= stats["png_count"] > 0:
                status, label = "optimized", "已优化"
            else:
                status, label = "partial", "部分优化"
            per_mod.append(
                {
                    "package_id": pid,
                    "name": raw.get("name", pid),
                    "status": status,
                    "status_label": label,
                    "png_count": stats["png_count"],
                    "dds_count": stats["dds_count"],
                    "zstd_count": stats["zstd_count"],
                    "source_bytes": stats["source_bytes"],
                    "output_bytes": stats["output_bytes"],
                    "files": stats["png_count"],
                    "bytes": stats["source_bytes"],
                }
            )
        per_mod.sort(key=lambda item: -item["bytes"])
        return {
            "items": per_mod[:limit],
            "total_mods": len(per_mod),
            "optimized_mods": sum(1 for item in per_mod if item["status"] == "optimized"),
            "pending_mods": sum(1 for item in per_mod if item["status"] != "optimized"),
            "failed_mods": failed_mods,
            "todds": self.texture.todds_status(),
        }

    def texture_generate_start(self, package_ids: list[str] | None = None) -> dict[str, Any]:
        ids = [str(pid) for pid in (package_ids or []) if str(pid).strip()]
        if not ids:
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": "请先勾选要处理的模组"}}
        try:
            payload = self.texture.start_generate(ids, self._mod_dir, self._texture_options())
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}
        return {"ok": True, "task": payload}

    def texture_generate_status(self) -> dict[str, Any]:
        return {"ok": True, "task": self.texture.task_status()}

    def texture_generate_cancel(self) -> dict[str, Any]:
        return self.texture.cancel_generate()

    def texture_clean_preview(
        self,
        package_ids: list[str] | None = None,
        include_zstd: bool = True,
        orphans_only: bool = False,
    ) -> dict[str, Any]:
        dirs = self._texture_dirs(package_ids, orphans_only=orphans_only)
        if not dirs:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "没有可清理的模组目录"}}
        return {
            "ok": True,
            **self.texture.clean_preview(dirs, include_zstd=include_zstd, orphans_only=orphans_only),
        }

    def texture_clean_execute(
        self,
        package_ids: list[str] | None = None,
        include_zstd: bool = True,
        orphans_only: bool = False,
    ) -> dict[str, Any]:
        dirs = self._texture_dirs(package_ids, orphans_only=orphans_only)
        if not dirs:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "没有可清理的模组目录"}}
        return self.texture.clean_execute(
            dirs, include_zstd=include_zstd, orphans_only=orphans_only
        )

    def texture_history(self) -> dict[str, Any]:
        return self.texture.history_list()

    def _texture_dirs(
        self, package_ids: list[str] | None, *, orphans_only: bool
    ) -> list[Path]:
        if orphans_only:
            with self.lock:
                snapshot = list(self.mods.items())
            return [
                Path(raw["path"])
                for _pid, raw in snapshot
                if raw.get("path") and Path(raw["path"]).exists()
            ]
        dirs: list[Path] = []
        for pid in package_ids or []:
            directory = self._mod_dir(str(pid))
            if directory is not None and directory.exists():
                dirs.append(directory)
        return dirs

    def _texture_auto_before_launch(self) -> dict[str, Any] | None:
        """启动前自动跑(RimSort auto_run_todds_before_launch 语义,可选开关)。"""
        if not bool(self.get_setting("texture_auto_before_launch")):
            return None
        if not self.texture.todds_exe.exists():
            return None
        try:
            return self.texture.run_blocking(
                list(self.active_ids), self._mod_dir, self._texture_options()
            )
        except RimForgeError:
            return None

    # ---- tool: mod settings file ----

    def _settings_xml_path(self) -> Path | None:
        if self.paths is None:
            return None
        return self.paths.config_dir / "ModSettings.xml"

    def mod_settings_info(self) -> dict[str, Any]:
        path = self._settings_xml_path()
        if path is None:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "未检测到游戏配置目录"}}
        if not path.exists():
            return {"ok": True, "items": [], "path": str(path), "note": "还没有 ModSettings.xml"}
        try:
            import xml.etree.ElementTree as ET

            root = ET.parse(path).getroot()
        except Exception as exc:
            return {"ok": False, "error": {"code": "IO_ERROR", "message": f"解析失败: {exc}"}}
        items: list[dict[str, Any]] = []
        for index, li in enumerate(root.findall("./settings/li")):
            owner = None
            for tag in ("settingOwner", "mod", "name", "modName"):
                text = (li.findtext(tag) or "").strip()
                if text:
                    owner = text
                    break
            items.append({"index": index, "owner": owner or f"#{index}", "children": len(list(li))})
        return {"ok": True, "items": items, "path": str(path)}

    def mod_settings_delete(self, owner: str) -> dict[str, Any]:
        path = self._settings_xml_path()
        if path is None or not path.exists():
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "ModSettings.xml 不存在"}}
        import xml.etree.ElementTree as ET

        backup = path.with_suffix(".xml.rimforge-backup")
        backup.write_bytes(path.read_bytes())
        tree = ET.parse(path)
        root = tree.getroot()
        removed = 0
        for li in list(root.findall("./settings/li")):
            texts = [(li.findtext(tag) or "").strip() for tag in ("settingOwner", "mod", "name", "modName")]
            if owner in texts:
                settings_node = root.find("./settings")
                if settings_node is not None:
                    settings_node.remove(li)
                removed += 1
        if removed:
            tree.write(path, encoding="utf-8", xml_declaration=True)
        return {"ok": True, "removed": removed, "backup": str(backup)}

    # ---- tool: uninstall residue cleanup ----

    def residue_list(self) -> dict[str, Any]:
        items: list[dict[str, Any]] = []
        for path_str in self.broken_mods:
            path = Path(path_str)
            total = 0
            try:
                for file in path.rglob("*"):
                    if file.is_file():
                        total += file.stat().st_size
            except OSError:
                continue
            items.append({"path": path_str, "bytes": total})
        items.sort(key=lambda item: -item["bytes"])
        return {"items": items, "count": len(items)}

    def residue_delete(self, paths: list[str]) -> dict[str, Any]:
        valid = set(self.broken_mods)
        removed: list[str] = []
        for path_str in paths:
            if path_str not in valid:
                continue
            shutil.rmtree(path_str, ignore_errors=True)
            removed.append(path_str)
        if removed and self.paths is not None:
            self.rescan()
        return {"ok": True, "removed": removed}

    # ---- tool: mod package transfer ----

    def export_mod_zip(self, package_id: str) -> dict[str, Any]:
        base = self._mod_dir(package_id)
        if base is None:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "该模组没有本地目录，无法导出"}}
        export_dir = self.root / "data" / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)
        target = export_dir / f"{package_id.replace('/', '_')}.zip"
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
            for file in base.rglob("*"):
                if file.is_file():
                    zf.write(file, file.relative_to(base.parent))
        return {"ok": True, "path": str(target), "bytes": target.stat().st_size}

    def import_mod_zip(self, zip_path: str) -> dict[str, Any]:
        source = Path(zip_path.strip())
        if not source.exists():
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": f"找不到压缩包: {zip_path}"}}
        target_root = self.paths.mods_dir if (self.paths and self.paths.mods_dir) else self.root / "data" / "imports"
        target_root.mkdir(parents=True, exist_ok=True)
        try:
            with zipfile.ZipFile(source) as zf:
                names = zf.namelist()
                has_root_about = any(name.lower() in ("about/about.xml", "about\\about.xml") for name in names)
                prefix = ""
                if not has_root_about:
                    tops = {name.split("/")[0] for name in names if "/" in name}
                    if len(tops) != 1:
                        return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": "压缩包结构无法识别（需要 About/About.xml）"}}
                    prefix = tops.pop() + "/"
                zf.extractall(target_root)
        except zipfile.BadZipFile as exc:
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": f"不是有效的 zip: {exc}"}}
        extracted_to = target_root / prefix.rstrip("/") if prefix else target_root
        if self.paths is not None:
            self.rescan()
        return {"ok": True, "to": str(extracted_to), "files": len(names)}

    # ---- MCP service & keys ----

    def mcp_status(self) -> dict[str, Any]:
        running = bool(
            self.mcp_server is not None
            and self.mcp_thread is not None
            and self.mcp_thread.is_alive()
            and not getattr(self.mcp_server, "should_exit", False)
        )
        return {
            "enabled": self.mcp_server is not None,
            "running": running,
            "port": self.mcp_port,
            "host": "127.0.0.1",
            "keys": len([key for key in self.keystore.list() if key.active]),
        }

    def mcp_start_service(self, port: int = 18971) -> dict[str, Any]:
        from ..mcp.server import make_http_server

        if self.mcp_server is not None and self.mcp_thread is not None and self.mcp_thread.is_alive():
            return {"ok": True, "port": self.mcp_port, "message": "已在运行"}
        self.mcp_port = int(port)
        server, thread = make_http_server(
            self.build_live_registry(),
            host="127.0.0.1",
            port=self.mcp_port,
            keystore=self.keystore,
            audit_hook=self.audit_hook,
        )
        thread.start()
        self.mcp_server = server
        self.mcp_thread = thread
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline:
            if getattr(server, "started", False):
                break
            if not thread.is_alive():
                self.mcp_server = None
                self.mcp_thread = None
                return {"ok": False, "error": {"code": "IO_ERROR", "message": "MCP 服务线程启动即退出（端口被占用？）"}}
            time.sleep(0.05)
        return {"ok": True, "port": self.mcp_port}

    def mcp_stop_service(self) -> dict[str, Any]:
        if self.mcp_server is None:
            return {"ok": True, "message": "服务未启动"}
        self.mcp_server.should_exit = True
        self.mcp_server = None
        self.mcp_thread = None
        return {"ok": True}

    def mcp_list_keys(self) -> dict[str, Any]:
        return {"items": [key.to_public() for key in self.keystore.list()]}

    def mcp_create_key(self, name: str, scope: str = "read") -> dict[str, Any]:
        scopes = SCOPES_READ_WRITE if scope in ("write", "read_write") else SCOPES_READ
        key, plaintext = self.keystore.create(name, scopes)
        return {"ok": True, "key": key.to_public(), "plaintext": plaintext}

    def mcp_revoke_key(self, key_id: str) -> dict[str, Any]:
        return {"ok": self.keystore.revoke(key_id)}

    # ---- settings / snippets ----

    def get_mcp_snippets(self, port: int = 18971) -> dict[str, Any]:
        return {
            "stdio": {"mcpServers": {"rimforge": {"command": "RimForge.exe", "args": ["serve-mcp"]}}},
            "http": {
                "mcpServers": {
                    "rimforge": {"type": "streamable-http", "url": f"http://127.0.0.1:{port}/mcp"}
                }
            },
        }

    def order_token(self) -> str:
        return version_token(self.active_ids)

    # ---- workspace summary (工作台) ----

    def get_workspace_summary(self) -> dict[str, Any]:
        with self.lock:
            mods = dict(self.mods)
            active = list(self.active_ids)
        by_source: dict[str, int] = {}
        for raw in mods.values():
            source = str(raw.get("source") or "local")
            by_source[source] = by_source.get(source, 0) + 1
        snapshots = self.snapshots.list(limit=10) if self.snapshots else []
        return {
            "total_mods": len(mods),
            "active_count": len(active),
            "by_source": by_source,
            "broken_count": len(self.broken_mods),
            "recent_snapshots": [vars(item) for item in snapshots],
            "error_history": self.error_history.aggregate(),
            "mode": self.mode,
        }

    # ---- app log (应用日志) ----

    def get_app_log(self, tail: int = 200) -> dict[str, Any]:
        log_path = self.root / "data" / "logs" / "rimforge.log"
        if not log_path.exists():
            return {"lines": [], "path": str(log_path)}
        try:
            lines = log_path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            return {"lines": [], "path": str(log_path)}
        return {"lines": lines[-tail:], "path": str(log_path)}

    # ---- audit + key management (AI 控制台) ----

    def get_audit_log(self, limit: int = 50) -> dict[str, Any]:
        return {"items": self.audit.last(limit=limit)}

    def list_mcp_keys(self) -> dict[str, Any]:
        return {"items": [key.to_public() for key in self.keystore.list()]}

    def create_mcp_key(self, name: str, allow_write: bool = False) -> dict[str, Any]:
        scopes = SCOPES_READ_WRITE if allow_write else SCOPES_READ
        try:
            key, plaintext = self.keystore.create(name, scopes)
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}
        return {"ok": True, "key": key.to_public(), "plaintext": plaintext}

    def revoke_mcp_key(self, key_id: str) -> dict[str, Any]:
        return {"ok": self.keystore.revoke(key_id)}

    # ---- community rules db (规则库) ----

    def rules_db_status(self) -> dict[str, Any]:
        return dict(self.rules_db.status().to_public())

    def rules_db_update(self) -> dict[str, Any]:
        try:
            return {"ok": True, **self.rules_db.update()}
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}

    def get_community_rules_db(self) -> dict[str, Any]:
        """Community DB rules for the rules page (source-tagged)."""
        items: list[dict[str, Any]] = []
        for owner, rules in self.rules_db.load().items():
            for rule in rules:
                items.append(
                    {
                        "owner": owner,
                        "type": rule.rule_type.value,
                        "target": rule.target_id,
                        "comment": rule.comment,
                        "source": "community",
                    }
                )
        return {"items": items, "count": len(items)}

    # ---- rule conflicts ----

    def get_rule_conflicts(self) -> dict[str, Any]:
        with self.lock:
            domain = dict(self.domain_mods)
        rules_by_package: dict[str, list[ModRule]] = {}
        for pid, mod in domain.items():
            merged = merge_rules(pid, [rules_from_mod(mod)])
            rules_by_package[pid] = merged.rules
        issues = detect_rule_conflicts(rules_by_package)
        return {"items": [issue.model_dump(mode="json") for issue in issues]}

    # ---- user data (别名/标签/颜色/备注) ----

    def get_user_data(self, package_id: str) -> dict[str, Any]:
        payload = {"package_id": package_id}
        payload.update(self.user_data.get(package_id))
        return payload

    def get_user_data_all(self) -> dict[str, Any]:
        return {"items": self.user_data.all()}

    def set_user_data(self, package_id: str, fields: dict[str, Any]) -> dict[str, Any]:
        try:
            record = self.user_data.update(package_id, fields)
        except ValueError as exc:
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": str(exc)}}
        return {"ok": True, "record": record}

    # ---- content search (文件搜索页；旧接口保留兼容) ----

    def search_content_v2(
        self,
        query: str,
        scope: list[str] | None = None,
        extensions: list[str] | None = None,
        regex: bool = False,
        case_sensitive: bool = False,
    ) -> dict[str, Any]:
        with self.lock:
            mods = {pid: Path(str(raw.get("path"))) for pid, raw in self.mods.items() if raw.get("path")}
        try:
            from ..services.file_search import load_ignore_rules

            outcome = search_mod_content(
                mods, query, scope_ids=scope, extensions=extensions, regex=regex, case_sensitive=case_sensitive,
                ignore_rules=load_ignore_rules(self.root),
            )
        except ValueError as exc:
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": str(exc)}}
        return {"ok": True, **outcome.to_public()}

    # ---- residue (残留清理) ----

    def scan_residue_now(self) -> dict[str, Any]:
        mods_dir = self.paths.mods_dir if self.paths else None
        workshop = self.paths.workshop_dir if self.paths else None
        report = scan_residue(mods_dir, workshop)
        return {"ok": True, **report.to_public()}

    def delete_residue(self, paths: list[str], confirm: bool = False) -> dict[str, Any]:
        if not confirm:
            return {"ok": False, "error": {"code": "TOOL_NEEDS_CONFIRMATION", "message": "需要 confirm=true"}}
        if not paths:
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": "paths 为空"}}
        roots = [self.paths.mods_dir, self.paths.workshop_dir] if self.paths else []
        removed: list[str] = []
        errors: list[str] = []
        for raw in paths:
            target = Path(raw).resolve()
            if not roots or not any(
                target.is_relative_to(root.resolve()) for root in roots if root and root.exists()
            ):
                errors.append(f"越界路径已拒绝: {raw}")
                continue
            try:
                if target.is_dir():
                    shutil.rmtree(target)
                    removed.append(str(target))
                elif target.is_file():
                    target.unlink()
                    removed.append(str(target))
            except OSError as exc:
                errors.append(f"{raw}: {exc}")
        return {"ok": not errors, "removed": removed, "errors": errors}

    # ---- version check (更新页，本地部分) ----

    def version_check(self) -> dict[str, Any]:
        with self.lock:
            mods = dict(self.mods)
        items: list[dict[str, Any]] = []
        for pid, raw in sorted(mods.items()):
            folder = Path(str(raw.get("path") or "")).name
            reported = str(raw.get("version") or "")
            folder_version = ""
            match = re.search(r"([0-9]+\.[0-9]+(?:\.[0-9]+)?)", folder)
            if match:
                folder_version = match.group(1)
            status = "unknown"
            if reported and folder_version:
                status = "match" if reported == folder_version else "mismatch"
            elif reported:
                status = "reported_only"
            items.append(
                {
                    "package_id": pid,
                    "name": raw.get("name", pid),
                    "version": reported,
                    "folder_version": folder_version,
                    "status": status,
                }
            )
        mismatched = [item for item in items if item["status"] == "mismatch"]
        return {"ok": True, "items": items, "mismatch_count": len(mismatched)}

    # ---- thumbnails (批量) ----

    def get_mod_thumbnails(self) -> dict[str, Any]:
        from ..services.thumbnails import ThumbnailService

        if not hasattr(self, "_thumb_service"):
            self._thumb_service = ThumbnailService()
        with self.lock:
            mods = dict(self.mods)
        items: dict[str, str] = {}
        for pid, raw in mods.items():
            preview = str(raw.get("preview_path") or "")
            if preview:
                items[pid] = self._thumb_service.data_url(pid, preview)
        return {"items": items}

    def export_order(self, fmt: str = "text") -> dict[str, Any]:
        """Serialize the current order. text/json/csv 之外新增六格式。"""
        ids = list(self.active_ids)
        new_formats = ("modlist_xml", "rimpy_xml", "rimsort_json", "workshop_ids", "share_code")
        if fmt in new_formats:
            text = export_order_text(fmt, ids)
            return {"text": text, "count": len(ids), "format": fmt}
        if fmt == "json":
            text = json.dumps({"activeMods": ids}, ensure_ascii=False, indent=2)
        elif fmt == "csv":
            text = "\n".join(f"{index + 1},{pid}" for index, pid in enumerate(ids))
        else:
            text = "\n".join(ids)
        return {"text": text, "count": len(ids), "format": fmt}

    def import_order_v2(self, fmt: str, text: str, apply: bool = False) -> dict[str, Any]:
        """Import from any of the six interchange formats (dry-run by default)."""
        try:
            ids = import_order_text(fmt, text)
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}
        resolved: list[str] = []
        unknown: list[str] = []
        for entry in ids:
            pid = self._resolve_entry(entry)
            if pid and pid not in resolved:
                resolved.append(pid)
            elif not pid and entry not in unknown:
                unknown.append(entry)
        payload: dict[str, Any] = {"ok": True, "resolved": resolved, "unknown": unknown}
        if apply:
            self._set_active(resolved)
            payload["applied"] = len(resolved)
        return payload


    # ---- workshop update check (更新页，Steam Web API 匿名检测) ----

    def workshop_update_check(self) -> dict[str, Any]:
        """Compare ACF timeupdated against Steam's time_updated (anonymous)."""
        if self.paths is None or self.paths.workshop_dir is None:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "Workshop 目录未配置"}}
        acf = _parse_workshop_acf(self.paths.workshop_dir)
        if not acf:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "未找到 appworkshop_294100.acf（先在 Steam 里订阅并运行一次游戏）"}}
        local = {wid: int(meta.get("timeupdated") or 0) for wid, meta in acf.items()}
        local = {wid: stamp for wid, stamp in local.items() if stamp > 0}
        if not local:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "ACF 中没有工坊条目"}}
        remote = query_published_files(list(local.keys()))
        if not remote:
            return {"ok": False, "error": {"code": "IO_ERROR", "message": "Steam Web API 不可达（检查网络）"}}
        updates = compare_updates(local, remote)
        return {
            "ok": True,
            "checked": len(remote),
            "updates": updates,
            "update_count": len(updates),
        }

    # ---- external community databases (RimSort 数据库家族) ----

    def external_dbs_status(self) -> dict[str, Any]:
        return {"items": self.external_dbs.status_all()}

    def external_db_configure(
        self,
        name: str,
        mode: str,
        url: str = "",
        repo: str = "",
        local_path: str = "",
    ) -> dict[str, Any]:
        """「应用」= 保存来源配置,不触发下载(§7 拍板;立即更新走 external_db_update)。"""
        try:
            info = self.external_dbs.configure(name, mode, url=url, repo=repo, local_path=local_path)
        except RimForgeError as exc:
            return {"ok": False, "error": {"code": exc.code.value, "message": exc.message}}
        return {"ok": True, "source": info}

    def external_db_apply_source(self, name: str) -> dict[str, Any]:
        """把已保存配置生效(刷新 mode/url;configure 内已即时生效,此入口供单独重载)。"""
        return {"ok": True, "source": self.external_dbs.apply_source(name)}

    def external_db_sources(self) -> dict[str, Any]:
        return {"ok": True, "items": self.external_dbs.sources()}

    def external_db_update(self, name: str) -> dict[str, Any]:
        try:
            status = self.external_dbs.get(name).update()
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}
        return {"ok": True, **status.to_public()}

    def external_db_lookup(self, name: str, package_id: str) -> dict[str, Any]:
        return {"ok": True, "entry": self.external_dbs.get(name).entries_for(package_id)}

    # ---- git mod sources (RimCrow git 来源) ----

    def git_source_list(self) -> dict[str, Any]:
        return {"items": self.git_sources.list()}

    def git_source_install(self, name: str, kind: str, repo: str, zip_url: str = "") -> dict[str, Any]:
        mods_dir = self.paths.mods_dir if self.paths else None
        try:
            record = self.git_sources.install(name, kind, repo, zip_url=zip_url, mods_dir=mods_dir)
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}
        return {"ok": True, "source": record}

    def git_source_remove(self, name: str, delete_files: bool = False) -> dict[str, Any]:
        return {"ok": self.git_sources.remove(name, delete_files=delete_files)}

    # ---- steamcmd (SteamCMD 管理器) ----

    def steamcmd_status(self) -> dict[str, Any]:
        return self.steamcmd.status()

    def steamcmd_download(self) -> dict[str, Any]:
        try:
            return {"ok": True, **self.steamcmd.download()}
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}

    def steamcmd_download_items(self, workshop_ids: list[str]) -> dict[str, Any]:
        try:
            return self.steamcmd.download_workshop_items(workshop_ids)
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}

    def steamcmd_import(self) -> dict[str, Any]:
        workshop = self.paths.workshop_dir if self.paths else None
        result = self.steamcmd.import_downloaded(workshop)
        if result.get("ok"):
            threading.Thread(target=self._background_scan, name="rimforge-scan", daemon=True).start()
        return result

    # ---- log tail (实时日志) ----

    def log_tail_start(self, name: str) -> dict[str, Any]:
        path = self.log_paths.get(name)
        if path is None:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": f"未知日志文件: {name}"}}
        existing = self._log_tails.get(name)

        def on_append(chunk: str) -> None:
            current = self.log_files.get(name, "")
            self.log_files[name] = (current + chunk)[-LOG_READ_CAP:]

        if existing is None or not existing.running:
            tail = LogTail(path, on_append)
            self._log_tails[name] = tail
            tail.start()
        return {"ok": True, "tailing": name}

    def log_tail_stop(self, name: str) -> dict[str, Any]:
        tail = self._log_tails.pop(name, None)
        if tail:
            tail.stop()
        return {"ok": True}

    def log_tail_status(self) -> dict[str, Any]:
        return {"items": [{"name": name, "running": tail.running} for name, tail in self._log_tails.items()]}

    def read_log_since(self, name: str, since: int = 0) -> dict[str, Any]:
        """Incremental read (MCP since_token semantics)."""
        path = self.log_paths.get(name)
        if path is None:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": f"未知日志文件: {name}"}}
        text, offset = LogTail(path, lambda _chunk: None).read_since(since)
        blocks = parse_log_text(text, enrichers=self._log_enrichers()) if text.strip() else []
        return {"ok": True, "blocks": [b.model_dump(mode="json") for b in blocks[:50]], "next_token": offset}

    # ---- rentry share ----

    def share_text_to_rentry(self, text: str) -> dict[str, Any]:
        try:
            return {"ok": True, **share_text(text)}
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}

    def share_log_to_rentry(self, name: str) -> dict[str, Any]:
        text = self.log_files.get(name)
        if not text:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "日志为空"}}
        blocks = parse_log_text(text, enrichers=self._log_enrichers())
        lines = [f"# RimForge 日志分享：{name}", ""]
        for block in blocks[:60]:
            lines.append(f"## [{block.level}] {block.message}（×{block.count}）")
            if block.related_mods:
                lines.append(f"嫌疑模组：{', '.join(block.related_mods)}")
            if block.diagnosis:
                lines.append(f"归因：{block.diagnosis}")
            lines.append("")
        return self.share_text_to_rentry("\n".join(lines))

    # ---- instance clone / backup (RimSort 实例语义) ----

    def clone_instance(self, name: str, include_local_mods: bool = False, confirm: bool = False) -> dict[str, Any]:
        if not confirm:
            return {"ok": False, "error": {"code": "TOOL_NEEDS_CONFIRMATION", "message": "克隆需要 confirm=true"}}
        active = next((i for i in self.instances.list() if i.id == self.active_instance_id), None)
        if active is None:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "没有活动环境"}}
        slug = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in name.strip())[:40] or "clone"
        target_config = self.root / "data" / "profiles" / slug / "ModsConfig.xml"
        try:
            result = instance_ops.clone_profile_files(
                Path(active.config_path),
                target_config,
                include_local_mods=include_local_mods,
                local_mods_dir=self.paths.mods_dir if self.paths else None,
                target_mods_dir=self.paths.mods_dir if self.paths else None,
            )
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}
        try:
            created = self.instances.add(name, str(target_config))
        except ValueError as exc:
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": str(exc)}}
        return {"ok": True, "instance": created.to_public(), **result}

    def backup_data(self) -> dict[str, Any]:
        try:
            archive = instance_ops.backup_data_root(self.root)
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}
        return {"ok": True, "archive": str(archive)}

    def restore_data(self, archive_path: str, confirm: bool = False) -> dict[str, Any]:
        if not confirm:
            return {"ok": False, "error": {"code": "TOOL_NEEDS_CONFIRMATION", "message": "恢复需要 confirm=true"}}
        try:
            result = instance_ops.restore_data_root(Path(archive_path), self.root)
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}
        return {"ok": True, **result}



def _to_domain_mod(raw: dict[str, Any]) -> Mod:
    source = ModSource.CORE if raw.get("source") == "core" else ModSource(raw.get("source", "local"))
    raw_path = str(raw.get("path") or "")
    return Mod(
        package_id=raw["package_id"],
        name=raw.get("name", ""),
        author=raw.get("author", ""),
        version=raw.get("version", ""),
        description=str(raw.get("description") or ""),
        source=source,
        path=Path(raw_path) if raw_path else None,
        dependencies=list(raw.get("dependencies", [])),
        load_after=list(raw.get("load_after", [])),
        load_before=list(raw.get("load_before", [])),
        incompatible_with=list(raw.get("incompatible_with", [])),
    )


__all__ = ["Bridge", "ReadContext", "WriteContext", "register_read_tools", "register_write_tools"]

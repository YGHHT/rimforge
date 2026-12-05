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
import logging
import os
import re
import shlex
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
from ..core.platform import CREATE_NO_WINDOW
from ..core.rules import merge_rules, parse_community_rules, rules_from_mod
from ..core.rules_conflicts import detect_rule_conflicts
from ..core.sorter import (
    CANON_TIER_ZERO_ORDER,
    KNOWN_TIER_ZERO_MODS,
    build_issues_payload,
    sort_mods,
)
from ..mcp.auth import SCOPES_READ, SCOPES_READ_WRITE, KeyStore
from ..mcp.events import McpEventLog
from ..mcp.stdio_status import read_clients as read_stdio_clients
from ..mcp.stdio_status import stop_clients as stop_stdio_clients
from ..services import instance_ops
from ..services.alias_drafts import AliasDraftStore
from ..services.app_update import RELEASE_PAGE, AppUpdater
from ..services.audit import AuditStore
from ..services.collections import CollectionMod, CollectionStore
from ..services.db_builder import (
    build_from_installed,
    compare_databases,
    load_database_file,
    merge_databases,
)
from ..services.error_history import ErrorHistoryStore
from ..services.external_dbs import DATABASES, ExternalDbManager
from ..services.file_search import search_mod_content
from ..services.game_paths import GamePaths
from ..services.game_paths import detect as detect_game_paths
from ..services.git_source import GitSourceService
from ..services.groups import GroupStore
from ..services.harmony_scan import scan_mods as scan_harmony
from ..services.interlocks import InterlockStore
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
from ..services.mod_categories import CATEGORIES, classify_mods
from ..services.mod_names import ModNamesOverlay
from ..services.mods_scan import scan_mods
from ..services.multiplayer_compat import MultiplayerCompatService
from ..services.previews import find_preview_image
from ..services.profiles import InstanceStore
from ..services.rentry import share_text
from ..services.residue import scan_residue
from ..services.rules_db import RulesDbService
from ..services.saves import list_saves as list_save_files
from ..services.saves import read_save_meta
from ..services.scan_ignore import ScanIgnoreStore
from ..services.share_code import decode as decode_share_code
from ..services.share_code import encode as encode_share_code
from ..services.snapshots import SnapshotService
from ..services.steam_web import compare_updates, query_published_files
from ..services.steamcmd import SteamCmdService
from ..services.texture_conflicts import find_texture_conflicts, preview_data_url
from ..services.texture_pipeline import TexturePipeline, sanitize_options
from ..services.user_data import UserDataStore
from ..services.user_rules import UserRulesStore
from ..tools.read import ReadContext, register_read_tools
from ..tools.write import WriteContext, register_write_tools

logger = logging.getLogger(__name__)

LOG_READ_CAP = 2_000_000
PREVIEW_CACHE_LIMIT = 24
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


PATH_OVERRIDE_KEYS = ("config_path", "game_dir", "mods_dir", "workshop_dir")
GAME_EXE_NAMES = ("RimWorldWin64.exe", "RimWorld.exe", "RimWorldLinux", "RimWorldMac.app")


def _clean_overrides(overrides: dict[str, Any] | None) -> dict[str, str]:
    """Filter path overrides to the four known keys, dropping blank values."""
    return {
        key: str(value).strip()
        for key, value in (overrides or {}).items()
        if key in PATH_OVERRIDE_KEYS and isinstance(value, str) and str(value).strip()
    }


def _validate_path_overrides(clean: dict[str, str]) -> tuple[str, str] | None:
    """保存前校验(RimSort Locations 语义):不合法的路径拒绝落盘。

    硬校验只挡「路径不存在」这类手滑(错路径会静默接管环境);game_dir 缺可执行文件
    是合法形态(仅配置接入:game_dir 只用来找 Mods 目录,启动走 Steam 协议回落),
    由 apply_paths 以 warnings 提示,不拒绝。
    """
    game_dir = clean.get("game_dir")
    if game_dir and not Path(game_dir).is_dir():
        return "game_dir", "游戏目录不存在,请检查路径拼写"
    config_path = clean.get("config_path")
    if config_path and not Path(config_path).parent.is_dir():
        return "config_path", "ModsConfig.xml 所在文件夹不存在,请检查路径拼写"
    for key, label in (("mods_dir", "本地 Mods 目录"), ("workshop_dir", "创意工坊目录")):
        value = clean.get(key)
        if value and not Path(value).is_dir():
            return key, f"{label}不存在,请检查路径拼写"
    return None


def _split_launch_args(raw: str) -> list[str]:
    """RimSort run_args 语义:空格分隔,引号包裹含空格的参数;Windows 路径反斜杠不转义。"""
    if not raw.strip():
        return []
    try:
        tokens = shlex.split(raw, posix=False)
    except ValueError:
        tokens = raw.split()
    return [
        token[1:-1]
        if len(token) >= 2 and token[0] == token[-1] and token[0] in "\"'"
        else token
        for token in tokens
    ]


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
        self.game_version = ""
        self.scan_ignore = ScanIgnoreStore(self.root / "data" / "scan_ignore.json")
        self.keystore = KeyStore(self.root / "data" / "mcp_keys.json")
        # 明文副本默认不落盘(只显示一次);老用户可在 MCP 设置里显式打开
        self.keystore.keep_plaintext = bool(self.get_setting("mcp_keep_plaintext", False))
        self.mcp_events = McpEventLog()
        self.user_rules = UserRulesStore(self.root / "data" / "user_rules.json")
        self.instances = InstanceStore(self.root / "data" / "profiles.json")
        self.groups = GroupStore(self.root / "data" / "groups.json")
        self.interlocks = InterlockStore(self.root / "data" / "interlocks.json")
        self.collections = CollectionStore(self.root / "data" / "collections.json")
        self.audit = AuditStore(self.root / "data" / "mcp_audit.json")
        self.updater = AppUpdater(self.root / "data")
        self._update_installer = ""
        # 桌面壳注入 window.destroy;更新安装后用它正常退出(托盘/后台线程一并收尾)
        self.quit_callback: Any = None
        self.rules_db = RulesDbService(self.root / "data")
        self.user_data = UserDataStore(self.root / "data" / "user_data.json")
        self.error_history = ErrorHistoryStore(self.root / "data" / "logs" / "error_history.jsonl")
        self.external_dbs = ExternalDbManager(self.root / "data")
        self.mod_names_overlay = ModNamesOverlay(self.root / "data" / "mod_names_overlay.json")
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
        self.mcp_last_error = ""
        self._preview_cache: dict[str, dict[str, Any]] = {}
        self.lock = threading.RLock()
        self.scan_state = "ready"  # pending | scanning | ready
        self._write_generation = 0
        self._watch_state: dict[str, int] = {}
        # 前端最后一次载入工作区时 ModsConfig 的 mtime:外部(游戏内)改过配置后
        # 与之不等,自动排序据此把磁盘新增并进来而不是当成前端刻意停用丢弃
        self._ui_config_stamp: int | None = None
        self._bisect: dict[str, Any] | None = None
        self._harmony_report: dict[str, Any] | None = None
        self._harmony_rules: dict[str, list[ModRule]] = {}

        if self.paths is not None and self.paths.usable:
            self.mode = "real"
            self.mods_config = self.paths.config_path
            if not self.mods_config.exists():
                # 游戏已安装但从未启动：在标准位置初始化配置，默认带上官方本体/DLC
                # （tier zero 规范序 ∩ Data 目录实际存在的），游戏首次启动直接读取
                self.mods_config.parent.mkdir(parents=True, exist_ok=True)
                quick, _broken = scan_mods(
                    self.paths.game_dir / "Data" if self.paths.game_dir else None, None, None
                )
                write_mods_config(
                    self.mods_config, [pid for pid in CANON_TIER_ZERO_ORDER if pid in quick]
                )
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
                self._note_config_write()
                self._write_generation += 1
        self.save_settings({"temp_ids": []})

    # ---- settings ----

    def _read_settings(self) -> dict[str, Any]:
        try:
            payload: dict[str, Any] = json.loads(self.settings_path.read_text(encoding="utf-8"))
            return payload
        except (OSError, ValueError):
            return {}

    def _settings_for_ui(self, data: dict[str, Any]) -> dict[str, Any]:
        """UI 设置视图:叠加派生键 ``debug_unlock``(派生值不落盘)。

        调试模式入口默认隐藏;只有用户手动编辑 data/settings.json 加
        ``"debug_unlock": true``(或开发者 RIMFORGE_DEBUG=1)后才在
        设置 → 高级 显示调试卡片。该键不接受任何 UI/API 写入。
        """
        data["debug_unlock"] = bool(data.get("debug_unlock")) or _debug_forced()
        return data

    def get_settings(self) -> dict[str, Any]:
        return self._settings_for_ui(self._read_settings())

    def get_setting(self, key: str, default: Any = None) -> Any:
        return self._read_settings().get(key, default)

    def save_settings(self, payload: dict[str, Any]) -> dict[str, Any]:
        # debug_unlock 只能靠手改 settings.json:任何 UI/API 写入直接丢弃
        data = self._read_settings()
        for key, value in (payload or {}).items():
            if key == "debug_unlock":
                continue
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
        return {"ok": True, "settings": self._settings_for_ui(data)}

    # 恢复默认(RimSort Reset to Defaults 语义)只重置偏好键;路径/环境/临时清单保留,
    # 否则一次误点就要重新接入游戏、重建环境。
    RESETTABLE_KEYS = (
        "auto_scan",
        "auto_update_check",
        "sort_strategy",
        "tier_zero_extra",
        "language_packs_follow_targets",
        "debug",
        "texture_options",
        "texture_auto_before_launch",
        "multiplayer_compat_enabled",
        "locale",
        "launch_args",
        "close_to_tray",
        "mcp_http_autostart",
        "mcp_keep_plaintext",
    )

    def reset_settings(self) -> dict[str, Any]:
        """恢复默认偏好:删除 RESETTABLE_KEYS,结构配置(paths/active_instance/temp_ids)保留。"""
        was_debug = bool(self.get_setting("debug"))
        was_autostart = bool(self.get_setting("mcp_http_autostart"))
        data = self._read_settings()
        for key in self.RESETTABLE_KEYS:
            data.pop(key, None)
        self.settings_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.settings_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.settings_path)
        if was_debug:
            self._detach_debug_logs()
        if was_autostart:
            with contextlib.suppress(Exception):
                self.mcp_stop_service()
        # debug_unlock 不在 RESETTABLE_KEYS:手改文件解锁的入口不随恢复默认消失
        return {"ok": True, "settings": self._settings_for_ui(data)}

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
        logger.info(
            "调试模式%s:日志级别切为 %s,外部调试日志已%s",
            "开启" if enabled else "关闭",
            "DEBUG" if enabled else "INFO",
            "挂载" if enabled else "移除",
        )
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

    def open_devtools(self) -> dict[str, Any]:
        """调试模式下打开 WebView2 DevTools(设置 → 高级 → 「打开 DevTools」)。

        会话级:webview.start(debug=...) 随调试模式传入时 F12 原生可用;
        中途开调试的话这里运行时补开 AreDevToolsEnabled,免重启。
        非调试模式直接拒绝——DevTools 是调试内容的一部分。
        """
        if not self.get_setting("debug"):
            return {
                "ok": False,
                "error": {"code": "FORBIDDEN", "message": "先在设置 → 高级 开启调试模式"},
            }
        try:
            import webview as _webview
            from webview.platforms import winforms

            window = _webview.windows[0] if _webview.windows else None
            view = winforms.BrowserView.instances.get(window.uid) if window else None
            browser = getattr(view, "browser", None)
            if view is None or browser is None or getattr(browser, "webview", None) is None:
                return {"ok": False, "error": {"code": "NOT_FOUND", "message": "WebView2 还没就绪"}}
            feedback: dict[str, Any] = {}

            def _open() -> None:
                # CoreWebView2 只能在 UI 线程访问(属性 getter 本身就带线程检查,
                # 后台线程读它会 COM QueryInterface E_NOINTERFACE),整个操作
                # 包括读属性都必须在 Invoke 的委托里完成。
                try:
                    core = browser.webview.CoreWebView2
                    if core is None:
                        feedback["error"] = {"code": "NOT_FOUND", "message": "WebView2 还没就绪"}
                        return
                    core.Settings.AreDevToolsEnabled = True
                    core.Settings.AreBrowserAcceleratorKeysEnabled = True
                    core.OpenDevToolsWindow()
                except Exception as exc:  # UI 线程异常带回调用线程
                    feedback["error"] = {"code": "INTERNAL", "message": f"打开 DevTools 失败: {exc}"}

            # Func/Type 未被 winforms 显式导出(mypy attr-defined),但运行时确实在命名空间里
            func_type = winforms.Type  # type: ignore[attr-defined]
            func = winforms.Func  # type: ignore[attr-defined]
            view.Invoke(func[func_type](_open))
            if "error" in feedback:
                return {"ok": False, "error": feedback["error"]}
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "error": {"code": "INTERNAL", "message": f"打开 DevTools 失败: {exc}"}}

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
        """合并规则:About 原生 < 社区规则库 < 用户自定义 < Harmony 动态。

        用户自定义规则(含直接编辑 data/user_rules.json)优先级最高,覆盖规则库;
        社区库(data/dbs/community_rules/rules.json)在原生之上、用户之下。
        """
        mods = mods if mods is not None else self.domain_mods
        user = self._user_rule_lists()
        try:
            community = self.rules_db.load()
        except Exception as exc:  # 库损坏/未安装不影响排序,只跳过这一层
            logger.warning("社区规则库加载失败,本次排序忽略: %s", exc)
            community = {}
        rules: dict[str, EffectiveRules] = {}
        for pid, mod in mods.items():
            lists = [rules_from_mod(mod)]
            community_rules = community.get(pid.lower())
            if community_rules:
                lists.append(community_rules)
            if pid in user:
                lists.append(user[pid])
            if pid in self._harmony_rules:
                lists.append(self._harmony_rules[pid])
            rules[pid] = merge_rules(pid, lists)
        logger.debug(
            "规则合并:%d 个模组(About 原生 / 社区库 %d 个来源 / 用户规则 %d 个来源 / Harmony 动态 %d 个来源)",
            len(rules), len(community), len(user), len(self._harmony_rules),
        )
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

    # ---- app self-update ----

    def app_update_check(self, force: bool = False) -> dict[str, Any]:
        """检查 GitHub Releases；网络失败也返回结构化结果，前端直接展示。"""
        try:
            info = self.updater.check(force=bool(force))
        except Exception as exc:
            return {
                "ok": False,
                "error": str(exc),
                "current": __version__,
                "release_url": RELEASE_PAGE,
            }
        return {"ok": True, **info}

    def app_update_download(self) -> dict[str, Any]:
        try:
            info = self.updater.check()
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        if not info.get("is_newer"):
            return {"ok": False, "error": "already up to date"}
        asset = info.get("asset")
        if not asset or not asset.get("url"):
            return {"ok": False, "error": "release has no installer asset"}
        try:
            result = self.updater.download(asset)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        self._update_installer = str(result.get("path") or "")
        return {"ok": True, **result}

    def app_update_install(self) -> dict[str, Any]:
        path = self._update_installer
        if not path or not Path(path).exists():
            return {"ok": False, "error": "installer not downloaded"}
        try:
            self.updater.install(path)
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        threading.Thread(
            target=self._exit_for_update, name="rimforge-update-exit", daemon=True
        ).start()
        return {"ok": True, "installer": path}

    def _exit_for_update(self) -> None:
        # 给安装器一点时间接管文件句柄，再走正常关闭路径（停 MCP / 日志 tail / 托盘）
        time.sleep(1.5)
        with contextlib.suppress(Exception):
            self.shutdown()
        callback = self.quit_callback
        if callback is not None:
            with contextlib.suppress(Exception):
                callback()
            time.sleep(0.5)
        os._exit(0)

    def open_app_file(self, name: str) -> dict[str, Any]:
        """打开安装目录内的许可/声明文件；只允许白名单，不接受任意路径。"""
        files = {
            "LICENSE": self.root / "LICENSE",
            "THIRD_PARTY_NOTICES.md": self.root / "THIRD_PARTY_NOTICES.md",
        }
        target = files.get(str(name))
        if target is None or not target.exists():
            return {"ok": False, "error": "not found"}
        if sys.platform == "win32":
            # LICENSE 无扩展名，shell 关联会弹「打开方式」；记事本永远可用
            subprocess.Popen(["notepad.exe", str(target)])
        else:
            webbrowser.open(target.as_uri())
        return {"ok": True, "path": str(target)}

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

    def _config_stamp(self) -> int | None:
        """ModsConfig 当前 mtime;文件不存在返回 None。"""
        if self.mods_config is None:
            return None
        try:
            return int(self.mods_config.stat().st_mtime_ns)
        except OSError:
            return None

    def _note_config_write(self) -> None:
        """自写 ModsConfig.xml 后同步 watch 基线,避免 watch_state 把自己误报成外部变化。"""
        with contextlib.suppress(OSError):
            self._watch_state["mods_config"] = int(self.mods_config.stat().st_mtime_ns)

    def watch_state(self) -> dict[str, Any]:
        """Cheap mtime watch for external changes; the first call is a baseline."""
        if self.paths is None:
            return {"changes": []}
        targets = {
            "mods_config": self.mods_config,
            "mods": self.paths.mods_dir,
            "workshop": self.paths.workshop_dir,
        }
        # 存档目录不监视:游玩中游戏写存档(自动存档/手动保存)是常态,切回窗口
        # 就弹「存档目录有变化」纯属噪声;存档读取(list_saves/save_details)本就
        # 实时扫描,没有需要重载的基线——RimSort/RimPy 也都不监视存档
        current: dict[str, int] = {}
        for key, path in targets.items():
            if path is None:
                continue
            try:
                current[key] = int(path.stat().st_mtime_ns)
            except OSError:
                continue
        changes = [
            key for key, stamp in current.items()
            if key in self._watch_state and self._watch_state[key] != stamp
        ]
        self._watch_state = current
        return {"changes": changes}

    def apply_paths(self, overrides: dict[str, Any]) -> dict[str, Any]:
        """Persist manual path overrides and switch to them immediately."""
        clean = _clean_overrides(overrides)
        # 保存前校验:不合法路径拒绝落盘(否则错路径会静默接管环境)
        invalid = _validate_path_overrides(clean)
        if invalid is not None:
            field, message = invalid
            return {
                "ok": False,
                "error": {"code": "VALIDATION", "message": message, "field": field},
                "paths": self.path_info(),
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
        # 缺可执行文件不拒绝(仅配置接入合法),但提示启动会走 Steam 协议回落
        warnings: list[str] = []
        if paths.game_dir is not None and paths.game_exe() is None and "steamapps" not in str(paths.game_dir).lower():
            warnings.append(
                "游戏目录里没有找到 RimWorld 可执行文件"
                f"({' / '.join(GAME_EXE_NAMES)});启动游戏时会走 Steam 协议回落"
            )
        self.paths = paths
        self.mode = "real"
        self.mods_config = paths.config_path
        # 接入的配置缺失/空白时补官方默认启用(不影响已有内容)
        self._seed_tier_zero_if_fresh(str(self.mods_config))
        self.order_store = LoadOrderStore(self.mods_config)
        # 路径变了,watch 基线一并作废(同 switch_instance)
        self._watch_state = {}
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
        return {"ok": True, "paths": self.path_info(), "warnings": warnings}

    def derive_paths(self, overrides: dict[str, Any]) -> dict[str, Any]:
        """按 overrides 推导完整路径(不落盘不切换),路径页即时联动回填用。"""
        clean = _clean_overrides(overrides)
        paths = detect_game_paths(clean or None)
        if paths is None:
            return {"ok": False}
        return {
            "ok": True,
            "paths": {
                "found": paths.config_path.exists(),
                "config": str(paths.config_path),
                "game_dir": str(paths.game_dir) if paths.game_dir else "",
                "mods_dir": str(paths.mods_dir) if paths.mods_dir else "",
                "workshop_dir": str(paths.workshop_dir) if paths.workshop_dir else "",
                "game_exe": str(paths.game_exe() or ""),
            },
        }

    # ---- native dialogs / explorer ----

    def pick_folder(self) -> dict[str, Any]:
        """原生「选择目录」对话框(桌面模式;取消时 ok=False 且无 error)。"""
        return self._webview_dialog("folder")

    def pick_file(self, file_types: list[str] | None = None) -> dict[str, Any]:
        """原生「选择文件」对话框,file_types 形如 ['XML 配置 (*.xml)']。"""
        return self._webview_dialog("file", file_types)

    @staticmethod
    def _webview_dialog(kind: str, file_types: list[str] | None = None) -> dict[str, Any]:
        try:
            import webview
        except ImportError:
            return {"ok": False, "error": {"code": "NOT_AVAILABLE", "message": "对话框仅在桌面模式下可用"}}
        window = webview.windows[0] if webview.windows else None
        if window is None:
            return {"ok": False, "error": {"code": "NOT_AVAILABLE", "message": "窗口尚未就绪"}}
        if kind == "folder":
            result = window.create_file_dialog(webview.FOLDER_DIALOG)
        else:
            result = window.create_file_dialog(
                webview.OPEN_DIALOG, allow_multiple=False, file_types=tuple(file_types or ())
            )
        if not result:
            return {"ok": False}
        return {"ok": True, "path": str(result[0])}

    def open_path(self, path: str) -> dict[str, Any]:
        """在系统资源管理器中打开文件夹/文件(open_debug_folder 的通用版)。"""
        target = Path(str(path or "")).expanduser()
        if not target.exists():
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "路径不存在,可能还没生成"}}
        try:
            if sys.platform == "win32":
                os.startfile(str(target))
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(target)])
            else:
                subprocess.Popen(["xdg-open", str(target)])
        except OSError as exc:
            return {"ok": False, "error": {"code": "IO_ERROR", "message": str(exc)}}
        return {"ok": True, "path": str(target)}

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
        logger.info(
            "重扫完成:%d 个模组(损坏 %d),启用清单 %d 项,游戏版本 %s",
            len(self.mods), broken_count, len(self.active_ids), self.game_version or "未知",
        )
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
            game_version=self.game_version,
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
        with self.lock:
            self.game_version = parsed.version
        for entry in parsed.active_ids:
            pid = self._resolve_entry(entry)
            resolved.append(pid if pid else entry)
        with self.lock:
            self._set_active(resolved)
        self._ensure_officials_enabled()

    def _ensure_officials_enabled(self) -> list[str]:
        """官方本体/DLC 缺席启用清单时补回最前(tier zero 语义),其他模组不动。

        玩家拥有的 DLC 游戏启动总会带回启用状态,ModsConfig 里缺席只是过渡态;
        这里补齐并写回,让 RimForge 与游戏所见一致。原版模组列表里官方内容本来
        就不可停用。空启用清单不补(调试环境/刻意清空的空状态);Harmony 等第三方
        前置不在此列——那是模组,用户可以有意停用。
        """
        with self.lock:
            if not self.active_ids:
                return []
            known = self.mods
            optout = set(self._officials_optout())
            missing = [
                pid
                for pid in CANON_TIER_ZERO_ORDER
                if pid.startswith("ludeon.")
                and pid in known
                and pid not in self.active_ids
                and pid not in optout
            ]
            if not missing:
                return []
            self._set_active([*missing, *self.active_ids])
        # 用户重新启用的豁免项(如经差异面板回车启用)自动移出豁免表
        stale = [pid for pid in optout if pid in self.active_ids]
        if stale:
            self._set_officials_optout([pid for pid in optout if pid not in stale])
        try:
            if self.order_store is not None:
                self.order_store.write(self.active_ids)
            self._note_config_write()
        except Exception:
            logger.debug("官方模组回填写盘失败", exc_info=True)
        return missing

    # ---- 官方 DLC 豁免表(用户可以只玩 本体+任意 DLC 子集) ----

    def _officials_optout_key(self) -> str:
        """豁免按环境(ModConfig 路径)隔离:同一台机器不同环境可有不同 DLC 组合。"""
        return os.path.normcase(str(Path(self.mods_config).resolve()))

    def _officials_optout(self) -> list[str]:
        data = self.get_setting("officials_optout")
        if not isinstance(data, dict):
            return []
        value = data.get(self._officials_optout_key())
        return [str(pid) for pid in value] if isinstance(value, list) else []

    def _set_officials_optout(self, pids: list[str]) -> None:
        data = self.get_setting("officials_optout")
        data = dict(data) if isinstance(data, dict) else {}
        key = self._officials_optout_key()
        if pids:
            data[key] = sorted(set(pids))
        else:
            data.pop(key, None)
        self.save_settings({"officials_optout": data})

    def _record_officials_optout(self) -> None:
        """用户保存动作后同步豁免表:保存清单里缺的已安装官方模组 = 有意停用;
        重新启用的自动移出豁免。只在真正的用户保存(排序/导入/计划/恢复)时调用。"""
        known = self.mods
        missing = [
            pid
            for pid in CANON_TIER_ZERO_ORDER
            if pid.startswith("ludeon.") and pid in known and pid not in self.active_ids
        ]
        self._set_officials_optout(missing)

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
                creationflags=CREATE_NO_WINDOW,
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
            "game_version": self.game_version,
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
        # 启动前自动补齐贴图输出(可选开关;同步执行完再启动,避免游戏读文件时 todds 同时写)
        texture_run = self._texture_auto_before_launch()
        if exe is None:
            # RimSort 语义:直启不可用时回落 Steam 协议(steam://rungameid/294100),
            # Steam 接管启动(DRM 校验/云存档/覆盖层都正常);仅判定为 Steam 安装才走此路
            if self.paths.game_dir is not None and "steamapps" in str(self.paths.game_dir).lower():
                self._open_steam_protocol("steam://rungameid/294100")
                result: dict[str, Any] = {
                    "ok": True,
                    "method": "steam_protocol",
                    "message": "未找到游戏可执行文件,已通过 Steam 协议启动",
                }
            else:
                return {
                    "ok": False,
                    "error": {"code": "NOT_FOUND", "message": "未找到游戏可执行文件(RimWorldWin64.exe / RimWorld.exe)"},
                }
        else:
            # RimSort Game Launch 语义:附加启动参数(设置页可配,空格分隔,引号包路径)
            args = _split_launch_args(str(self.get_setting("launch_args") or ""))
            subprocess.Popen([str(exe), *args], cwd=str(self.paths.game_dir))
            result = {"ok": True, "exe": str(exe), "args": args}
        if texture_run is not None:
            result["texture_run"] = {
                "status": texture_run.get("status"),
                "message": texture_run.get("message"),
            }
        return result

    @staticmethod
    def _open_steam_protocol(uri: str) -> None:
        """打开 steam:// 协议 URI(Windows 走系统关联;其余平台交给 open/xdg-open)。"""
        if sys.platform == "win32":
            os.startfile(uri)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", uri])
        else:
            subprocess.Popen(["xdg-open", uri])

    # ---- sorting page ----

    def _workspace_mod(
        self, pid: str, raw: dict[str, Any], acf: dict[str, dict[str, str]]
    ) -> dict[str, Any]:
        source = str(raw.get("source") or "local")
        path = str(raw.get("path") or "")
        workshop_id = str(raw.get("workshop_id") or "")
        if not workshop_id and source == "workshop" and path:
            candidate = Path(path).name
            if candidate.isdigit():
                workshop_id = candidate
        meta = acf.get(workshop_id, {})
        return {
            "packageId": pid,
            "name": raw.get("name", pid),
            "author": raw.get("author", ""),
            "version": raw.get("version", ""),
            "description": raw.get("description", ""),
            "source": source,
            "path": path,
            "previewPath": raw.get("preview_path", ""),
            "workshopId": workshop_id,
            "size": int(meta.get("size") or raw.get("size") or 0),
            "updatedAt": int(meta.get("timeupdated") or raw.get("updated_at") or 0),
            "dependencies": raw.get("dependencies", []),
            "dependencyDetails": raw.get("dependency_details", {}),
            "loadAfter": raw.get("load_after", []),
            "loadBefore": raw.get("load_before", []),
            "incompatibleWith": raw.get("incompatible_with", []),
        }

    def get_workspace(self) -> dict[str, Any]:
        from ..core.tokens import to_token

        # 前端此刻看到的就是磁盘这份配置:记下 mtime 当作"前端载入基线",
        # 之后 ModsConfig 被外部改动,自动排序据此识别外部新增
        self._ui_config_stamp = self._config_stamp()
        logger.debug("ModsConfig 载入基线 mtime_ns=%s(外部改动据此在自动排序时并入)", self._ui_config_stamp)

        acf = (
            _parse_workshop_acf(self.paths.workshop_dir)
            if self.paths is not None and self.paths.workshop_dir is not None
            else {}
        )
        items: list[dict[str, Any]] = []
        with self.lock:
            for index, pid in enumerate(self.active_ids):
                mod = self.mods.get(pid) or {}
                payload = self._workspace_mod(pid, mod, acf)
                payload["position"] = index + 1
                payload["token"] = to_token(pid, mod.get("source", "local"))
                payload["errorCount"] = 0
                payload["warningCount"] = 0
                items.append(payload)
        return {"items": items, "count": len(items)}

    def get_inactive_mods(self) -> dict[str, Any]:
        """Installed mods that are not in the active list."""
        acf = (
            _parse_workshop_acf(self.paths.workshop_dir)
            if self.paths is not None and self.paths.workshop_dir is not None
            else {}
        )
        with self.lock:
            active = set(self.active_ids)
            items = [
                self._workspace_mod(pid, raw, acf)
                for pid, raw in sorted(self.mods.items())
                if pid not in active
            ]
        return {"items": items, "count": len(items)}

    def mod_categories(self) -> dict[str, Any]:
        """Best-effort categories from the files a mod ships."""
        with self.lock:
            mods = dict(self.domain_mods)
        values = classify_mods(mods)
        return {
            "items": [
                {
                    "package_id": pid,
                    "category": category,
                    "label": CATEGORIES.get(category, category),
                }
                for pid, category in values.items()
            ],
            "categories": CATEGORIES,
        }

    def _apply_harmony_rules(self) -> int:
        report = self._harmony_report or {}
        rules: dict[str, list[ModRule]] = {}
        for item in report.get("rules", []):
            rules.setdefault(item["package_id"], []).append(
                ModRule(
                    target_id=item["target_id"],
                    rule_type=RuleType.LOAD_AFTER,
                    source=RuleSource.DYNAMIC,
                    comment=item.get("reason", ""),
                )
            )
        self._harmony_rules = rules
        return sum(len(items) for items in rules.values())

    def harmony_scan(self, apply_rules: bool = False) -> dict[str, Any]:
        """Read Harmony patch targets from active mod DLLs (read-only)."""
        with self.lock:
            active = {pid: self.domain_mods[pid] for pid in self.active_ids if pid in self.domain_mods}
        report = scan_harmony(active)
        self._harmony_report = report
        if apply_rules and report.get("ok"):
            report["applied"] = self._apply_harmony_rules()
        else:
            report["applied"] = 0
        report["patch_count"] = len(report.get("patches", []))
        return report

    def harmony_apply_rules(self) -> dict[str, Any]:
        if not self._harmony_report:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "先扫描一次 Harmony 补丁"}}
        applied = self._apply_harmony_rules()
        return {"ok": True, "applied": applied}

    def harmony_clear_rules(self) -> dict[str, Any]:
        self._harmony_rules = {}
        return {"ok": True}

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

    def auto_sort(self, current_ids: list[str] | None = None) -> dict[str, Any]:
        """按规则排序;current_ids 传前端实时启用清单(拖动/启用还没落盘,前端是真相源)。

        不传(旧调用方/MCP)则退回磁盘配置里的 active_ids。只接受已扫描的 pid,
        防跨进程脏数据混进排序。
        """
        with self.lock:
            wanted = (
                [pid for pid in current_ids if pid in self.domain_mods]
                if current_ids
                else list(self.active_ids)
            )
            # 外部修改合并:ModsConfig 在前端上次载入后被人改过(游戏内启用依赖后保存),
            # 磁盘上启用的、前端清单里没有的 pid 是外部新增,并入排序而不是丢弃;
            # 配置没被外部动过 → 前端刻意停用的,按前端真相源保持丢弃
            external_merged: list[str] = []
            if (
                current_ids is not None
                and self._ui_config_stamp is not None
                and self._ui_config_stamp != self._config_stamp()
            ):
                try:
                    disk_ids = read_mods_config(self.mods_config).active_ids
                except Exception:
                    disk_ids = []
                external_merged = [
                    pid for pid in disk_ids if pid not in wanted and pid in self.domain_mods
                ]
                if external_merged:
                    wanted = [*wanted, *external_merged]
                    logger.warning(
                        "自动排序:ModsConfig 被外部修改过,并入外部启用的 %d 个模组: %s",
                        len(external_merged), external_merged,
                    )
                else:
                    logger.debug("自动排序:ModsConfig 被外部改过但磁盘无前端缺失项,不并入")
            elif current_ids is not None:
                logger.debug("自动排序:ModsConfig 基线未变或未记录,按前端清单排序(磁盘不并入)")
            active_mods = {pid: self.domain_mods[pid] for pid in wanted}
            rules = self._merged_rules(active_mods)
            chains = self.interlocks.chains()
        strategy = str(self.get_setting("sort_strategy", "weighted-topological"))
        if current_ids is not None:
            logger.info(
                "自动排序开始:前端实时清单 %d 项(磁盘配置 %d 项,含未落盘改动),策略 %s",
                len(wanted), len(self.active_ids), strategy,
            )
            if len(wanted) != len(current_ids):
                logger.warning(
                    "自动排序:前端清单 %d 项里 %d 个 pid 未扫描到,已被忽略",
                    len(current_ids), len(current_ids) - len(wanted),
                )
        else:
            logger.info("自动排序开始:磁盘配置 %d 项,策略 %s", len(wanted), strategy)
        result = sort_mods(
            active_mods,
            rules,
            strategy=strategy,
            tier_zero_extra=self._tier_zero_extra(),
            interlocks=chains,
        )
        payload = build_issues_payload(result)
        payload["before"] = wanted
        payload["external_merged"] = external_merged
        # 语言包贴边 (RimCrow language_packs_follow_targets 语义,设置默认关)
        if self.get_setting("language_packs_follow_targets"):
            order, moved = self._tighten_with_language_packs(result.sorted_ids)
            if moved:
                payload["sorted_ids"] = order
                payload["language_packs_moved"] = moved
        logger.info(
            "自动排序完成:%d 项,破环 %d 次,顺序%s%s",
            len(payload["sorted_ids"]),
            len(payload.get("warnings", [])),
            "有变化" if payload["sorted_ids"] != list(wanted) else "未变化",
            f",语言包贴边 {len(payload.get('language_packs_moved', []))} 个"
            if payload.get("language_packs_moved")
            else "",
        )
        logger.debug("自动排序前序: %s", wanted)
        logger.debug("自动排序后序: %s", payload["sorted_ids"])
        return payload

    def check_missing_dependencies(self, current_ids: list[str] | None = None) -> dict[str, Any]:
        """自动排序前的补货检查(RimSort Dependency Manager 语义):启用区声明了
        硬依赖,但依赖未启用/未安装的清单。

        current_ids 传前端实时启用清单——弹窗补过的货只在前端,没落盘,不传的话
        同一批依赖会被反复报"未启用"。不传(旧调用方)退回磁盘配置状态。
        只看 About.xml 的 ``modDependencies``——loadAfter 是软提示,缺了不拦路。
        未启用项给出传递闭包(依赖自己还依赖的也列出来),勾一个 = 补一串;
        未安装项附声明里的工坊链接,方便手动补货。两者都空时前端静默跳过。
        """
        with self.lock:
            live = current_ids if current_ids else self.active_ids
            active = set(live)
            pool = self.domain_mods
            logger.info(
                "排序前补货检查:清单来源=%s,启用 %d 项",
                "前端实时" if current_ids is not None else "磁盘配置",
                len(active),
            )
            # 闭包:从启用区沿硬依赖走;池里没有元数据的(未安装)无信息可展开,止步
            missing: set[str] = set()
            queue = [pid for pid in live if pid in pool]
            while queue:
                mod = pool[queue.pop()]
                for dep in mod.dependencies:
                    if dep in active or dep in missing:
                        continue
                    missing.add(dep)
                    if dep in pool:
                        queue.append(dep)
            if not missing:
                logger.info("排序前补货检查结果:硬依赖齐全,无需补货")
                return {"ok": True, "inactive": [], "uninstalled": []}
            # 反查:闭包成员(已启用 + 待补)里谁声明了它,弹窗解释"为什么列这一项"
            referencers = active | {pid for pid in missing if pid in pool}
            required_by: dict[str, set[str]] = {}
            for ref in referencers:
                for dep in pool[ref].dependencies:
                    if dep in missing:
                        required_by.setdefault(dep, set()).add(ref)
            inactive_rows: list[dict[str, Any]] = []
            uninstalled_rows: list[dict[str, Any]] = []
            for pid in sorted(missing):
                refs = sorted(required_by.get(pid, ()))
                if pid in pool:
                    inactive_rows.append(
                        {
                            "package_id": pid,
                            "name": pool[pid].name,
                            "source": pool[pid].source.value,
                            "required_by": refs,
                        }
                    )
                else:
                    # 未安装:名字与链接取声明方写的 displayName/steamWorkshopUrl
                    detail: dict[str, str] = {}
                    for ref in refs:
                        detail = pool[ref].dependency_details.get(pid, {})
                        if detail:
                            break
                    uninstalled_rows.append(
                        {
                            "package_id": pid,
                            "name": detail.get("name") or pid,
                            "url": detail.get("url", ""),
                            "required_by": refs,
                        }
                    )
            logger.info(
                "排序前补货检查结果:缺依赖 未启用 %d 个 / 未安装 %d 个",
                len(inactive_rows), len(uninstalled_rows),
            )
            logger.debug(
                "补货检查明细:未启用=%s 未安装=%s",
                [row["package_id"] for row in inactive_rows],
                [row["package_id"] for row in uninstalled_rows],
            )
            return {"ok": True, "inactive": inactive_rows, "uninstalled": uninstalled_rows}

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
        # 清单与磁盘一致 → no-op:不写盘、不建快照。连点保存不再堆重复快照把
        # 真正有价值的旧快照挤出环形保留(14 天/20 份);「写前强制留底」语义
        # 只在真有写入时成立——没有写入,就没有需要回滚的状态变化
        try:
            current = read_mods_config(self.mods_config).active_ids
        except RimForgeError:
            current = []
        if [pid.lower() for pid in sorted_ids] == current:
            logger.info("保存跳过:启用清单与磁盘一致(%d 项),不写盘也不建快照", len(sorted_ids))
            return {"ok": True, "unchanged": True}
        snapshot = self.snapshots.create(self.mods_config, reason="apply_sort", source="ui")
        self.order_store.write(sorted_ids)
        self._note_config_write()
        # 刚写盘的是自己,不是外部改动:同步前端基线,下次自动排序不做误并入检查
        self._ui_config_stamp = self._config_stamp()
        with self.lock:
            self._write_generation += 1
            self._set_active(sorted_ids)
        self._record_officials_optout()
        logger.info(
            "保存启用清单:%d 项写入 ModsConfig,快照 %s,后端启用清单已同步",
            len(sorted_ids), snapshot.snapshot_id,
        )
        logger.debug("保存后启用清单: %s", sorted_ids)
        return {"ok": True, "snapshot_id": snapshot.snapshot_id}

    def get_issues(self, current_ids: list[str] | None = None) -> list[dict[str, Any]]:
        """诊断;current_ids 传前端实时清单(拖动/补货启用还没落盘,前端是真相源)。

        不传则诊断磁盘配置——但用户屏幕上是前端实时清单,两份清单不一致时,
        诊断报的就是幻影错误(拖出 Harmony 却全员报"缺少前置 Harmony"那类)。
        """
        with self.lock:
            live = current_ids if current_ids else self.active_ids
            rules = self._merged_rules()
            # 无版本警告库(ModIdsToFix 语义):命中包不再报 version_unsupported
            try:
                version_ignore = frozenset(self.external_dbs.get("no_version_warning").load())
            except RimForgeError:
                version_ignore = frozenset()
            issues = diagnose_load_order(live, self.domain_mods, rules, self.game_version, version_ignore)
        logger.info(
            "诊断完成:清单来源=%s,%d 项,错误 %d / 警告 %d",
            "前端实时" if current_ids is not None else "磁盘配置",
            len(live),
            sum(1 for issue in issues if issue.severity == "error"),
            sum(1 for issue in issues if issue.severity == "warning"),
        )
        return [issue.model_dump(mode="json") for issue in issues]

    # ---- deeplink (rimforge:// 协作,SJMCL 语义) ----

    def take_deeplink(self) -> dict[str, Any]:
        """UI 轮询取走待消费的 deeplink;读后即删,返回解析结果。"""
        from ..services import deeplink as deeplink_mod

        url = deeplink_mod.take_pending(self.root / "data")
        parsed = deeplink_mod.parse(url) if url else None
        return {"ok": True, "url": url, "parsed": parsed}

    # ---- 实例资源总览 (SJMC 实例管理语义) ----

    def resource_overview(self) -> dict[str, Any]:
        """实例资源总览:存档 / 备份 / 导出 / 日志 / 模组 / 数据库的一次性盘点。"""

        def _dir_size(path: Path | None) -> tuple[int, int]:
            if path is None or not path.exists():
                return 0, 0
            files = 0
            total = 0
            try:
                for item in path.rglob("*"):
                    if item.is_file():
                        files += 1
                        total += item.stat().st_size
            except OSError:
                pass
            return files, total

        saves_dir = self.paths.saves_dir if self.paths else None
        save_files: list[dict[str, Any]] = []
        try:
            save_files = list_save_files(saves_dir, limit=200) if saves_dir else []
        except RimForgeError:
            save_files = []
        saves_count, saves_bytes = _dir_size(saves_dir)

        backups_dir = self.root / "data" / "backups"
        backups_count, backups_bytes = _dir_size(backups_dir)
        exports_count, exports_bytes = _dir_size(self.root / "data" / "exports")
        logs_count, logs_bytes = _dir_size(self.root / "data" / "logs")

        with self.lock:
            active_count = len(self.active_ids)
            # 未扫描时 mods 为空,停用数不可为负(显示防御)
            inactive_count = max(0, len(self.mods) - active_count)
            broken_count = len(self.broken_mods)
            game_version = self.game_version
        databases = self.external_dbs.status_all()
        rules_status = self.rules_db.status().to_public()

        return {
            "ok": True,
            "game_version": game_version,
            "mods": {
                "active": active_count,
                "inactive": inactive_count,
                "broken": broken_count,
            },
            "saves": {
                "count": saves_count,
                "bytes": saves_bytes,
                "latest": save_files[0] if save_files else None,
            },
            "backups": {"count": backups_count, "bytes": backups_bytes},
            "exports": {"count": exports_count, "bytes": exports_bytes},
            "logs": {"count": logs_count, "bytes": logs_bytes},
            "databases": {
                "installed": sum(1 for row in databases if row["installed"]) + (1 if rules_status["installed"] else 0),
                "total": len(databases) + 1,
                "rules_entries": rules_status["entry_count"],
            },
        }

    # ---- diagnostics page ----

    # ---- saves ----

    def _save_dirs(self) -> list[Path]:
        dirs: list[Path] = []
        if self.paths is not None:
            dirs.append(self.paths.saves_dir)
        profile = Path(os.environ.get("USERPROFILE", str(Path.home())))
        local_low = profile / "AppData" / "LocalLow" / "Ludeon Studios"
        if local_low.exists():
            dirs.extend(local_low.glob("RimWorld*/Saves"))
        if sys.platform == "darwin":
            dirs.append(Path.home() / "Library" / "Application Support" / "RimWorld" / "Saves")
        elif sys.platform.startswith("linux"):
            dirs.append(
                Path.home()
                / ".config"
                / "unity3d"
                / "Ludeon Studios"
                / "RimWorld by Ludeon Studios"
                / "Saves"
            )
        seen: set[str] = set()
        unique: list[Path] = []
        for item in dirs:
            key = str(item).lower()
            if key not in seen:
                seen.add(key)
                unique.append(item)
        return unique

    def _save_path(self, path: str) -> Path | None:
        candidate = Path(path).resolve()
        if candidate.suffix.lower() != ".rws" or not candidate.exists():
            return None
        if any(candidate.is_relative_to(folder.resolve()) for folder in self._save_dirs()):
            return candidate
        return None

    def list_saves(self) -> dict[str, Any]:
        dirs = self._save_dirs()
        saves_dir = next((folder for folder in dirs if folder.exists()), dirs[0] if dirs else Path())
        return {"items": list_save_files(saves_dir), "path": str(saves_dir)}

    def save_details(self, path: str) -> dict[str, Any]:
        candidate = self._save_path(path)
        if candidate is None:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "存档不存在或不在 Saves 目录"}}
        raw = read_save_meta(candidate)
        ids = [str(item) for item in raw["mod_ids"]]
        resolved: list[str] = []
        unknown: list[str] = []
        for entry in ids:
            pid = self._resolve_entry(entry)
            if pid and pid not in resolved:
                resolved.append(pid)
            elif not pid and entry not in unknown:
                unknown.append(entry)
        with self.lock:
            active = set(self.active_ids)
        return {
            "ok": True,
            "name": candidate.stem,
            "path": str(candidate),
            "game_version": raw["game_version"],
            "mod_ids": ids,
            "mod_names": raw["mod_names"],
            "resolved": resolved,
            "unknown": unknown,
            "inactive": [pid for pid in resolved if pid not in active],
        }

    def apply_save_order(self, path: str) -> dict[str, Any]:
        details = self.save_details(path)
        if not details.get("ok"):
            return details
        resolved = [str(pid) for pid in details["resolved"]]
        if not resolved:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "这个存档没有可识别的已装模组"}}
        if self.order_store is None or self.snapshots is None:
            return {"ok": False, "error": {"code": "IO_ERROR", "message": "no ModsConfig.xml available"}}
        snapshot = self.snapshots.create(
            self.mods_config, reason=f"save_order:{details['name']}", source="ui"
        )
        self.order_store.write(resolved)
        self._note_config_write()
        with self.lock:
            self._write_generation += 1
            self._set_active(resolved)
        return {
            "ok": True,
            "applied": len(resolved),
            "unknown": details["unknown"],
            "snapshot_id": snapshot.snapshot_id,
        }

    # ---- bisect (二分找坏模组) ----

    def _bisect_public(self, found: str | None = None) -> dict[str, Any]:
        session = self._bisect or {}
        candidates = list(session.get("candidates") or [])
        disabled = list(session.get("disabled") or [])
        return {
            "ok": True,
            "round": int(session.get("round") or 0),
            "candidates": candidates,
            "disabled": disabled,
            "remaining": len(candidates),
            "active_count": len(self.active_ids),
            "found": found,
        }

    def _bisect_apply(self) -> dict[str, Any]:
        session = self._bisect
        if session is None or self.order_store is None:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "没有进行中的二分"}}
        candidates = list(session["candidates"])
        half = candidates[: (len(candidates) + 1) // 2]
        disabled = set(half)
        new_active = [pid for pid in session["original"] if pid not in disabled]
        self.order_store.write(new_active)
        self._note_config_write()
        with self.lock:
            self._write_generation += 1
            self._set_active(new_active)
        session["disabled"] = half
        session["round"] = int(session.get("round") or 0) + 1
        return self._bisect_public()

    def _bisect_restore(self) -> None:
        session = self._bisect
        if session is None:
            return
        original = [str(pid) for pid in session.get("original") or []]
        if self.order_store is not None:
            self.order_store.write(original)
            self._note_config_write()
            with self.lock:
                self._write_generation += 1
                self._set_active(original)
        self._bisect = None

    def bisect_start(self) -> dict[str, Any]:
        if self.order_store is None or self.snapshots is None:
            return {"ok": False, "error": {"code": "IO_ERROR", "message": "no ModsConfig.xml available"}}
        if self._bisect is not None:
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": "已有进行中的二分，先取消"}}
        with self.lock:
            active = list(self.active_ids)
        candidates = [
            pid for pid in active
            if pid not in KNOWN_TIER_ZERO_MODS and not pid.startswith("ludeon.")
        ]
        if len(candidates) < 2:
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": "启用列表里可二分的模组不足 2 个"}}
        snapshot = self.snapshots.create(self.mods_config, reason="bisect_start", source="ui")
        self._bisect = {
            "original": active,
            "candidates": candidates,
            "disabled": [],
            "round": 0,
            "snapshot_id": snapshot.snapshot_id,
        }
        payload = self._bisect_apply()
        payload["snapshot_id"] = snapshot.snapshot_id
        return payload

    def bisect_step(self, still_broken: bool) -> dict[str, Any]:
        session = self._bisect
        if session is None:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "没有进行中的二分"}}
        candidates = list(session["candidates"])
        disabled = set(session.get("disabled") or [])
        if still_broken:
            candidates = [pid for pid in candidates if pid in disabled]
        else:
            candidates = [pid for pid in candidates if pid not in disabled]
        session["candidates"] = candidates
        if len(candidates) == 1:
            found = candidates[0]
            self._bisect_restore()
            return {"ok": True, "found": found, "restored": True, "remaining": 1}
        if not candidates:
            self._bisect_restore()
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "二分没有收敛（报告互相矛盾）"}, "restored": True}
        return self._bisect_apply()

    def bisect_cancel(self) -> dict[str, Any]:
        self._bisect_restore()
        return {"ok": True, "restored": True}

    def bisect_status(self) -> dict[str, Any]:
        if self._bisect is None:
            return {"ok": True, "active": False}
        payload = self._bisect_public()
        payload["active"] = True
        return payload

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
        self._note_config_write()
        parsed = read_mods_config(self.mods_config)
        self._set_active(parsed.active_ids)
        self._record_officials_optout()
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
            self._note_config_write()
            # 内存态同步:UI 各处(activeMods/徽标)立即反映新顺序
            parsed = read_mods_config(self.mods_config)
            self._set_active(parsed.active_ids)
            self._record_officials_optout()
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

    def _default_active_ids(self) -> list[str]:
        """新环境默认启用清单：tier zero 规范序（Prepatcher/Harmony/官方本体/DLC）∩ 已安装。

        扫描还没就绪时兜底直扫游戏 Data 目录——官方 About.xml 只有几份，开销可忽略，
        保证「游戏装了但后台扫描没跑完」时新建环境也带 Core+DLC。
        """
        known = self.mods
        if "ludeon.rimworld" not in known and self.paths is not None and self.paths.game_dir:
            known, _broken = scan_mods(self.paths.game_dir / "Data", None, None)
        return [pid for pid in CANON_TIER_ZERO_ORDER if pid in known]

    def _seed_tier_zero_if_fresh(self, config_path: str) -> None:
        """环境接入时给「空白配置」补官方默认启用（tier zero ∩ 已安装）。

        只在两种情况下写入：文件不存在，或存在但启用清单为空——空清单里没有任何
        「其他模组」可被影响；已有内容的配置一律不碰（不影响用户自己的排序）。
        调试环境（data/ModsConfig.xml）是刻意的空状态，永不播种。
        """
        try:
            path = Path(config_path)
            if path.resolve() == (self.root / "data" / "ModsConfig.xml").resolve():
                return  # 调试环境：空状态是功能，不是缺失
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                write_mods_config(path, self._default_active_ids())
                logger.info("新配置已带官方默认启用: %s", path)
                return
            parsed = read_mods_config(path)
            if not parsed.active_ids:
                write_mods_config(path, self._default_active_ids())
                logger.info("空白配置已补官方默认启用: %s", path)
        except Exception:
            logger.debug("tier zero 播种跳过: %s", config_path, exc_info=True)

    def list_instances(self) -> dict[str, Any]:
        return {
            "items": [instance.to_public() for instance in self.instances.list()],
            "active_id": self.active_instance_id,
        }

    def create_instance(self, name: str, config_path: str) -> dict[str, Any]:
        clean_path = config_path.strip()
        if not clean_path:
            # 未填写路径：在 RimForge 数据目录生成一份独立的配置（便携语义），
            # 默认启用 tier zero 规范序里实际已安装的（Prepatcher/Harmony/官方本体/DLC）
            slug = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in name.strip())[:40] or "env"
            clean_path = str(self.root / "data" / "profiles" / slug / "ModsConfig.xml")
        # 缺失/空白的配置补官方默认启用;已有内容的配置不碰
        self._seed_tier_zero_if_fresh(clean_path)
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
        # 缺失/空白的配置补官方默认启用(tier zero);调试环境刻意为空,helper 会跳过
        self._seed_tier_zero_if_fresh(str(config))
        if not config.exists():
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": f"ModsConfig.xml 不存在: {instance.config_path}"}}
        self.mods_config = config
        self.order_store = LoadOrderStore(config)
        # 新环境是不同的文件:重置 watch 基线,否则下次轮询把旧基线当"外部变化"误报
        self._watch_state = {}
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

    # ---- interlocks (联锁) ----

    @staticmethod
    def _mod_identity(raw: dict[str, Any]) -> str:
        """来源指纹:工坊按工坊目录 id,本地按路径。同 pid 换作者/换来源时用它识别。"""
        source = str(raw.get("source") or "local")
        path = str(raw.get("path") or "")
        pid = str(raw.get("package_id") or "")
        if source == "workshop":
            folder = Path(path).name if path else ""
            return f"workshop:{folder or path or pid}"
        if source == "local":
            return f"local:{(path or pid).lower()}"
        return f"{source}:{pid}"

    def list_interlocks(self) -> dict[str, Any]:
        """联锁列表附带成员状态:已安装 / 缺失(被卸载) / 换源(同 pid 来源变了)。

        缺失不自动删除(临时退订后重装能按原链回归);排序/拖拽本来就只按现存
        模组计算。换源指同名不同作者复用同一 packageId(续作/搬运)或本地包换了
        路径——游戏只认 pid,UI 必须让用户看见身份已经换了,再决定确认还是拆组。
        """
        items = self.interlocks.list()
        with self.lock:
            raws = dict(self.mods)
        known = set(raws)
        payload: list[dict[str, Any]] = []
        for item in items:
            # 老版本建的联锁没有来源指纹:首次读取时把当前来源当基线补上,
            # 否则换源检测对存量链条永远不生效。只补能对上的成员。
            if known and not item.sources:
                current = {pid: self._mod_identity(raws[pid]) for pid in item.chain if pid in raws}
                if current:
                    item = self.interlocks.set_sources(item.id, current) or item
                    logger.debug("联锁「%s」来源指纹已补基线(%d 项)", item.name, len(current))
            public = item.to_public()
            # 尚未扫描到任何模组时无法判断缺失,不要把整条链误报成失效
            missing = [pid for pid in item.chain if pid not in known] if known else []
            replaced: list[dict[str, str]] = []
            if known:
                for pid in item.chain:
                    raw = raws.get(pid)
                    if raw is None:
                        continue
                    stored = item.sources.get(pid)
                    current = self._mod_identity(raw)
                    if stored and stored != current:
                        replaced.append({"package_id": pid, "from": stored, "to": current})
            public["missing"] = missing
            public["replaced"] = replaced
            public["installed_count"] = len(item.chain) - len(missing)
            payload.append(public)
        return {"items": payload}

    def create_interlock(self, name: str, chain: list[str]) -> dict[str, Any]:
        with self.lock:
            sources: dict[str, str] = {}
            for entry in chain:
                pid = str(entry).strip().lower()
                raw = self.mods.get(pid)
                if raw is not None:
                    sources[pid] = self._mod_identity(raw)
        try:
            item = self.interlocks.create(name, list(chain), sources)
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}
        return {"ok": True, "interlock": item.to_public()}

    def accept_interlock_sources(self, interlock_id: str) -> dict[str, Any]:
        """确认换源:把链内成员的来源指纹更新为当前扫描值,之后不再报「换源」。"""
        item = next((entry for entry in self.interlocks.list() if entry.id == interlock_id), None)
        if item is None:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "联锁不存在"}}
        with self.lock:
            sources = {
                pid: self._mod_identity(self.mods[pid])
                for pid in item.chain
                if pid in self.mods
            }
        updated = self.interlocks.set_sources(interlock_id, sources)
        logger.info("联锁「%s」来源指纹已更新(%d 项)", item.name, len(sources))
        return {
            "ok": True,
            "accepted": len(sources),
            "interlock": updated.to_public() if updated is not None else None,
        }

    def prune_interlock(self, interlock_id: str) -> dict[str, Any]:
        """把已卸载的成员移出联锁;剩余不足 2 项时整组删除(单项联锁没有意义)。"""
        item = next((entry for entry in self.interlocks.list() if entry.id == interlock_id), None)
        if item is None:
            return {"ok": False, "error": {"code": "NOT_FOUND", "message": "联锁不存在"}}
        with self.lock:
            known = set(self.domain_mods)
        if not known:
            return {
                "ok": False,
                "error": {"code": "INVALID_ARGUMENT", "message": "尚未扫描到模组,暂不能清理"},
            }
        kept = [pid for pid in item.chain if pid in known]
        dropped = [pid for pid in item.chain if pid not in known]
        if not dropped:
            return {"ok": True, "dropped": [], "removed": False, "interlock": item.to_public()}
        if len(kept) < 2:
            self.interlocks.remove(interlock_id)
            logger.info("清理联锁「%s」:剔除 %d 个失效成员后不足 2 项,整组删除", item.name, len(dropped))
            return {"ok": True, "dropped": dropped, "removed": True, "interlock": None}
        updated = self.interlocks.update_chain(interlock_id, kept)
        logger.info("清理联锁「%s」:剔除失效成员 %s", item.name, dropped)
        return {
            "ok": True,
            "dropped": dropped,
            "removed": False,
            "interlock": updated.to_public() if updated is not None else None,
        }

    def delete_interlock(self, interlock_id: str) -> dict[str, Any]:
        return {"ok": self.interlocks.remove(interlock_id)}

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

    def audit_hook(
        self,
        tool: str,
        key: str,
        started: float,
        ok: bool,
        error: str = "",
        args: dict[str, Any] | None = None,
    ) -> None:
        with contextlib.suppress(OSError):
            self.audit.record(tool, key, started, ok, error, args)

    def mcp_get_audit(self, limit: int = 20, query: str = "") -> dict[str, Any]:
        return {"items": self.audit.search(limit, query)}

    def mcp_tool_catalog(self) -> dict[str, Any]:
        """Permission map for the UI: every MCP tool grouped by its highest scope.

        Read-only tools -> ``read``; draft submitters -> ``write``; nothing uses
        ``admin`` today (apply/rollback live in the UI bridge), but the bucket is
        surfaced so the boundary is visible instead of implicit.
        """
        registry = self.build_live_registry()
        tiers: dict[str, list[dict[str, Any]]] = {"read": [], "write": [], "admin": []}
        for spec in registry.list():
            tiers[spec.tier.value].append(
                {
                    "name": spec.name,
                    "description": spec.description,
                    "read_only": spec.read_only,
                    "destructive": spec.destructive,
                    "idempotent": spec.idempotent,
                }
            )
        return {
            "tiers": tiers,
            "counts": {name: len(items) for name, items in tiers.items()},
            "scopes": ["read", "write", "admin"],
        }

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
        """Return the mod's original About/Preview image as a data URL.

        The detail panel shows this image at ~280 px, so serving the original
        file matters: the old path reused a 96 px list thumbnail and looked
        blurry. The cache is capped because each entry can be ~1-2 MB of base64.
        """
        with self.lock:
            cached: dict[str, Any] | None = self._preview_cache.get(package_id)
            if cached is not None:
                return cached
        base = self._mod_dir(package_id)
        result: dict[str, Any] = {"ok": False, "note": "该模组没有本地目录"}
        if base is not None:
            candidate = find_preview_image(base)
            if candidate is None:
                result = {"ok": False, "note": "无预览图"}
            else:
                try:
                    size = candidate.stat().st_size
                    if size > 12_000_000:
                        result = {"ok": False, "note": "预览图过大"}
                    else:
                        mime = {
                            ".png": "image/png",
                            ".jpg": "image/jpeg",
                            ".jpeg": "image/jpeg",
                            ".webp": "image/webp",
                        }.get(candidate.suffix.lower(), "application/octet-stream")
                        encoded = base64.b64encode(candidate.read_bytes()).decode("ascii")
                        result = {
                            "ok": True,
                            "data_url": f"data:{mime};base64,{encoded}",
                            "path": str(candidate),
                        }
                except OSError:
                    result = {"ok": False, "note": "读取失败"}
        # use-this-instead 替代建议(K 批):独立小卡数据,不进诊断 Issue(§7.2 出口边界)
        alternatives = self._mod_alternatives(package_id)
        if alternatives:
            result["alternatives"] = alternatives
        with self.lock:
            if not hasattr(self, "_preview_cache"):
                self._preview_cache = {}
            if len(self._preview_cache) >= PREVIEW_CACHE_LIMIT:
                self._preview_cache.clear()
            self._preview_cache[package_id] = result
        return result

    def _mod_alternatives(self, package_id: str) -> list[dict[str, Any]]:
        """use_this_instead 库命中该包时的替代建议(多候选);DB 未加载/无命中 = 空。

        自指候选过滤:库里大量记录是「去工坊用同名版本」,候选就是模组自己
        (HugsLib 条目 packageId=UnlimitedHugs.HugsLib、steamId 与自身相同)。
        对已安装的它显示「替代建议: 自己」是纯噪声,同 packageId 或同工坊 id 跳过。
        """
        try:
            entry = self.external_dbs.get("use_this_instead").entries_for(package_id)
        except RimForgeError:
            return []
        if not isinstance(entry, dict) or not entry:
            return []
        candidates = entry.get("suggestions") or entry.get("alternatives") or [entry]
        if not isinstance(candidates, list):
            candidates = [candidates]
        key = package_id.strip().lower()
        with self.lock:
            raw = self.mods.get(key)
        own_workshop = ""
        if isinstance(raw, dict) and str(raw.get("source") or "") == "workshop":
            folder = Path(str(raw.get("path") or "")).name
            if folder.isdigit():
                own_workshop = folder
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
            # 候选就是这个模组本身(库里的「去工坊用同名版本」记录)→ 不是替代
            if str(candidate.get("packageId") or "").strip().lower() == key:
                logger.debug("替代建议自指已过滤: %s", key)
                continue
            if own_workshop and workshop_id == own_workshop:
                logger.debug("替代建议同工坊 id 已过滤: %s (%s)", key, workshop_id)
                continue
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

    def texture_conflicts(self, preview: bool = False) -> dict[str, Any]:
        """Same relative texture path shipped by more than one active mod."""
        with self.lock:
            active = {pid: self.domain_mods[pid] for pid in self.active_ids if pid in self.domain_mods}
        items = find_texture_conflicts(active)
        if preview:
            for item in items[:20]:
                for mod in item["mods"][:4]:
                    mod["preview"] = preview_data_url(Path(mod["path"]))
        return {"items": items, "count": len(items)}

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
        stdio_clients = read_stdio_clients(self.root)
        return {
            "enabled": self.mcp_server is not None,
            "running": running,
            "autostart": bool(self.get_setting("mcp_http_autostart")),
            "port": self.mcp_port,
            "host": "127.0.0.1",
            "error": self.mcp_last_error,
            "keys": len([key for key in self.keystore.list() if key.active]),
            "stdio_clients": stdio_clients,
            "stdio_running": bool(stdio_clients),
            "stdio_calls": sum(int(item.get("calls") or 0) for item in stdio_clients),
            "keep_plaintext": bool(self.keystore.keep_plaintext),
        }

    def _mcp_event(self, level: str, message: str) -> None:
        """连接层事件入环形缓冲;日志异常绝不能打断服务路径。"""
        with contextlib.suppress(Exception):
            self.mcp_events.append(level, message)

    def mcp_start_service(self, port: int = 18971) -> dict[str, Any]:
        from ..mcp.server import make_http_server

        if self.mcp_server is not None and self.mcp_thread is not None and self.mcp_thread.is_alive():
            return {"ok": True, "port": self.mcp_port, "message": "已在运行"}
        self.mcp_port = int(port)
        # 端口持久化(SJMCL 语义):客户端配置的 URL 在重启后依然有效
        self.save_settings({"mcp_http_port": self.mcp_port})
        self.mcp_last_error = ""
        server, thread = make_http_server(
            self.build_live_registry(),
            host="127.0.0.1",
            port=self.mcp_port,
            keystore=self.keystore,
            audit_hook=self.audit_hook,
            event_hook=self._mcp_event,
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
                self.mcp_last_error = "MCP 服务线程启动即退出（端口被占用？）"
                self._mcp_event("error", f"HTTP 服务启动失败:{self.mcp_last_error}")
                return {"ok": False, "error": {"code": "IO_ERROR", "message": self.mcp_last_error}}
            time.sleep(0.05)
        if not getattr(server, "started", False):
            self.mcp_server = None
            self.mcp_thread = None
            self.mcp_last_error = f"端口 {self.mcp_port} 未能在 3 秒内就绪（可能被占用）"
            self._mcp_event("error", f"HTTP 服务启动失败:{self.mcp_last_error}")
            return {"ok": False, "error": {"code": "IO_ERROR", "message": self.mcp_last_error}}
        self._mcp_event("info", f"HTTP 服务已启动 · http://127.0.0.1:{self.mcp_port}/mcp")
        return {"ok": True, "port": self.mcp_port}

    def mcp_stop_service(self) -> dict[str, Any]:
        if self.mcp_server is None:
            return {"ok": True, "message": "服务未启动"}
        self.mcp_server.should_exit = True
        self.mcp_server = None
        self.mcp_thread = None
        self._mcp_event("info", "HTTP 服务已停止")
        return {"ok": True}

    def mcp_set_autostart(self, enabled: bool, port: int | None = None) -> dict[str, Any]:
        """SJMCL 语义的常驻开关:开启立即启动服务,关闭立即停止;重启后随应用自动拉起。

        启动失败(如端口被占)不清开关——设置保持,状态里带 error,用户改端口后可再开。
        """
        enabled = bool(enabled)
        self.save_settings({"mcp_http_autostart": enabled})
        if enabled:
            result = self.mcp_start_service(int(port or self.get_setting("mcp_http_port") or 18971))
            status = self.mcp_status()
            if not result.get("ok"):
                return {"ok": False, "error": result.get("error"), **status}
            return {"ok": True, **status}
        self.mcp_stop_service()
        return {"ok": True, **self.mcp_status()}

    def mcp_autostart_service(self) -> None:
        """桌面启动钩子:常驻开关打开时自动拉起 HTTP 服务;失败只记录,不打断应用启动。"""
        if not bool(self.get_setting("mcp_http_autostart")):
            return
        with contextlib.suppress(Exception):
            self.mcp_start_service(int(self.get_setting("mcp_http_port") or 18971))

    def auto_update_databases(self) -> None:
        """桌面启动钩子:后台静默更新过期数据库(RimSort update_databases_on_startup)。

        只处理 ``github``/``url`` 模式且已过期的库;``local``(用户手抄的规则)
        与 ``none`` 一律跳过,绝不会覆盖本地文件。daemon 线程 + suppress 包裹:
        网络慢/失败都不拖启动、不弹窗、不影响退出。ETag 命中 304 时不重下。
        """
        def worker() -> None:
            for name in DATABASES:
                try:
                    db = self.external_dbs.get(name)
                    if db.mode in ("none", "local"):
                        continue
                    if not db.needs_update():
                        continue
                    status = db.update()
                    logger.info("开机静默更新数据库 %s: %s 条", name, status.entry_count)
                except Exception as exc:  # 单个库失败不影响其他库
                    logger.warning("开机静默更新数据库 %s 失败: %s", name, exc)
            try:
                if self.rules_db.mode in ("none", "local"):
                    return
                if not self.rules_db.needs_update():
                    return
                status = self.rules_db.update()
                logger.info("开机静默更新社区规则库: %s 条", status.get("entry_count"))
            except Exception as exc:
                logger.warning("开机静默更新社区规则库失败: %s", exc)

        threading.Thread(target=worker, name="rimforge-db-autoupdate", daemon=True).start()

    def shutdown(self) -> None:
        """Stop background services before the desktop process goes away.

        The web view and the bridge live in one PyInstaller process; any
        non-daemon helper (MCP HTTP thread, log tails) can otherwise keep
        ``RimForge.exe`` alive after the window is gone. Idempotent.
        """
        with self.lock:
            tails = list(self._log_tails.values())
            self._log_tails.clear()
        for tail in tails:
            with contextlib.suppress(Exception):
                tail.stop()
        if bool(self.get_setting("stop_stdio_on_exit", True)):
            with contextlib.suppress(Exception):
                stop_stdio_clients(self.root, Path(sys.executable))
        with contextlib.suppress(Exception):
            self.mcp_stop_service()

    def mcp_list_keys(self) -> dict[str, Any]:
        return {"items": [key.to_public() for key in self.keystore.list()]}

    def mcp_set_keep_plaintext(self, enabled: bool = False) -> dict[str, Any]:
        """切换"密钥明文可再次复制";关闭后只影响新密钥,已存明文不主动清除。"""
        self.keystore.keep_plaintext = bool(enabled)
        self.save_settings({"mcp_keep_plaintext": bool(enabled)})
        return {"ok": True, "keep_plaintext": self.keystore.keep_plaintext}

    def mcp_events_list(self) -> dict[str, Any]:
        """连接层事件(Cherry Studio 连接日志语义);与工具调用审计互补。"""
        return {"items": self.mcp_events.list()}

    def mcp_events_clear(self) -> dict[str, Any]:
        self.mcp_events.clear()
        return {"ok": True}

    def mcp_create_key(self, name: str, scope: str = "read") -> dict[str, Any]:
        # admin 层永不签发:未知 scope 直接拒绝,别静默降级成只读
        if scope not in ("read", "write", "read_write"):
            return {
                "ok": False,
                "error": {"code": "INVALID_ARGUMENT", "message": f"scope not issuable: {scope}"},
            }
        scopes = SCOPES_READ_WRITE if scope in ("write", "read_write") else SCOPES_READ
        try:
            key, plaintext = self.keystore.create(name, scopes)
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}
        return {"ok": True, "key": key.to_public(), "plaintext": plaintext}

    def mcp_revoke_key(self, key_id: str) -> dict[str, Any]:
        return {"ok": self.keystore.revoke(key_id)}

    # ---- settings / snippets ----

    def mcp_client_launch(self) -> dict[str, Any]:
        """Return the exact command a stdio MCP client should launch."""
        if getattr(sys, "frozen", False):
            return {"command": str(Path(sys.executable).resolve()), "args": ["serve-mcp"]}
        return {"command": sys.executable, "args": ["-m", "rimforge.cli", "serve-mcp"]}

    def get_mcp_snippets(self, port: int = 18971, key: str = "") -> dict[str, Any]:
        base = f"http://127.0.0.1:{port}/mcp"
        auth = f"Bearer {key.strip() or 'rfk_...'}"
        launch = self.mcp_client_launch()
        return {
            "stdio": {"mcpServers": {"rimforge": launch}},
            "http": {
                "mcpServers": {
                    "rimforge": {"url": base, "headers": {"Authorization": auth}}
                }
            },
            "cursor": {
                "mcpServers": {
                    "rimforge": {"url": base, "headers": {"Authorization": auth}}
                }
            },
            "cherry_studio": {
                "mcpServers": {
                    "rimforge": {
                        "type": "streamableHttp",
                        "url": base,
                        "headers": {"Authorization": auth},
                    }
                }
            },
            "vscode": {
                "servers": {
                    "rimforge": {
                        "type": "http",
                        "url": base,
                        "headers": {"Authorization": auth},
                    }
                }
            },
            "claude_code": f'claude mcp add --transport http rimforge {base} --header "Authorization: {auth}"',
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

    def rules_db_sources(self) -> dict[str, Any]:
        """社区规则库来源(设置页数据库页签;与 external_db_sources 同源 db_sources.json)。"""
        return {"ok": True, "items": [self.rules_db.apply_source() | {"label": "社区规则数据库"}]}

    def rules_db_configure(
        self, mode: str, url: str = "", repo: str = "", local_path: str = "", fallbacks: list[str] | None = None
    ) -> dict[str, Any]:
        try:
            info = self.rules_db.configure(mode, url=url, repo=repo, local_path=local_path, fallbacks=fallbacks)
        except RimForgeError as exc:
            envelope = exc.to_envelope()
            return {"ok": False, "error": {"code": str(envelope.code), "message": envelope.message}}
        self._audit_ui(f"rules_db_configure:{mode}")
        return {"ok": True, "source": info}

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
        ignored = {pid.lower() for pid in self.scan_ignore.items}
        kept_duplicates = [item for item in report.duplicates if item.package_id.lower() not in ignored]
        kept_coexisting = [item for item in report.coexisting if item.package_id.lower() not in ignored]
        hidden = len(report.duplicates) - len(kept_duplicates) + len(report.coexisting) - len(kept_coexisting)
        public = report.to_public()
        public["duplicates"] = [item.to_public() for item in kept_duplicates]
        public["coexisting"] = [item.to_public() for item in kept_coexisting]
        public["total"] = len(report.orphans) + len(kept_duplicates) + len(kept_coexisting)
        public["ignored_count"] = hidden
        public["ignored_ids"] = self.scan_ignore.items
        return {"ok": True, **public}

    def residue_ignore(self, package_id: str) -> dict[str, Any]:
        """残留扫描忽略清单(RimSort ignore list 语义):按 package_id 不再提示。"""
        if not package_id:
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": "package_id 为空"}}
        self.scan_ignore.add(package_id)
        self._audit_ui(f"residue_ignore:{package_id}")
        return {"ok": True, "ignored": self.scan_ignore.items}

    def residue_unignore(self, package_id: str) -> dict[str, Any]:
        if not package_id:
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": "package_id 为空"}}
        self.scan_ignore.remove(package_id)
        self._audit_ui(f"residue_unignore:{package_id}")
        return {"ok": True, "ignored": self.scan_ignore.items}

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

    def export_order(self, fmt: str = "text") -> dict[str, Any]:
        """Serialize the current order. text/json/csv 之外新增七格式。"""
        ids = list(self.active_ids)
        new_formats = ("modlist_xml", "rml", "rimpy_xml", "rimsort_json", "workshop_ids", "share_code")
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
        """Import from any of the seven interchange formats (dry-run by default)."""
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
        if not resolved:
            detail = f"（{len(unknown)} 项未知）" if unknown else ""
            return {
                "ok": False,
                "error": {"code": "NOT_FOUND", "message": f"清单中没有可识别的模组{detail}"},
            }
        payload: dict[str, Any] = {"ok": True, "resolved": resolved, "unknown": unknown}
        # 干跑附带与当前启用清单的差异(纯对比,不落盘):旧文件想启用谁/停用谁/
        # 共同模组的顺序变化。"未知时代排"的场景就在这里直接看答案。
        current = list(self.active_ids or [])
        resolved_set = set(resolved)
        current_set = set(current)
        common_new = [pid for pid in resolved if pid in current_set]
        common_current = [pid for pid in current if pid in resolved_set]
        cur_pos = {pid: index for index, pid in enumerate(common_current)}
        moved = [
            {"package_id": pid, "from": cur_pos[pid] + 1, "to": index + 1}
            for index, pid in enumerate(common_new)
            if cur_pos[pid] != index
        ]
        payload["diff"] = {
            "added": [pid for pid in resolved if pid not in current_set],
            "removed": [pid for pid in current if pid not in resolved_set],
            "moved_count": len(moved),
            "unchanged_count": len(common_new) - len(moved),
            "moved": moved[:100],
        }
        if apply:
            if self.order_store is None or self.snapshots is None:
                return {"ok": False, "error": {"code": "IO_ERROR", "message": "no ModsConfig.xml available"}}
            snapshot = self.snapshots.create(
                self.mods_config, reason=f"import_order:{fmt}", source="ui"
            )
            self.order_store.write(resolved)
            self._note_config_write()
            with self.lock:
                self._write_generation += 1
                self._set_active(resolved)
            self._record_officials_optout()
            payload["applied"] = len(resolved)
            payload["snapshot_id"] = snapshot.snapshot_id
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

    # ---- 模组译名库(第六库 + 个人覆盖层,显示优先级:别名 > 覆盖层 > 译名库 > 工坊库 > 原名) ----

    def _workshop_name_index(self) -> dict[str, str]:
        """packageId → 工坊库模组名 反查索引(工坊库按 workshop id 索引)。

        Steam 工坊库每条形如 {workshop_id: {packageid, name, authors}};不兼容/
        依赖里常引用未安装的模组,译名库没有,但工坊库能给出官方名。建一次索引
        缓存,用 payload 对象身份做签名(库更新后 load() 换新对象自动重建)。
        """
        try:
            payload = self.external_dbs.get("workshop_db").load()
        except RimForgeError:
            return {}
        cache = getattr(self, "_ws_name_index", None)
        if cache is not None and getattr(self, "_ws_name_index_sig", None) == id(payload):
            return cache
        index: dict[str, str] = {}
        for entry in payload.values():
            if not isinstance(entry, dict):
                continue
            pid = str(entry.get("packageid") or entry.get("packageId") or "").strip().lower()
            name = str(entry.get("name") or "").strip()
            if pid and name:
                index.setdefault(pid, name)
        self._ws_name_index = index
        self._ws_name_index_sig = id(payload)
        return index

    def mod_names_for(self, package_ids: list[str]) -> dict[str, Any]:
        """批量译名查询;返回 {pid: 中文名},只含有结果的条目。"""
        out: dict[str, str] = {}
        db = self.external_dbs.get("mod_names")
        workshop_index: dict[str, str] | None = None
        for package_id in package_ids or []:
            pid = str(package_id).strip()
            if not pid:
                continue
            overlay = self.mod_names_overlay.get(pid)
            if overlay:
                out[pid] = overlay
                continue
            entry = db.entries_for(pid.lower())
            name = str(entry.get("name") or "").strip() if isinstance(entry, dict) else ""
            if not name:
                # 未安装模组:译名库查不到时退回工坊库的官方名
                if workshop_index is None:
                    workshop_index = self._workshop_name_index()
                name = workshop_index.get(pid.lower(), "")
            if name:
                out[pid] = name
        return {"ok": True, "names": out}

    def mod_names_put(self, package_id: str, name: str) -> dict[str, Any]:
        """回填个人译名(别名保存联动);空名 = 删除该条覆盖。"""
        pid = str(package_id or "").strip()
        if not pid:
            return {"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": "packageId 不能为空"}}
        self.mod_names_overlay.put(pid, str(name or ""))
        return {"ok": True, "count": self.mod_names_overlay.count()}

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
        dependency_details=dict(raw.get("dependency_details") or {}),
        load_after=list(raw.get("load_after", [])),
        load_before=list(raw.get("load_before", [])),
        incompatible_with=list(raw.get("incompatible_with", [])),
        supported_versions=list(raw.get("supported_versions", [])),
    )


__all__ = ["Bridge", "ReadContext", "WriteContext", "register_read_tools", "register_write_tools"]

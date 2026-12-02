"""RimForge command line entry point."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import __version__
from .tools.registry import ToolScope

ROOT = Path(__file__).resolve().parents[2]
INVENTORY_SCRIPT = ROOT / "scripts" / "inventory" / "run_all.py"


def _has_module(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except ModuleNotFoundError:
        return False


def _app_root() -> Path:
    """Writable base for data/: repo in dev, next to the exe when frozen."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return ROOT


def _stdio_launch() -> dict[str, object]:
    """The exact command a desktop MCP client should launch for stdio."""
    if getattr(sys, "frozen", False):
        return {"command": str(Path(sys.executable).resolve()), "args": ["serve-mcp"]}
    return {"command": sys.executable, "args": ["-m", "rimforge.cli", "serve-mcp"]}


def cmd_doctor(_args: argparse.Namespace) -> int:
    root = _app_root()
    print(f"rimforge {__version__}")
    print(f"python   {sys.version.split()[0]}")
    print(f"root     {root}")
    for module in ("pydantic", "mcp", "webview"):
        status = "ok" if _has_module(module) else "missing"
        print(f"  {module:10s} {status}")
    print(f"data dir {root / 'data'}")
    return 0


def cmd_inventory(_args: argparse.Namespace) -> int:
    if not INVENTORY_SCRIPT.exists():
        print(f"missing {INVENTORY_SCRIPT}", file=sys.stderr)
        return 1
    return subprocess.call([sys.executable, str(INVENTORY_SCRIPT)], cwd=ROOT)


def cmd_mcp_config(args: argparse.Namespace) -> int:
    port = int(args.port)
    base = f"http://127.0.0.1:{port}/mcp"
    auth = f"Bearer {str(args.key or '').strip() or 'rfk_...'}"
    payload = {
        "stdio": {"mcpServers": {"rimforge": _stdio_launch()}},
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
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def _stdio_scopes(scopes: frozenset[ToolScope]) -> frozenset[ToolScope]:
    """stdio 是独立子进程,没有 UI 可确认草稿:write scope 永不经 stdio 授出(§7.4)。"""
    return frozenset(scopes) - {ToolScope.WRITE}


def cmd_serve_mcp(args: argparse.Namespace) -> int:
    from .api.bridge import Bridge
    from .mcp import server as mcp_server
    from .mcp.auth import KeyStore
    from .mcp.stdio_status import StdioStatus
    from .tools.registry import ToolScope

    bridge = Bridge()
    registry = bridge.build_live_registry()
    scopes: frozenset[ToolScope] = frozenset({ToolScope.READ})
    plaintext = str(args.key or os.environ.get("RIMFORGE_MCP_KEY", "")).strip()
    if plaintext:
        store_path = Path(args.key_store) if args.key_store else _app_root() / "data" / "mcp_keys.json"
        store = KeyStore(store_path)
        # 与 GUI 保持同一策略:默认只存哈希,不开明文落盘
        store.keep_plaintext = bridge.keystore.keep_plaintext
        record = store.verify(plaintext)
        if record is None:
            print("invalid MCP key", file=sys.stderr)
            return 2
        scopes = frozenset(ToolScope(scope) for scope in record.scopes)
    if not getattr(args, "http", False):
        scopes = _stdio_scopes(scopes)
    if getattr(args, "http", False):
        # --key: 每个请求必须携带该密钥；无 --key: 按 KeyStore 逐请求校验
        mcp_server.run_http(
            registry,
            scopes,
            host="127.0.0.1",
            port=int(getattr(args, "port", 18971)),
            keystore=None if plaintext else bridge.keystore,
            audit_hook=bridge.audit_hook,
            required_key=plaintext or None,
        )
        return 0
    status = StdioStatus(_app_root())
    status.start()
    try:
        asyncio.run(mcp_server.run_stdio(registry, scopes, audit_hook=status.touch))
    finally:
        status.stop()
    return 0


PACKAGE_FLAGS = (
    ("skip_ui", "-SkipUi"),
    ("skip_exe", "-SkipExe"),
    ("skip_installer", "-SkipInstaller"),
    ("no_sync", "-NoSync"),
    ("clean", "-Clean"),
)


def _find_powershell() -> str | None:
    """package.ps1 面向 Windows PowerShell 5.1+,pwsh 7 兼容则优先复用已装的。"""
    for name in ("powershell", "pwsh"):
        found = shutil.which(name)
        if found:
            return found
    fallback = (
        Path(os.environ.get("SYSTEMROOT", r"C:\Windows"))
        / "System32"
        / "WindowsPowerShell"
        / "v1.0"
        / "powershell.exe"
    )
    return str(fallback) if fallback.exists() else None


def cmd_package(args: argparse.Namespace) -> int:
    """一键打包(开发环境):转调根目录 package.ps1,产物与开关见该脚本头注释。"""
    if sys.platform != "win32":
        print("package 仅支持 Windows。", file=sys.stderr)
        return 1
    script = ROOT / "package.ps1"
    if not script.exists():
        print(f"missing {script}(打包脚本在仓库根目录,frozen 版不带)", file=sys.stderr)
        return 1
    powershell = _find_powershell()
    if not powershell:
        print("未找到 PowerShell(powershell.exe / pwsh.exe)。", file=sys.stderr)
        return 1
    switches = [flag for name, flag in PACKAGE_FLAGS if getattr(args, name, False)]
    command = [
        powershell,
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(script),
        *switches,
    ]
    print("$ " + " ".join(command), flush=True)
    return subprocess.call(command, cwd=ROOT)


def cmd_run(args: argparse.Namespace) -> int:
    from .api.desktop import run_desktop
    from .core.single_instance import acquire_single_instance

    if not acquire_single_instance():
        print("RimForge 已在运行：请切到已打开的窗口，或先关闭它。", file=sys.stderr)
        return 1
    return run_desktop(debug=bool(args.debug))


def _attach_parent_console() -> None:
    """Windowed builds own no console; borrow the parent's when one exists."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return
    try:
        sys.stdout.fileno()
    except (AttributeError, OSError):
        pass
    else:
        return  # real stream already (piped by an MCP client, or console build)
    import ctypes

    if not ctypes.windll.kernel32.AttachConsole(-1):  # ATTACH_PARENT_PROCESS
        return
    for name, path in (("stdin", "CONIN$"), ("stdout", "CONOUT$"), ("stderr", "CONOUT$")):
        with contextlib.suppress(OSError):
            # 进程级 stdio 重定向：句柄须存活至进程结束，不能with关闭
            setattr(sys, name, open(path, "r" if name == "stdin" else "w", encoding="utf-8"))  # noqa: SIM115


def _report_fatal(exc: BaseException) -> None:
    """A windowed exe dies silently; persist the traceback and show a box."""
    import traceback

    message = "".join(traceback.format_exception(exc)).strip()
    log_path = _app_root() / "data" / "desktop_error.log"
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(message, encoding="utf-8")
    except OSError:
        pass
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, message[-1500:], "RimForge 启动失败", 0x10)
        except Exception:  # pragma: no cover - message box is best effort
            pass


def _launch_desktop() -> int:
    from .core.single_instance import acquire_single_instance

    if not acquire_single_instance():
        return 1
    try:
        from .api.desktop import run_desktop

        return run_desktop()
    except Exception as exc:  # windowed exe has no console: surface the crash
        _report_fatal(exc)
        return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rimforge", description="RimForge mod manager")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="start the desktop shell")
    run.add_argument("--debug", action="store_true", help="open devtools")
    run.set_defaults(func=cmd_run)

    serve = sub.add_parser("serve-mcp", help="serve MCP over stdio (default) or HTTP")
    serve.add_argument("--key", default="", help="client pairing key (stdio mode)")
    serve.add_argument("--key-store", default="", help="path to mcp_keys.json")
    serve.add_argument("--http", action="store_true", help="serve over Streamable HTTP on 127.0.0.1")
    serve.add_argument("--port", type=int, default=18971, help="HTTP port")
    serve.set_defaults(func=cmd_serve_mcp)

    config = sub.add_parser("mcp-config", help="print client configuration snippets")
    config.add_argument("--port", default="18971", help="HTTP port")
    config.add_argument("--key", default="", help="rfk_ key to embed in HTTP snippets (optional)")
    config.set_defaults(func=cmd_mcp_config)

    doctor = sub.add_parser("doctor", help="print environment and dependency status")
    doctor.set_defaults(func=cmd_doctor)

    inventory = sub.add_parser("inventory", help="extract the three-project feature inventory")
    inventory.set_defaults(func=cmd_inventory)

    package = sub.add_parser("package", help="one-click packaging: calls package.ps1 (uv sync → UI → exe → installer)")
    package.add_argument("--skip-ui", action="store_true", help="跳过前端构建")
    package.add_argument("--skip-exe", action="store_true", help="跳过 PyInstaller 打包")
    package.add_argument("--skip-installer", action="store_true", help="跳过 Inno Setup 安装包")
    package.add_argument("--no-sync", action="store_true", help="跳过 uv sync --all-extras")
    package.add_argument("--clean", action="store_true", help="先清理旧的 build/ 与 dist/RimForge.exe")
    package.set_defaults(func=cmd_package)

    return parser


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    argv = list(argv)
    # deeplink(SJMCL 协作语义):OS 以 rimforge:// 参数拉起;单实例占用时转发后退出
    deeplink_url = next((arg for arg in argv if str(arg).lower().startswith("rimforge://")), "")
    if deeplink_url:
        from .core.single_instance import acquire_single_instance
        from .services.deeplink import store_pending

        argv = [arg for arg in argv if arg != deeplink_url]
        if not acquire_single_instance():
            store_pending(_app_root() / "data", deeplink_url)
            print("RimForge 已在运行：链接已转发给主窗口。", file=sys.stderr)
            return 0
        store_pending(_app_root() / "data", deeplink_url)  # 拥有者也走文件,UI 统一消费
        if not argv:
            return _launch_desktop()
    if not argv:
        # Double-clicked: open the desktop window directly, like RimCrow/RimSort.
        return _launch_desktop()
    _attach_parent_console()
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())

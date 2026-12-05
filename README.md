# RimForge

RimWorld 模组管理器，MCP 为一等公民。

## 目标

1. MCP 可连通：stdio + Streamable HTTP（127.0.0.1）。
2. 外部 AI 可读取模组报错与排序信息。
3. 用户可通过 MCP 触发排序，预览确认后落盘，可回滚。

## 分层

```
core/       纯领域逻辑（无 I/O）
services/   I/O（SQLite、文件、日志、快照）
tools/      ToolLayer（UI 与 MCP 唯一业务入口）
mcp/        MCP 服务端（stdio / HTTP / 鉴权）
api/        pywebview 薄桥
app/        组合根
cli.py      run | serve-mcp | mcp-config | doctor | inventory
```

## 技术栈与参考项目

RimForge 当前采用 **Python 核心 + Vue 前端 + pywebview 桌面壳**：

- `Python / uv`：扫描、规则、排序、格式导入、MCP、文件写入等核心逻辑。
- `npm / bun`：构建 `ui/` 下的 Vue 3 + Vite + Tailwind CSS 4 前端。
- `pywebview / WebView2`：桌面壳，使用持久 profile 保存界面状态。
- `package.ps1`：按顺序执行依赖同步、前端构建、PyInstaller、Inno Setup。

**不换栈的理由**：同类参考项目里，RimCrow 使用的正是 `pywebview + Vue 3 + Vite + Pinia + Tailwind`，和当前架构基本同构。RimSort / RimModManager 的 Qt、BetterModSort 的 C#、RimStack 的 Rust 更多是行为与交互语义参考；换成这些栈会重写已验证的 Python 核心，并让最终用户自己的打包流程复杂化。

| 参考项目 | 技术栈 | RimForge 取用范围 |
| --- | --- | --- |
| RimCrow | pywebview + Vue / Vite / Pinia / Tailwind | 栈形态、AI 别名、联锁、语言包、残留扫描 |
| RimSort | Python + Qt / PySide | 规则语义、排序格式、快照语义 |
| RimModManager | PyQt6 | 通用路径检测、网络韧性、单实例 |
| BetterModSort | C# / .NET Framework | 错误归因、诊断语义 |
| RimStack | Rust workspace | DLL 内省、贴图冲突、分类、键盘选择语义 |
| Mod Organizer 2 | C++ / Qt | 布局、状态编码、教程视觉 |

许可边界与具体取用项见 `THIRD_PARTY_NOTICES.md` 和 `docs/roadmap.md`；“building-native-ui”这类 UI 规范只迁移交互模式，不照搬代码，记录见 `docs/pages-spec.md`。

## 开发

```bash
uv sync --all-extras
uv run pytest
uv run ruff check .
uv run mypy src
uv run rimforge doctor
uv run rimforge inventory
```

## 打包

在仓库根目录执行（推荐走 CLI，由 Python 转调 `package.ps1`）：

```bash
uv run rimforge package
```

或直接调 PowerShell：

```powershell
powershell -ExecutionPolicy Bypass -File package.ps1
```

默认会 `uv sync --all-extras` → 构建 `ui/dist` → PyInstaller 打 `dist/RimForge.exe` →
找到 Inno Setup 时编译 `dist/RimForge-<version>-Setup.exe`。常用开关：
`-SkipUi`（只打 exe）、`-SkipExe -SkipInstaller`（只重建前端）、`-NoSync`、`-Clean`。
详见 `installer/README.md`。

## 退出与后台进程

关闭主窗口会停止 GUI 内的 MCP HTTP 线程、日志 tail，并结束整个 RimForge 进程；
Windows 下窗口关闭后立即退出，5 秒看门狗兜底（WebView2 清理卡住也能退出）。

`RimForge.exe serve-mcp` 是 MCP 客户端（Claude Desktop / Cursor 等）拉起的**独立进程**。
默认退出 GUI 时会一并结束**本安装目录**启动的 stdio 进程（设置 → MCP 可关闭）；
其它安装副本或客户端手动启动的进程不受影响，退出对应客户端即可结束。

## 功能清单

11 页面 + MCP 工具层：工作台 / 排序 / 模组 / 规则 / 诊断 / 更新 / 补全 / 贴图优化 / 文件搜索 /
设置 / 引导；AI 控制台、传输、数据、工具等旧页内容已并入上述页面。
功能并集与复刻路线见 `docs/roadmap.md`；16→11 迁移对账见 `docs/pages-spec.md`；
第三方声明见 `THIRD_PARTY_NOTICES.md`。

## 许可

RimForge 本体以 **MIT License** 发布，完整文本见根目录 `LICENSE`。

第三方组件与参考项目的许可、授权范围见 `THIRD_PARTY_NOTICES.md`；
许可全文存放在 `docs/licenses/`，并随安装包分发到安装目录下的 `licenses/`。

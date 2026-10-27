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

## 开发

```bash
uv sync --all-extras
uv run pytest
uv run ruff check .
uv run mypy src
uv run rimforge doctor
uv run rimforge inventory
```

## 功能清单

16 页面 + MCP 工具层：工作台 / 排序（三栏）/ 模组 / 规则（社区库+冲突）/ 诊断（游戏日志+应用日志+归因）/
AI 控制台（MCP 配对+审计+软约束审核）/ 更新 / 补全 / 残留清理 / 贴图优化 / 传输（六格式）/ 文件搜索 /
数据 / 工具 / 设置 / 引导。三项目功能并集与复刻路线见 `docs/roadmap.md`；第三方声明见 `THIRD_PARTY_NOTICES.md`。

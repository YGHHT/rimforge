"""Run all inventory extractors and build the feature-union index."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from common import DOCS_DIR, OUT_DIR, write_json
from extract_bettermodsort import extract as extract_bettermodsort
from extract_rimcrow import extract as extract_rimcrow
from extract_rimsort import extract as extract_rimsort

DOMAINS: list[dict[str, Any]] = [
    {"id": "scan", "name": "扫描与元数据", "sources": ["RimCrow", "RimSort", "BetterModSort"], "disposition": "keep", "target": "services/scanner", "phase": "P2"},
    {"id": "sort-engine", "name": "排序引擎", "sources": ["RimCrow", "RimSort"], "disposition": "keep", "target": "core/sorter", "phase": "P1"},
    {"id": "sort-strategies", "name": "排序策略（拓扑/字母/分层/加权）", "sources": ["RimCrow", "RimSort"], "disposition": "keep", "target": "core/sorter.strategies", "phase": "P1"},
    {"id": "rules", "name": "规则系统与合并链", "sources": ["RimCrow", "RimSort", "BetterModSort"], "disposition": "merge", "target": "core/rules", "phase": "P1"},
    {"id": "force-rules", "name": "强制规则与版本规则", "sources": ["RimSort"], "disposition": "keep", "target": "core/rules", "phase": "P1"},
    {"id": "formats", "name": "加载顺序格式（9+）", "sources": ["RimCrow", "RimSort", "BetterModSort"], "disposition": "keep", "target": "services/load_order", "phase": "P2"},
    {"id": "sorting-home", "name": "排序主页面", "sources": ["RimCrow", "RimSort"], "disposition": "keep", "target": "ui/pages/sorting", "phase": "P6"},
    {"id": "instances", "name": "环境/实例管理", "sources": ["RimCrow", "RimSort"], "disposition": "merge", "target": "services/instances", "phase": "P2"},
    {"id": "groups", "name": "分组/标签/筛选", "sources": ["RimCrow", "RimSort"], "disposition": "keep", "target": "services/store + ui", "phase": "P6"},
    {"id": "diagnosis", "name": "依赖/冲突/循环诊断", "sources": ["RimCrow", "RimSort", "BetterModSort"], "disposition": "merge", "target": "core/diagnosis", "phase": "P1"},
    {"id": "rule-editor", "name": "规则编辑器", "sources": ["RimCrow", "RimSort"], "disposition": "keep", "target": "ui/pages/rules", "phase": "P6"},
    {"id": "troubleshooting", "name": "故障排除面板", "sources": ["RimSort"], "disposition": "keep", "target": "ui/pages/diagnostics", "phase": "P6"},
    {"id": "workshop", "name": "工坊/SteamCMD/ACF", "sources": ["RimCrow", "RimSort"], "disposition": "keep", "target": "services/steam", "phase": "P7"},
    {"id": "build-db", "name": "工坊数据库构建", "sources": ["RimSort"], "disposition": "keep", "target": "services/workshop_db", "phase": "P7"},
    {"id": "updates", "name": "更新检查/下载/安装", "sources": ["RimCrow", "RimSort"], "disposition": "keep", "target": "services/update", "phase": "P7"},
    {"id": "log-viewer", "name": "日志查看", "sources": ["RimCrow", "RimSort"], "disposition": "keep", "target": "ui/pages/diagnostics", "phase": "P6"},
    {"id": "error-attribution", "name": "运行时错误归因（5 类）", "sources": ["BetterModSort", "RimCrow"], "disposition": "keep", "target": "services/logs/attribution", "phase": "P3"},
    {"id": "error-history", "name": "错误历史与上局对比", "sources": ["BetterModSort"], "disposition": "keep", "target": "services/logs/history", "phase": "P3"},
    {"id": "duplicate-package-id", "name": "重复 packageId 警告", "sources": ["RimCrow", "RimSort", "BetterModSort"], "disposition": "keep", "target": "core/diagnosis", "phase": "P1"},
    {"id": "snapshots", "name": "快照/备份/恢复", "sources": ["RimCrow", "RimSort"], "disposition": "merge", "target": "services/snapshots", "phase": "P2"},
    {"id": "import-export", "name": "导入导出/分享码", "sources": ["RimCrow", "RimSort"], "disposition": "keep", "target": "services/load_order", "phase": "P2"},
    {"id": "ai-assistant", "name": "AI 助手与动作卡", "sources": ["RimCrow", "BetterModSort"], "disposition": "keep", "target": "tools/ai + ui overlay", "phase": "P6"},
    {"id": "themes", "name": "主题编辑", "sources": ["RimCrow", "RimSort"], "disposition": "keep", "target": "ui/settings", "phase": "P6"},
    {"id": "file-search", "name": "文件内容搜索", "sources": ["RimCrow", "RimSort"], "disposition": "keep", "target": "services/files", "phase": "P7"},
    {"id": "texture-opt", "name": "贴图优化", "sources": ["RimCrow", "RimSort"], "disposition": "defer", "target": "services/texture", "phase": "P7"},
    {"id": "multiplayer", "name": "多人兼容表", "sources": ["RimCrow"], "disposition": "defer", "target": "services/compat", "phase": "P7"},
    {"id": "recommendation", "name": "推荐导出", "sources": ["RimCrow"], "disposition": "defer", "target": "services/export", "phase": "P7"},
    {"id": "package-transfer", "name": "模组包/数据包传输", "sources": ["RimCrow"], "disposition": "keep", "target": "services/packages", "phase": "P7"},
    {"id": "mod-settings", "name": "模组设置文件管理", "sources": ["RimCrow"], "disposition": "keep", "target": "services/mod_settings", "phase": "P7"},
    {"id": "residue", "name": "卸载残留清理", "sources": ["RimCrow"], "disposition": "keep", "target": "services/residue", "phase": "P7"},
    {"id": "guide", "name": "引导系统", "sources": ["RimCrow"], "disposition": "keep", "target": "ui/guide", "phase": "P6"},
    {"id": "dependency-graph", "name": "依赖图", "sources": ["RimCrow", "RimSort"], "disposition": "keep", "target": "ui/pages/diagnostics", "phase": "P6"},
    {"id": "in-game-hooks", "name": "游戏内 Harmony 补丁", "sources": ["BetterModSort"], "disposition": "drop", "target": "—", "phase": "—", "reason": "外部管理器不注入游戏"},
    {"id": "prestarter", "name": "Prestarter 补丁", "sources": ["BetterModSort"], "disposition": "drop", "target": "—", "phase": "—", "reason": "同上"},
    {"id": "scribe-tracking", "name": "Scribe 来源追踪", "sources": ["BetterModSort"], "disposition": "drop", "target": "—", "phase": "—", "reason": "需游戏内 Hook"},
    {"id": "llm-inject", "name": "LLM 约束注入游戏内存", "sources": ["BetterModSort"], "disposition": "drop", "target": "—", "phase": "—", "reason": "改为会话级临时规则"},
    {"id": "privatebin", "name": "PrivateBin 上传", "sources": ["RimSort"], "disposition": "drop", "target": "—", "phase": "—", "reason": "非核心"},
    {"id": "double-stack", "name": "双打包/双滚动/双AI网关", "sources": ["RimCrow"], "disposition": "drop", "target": "—", "phase": "—", "reason": "各留一个"},
]


def api_disposition(name: str) -> str:
    """Map an API method to a disposition using stable prefix rules."""
    if name.startswith(("ai_", "rule_", "auto_sort", "smart_insert", "load_order_", "backup")):
        return "keep"
    if name.startswith(("mods_", "scan_", "profile_", "settings_", "save_", "get_")):
        return "keep"
    if name.startswith(("steam", "workshop", "texture", "multiplayer", "recommendation")):
        return "defer"
    if name.startswith(("sub_browser", "privatebin")):
        return "drop"
    return "review"


def build_index(union: dict[str, Any]) -> str:
    lines = [
        "# RimForge 功能清单（三项目并集）",
        "",
        f"生成时间：{union['generated_at']}",
        "",
        "| 功能域 | 来源 | 处置 | 目标模块 | 阶段 | 说明 |",
        "|---|---|---|---|---|---|",
    ]
    for domain in union["domains"]:
        sources = " / ".join(domain["sources"])
        note = domain.get("reason", "")
        lines.append(
            f"| {domain['name']} | {sources} | {domain['disposition']} | "
            f"{domain['target']} | {domain['phase']} | {note} |"
        )
    lines += [
        "",
        "## 覆盖统计",
        "",
        f"- RimCrow API 方法：{union['stats']['rimcrow_api']}",
        f"- 前端实际调用：{union['stats']['rimcrow_frontend_calls']}",
        f"- RimSort 模块：{union['stats']['rimsort_modules']}",
        f"- BetterModSort 模块：{union['stats']['bettermodsort_modules']}",
        f"- 功能域：{union['stats']['domains']}",
        f"- 待复核 API：{union['stats']['api_review']}",
        "",
        "## 处置说明",
        "",
        "- keep：直接实现。",
        "- merge：多家实现合并为单一语义。",
        "- defer：保留卡片，P7 之后实现。",
        "- drop：明确不做，理由见说明列。",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    rimcrow = extract_rimcrow()
    rimsort = extract_rimsort()
    bettermodsort = extract_bettermodsort()

    write_json("rimcrow.json", rimcrow)
    write_json("rimsort.json", rimsort)
    write_json("bettermodsort.json", bettermodsort)

    api_dispositions = {
        method["name"]: api_disposition(method["name"]) for method in rimcrow["api_methods"]
    }
    review = [name for name, value in api_dispositions.items() if value == "review"]

    union = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "domains": DOMAINS,
        "api_dispositions": api_dispositions,
        "stats": {
            "rimcrow_api": len(rimcrow["api_methods"]),
            "rimcrow_frontend_calls": len(rimcrow["frontend_api_calls"]),
            "rimsort_modules": len(rimsort["views"])
            + len(rimsort["controllers"])
            + len(rimsort["services"])
            + len(rimsort["sort"]),
            "bettermodsort_modules": len(bettermodsort["hooks"])
            + len(bettermodsort["enrichers"])
            + len(bettermodsort["error_analysis"]),
            "domains": len(DOMAINS),
            "api_review": len(review),
        },
    }
    write_json("features_union.json", union)

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    (DOCS_DIR / "INDEX.md").write_text(build_index(union), encoding="utf-8")

    print(json.dumps(union["stats"], ensure_ascii=False, indent=2))
    print(f"wrote {OUT_DIR / 'features_union.json'}")
    print(f"wrote {DOCS_DIR / 'INDEX.md'}")
    if review:
        print("review candidates:", ", ".join(review[:20]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

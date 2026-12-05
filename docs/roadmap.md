# RimForge 路线图

MCP-first 的 RimWorld 模组管理器。目标：以行为复刻方式吸收参考项目的功能全集，
并以 MCP 工具层作为外部 AI 的唯一业务入口（不内置 LLM）。主参考仍是
RimCrow / RimSort / BetterModSort；RimModManager / RimStack 作为补充参考（仅行为、
格式与交互语义，不拷源码）。

> **页面清单以 `pages-spec.md` 为准（11 页）**；下方「页面清单（16 页）」与批次
> B–F 中的 16 页表述为历史记录，保留审计线索，**不再执行**。

## 复刻来源与许可策略

| 项目 | 许可 | 策略 |
| --- | --- | --- |
| RimCrow | MIT | 主蓝图，可直接移植代码（保留版权声明） |
| RimSort | GPL-3.0 | 行为与格式参考；图标资产与特定行为**经项目方授权复用**（2026-11，取用清单登记于 THIRD_PARTY_NOTICES，授权原件存 docs/licenses/） |
| BetterModSort | Apache-2.0 | 移植错误归因等纯逻辑，注明出处 |
| RimModManager | GPL-3.0 | 仅行为参考（跨平台检测、网络韧性、单实例等） |
| SJMCL | GPL-3.0 + EXTRA | 仅行为参考（多源下载回退、deeplink 对外协作、实例资源总览）；EXTRA 改名条款对我们无约束（不拷码不改名） |
| RimStack | GPL-3.0 | 仅行为/交互语义参考（DLL 内省、贴图冲突、键盘选择） |

> 授权复用的边界：仅限授权范围内（当前 = 图标资产 + THIRD_PARTY_NOTICES
> 已登记的行为语义）；GPL 源码级复制仍不进行——若未来需要，整个项目须
> 随之改为 GPL-3.0（仓库根添加 LICENSE 并同步 README）。

数据格式（Community Rules DB、ModsConfig.xml、RC- 分享码、ACF/VDF）不受版权保护，可直接兼容。

## 已确认决策

- MCP-first：不内置 LLM（litellm 已移除）；外部 AI 通过 MCP 工具**读取模组状态并提交
  排序草稿**（唯一写路径；确认与落盘由用户在 UI 完成，见 mcp-sort-transfer §7.4）。
- 三层规则：About.xml / 社区规则库 / 用户规则；社区库与 RimSort Community-Rules-Database 格式兼容。
- git：origin = https://github.com/YGHHT/rimforge.git

## 应用外壳与导航

- 顶栏：logo｜Profile 切换器｜启动游戏｜MCP 徽标｜命令面板（Ctrl+K）。
- 左侧导航（PAGES manifest，四组 11 页，清单以 pages-spec.md 为准）：
  - 管理：工作台 / 排序 / 模组 / 规则
  - 维护：诊断 / 更新 / 补全
  - 实用：贴图优化 / 文件搜索
  - 系统：设置 / 引导
- 底栏：扫描状态、模组计数、任务进度、Profile、版本。
- 全局浮层：CommandPalette、DiffOverlay、IssuesOverlay、RulesOverlay、HelpOverlay、
  FirstRunSetup、ConflictResolver、SortRuleConflictResolver、Toast、任务进度窗。

## 日志体系（四类）

1. 游戏日志 Player.log：块折叠 + 归因富化器 + BetterModSort DLL 栈帧归因；watchdog 实时增量 tail；
   MCP read_log_blocks 支持 since_token 增量。
2. 应用日志：core/log_setup.py（RotatingFileHandler → data/logs/rimforge.log）；诊断页应用日志 tab。
3. MCP 审计日志：data/logs/audit.jsonl + bridge 查询 API → 工作台 AI 卡摘要。
4. 分享出口：诊断页「复制给 AI」；rentry 上传已上线（批次 G）。
5. 错误历史缓存：data/logs/error_history.json（BetterModSort ErrorHistoryManager 语义）。

## MCP 接入与分配

- 已就绪：stdio + Streamable HTTP（127.0.0.1:18971）、KeyStore（rfk_ 密钥、scrypt、read/write scope、
  吊销）、审计钩子。
- 分配：端点（stdio + HTTP）；每客户端一把配对 key；scope 两级（read 默认 / write 显式）；
  审计查询 API。**白名单收紧**（mcp-sort-transfer §7.4）：write scope 仅 HTTP 通道授出，
  AI 写面唯一 = `submit_load_order` 产草稿；preview/apply/rollback/规则写移交 UI。
- 工具面：`get_sort_brief`（R11）与 `get_texture_status` 已上线（2026-11 增量接入）；`get_error_summary`（DLL 归因 + 错误历史）、
  `get_rules_db_status`、`get_mod_user_data` / `get_group_mods` 已上线；
  新增读工具 `get_harmony_report` / `get_mod_categories` / `get_texture_conflicts`（补充参考接入）；
  `add_user_rules` / `remove_user_rules` 由 UI 规则编辑器与草稿「采纳为规则」承接。
- 配对四步：启动 MCP → 匿名只读 → 签发 key → `rimforge mcp-config --key rfk_...` 接入客户端；
  各客户端密钥写法与完整 JSON 见 `docs/mcp-client-setup.md`。

## 页面清单（16 页）

| # | 页面 | 组 | 要点 |
| --- | --- | --- | --- |
| 1 | 工作台 | 管理 | 库矩阵（来源分列）+ 时间线 + 统计卡 |
| 2 | 排序 | 管理 | 三栏：详情原图预览（点击放大）/ 停用列表 / 活跃列表；diff 条 + 快照抽屉 |
| 3 | 模组 | 管理 | 分组树 + 五视图（全部/停用/重复/缺失/缺属性）+ 详情（描述/依赖图/Mod 设置） |
| 4 | 规则 | 管理 | 三层规则编辑器 + 冲突面板 |
| 5 | 诊断 | 维护 | 游戏日志（实时）/ 应用日志 / 错误聚类 + AI 侧栏 |
| 6 | AI 控制台 | 系统 | MCP 状态 + key 管理 + 审计时间线 + 软约束审核队列 |
| 7 | 更新 | 维护 | 本地版本不一致检测；Steam 工坊更新检测已上线；Git 来源更新检测暂不接入（用户决策） |
| 8 | 补全 | 维护 | 缺失依赖清单 + Use-This-Instead + 外部 DB 四模式 + 工坊 DB 构建器（compare/merge/build） |
| 9 | 残留清理 | 维护 | 孤儿目录 / 重复包名 / 共存版本 + 确认清理 |
| 10 | 贴图优化 | 维护 | DDS/ZSTD 完整管线（todds 自动下载 + 分桶 + 缩放回退 + 清理/历史，RimCrow 移植） |
| 11 | 传输 | 数据 | 七格式导入导出 + `.rws` 存档导入（ModList.xml/RimWorld .rml/RimPy XML/RimSort JSON/Workshop ID/纯文本/RC-） |
| 12 | 文件搜索 | 数据 | 内容搜索工作台 |
| 13 | 数据 | 数据 | RC- 分享码 / ModsConfig / 目录快捷打开 |
| 14 | 工具 | 系统 | MCP 设置 / 规则库管理 / 外部工具 / ignore 编辑器 |
| 15 | 设置 | 系统 | 十 tab（General/外观/路径与启动/功能/外部工具/网络/键位/MCP/开发/关于） |
| 16 | 引导 | 系统 | 四步向导 + 帮助中心 |

## 批次

- **A 清场**：git 基线、删 litellm、修 test_paths 回归、ruff/mypy 清零、文档。✅
- **B 框架+底座**：外壳三层、16 页占位、缩略图服务、log_setup、rules_db、user_data、
  load_order_formats、grep、residue 扫描、workspace 聚合、audit API。✅
- **C 核心页**：排序三栏（详情/停用/活跃）/ 模组（视图+用户数据）/ 规则（社区库+冲突）/ 工作台。✅
- **D 维护页 + MCP 闭环**：DLL 归因（Assemblies 索引）+ 错误历史、add_user_rules/remove_user_rules、
  诊断（含应用日志 tab）/ AI 控制台 / 更新页（本地版本检测）。✅
  （watchdog 实时 tail 与 since_token 增量读取当时顺延，已在批次 G 落地）
- **E 功能页**：文件搜索 / 残留清理 / 传输（十格式导入）/ 数据 + 工具（规则库管理卡）。✅
- **F 重后端 + 收尾**：贴图优化 / 补全 / 设置多 tab / 引导；全量回归（44 测试/ruff/mypy/build 全绿）。✅

## 批次 H–K（排序域 R1–R15）✅

依赖顺序：**H 是地基**，I/J 可并行，K 最后（TourOverlay 要锚定真实 UI 元素，
UI 定稿后再做）。条目出处与验收见 `mcp-sort-transfer.md` §3/§5/§6。

| 批次 | 内容 | 覆盖 |
| --- | --- | --- |
| **H 计划基础设施**（地基） | PlanStore 生命周期改造（proposed→reviewed→applied→rolled_back + 应用历史）；`submit_load_order` 唯一 MCP 写工具（产草稿不落盘）；**MCP 白名单收紧**（sort_load_order 去 apply 直写；preview/apply/rollback/add_user_rules 移出 MCP 面，移交 bridge）；排序页 AI 横幅 + 明细浮层 + 行内 badge；快照环形保留（20 份+14 天）；审计 source 规则与 plan_id 串链；错误码（PLAN_NOT_FOUND 等）；应用前重算 diff 防覆盖手动改动 | R1–R9 |
| **I 排序语义** | tier 清单（硬编码+设置覆盖）；破环解释输出；classic/edge-enhanced 策略；TOP/BOTTOM 安置语义校验 | R10 |
| **J 规则库** | 四来源模式（none/github/URL/本地文件；**社区规则库同样四模式**）；`external_dbs.py` 加 `configure_source(name, mode, config)` 与 `apply_source(name)`（**应用≠更新，两个独立动作**；none=库视为不存在、本地数据保留）；规则编辑器一期（行内可编辑/可删/comment；二期批量另列）；来源优先级可调（规则页链上直调）+ **SOURCE_STRENGTH 重排**（builtin0/workshop1/dynamic2/native3/community4/user5，修验收 #9）；草稿软约束「采纳为规则」（含 reason + origin 标记）；**更新页数据库 tab 配置按钮同步移除改跳转补全页** | R11–R13 |
| **K 引导与迁移** | TourOverlay 教程库（firststeps 含步骤 0「你从哪来」迁移识别）；引导页对照卡 + 「这是什么」说明模式；工作台 AI 卡 | R14–R15 |

**不属于 H–K 的单列任务**：规则库构建器 compare/merge（已上线，补全页）、
多人兼容检测（已上线，官方表 + MpCompatFor 源码扫描，默认关）、内置排序器推倒重写（明确不做，见 mcp-sort-transfer §8）。

## 批次 G（三项目剩余功能全量复刻）✅

- **工坊更新检测**：Steam Web API 匿名 GetPublishedFileDetails 批量查询 vs ACF timeupdated（无需 key），
  更新页「工坊更新」tab 真实可用。
- **外部社区 DB 家族**：Steam Workshop DB / Use This Instead / No Version Warning / RimWorld Versions，
  统一 ZIP 下载管理器（补全页「加载社区库」即用）。
- **Git 模组源**：GitHub / GitLab / GitGud release + zip 直链订阅、下载部署、部署记录、卸载清理。
- **SteamCMD 管理器**：下载官方二进制、匿名批量下载工坊内容、导入游戏 Workshop 目录。
- **实时日志**：轮询式 tail（RimSort watchdog 语义），诊断页实时开关；MCP read_log_since 增量读取。
- **rentry 分享**：归因日志一键上传（诊断页「上传」）。
- **实例克隆 / 数据备份恢复**：环境克隆（配置+可选本地 Mods）、data 根备份 zip 与恢复（路径守卫）。

## 增量接入（2026-11）

- **贴图完整管线**：`services/texture_pipeline.py`——todds 自动下载（GitHub Releases + 固定 v0.4.1 兜底）、
  官方表扫描分桶（遮罩 `*_m.png` / 最小清晰度 / 缩放回退阶梯 / 超范围跳过）、BC1/BC7 编码、
  `zstandard` 产出 `.dds.zstd`、软停取消、失败重试、清理（选中/孤立）与运行历史；
  「启动游戏前自动补齐」可选开关（吸收 RimSort auto_run_todds_before_launch）。
- **Footer 活状态**：`system_status()`——游戏进程检测（tasklist）+ 任务队列活动（扫描/贴图），
  替代原静态占位文案。
- **界面密度**：紧凑/标准/宽松三档（设置→外观，CSS 覆盖行距，localStorage 持久化）。
- **MCP 读工具**：`get_sort_brief`（R11 排序全景一掷查询）、`get_texture_status`（管线状态）。
- **AI 别名批量生成（RimCrow 移植，走 MCP）**：读工具 `get_alias_brief`（模组清单 + 当前别名/
  备注 + 截断描述，SJMCL 响应瘦身）+ 写工具 `submit_alias_draft`（产草稿不落盘，白名单 §9.5 修订）；
  排序页别名草稿横幅 + 审阅浮层（可编辑后应用，空值不写回不清空；user_data.alias/note）。
- **翻译语言包（RimCrow language_pack_ownership 移植）**：`services/language_packs.py`——
  纯 Languages 内容识别（无程序集/贴图/音频）、支持语言归一、归属判定（dependencies/loadAfter
  候选 + 硬噪声过滤 + high/medium/low 置信 + 用户覆盖持久化 data/language_packs/overrides.json）；
  MCP 读工具 `get_language_packs`；排序页语言包徽标（翻译目标 + 置信度 tooltip）；可选「自动贴边」
  排序后处理（设置开关，默认关，只在置信度足够且不破坏约束时移动）；无文件操作。
- **多人联机兼容检测**：`services/multiplayer_compat.py`——官方兼容表 + rwmt/Multiplayer-Compatibility
  源码 `MpCompatFor` 注解扫描；排序页行内 MP 徽标；设置开关默认关，Multiplayer 未装时不打扰。
- **工坊 DB 构建器**：`services/db_builder.py`——compare（依赖差异报告）/ merge（递归更新 +
  RimSort 例外键整键替换）/ build（从已装工坊模组构建草稿），输出到 data/exports/。
- **应用自更新**：`services/app_update.py`——GitHub Releases 检查（tag 比较含预发布段）、
  安装包下载（size + sha256 digest 校验）、Inno Setup 静默安装（`/SILENT /CLOSEAPPLICATIONS`）；
  设置 → 关于可手动检查，启动时按 `auto_update_check` 自动检查并给可点提示。
- **明确暂不接入**：Git 来源更新检测（用户决策 2026-11）。
- **清理**：zh.js 三处过期「待接入」文案修正；旧 texture_opt_log.json 迁移遗留删除。

## 已知边界（语义等价替代）

- Steamworks 客户端 IPC（RimSort SteamworksPy）：以 steam:// 协议引导与 SteamCMD 路径替代。
- todds 外部工具：完整 DDS/ZSTD 管线已接入（自动下载 todds + zstandard，语义对齐 RimCrow；此前自带的无损 PNG 重存方案已废弃，原图永不改动）。
- RimCrow AI 别名批量生成：已接入（2026-11，不内置 LLM——外部 AI 经 MCP
  `get_alias_brief` / `submit_alias_draft` 产草稿，UI 审阅应用，见 mcp-sort-transfer §9.5）。
- RimCrow 翻译覆盖语言包：已接入（2026-11，识别 + 归属 + 排序贴边 + MCP 读工具；
  语言包本体即 RimWorld 翻译覆盖机制，rimforge 不做安装/替换文件操作）。

## 补充参考接入状态（2026-11）

| 来源 | 能力 | 状态 | 落点 |
| --- | --- | --- | --- |
| RimStack | DLL/Harmony 补丁内省 | ✅ | `services/harmony_scan.py`（dnfile 只读解析；诊断「Harmony 内省」；推断规则手动应用，DYNAMIC 最低权重） |
| RimStack | 贴图冲突对比 | ✅ | `services/texture_conflicts.py`；贴图页「贴图冲突」只读清单 + 缩略图预览 |
| RimStack | 二分找坏模组 | ✅ | 诊断「找坏模组」；半量启停 + 快照，结束/取消恢复原列表 |
| RimStack | 模组自动分类 | ✅ | `services/mod_categories.py`；模组页分类筛选 + 卡片徽标 |
| RimStack | 实时文件监听 | ✅ | `watch_state` + App 3 秒 mtime 哨兵；排序页外部变化横幅（提示，不强推） |
| RimCrow | Interlock 联锁 | ✅ | `services/interlocks.py` + sorter 后处理 + 排序页「联锁」页签/创建/解除；多选整组拖动；失效成员标记 + 清理；来源指纹换源检测 |
| RimSort | 多选拖拽 | ✅ | 排序页拖选中行整组移动；跨启用/停用按块插入 |
| RimModManager | 通用游戏路径检测 | ✅ | `game_paths.py`：Windows/Linux/macOS Steam、Proton compatdata、Flatpak、GOG、Lutris、Heroic、Bottles 常见路径 |
| RimModManager | 单实例锁 + 网络韧性 | ✅ | `core/single_instance.py`（命名互斥/文件锁）+ `services/http_client.py`（重试/退避/Steam 3 秒限流） |
| BetterModSort | 五类错误归因 | ✅ | 已在批次 D 全量移植，无缺口 |

**补充参考边界（2026-11）**

- Harmony 内省：`dnfile` 只读解析已装模组 DLL，不运行任何模组代码；只识别
  `HarmonyPatch` 特性与方法名里的 prefix/postfix/transpiler/finalizer。推断规则只覆盖
  “目标类型属于另一个已装模组”的情况，来源 `DYNAMIC`（最低非 builtin 权重），需在诊断页手动应用。
- 二分找坏模组：每轮写 ModsConfig（开始快照），结束/取消恢复原列表；不处理启动器预启动参数。
- 贴图冲突：只读同路径清单 + 缩略图，不自动选择胜者；覆盖 png/dds/jpg/jpeg。
- 自动分类：按实际内容（Assemblies/Patches/Textures + 已知 loader 清单）启发式判断，
  用户仍可用标签/分组覆盖；不是 RimStack 的完整内容模型。
- 跨平台路径：Linux/macOS/Proton/Flatpak/GOG/Lutris/Heroic/Bottles 为常见路径 best-effort，
  未在全部真机验证；Windows 仍以 Steam 注册表 + 默认路径为主。
- 实时监听：3 秒 mtime 哨兵，只提示不强制 reload；深度目录变化依赖目录 mtime。

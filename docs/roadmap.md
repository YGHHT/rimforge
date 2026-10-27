# RimForge 路线图

MCP-first 的 RimWorld 模组管理器。目标：以行为复刻方式吸收三个参考项目的功能全集，
并以 MCP 工具层作为外部 AI 的唯一业务入口（不内置 LLM）。

## 复刻来源与许可策略

| 项目 | 许可 | 策略 |
| --- | --- | --- |
| RimCrow | MIT | 主蓝图，可直接移植代码（保留版权声明） |
| RimSort | GPL-3.0 | 仅行为与格式参考，禁止拷贝源码 |
| BetterModSort | Apache-2.0 | 移植错误归因等纯逻辑，注明出处 |

数据格式（Community Rules DB、ModsConfig.xml、RC- 分享码、ACF/VDF）不受版权保护，可直接兼容。

## 已确认决策

- MCP-first：不内置 LLM（litellm 已移除）；外部 AI 通过 MCP 工具读写模组状态。
- 三层规则：About.xml / 社区规则库 / 用户规则；社区库与 RimSort Community-Rules-Database 格式兼容。
- git：origin = https://github.com/YGHHT/rimforge.git

## 应用外壳与导航

- 顶栏：logo｜Profile 切换器｜启动游戏｜MCP 徽标｜命令面板（Ctrl+K）。
- 左侧导航（PAGES manifest，四组 16 页）：
  - 管理：工作台 / 排序 / 模组 / 规则
  - 维护：诊断 / 更新 / 补全 / 残留清理 / 贴图优化
  - 数据：传输 / 文件搜索 / 数据
  - 系统：AI 控制台 / 工具 / 设置 / 引导
- 底栏：扫描状态、模组计数、任务进度、Profile、版本。
- 全局浮层：CommandPalette、DiffOverlay、IssuesOverlay、RulesOverlay、HelpOverlay、
  FirstRunSetup、ConflictResolver、SortRuleConflictResolver、Toast、任务进度窗。

## 日志体系（四类）

1. 游戏日志 Player.log：块折叠 + 归因富化器 + BetterModSort DLL 栈帧归因；watchdog 实时增量 tail；
   MCP read_log_blocks 支持 since_token 增量。
2. 应用日志：core/log_setup.py（RotatingFileHandler → data/logs/rimforge.log）；诊断页应用日志 tab。
3. MCP 审计日志：data/logs/audit.jsonl + bridge 查询 API → AI 控制台时间线。
4. 分享出口：诊断页「复制给 AI」；rentry 上传为后续占位。
5. 错误历史缓存：data/logs/error_history.json（BetterModSort ErrorHistoryManager 语义）。

## MCP 接入与分配

- 已就绪：stdio + Streamable HTTP（127.0.0.1:18971）、KeyStore（rfk_ 密钥、scrypt、read/write scope、
  吊销）、写工具 confirm、快照回滚、审计钩子。
- 分配：端点（stdio + HTTP）；每客户端一把配对 key；scope 两级（read 默认 / write 显式）；
  审计查询 API。
- 必补工具：add_user_rules / remove_user_rules（软约束，走审核队列）、get_error_summary 升级
  （DLL 归因 + 错误历史）、get_rules_db_status；可选 get_mod_user_data / get_group_mods。
- 配对四步：启动 MCP → 匿名只读 → 签发 key → `rimforge mcp-config` 接入客户端。

## 页面清单（16 页）

| # | 页面 | 组 | 要点 |
| --- | --- | --- | --- |
| 1 | 工作台 | 管理 | 库矩阵（来源分列）+ 时间线 + 统计卡 |
| 2 | 排序 | 管理 | 三栏：详情缩略图 / 停用列表 / 活跃列表；diff 条 + 快照抽屉 |
| 3 | 模组 | 管理 | 分组树 + 五视图（全部/停用/重复/缺失/缺属性）+ 详情（描述/依赖图/Mod 设置） |
| 4 | 规则 | 管理 | 三层规则编辑器 + 冲突面板 |
| 5 | 诊断 | 维护 | 游戏日志（实时）/ 应用日志 / 错误聚类 + AI 侧栏 |
| 6 | AI 控制台 | 系统 | MCP 状态 + key 管理 + 审计时间线 + 软约束审核队列 |
| 7 | 更新 | 维护 | 本地版本不一致检测；Steam/GitHub 来源占位 |
| 8 | 补全 | 维护 | 缺失依赖清单 + Use-This-Instead（占位） |
| 9 | 残留清理 | 维护 | 孤儿目录 / 重复包名 / 共存版本 + 确认清理 |
| 10 | 贴图优化 | 维护 | DDS/ZSTD 管线（RimCrow 移植） |
| 11 | 传输 | 数据 | 六格式导入导出（ModList.xml/RimPy XML/RimSort JSON/Workshop ID/纯文本/RC-） |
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
  （watchdog 实时 tail 与 since_token 增量读取为后续增量项）
- **E 功能页**：文件搜索 / 残留清理 / 传输（六格式）/ 数据 + 工具（规则库管理卡）。✅
- **F 重后端 + 收尾**：贴图优化 / 补全 / 设置多 tab / 引导；全量回归（44 测试/ruff/mypy/build 全绿）。✅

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

## 已知边界（语义等价替代）

- Steamworks 客户端 IPC（RimSort SteamworksPy）：以 steam:// 协议引导与 SteamCMD 路径替代。
- todds 外部工具：RimForge 自有无损贴图管线已覆盖其用户语义。
- RimCrow 翻译覆盖语言包 / AI 别名批量生成：属 UI 装饰层，后续按需补。

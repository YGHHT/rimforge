# 排序域需求 —— MCP 排序 · 自行排序 · 三项目功能对齐

## 用户要求(最高优先级,贯穿全项目;实现与验收以此为准)

1. **AI 交卷 → 我确认 → 可回滚(必须有)**:外部 AI 通过 MCP 提交排序只产草稿,
   我在界面确认才落盘;落盘前自动快照,随时可回滚。
2. **我也能自己排序**:手动拖拽是主力,任何 AI / MCP 流程不得劫持手动排序。
3. **三个项目的功能要进来**:BetterModSort / RimCrow / RimSort,按**源码**对齐,不是抄 README。
4. **页面要适合这三个项目的用户工作流**:迁移用户一屏找到熟悉的入口。
5. **所有诊断按真实规则走,不要任何演示/假数据**;演示内容只在我开发者调试时用:
   调试模式 = 正常运行 + 所有调试内容(叠加,不脱离真实游戏);调试日志只从
   `data/debug/` 外部文件夹导入,绝不注入。
6. **软件自洽,不要传输页面,只进不出**:可以把其他软件的排序导入进来(格式全认);
   对外输出套件(rentry 清单分享、推荐清单导出)不做。
7. **界面塞得下**:不新增页面(定案 11 页);收纳三板斧 = 页签 / 浮层 / 条件显示;
   任何页面首屏不加滚动就能看全主干。
8. **AI 没有直接写盘和删文件权**:写 = 只产草稿;快照不需要独立页面;
   残留清理保留扫描但以浮层形式(模组冲突检查优先走 MCP)。
9. **要有游戏式功能引导**:用户安装进入不迷路,首次启动分步引导,可跳过、可重播。
10. 文档要写清楚:每个功能、每个组件;汇报要说人话。

> 状态:待实现。实现以本文为准;文末实现方案属建议性质,可调整但不得违背以上要求。
> 依据:三个参考项目的**源码级盘点**(非 README),关键事实均标注出处文件。
> 相关文档:页面规格 `docs/pages-spec.md`;调试模式规则 `docs/debug-mode.md`。

## 1. 用户原话(原始记录;后续追加的要求已并入首部清单)

1. 用户通过 MCP 进行排序。
2. 也可以用户自行排序。
3. 3 个项目(BetterModSort / RimCrow / RimSort)的功能也希望添加进去。
4. 但功能页面要适合这三个项目(用户工作流)。

## 2. 三参考项目源码盘点结论(事实依据)

### 2.1 BetterModSort(C# 游戏 内 Mod)

- **AI 排序输出的是软约束,不是完整顺序**(`AI/PromptBuilder.cs:86` BuildSortingSoftConstraintsPrompt):
  LLM 返回 `{"constraints": [{PackageId, LoadBefore[], LoadAfter[], IncompatibleWith[], IncompatibleReason?}]}`,
  只给"需要调整排位的 MOD"出约束;提示词明确"不必为所有 MOD 生成规则"。
- **注入方式**(`Hooks/ModManagerPatch.cs:147`):把软约束反射追加进 Mod Manager
  的 Manifest 规则列表,再触发原版排序(原版拓扑引擎执行最终排序);
  同时接管 Mod Manager / Prestarter 的自动排序按钮(`Hooks/ModManagerPatch.cs:134`、`PrestarterPatch`)。
- **Token 经济**(提示词与设置,`BetterModSortSettings.cs`):
  - 高密度清单格式:`序号. [PackageId] Name (Dep: … | Before: … | After: … | Incompatible: …)`;
  - **非嫌疑 MOD 省略 Before/After**(原版引擎本就会处理),嫌疑 MOD 才带规则明细;
  - 忽略 `ludeon.*` / `brrainz.harmony` 前缀;
  - 嫌疑 MOD 短描述:LLM 提炼 + 本地缓存,描述短于阈值(200 字符)直接跳过,并发 5;
  - 报错日志只取尾部(默认 8000 字符,防超上下文)。
- **谨慎互斥策略**:`LooseIncompatibleGuess`(默认关,提示词里注明误标会导致原版置红)、
  `IncompatibleFeedbackMode`(默认开:标 IncompatibleWith 必须用玩家语言填理由,且只在单侧填)。
- **报错归因五类 enricher**(`Core/ErrorAnalysis/Enrichers/`):CE 兼容、交叉引用、
  Def 配置、文件路径/工坊 ID、XML 源;+ DLL 栈帧反查(`Tools/DllLookupTool.cs`);
  归因结果存 `BetterModSort.Error.txt`(.prev 备份),供 AI 排序当输入。

### 2.2 RimCrow(Python + WebView)

- **排序器**(`backend/managers/mgr_sorter.py` OrderSorter):
  规则绑定的 MOD 合成**原子组**(AtomicGroup)→ 组间建**加权约束图**
  (边权按规则来源分级,`get_constraint_edge_weight`)→ 环检测与破环
  (移除边时可给出最短环路径描述,`_break_cycles`)→ 两种权重传播策略:
  `classic` 与 `edge-enhanced`(head/tail sizes);语言包组有专门前置处理。
- **规则体系**(`backend/managers/mgr_rules.py`):community + user + workshop 三来源,
  **来源优先级可调**(`change_rule_source_priority`),可按 MOD 排除某来源。
- **传输**(`backend/load_order/`):多格式解析 + import_check;
  RC- 分享码 = zlib(9) + urlsafe base64 + 校验和,条目含 packageId/workshopId/name(`share_code.py`)。
- **推荐清单导出**(`backend/managers/mgr_recommendation_export.py`):
  txt / markdown / docx(python-docx)/ pdf(reportlab CID 中文字体)/ image / clipboard,
  含来源名、游戏版本、语言包附录。
- 其他:AI 批量别名(分块/并发限流/进度,`backend/ai/`)、多人兼容检测(`mgr_multiplayer_compat.py`)、
  前端 features:workspace / load-order / mod / rules / profiles / package-transfer /
  supplement / texture-opt / file-search / mod-residue / ai / guide / settings。

### 2.3 RimSort(Python/Qt)

- **排序**(`app/sort/`):`topo_sort.py`(do_topo_sort + 环检测)、`alphabetical_sort.py`、
  `dependencies.py`(递归依赖/反依赖图)。
- **规则模型**(`app/models/metadata/metadata_structure.py:440-536`):每个 MOD 三层规则
  about_rules / community_rules / user_rules → overall_rules 并集合并
  (**优先级 About < Community < User**);除 load_before/after/incompatible/dependencies 外
  还有 **load_first / load_last 标志**(仅社区/用户规则可设);
  设置项 `use_moddependencies_as_loadTheseBefore`(把 modDependencies 当 loadAfter)。
- **Tier 分层**(`app/utils/constants.py:84+`):`KNOWN_TIER_ZERO_MODS`
  (Harmony/Prepatcher/原版本体与 DLC 等框架层,恒定最前置)、TIER_ONE、TIER_THREE;
  依赖编译时 tier 一/三参与排除(`CompiledDependencyData`)。
- **面板体系**(`app/windows/`,均派生 BaseModsPanel):duplicate mods、missing dependencies、
  missing mods、use-this-instead、workshop updater、github mods、modlist history、
  ignore json editor、runner。
- **导入导出**(`app/services/import_export_service.py`):ModsConfig.xml 读写、
  **rentry 清单报告**(带工坊预览图/直链、计算最大条数)、剪贴板报告。
- 外部数据库家族:community rules db、steam db、no_version_warning、use_this_instead
  (`app/models/metadata/metadata_mediator.py`)。

### 2.4 RimForge 排序域现状

| 能力 | 现状 |
| --- | --- |
| 手动排序 | ✅ 三栏(详情/停用/活跃)、拖拽、右键、Ctrl+S、冲突徽标 |
| 自动排序 | ✅ weighted-topological / alphabetical(`core/sorter.py`),TOP/BOTTOM 绝对前后置(`sorter.py:162` `_absolute_order`) |
| 规则类型 | ✅ loadAfter/loadBefore/incompatibleWith + TOP/BOTTOM + force 版(`core/models.py:39`);社区规则的 comment 已解析并在规则页展示 |
| MCP 读侧 | ✅ get_load_order / get_mod_info / get_mod_rules / get_conflicts / diagnose_load_order / 日志全家桶;**无 BMS 式高密度排序简报** |
| MCP 写侧 | ⚠️ sort_load_order(只会内置排序器)、preview_fix(仅启用/停用)、apply_fix / rollback;add_user_rules(BMS 软约束契约)**无 reason 字段**(现状盘点;目标态白名单见 §7.4——写面唯一=submit_load_order,其余移交 UI) |
| MCP 计划的用户可见性 | ❌ PlanStore 只活在 MCP 侧,用户看不到待确认计划 |
| 外部 AI 提交完整顺序 | ❌ 无工具入口——本需求核心缺口 |
| 归因 | ✅ 诊断页归因 + error_history(未与排序流串联) |
| 三项目功能复刻 | ✅ 批次 A–G(见 docs/roadmap.md) |

## 3. 需求条目

### A. 通过 MCP 排序(R1–R8,全文有效)

- **R1** 外部 AI 可提交完整排序:新增 MCP 写工具(建议名 `submit_load_order`),
  入参为完整加载顺序(有序列表)+ AI 排序理由 `note`;可选 `constraints` 软约束
  路径(BMS 语义,见 §7.5)。
- **R2** 提交不落盘,两段式:提交只产出待确认计划(plan:diff + 诊断警告 + plan_id)。
- **R3** 用户在界面上预览确认是硬要求:排序页显示待确认卡(note / 变更差异 /
  未知项 / 诊断警告),用户点「应用」才落盘;确认只发生在 UI——AI 侧
  `apply_fix`/`rollback` 已移出 MCP 面(§7.4)。
- **R4** 落盘前自动快照,可回滚(沿用现有快照/回滚,不得弱化)。
- **R5** 未知项与警告不静默:未知模组明确展示不丢弃(order 只保留已解析模组,
  原始未知条目另存 `unknown_from_input` 并在确认卡展示,见 §7.5);
  诊断警告不阻塞但必须完整展示。
- **R6** 诊断按真实规则(`core/diagnosis.py`),不注入假数据;调试模式叠加规则见
  `docs/debug-mode.md`(外部 AI 可读 `data/debug/` 真实日志辅助分析)。
- **R7** MCP 提交(`source=mcp`,带 plan_id)/ UI 确认与应用(`source=ui`)/
  回滚分两条路径(toast 撤销带 plan_id,备份页签恢复不带;均先快照)全部写
  审计,同 plan_id 串链可回放(§7.6)。
- **R8** 宽松解析:条目接受 packageId、模组名等写法,归一为标准 packageId。

### B. 用户自行排序(R9)

- **R9** 手动排序保持一等公民:三栏拖拽、右键操作、自动排序按钮、保存/快照
  流程一切照旧。任何 AI / MCP 排序流不得破坏或劫持手动排序;
  AI 计划待确认时,手动排序照常可用,两条路径互不阻塞。

### C. 三项目排序功能对齐(R10–R15)

**R10 排序器语义对齐(RimSort/RimCrow,排序质量的硬核心)**

| 项 | 依据 | 动作 |
| --- | --- | --- |
| Tier 分层:Harmony/Prepatcher/原版 DLC 等框架层恒定最前置 | RimSort `constants.py` KNOWN_TIER_ZERO_MODS | 移植 tier 清单(数据来源=内置硬编码清单+设置页可覆盖;社区库格式无 tier 字段,不承诺随库更新),自动排序时 tier zero 强制排最前 |
| load_first / load_last 规则(loadTop/loadBottom + comment) | RimSort `metadata_structure.py:455` | ✅ 已有:RuleType.TOP/BOTTOM + 排序器绝对前后置分组,comment 已解析展示;校验安置语义与 RimSort 一致(TOP 绝对最前 / BOTTOM 绝对最后) |
| 规则三层来源合并 About < Community < User | RimSort `metadata_structure.py:486` | 校验现有 merge 语义一致;不一致处以 RimSort 为准 |
| 原子组 + 加权约束图 + 破环可解释 | RimCrow `mgr_sorter.py` | 自动排序输出被移除的环边及其环路径描述(排序页/诊断可见);约束边按来源分级加权 |
| 排序策略选项 classic / edge-enhanced | RimCrow `mgr_sorter.py:373,445` | 策略下拉增加这两种传播策略(现有 weighted-topological 保留) |
| modDependencies 可当 loadAfter 用(开关) | RimSort `settings.py:117` | 设置项加入(默认与 RimSort 一致:关) |

**R11 MCP Token 经济(BetterModSort 语义,AI 排序的实用前提)**

- 新增读工具(建议名 `get_sort_brief`):按 BMS 高密度格式输出激活清单
  `序号. [PackageId] Name (Dep: … | Before: … | After: … | Incompatible: …)`;
  **非嫌疑 MOD 省略 Before/After**(嫌疑 = error_history ∪ 当前诊断命中 ∪ 用户显式
  标记;冷启动无历史时退回全量并置 `cold_start: true`,token 状态透明);忽略
  `ludeon.*`/`brrainz.harmony`;附带嫌疑 MOD 短描述与报错日志尾部(截断可配,
  默认 8000 字符);短描述提炼结果缓存(有 AI 通道时)。
- 目的:让外部 AI 用最少 token 拿到排序所需的全部信号——这是"通过 MCP 排序"
  实际可用的前提,不是锦上添花。

**R12 软约束带理由与谨慎互斥(BetterModSort 语义)**

- `submit_load_order` 的 `constraints` 字段含 `reason`(IncompatibleReason 语义),
  字段名与 BMS 契约**复数形式对齐**(`loadBefore[]` / `loadAfter[]` /
  `incompatibleWith[]`,类型见 §7.5);规则页与确认卡展示理由;仅在单侧填写,
  不双侧重复。独立 `add_user_rules` /
  `remove_user_rules` 工具移出 MCP 面(§7.4):AI 的约束经草稿提交,用户在确认卡
  「采纳为规则」落库,可删。
- 互斥标记默认严格(100% 确定互斥才允许);"宽松猜测"做成设置项(默认关)。
- 软约束应用路径保持 BMS 语义:约束注入 → **内置排序器执行最终排序**(不要求 AI 自己重排),
  与"AI 直接给完整顺序"并列,两种用法都走 R2–R5 的计划确认流。

**R13 规则库对齐(RimSort 规则库体系)**

RimForge 现状:`services/rules_db.py` 兼容 RimSort Community-Rules-Database 格式
(URL 可配、ZIP 下载、7 天过期自动刷新、comment 解析展示);外部 DB 家族
(`services/external_dbs.py`)已含 workshop_db / use_this_instead / no_version_warning /
rimworld_versions 四库。与 RimSort 源码(`databases_tab_controller.py`、
`rule_editor_panel.py`、`database_builder_tab_controller.py`)对比,差四件:

| 差距 | RimSort 依据 | 动作 |
| --- | --- | --- |
| 每库 **4 种来源模式**:none / github 仓库 / URL / 本地文件 | `databases_tab_controller.py:21` `_SOURCE_VALUES` | 规则库与外部 DB 的来源从"单一 URL"扩展为四模式;github 模式复用已有 Git 源服务 |
| **应用内规则编辑器** | `rule_editor_panel.py` RuleEditor(表格编辑规则/注释、从元数据填充、拖入 MOD、按来源保存) | 规则页升级:用户规则可视编辑(含 comment),社区规则可"覆盖"(用户规则覆盖同目标条目),不必手写 JSON |
| **规则库构建器** | `database_builder_tab_controller.py`(compare / merge / build,可 steamcmd 批量下载扫描全量 MOD) | 待办(单列任务):先做 compare/merge 本地构建,steamcmd 扫描复用现有 SteamCMD 服务 |
| 规则**来源优先级可调** | RimCrow `mgr_rules.py` `change_rule_source_priority` | 设置项:About/社区/用户的优先级顺序可调(默认 About < 社区 < 用户) |

**R14 三项目其余功能映射**

| 来源 | 功能 | 现状 | 动作 |
| --- | --- | --- | --- |
| BetterModSort | 报错归因五类 enricher + DLL 反查 + 错误历史 | ✅ 诊断页 + error_history | 已覆盖;归因数据即 R11 嫌疑来源 |
| BetterModSort | 排序结果导出 RimSort 格式 | ❌ | **不做**(只进不出;对外仅保留「复制排序」纯文本) |
| RimCrow | 多格式清单**导入**、备份 diff、RC- 分享码导入 | ✅ | 已覆盖(导入十格式,排序页「导入清单」浮层);**导出不做**(自洽定位) |
| RimCrow | 推荐清单导出(txt/md/docx/pdf/image) | ❌ | **不做**(自洽定位:只进不出) |
| RimCrow | 多人兼容检测 | ❌ | 待办(低优先级) |
| RimSort | 三栏拖拽手动排序 | ✅ | 已覆盖 |
| RimSort | 社区规则库 / No Version Warning / use-this-instead / steam db | ⚠️ 库已装、格式兼容、comment 已展示;来源模式/编辑器/构建器缺 | 详见 R13 |
| RimSort | 排序对比(diff) | ✅ 快照差异(语义等价 modlist_history) | 已覆盖 |
| RimSort | rentry 清单报告(带工坊预览图) | ⚠️ rentry 已有,仅用于日志 | **不做**(自洽定位);日志上传保留 |
| RimSort | duplicate / missing 面板 | ✅ 诊断页(重复包 ID/缺依赖) | 已覆盖 |

### D. 功能页面规划(R15)

> **全部 11 页的逐组件规格见 `docs/pages-spec.md`**(本节只留规划原则与取舍;
> 16 → 11 的演进记录与逐行迁移对账见本节末尾与 `docs/pages-spec.md` §16)。

**总原则:不新增页面。** 现有 11 页四组(管理/维护/实用/系统)已够,
三项目功能全部以"页内区块"归位;页面 = 任务域,不按"来自哪个项目"分页;
每个功能有唯一的"语义的家",其他页面只放指引;迁移用户按"想干什么"
一跳找到入口(引导页放对照卡)。三项目的逐界面结构见 §9 附录。

**管理组**

| 页面 | 容纳的三项目功能 | 现状/动作 |
| --- | --- | --- |
| 工作台 | RimCrow workspace 总览;**AI 卡**:MCP 状态、待确认计划数、审计摘要(BMS 的 AI 排序入口指引) | 总览已有;AI 卡待补 |
| 排序 | RimSort 三栏拖拽 ✅ + 内置自动排序 ✅ + **AI 待确认计划卡**(R1–R3)+ 破环解释(RimCrow)+ use-this-instead 提示(RimSort 详情区) | 三栏已有;计划卡/破环解释待做 |
| 模组 | RimSort 面板家族的家:列表+用户数据(标签/颜色/备注/分组)✅、**use-this-instead 替代卡**(数据已有,展示待补)、RimCrow AI 批量别名(待办) | 用户数据已有 |
| 规则 | 三来源列表 ✅ + **规则编辑器**(RimSort RuleEditor 语义)+ 来源优先级可调(RimCrow)+ 软约束理由(BMS)+ 冲突页签 ✅ | 编辑器/优先级待做(R13) |

**维护组**

| 页面 | 容纳 | 现状/动作 |
| --- | --- | --- |
| 诊断 | BetterModSort 报错归因五类 ✅ + 实时 tail ✅ + 故障排除 + 应用日志 | 已覆盖;AI 排序的数据源 |
| 更新 | RimSort workshop updater ✅ + Git 源更新 | 已覆盖 |
| 补全 | **外部 DB 家族 + 规则库来源四模式配置**(RimSort databases tab 的家)+ SteamCMD/Git 下载管理 + 规则库构建器(待办) | 库已有;来源模式待做(R13) |

**实用组**

| 页面 | 容纳 | 现状/动作 |
| --- | --- | --- |
| 贴图优化 | RimSort todds 语义 ✅ | 已覆盖 |
| 文件搜索 | ✅(ignore 编辑器=页内「忽略规则」浮层) | 已覆盖 |

**系统组**

| 页面 | 容纳 | 现状/动作 |
| --- | --- | --- |
| 设置 | 路径/环境/外观/**调试模式** ✅ + 新增:排序策略默认值、tier、来源优先级、宽松互斥开关 | 部分待做 |
| 引导 | 游戏式引导·教程库([MO2] tutorials 架构 + [RC] data-tour):首启五步自动放;主题教程挂对应页面(排序/冲突/AI 排序);步骤=配置数组(text+target+wait:点击任意处/点目标控件/等真实事件,可降级兜底);蓝框=只看、绿框=点它继续;跨页接续;随时跳过;另有「这是什么」说明模式;引导中心=教程库入口+迁移对照。细节见 pages-spec §14 | 待补:TourOverlay + 引导页改造 |

**两个明确取舍**

- **不建独立"AI 控制台"页**:MCP 配对/密钥放设置,AI 状态与待确认计划数放
  工作台卡,确认动作发生在排序页确认卡——AI 排序的确认本来就该发生在排序语境里。
- **规则库构建器归补全页**(它已是 DB 家族管理页),不进规则页。

**MCP 读写分配铁律**

- 读(AI 看数据)不需要页面:服务/密钥在设置→MCP,审计在设置→MCP,状态摘要在工作台 AI 卡。
- 写(AI 改数据)一律"只产草稿、确认才落盘":排序/启停→排序页待确认卡;软约束→规则页
  (带理由,可删);拒绝=忽略草稿(内存态,重启即清)。AI 永远没有直接写盘与删文件权。

**取消页去向(演进:16 → 13 → 11 页;逐行迁移对账见 `docs/pages-spec.md` §16)**

- **快照页取消**:并入排序页工具侧栏「备份」页签:最近 8 条 + 「显示全部」全量展开
  (复制清单/恢复,恢复前自动备份)——对齐 RimSort Modlist History 弹层语义;
  data 目录备份/恢复归设置→高级,逐组件见 pages-spec §12。
- **传输页取消**([RS] File 菜单语义 + **自洽定位:只进不出**):导入=排序页
  「导入清单」浮层(十格式全认=其他软件的排序搬进来);导出仅「复制排序」(纯文本);
  rentry 清单分享、推荐清单导出等对外输出套件**不做**;模组 zip 归模组页
  (导出=详情按钮,导入=工坊 tab)。
- **残留清理页取消**([RC] 弹窗语义):模组页「残留扫描」浮层(三段结果+删除+
  模组设置清理+「打开 Mods 目录」)。
- **AI 控制台 / 数据 / 工具页取消**:归宿见 pages-spec §16 全量迁移表
  (MCP 配对→设置,MCP 状态/审计摘要→工作台 AI 卡,审核队列→排序页确认卡,
  RC- 导入→导入浮层,ignore 编辑器→文件搜索浮层)。
- 最终 **11 页**:管理 4(工作台/排序/模组/规则)+ 维护 3(诊断/更新/补全)+
  实用 2(贴图优化/文件搜索)+ 系统 2(设置/引导)。砍壳不砍功能,数据源全部不变。

## 4. 流程(通过 MCP 排序)

```
外部 AI:get_sort_brief(高密度清单+嫌疑短描述+错误尾部,省 token)
        ↓ 本地推算
唯一出口 submit_load_order,两种用法(BMS 契约兼容,§7.5):
  用法一(软约束):submit_load_order(constraints 含 reason)
                  → RimForge 注入约束,内置排序器重排(BMS 语义,不要求 AI 自排)
  用法二(完整顺序):submit_load_order(order, note)
  同给两者 → order 优先,constraints 存档为理由,与 order 冲突的条目进 warnings
        ↓ 创建 Plan(proposed;解析归一 → 未知项进 unknown_from_input 明确展示
           → 新顺序上跑真实诊断;不落盘)
用户:排序页「AI 排序待确认」卡 → 应用 / 忽略
  (确认只发生在 UI;AI 无确认/回滚工具——apply_fix/rollback 已移出 MCP 面,§7.4)
        ↓ 确认(重算 diff,含未保存拖拽 → stale 提示「将覆盖 N 处手动改动」二次确认)
拍快照 → 写入 ModsConfig.xml → 审计留痕(提交=mcp,确认=ui,同 plan_id 串链,§7.6)
        ↓ 需要时
用户在应用成功 toast「撤销」或排序页「备份」页签恢复 → 回到确认前状态(恢复前先快照)
用户自行排序:与上述并行可用,互不阻塞(R9)
```

## 5. 验收标准

**功能验收(R1–R15)**

1. AI 只 `submit_load_order` 不确认 → ModsConfig.xml 不变。
2. 排序页待确认卡可见 note / 完整 diff / 未知项 / 诊断警告(=出参 `issues[]`,
   确认卡清单与提交出参一致);确认时才拍快照(submit 出参无 snapshot_id,只有
   base_fingerprint);应用后 ModsConfig.xml 与提交顺序一致(经归一),且存在
   本次快照。
3. 确认后用对应快照可回滚到确认前状态。
4. 含未知模组的提交不报错、不静默丢弃:plan.order 只含已解析项,原始条目存
   `unknown_from_input`;确认卡显示「本次提交含 N 个未知项,已忽略」,并明示
   **应用后这些项不在加载顺序里**(§7.5);`warnings` 中未知项仅一句汇总行
   (明细不逐条重复,§7.5)。
5. AI 计划待确认期间:手动拖拽、自动排序、保存全部照常可用(R9)。
6. `get_sort_brief`:输出 BMS 高密度格式;非嫌疑 MOD 无 Before/After 字段;
   嫌疑 = error_history ∪ 当前诊断命中 ∪ 用户标记;冷启动退回全量并置
   `cold_start: true`;日志尾部默认 8000 字符截断。
7. tier zero 模组(Harmony 等)在自动排序结果中恒在最前;
   load_first/load_last 规则生效;破环时输出被移除的环边描述。
8. 软约束路径:`submit_load_order` 附 `constraints`(含 reason)→ 确认卡
   「采纳为规则」→ 用户规则生效,后续排序结果遵循新约束;理由在规则页可见;
   order 与 constraints 同给时 order 优先、冲突条目进 warnings(§7.5)。
9. 规则库:四种来源模式(none/github/URL/本地文件)可切换生效;
   规则页可不写 JSON 地编辑用户规则(含 comment),覆盖社区条目后排序生效;
   社区/用户优先级可调且排序结果随之变化。
10. 页面:工作台 AI 卡显示 MCP 状态与待确认计划数;**首次启动游戏式五步引导**
    (TourOverlay,data-tour 聚光,可跳过可重播),引导页含迁移对照;不出现独立
    AI 控制台入口(R15)。
11. 重启应用后未确认计划消失(计划存内存,不落地);UI 侧引用旧 plan_id 得
    `PLAN_NOT_FOUND`(提示计划已失效);**外部 AI 侧无 plan_id 入口**,重启后
    重新 get_sort_brief + 重新 submit_load_order。
12. 各步在审计日志可查:提交记 `source=mcp`(带 plan_id),确认/应用记
    `source=ui`,回滚按 §7.6 两条路径记(toast 撤销带 plan_id 且恢复前先
    快照;备份页签恢复不带 plan_id);同一 plan_id 的完整链可回放。
13. **手动改动保护(R9×R2,含未保存)**:计划生成后手动拖拽(**无论是否保存**)
    → confirm 返回 `stale: true` + `manual_changes: N`,确认卡显示「将覆盖你
    之后的 N 处手动改动(含未保存)」,二次确认才应用;无改动时正常一步确认;
    未保存的拖拽不许被静默丢弃。
14. **草稿不碍事**:草稿待确认期间,排序列表任意行可正常拖拽,行内 badge 标注
    AI 建议改动,拖拽响应无额外延迟(批次 H 手测项,500 条模组)。

**横切验收**

15. **调试纯叠加**:删除 `data/debug/` 全部文件后,调试模式日志区为空且不报错;
    全流程无任何演示数据出现在生产路径(测试见 test_debug_mode.py)。
16. **首屏硬约束**:11 页逐页在 1366×768 下首屏无滚动条(信息预算逐页对账,
    pages-spec §17)。
17. **回滚半径**:任意 AI 草稿应用后,≤3 次点击回到应用前状态(应用成功 toast
    的撤销按钮 / 备份页签恢复),快照列表可见该次记录。
18. **白名单可测**:stdio 通道持 write key 调 `submit_load_order` → `FORBIDDEN`;
    HTTP 同 key 正常产草稿;preview/apply/rollback/规则写工具在 stdio 与 HTTP
    的 AI 工具清单中均不可见。
19. **全量回归**:pytest / ruff / mypy / 前端 build 全绿。

## 6. 实现方案(建议)

| 件 | 内容 |
| --- | --- |
| `tools/read/__init__.py` | 新增 `get_sort_brief` 高密度排序简报(R11) |
| `tools/write/__init__.py` | 新增 `submit_load_order`(constraints 含 reason,产草稿不落盘);**白名单收紧**:去掉 `apply=true` 直写,preview_fix/apply_fix/rollback/add_user_rules/remove_user_rules 移出 MCP 面移交 bridge(R12) |
| `tools/registry.py` + 服务层 | write scope 仅 HTTP 通道授出;stdio 只授 read(同进程约束,§7.4);错误码增 `PLAN_NOT_FOUND` |
| 诊断页引导修复(J 批) | bridge `create_fix_plan(actions, source="ui")`:v1 仅 missing_dependency(已装未启用)→ **传递依赖闭包 enable_mod**;**复用 plan 创建管线**与两段式 confirm_plan(不写第二套);`plan.kind="fix"`,不进排序页横幅(就地内联确认卡);应用成功后自动重跑诊断 |
| `core/models.py` + `core/sorter.py` | tier 清单(`constants.py` 移植 RimSort 语义,硬编码+设置覆盖);破环输出环边描述;策略选项 classic/edge-enhanced;校验 TOP/BOTTOM 安置语义(R10) |
| `core/plan.py` + `services/snapshots` | Plan 生命周期字段(status/source/note/reasons/base_fingerprint/unknown_from_input/applied_*);应用历史;快照环形保留 20 份+14 天(§7.1) |
| `services/rules_db.py` + `services/external_dbs.py` | 来源四模式(none/github/URL/本地文件);规则页用户规则编辑与社区条目覆盖;来源优先级设置(R13) |
| `api/bridge.py` | `list_plans` / `confirm_plan`(应用前重算 diff,手动改动→stale 二次确认)/ `reject_plan`(与 MCP 共享同一进程内 `PlanStore`);`confirm_plan` 走快照+落盘路径;承接 apply_fix/rollback 的 UI 动作 |
| 排序页 | ①「AI 排序待确认」**横幅**(有草稿才出现:查看/应用/忽略;查看开浮层见明细)——不常驻,首屏不变;行内 badge;策略下拉扩展;破环解释走 toast/问题条目。②「导入清单」浮层(十格式全认,只进不出,见 pages-spec §11);rentry 日志上传留诊断页 |
| 规则页 | 软约束理由列;规则编辑器(用户规则带注释可视编辑,覆盖社区条目) |
| 工作台 / 引导页 | AI 卡(MCP 状态+待确认计划数+审计摘要);「从其他工具迁移」对照卡(R15) |
| 文档 | 本文件 + MCP 工具描述写明流程 |

## 7. 实现约束(架构决定;实现与验收同受约束)

十条用户要求不是并列关系,是三层:**信任层(要求 1、8)** AI 只产草稿、人拍板、可回滚;
**能力层(3、5、6)** 真实数据、三家规则、只进不出;**体验层(2、4、7、9)** 拖拽优先、
迁移友好、11 页塞得下、有人带。以下五个决定把三层钉死;在这三个骨架上填充,
不容易跑偏。

### 7.1 草稿是一等公民(约束要求 1/2/8)

- `ChangePlan` 增补生命周期:`status: proposed → reviewed → applied → rolled_back`
  (UI 打开明细浮层即 `proposed → reviewed`);`kind: "sort" | "fix"`(minor 增补——
  sort=排序交卷,fix=诊断页引导修复;排序页横幅只显示 kind=sort,fix 就地内联确认);
  `source`(`mcp`/`ui`);`note`
  (AI 一句话理由);`reasons[]`(逐条 move 理由,可空);`issues[]`(对 after
  顺序**跑真实诊断的产物**,复用 §7.2 的 Issue 统一对象——确认卡的"诊断警告"
  就是它);锚定 `base_fingerprint`(提交时当前顺序 hash,confirm 时做 stale
  校验——快照**不在 submit 时拍**,confirm 落盘前才拍,R4 不变)+ `before`
  (提交时锚点顺序,**仅已解析子集**,与 §7.5 出参的 `before` 同口径——§7.6
  stale diff `diff(plan.before → current_order)` 的硬依赖,没有它精确 diff
  无从执行);`order` 只保留
  已解析模组,`unknown_from_input` 另存原始未知条目;补 `applied_snapshot_id` +
  `applied_at`。
- PlanStore 增**应用历史**:consume 不再等于删除,applied/rolled_back 的计划留在内存
  历史,供工作台计数、审计串链、应用成功 toast 的撤销按钮。
- 快照保留双闸:环形 **20 份** + **14 天**,先到先淘汰(`snapshots.rotate` 增加 count
  参数,设置→高级可改)。确认落盘前自动快照保持不变。
- 草稿**永不进排序主布局**:待确认只出横幅(查看开明细浮层),主列表行内 badge 标
  「AI 建议动过」,拖拽热区不受任何影响。几百条模组 → 排序列表虚拟滚动,拖拽流畅度
  是批次 H 的手测项。

### 7.2 诊断单一出口(约束要求 3/5)

- 统一诊断对象 `Issue`:severity / type / message / evidence / suggestion /
  `rule_source`(About / community / user / constraint / log)。
- 三项目差异落在**规则集**里,不落在代码路径里:BetterModSort 软约束、RimCrow 原子组
  权重、RimSort 三层规则全部汇入同一排序/诊断引擎;UI 与 MCP 只读这一个出口,
  不存在第二条诊断通路——"诊断按真实规则走"由结构保证,不由纪律保证。

### 7.3 调试纯叠加(约束要求 5)——已落地

- `Bridge._attach_debug_logs` / `_detach_debug_logs` 只在正常数据流**旁路**挂/摘
  `data/debug/` 日志;无内置回落、无 mock 分支、无任何演示数据进生产代码路径。
- 断言见 `tests/test_debug_mode.py`:无文件 → 空且不报错;有文件 → 逐行对应;
  关闭 → 仅移除调试项、真实数据原样保留。

### 7.4 MCP 白名单与同进程 PlanStore(约束要求 1/8)

- **HTTP 通道(127.0.0.1:18971)是配对主通道**:由 GUI 进程托管线程
  (`make_http_server` 返回 uvicorn+thread),与 Bridge 共享**同一进程内 PlanStore
  单例**(`build_registry` 传入 `self.plans`)。确认闭环必须有 UI 进程在场,所以
  **write scope 只经 HTTP 通道授出**;stdio 子进程(`rimforge serve-mcp` 是独立
  进程,内存不共享)只授 read scope——它没有 UI 可确认,物理上交不了卷。
- MCP 工具白名单(AI 可见全集):
  - **读**:get_active_mod_list / get_load_order / search_mods / get_mod_info /
    get_mod_rules / get_conflicts / diagnose_load_order / list_log_files /
    read_log_blocks / get_error_summary / get_rules_db_status / get_mod_user_data /
    get_group_mods / **get_sort_brief(新)** / get_texture_status /
    get_alias_brief / get_language_packs / **get_harmony_report(新)** /
    **get_mod_categories(新)** / **get_texture_conflicts(新)** / list_snapshots
  - **写(唯一)**:`submit_load_order` —— 产草稿,不落盘。
- 移出 MCP 面(批次 H 落地,移交 bridge/UI):preview_fix / apply_fix / rollback /
  add_user_rules / remove_user_rules;`sort_load_order` 去掉 `apply=true` 直写路径。
  软约束改为 `submit_load_order` 的 `constraints` 字段(BMS 契约形状,含 reason),
  用户在确认卡「采纳为规则」一键落用户规则——AI 影响规则,但永远经草稿。
- 权限模型比约定可靠:白名单是**注册层面**的,不在工具内部判 if。

### 7.5 MCP 工具契约(外部 AI 依赖面;变动需升 minor 版本)

统一出参信封:成功返回工具载荷;失败返回 `{code, message, detail}`
(ErrorCode 稳定码,永不带 traceback)。

**submit_load_order**(唯一写工具)

- 入参:`order?: string[]`(目标 packageId 全序;**与 constraints 至少其一**)。
  **`order` 是"目标启用列表全序",语义等同"重启游戏后我希望看到这份清单"**:
  列进去的模组会被启用,**未列出的已解析模组会被禁用**(进 `changes[]` 的
  `op: "remove"`)。AI 必须先 `get_active_mod_list` 拿到当前启用全集,把"保持
  不变"的模组也原样列进去,只调整想动的部分——只交"想动的几个"会把其余全部
  禁掉。
  `constraints?: [{package_id: string, loadBefore?: string[], loadAfter?: string[],
  incompatibleWith?: string[], incompatibleReason?: string}]`(**字段名与 BMS
  契约复数形式对齐**,LoadBefore[] 语义;随草稿给用户采纳);`strategy?`
  ("weighted-topological" | "classic" | "edge-enhanced");`note?`(一句话理由,
  ≤200 字);`reasons?: [{package_id, reason}]`;`source_model?`(AI 模型自报,
  审计用)。
- **order × constraints 优先级**:同给 → **order 优先**,constraints 仅作理由
  存档,与 order 冲突的条目进 warnings;只给 constraints → 注入约束后由内置
  排序器重排(BMS 语义);只给 order → 直接成稿。
- 出参:`{plan_id, base_fingerprint, before, after, changes[], warnings[],
  unknown_ids[], issues[]}`(成功即返回本载荷;**没有 `accepted` 布尔**——
  失败走错误码信封,不存在 `accepted: false` 分支;未来若做部分接受再加)。
  - `changes[]` = `[{op: "move" | "add" | "remove", package_id: string,
    from?: int, to?: int}]`:`move` = before/after 都在但位置变了
    (**from 指在 before 里的索引,to 指在 after 里的索引,0 基**);`add` =
    before 无 after 有;`remove` = before 有 after 无。与 `core/plan.py`
    `_diff` 现有输出一致。确认卡 diff 即渲染此结构。
    **与 `reasons[]` 区分**:changes 描述"动什么",reasons 描述"为什么"
    (AI 给的逐条理由),两者无关联。
  - **统一口径(防噪声 diff)**:`before` / `base_fingerprint` / `changes[]`
    **全部只含已解析模组**——未知项不产生 `remove` 条目(它不是 AI 的意图,
    是自动旁置),其去向只走 `unknown_ids` + 确认卡单独一行「应用后 N 个
    未知项将不在加载顺序里」。AI 复盘 changes 时看到的每一条 remove 都是
    自己(或用户)的真实意图,不会把未知项消失误读成"我移除了它"。
  - `base_fingerprint` = **提交时当前顺序(仅已解析部分)的 hash**,只用于
    confirm 时 stale 校验(§7.6);submit **不拍快照**——快照只在 confirm
    落盘前拍(R4 语义不变),出参里没有 snapshot_id,避免被误当回滚锚点。
  - `before` = 提交时锚点顺序(即 fingerprint 对应的那份,**已解析子集**);
    `after` = 提交的目标全序(同样只含已解析)。都不是"回滚前后"。
  - `unknown_ids` = 结构化未知条目清单(机器可读)。
  - `warnings` = **提交层软提示汇总,每条一句话**:未知项是其中一条汇总行
    「本次提交含 N 个未知模组,见 unknown_ids」(明细不逐条重复);
    order×constraints 冲突每条各一行。
  - `issues[]` = 对 `after` 顺序跑**真实诊断**的结果(诊断引擎输出,复用 §7.2
    的 Issue 对象:severity/type/message/evidence/rule_source)。与 warnings
    分工:**issues 是诊断产物,warnings 是提交层软提示**——AI 交卷时据此知道
    "我这条排序引发了几条警告",确认卡展示的诊断警告与之一致。
- **未知项应用后状态(写死,别靠猜)**:`after` 与落盘的 ModsConfig **只含已解析
  模组**——物理存在但扫描不到的 mod,应用后**不出现在加载顺序中**;确认卡
  明示「应用后 N 个未知项将不在加载顺序里」。不强行保留在末尾(保不准它该不该
  在);这是"诚实且安全"的取舍,快照可救。
- **拒收边界(结构性错误才拒)**:`order` 与 `constraints` 都缺 / ID 重复 /
  超限 → `INVALID_ARGUMENT`;**内容性软错误不拒收**——未知项进 unknown_ids,
  确认卡显示「本次提交含 N 个未知项,已忽略」,用户自行决定(R5+R8 宽松解析;
  拒收会逼 AI 重新 get_load_order 重排,冷启动容易循环)。
- 错误:`INVALID_ARGUMENT`(结构性错误,见上);`FORBIDDEN`(无 write scope,
  含一切 stdio 会话)。

**get_sort_brief**(R11 高密度简报)

- 入参:`{strategy?, log_tail_chars?: int = 8000}`。
- 出参:`{version, load_order[](dense 行格式), suspects[], rules_digest, log_tail,
  cold_start: bool}`(嫌疑定义见 7.6)。
  - `suspects[]` = `[{package_id: string, source: "error_history" | "diagnosis" |
    "user", hits: int}]`——对象而非裸 ID 数组:AI 要能展示"为什么是嫌疑";
    `hits` 是该来源命中的错误/诊断条数。
- 错误:`INVALID_ARGUMENT`(log_tail_chars 超上限)。

**constraints 字段**(原 add_user_rules 的契约位)

- 形状:`[{package_id: string, loadBefore?: string[], loadAfter?: string[],
  incompatibleWith?: string[], incompatibleReason?: string}]`(与 BMS 契约
  字段名复数形式对齐);采纳后进用户规则,reason 在规则页可见。
- 错误:未知 packageId → 不报错,进 unknown_ids(宽松语义,同 BMS)。

**错误码(新增 + 语义明确化)**

| 码 | 场景 |
| --- | --- |
| `PLAN_NOT_FOUND`(新增) | **UI 侧** confirm/reject 引用了不存在或已消费的 plan_id(提示"计划已失效")。**此码不会从 AI 工具返回**——AI 无任何接受 plan_id 的工具(§7.4),不存在"AI 重启后重试旧 plan_id"的路径 |
| `FORBIDDEN`(已有) | scope 不足(write scope 走 stdio 通道等) |
| ~~`PLAN_MISMATCH`~~ | **废弃**:计划锚从 snapshot_id 改为 `base_fingerprint`,过期检测走 stale 流程(§7.6),此码不再产生 |

> 注:AI 侧**没有** confirm/apply 类工具(§7.4);`confirm_plan` / `reject_plan`
> 只从 UI 发起(bridge 方法,入参见 §7.6),外部 AI 无从触碰确认动作。
> **AI 也没有 plan 状态查询工具**:计划被 UI 拒绝或过期后 AI 无感知(v1 接受);
> AI 重复 submit 会产生多个待确认卡,由用户忽略多余的。AI 重启后的正确动作:
> 重新 `get_sort_brief` → 重新 `submit_load_order`,不要复用旧结果。
>
> 实现注(契约已冻结,H 批落地时定,不影响 schema):① `warnings` 中
> "order×constraints 冲突"的判定规则(例:constraints 称 A loadBefore B 而
> order 中 B 在 A 前 → 冲突)在实现时写死;② `suspects[]` 同一 mod 命中多
> 来源 = **每个来源一条对象**(结构简单,AI 易按 source 汇总);③
> `order: []` 空数组 = "全部禁用",合法但几乎必是 AI 失误 → **直接
> `INVALID_ARGUMENT`**,真要清空由用户在 UI 手动做;④ **并发 confirm**:
> PlanStore 消费原子化(锁),两个客户端同时 confirm 同一 plan → 第一个成功、
> 第二个 `PLAN_NOT_FOUND`(已被消费)。

### 7.6 语义细则(容易含糊的三处)

- **审计 source 规则**:`submit_load_order` 记 `source=mcp`(带 plan_id);确认/
  拒绝/应用记 `source=ui`(同 plan_id 串链)。**回滚拆两条路径记**:
  ① 应用成功 toast「撤销」→ `source=ui` + **带 plan_id**(链闭环:mcp 提交 →
     ui 确认 → ui 撤销),恢复前**先自动快照**——否则回滚本身不可回滚,
     违反"后悔随时滚回去";
  ② 备份页签恢复任意快照 → `source=ui` + **不带 plan_id**(通用快照恢复,
     与计划无关),恢复前先自动快照(§12 已有)。
- **嫌疑 MOD(R11)**:`error_history ∪ 当前诊断命中 ∪ 用户显式标记`;冷启动退回
  全量清单并置 `cold_start: true`(信息量不归零,token 状态透明)。
- **tier 清单(R10)数据来源**:RimSort `KNOWN_TIER_ZERO_MODS` 为代码内硬编码,
  Community-Rules-Database 格式无 tier 字段(已核对 metadata_structure)。
  → tier = 内置清单 + 设置页可覆盖,**不承诺随社区库更新**。
- **手动改动保护(R9×R2,含未保存)**:confirm_plan 签名
  `confirm_plan(plan_id, current_order?, confirm_overwrite?: bool = false)`——
  `current_order` 是 UI 当前工作区顺序(**含未保存拖拽,UI 恒传;只含已解析
  模组子序,UI 过滤未知项后传入**,与 before/after 同口径);stale 判定全在
  服务端:`N = diff(plan.before → current_order)` **条数**(= move + add +
  remove 条目数,与确认卡 changes[] 一一对应;未传时退化为
  diff(plan.before → 已保存顺序),以指纹判变化)。
  **两段式应用**:stale 且 `confirm_overwrite=false` → 返回
  `{stale: true, manual_changes: N}` 并**不应用**,确认卡显示「将覆盖你之后
  的 N 处手动改动(含未保存)」;二次确认 = UI **再调一次同工具**(
  同样带 `current_order`)并传 `confirm_overwrite=true`,服务端此刻才应用。
  无 stale 时忽略 `confirm_overwrite` 一步应用。v1 不做"基于当前顺序重放"。
  **成功返回(bridge 层载荷,不属 §7.5 MCP 契约)**:
  `{applied: true, snapshot_id: str, applied_order_len: int, overwritten: int}`——
  `snapshot_id` 是**确认落盘前**自动拍的那份快照(应用成功 toast 的「撤销」就拿它恢复);
  `applied_order_len` 供 toast 文案"已应用 N 条";`overwritten` = 第二次调用重算后
  实际覆盖的手动改动数(stale 已 ack 时),toast 文案「已应用,覆盖 N 处」,无覆盖为 0。
  toast 撤销走专用入口 **`undo_plan_apply(plan_id)`**(按 `applied_snapshot_id` 恢复,
  恢复前先快照,审计 `source=ui` + plan_id);`restore_snapshot(snapshot_id)` 保持
  通用恢复(不带 plan_id),两方法并存。
  `reject_plan(plan_id)` 单参:拒绝即从 PlanStore 删除该计划并审计
  (`source=ui`),不落盘。
  口子必须关死:用户拖了没保存 + AI 计划应用 = 那些拖拽被覆盖,**必须**在
  N 里可见并提示,不许静默丢弃(违反 R9 手动排序一等公民)。

## 8. 非目标 / 后续待办

- **对外输出套件不做**(自洽定位,只进不出):rentry 清单分享、推荐清单导出(docx/pdf/image)。
  多人兼容检测:待办,单列任务
- 内置排序器推倒重写:只做 R10 的语义增强,不换架构
- 清单导入(十格式,见 pages-spec §11)与模组 zip 导入导出功能改动(已完成,保持现状)

## 9. 附录:三项目 UI 结构实录(逐界面 · 逐组件)

> 事实记录,出处标注到文件。三种 UI 范式:**RimCrow = 单主屏 + 顶栏 + 浮层群;
> RimSort = 菜单栏 + 多面板 + 设置 9 tab;BetterModSort = 游戏内原版 UI 注入**。
> 第四参考 [MO2] 的界面细节(主窗口骨架/列表状态着色/标记滚动条/右键菜单/
> 详情对话框/主题/引导浮层视觉)记录在 `pages-spec.md` §15,此处不重复。

### 9.1 BetterModSort(游戏内注入,界面少而深)

**① 原版模组列表(被 Harmony 接管)**

| 组件 | 行为 | 出处 |
| --- | --- | --- |
| 「自动排序」按钮 | 点击被 `Sort_Prefix` 拦截改走 AI 流程(而非原版排序) | `Hooks/ModManagerPatch.cs:134` |
| 右键 FloatMenu | 复制/调试入口 | `BetterModSortMod.cs:141` |
| 列表置红 | IncompatibleWith 命中时原版直接置红拒绝排序(提示词因此要求谨慎) | `AI/PromptBuilder.cs:191` |

**② Dialog_AILoading(AI 进度窗)**

| 组件 | 内容 | 出处 |
| --- | --- | --- |
| 状态文本 `_statusText` | 逐阶段更新:收集结构 → 提炼描述 → 生成软约束 → 拓扑排序 | `AI/Dialog_AILoading.cs:500` |
| 关闭按钮 + 等待动画(点号) | `BMS_AILoading_BtnClose` / `BMS_AILoading_Waiting` | `Dialog_AILoading.cs:505-516` |

**③ 原版设置窗口注入(`DoSettingsWindowContents`)**

| 分组 | 组件 | 出处 |
| --- | --- | --- |
| 主 LLM | Provider 下拉(OpenAI/Anthropic/Gemini/DeepSeek/SiliconFlow,切换预填默认模型)、BaseUrl(带默认 URL 提示)、ApiKey、ModelName、MaxTokens、UseStreaming 复选 | `BetterModSortMod.cs:100-155` |
| 摘要模型 | UseSeparateSummaryModel 复选 + SummaryLLM 同套配置 + MaxConcurrentSummaryRequests(默认 5) | `BetterModSortSettings.cs:19-26` |
| 功能开关 | EnableAISorting(默认关)、EnableRimSortExport(排序后导出 RimSort XML)、LooseIncompatibleGuess(默认关)、IncompatibleFeedbackMode(默认开,必填理由)、EnableDebugDump | `BetterModSortSettings.cs:26-48` |
| 数值 | ErrorLogMaxChars(8000)、ShortDescMaxChars(2500)、ShortDescBypassThreshold(200)、LLMTimeoutSeconds(600)、MaxTokens(8192) | `BetterModSortSettings.cs:53-73` |

**④ 数据文件(非 UI,既是产物也是 AI 输入)**:`BetterModSort.Error.txt`(.prev 备份),`Core/ErrorAnalysis/`。

### 9.2 RimCrow(单主屏 + 顶栏 + 浮层群,`frontend/src/app/App.vue`)

**① 主屏(常驻):四栏布局,列可见性可配,列间 Resizer 拖宽**

| 列 | 组件 | 细节 |
| --- | --- | --- |
| 详情栏 | `ModDetails` | 模组详情 |
| 待选库栏 | `ModList`(listId=inactive) | 停用列表 |
| 启用栏 | `ModList`(active, hasSidebar) | 启用/排序列表 |
| 辅助栏 | `SegmentedTabs` 页签:临时/禁用/分组/备份 → `ModList`(tempIds)/`DisabledModList`/`GroupList`/`BackupList`;规则态切换 `ModRuleEditor` | 页签切换不 KeepAlive(虚拟列表内存) |

**底部按钮组**(辅助栏下,`App.vue:81-164`):

| 组件 | 细节 |
| --- | --- |
| 扫描按钮 | hover 浮出「强制扫描」二级按钮(重查所有文件) |
| 自动排序按钮 | 按规则自动排序,进行时转圈 |
| 保存按钮 | dirty 时变「保存变动」:流光 shimmer + 脉冲 + 变色 |
| 重置启用列表 | 左键重置并按预设重生成,右键管理预设列表 |
| 启动游戏 | 大主按钮,进行时转圈 |

**② 顶栏 `RimHeader`**:调试入口(仅 debug_mode)、日志抽屉、AI 生成管理(角标显示待审核数)、规则抽屉、Profile 切换器;底部 `StatusBar`。

**③ 浮层群**(按需挂载,`App.vue:211-268`)

| 浮层 | 组件/内容 | 出处 |
| --- | --- | --- |
| WorkspaceOverlay | `LibraryMatrix`+`MatrixColumn`(模组矩阵)、`CollectionCommand`(合集)、`GithubCommand`、`WorkshopBrowser` | `features/workspace/views/` |
| ListDiffView | 清单 diff 抽屉 | `features/load-order/` |
| BackupList(备份管理) | 备份项列表与恢复 | `features/load-order/BackupList.vue` |
| LogViewer | 日志抽屉,内嵌 `AiDiagnosticSidebar`(AI 日志诊断) | `features/ai/` |
| ConflictResolver / SortRuleConflictResolver | 冲突解决 / 排序规则冲突解决 | `App.vue:230-232` |
| ModAliasReviewModal | AI 批量别名审核(顶栏角标入口) | `features/ai/` |
| AiSessionTraceModal | AI 会话追溯 | `features/ai/` |
| AIDefinitionManager | AI 定义管理 | `features/ai/` |
| FileSearchWorkbench | 文件内容搜索工作台 | `features/file-search/` |
| TextureOptModal | 贴图优化 | `features/texture-opt/` |
| ModResidueCleanupModal | 残留清理 | `features/mod-residue/` |
| ModSettingsManagerModal | 模组设置(Mod 配置文件)管理 | `App.vue:253` |
| ProfileDrawer | 环境(多 ModsConfig)切换管理 | `features/profiles/` |
| SettingsModal | 设置 | `features/settings/` |
| StartupInventoryChangesModal / MissingInstallDialog | 启动时清单变更提示 / 缺失安装 | `App.vue:247-265` |

### 9.3 RimSort(菜单栏 5 组 + 主内容区 + 面板家族 + 设置 9 tab)

**① 菜单栏**(`app/views/menu_bar.py`)

| 菜单 | 动作项 |
| --- | --- |
| File | 打开清单 Ctrl+O / 追加清单 Ctrl+Alt+O / 另存清单 Ctrl+Shift+S;Import 子菜单(From Rentry.co / From Workshop collection / From Save file…);Export 子菜单(To Clipboard… / To Rentry.co…);Mod List History…;Open... 子菜单(RimSort 根/配置/日志 + RimWorld 根/配置/日志/本地 Mods/Steam Mods);Settings… Ctrl+,;Exit |
| Edit | 剪切/复制/粘贴;Rule Editor…;Ignore JSON Editor…;Reset Warning Toggles;Reset Mod Colors;Auto-add Translations |
| View | Show Translation Status(可勾选) |
| Download | Download RimWorld Version;Add Git Mod;Add Zip Mod;Browse Workshop;Update Workshop Mods;Update Git Mods;GitHub Mods;Verify Game Files |
| Instances | 当前环境子菜单;Backup Instance… / Restore Instance… |

**② 主内容区**(`app/views/main_content_panel.py`)

| 区块 | 组件 | 细节 |
| --- | --- | --- |
| 模组信息面板 | `ModInfoPanel`:图标 `ImageLabel` + `DescriptionWidget` 描述 + `ClickablePathLabel`(点击打开所在目录) | `mod_info_panel.py:159-186` |
| 模组列表 ×2(停用/活跃) | 列表头:搜索框(`Search by...`)+ 搜索字段下拉 + 排序键下拉(Name/Author/Modified Time/Folder Size/Version/PackageId/Color/Tags/Workshop Updated)+ Asc/Desc 切换;行:`ModListWidget`(拖拽重排);警告图标(可点击,悬停显 tooltip) | `mods_panel.py:4378-4396`、`SORT_TEXT_TO_KEY_MAP`、`:251` |
| 过滤面板 | `FilterPanel` 弹出层:来源/类型(QCheckBox 组 + QRadioButton 组)+ 标签 chips + 「无标签」chip | `filter_panel.py:286-484` |
| 状态栏 | `StatusPanel`:`AnimationLabel` 渐隐状态文字(动作反馈) | `status_panel.py:31-60` |
| 任务进度窗 | `TaskProgressWindow` | `app/views/` |

**③ 面板家族**(`app/windows/`,均派生 `BaseModsPanel`):duplicate mods / missing dependencies / missing mods / missing mod properties / **use-this-instead** / workshop updater / github mods / **modlist history**;另有 `RuleEditor`(规则编辑器:表格增删规则与注释、从元数据填充、拖入 MOD、按来源保存)、`IgnoreJsonEditor`、`RunnerPanel`(steamcmd/steam 命令输出)、`TroubleshootingDialog` + `PlayerLogTab`。

**④ 设置对话框 9 tab**(`app/views/settings_dialog.py`):Locations(:106)/ Game Launch(:292)/ **Databases**(四库×四来源模式,:365)/ **Sorting**(:754)/ **DB Builder**(compare/merge/build,:980)/ Internal Tools(:1116)/ External Tools(:1280)/ Appearance(:1338)/ Advanced(:1608)。

### 9.4 三范式 → RimForge 页面的映射结论

| 三项目范式 | RimForge 对应 |
| --- | --- |
| RimCrow「单主屏+浮层」 | RimForge 用**常驻页面**替代浮层(每浮层一个语义的家,见 R15);冲突解决保留为浮层 |
| RimSort「菜单+面板家族」 | 菜单动作按语义分页:Import→排序页「导入清单」浮层,Export→不做(只进不出),History→排序页「备份」页签,Download→补全页,Instances→环境面板;面板家族按语义分布:重复/缺失→诊断页,use-this-instead→模组页,updater→更新页,RuleEditor→规则页,DB tab→补全页 |
| BetterModSort「游戏内注入」 | 排序页 AI 流(自动排序按钮 + 进度反馈,对应 Dialog_AILoading 语义)、诊断页归因、规则页软约束——UI 更厚,语义一致 |

## 9.5 白名单修订（2026-11，用户决策）

原始冻结（§7.4）：AI 写面唯一 = `submit_load_order`。2026-11 用户指示
「RimCrow AI 别名批量生成完善，全部通过 MCP」，白名单扩一项：

| 工具 | 面 | 语义 |
| --- | --- | --- |
| `submit_alias_draft` | write scope | AI 批量提交别名/备注建议（`[{package_id, alias, note}]`）→ **产草稿不落盘**，与 `submit_load_order` 同一生命周期：proposed → UI 审阅（可编辑）→ 应用（写 user_data.alias/note，**空值不写回**）/ 忽略。未知 packageId 进 `unknown_ids` 不阻塞。 |

配套读工具：`get_alias_brief`（别名生成输入：package_id/name/author/截断
description/当前 alias+note，SJMCL 响应瘦身模式）、`get_language_packs`
（语言包识别 + RimCrow 归属判定）。「AI 永不直接写用户数据，确认在 UI」
原则不变；设计模式（schema 字段描述、confirm 语义、响应瘦身、server
instructions）吸收自 SJMCL MCP 实现（骨架不抄：rimforge 密钥/审计更强）。

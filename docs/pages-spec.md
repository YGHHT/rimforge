# RimForge 功能页面规格(全部 11 页 · 逐组件)

> **用户要求(完整清单见 `docs/mcp-sort-transfer.md` 首部,最高优先级)**。本规格执行的页面决定:
> 不新增页面(11 页);收纳三板斧(页签/浮层/条件显示),首屏不加滚动见主干;
> 软件自洽、传输只进不出(导入其他软件排序,不做对外输出套件);
> 快照/残留/传输三个低频页全部并入;游戏式功能引导(首次启动不迷路)。
>
> 依据 `ui/src` 源码逐页核对(2026-10)。每页给出:定位 / 布局 / 组件清单(组件|类型|行为)/
> 数据源(bridge 方法)/ 三项目来源。来源标记:[RS]=RimSort [RC]=RimCrow [BMS]=BetterModSort [MO2]=Mod Organizer 2 [自]=原创。
> 待办项引用 `docs/mcp-sort-transfer.md`(下称"排序需求")的 R 编号。
> 布局风格:扁平实心面板、无装饰动画、五色语义色板、字号/主题可配。
>
> **修订(2026-10)**:16 → 13 → 11 页,砍壳不砍功能(逐行对账见 §16 全量迁移表):
> ① 快照页 → 排序页侧栏「备份」页签(对齐 RimSort Modlist History 语义);
> ② 传输页 → 「对比」页(原导入浮层迁为整页,**只进不出**:导出仅保留「复制排序」纯文本,
>    对外输出套件不做),模组 zip 归模组页(导出=详情按钮,导入=工坊 tab);
> ③ 残留清理页 → 模组页「残留扫描」浮层(对齐 RimCrow ModResidueCleanupModal 语义);
> ④ AI 控制台 / 数据 / 工具页 → 工作台 AI 卡、设置→MCP、排序页导入浮层、
>    补全页、文件搜索「忽略规则」浮层(见 §16)。
> MCP 读写分配铁律:读不需要页面(设置→MCP 管服务/密钥/审计);写一律"只产草稿、
> 确认才落盘"(排序/启停→排序页待确认卡;约束经草稿「采纳为规则」),
> 拒绝=忽略草稿(内存态,重启即清)。
>
> **修订(2026-11)**:「building-native-ui 可迁移模式」补二批 7 条
> (头部 ⋯ 溢出菜单/菜单内联状态项/危险项标红/浮层两档高度/筛选防抖与
> 清除重置/大数字紧凑格式/分段控件规则)+ 明确不迁清单;资料源已随技能库
> 归入「6-Cherry Studio 生态」。另起三批:RimCrow 同构组件代码级借用
> (lucide 图标包/CommonSwitch/SegmentedTabs,VirtualDragList 待评估)。
>
> **布局收纳三招(新增功能一律先走这三招,不动主界面)**:
> ① 页签——同任务域次级功能收页签;② 浮层——低频大内容弹层(diff/issues/rules 已有机制);
> ③ 条件显示——没数据不渲染。任何页面首屏不加滚动即见全部主干。

### 收纳对照(哪些"想塞的"塞到哪)

| 想塞的 | 收到哪 |
| --- | --- |
| AI 待确认明细(理由/diff/未知项/警告) | 排序页顶部**横幅**(有草稿才出现):查看/应用/忽略;「查看」开浮层看明细 |
| 破环解释 | 自动排序完成的 toast / 问题列表条目,点开详情 |
| use-this-instead 替代建议 | 排序详情栏 + 模组详情栏小卡,有建议才显示 |
| ~~AI 批量别名([RC])~~ | **不做**(不内置 LLM,白名单无 user_data 写工具,见 §3 / roadmap) |
| 规则库来源四模式 | 补全页「外部 DB 数据源」管理卡(与更新页数据库页签同源,§6/§7);构建器见 roadmap 单列任务 |
| 审计明细 | 只在设置→MCP;工作台 AI 卡仅一行状态+待确认数 |
| data 备份恢复 | 设置→高级一行(二次确认) |
| ~~rentry 清单上传 / 推荐清单导出~~ | **不做**(自洽定位,只进不出) |
| 排序策略扩展 | 排序页操作区小下拉;其余排序选项归设置→排序 |

## 0. 全局壳层(所有页面共用)

| 组件 | 类型 | 行为 |
| --- | --- | --- |
| `AppSidebar` | 左侧导航 | 四组页面(管理/维护/实用/系统);顶部品牌+版本号;环境切换按钮(状态点:绿=真实数据/黄=未接入,tooltip 随模式);底部帮助(F1) |
| `AppHeader` | 顶栏 | 当前页名+图标;**模式徽标**(调试模式/未检测到游戏,R15);**问题数角标**(1–9 数字/10+「9+」/零置灰;语义=当前实际顺序 `get_issues`,不含草稿 issues;点击跳诊断→故障排除);命令面板按钮(Ctrl K);启动游戏按钮 |
| `AppFooter` | 底栏 | 任务队列、扫描状态(扫描中/就绪)、游戏运行状态、快捷键提示 |
| `CommandPalette` | 浮层 | Ctrl+K;动作:打开各页、自动排序、保存排序(自动快照)、重置为上次保存、重新检查问题、打开规则编辑器、打开环境设置、扫描、查看 diff |
| `DiffOverlay` | 浮层 | 当前顺序 vs 上次保存的差异(Ctrl+D) |
| `IssuesOverlay` | 浮层 | 冲突/问题列表 + 重新检查 |
| `RulesOverlay` | 浮层 | 规则编辑器(排序页行右键「查看规则」/详情栏「规则」入口) |
| `HelpOverlay` | 浮层 | F1 帮助与快捷键 |
| `TourOverlay` | 浮层 | **游戏式引导·教程库**([MO2] tutorials 架构 + [RC] data-tour 语义):遮罩聚光 + 分步说明卡(上一步/下一步/跳过+进度点)+ 可取消;步骤=配置数组(文字+聚光目标+等待动作:点击任意处/点目标控件/等真实事件);蓝框=只看、绿框=点它继续;另有「这是什么」说明模式;多套教程:首启五步自动放,主题教程挂对应页面,引导页菜单重播(细节见 §14) |
| `FirstRunSetup` | 浮层 | 首次运行游戏路径向导 |
| `ConflictResolver` | 浮层 | 冲突解决(选项卡片,可"稍后处理") |
| `AppConfirm` | 浮层 | 危险操作二次确认(删除/恢复/吊销) |
| `AppToasts` | 浮层 | 全局提示(成功/警告/错误/信息) |
| `AppContextMenu` | 浮层 | 右键菜单容器 |

全局快捷键:Ctrl+K 命令面板、Ctrl+S 保存、Ctrl+Z/Y 撤销重做、Ctrl+D diff、F1 帮助、Ctrl+1..9 页面跳转。

**深链导航机制**(docs/ui-rework-notes.md 第 10 页;一处机制,四处深链复用):

- `navigate(page, params?)`,`params = { tab?, focus? }` **固定两层**,不做任意 key-value。
- **先切页后传参**:navigate 完成页面/页签切换后再把 params 交给目标页(focus 高亮才找得到元素)。
- **params 一次性消费**:存 `pendingParams`,目标页读完立即清空——防"切走再切回又被弹回"。
- **不做 back stack**:跳转就是跳转,用户点侧栏回去。
- **深链 B 语义归页面**:navigate 只负责切页传参;`focus` 的按状态补动作(未加载自动加载/
  加载中显示/已加载高亮)由目标页解释——机制通用、语义下沉。

---

## 1. 工作台(WorkspacePage)— 概览仪表盘

定位:打开即看的总览 + 最近快照;不承载操作(操作去模组/排序页)。

| 区块 | 组件 | 类型 | 行为/数据源 |
| --- | --- | --- | --- |
| 顶部条 | 标题 + 「模组页」「排序页」「刷新」按钮 | 跳转/刷新 | `loadWorkspaceSummary()` |
| 概览卡 ×4 | 已安装 / 启用中 / 无法解析(黄) / 14 天错误事件(红,可点击跳诊断) | 统计卡 | `get_workspace_summary` |
| 来源分布 | `by_source` chips(本地/工坊/核心 计数) | 标签组 | 同上 |
| 最近快照 | 快照行(reason + source + 时间);「全部快照 →」跳快照页 | 列表 | `summary.recent_snapshots` |

**待办(排序需求 R15)**:AI 卡——MCP 运行状态、待确认计划数、审计摘要,[BMS] AI 排序入口指引。

## 2. 排序(SortingPage)— 核心操作页,四栏可配

定位:手动排序主战场;四列可见性可配(active 恒显),[RC] visibleColumns 语义。

| 区块 | 组件 | 类型 | 行为 |
| --- | --- | --- | --- |
| 详情栏(左,可关) | 16:9 **原图预览**(等比完整显示,不裁切;点击打开大图,Esc 关闭) / 名称+#位次 / 包 ID / 来源/分类/联锁/语言包/MP 徽标 / 作者/版本/工坊 ID/大小/更新/路径 / **描述(可展开)** / **依赖列表(未启用/缺失)** / 必须在之后/之前/不兼容 chips / **问题 top 3** / 替代建议 / 标签+备注 / 规则/模组页/依赖与诊断/打开工坊 | 详情卡 | `get_mod_preview`(原图,缓存 24 条) / `get_user_data`; workspace 载荷带 description/workshopId/size/updatedAt |
| | 「规则」「模组页」「依赖与诊断」按钮 | 跳转 | RulesOverlay/模组页/诊断页 |
| 停用列表(中,可关) | 列表头(与启用列表同构):计数(筛选/总数) + 搜索框 + 筛选开关;第二行:来源 chips(全部/工坊/本地/核心);行:拖拽把手⠿ + 别名(用户色左条)+ 来源徽标 + 「启用」按钮(追加到启用列表末尾) | 可拖列表 | `enable_mod` |
| 启用列表(右,主区) | 列表头(与停用列表同构):计数(筛选/总数)+ **插入位置提示**(#N)+ 冲突/问题徽标(点击开 IssuesOverlay)+ 搜索框 + 筛选开关 + 「列」显隐菜单;第二行:来源 chips + 状态 chips(全部/有错误/有警告);行:把手 + 序号 + 别名 + 来源徽标 + 严重度圆点(红/黄,tooltip 归因) | 可拖列表 | RimSort InternalMove 语义:插入线画目标行上/下半 |
| | 空状态 | 引导 | 未检测到游戏:配置路径按钮(FirstRunSetup)+ 去设置 |
| 工具侧栏(最右,可关) | 页签:临时 / 分组 / 联锁 / 备份 | 页签 | |
| | 临时列表 | 列表 | 下次启动自动移除([RC] tempIds 语义);「取消」按钮 |
| | 分组 | 列表+表单 | 名称输入 + 「保存当前」;每组「应用」(替换启用列表)/「删除」 |
| | 联锁 | 列表+操作 | 选中 ≥2 个启用模组 → 「创建联锁」;联锁内整组移动;「解除」;一个模组只能属于一个联锁;成员被卸载(工坊取消订阅/删目录)后标「缺 N」,可「清理失效」(剩余 <2 项时整组删除);同 pid 但来源变化(同名不同作者/换工坊条目)标「换源」,可「确认换源」 |
| | 备份 | 列表 | 最近 8 条快照 + 「显示全部」展开(全量管理);行内「复制清单」「恢复」(先自动备份)。快照的家(独立页已取消) |
| 操作按钮组(侧栏底,[RC] 布局) | 扫描 / 自动排序 / 重置 / 保存(dirty 时「保存 *」脉冲) + **「导入清单」「复制排序」**([RS] File 菜单语义,只进不出) | 按钮组 | `rescan` / `autoSort` / `resetOrder` / `save` / `import_order_v2` / `export_order('text')`;下沿提示"保存前自动快照 · Ctrl+S" + 「查看改动」(DiffOverlay) |
| 行右键菜单 | 复制 packageId / 置顶 / 上移 / 下移 / 设为临时(取消) / 解除联锁(若有) / 查看规则 | 菜单 | |
| 行交互 | 单击选中；Shift 连选 / Ctrl 点选 / Ctrl+A 全选 / Ctrl+I 反选；↑↓ 移动焦点、Shift+↑↓ 扩展；选中多行或联锁成员时拖动整组跨列(停用↔启用)；Ctrl+S 保存 | 多选条(停用/启用/创建联锁/复制/取消) | 撤销/重做 Ctrl+Z/Y |

**待办(排序需求)**:AI 待确认**横幅**(有草稿才出现,明细浮层,R1–R3;草稿永不进主
布局,受影响行只加行内 badge「AI 建议动过」,拖拽热区不变——约束见 mcp-sort-transfer
§7.1);应用前重算 diff,检测到手动改动提示「将覆盖 N 处」二次确认(§7.6);自动排序
策略下拉扩展 classic/edge-enhanced(R10);破环解释展示(R10);use-this-instead 提示
(详情区,数据已有)。

## 3. 模组(InventoryPage)— 库存管理,3 tab + 右侧详情

定位:全库浏览与用户数据;[RS] 面板家族的家。

| 区块 | 组件 | 类型 | 行为 |
| --- | --- | --- | --- |
| Tab:库存矩阵 | 计数 + 筛选 chips(全部/核心/工坊/本地/有错误/有警告/重复/未启用)+ 搜索框 + **分类下拉**(框架/本体/库/内容/补丁/贴图/界面/性能);卡片网格(名称[别名优先]/来源徽标/分类徽标/包 ID/版本/依赖数/未启用/错误数/警告数);单击选中、双击到排序页;Shift/Ctrl 多选、Ctrl+A/I、↑↓ 导航 | 卡片网格 | 前端过滤 + `duplicateIds` + `mod_categories` |
| Tab:工坊浏览 | 计数 + 「含工坊更新时间」徽标 + 搜索框;**SteamCMD 条**(安装状态 + 下载/重新下载按钮 + 工坊 ID 批量输入 + 「下载」「导入游戏」+ **「导入模组 zip」**);卡片网格(名称/工坊徽标/包 ID/ID/大小/更新时间/未启用) | 网格+表单 | `steamcmd_status` / `steamcmd_download` / `steamcmd_download_items` / `steamcmd_import` / `import_mod_zip` |
| Tab:合集 | 名称+说明输入 + 「打包当前启用列表」+「导出目录」;合集卡(名称/项数/时间/说明/删除);导入区(文件选择 + 粘贴 `.rfcollection.json`);说明:合集只存清单不动 ModsConfig | 列表+表单 | `save_collection` / `delete_collection` / `export_collection` / `import_collection` / `open_exports_dir` [自] |
| 右侧详情(合集) | 名称/项数/创建时间/说明 + 「应用合集」(确认后应用,保存才落盘)/「导出 JSON」+ 模组清单 | 详情 | `apply_collection` |
| 右侧详情(模组) | 预览原图(等比完整显示,无则占位)/名称/包 ID/dl:作者、版本、来源、状态(启用中 #N/未启用)、工坊 ID、大小、更新时间、路径;依赖列表(可点击跳转,标未启用/缺失);问题列表(严重度+建议);**用户数据表单**(别名/颜色/标签/备注 + 保存);「在排序页定位」「打开工坊页面」「**导出 zip**」 | 详情+表单 | `get_mod_preview` / `save_user_data` / `open_external` / `export_mod_zip` |
| 头部工具 | 「残留扫描」按钮 → **浮层**([RC] ModResidueCleanupModal 语义):残留三段(孤儿/重复/共存,勾选+全选+二次确认删除)+ 模组设置文件清理(自动备份)+「打开 Mods 目录」;「AI 生成别名」按钮(待办,[RC]) | 按钮+浮层 | `scan_residue_now` / `delete_residue` / `mod_settings_info` / `mod_settings_delete` |

**待办(排序需求 R14/R15)**:use-this-instead 替代卡(数据已有);[RC] AI 批量别名(待办)。

## 4. 规则(RulesPage)— 三栏:来源导航 / 规则列表 / 编辑器

定位:规则三来源 + 冲突;[RS] RuleEditor + [RC] 来源优先级的家。

| 区块 | 组件 | 类型 | 行为 |
| --- | --- | --- | --- |
| 来源导航(左) | 来源列表(模组自带/用户/社区库/内置/动态,带计数)+ **合并链说明(目标语义,RimSort 对齐)**:内置 → 工坊 → 动态 → **原生(About)→ 社区 → 用户**,越靠后优先级越高,**用户规则默认覆盖一切**;链上可直接调序([RC] 语义,拖拽/上下箭头),设置→排序只读展示 + 「去规则页调整」跳转 | 导航+可调 | [连带] `SOURCE_STRENGTH` 现值(原生最高/用户 3)与此相反 → **J 批重排**为 builtin 0 / workshop 1 / dynamic 2 / native 3 / community 4 / user 5 + 优先级可调设置(否则验收 #9 用户覆盖社区过不了) |
| 规则列表(中) | 计数 + 搜索框(模组自带来源);行:类型徽标(loadAfter 蓝/loadBefore 主色/incompatibleWith 红/depends 灰)+ owner → target;用户来源行带「删除」;社区来源行带 comment(截断+title) | 列表 | `loadUserRules` / `loadCommunityRulesDb` / `remove_user_rule` |
| | 社区库状态条 | 状态 | `rules_db_status`:N 条规则 · 新鲜/已过期 · 更新时间;「下载/更新社区规则库」`rules_db_update` |
| 冲突面板(列表底部) | 规则冲突列表(类型徽标+消息)+ 刷新 | 面板 | `loadRuleConflicts` |
| 编辑器/详情(右) | 用户规则表单:所属模组(datalist 补全)/规则类型下拉(loadAfter/loadBefore/incompatibleWith)/目标模组(datalist)+ 「添加规则」 | 表单 | `add_user_rule` |
| | 模组规则详情:类型/所属/目标/来源 dl + 「定位所属模组」「定位目标模组」+ 目标未启用警告 | 详情 | `ui.locateMod` |

**待办(排序需求 R12/R13,细则见 docs/ui-rework-notes.md 第 4 页)**:软约束 reason 列
(仅 incompatibleWith 有意义,过长截断+tooltip)+ `origin` 徽标(`ai_draft` / `manual`,
plan 采纳的规则标「AI」);规则编辑器**一期**=行内可编辑/用户行可删/可填 comment,
**二期**=从元数据填充/拖入 MOD/多行批量;来源优先级可调(链在左栏直接调,见上);
社区库来源四模式(配置在补全页)。

## 5. 诊断(DiagnosticsPage)— 7 页签

定位:日志 + 归因 + 故障排除 + 存档 + 二分 + Harmony + 依赖图;[BMS] 归因的家,AI 排序的数据源。

| 页签 | 组件 | 类型 | 行为 |
| --- | --- | --- | --- |
| 日志(游戏) | 日志源切换(游戏/应用)+ 文件列表(Player.log/Player-prev.log/外部调试日志,大小)+ 空状态提示(调试模式引导 data/debug/);级别 chips(ERROR/WARNING/EXCEPTION)+ 搜索框 + 块数 + 「实时」tail 开关 + 「上传」(rentry);错误块:级别徽标/重复次数/已知模式/行号/复制按钮/消息/详情/关联模组 chips(点击定位) | 列表+工具条 | `get_log_files` / `read_log_blocks` / `log_tail_start/stop` / `share_log_to_rentry` |
| 日志(应用) | 路径 + 「刷新」 + 日志文本(300 行) | 文本 | `get_app_log` |
| 错误归因 | 统计卡 ×4(错误块/含重复总计/ERROR/WARNING+EXCEPTION);归因模式列表(by_pattern ×count);可疑模组列表(suspect_mods ×count) | 统计 | `get_error_summary`(含 error_history) |
| 故障排除 | 问题列表:严重度徽标/类型徽标/模组 chips(点击定位)/消息/evidence/建议动作 ul | 列表 | `get_issues`(diagnose_load_order,真实规则) |
| 存档 | 左侧 .rws 列表(名称/版本/模组数)+ 右侧详情(已装/未启用/缺失、存档顺序);「应用该存档顺序」(先快照再写 ModsConfig) | 列表+详情 | `list_saves` / `save_details` / `apply_save_order` |
| 找坏模组 | 二分向导:轮次/剩余候选/本轮停用;「启动游戏测试」「仍然报错」「正常了」「取消并恢复」 | 向导 | `bisect_start` / `bisect_step` / `bisect_cancel`;开始快照,结束恢复原列表 |
| Harmony 内省 | 扫描已启用模组 DLL:补丁数/同方法冲突/可推断规则/扫描 DLL 数;冲突列表(模组名可单点定位,「定位双方」临时聚焦冲突两项)、推断 loadAfter 列表;「应用推断规则」「清除」 | 列表+按钮 | `harmony_scan` / `harmony_apply_rules` / `harmony_clear_rules`;dnfile 只读,规则 DYNAMIC 最低权重 |
| 依赖图 | 边列表:from ─▶ to(红色=缺失,「缺失」徽标);说明文字 | 列表 | 前端由 activeMods.dependencies 计算 |

[MO2] problemsdialog 吸收的四个细节(源码 `problemsdialog.cpp` / `mainwindow.cpp`):

1. **短句 + 详情分离**:列表行只放一句话(`shortDescription`),点行后详情栏
   显示全文(`fullDescription`,支持可点击链接);故障排除页签同构。
2. **引导修复**:可修的问题行内带「修复」按钮,点击走 plan 确认闭环(与 AI 共用
   PlanStore、`source=ui`;先出 plan 再落盘,不直接写),**修完自动重跑诊断**;
   不可修的显示灰字去向指引,不假装能修。可修边界见下方映射表。
3. **计数徽标**:头部通知图标叠加问题数角标(1–9 显示数字,10+ 显示「9+」),
   零问题时按钮置灰;点进诊断页才展开详情。**徽标语义 = 当前实际顺序的问题数**
   (`get_issues`),不含待确认草稿的 `issues[]`——草稿问题只在排序页横幅/明细浮层。
4. **空状态斜体一句话**(「(暂无问题)」),与"没有扫描"区分;检查在后台
   异步跑并去重(同一时刻只算一次),不卡界面。

[已裁定] 引导修复可修边界(v1 白名单只有 enable_mod;细则见 docs/ui-rework-notes.md 第 5 页):

| Issue 类型 | 可修 | 行为 |
| --- | --- | --- |
| missing_dependency(依赖**已装未启用**) | ✅ | 「修复」→ `create_fix_plan`(传递依赖闭包 → enable)→ 内联确认卡(两段式 stale 保护 + toast 撤销)→ 应用后自动重跑诊断 |
| missing_dependency(依赖**未装**) | ❌ | 「无引导修复,去补全页」 |
| incompatible | ❌ | 「无引导修复,手动禁用其一」(需要用户决策,不自动化) |
| duplicate_package_id | ❌ | 「去残留扫描」 |
| rule_violation | ❌ | 「去规则页查看」 |
| missing_properties 等 | ❌ | 灰字「无引导修复」 |

- fix plan **不进排序页横幅**:`plan.kind = "sort" | "fix"`(§7.1 minor),`list_plans`
  按 kind 过滤;诊断页点修复**就地内联确认卡**,应用 / 取消。
- 「修完自动重跑」发生在**应用成功后**:create → 用户确认 → 应用 → 重跑诊断 →
  刷新故障排除 + 头徽标。v1 单问题修复,批量留 v2。

## 6. 更新(UpdatesPage)— 3 页签

| 页签 | 组件 | 类型 | 行为 |
| --- | --- | --- | --- |
| 本地版本 | 标题 + 「立即检查」;结果行:名称 + About 版本 vs 目录版本 + 状态徽标(一致/不一致/仅版本号/无法比对) | 列表 | `version_check` [RS no-version-warning 语义] |
| 工坊更新 | 说明(匿名 Web API,无需 key)+ 「检查工坊更新」;错误条;结果行:标题 + 本地时间 → 远程时间 + 「工坊页」 | 列表 | `workshop_update_check`(ACF timeupdated vs Steam API) |
| 数据库 | **五行状态表**(社区规则库 + workshop_db / use_this_instead / no_version_warning / rimworld_versions):每行 库名 + 状态徽标(已装/未装/加载中/失败)+ 条数 + 新鲜度 + **「去补全页配置」跳转**;use_this_instead 加载失败行内「重试」 | 状态列表 | `rules_db_status` / `external_dbs_status` / `external_db_update`(动作:触发下载/重载) |

**数据库页签细则**(docs/ui-rework-notes.md 第 6 页):

- **过渡期 `[J 批联动]`**:四来源模式配置落地补全页的**同一个 PR** 内同步——①补全页可配;
  ②本页删「加载/重新加载」改「去补全页配置」;③状态徽标加"未配置/已配置"态。
  此前按钮保持原位,不许长期残留。
- **组件两页同源**:本页数据库页签与补全页管理卡共用 `ExternalDbManager` 基础组件
  (`editable: false/true`)+ `external_dbs_status` / `external_db_update` /
  `external_db_configure` 一组 bridge 调用;配置页细则见 §7(应用≠更新/none 语义)。
- **深链 B 语义**:`?tab=database&focus=use_this_instead` = 焦点 + 按状态补动作——
  未加载自动触发加载、加载中显示进度、已加载只滚动高亮。
- **幂等**:同库同一时刻只允许一个加载任务(服务端去重);加载中按钮 spinner +
  徽标「加载中」,与工坊更新异步视觉一致。
- **错误持久**:失败信息持久显示在行内,直到下次成功或手动关闭;不做 toast 式
  一次性反馈(适用工坊更新错误条与本页失败行)。
- **三处围绕同一个 use_this_instead DB,调用各不同**:更新页 = 状态查询 +
  `external_db_update` 动作;模组页 = `get_mod_preview().alternatives` 查询;
  诊断页不涉及(§7.2 出口边界)。

**待办(排序需求 R13)**:外部 DB 家族来源四模式配置移/建到补全页;本页 DB tab 保持状态展示。

## 7. 补全(SupplementPage)

| 区块 | 组件 | 类型 | 行为 |
| --- | --- | --- | --- |
| 外部 DB 数据源管理(上,J 批) | **五行管理表**(社区规则库 + workshop_db / use_this_instead / no_version_warning / rimworld_versions;**社区规则库同样四模式**):每行 库名 + 状态 + 来源模式下拉(none/github/URL/本地文件)+ 按模式显隐输入(github=owner+repo;URL=直链;**本地=路径+「选择文件」系统文件选择器**)+ 「应用」/「立即更新」 | 管理表 | `external_db_configure`(新)/ `apply_source`(新)/ `external_db_update` |
| 缺失依赖 | 「分析」按钮;表格:缺失包 ID / 被依赖方 / 状态(已安装未启用·未安装)/ 行尾动作 | 表格 | 由 `get_issues` 的 missing_dependency 前端聚合 |
| Use This Instead 提示条 | 指引到更新页,深链 B 语义(`?tab=database&focus=use_this_instead`,落地按状态补动作) | 指引 | |
| Git 模组来源安装(下) | 表单:名称 + 类型下拉(GitHub/GitLab/GitGud/zip 直链)+ owner/repo + 直链 + 「安装」;已装来源列表(name/kind/repo/tag + 「卸载并删除文件」二次确认) | 表单+列表 | `git_source_install` / `git_source_remove` / `git_source_list` |

**外部 DB 管理卡细则**(docs/ui-rework-notes.md 第 7 页):

- **「应用」≠「立即更新」**:应用 = 保存配置,**不触发下载**;立即更新 = 按已保存配置
  触发下载/重载;**配置未应用时「立即更新」禁用**(tooltip:先应用配置)。
- **`none` 语义 = 该库视为不存在**:规则合并、use-this-instead 建议、版本警告全部
  不生效;已下载的本地数据保留(切回 URL/github 不重下,只刷新指针)。
- **行尾动作分叉**(缺失依赖):未装+有工坊 ID → 「工坊搜索」外开;未装+有 GitHub
  链接 → 「GitHub」外开;都无 → 灰字「无来源建议」;**已装未启用 → 「去排序页启用」
  跳排序页 + 定位高亮**(`ui.locateMod`)。
- **概念区分(显眼)**:「外部 DB 数据源」(本卡,拉**规则库/DB 数据文件**)≠
  「Git 模组来源」(下表单,下载**模组**装进游戏)——两套东西,标题区分。
- **与更新页同源**:本卡与更新页数据库页签共用 `ExternalDbManager` 基础组件
  (`editable: true/false` 两个视角)+ 同一组 bridge 调用,不许各写一套。
  更新页细则见 §6(幂等/错误持久/J 批联动)。
- 规则库构建器(compare/merge):见 roadmap 单列任务,本页不出现入口。

## 8. 残留清理(独立页取消,归模组页浮层)

扫描器有真价值(用户难自己判断谁是垃圾),页面没有——RimCrow 本来就是弹窗。

| 迁移项 | 去处 |
| --- | --- |
| 残留扫描(孤儿/重复/共存 + 勾选删除 + 二次确认) | 模组页头部「残留扫描」浮层 |
| 模组设置文件清理(ModSettings.xml,自动备份) | 同一浮层第二段 |
| 手动清理入口 | 浮层内「打开 Mods 目录」按钮 |

数据源不变:`scan_residue_now` / `delete_residue` / `mod_settings_info` / `mod_settings_delete`。

## 9. 贴图优化(TexturePage)

| 区块 | 组件 | 类型 | 行为 |
| --- | --- | --- | --- |
| 统计卡 ×4 | 含贴图模组 / 已优化(绿) / 待处理(黄) / 失败(红) + 「刷新统计」 | 统计 | `texture_metrics` |
| 贴图冲突 | 「扫描冲突」:同相对路径被多个已启用模组提供的贴图,最多 30 组;每组显示路径 + 最多 4 个模组缩略图;只读,不改文件 | 列表+预览 | `texture_conflicts(preview=True)` |
| 模组列表 | 勾选列表(名称 + 状态徽标) | 列表 | 同上 |
| 处理选项(右) | 干跑复选;说明(逐模组无损压缩,DDS/ZSTD 管线后续);「处理选中(N)」/干跑时「预演选中(N)」;**进度行**(第 k/N · 当前:模组名 + spinner);处理中「取消」按钮(软停);结果日志行(失败带原因) | 表单+输出 | `optimize_textures(pid)` 逐个调用 [RC/todds 语义] |

**贴图处理细则**(docs/ui-rework-notes.md 第 8 页):

- **取消语义(v1)**:软停——当前模组跑完即停不硬杀;**保留已处理**,不做整批回滚;
  取消后显示「已取消:完成 k / 共 N(失败 f)」+ 日志末行「已取消」标记,
  「处理选中」恢复可点。
- **按钮互斥**:处理中「刷新统计」禁用、取消可用;处理中不阻塞导航(可切页,后台继续)。
- **干跑**:同一进度行;按钮「预演选中(N)」;结果行前缀 `[预演]`。
- **「已优化」判定口径**:基于 `data/texture_opt_log.json`(package_id + 目录 mtime +
  processed_at),不扫贴图文件猜;刷新统计时重算,目录 mtime 变 → 「待处理」;
  没跑过不标绿。
- 失败行持久显示并**带原因**(权限/格式/磁盘/占用),不做一次性 toast。

## 10. 文件搜索(FileSearchPage)

| 区块 | 组件 | 类型 | 行为 |
| --- | --- | --- | --- |
| 搜索条 | 查询输入(回车触发)+ 正则复选 + 区分大小写复选 + 范围下拉(全部模组/仅启用)+ 「搜索」 | 表单 | `search_content_v2(query, scope, ext, regex, case)` |
| 结果列表 | 计数 + 扫描文件数 + 截断警告;命中行:包 ID 徽标 + 文件:行号 + 内容预览,点击开预览 | 列表 | |
| 预览面板(右 380px) | 文件名 + 关闭;包 ID + 行号 + 原文 | 详情 | |
| 「忽略规则」按钮 | 浮层:忽略规则列表编辑(增删行 + 保存,`data/search_ignore.json` 字符串数组);空状态「暂无忽略规则,所有目录都会被搜索」+「添加一行」 | 浮层 | 原 16 页「工具」页 ignore 编辑器的家(§16) |

**忽略规则细则**(docs/ui-rework-notes.md 第 9 页):

- **匹配语义**:含 `*`/`**` = glob(`*.min.js`、`**/node_modules/**`);否则 =
  **相对 Mods 根的目录前缀**(`Textures/` 忽略所有模组下的 Textures);大小写统一不敏感。
- **作用范围**:只被 `search_content_v2` 读取——不波及残留扫描/模组扫描/诊断/MCP。
- **签名不变**:`search_content_v2(query, scope, ext, regex, case)` 原样,ignore 由
  后端函数内读文件过滤;前端不传;「临时忽略」v2。
- **保存后重跑边界**:查询非空一律重跑(含无结果场景)并重算截断;查询空不重跑。
- **筛选顺序**:先 `ext` 筛再 `ignore` 筛。截断文案:「已达 N 条上限,缩小范围或
  增加忽略规则」。预览 ±2 上下文 v2。

## 11. 传输(独立页取消,[RS] File 菜单语义 + 自洽定位)

**定位:只进不出。** 软件自洽,不做对外输出套件(rentry 分享/推荐清单导出等不做);
唯一对外能力 = **把其他软件的排序导入进来**(RimSort JSON / RimPy XML / ModList.xml /
RimWorld .rml / RC- 分享码 / 纯文本等十格式全认)。导出仅保留一个「复制排序」(纯文本,发朋友够用)。

| 迁移项 | 去处 |
| --- | --- |
| 清单导入/对比(拖/粘贴→识别→差异→应用,十格式) | 排序页「导入清单」浮层(全局挂载,rimforge:// import 深链同走);独立「对比」页已撤——分组/快照对比走排序页 DiffOverlay 停靠面板 |
| 复制当前排序(纯文本) | 排序页「复制排序」按钮(快照侧栏已有同款「复制清单」) |
| ~~十格式导出下拉 / rentry 清单 / 推荐清单导出~~ | **不做**(自洽定位) |
| 模组 zip 导出 | 模组页详情栏「导出 zip」按钮(备件用途,非清单分享) |
| 模组 zip 导入 | 模组页工坊 tab(与 SteamCMD「导入游戏」并排) |

数据源不变:`import_order_v2` / `export_order`(仅 text 路径)/ `export_mod_zip` / `import_mod_zip`。导入应用前自动快照、保留未知项选项(排序需求)随浮层实现。

**十格式清单**(`services/load_order_formats.py` 导出 7 种 + 仅导入 `savegame` 1 种 + 原生 2 种;
每种一个 fixture + 一条 round-trip/导入测试,验收「格式全认」逐行可测):

| # | 格式 | 识别方式 | fixture 要点 |
| --- | --- | --- | --- |
| 1 | ModList.xml | `<?xml` + `<ModList>` | `<li>package.id</li>` 顺序即顺序 |
| 2 | RimPy XML | `<ModList>` 变体/`<mods>` | RimPy 导出形状 |
| 3 | RimSort JSON | JSON 含 `activeMods`/`loadOrder` 键 | 数组顺序即顺序 |
| 4 | Workshop ID 列表 | 每行纯数字(或 publishedfileid) | 需映射回包 ID,未知行进 unknown |
| 5 | 纯文本/行清单 | 其余逐行 | `序号. packageId` 与裸 ID 都认;`ludeon.*` 保留 |
| 6 | RC- 分享码 | `RC-` 前缀 | zlib+base64+校验和(`share_code.py` 已有) |
| 7 | ModsConfig.xml | `<ModsConfigData>` | 原生格式,含 version + activeMods |
| 8 | .rfcollection.json | 合集文件 | 合集应用走模组页合集 tab,同一导入管线 |
| 9 | RimWorld .rml | `<savedModList>` / `modSteamIds` | `modList/ids` 优先,`meta/modIds` 回退;兼容 UTF-8 BOM |
| 10 | RimWorld 存档 .rws | `<savegame>` | 仅导入；读 `meta/modIds`,用于「这个存档用过哪些模组」 |

## 12. 快照(已并入排序页,独立页取消)

快照的家 = **排序页工具侧栏「备份」页签**(见 §2):最近 8 条 + 「显示全部」就地展开
全量列表(快照 ID/时间/reason/来源/项数,行内「复制清单」「恢复」,恢复前自动备份)。
`restore_snapshot` / `list_snapshots` 数据源不变;跳转入口(工作台"全部快照 →")改指排序页。

| 迁移项 | 去处 |
| --- | --- |
| 快照全量管理 | 排序页侧栏「备份」页签展开 |
| data 目录备份/恢复(批次 G 已有后端) | 设置→高级(低频大动作,二次确认) |
| 工作台"最近快照"卡 | 保留,跳转目标改排序页 |

## 13. 设置(SettingsPage)— 8 页签

| 页签 | 组件 | 行为 |
| --- | --- | --- |
| 常规 | 语言下拉(11 语种);启动自动检查更新复选(`auto_update_check`,默认开);启动自动扫描复选 | `saveSetting` |
| 外观 | 字号按钮组(小/标准/大/特大/特大22);主题按钮组(色卡预览:深色默认/赛博[致敬 RC]);密度待接入;**色板 v1 不做自定义**——语义色走 theme.css 令牌集中定义(见 §15) | `ui.setFontPx/setTheme` |
| 游戏路径 | 状态徽标(已接入/未检测到)+ 调试模式徽标 + 扫描计数;四个路径输入(游戏目录[必填]/ModsConfig.xml/本地 Mods/工坊目录)+ 启动器显示 + 「保存并重新检测」「恢复自动检测」+ 填写说明 | `apply_paths` |
| 排序 | 默认排序策略下拉(**v1 仅加权拓扑[推荐]/字母序**——classic/edge-enhanced I 批落地后才出现,**不出现禁用项**);tier 设置(I 批占位)、宽松互斥开关(J 批占位)——**未落地前不渲染,不是灰的**;三层规则合并说明改**只读** + 「去规则页调整」跳转(优先级在规则页链上直调,§4);页签内允许滚动但内容 ≤5 行,常用跳转不推出首屏 | `sort_strategy` |
| 环境 | `InstancesPanel`:数量 + 模式徽标 + 说明(调试环境 data/ModsConfig.xml,不可删);环境卡:名称 + 「本地测试」徽标 + 使用中徽标 + ModsConfig 路径 + 删除 | `list/create/delete/switch_instance` |
| 高级 | 数据目录说明;**调试模式开关**(状态徽标「调试状态运行中/未开启」+「打开调试文件夹」+ 叠加语义说明) | `set_debug_mode` / `open_debug_folder` |
| 关于 | 软件更新(当前版本 + 检查更新 + 新版信息/更新内容 + 下载并安装 + 打开发布页);版本号;设计参考致谢(RimCrow 行为规范/RimSort 格式语义/BMS 归因模式) | `app_update_check/download/install`;GitHub Releases `YGHHT/rimforge`,资产 `RimForge-*-Setup.exe` |
| MCP | `McpSettings` 六段:①服务开关(HTTP 启动/停止 + 端口 1024-65535 + 运行地址,仅绑 127.0.0.1,无密钥时匿名只读;**stdio 独立进程,不受 HTTP 开关影响,显示客户端 PID/最近活动/累计调用**;「退出 RimForge 时结束后台 stdio 进程」默认开)②客户端密钥(名称+作用域只读/读写 → 新建;默认密钥只显示一次,「允许再次复制(明文落盘)」开关默认关;密钥表:名称/作用域/创建/最近使用/吊销[60s 倒计时后物理删除])③工具与权限(按 read/write/admin 三层列工具名录与计数,数据来自 `mcp_tool_catalog`;admin 为保留层,仅 UI bridge,密钥不签发)④客户端配置片段(密钥输入/新建后自动带入 + Claude Desktop stdio / Cursor / Cherry Studio / VS Code / Claude Code,各自 schema 与 Bearer 头,一键复制;详见 `docs/mcp-client-setup.md`)⑤连接日志(最近 200 条)⑥调用审计(最近 100 条,后端环形保留 500;时间/工具/客户端/耗时/结果,可按客户端或工具过滤,入参悬停可见) | `mcp_start/stop/create_key/set_keep_plaintext/list_keys/revoke/get_audit/tool_catalog`;stdio 心跳 `data/mcp_stdio/*.json` + `%LOCALAPPDATA%\RimForge\mcp_stdio`;GUI 退出时按设置结束本安装目录的 `serve-mcp` |

**待办(排序需求 R10/R13)**:排序策略下拉扩展;来源优先级;宽松互斥开关;tier 设置。

## 14. 引导(GuidePage)— 引导中心

定位:新手第一次不迷路([RC] data-tour 游戏式引导);老手查漏补缺。

| 区块 | 组件 | 行为 |
| --- | --- | --- |
| 引导重播 | 「重新播放功能引导」按钮 → TourOverlay 全流程 | 重置完成标记并开始 |
| 五步快速上手卡 | 与 firststeps 一一对应:接上游戏 → 认识模组库 → 学会排序 → 保存与后悔药 → 连接 AI(各带跳转按钮) | `ui.navigate/settingsTab` |
| 分章节说明 | 排序怎么玩(拖拽/右键/自动排序)/ AI 排序怎么用(MCP 交卷→确认→回滚)/ 调试模式是什么时候开的 | 锚点跳转对应页 |
| 从其他工具迁移对照卡 | RimSort / RimCrow / BetterModSort 用户各一屏:原来习惯的功能现在在哪页 | 静态对照表 |
| 快捷键表 | Ctrl+K/S/Z/Y/D/F1/Ctrl+1..9 | |
| MCP 配置片段 | 五种客户端 + Bearer key 写法；完整步骤见 `docs/mcp-client-setup.md` | |

**TourOverlay 教程库**([MO2] tutorials 架构:步骤=配置数组,可取消,可重播):

| 教程 | 触发 | 内容 |
| --- | --- | --- |
| firststeps | 首次启动自动 | **步骤 0「你从哪个工具来」**(BetterModSort/RimCrow/RimSort/新手;选完把对应导入入口——RC- 码/清单/规则库——并入后续步骤并高亮,老用户一进门就找到回家的路)+ 五步:①接上游戏(失败进 FirstRunSetup)→ ②认识模组库 → ③学会排序(拖拽/右键/自动排序)→ ④保存与后悔药(快照+回滚)→ ⑤连接 AI(可选,可跳过) |
| sorting(主题) | 排序页底部「排序引导」/引导页 | 拖拽跨栏、右键菜单、自动排序、保存与快照 |
| conflicts(主题) | 规则页签「看引导」/诊断页/引导页 | 冲突怎么看:来源优先级、规则冲突、归因 |
| interlocks(主题) | 排序页联锁页签「看引导」/引导页 | 联锁=原子组:整组移动语义、多选创建、页签查看/解除、自动排序保持链序、失效成员清理、换源确认 |
| groups(主题) | 排序页分组页签「看引导」/引导页 | 分组=可复用方案:保存当前清单、应用替换、对比差异、保存后落盘 |
| backup(主题) | 排序页备份页签「看引导」/引导页 | 保存即快照、恢复前安全备份、先对比再恢复 |
| dependencies(主题) | 补全页「看引导」/引导页 | 排序前硬依赖检查、补全页分析、已安装未启用 vs 未安装 |
| ai-sort(主题) | 工作台 AI 卡/设置-MCP/引导页 | AI 交卷→横幅确认→回滚 全流程 |

机制(细节全部取自 [MO2] tutorials 源码: `tutorials.js` / `TutorialOverlay.qml` /
`tutorial_firststeps_main.js`,吸收为 RimForge 规则):

- **步骤 = 配置数组**,每步四要素:`text`(i18n 键)+ `target`(`data-tour` 选择器)
  + `wait`(等待方式)+ `color`(高亮语义)。加教程不改界面代码。
- **高亮颜色语义**(MO2 `highlightItem(item, click)` 的核心规则):
  蓝框 = 只看你别点;绿框 = 必须点它才能继续。呼吸动画(边框透明度往复)
  吸引注意(MO2 `Highlight.qml` 循环动画)。
- **三种等待方式**(MO2 每步就是一个小函数,按需选):
  1. `click` — 锁住界面防误点,说明卡右下角脉冲"下一步"图标,点卡片继续;
  2. `target` — 绿框高亮真实控件,用户真的点了它才前进(教学=动手);
  3. `event` — 监听真实应用事件再前进(MO2 等 `modInstalled`;RimForge 等如
     "完成一次排序""接入 MCP"),监听器用完即拆,不留脏连接。
- **降级兜底**(MO2 `waitForAction` 返回 false 时退回普通点击步):目标控件
  不存在(比如还没接游戏)就自动降级为 `click`,教程永不卡死。
- **跨页接续**(MO2 `manager.activateTutorial("SettingsDialog", …)`):一步可以
  跳到另一页继续同一套教程;firststeps 从排序页跳到设置页接上 AI 连接一步。
- **文案随状态变**(MO2 通知一步先查"现在有没有问题"再拼文本):步骤可读
  当前工作区状态,有诊断结果时说"你现在正好有一条",没有就说"以后会出现在这"。
- **随时可退**(MO2 `TutorialCanceller`):说明卡旁常驻「跳过引导」,**步骤 0 也有**;
  点了立即收摊,完成标记记为"已跳过"不再自动弹。
- **完成标记持久化**:localStorage + 后端 `settings.json` 的 `tutorial_done`;WebView2 使用
  `data/webview` 持久 profile,正常关闭/重开不再重弹;profile 被清也能从 settings 恢复。
  引导页 = 教程库入口(重播 + 分章节 + 迁移对照)。
- **「这是什么」说明模式**(MO2 primer 教程的 `tooltipWidget`,与线性引导并列的
  第二形态):不是按步骤走,而是一次给界面控件挂解释浮层,用户点哪讲哪;
  RimForge 作为引导页的附加模式(F1 或「界面说明」按钮进入,Esc 退出)。

### 运行细则(docs/ui-rework-notes.md 第 11 页,实现照此写)

- **挂载位置**:TourOverlay 挂 **App.vue 壳层**(跨页接续要求),教程状态由 ui store
  全局驱动:`{ name, step, origin, status: running|paused|waiting, wait:
  {kind:'target',selector}|{kind:'click'}|{kind:'event',event} }`;event 监听器
  离开步骤即拆。教程定义 = 配置数组(`ui/src/lib/tutorials/*.js` + index.js 注册表;
  step = `{textKey, target?, wait, color, action?}`),加教程不改界面代码。
- **步骤 0 × 跳过**:选了来源再跳过 → origin 保留 + skipped;没选就跳过 → origin=null;
  重播时 skipped+origin=null → 步骤 0 重现,origin 有值 → 从步骤 1。
- **首启触发链**:路径已检测才弹;FirstRunSetup 成功关闭的瞬间立即 `checkFirstSteps()`;
  向导打开期间不弹。
- **跨页降级时机**:跨页步骤**先 navigate,切页完成(DOM 就绪)后再判 target**,
  找不到才降级 click——启动时不判。
- **互斥三则**:教程一次一个,切换静默中断**不覆盖完成标记**;TourOverlay 进行中
  触发 FirstRunSetup → paused,向导关闭恢复当前步骤;TourOverlay /「这是什么」/
  HelpOverlay 全局一次一个。**中断态(关软件)= 无状态,下次不自动弹**,引导页
  「上次未完成」标记供手动续。「这是什么」非覆盖页显示「此页面暂无界面说明」。
- **data-tour 逐步骤清单**:步骤 0 无 target;①接游戏=工作台状态徽标(未接入→
  设置游戏路径);②模组库=侧栏「模组」项;③排序=启用列表+自动排序按钮+侧栏「排序」;
  ④后悔药=保存按钮+备份页签;⑤连 AI=工作台 AI 卡。`data-explanation` 与 `data-tour`
  可并存;标记扫描统一 App.vue 层接口。
- 引导页文案:「外部 AI 可读取模组状态、提交排序草稿(唯一写路径 `submit_load_order`,
  落盘由你在 UI 确认)」。

用户要求参考 MO2 的**界面本身**,不止功能。以下逐条出自 MO2 源码
(`mainwindow.ui` / `modlistview.cpp` / `settings.cpp` / `viewmarkingscrollbar.cpp`
/ `modlistcontextmenu.cpp` / `modinfodialog*.cpp` / `stylesheets/*.qss`),
标注采纳点;不适用项(VFS/Nexus/插件 dll)不吸收。

### 主窗口骨架(mainwindow.ui)

| MO2 做法 | RimForge 采纳点 |
| --- | --- |
| 三栏 Splitter:左过滤树(整栏可收)│ 中模组列表 │ 右详情 Tab;底部日志 Dock 可收 | 侧栏导航已同构;吸收:**过滤/侧栏区整栏可收**、日志区可收,给主干让宽度 |
| 列表头一行放列表级操作:Profile 选择、**创建备份/恢复备份**、`Active:` LCD 计数器(数字+tooltip 藏更多统计)、分组下拉、过滤框、清除过滤 | 排序页/模组页工具行同构;计数器 tooltip 藏统计(总模组/启用/有诊断问题数) |
| 列表上方分组下拉:No groups / Categories / Nexus IDs——同一列表多视角分组 | 排序列表分组切换(无分组/自定义分组/tier 视角) |

### 列表行状态编码(modlistview.cpp + settings.cpp ColorSettings)

| MO2 做法 | RimForge 采纳点 |
| --- | --- |
| 行背景 = **半透明 tint**(alpha 64≈25%),不实心遮字;状态色链按优先级:高亮(蓝)> 被覆盖(绿)> 覆盖(红)> 归档变体(青/紫) | 排序列表/模组列表行背景 tint:缺失依赖/未启用/有规则冲突/AI 待确认各一色,默认色集中定义、设置页可改 |
| 文字颜色自动算理想色:亮度 `0.299R+0.587G+0.114B`,≥128 黑字否则白字(alpha<50 直接黑字) | **通用工具函数**:任何行背景 tint/徽标上的文字都用此公式保证可读 |
| 状态标志小图标横排(backup/invalid/notes/tracked…),紧凑模式合并为一枚代表图标 | 模组行状态图标列:缺依赖/重复 ID/外部模组/有用户规则 |
| **标记滚动条**(`ViewMarkingScrollBar`):滚动条槽上按行位置画 3px 色块,滚远了仍能看到"哪里有问题" | 排序列表与故障排除列表加 minimap 条(问题行红色刻度、AI 计划变更行蓝色刻度) |
| **折叠分组显示子项颜色平均值**(`markerColor` 对 children 求均值):分组没展开也能看出"里面有状态" | 分组行背景取子模组颜色均值,不展开就见全局 |

### 右键菜单(modlistcontextmenu.cpp)

MO2 采点:启用全部(带依赖)/禁用全部、折叠全部/展开全部/折叠其他、
优先级(最高/最低/自定义)、**跳到第一个冲突 / 最后一个冲突**(配 minimap 条)、
打开资源管理器、导出 csv。→ 排序列表与模组列表右键菜单吸收同名项;
「创建分隔符」对应 RimForge 分组右键「在此上方建分组」。

### 模组详情对话框(modinfodialog*.cpp)

| MO2 做法 | RimForge 采纳点 |
| --- | --- |
| 左侧垂直 tab 栏(文本/INI/图片/插件/冲突/分类/笔记/文件树) | 模组详情浮层改**左侧垂直页签**,比顶部横向页签塞得下更多条目(收纳三招之一) |
| 冲突页:嵌套子页签(General/Advanced),每个 section = 可折叠 Expander(标题带计数,点开列表),勾选「显示归档内文件」 | 详情浮层冲突区:按 覆盖/被覆盖/冗余 三段折叠 Expander + 计数;勾选「含压缩包内文件」 |

### 主题系统(stylesheets/*.qss + settingsdialogtheme.cpp)

MO2 出厂带 15 套用户可换主题(dark/dracula/parchment/skyrim/vs15 系列),
主题=纯样式文件,颜色全部走变量,控件无需改代码。→ RimForge 主题延续
「样式与逻辑分离」:light/dark 之外,**用户自定义色板 v1 不做**(设置→外观不开),
但**语义令牌集中定义**必须落地:

- 语义令牌集中在 `theme.css`:`--color-diff-add` / `--color-diff-remove` /
  `--color-diff-move` / `--color-row-tint-missing` / `--color-row-tint-conflict` /
  `--color-row-tint-ai-pending` 等。
- **UI 组件只引令牌,不写色值**——全工程搜 `#` 十六进制色值只允许出现在
  `theme.css`。
- 未来开放自定义 = 改令牌值 + 加设置面板,**组件零改动**。

### building-native-ui 可迁移模式(Expo Router UI 规范)

资料:`building-native-ui`(Cherry Studio 生态技能包)。它是 React Native / Expo 规范,
RimForge 的 pywebview + Vue 壳层不照搬 API,只迁移**交互模式**:

- **缩略图 → 原图的 Zoom 过渡**:`ImageZoomViewer` 用 Teleport 全屏层 + 240ms
  `opacity/transform` 过渡(尊重 `prefers-reduced-motion`)+ 顶部把手/关闭按钮/提示,
  排序页和模组页共用;对应规范里 `Link.AppleZoom` 的「源图到原图」心智模型。
- **表单页抽屉(Form Sheet)**:浮层保留「内容区 + 固定底栏」结构、顶部拖动把手语义;
  复杂浮层(规则编辑/冲突解决)后续统一按这个骨架整理。
- **搜索空状态**:规范强调搜索无结果要明确回显 query;两个排序列表的「无匹配项」
  改为带当前关键词/筛选条件的说明,不再让用户猜为何为空。
- **数据可复制 + 等宽计数**:重要字段(packageId、描述)加 `select-text`;
  列表序号/位次用 `tabular-nums`,滚动和排序时数字不跳动。
- **状态存储订阅化**:规范要求 localStorage 之上做带订阅的存储层(简易设置用
  localStorage/复杂数据用 SQLite/密钥用 SecureStore);RimForge 当前 UI 偏好在
  localStorage,密钥/MCP key 由后端 scrypt KeyStore,方向一致;后续可把多个
  `localStorage.getItem/setItem` 收敛为统一 store 工具,避免散落读写。

**二批补充(2026-11,对照技能 references/ 的 search / toolbar-and-headers /
form-sheet / controls 四篇,仍只迁交互模式):**

- **头部主按钮 + 「⋯」溢出菜单**(toolbar-and-headers 的 Mail 收件箱模式):
  页面/列表头部只留 ≤2 个主按钮,次级动作收进「⋯」下拉——与 §17 信息预算
  (主操作 ≤3)同一条纪律的菜单层做法。落点建议:排序页操作按钮组留
  扫描/自动排序/保存,重置/导入清单/复制排序收进 ⋯;模组页头部同理。
- **菜单内联状态项**(MenuAction `isOn`):下拉菜单里的开关/单选组直接用勾选态
  标示当前值(如「按名称/按位次」当前项打勾),不另开设置层。落点:排序页
  「列」显隐菜单、来源/状态筛选下拉、排序策略下拉(设置→排序保留默认值)。
- **菜单危险项标红 + 分隔**(MenuAction `destructive`):删除类动作(删用户规则/
  Git 来源「卸载并删除文件」/吊销密钥/残留删除)在菜单与浮层列表里标红并与
  普通项分隔;AppConfirm 二次确认只做最后一道,不替代视觉警示。
- **浮层两档高度 + 半档背景可交互**(form-sheet detents):大内容浮层
  (DiffOverlay/RulesOverlay)支持「半高/全高」两档;半档时不遮暗
  背景,用户可对照主列表操作(对应 `sheetLargestUndimmedDetent` 语义);
  固定底栏不随档位滚动(延续已迁的 Form Sheet 骨架)。
- **列表筛选防抖 + 清除即重置**(search.md debounce / cancel):客户端筛选
  (排序/模组列表头搜索框、筛选 chips)输入防抖 ~300ms 再过滤;Esc 或「×」
  清空关键词立即恢复全列表并重算计数;后端搜索(文件搜索页)保持回车显式
  触发,不套防抖——接口签名 `search_content_v2` 不变。
- **大数字紧凑格式**(SKILL.md Behavior「1.4M / 38k」):≥1000 的计数与文件
  大小用紧凑格式(1.4k / 2.3M;大小 KB/MB/GB),配合已迁的 `tabular-nums`;
  落点:工作台概览卡、诊断/贴图统计卡、各列表计数器、模组大小字段。
- **分段控件收纳规则**(controls.md SegmentedControl):模式切换 ≤4 项用
  分段/按钮组(现有字号、主题按钮组同构),>4 项才用下拉;标签 1–2 词;
  不引入自定义配色,颜色走语义令牌(§主题系统)。

**明确不迁**(与项目风格冲突或平台不适用,后续批次不必重议):装饰与进入/
退出动画(无装饰动画铁律)、liquid glass 与渐变背景(扁平实心面板)、
SF Symbols 图标体系(桌面自有图标)、expo-router 路由目录约定(Vue 无路由
文件)、NativeTabs(桌面侧栏已同构)、触觉反馈、WebGPU/3D。

### RimCrow 组件直接借用(2026-11 三批,MIT,代码级)

同构栈(pywebview + Vue3 + Tailwind 4)允许代码级借用,登记于
`THIRD_PARTY_NOTICES.md`;色板统一换 RimForge 语义令牌,不留 RimCrow 专属
token(input-glass / --rgb-* / i18n `t()` 均不引入):

- **SVG 图标**:手抄 path 的 `AppIcon.vue` 改为 `lucide-vue-next` 薄包装
  (语义名 → lucide 组件映射,缺失兜底 Package;Steam 品牌 logo 保留本地
  fill 路径)。后续新图标一律 lucide 语义名,不再手抄 path。
- **CommonSwitch**(移植自 RimCrow input/CommonSwitch):迷你档已用于
  MCP 设置「退出时结束 stdio 进程」;新设置开关优先用它,不再裸 checkbox。
- **SegmentedTabs**(移植自 RimCrow tabs/SegmentedTabs):滑动指示块分段
  控件,≤4 项规则不变;已用于诊断页日志源(游戏/应用)切换。
- **VirtualDragList**(移植自 RimCrow list/,@tanstack/vue-virtual + 长按
  反馈):2026-11 已落地排序页双列表,替代 HTML5 draggable 全量渲染 +
  row-cv 内容可见性优化。分工边界:VDL 负责虚拟化、拖拽会话、自绘预览
  (多选卡堆 + 数量徽章)、插入指示线、边缘自动滚动;落点写回仍走原 store
  语义——visualIndex 锚点行取 before / 末尾取 after,经 applyDrop →
  moveActiveManyBefore / enableMods / disableMods /
  reorderInactiveManyBefore,筛选态(搜索/来源/状态)下锚点经
  beforeIdFor 折算回 store 空间。长按反馈(vLongPressFeedback 指令 +
  长按环样式)随组件进入,delay 默认 0(桌面即按即拖,触控可调)。

### SJMCL 语义吸收(2026-11 四批,GPL-3.0+EXTRA,仅行为参考不拷码)

Minecraft 启动器(Tauri+Rust+Next.js),roadmap 策略表已登记。取用三项:

- **多源下载回退**(fallbackUrls 语义):外部四库 + 社区规则库的 GitHub
  zip 下载,主源失败按序尝试内置镜像链(ghfast.top / gh-proxy.com,
  `{url}` 模板替换),db_sources.json 的 `fallbacks` 键可整体覆盖;
  成功的源记入 meta.url 便于排障。
- **deeplink 对外协作**:`rimforge://` 协议(安装器 HKCU 注册),第二实例
  持链接启动 → 写 data/deeplink.json 转发后退出;运行实例 UI 3s 轮询
  take_deeplink 消费——`import?code=` 唤起全局导入浮层(分享码预填),
  `page/<id>` 页面跳转。开发态可用 `python -m rimforge "rimforge://…"`。
- **实例资源总览**:模组页新增「资源总览」页签(首位),bridge
  resource_overview 一次盘点:模组(启用/停用/残留)、存档(数/量/最新)、
  备份、导出、日志、数据库(已装/总数 + 规则条数)。

### 引导浮层视觉(Highlight.qml / TutorialDescription.qml)

- 高亮框:圆角、黑色边框 3px、**透明度 0.1↔0.7 呼吸循环**(300ms 往复),不遮内容。
- 说明卡:屏幕**底部居中**,固定内宽 400px,深灰半透明(#FF707070)+ 黑边 3px;
  右下角「下一步」图标脉冲(500ms 停 + 400ms 淡入淡出循环)提示"点这里继续"。

## 16. 16→11 全量迁移表(砍壳不砍功能,逐行对账)

roadmap 16 页清单 → 11 页定案。每行一个去处;11 个保留页(工作台/排序/模组/规则/
诊断/更新/补全/贴图优化/文件搜索/设置/引导)不在表内。取消的 5 页全部在这张表里,
验收时逐行打勾——**壳砍了,功能不能顺手丢**。

| 旧页(16 页清单) | 迁移项 | 去处 |
| --- | --- | --- |
| ⑥ AI 控制台 | MCP 状态 + 待确认计划数 + 审计摘要 | 工作台 AI 卡(R15) |
| | key 管理/配对/吊销 | 设置→MCP 页签 |
| | 软约束审核队列 | 排序页 AI 草稿确认卡(交卷闭环,「采纳为规则」) |
| | 审计时间线 | 工作台 AI 卡摘要 + `data/logs/audit.jsonl`(详情归设置→高级「打开日志目录」) |
| ⑨ 残留清理 | 扫描/清理/模组设置文件 | 模组页头部「残留扫描」浮层(§8) |
| ⑪ 传输 | 十格式清单导入 | 「对比」页(§11 迁移,只进不出) |
| | 复制当前排序 | 排序页「复制排序」按钮 |
| | ~~十格式导出/rentry 清单~~ | **不做**(自洽);rentry **日志**上传留诊断页 |
| | 模组 zip 导出/导入 | 模组页详情「导出 zip」/工坊 tab「导入模组 zip」 |
| ⑬ 数据 | RC- 分享码导入 | 「对比」页(`share_code.py` 已有解码,deeplink 预填自动对比) |
| | ~~RC- 分享码生成~~ | **不做**(对外输出) |
| | ModsConfig 查看/打开 | 排序页「备份」页签 + 设置→路径 |
| | 目录快捷打开 | 已有各处「打开文件夹」动作(模组详情/设置日志目录/诊断/调试文件夹) |
| ⑭ 工具 | MCP 设置 | 设置→MCP 页签 |
| | 规则库管理 | 补全页(DB 家族管理,§7) |
| | 外部工具 | 无独立页:SteamCMD 归模组页工坊 tab(§3),Git 来源归补全页(§7),todds 语义已被自带贴图管线覆盖 |
| | ignore 编辑器 | 文件搜索页「忽略规则」浮层(§10) |

## 17. 信息预算(首屏 1366×768,验收硬约束)

每页首屏 = ≤3 个区块 + ≤3 个主操作;超预算内容强制走收纳三招(页签/浮层/有才显示)。
逐页验收打勾(验收第 16 条):

| 页 | 首屏放什么(区块数) | 主操作(≤3) | 超预算去向 |
| --- | --- | --- | --- |
| 工作台 | 库矩阵 + AI 卡 + 统计/时间线(3) | 扫描 / 去排序 / AI 卡「查看」 | 时间线折叠;审计摘要点进浮层 |
| 排序 | 启用列表 + 详情栏 + 工具侧栏(3,栏可关) | 拖拽 / 自动排序 / 保存 | 停用列表收成栏;AI 横幅有草稿才出现;diff/备份走浮层与页签 |
| 模组 | 库存矩阵 + 右侧详情(2)+ tab 行 | 搜索 / 残留扫描 / 导入 zip | 工坊/合集进 tab;用户数据表单在详情下半(滚动允许在右栏内) |
| 规则 | 来源导航 + 规则列表(2)+ 编辑器(条件显示) | 新建 / 编辑 / 删除 | 冲突面板进浮层;社区条目详情进浮层 |
| 诊断 | 页签行 + 当前页签列表(2) | 级别筛选 / 搜索 / 实时开关 | 7 页签分摊;归因统计是页签不是首屏 |
| 更新 | 页签行 + 结果列表(2) | 立即检查 / 工坊检查 / 加载库 | 3 页签分摊 |
| 补全 | 缺失依赖表 + Git 来源(2) | 分析 / 安装 / 加载社区库 | DB 家族管理折叠区;构建器待办不入首屏 |
| 贴图优化 | 统计卡 + 模组勾选列表(2) | 刷新 / 处理选中 | 选项面板右置;结果日志折叠 |
| 文件搜索 | 搜索条 + 结果列表(2) | 搜索 / 正则 / 忽略规则 | 预览面板右置(选中才现) |
| 设置 | 页签行 + 当前页签(2) | 各页签主按钮 | 8 页签分摊;高级动作二次确认 |
| 引导 | 教程库表 + 五步上手卡(2) | 播放 firststeps / 迁移对照 / 界面说明 | 分章节说明折叠;MCP 配置片段折叠 |

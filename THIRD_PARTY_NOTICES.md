# Third-Party Notices

RimForge 以行为复刻方式参考了以下项目。本文件声明其许可与贡献。

## BetterModSort (Apache License 2.0)

- 来源：BetterModSort（RimWorld 游戏内 Mod，C#/Harmony）
- 使用范围：错误归因（堆栈 → DLL 程序集 → 模组映射）与错误历史统计的行为语义，
  以 Python 重新实现于 `src/rimforge/services/logs/`；未复制其源码。
- 许可：Apache License 2.0（http://www.apache.org/licenses/LICENSE-2.0）
- 许可全文：`docs/licenses/BetterModSort-Apache-2.0.txt`

## RimCrow (MIT License)

- 来源：RimCrow（pywebview + Vue 桌面模组管理器）
- 使用范围：日志块折叠模型、多格式清单解析格式、RC- 分享码格式的行为语义；
  部分前端交互模式参考。移植的代码段落将在此持续登记。
- 已移植代码：`ui/src/components/CommonSwitch.vue`（源自
  `frontend/src/shared/components/input/CommonSwitch.vue`）、
  `ui/src/components/SegmentedTabs.vue`（源自
  `frontend/src/shared/components/tabs/SegmentedTabs.vue`）、
  `ui/src/components/VirtualDragList.vue`（源自
  `frontend/src/shared/components/list/VirtualDragList.vue`，配合
  `ui/src/directives/vLongPressFeedback.js` 与 main.css 长按反馈环样式；
  按 RimForge 色板与 token 适配，去 i18n 依赖，落点写回由 SortingPage
  既有 store 语义完成）。
- 许可：MIT License（Copyright (c) RimCrow contributors）
- 许可全文：`docs/licenses/RimCrow-MIT.txt`

## lucide (ISC License)

- 来源：lucide-vue-next（Feather 图标社区分支的 Vue 3 包）
- 使用范围：`ui/src/components/AppIcon.vue` 统一引用其 SVG 图标组件
  （按语义名映射），Steam 品牌 logo 为本地自绘路径。
- 许可：ISC License（https://lucide.dev/license）

## RimSort (GPL-3.0)

- 来源：RimSort（PyQt 桌面模组管理器）
- 使用范围：仅行为与数据格式参考（Community Rules DB 格式、排序语义、设置分组）。
  依据其许可，**未复制任何源码**。
- 已吸收行为（2026-11 增补）：诊断「version_unsupported」——比对模组
  About.xml supportedVersions 与运行游戏版本（RimSort 模组面板版本不匹配
  语义）；残留扫描忽略清单——按 package_id 忽略重复/共存条目并可撤销
  （RimSort ignore list / ignore_json_editor 语义），实现在
  `src/rimforge/core/diagnosis.py`、`src/rimforge/services/scan_ignore.py`。
- 已使用资产（2026-11 增补，经 RimSort 项目方授权）：排序页复用其
  `themes/default-icons/` 图标位图——steam_icon / ludeon_icon / local_icon
  （行首来源与来源筛选芯片）、error / warning（行尾状态与状态筛选芯片）、
  filter / nofilter（筛选开关，mode_filter 语义），存放于
  `ui/src/assets/rimsort/`，由 `ui/src/components/RsIcon.vue` 渲染。
- 许可：GNU General Public License v3.0

## RimStack (GPL-3.0)

- 来源：RimStack（Rust/gpui 原生模组管理器）
- 使用范围：仅行为与交互语义参考（Harmony DLL 内省、贴图冲突、二分找坏模组、
  键盘选择、内容分类、实时监听）。依据其许可，**未复制任何源码**。
- 许可：GNU General Public License v3.0

## RimModManager (GPL-3.0)

- 来源：RimModManager（PyQt6 跨平台模组管理器）
- 使用范围：仅行为参考（跨平台路径检测、单实例锁、网络重试/退避/限流）。
  依据其许可，**未复制任何源码**。
- 许可：GNU General Public License v3.0

## dnfile (MIT License)

- 来源：dnfile（Python .NET PE/metadata parser）
- 使用范围：Harmony 补丁内省的只读元数据解析依赖。
- 许可：MIT License

## 许可证全文与分发

- RimForge 本体：MIT License，全文见仓库根目录 `LICENSE`。
- 第三方许可全文：`docs/licenses/`（RimCrow MIT、BetterModSort Apache-2.0）。
- 安装包会把 `LICENSE`、`THIRD_PARTY_NOTICES.md` 与 `licenses/` 一并装到安装目录；
  应用内「设置 → 关于 → 许可证」可直接打开这两份文件。
- GPL-3.0 项目（RimSort / RimStack / RimModManager）仅作行为与格式参考，**未分发其源码**；
  RimSort 图标资产按项目方单独授权使用，不改变 RimForge 自身的 MIT 许可。

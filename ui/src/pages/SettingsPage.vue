<template>
  <div class="flex h-full w-full flex-col rounded-md border border-border-base bg-bg-surface">
    <div class="flex gap-1 overflow-x-auto border-b border-border-base p-1">
      <TabButton
        v-for="tab in tabs"
        :key="tab.id"
        :active="ui.settingsTab === tab.id"
        @click="ui.settingsTab = tab.id"
      >
        {{ tab.label }}
      </TabButton>
      <button
        type="button"
        class="ml-auto flex shrink-0 items-center gap-1 self-center rounded-md bg-bg-inset px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
        :title="t('settings.general.resetDefaultsTitle')"
        @click="resetSettings"
      ><AppIcon name="undo" :size="12" />{{ t('settings.general.resetDefaults') }}</button>
    </div>
    <div class="flex-1 overflow-y-auto p-4">
      <div class="mx-auto w-full" :class="ui.settingsTab === 'databases' ? 'max-w-5xl' : 'max-w-2xl'">
        <McpSettings v-if="ui.settingsTab === 'mcp'" />

        <!-- 常规 -->
        <div v-else-if="ui.settingsTab === 'general'" class="space-y-3 text-xs">
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">{{ t('settings.general.language') }}</p>
            <select
              :value="ui.locale"
              class="w-full rounded-md border border-border-base bg-bg-inset px-2 py-1.5 text-xs text-text-main outline-none focus:border-accent-primary/60"
              @change="onLocaleChange($event)"
            >
              <option v-for="loc in availableLocales" :key="loc.value" :value="loc.value">{{ loc.label }}</option>
            </select>
          </div>
          <label class="flex items-center gap-2 rounded-md border border-border-base bg-bg-muted p-3 text-text-dim">
            <input
              type="checkbox"
              class="accent-accent-primary"
              :checked="modStore.settings?.auto_update_check !== false"
              @change="modStore.saveSetting('auto_update_check', $event.target.checked)"
            />
            {{ t('settings.general.checkUpdate') }}
          </label>
          <label class="flex items-center gap-2 rounded-md border border-border-base bg-bg-muted p-3 text-text-dim">
            <input
              type="checkbox"
              class="accent-accent-primary"
              :checked="modStore.settings?.auto_scan !== false"
              @change="modStore.saveSetting('auto_scan', $event.target.checked)"
            />
            {{ t('settings.general.autoScan') }}
          </label>
          <label
            class="flex items-center gap-2 rounded-md border border-border-base bg-bg-muted p-3 text-text-dim"
            :title="t('settings.general.closeToTrayTitle')"
          >
            <input
              type="checkbox"
              class="accent-accent-primary"
              :checked="!!modStore.settings?.close_to_tray"
              @change="modStore.saveSetting('close_to_tray', $event.target.checked)"
            />
            {{ t('settings.general.closeToTray') }}
          </label>
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <div class="flex items-center gap-2">
              <input
                type="checkbox"
                class="accent-accent-primary"
                :checked="!!mpStatus.feature_enabled"
                @change="toggleMultiplayer($event)"
              />
              <span class="font-bold text-text-dim">{{ t('settings.general.multiplayer') }}</span>
              <span class="rounded bg-bg-active px-1 text-[0.6rem] text-text-subtle">
                {{ t('settings.general.officialTable', { official: mpStatus.official_entries ?? 0, patches: mpStatus.source_ids ?? 0 }) }}
              </span>
              <button
                type="button"
                class="ml-auto flex items-center gap-1 rounded bg-bg-inset px-2 py-0.5 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
                :disabled="mpUpdating"
                :title="t('settings.general.updateTableTitle')"
                @click="updateMultiplayer"
              >{{ mpUpdating ? t('settings.general.updating') : t('settings.general.updateTable') }}</button>
            </div>
            <p class="mt-1.5 text-[0.6rem] leading-4 text-text-subtle">
              {{ t('settings.general.multiplayerDesc') }}
            </p>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <div class="flex items-center gap-2">
              <input
                type="checkbox"
                class="accent-accent-primary"
                :checked="!!modStore.settings?.language_packs_follow_targets"
                @change="toggleLpFollow($event)"
              />
              <span class="font-bold text-text-dim">{{ t('settings.general.lpFollow') }}</span>
              <span class="rounded bg-bg-active px-1 text-[0.6rem] text-text-subtle">{{ t('settings.general.lpDetected', { count: lpPackCount }) }}</span>
            </div>
            <p class="mt-1.5 text-[0.6rem] leading-4 text-text-subtle">
              {{ t('settings.general.lpFollowDesc') }}
            </p>
          </div>
        </div>

        <!-- 外观 -->
        <div v-else-if="ui.settingsTab === 'appearance'" class="space-y-3 text-xs">
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">{{ t('settings.appearance.fontSize') }}</p>
            <div class="flex gap-1">
              <button
                v-for="option in fontOptions"
                :key="option.value"
                type="button"
                class="rounded-md px-2.5 py-1.5 text-[0.68rem] font-bold"
                :class="ui.fontPx === option.value
                  ? 'bg-accent-primary/15 text-accent-primary'
                  : 'bg-bg-inset text-text-dim hover:bg-bg-hover hover:text-text-main'"
                @click="ui.setFontPx(option.value)"
              >{{ t(option.labelKey) }}</button>
              <span class="ml-2 self-center text-[0.65rem] text-text-subtle">{{ t('settings.appearance.current', { size: ui.fontPx }) }}</span>
            </div>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">{{ t('settings.appearance.theme') }}</p>
            <div class="flex gap-1.5">
              <button
                v-for="option in themeOptions"
                :key="option.id"
                type="button"
                class="flex items-center gap-2 rounded-md border px-2.5 py-1.5 text-[0.65rem] font-bold"
                :class="ui.theme === option.id
                  ? 'border-accent-primary/60 bg-accent-primary/12 text-accent-primary'
                  : 'border-border-base bg-bg-inset text-text-dim hover:bg-bg-hover hover:text-text-main'"
                @click="ui.setTheme(option.id)"
              >
                <span class="flex overflow-hidden rounded-full border border-border-base">
                  <span v-for="color in option.colors" :key="color" class="size-2.5" :style="{ background: color }"></span>
                </span>
                {{ t(option.labelKey) }}
              </button>
            </div>
            <p class="mt-2 text-[0.6rem] text-text-subtle">{{ t('settings.appearance.themeDesc') }}</p>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">{{ t('settings.appearance.density') }}</p>
            <div class="flex gap-1">
              <button
                v-for="option in densityOptions"
                :key="option.value"
                type="button"
                class="rounded-md px-2.5 py-1.5 text-[0.68rem] font-bold"
                :class="ui.density === option.value
                  ? 'bg-accent-primary/15 text-accent-primary'
                  : 'bg-bg-inset text-text-dim hover:bg-bg-hover hover:text-text-main'"
                @click="ui.setDensity(option.value)"
              >{{ t(option.labelKey) }}</button>
              <span class="ml-2 self-center text-[0.65rem] text-text-subtle">{{ t('settings.appearance.densityHint') }}</span>
            </div>
          </div>
          <p class="rounded-md border border-border-base bg-bg-muted p-3 text-[0.65rem] leading-4 text-text-subtle">
            {{ t('settings.appearance.desc') }}
          </p>
        </div>

        <!-- 路径 -->
        <div v-else-if="ui.settingsTab === 'paths'" class="space-y-2 text-xs">
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <div class="mb-2 flex items-center gap-2">
              <p class="text-[0.65rem] font-bold text-text-subtle">{{ t('游戏路径') }}</p>
              <span
                class="rounded px-1.5 py-0.5 text-[0.6rem]"
                :class="modStore.isLive ? 'bg-accent-success/15 text-accent-success' : 'bg-accent-warn/15 text-accent-warn'"
              >{{ modStore.isLive ? t('已接入真实数据') : t('未检测到游戏') }}</span>
              <span
                v-if="modStore.settings?.debug"
                class="rounded bg-accent-warn/15 px-1.5 py-0.5 text-[0.6rem] text-accent-warn"
              >{{ t('调试模式') }}</span>
              <span v-if="pathsInfo.found" class="text-[0.6rem] text-text-subtle"> {{ t('已扫描') }} {{ pathsInfo.mods_scanned }} {{ t('个模组') }}<span v-if="pathsInfo.broken">，{{ pathsInfo.broken }} {{ t('个无法解析') }}</span>
              </span>
            </div>
            <div v-for="field in pathFields" :key="field.key" class="mb-2">
              <p class="mb-0.5 text-[0.6rem] text-text-subtle">{{ field.label }}</p>
              <div class="flex items-center gap-1">
                <input
                  v-model="pathForm[field.key]"
                  type="text"
                  :placeholder="field.placeholder"
                  class="min-w-0 flex-1 rounded-md border bg-bg-inset px-2 py-1.5 font-mono text-[0.65rem] text-text-main outline-none"
                  :class="fieldError === field.key ? 'border-accent-danger' : 'border-border-base focus:border-accent-primary/60'"
                  @input="fieldError = ''"
                  @change="field.key === 'game_dir' && deriveFromGameDir()"
                />
                <button
                  type="button"
                  class="flex shrink-0 items-center gap-1 rounded-md bg-bg-inset px-2 py-1.5 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
                  :title="field.key === 'config_path' ? t('浏览选择 ModsConfig.xml') : t('浏览选择目录')"
                  @click="browsePath(field)"
                ><AppIcon name="folder" :size="12" />{{ t('浏览') }}</button>
                <button
                  type="button"
                  class="flex shrink-0 items-center rounded-md bg-bg-inset px-1.5 py-1.5 text-text-dim hover:bg-bg-hover hover:text-text-main disabled:cursor-not-allowed disabled:opacity-40"
                  :title="t('在资源管理器中打开')"
                  :disabled="!pathForm[field.key]"
                  @click="openPath(field)"
                ><AppIcon name="folder-open" :size="12" /></button>
                <button
                  type="button"
                  class="flex shrink-0 items-center rounded-md bg-bg-inset px-1.5 py-1.5 text-text-dim hover:bg-bg-hover hover:text-text-main disabled:cursor-not-allowed disabled:opacity-40"
                  :title="t('清空(留空 = 使用默认)')"
                  :disabled="!pathForm[field.key]"
                  @click="pathForm[field.key] = ''; fieldError = ''; field.key === 'game_dir' && deriveFromGameDir()"
                ><AppIcon name="x" :size="12" /></button>
              </div>
            </div>
            <p v-if="pathsInfo.game_exe" class="mb-2 break-all font-mono text-[0.6rem] text-text-subtle">{{ t('启动器：') }}{{ pathsInfo.game_exe }}</p>
            <div class="flex items-center gap-1.5">
              <button
                type="button"
                class="flex items-center gap-1 rounded-md bg-accent-primary/90 px-2.5 py-1.5 text-xs font-bold text-on-accent-primary hover:bg-accent-primary"
                @click="savePaths"
              ><AppIcon name="save" :size="12" />{{ t('保存并重新检测') }}</button>
              <button
                type="button"
                class="flex items-center gap-1 rounded-md bg-bg-inset px-2.5 py-1.5 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
                @click="autoDetect"
              ><AppIcon name="refresh" :size="12" />{{ t('恢复自动检测') }}</button>
            </div>
            <p class="mt-2 text-[0.6rem] leading-4 text-text-subtle"> {{ t('只填「游戏目录」即可：Mods / 工坊目录会自动推导（填完游戏目录即时回填，留空的字段才填）；未填 ModsConfig.xml 时默认使用安装目录下') }} <span class="font-mono">data/ModsConfig.xml</span>{{ t('。保存时校验：目录不存在会被拒绝；缺 RimWorld 可执行文件仍可保存（仅配置接入），但启动会走 Steam 协议回落。') }} </p>
          </div>

          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">{{ t('启动参数（可选，RimSort run_args 语义）') }}</p>
            <input
              v-model="launchArgs"
              type="text"
              :placeholder="t('如 -logfile player.log -popupwindow')"
              class="w-full rounded-md border border-border-base bg-bg-inset px-2 py-1.5 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
              @change="modStore.saveSetting('launch_args', launchArgs.trim())"
            />
            <p class="mt-1 text-[0.6rem] leading-4 text-text-subtle"> {{ t('传给 RimWorld 可执行文件的附加参数：空格分隔多个，含空格的路径用引号包裹（如') }} <span class="font-mono">-logfile "C:\my log.txt"</span>{{ t('）。留空直接启动；直启不可用回落 Steam 协议时不带参数。') }} </p>
          </div>
        </div>

        <!-- 排序 -->
        <div v-else-if="ui.settingsTab === 'databases'" class="space-y-3 text-xs">
          <DbSourcesSettings />
        </div>
        <div v-else-if="ui.settingsTab === 'sorting'" class="space-y-3 text-xs">
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">{{ t('默认排序策略（持久保存，自动排序时生效）') }}</p>
            <select v-model="strategy" class="w-full rounded-md border border-border-base bg-bg-inset px-2 py-1.5 text-xs text-text-main outline-none" @change="modStore.saveSetting('sort_strategy', strategy)">
              <option value="weighted-topological">{{ t('加权拓扑（推荐，按权重 + 规则）') }}</option>
              <option value="classic">{{ t('经典传播（约束同权,顺序靠基础权重）') }}</option>
              <option value="edge-enhanced">{{ t('增强传播（按约束牵连面加权,RimCrow 语义）') }}</option>
              <option value="alphabetical">{{ t('字母序（仅调试用）') }}</option>
            </select>
            <p class="mt-2 text-[0.65rem] leading-4 text-text-subtle"> {{ t('加权拓扑按核心 → 框架 → 库 → 内容的权重分层，叠加 loadAfter / loadBefore / force 规则；选择后立即保存并影响自动排序与 MCP 排序工具。') }} </p>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">{{ t('Tier zero 附加清单（逗号分隔 packageId,恒定最前置）') }}</p>
            <input
              v-model="tierExtra"
              :placeholder="t('如 o21s.prepatcher,自定义框架包')"
              class="w-full rounded-md border border-border-base bg-bg-inset px-2 py-1.5 text-xs text-text-main outline-none"
              @change="modStore.saveSetting('tier_zero_extra', tierExtra)"
            />
            <p class="mt-1 text-[0.65rem] leading-4 text-text-subtle">{{ t('Harmony / 原版本体与 DLC 已内置;此处只加清单之外的自定义框架模组。') }}</p>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="text-[0.65rem] leading-4 text-text-subtle"> {{ t('规则由三层合并：') }}<span class="font-bold text-text-dim">About.xml</span>{{ t('（模组自带）→') }} <span class="font-bold text-text-dim">{{ t('社区规则') }}</span>（communityRules.json）→ <span class="font-bold text-text-dim">{{ t('用户规则') }}</span>{{ t('（user_rules.json），按 RimSort 语义合并后参与排序与冲突检测。规则编辑在') }} <button type="button" class="text-accent-primary underline" @click="ui.navigate('sorting', { sidebarTab: 'rules' })">{{ t('排序页右栏「规则」页签') }}</button>。
            </p>
          </div>
        </div>

        <!-- 环境（对应 RimSort 的 instances：多个 ModsConfig.xml） -->
        <div v-else-if="ui.settingsTab === 'instances'">
          <InstancesPanel />
        </div>

        <!-- 高级 -->
        <div v-else-if="ui.settingsTab === 'advanced'" class="space-y-2 text-xs">
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">{{ t('数据目录') }}</p>
            <p class="break-all font-mono text-[0.65rem] text-text-dim">{{ t('data/（ModsConfig.xml、快照、MCP 密钥）') }}</p>
          </div>
          <!-- 调试入口默认隐藏:手改 data/settings.json 加 "debug_unlock": true 后才显示 -->
          <div v-if="modStore.settings?.debug_unlock" class="rounded-md border border-border-base bg-bg-muted p-3">
            <div class="flex items-center gap-2">
              <input
                type="checkbox"
                class="accent-accent-primary"
                :checked="!!modStore.settings?.debug"
                @change="modStore.setDebugMode($event.target.checked)"
              />
              <span class="font-bold text-text-dim">{{ t('调试模式') }}</span>
              <span class="rounded px-1 text-[0.6rem]" :class="modStore.settings?.debug ? 'bg-accent-warn/15 text-accent-warn' : 'bg-bg-active text-text-subtle'">{{ modStore.settings?.debug ? t('调试状态运行中') : t('未开启') }}</span>
              <button
                type="button"
                class="ml-auto flex items-center gap-1 rounded bg-bg-inset px-2 py-0.5 text-[0.65rem] text-text-subtle hover:bg-bg-hover hover:text-text-main"
                :title="t('调试模式下可用 F12 开关;启动时已带 --debug 的话 F12 也一直可用')"
                @click="modStore.openDevtools()"
              ><AppIcon name="wrench" :size="11" />{{ t('打开 DevTools') }}</button>
              <button
                type="button"
                class="flex items-center gap-1 rounded bg-bg-inset px-2 py-0.5 text-[0.65rem] text-text-subtle hover:bg-bg-hover hover:text-text-main"
                @click="modStore.openDebugFolder()"
              ><AppIcon name="folder-open" :size="11" />{{ t('settings.advanced.openDebugFolder') }}</button>
            </div>
            <p class="mt-1.5 text-[0.6rem] leading-4 text-text-subtle">
              {{ t('settings.advanced.debugDesc1') }}
              {{ t('settings.advanced.debugDesc2', { dir: 'data/debug/' }) }}
              {{ t('settings.advanced.debugDesc3') }}
            </p>
          </div>
        </div>

        <!-- 关于 -->
        <div v-else-if="ui.settingsTab === 'about'" class="space-y-2 text-xs">
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">{{ t('应用更新') }}</p>
            <div class="flex flex-wrap items-center gap-2">
              <span class="text-[0.65rem] text-text-subtle">{{ t('当前版本') }} v{{ modStore.meta?.version || '0.11.0' }}</span>
              <button
                type="button"
                class="flex items-center gap-1 rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main disabled:cursor-not-allowed disabled:opacity-50"
                :disabled="checking"
                @click="checkUpdates"
              ><AppIcon name="refresh" :size="12" :class="checking ? 'animate-spin' : ''" />{{ checking ? t('正在检查更新…') : t('检查更新') }}</button>
              <button
                v-if="updateError"
                type="button"
                class="flex items-center gap-1 rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-subtle hover:bg-bg-hover hover:text-text-main"
                @click="openReleasesPage"
              ><AppIcon name="external-link" :size="12" />{{ t('打开发布页') }}</button>
            </div>
            <p v-if="updateError" class="mt-2 rounded bg-accent-danger/10 px-2 py-1 text-[0.65rem] leading-4 text-accent-danger">{{ t('检查更新失败：{n0}', { n0: updateError }) }}</p>
            <template v-else-if="modStore.appUpdate?.ok">
              <template v-if="modStore.appUpdate.is_newer">
                <p class="mt-2 text-[0.65rem] font-bold text-accent-primary">{{ t('发现新版本 v{n0}', { n0: modStore.appUpdate.latest }) }}</p>
                <p v-if="modStore.appUpdate.published_at" class="text-[0.6rem] text-text-subtle">{{ t('发布日期：{n0}', { n0: formatUpdateDate(modStore.appUpdate.published_at) }) }}</p>
                <details v-if="modStore.appUpdate.notes" class="mt-1">
                  <summary class="cursor-pointer text-[0.65rem] text-text-dim">{{ t('更新内容') }}</summary>
                  <pre class="mt-1 max-h-40 overflow-auto whitespace-pre-wrap break-words rounded bg-bg-inset p-2 text-[0.6rem] leading-4 text-text-dim">{{ modStore.appUpdate.notes }}</pre>
                </details>
                <button
                  v-if="modStore.appUpdate.asset"
                  type="button"
                  class="mt-2 flex items-center gap-1 rounded-md bg-accent-primary/90 px-2.5 py-1 text-xs font-bold text-on-accent-primary hover:bg-accent-primary disabled:cursor-not-allowed disabled:opacity-50"
                  :disabled="downloading"
                  @click="downloadAndInstall"
                ><AppIcon name="download" :size="12" />{{ downloading ? t('正在下载安装包…') : t('下载并安装') }}</button>
                <button
                  v-else
                  type="button"
                  class="mt-2 flex items-center gap-1 rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
                  @click="openReleasesPage"
                ><AppIcon name="external-link" :size="12" />{{ t('打开发布页') }}</button>
                <p v-if="downloading" class="mt-1 text-[0.6rem] leading-4 text-text-subtle">{{ t('正在启动安装器，应用即将退出…') }}</p>
                <p v-if="actionError" class="mt-1 text-[0.6rem] leading-4 text-accent-danger">{{ t('更新失败：{n0}', { n0: actionError }) }}</p>
              </template>
              <p v-else class="mt-2 text-[0.65rem] text-accent-success">{{ t('已是最新版本（v{n0}）', { n0: modStore.appUpdate.current }) }}</p>
            </template>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="text-sm font-bold text-text-main">RimForge <span class="font-mono text-[0.65rem] text-text-subtle">v{{ modStore.meta?.version || '0.1.0' }}</span></p>
            <p class="mt-1 text-[0.65rem] leading-4 text-text-subtle">{{ t('RimWorld 模组管理器：排序 / 库存 / 规则 / 诊断，内置 MCP 服务供外部 AI 调用。') }}</p>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">{{ t('许可证') }}</p>
            <p class="text-[0.65rem] leading-4 text-text-dim">{{ t('以 MIT 许可发布') }}</p>
            <div class="mt-2 flex flex-wrap gap-1.5">
              <button
                type="button"
                class="flex items-center gap-1 rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
                @click="openAppFile('LICENSE')"
              ><AppIcon name="external-link" :size="12" />{{ t('查看许可证') }}</button>
              <button
                type="button"
                class="flex items-center gap-1 rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
                @click="openAppFile('THIRD_PARTY_NOTICES.md')"
              ><AppIcon name="external-link" :size="12" />{{ t('第三方许可') }}</button>
            </div>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">{{ t('设计参考与致谢') }}</p>
            <ul class="space-y-0.5 text-[0.65rem] leading-4 text-text-dim">
              <li>{{ t('RimCrow（MIT）— 行为规范：规则合并链、快照三档、界面信息架构') }}</li>
              <li>{{ t('RimSort（GPL-3.0）— 仅格式与语义：排序分层、规则 schema、导入导出格式') }}</li>
              <li>{{ t('BetterModSort（Apache-2.0）— 错误归因模式：五类日志富化') }}</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, inject, onMounted, reactive, ref, watch } from 'vue'
import { useUiStore } from '../stores/ui'
import { useModStore } from '../stores/mods'
import { useConfirmStore } from '../stores/confirm'
import { availableLocales } from '../i18n'
import { call } from '../lib/bridge'
import { toast } from '../lib/toast'
import TabButton from '../components/TabButton.vue'
import McpSettings from '../components/McpSettings.vue'
import DbSourcesSettings from '../components/DbSourcesSettings.vue'
import InstancesPanel from '../components/InstancesPanel.vue'
import AppIcon from '../components/AppIcon.vue'

// 深链消费(§0):navigate('settings', {tab}) → 先切页后传参,一次性消费
function applyPendingParams() {
  const params = ui.takePendingParams()
  if (params?.tab) ui.settingsTab = params.tab
}

const ui = useUiStore()
const modStore = useModStore()
const confirm = useConfirmStore()
const t = inject('t', (k) => k)

function onLocaleChange(event) {
  const value = event.target.value
  ui.setLocale(value)
  // 同步到后端 settings.json，跨重装保持
  modStore.saveSetting('locale', value)
}

// ---- 应用自更新（设置 → 关于） ----
const checking = ref(false)
const downloading = ref(false)
const updateError = ref('')
const actionError = ref('')

function formatUpdateDate(value) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? String(value || '') : date.toLocaleDateString()
}

function openReleasesPage() {
  modStore.openExternal(modStore.appUpdate?.release_url || 'https://github.com/YGHHT/rimforge/releases')
}

async function openAppFile(name) {
  const res = await call('open_app_file', name)
  if (!res?.ok) toast.error(res?.error || t('文件未找到'))
}

async function checkUpdates() {
  checking.value = true
  updateError.value = ''
  actionError.value = ''
  const res = await modStore.checkAppUpdate(true)
  checking.value = false
  if (!res?.ok) updateError.value = res?.error || 'unknown error'
}

async function downloadAndInstall() {
  downloading.value = true
  actionError.value = ''
  const downloaded = await modStore.downloadAppUpdate()
  if (!downloaded?.ok) {
    downloading.value = false
    actionError.value = downloaded?.error || 'download failed'
    return
  }
  const installed = await modStore.installAppUpdate()
  if (!installed?.ok) {
    downloading.value = false
    actionError.value = installed?.error || 'install failed'
  }
}

watch(() => ui.pendingParams, (p) => { if (p) applyPendingParams() })

onMounted(() => {
  applyPendingParams()
  modStore.loadSettings().then(() => {
    strategy.value = modStore.settings?.sort_strategy || 'weighted-topological'
    tierExtra.value = modStore.settings?.tier_zero_extra || ''
    launchArgs.value = modStore.settings?.launch_args || ''
  })
  refreshPaths()
  void loadMultiplayerStatus()
  void loadLanguagePackStatus()
})

const strategy = ref('weighted-topological')
const tierExtra = ref('')
const launchArgs = ref('')

const pathForm = reactive({ config_path: '', game_dir: '', mods_dir: '', workshop_dir: '' })
const pathsInfo = computed(() => modStore.meta?.paths || {})
// 校验失败的字段(apply_paths 返回 error.field),对应输入框标红
const fieldError = ref('')

const pathFields = [
  { key: 'game_dir', label: t('游戏目录（必填即可接入）'), placeholder: t('如 E:\\SteamLibrary\\steamapps\\common\\RimWorld') },
  { key: 'config_path', label: t('ModsConfig.xml（可选，默认标准位置）'), placeholder: t('如 C:\\Users\\你\\AppData\\LocalLow\\Ludeon Studios\\RimWorld by Ludeon Studios\\Config\\ModsConfig.xml') },
  { key: 'mods_dir', label: t('本地 Mods 目录（可选）'), placeholder: t('默认 <游戏目录>\\Mods') },
  { key: 'workshop_dir', label: t('创意工坊目录（可选）'), placeholder: t('默认 steamapps\\workshop\\content\\294100') },
]

async function refreshPaths() {
  await modStore.loadMeta()
  const info = modStore.meta?.paths || {}
  pathForm.config_path = info.config || ''
  pathForm.game_dir = info.game_dir || ''
  pathForm.mods_dir = info.mods_dir || ''
  pathForm.workshop_dir = info.workshop_dir || ''
}

async function savePaths() {
  const res = await modStore.applyPaths({
    config_path: pathForm.config_path,
    game_dir: pathForm.game_dir,
    mods_dir: pathForm.mods_dir,
    workshop_dir: pathForm.workshop_dir,
  })
  if (!res?.ok && res?.error?.field) fieldError.value = res.error.field
  await refreshPaths()
}

async function autoDetect() {
  fieldError.value = ''
  await modStore.applyPaths({})
  await refreshPaths()
}

// 浏览按钮:config_path 选文件(XML),其余选目录;桌面模式调原生对话框,CLI 下提示不可用
async function browsePath(field) {
  const res = field.key === 'config_path'
    ? await call('pick_file', [t('XML 配置 (*.xml)')])
    : await call('pick_folder')
  if (res?.ok && res.path) {
    pathForm[field.key] = res.path
    fieldError.value = ''
    if (field.key === 'game_dir') await deriveFromGameDir()
  } else if (res?.error) {
    toast.error(res.error.message)
  }
}

async function openPath(field) {
  const res = await call('open_path', pathForm[field.key])
  if (!res?.ok && res?.error) toast.error(res.error.message)
}

// 填完游戏目录即时推导(RimSort 语义):只回填留空的字段,不覆盖用户已填内容
async function deriveFromGameDir() {
  const res = await call('derive_paths', { ...pathForm })
  if (!res?.ok) return
  const derived = res.paths || {}
  if (!pathForm.mods_dir && derived.mods_dir) pathForm.mods_dir = derived.mods_dir
  if (!pathForm.config_path && derived.config) pathForm.config_path = derived.config
}

// 恢复默认(RimSort Reset to Defaults 语义):偏好键回默认;路径/环境保留
async function resetSettings() {
  const ok = await confirm.ask({
    title: t('恢复默认设置'),
    message: t('以下偏好将重置为默认:\n排序策略 / Tier zero 清单 / 调试模式 / 贴图选项与试运行 / 启动前自动补齐 / 启动参数 / 联机兼容检测 / 语言包贴边 / 界面外观与语言。\n游戏路径与环境不受影响。'),
    confirmLabel: t('恢复默认'),
    danger: true,
  })
  if (!ok) return
  const res = await call('reset_settings')
  if (!res?.ok) {
    toast.error(t('恢复默认失败'))
    return
  }
  modStore.settings = res.settings
  // 前端外观持久化在 localStorage,一并回默认
  ui.setTheme('dark')
  ui.setFontPx(18)
  ui.setDensity('standard')
  ui.setLocale('zh')
  strategy.value = 'weighted-topological'
  tierExtra.value = ''
  launchArgs.value = ''
  toast.success(t('已恢复默认设置'))
}

const tabs = computed(() => [
  { id: 'general', label: t('settings.tabs.general') },
  { id: 'appearance', label: t('settings.tabs.appearance') },
  { id: 'paths', label: t('settings.tabs.paths') },
  { id: 'databases', label: t('settings.tabs.databases') },
  { id: 'instances', label: t('settings.tabs.instances') },
  { id: 'sorting', label: t('settings.tabs.sorting') },
  { id: 'mcp', label: t('settings.tabs.mcp') },
  { id: 'advanced', label: t('settings.tabs.advanced') },
  { id: 'about', label: t('settings.tabs.about') },
])

const fontOptions = [
  { labelKey: 'settings.appearance.small', value: 16 },
  { labelKey: 'settings.appearance.standardFont', value: 18 },
  { labelKey: 'settings.appearance.large', value: 20 },
  { labelKey: 'settings.appearance.xlarge', value: 22 },
]

const themeOptions = [
  { id: 'dark', labelKey: 'settings.appearance.dark', colors: ['#0e1014', '#e0893c', '#3fb950'] },
  { id: 'light', labelKey: 'settings.appearance.light', colors: ['#f6f7f9', '#c4711f', '#1a7f37'] },
  { id: 'cyber', labelKey: 'settings.appearance.cyber', colors: ['#0f172a', '#06b6d4', '#10b981'] },
]

const densityOptions = [
  { value: 'compact', labelKey: 'settings.appearance.compact' },
  { value: 'standard', labelKey: 'settings.appearance.standard' },
  { value: 'relaxed', labelKey: 'settings.appearance.relaxed' },
]

// ---- 多人联机兼容检测(默认关;数据在 bridge.multiplayer) ----
const mpStatus = ref({})
const mpUpdating = ref(false)

async function loadMultiplayerStatus() {
  const res = await call('multiplayer_status')
  if (res?.ok) mpStatus.value = res
}

async function toggleMultiplayer(event) {
  const res = await call('multiplayer_set_enabled', !!event.target.checked)
  if (res?.ok) mpStatus.value = res
}

async function updateMultiplayer() {
  mpUpdating.value = true
  const res = await call('multiplayer_update')
  mpUpdating.value = false
  if (res?.ok) {
    mpStatus.value = res
    toast.success(t('兼容表已更新:官方 {n0} 条 / 补丁声明 {n1}', { n0: res.official_entries ?? 0, n1: res.source_ids ?? 0 }))
  } else if (res?.error) toast.error(res.error.message)
}

// ---- 翻译语言包(识别常开;贴边为可选排序后处理) ----
const lpPackCount = ref(0)

async function loadLanguagePackStatus() {
  const res = await call('language_packs_list')
  lpPackCount.value = res?.count ?? 0
}

async function toggleLpFollow(event) {
  await modStore.saveSetting('language_packs_follow_targets', !!event.target.checked)
  void loadLanguagePackStatus()
}
</script>

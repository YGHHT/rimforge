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
        title="把偏好类设置恢复为默认;游戏路径与环境保留"
        @click="resetSettings"
      ><AppIcon name="undo" :size="12" />恢复默认</button>
    </div>
    <div class="flex-1 overflow-y-auto p-4">
      <div class="mx-auto w-full max-w-2xl">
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
              <option value="zh">{{ t('language.zh') }}</option>
              <option value="en">{{ t('language.en') }}</option>
            </select>
          </div>
          <label class="flex items-center gap-2 rounded-md border border-border-base bg-bg-muted p-3 text-text-dim">
            <input type="checkbox" disabled class="accent-accent-primary" />
            启动时检查软件更新（待接入）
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
            title="点 ✕ 不退出:窗口藏进托盘角,MCP 服务继续常驻;托盘右键可显示窗口或真正退出"
          >
            <input
              type="checkbox"
              class="accent-accent-primary"
              :checked="!!modStore.settings?.close_to_tray"
              @change="modStore.saveSetting('close_to_tray', $event.target.checked)"
            />
            关闭窗口时最小化到托盘
          </label>
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <div class="flex items-center gap-2">
              <input
                type="checkbox"
                class="accent-accent-primary"
                :checked="!!mpStatus.feature_enabled"
                @change="toggleMultiplayer($event)"
              />
              <span class="font-bold text-text-dim">多人联机兼容检测</span>
              <span class="rounded bg-bg-active px-1 text-[0.6rem] text-text-subtle">
                官方表 {{ mpStatus.official_entries ?? 0 }} 条 · 补丁声明 {{ mpStatus.source_ids ?? 0 }}
              </span>
              <button
                type="button"
                class="ml-auto flex items-center gap-1 rounded bg-bg-inset px-2 py-0.5 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
                :disabled="mpUpdating"
                title="下载官方兼容表 + 扫描 Multiplayer-Compatibility 源码声明"
                @click="updateMultiplayer"
              >{{ mpUpdating ? '更新中…' : '更新兼容表' }}</button>
            </div>
            <p class="mt-1.5 text-[0.6rem] leading-4 text-text-subtle">
              对接 RimWorld Multiplayer 官方兼容表;仅当已安装 Multiplayer 模组时,列表会给模组标联机可用性徽标。不联机的玩家保持关闭即可。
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
              <span class="font-bold text-text-dim">语言包自动贴边</span>
              <span class="rounded bg-bg-active px-1 text-[0.6rem] text-text-subtle">已识别 {{ lpPackCount }} 个语言包</span>
            </div>
            <p class="mt-1.5 text-[0.6rem] leading-4 text-text-subtle">
              自动排序后把翻译语言包移到其翻译目标模组之后（RimCrow language_packs_follow_targets 语义）；只在置信度足够且不破坏现有约束时移动。语言包识别与徽标始终开启。
            </p>
          </div>
        </div>

        <!-- 外观 -->
        <div v-else-if="ui.settingsTab === 'appearance'" class="space-y-3 text-xs">
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">界面字号</p>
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
              >{{ option.label }}</button>
              <span class="ml-2 self-center text-[0.65rem] text-text-subtle">当前 {{ ui.fontPx }}px，重启后保持</span>
            </div>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">主题</p>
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
                {{ option.label }}
              </button>
            </div>
            <p class="mt-2 text-[0.6rem] text-text-subtle">实时生效；深色为默认，赛博主题致敬 RimCrow 配色。</p>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">界面密度</p>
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
              >{{ option.label }}</button>
              <span class="ml-2 self-center text-[0.65rem] text-text-subtle">实时生效，重启后保持</span>
            </div>
          </div>
          <p class="rounded-md border border-border-base bg-bg-muted p-3 text-[0.65rem] leading-4 text-text-subtle">
            界面遵循扁平实心面板风格：无装饰动画、无玻璃拟态、五色语义色板。字号与密度均实时生效。
          </p>
        </div>

        <!-- 路径 -->
        <div v-else-if="ui.settingsTab === 'paths'" class="space-y-2 text-xs">
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <div class="mb-2 flex items-center gap-2">
              <p class="text-[0.65rem] font-bold text-text-subtle">游戏路径</p>
              <span
                class="rounded px-1.5 py-0.5 text-[0.6rem]"
                :class="modStore.isLive ? 'bg-accent-success/15 text-accent-success' : 'bg-accent-warn/15 text-accent-warn'"
              >{{ modStore.isLive ? '已接入真实数据' : '未检测到游戏' }}</span>
              <span
                v-if="modStore.settings?.debug"
                class="rounded bg-accent-warn/15 px-1.5 py-0.5 text-[0.6rem] text-accent-warn"
              >调试模式</span>
              <span v-if="pathsInfo.found" class="text-[0.6rem] text-text-subtle">
                已扫描 {{ pathsInfo.mods_scanned }} 个模组<span v-if="pathsInfo.broken">，{{ pathsInfo.broken }} 个无法解析</span>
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
                  :title="field.key === 'config_path' ? '浏览选择 ModsConfig.xml' : '浏览选择目录'"
                  @click="browsePath(field)"
                ><AppIcon name="folder" :size="12" />浏览</button>
                <button
                  type="button"
                  class="flex shrink-0 items-center rounded-md bg-bg-inset px-1.5 py-1.5 text-text-dim hover:bg-bg-hover hover:text-text-main disabled:cursor-not-allowed disabled:opacity-40"
                  title="在资源管理器中打开"
                  :disabled="!pathForm[field.key]"
                  @click="openPath(field)"
                ><AppIcon name="folder-open" :size="12" /></button>
                <button
                  type="button"
                  class="flex shrink-0 items-center rounded-md bg-bg-inset px-1.5 py-1.5 text-text-dim hover:bg-bg-hover hover:text-text-main disabled:cursor-not-allowed disabled:opacity-40"
                  title="清空(留空 = 使用默认)"
                  :disabled="!pathForm[field.key]"
                  @click="pathForm[field.key] = ''; fieldError = ''; field.key === 'game_dir' && deriveFromGameDir()"
                ><AppIcon name="x" :size="12" /></button>
              </div>
            </div>
            <p v-if="pathsInfo.game_exe" class="mb-2 break-all font-mono text-[0.6rem] text-text-subtle">启动器：{{ pathsInfo.game_exe }}</p>
            <div class="flex items-center gap-1.5">
              <button
                type="button"
                class="flex items-center gap-1 rounded-md bg-accent-primary/90 px-2.5 py-1.5 text-xs font-bold text-on-accent-primary hover:bg-accent-primary"
                @click="savePaths"
              ><AppIcon name="save" :size="12" />保存并重新检测</button>
              <button
                type="button"
                class="flex items-center gap-1 rounded-md bg-bg-inset px-2.5 py-1.5 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
                @click="autoDetect"
              ><AppIcon name="refresh" :size="12" />恢复自动检测</button>
            </div>
            <p class="mt-2 text-[0.6rem] leading-4 text-text-subtle">
              只填「游戏目录」即可：Mods / 工坊目录会自动推导（填完游戏目录即时回填，留空的字段才填）；未填 ModsConfig.xml 时默认使用安装目录下 <span class="font-mono">data/ModsConfig.xml</span>。保存时校验：目录不存在会被拒绝；缺 RimWorld 可执行文件仍可保存（仅配置接入），但启动会走 Steam 协议回落。
            </p>
          </div>

          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">启动参数（可选，RimSort run_args 语义）</p>
            <input
              v-model="launchArgs"
              type="text"
              placeholder="如 -logfile player.log -popupwindow"
              class="w-full rounded-md border border-border-base bg-bg-inset px-2 py-1.5 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
              @change="modStore.saveSetting('launch_args', launchArgs.trim())"
            />
            <p class="mt-1 text-[0.6rem] leading-4 text-text-subtle">
              传给 RimWorld 可执行文件的附加参数：空格分隔多个，含空格的路径用引号包裹（如 <span class="font-mono">-logfile "C:\my log.txt"</span>）。留空直接启动；直启不可用回落 Steam 协议时不带参数。
            </p>
          </div>
        </div>

        <!-- 排序 -->
        <div v-else-if="ui.settingsTab === 'databases'" class="space-y-3 text-xs">
          <DbSourcesSettings />
        </div>
        <div v-else-if="ui.settingsTab === 'sorting'" class="space-y-3 text-xs">
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">默认排序策略（持久保存，自动排序时生效）</p>
            <select v-model="strategy" class="w-full rounded-md border border-border-base bg-bg-inset px-2 py-1.5 text-xs text-text-main outline-none" @change="modStore.saveSetting('sort_strategy', strategy)">
              <option value="weighted-topological">加权拓扑（推荐，按权重 + 规则）</option>
              <option value="classic">经典传播（约束同权,顺序靠基础权重）</option>
              <option value="edge-enhanced">增强传播（按约束牵连面加权,RimCrow 语义）</option>
              <option value="alphabetical">字母序（仅调试用）</option>
            </select>
            <p class="mt-2 text-[0.65rem] leading-4 text-text-subtle">
              加权拓扑按核心 → 框架 → 库 → 内容的权重分层，叠加 loadAfter / loadBefore / force 规则；选择后立即保存并影响自动排序与 MCP 排序工具。
            </p>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">Tier zero 附加清单（逗号分隔 packageId,恒定最前置）</p>
            <input
              v-model="tierExtra"
              placeholder="如 o21s.prepatcher,自定义框架包"
              class="w-full rounded-md border border-border-base bg-bg-inset px-2 py-1.5 text-xs text-text-main outline-none"
              @change="modStore.saveSetting('tier_zero_extra', tierExtra)"
            />
            <p class="mt-1 text-[0.65rem] leading-4 text-text-subtle">Harmony / 原版本体与 DLC 已内置;此处只加清单之外的自定义框架模组。</p>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="text-[0.65rem] leading-4 text-text-subtle">
              规则由三层合并：<span class="font-bold text-text-dim">About.xml</span>（模组自带）→ <span class="font-bold text-text-dim">社区规则</span>（communityRules.json）→ <span class="font-bold text-text-dim">用户规则</span>（user_rules.json），按 RimSort 语义合并后参与排序与冲突检测。规则编辑在 <button type="button" class="text-accent-primary underline" @click="ui.navigate('sorting', { sidebarTab: 'rules' })">排序页右栏「规则」页签</button>。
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
            <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">数据目录</p>
            <p class="break-all font-mono text-[0.65rem] text-text-dim">data/（ModsConfig.xml、快照、MCP 密钥）</p>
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
              <span class="font-bold text-text-dim">调试模式</span>
              <span class="rounded px-1 text-[0.6rem]" :class="modStore.settings?.debug ? 'bg-accent-warn/15 text-accent-warn' : 'bg-bg-active text-text-subtle'">{{ modStore.settings?.debug ? '调试状态运行中' : '未开启' }}</span>
              <button
                type="button"
                class="ml-auto flex items-center gap-1 rounded bg-bg-inset px-2 py-0.5 text-[0.65rem] text-text-subtle hover:bg-bg-hover hover:text-text-main"
                title="调试模式下可用 F12 开关;启动时已带 --debug 的话 F12 也一直可用"
                @click="modStore.openDevtools()"
              ><AppIcon name="wrench" :size="11" />打开 DevTools</button>
              <button
                type="button"
                class="flex items-center gap-1 rounded bg-bg-inset px-2 py-0.5 text-[0.65rem] text-text-subtle hover:bg-bg-hover hover:text-text-main"
                @click="modStore.openDebugFolder()"
              ><AppIcon name="folder-open" :size="11" />打开调试文件夹</button>
            </div>
            <p class="mt-1.5 text-[0.6rem] leading-4 text-text-subtle">
              正常运行之上叠加所有调试内容，实时生效：真实游戏接入、模组、排序、MCP 一切照常，额外并入外部调试日志与详细日志（data/logs/rimforge.log）；关闭后仅移除调试内容。
              把 Player.log 等日志文件放进 <span class="font-mono">data/debug/</span> 文件夹即可导入，诊断页 → 日志直接查看；不注入任何演示日志，没有文件就是空状态。
              调试模式下 WebView2 DevTools 可用：F12 或上方按钮打开（本次启动即已开调试则 F12 直接生效；中途开启调试的用按钮，免重启）。
            </p>
          </div>
        </div>

        <!-- 关于 -->
        <div v-else-if="ui.settingsTab === 'about'" class="space-y-2 text-xs">
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">应用更新</p>
            <p class="text-[0.65rem] leading-4 text-text-subtle">检查新版本、下载与安装将在发布渠道接入后开放。</p>
            <button
              type="button"
              disabled
              class="mt-2 flex cursor-not-allowed items-center gap-1 rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-disabled"
            ><AppIcon name="refresh" :size="12" />检查更新</button>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="text-sm font-bold text-text-main">RimForge <span class="font-mono text-[0.65rem] text-text-subtle">v{{ modStore.meta?.version || '0.1.0' }}</span></p>
            <p class="mt-1 text-[0.65rem] leading-4 text-text-subtle">RimWorld 模组管理器：排序 / 库存 / 规则 / 诊断，内置 MCP 服务供外部 AI 调用。</p>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-3">
            <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">设计参考与致谢</p>
            <ul class="space-y-0.5 text-[0.65rem] leading-4 text-text-dim">
              <li>RimCrow（MIT）— 行为规范：规则合并链、快照三档、界面信息架构</li>
              <li>RimSort（GPL-3.0）— 仅格式与语义：排序分层、规则 schema、导入导出格式</li>
              <li>BetterModSort（Apache-2.0）— 错误归因模式：五类日志富化</li>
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
  { key: 'game_dir', label: '游戏目录（必填即可接入）', placeholder: '如 E:\\SteamLibrary\\steamapps\\common\\RimWorld' },
  { key: 'config_path', label: 'ModsConfig.xml（可选，默认标准位置）', placeholder: '如 C:\\Users\\你\\AppData\\LocalLow\\Ludeon Studios\\RimWorld by Ludeon Studios\\Config\\ModsConfig.xml' },
  { key: 'mods_dir', label: '本地 Mods 目录（可选）', placeholder: '默认 <游戏目录>\\Mods' },
  { key: 'workshop_dir', label: '创意工坊目录（可选）', placeholder: '默认 steamapps\\workshop\\content\\294100' },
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
    ? await call('pick_file', ['XML 配置 (*.xml)'])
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
    title: '恢复默认设置',
    message: '以下偏好将重置为默认:\n排序策略 / Tier zero 清单 / 调试模式 / 贴图选项与试运行 / 启动前自动补齐 / 启动参数 / 联机兼容检测 / 语言包贴边 / 界面外观与语言。\n游戏路径与环境不受影响。',
    confirmLabel: '恢复默认',
    danger: true,
  })
  if (!ok) return
  const res = await call('reset_settings')
  if (!res?.ok) {
    toast.error('恢复默认失败')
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
  toast.success('已恢复默认设置')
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
  { label: '小 16', value: 16 },
  { label: '标准 18', value: 18 },
  { label: '大 20', value: 20 },
  { label: '特大 22', value: 22 },
]

const themeOptions = [
  { id: 'dark', label: '深色', colors: ['#0e1014', '#e0893c', '#3fb950'] },
  { id: 'light', label: '浅色', colors: ['#f6f7f9', '#c4711f', '#1a7f37'] },
  { id: 'cyber', label: '赛博', colors: ['#0f172a', '#06b6d4', '#10b981'] },
]

const densityOptions = [
  { value: 'compact', label: '紧凑' },
  { value: 'standard', label: '标准' },
  { value: 'relaxed', label: '宽松' },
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
    toast.success(`兼容表已更新:官方 ${res.official_entries ?? 0} 条 / 补丁声明 ${res.source_ids ?? 0}`)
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

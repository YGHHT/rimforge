<template>
  <div class="flex h-full w-full gap-1">
    <!-- 左：工具列表 -->
    <section class="flex w-48 shrink-0 flex-col rounded-md border border-border-base bg-bg-surface">
      <div class="border-b border-border-base px-3 py-2 text-xs font-bold text-text-dim">工具</div>
      <div class="flex-1 overflow-y-auto p-2">
        <button
          v-for="tool in tools"
          :key="tool.id"
          type="button"
          class="mb-1 block w-full rounded-md px-2 py-2 text-left text-xs"
          :class="activeTool === tool.id
            ? 'bg-accent-primary/15 text-accent-primary'
            : 'text-text-dim hover:bg-bg-hover'"
          @click="openTool(tool.id)"
        >
          {{ tool.label }}
          <span class="mt-0.5 block text-[0.6rem] text-text-subtle">{{ tool.desc }}</span>
        </button>
      </div>
      <div class="border-t border-border-base p-2">
        <p class="mb-1 text-[0.6rem] font-bold text-text-subtle">前往专属页面</p>
        <button
          v-for="jump in pageJumps"
          :key="jump.page"
          type="button"
          class="mb-0.5 block w-full rounded-md px-2 py-1.5 text-left text-xs text-text-dim hover:bg-bg-hover hover:text-text-main"
          @click="ui.navigate(jump.page)"
        >
          {{ jump.label }}
          <span class="mt-0.5 block text-[0.6rem] text-text-subtle">{{ jump.desc }}</span>
        </button>
      </div>
      <p v-if="!modStore.isLive" class="border-t border-border-base p-2 text-[0.6rem] leading-4 text-text-subtle">
        演示模式：无本地模组目录，多数工具不可用。检测到游戏后自动启用。
      </p>
    </section>

    <!-- 右：工具面板 -->
    <section class="flex min-w-0 flex-1 flex-col rounded-md border border-border-base bg-bg-surface">
      <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
        <span class="text-xs font-bold text-text-dim">{{ activeLabel }}</span>
        <button
          v-if="canRefresh"
          type="button"
          class="ml-auto rounded-md bg-bg-muted px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
          @click="openTool(activeTool)"
        >刷新</button>
      </div>
      <div class="flex-1 overflow-y-auto p-3 text-xs">
        <!-- 规则库管理 -->
        <template v-if="activeTool === 'rulesdb'">
          <div v-if="rulesDbInfo" class="mb-2 grid grid-cols-3 gap-2 text-center">
            <div class="rounded-md border border-border-base bg-bg-muted p-2">
              <p class="text-sm font-bold">{{ rulesDbInfo.installed ? rulesDbInfo.entry_count : '未安装' }}</p>
              <p class="text-[0.6rem] text-text-subtle">规则条目</p>
            </div>
            <div class="rounded-md border border-border-base bg-bg-muted p-2">
              <p class="text-sm font-bold" :class="rulesDbInfo.stale ? 'text-accent-warn' : 'text-accent-success'">
                {{ rulesDbInfo.stale ? '已过期' : (rulesDbInfo.installed ? '新鲜' : '—') }}
              </p>
              <p class="text-[0.6rem] text-text-subtle">状态</p>
            </div>
            <div class="rounded-md border border-border-base bg-bg-muted p-2">
              <p class="text-sm font-bold">{{ rulesDbInfo.updated_at ? new Date(rulesDbInfo.updated_at * 1000).toLocaleString() : '—' }}</p>
              <p class="text-[0.6rem] text-text-subtle">最近更新</p>
            </div>
          </div>
          <p v-if="rulesDbInfo?.url" class="mb-2 break-all font-mono text-[0.6rem] text-text-subtle">{{ rulesDbInfo.url }}</p>
          <button
            type="button"
            class="rounded-md bg-accent-primary/90 px-3 py-1.5 text-[0.7rem] font-bold text-on-accent-primary hover:bg-accent-primary"
            @click="updateRulesDb"
          >{{ rulesDbInfo?.installed ? '更新社区规则库' : '下载社区规则库' }}</button>
          <p class="mt-2 text-[0.6rem] leading-4 text-text-subtle">
            兼容 RimSort Community-Rules-Database 格式；下载后规则页「社区库」来源即刻可用，并参与排序与 MCP 诊断。
          </p>
        </template>

        <!-- SteamCMD -->
        <template v-else-if="activeTool === 'steamcmd'">
          <div class="mb-2 flex items-center gap-2 text-[0.7rem]">
            <span :class="steamcmdInfo?.installed ? 'text-accent-success' : 'text-accent-warn'">
              {{ steamcmdInfo?.installed ? `已安装：${steamcmdInfo.path}` : '未安装' }}
            </span>
            <button class="ml-auto rounded bg-accent-primary/90 px-2 py-1 text-[0.65rem] font-bold text-on-accent-primary hover:bg-accent-primary" @click="modStore.steamcmdDownload().then(loadSteamcmd)">
              {{ steamcmdInfo?.installed ? '重新下载' : '下载 SteamCMD' }}
            </button>
          </div>
          <p class="mb-2 text-[0.6rem] leading-4 text-text-subtle">
            匿名登录下载工坊内容（多数创意工坊物品可用，需登录的内容除外）。下载完成后「导入」会把内容搬进游戏 Workshop 目录并重新扫描。
          </p>
          <div class="flex gap-1.5">
            <input
              v-model="steamIdsInput"
              placeholder="工坊 ID，逗号分隔，如 818773962,2890901044"
              class="min-w-0 flex-1 rounded-md border border-border-base bg-bg-inset px-2 py-1.5 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
            />
            <button class="rounded bg-bg-inset px-2.5 py-1.5 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main" @click="downloadSteamItems">下载</button>
            <button class="rounded bg-accent-cool/90 px-2.5 py-1.5 text-xs font-bold text-on-accent-primary hover:bg-accent-cool" @click="importSteamItems">导入游戏</button>
          </div>
        </template>

        <!-- 模组设置文件 -->
        <template v-else-if="activeTool === 'settings'">
          <p v-if="settingsInfo && !settingsInfo.items.length" class="text-text-subtle">{{ settingsInfo.note || '没有模组设置条目。' }}</p>
          <p v-else-if="!settingsInfo" class="text-text-subtle">点击「刷新」读取 ModSettings.xml。</p>
          <div v-else>
            <p class="mb-2 break-all font-mono text-[0.6rem] text-text-subtle">{{ settingsInfo.path }}</p>
            <div v-for="row in settingsInfo.items" :key="row.index" class="mb-1 flex items-center gap-2 rounded-md border border-border-base bg-bg-muted px-2 py-1.5">
              <span class="min-w-0 flex-1 truncate text-text-main">{{ row.owner }}</span>
              <span class="text-[0.6rem] text-text-subtle">{{ row.children }} 个字段</span>
              <button
                type="button"
                class="rounded px-1 text-[0.6rem] text-accent-danger underline"
                @click="deleteSettings(row)"
              >删除</button>
            </div>
            <p class="mt-2 text-[0.6rem] text-text-subtle">删除前自动备份为 *.rimforge-backup；删除后需重启游戏生效。</p>
          </div>
        </template>

        <!-- 模组包传输 -->
        <template v-else-if="activeTool === 'transfer'">
          <div class="max-w-xl space-y-3">
            <div class="rounded-md border border-border-base bg-bg-muted p-3">
              <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">导出模组为 zip（存到 data/exports/）</p>
              <div class="flex gap-1.5">
                <select v-model="exportPid" class="min-w-0 flex-1 rounded-md border border-border-base bg-bg-inset px-2 py-1.5 text-xs text-text-main outline-none">
                  <option value="" disabled>选择模组</option>
                  <option v-for="mod in exportable" :key="mod.packageId" :value="mod.packageId">{{ mod.name }}</option>
                </select>
                <button
                  type="button"
                  :disabled="!exportPid"
                  :class="exportPid
                    ? 'rounded-md bg-bg-inset px-2.5 py-1.5 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main'
                    : 'cursor-not-allowed rounded-md bg-bg-inset px-2.5 py-1.5 text-xs font-bold text-text-disabled'"
                  @click="doExport"
                >导出</button>
              </div>
            </div>
            <div class="rounded-md border border-border-base bg-bg-muted p-3">
              <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">导入模组 zip（解压到本地 Mods 目录并重新扫描）</p>
              <div class="flex gap-1.5">
                <input
                  v-model="importPath"
                  type="text"
                  placeholder="zip 文件完整路径"
                  class="min-w-0 flex-1 rounded-md border border-border-base bg-bg-inset px-2 py-1.5 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
                />
                <button
                  type="button"
                  class="rounded-md bg-bg-inset px-2.5 py-1.5 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
                  @click="doImport"
                >导入</button>
              </div>
            </div>
          </div>
        </template>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'
import { toast } from '../lib/toast'

const modStore = useModStore()
const ui = useUiStore()

const tools = [
  { id: 'settings', label: '模组设置文件', desc: '查看 / 删除设置条目' },
  { id: 'transfer', label: '模组包传输', desc: '模组 zip 导出 / 导入' },
  { id: 'rulesdb', label: '规则库管理', desc: '社区规则库状态与更新' },
  { id: 'steamcmd', label: 'SteamCMD', desc: '工坊模组下载 / 导入' },
]

// 专属页面入口（贴图/残留/搜索/规则/清单传输的完整工作台在各页面）
const pageJumps = [
  { page: 'texture', label: '贴图优化', desc: 'DDS/ZSTD 管线与统计' },
  { page: 'residue', label: '残留清理', desc: '孤儿/重复/共存三分类扫描' },
  { page: 'filesearch', label: '文件搜索', desc: '内容搜索工作台' },
  { page: 'rules', label: '规则', desc: '三层规则编辑器与冲突面板' },
  { page: 'transfer', label: '传输', desc: '清单六格式导入导出' },
  { page: 'ai', label: 'AI 控制台', desc: 'MCP 配对与审计' },
]

const activeTool = ref('settings')
const activeLabel = computed(() => tools.find((tool) => tool.id === activeTool.value)?.label || '')
const canRefresh = computed(() => ['settings', 'rulesdb', 'steamcmd'].includes(activeTool.value))

const settingsInfo = ref(null)
const exportPid = ref('')
const importPath = ref('')
const rulesDbInfo = ref(null)
const steamcmdInfo = ref(null)
const steamIdsInput = ref('')

async function loadSteamcmd() {
  steamcmdInfo.value = await modStore.steamcmdStatus()
}
async function downloadSteamItems() {
  const ids = steamIdsInput.value.split(/[ ,，;；]/).map((s) => s.trim()).filter((s) => /^\d+$/.test(s))
  if (!ids.length) {
    toast.warning('请填入工坊 ID（数字，逗号分隔）')
    return
  }
  await modStore.steamcmdDownloadItems(ids)
}
async function importSteamItems() {
  await modStore.steamcmdImport()
}

async function loadRulesDb() {
  rulesDbInfo.value = await modStore.rulesDbStatus()
}
async function updateRulesDb() {
  const res = await modStore.rulesDbUpdate()
  if (res?.ok) await loadRulesDb()
}

const exportable = computed(() => [
  ...modStore.activeMods,
  ...modStore.inactiveMods,
].filter((mod) => mod.packageId))

async function openTool(id) {
  activeTool.value = id
  try {
    if (id === 'settings') {
      const res = await modStore.modSettingsInfo()
      if (res && res.ok === false) {
        settingsInfo.value = null
        toast.error(res.error?.message || '读取失败')
      } else {
        settingsInfo.value = res
      }
    } else if (id === 'rulesdb') await loadRulesDb()
    else if (id === 'steamcmd') await loadSteamcmd()
  } catch (error) {
    toast.error(`加载失败：${error?.message || error}`)
  }
}

async function deleteSettings(row) {
  if (!window.confirm(`删除「${row.owner}」的设置条目？（已自动备份）`)) return
  const res = await modStore.modSettingsDelete(row.owner)
  if (res?.ok) {
    toast.success(`已删除 ${res.removed} 条，备份在 ${res.backup}`)
    settingsInfo.value = await modStore.modSettingsInfo()
  }
}

async function doExport() {
  const res = await modStore.exportModZip(exportPid.value)
  if (res?.ok) toast.success(`已导出：${res.path}（${formatBytes(res.bytes)}）`)
  else if (res?.error) toast.error(res.error.message)
}

async function doImport() {
  if (!importPath.value.trim()) {
    toast.warning('请填写 zip 路径')
    return
  }
  await modStore.importModZip(importPath.value)
}

function formatBytes(value) {
  const bytes = Number(value) || 0
  if (bytes >= 1024 * 1024 * 1024) return `${(bytes / 1024 / 1024 / 1024).toFixed(2)} GB`
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${bytes} B`
}
</script>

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
        <!-- 贴图优化 -->
        <template v-if="activeTool === 'texture'">
          <p v-if="!textures.length" class="text-text-subtle">没有检测到贴图文件（或未扫描模组）。</p>
          <table v-else class="w-full">
            <thead>
              <tr class="text-left text-[0.65rem] text-text-subtle">
                <th class="py-1">模组</th>
                <th>贴图数</th>
                <th>总大小</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in textures" :key="row.packageId" class="border-t border-border-base/50">
                <td class="py-1.5 text-text-main">{{ row.name }}</td>
                <td>{{ row.files }}</td>
                <td>{{ formatBytes(row.bytes) }}</td>
                <td class="text-right">
                  <button
                    type="button"
                    class="rounded-md bg-bg-inset px-2 py-1 text-[0.6rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
                    title="Pillow 无损压缩 PNG（重写原文件）"
                    @click="optimize(row)"
                  >优化</button>
                </td>
              </tr>
            </tbody>
          </table>
          <p class="mt-2 text-[0.6rem] leading-4 text-text-subtle">优化为无损 PNG 重压缩；.dds / .jpg 不处理。大模组可能耗时。</p>
        </template>

        <!-- 规则库管理 -->
        <template v-else-if="activeTool === 'rulesdb'">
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

        <!-- 卸载残留清理 -->
        <template v-else-if="activeTool === 'residue'">
          <p v-if="!residues.length" class="text-text-subtle">没有发现残留目录（扫描时无法解析 About/About.xml 的目录会出现在这里）。</p>
          <template v-else>
            <p class="mb-2 text-[0.65rem] leading-4 text-text-subtle">以下目录缺少有效的 About/About.xml，可能是卸载残留。删除前请确认里面没有你要保留的东西。</p>
            <div v-for="row in residues" :key="row.path" class="mb-1 flex items-center gap-2 rounded-md border border-border-base bg-bg-muted px-2 py-1.5">
              <span class="min-w-0 flex-1 break-all font-mono text-[0.6rem] text-text-dim" :title="row.path">{{ row.path }}</span>
              <span class="text-[0.6rem] text-text-subtle">{{ formatBytes(row.bytes) }}</span>
              <button
                type="button"
                class="rounded px-1 text-[0.6rem] text-accent-danger underline"
                @click="deleteResidue(row)"
              >删除</button>
            </div>
          </template>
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

        <!-- 文件内容搜索 -->
        <template v-else-if="activeTool === 'filesearch'">
          <div class="mb-3 flex gap-1.5">
            <input
              v-model="searchQuery"
              type="text"
              placeholder="搜索文件内容，如 DefName 或报错关键词"
              class="min-w-0 flex-1 rounded-md border border-border-base bg-bg-inset px-2 py-1.5 text-xs text-text-main outline-none focus:border-accent-primary/60"
              @keydown.enter="doSearch"
            />
            <select v-model="searchPattern" class="rounded-md border border-border-base bg-bg-inset px-2 py-1.5 text-xs text-text-main outline-none">
              <option value="*.xml">.xml</option>
              <option value="*.cs">.cs</option>
              <option value="*.txt">.txt</option>
            </select>
            <button type="button" class="rounded-md bg-accent-primary/90 px-2.5 py-1.5 text-xs font-bold text-on-accent-primary hover:bg-accent-primary" @click="doSearch">搜索</button>
          </div>
          <p v-if="!searchResults.length" class="text-text-subtle">{{ searchNote || '输入关键词后搜索（8 秒超时保护，单文件上限 512KB）。' }}</p>
          <div v-for="(row, index) in searchResults" :key="index" class="mb-1 rounded-md border border-border-base bg-bg-muted p-2">
            <p class="break-all font-mono text-[0.6rem] text-text-subtle">{{ row.path }}:{{ row.line }}</p>
            <p class="mt-0.5 break-all text-[0.65rem] text-text-main">{{ row.text }}</p>
          </div>
        </template>

        <!-- 规则管理 -->
        <template v-else>
          <div class="space-y-3">
            <div class="rounded-md border border-border-base bg-bg-muted p-3">
              <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">规则来源（按优先级合并）</p>
              <ul class="space-y-1 text-[0.65rem] leading-4 text-text-dim">
                <li><span class="font-bold">About.xml</span> — 模组自带 loadAfter/loadBefore/incompatibleWith</li>
                <li><span class="font-bold">社区规则</span> — communityRules.json（RimSort 社区维护）</li>
                <li><span class="font-bold">用户规则</span> — user_rules.json（本机自定义，优先级最高）</li>
              </ul>
              <p class="mt-2 text-[0.6rem] text-text-subtle">合并语义与 RimSort 一致：同 target 去重，用户规则覆盖社区规则。</p>
            </div>
            <div class="rounded-md border border-border-base bg-bg-muted p-3">
              <div class="flex items-center justify-between">
                <p class="text-[0.65rem] font-bold text-text-subtle">用户规则（{{ userRules.length }} 条）</p>
                <button type="button" class="rounded-md bg-bg-inset px-2 py-1 text-[0.6rem] font-bold text-text-dim hover:bg-bg-hover" @click="loadUserRules">刷新</button>
              </div>
              <p v-if="!userRules.length" class="mt-2 text-[0.65rem] text-text-subtle">暂无用户规则。在排序页右键「查看规则」或在此添加。</p>
              <div v-for="rule in userRules" :key="`${rule.owner}-${rule.type}-${rule.target}`" class="mt-1 flex items-center gap-2 rounded-md border border-border-base bg-bg-inset px-2 py-1.5">
                <span class="font-mono text-[0.65rem] text-text-main">{{ rule.owner }}</span>
                <span class="rounded bg-bg-active px-1 text-[0.6rem] text-text-dim">{{ rule.type }}</span>
                <span class="font-mono text-[0.6rem] text-text-dim">{{ rule.target }}</span>
                <button type="button" class="ml-auto text-[0.6rem] text-accent-danger underline" @click="removeRule(rule)">删除</button>
              </div>
            </div>
            <div class="rounded-md border border-border-base bg-bg-muted p-3">
              <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">添加用户规则</p>
              <div class="flex gap-1.5">
                <input v-model="ruleForm.owner" type="text" placeholder="owner packageId" class="min-w-0 flex-1 rounded-md border border-border-base bg-bg-inset px-2 py-1.5 font-mono text-[0.65rem] text-text-main outline-none" />
                <select v-model="ruleForm.type" class="rounded-md border border-border-base bg-bg-inset px-2 py-1.5 text-xs text-text-main outline-none">
                  <option value="loadAfter">loadAfter</option>
                  <option value="loadBefore">loadBefore</option>
                  <option value="incompatibleWith">incompatibleWith</option>
                </select>
                <input v-model="ruleForm.target" type="text" placeholder="target packageId" class="min-w-0 flex-1 rounded-md border border-border-base bg-bg-inset px-2 py-1.5 font-mono text-[0.65rem] text-text-main outline-none" />
                <button type="button" class="rounded-md bg-accent-primary/90 px-2.5 py-1.5 text-xs font-bold text-on-accent-primary hover:bg-accent-primary" @click="addRule">添加</button>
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
import { toast } from '../lib/toast'

const modStore = useModStore()

const tools = [
  { id: 'texture', label: '贴图优化', desc: '体积指标 + 无损压缩' },
  { id: 'settings', label: '模组设置文件', desc: '查看 / 删除设置条目' },
  { id: 'residue', label: '卸载残留清理', desc: '检出坏目录并删除' },
  { id: 'transfer', label: '模组包传输', desc: 'zip 导出 / 导入' },
  { id: 'filesearch', label: '文件内容搜索', desc: '跨模组检索 Def 与报错' },
  { id: 'rules', label: '规则管理', desc: '社区规则 / 用户规则' },
  { id: 'rulesdb', label: '规则库管理', desc: '社区规则库状态与更新' },
]

const activeTool = ref('texture')
const activeLabel = computed(() => tools.find((tool) => tool.id === activeTool.value)?.label || '')
const canRefresh = computed(() => ['texture', 'settings', 'residue', 'rulesdb'].includes(activeTool.value))

const textures = ref([])
const settingsInfo = ref(null)
const residues = ref([])
const exportPid = ref('')
const importPath = ref('')
const searchQuery = ref('')
const searchPattern = ref('*.xml')
const searchResults = ref([])
const searchNote = ref('')

const userRules = ref([])
const ruleForm = ref({ owner: '', type: 'loadAfter', target: '' })
const rulesDbInfo = ref(null)

async function loadRulesDb() {
  rulesDbInfo.value = await modStore.rulesDbStatus()
}
async function updateRulesDb() {
  const res = await modStore.rulesDbUpdate()
  if (res?.ok) await loadRulesDb()
}

async function loadUserRules() {
  const res = await modStore.loadUserRules()
  userRules.value = res?.items || modStore.userRules || []
}
async function addRule() {
  if (!ruleForm.value.owner.trim() || !ruleForm.value.target.trim()) {
    toast.warning('owner 和 target 不能为空')
    return
  }
  const res = await modStore.addUserRule(ruleForm.value.owner.trim(), ruleForm.value.type, ruleForm.value.target.trim())
  if (res?.ok) {
    ruleForm.value.target = ''
    await loadUserRules()
  }
}
async function removeRule(rule) {
  await modStore.removeUserRule(rule.owner, rule.type, rule.target)
  await loadUserRules()
}

const exportable = computed(() => [
  ...modStore.activeMods,
  ...modStore.inactiveMods,
].filter((mod) => mod.packageId))

async function openTool(id) {
  activeTool.value = id
  try {
    if (id === 'texture') textures.value = (await modStore.textureMetrics())?.items || []
    else if (id === 'settings') {
      const res = await modStore.modSettingsInfo()
      if (res && res.ok === false) {
        settingsInfo.value = null
        toast.error(res.error?.message || '读取失败')
      } else {
        settingsInfo.value = res
      }
    } else if (id === 'residue') residues.value = (await modStore.residueList())?.items || []
    else if (id === 'rules') await loadUserRules()
    else if (id === 'rulesdb') await loadRulesDb()
  } catch (error) {
    toast.error(`加载失败：${error?.message || error}`)
  }
}

async function optimize(row) {
  const res = await modStore.optimizeTextures(row.packageId)
  if (res?.ok) {
    toast.success(`${row.name}：${res.files} 张贴图，节省 ${formatBytes(res.saved)}`)
    await openTool('texture')
  } else if (res?.error) {
    toast.error(res.error.message)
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

async function deleteResidue(row) {
  if (!window.confirm(`彻底删除目录？\n${row.path}\n（${formatBytes(row.bytes)}，不可恢复）`)) return
  await modStore.residueDelete([row.path])
  residues.value = (await modStore.residueList())?.items || []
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

async function doSearch() {
  if (!searchQuery.value.trim()) {
    toast.warning('请输入搜索关键词')
    return
  }
  const res = await modStore.searchFiles(searchQuery.value, searchPattern.value)
  searchResults.value = res?.items || []
  searchNote.value = res?.timed_out ? '已达到时间/数量上限，结果可能不完整。' : `共检查 ${res?.examined || 0} 个文件。`
}

function formatBytes(value) {
  const bytes = Number(value) || 0
  if (bytes >= 1024 * 1024 * 1024) return `${(bytes / 1024 / 1024 / 1024).toFixed(2)} GB`
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${bytes} B`
}
</script>

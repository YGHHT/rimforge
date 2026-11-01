<template>
  <div class="flex h-full w-full flex-col rounded-md border border-border-base bg-bg-surface">
    <div class="flex gap-1 border-b border-border-base p-1">
      <TabButton v-for="tab in tabs" :key="tab.id" :active="active === tab.id" @click="active = tab.id">
        {{ tab.label }}
      </TabButton>
      <div v-if="active === 'log'" class="ml-2 flex items-center gap-0.5 self-center">
        <button
          v-for="source in logSources"
          :key="source.value"
          type="button"
          class="rounded px-1.5 py-0.5 text-[0.6rem] font-bold"
          :class="logSource === source.value ? 'bg-accent-primary/15 text-accent-primary' : 'text-text-subtle hover:bg-bg-hover'"
          @click="setLogSource(source.value)"
        >{{ source.label }}</button>
      </div>
      <span v-if="active === 'log' && logSource === 'game' && activeFile" class="ml-auto self-center pr-2 text-[0.65rem] text-text-subtle">{{ activeFile }}</span>
    </div>

    <!-- 日志：游戏 -->
    <div v-if="active === 'log' && logSource === 'game'" class="flex min-h-0 flex-1">
      <div class="flex w-48 shrink-0 flex-col border-r border-border-base">
        <div class="border-b border-border-base px-3 py-2 text-[0.65rem] font-bold text-text-subtle">日志文件</div>
        <div class="flex-1 overflow-y-auto p-1">
          <button
            v-for="file in modStore.logFiles"
            :key="file.name"
            type="button"
            class="mb-0.5 block w-full rounded-md px-2 py-1.5 text-left text-xs"
            :class="activeFile === file.name ? 'bg-accent-primary/15 text-accent-primary' : 'text-text-dim hover:bg-bg-hover'"
            @click="openFile(file.name)"
          >
            {{ file.name }}
            <span class="float-right text-[0.6rem] text-text-subtle">{{ formatSize(file.size_chars) }}</span>
          </button>
          <p v-if="!modStore.logFiles.length" class="p-2 text-[0.65rem] text-text-subtle">{{ modStore.settings?.debug ? '暂无日志：可将 .log/.txt 放入 data/debug/ 导入' : '暂无日志' }}</p>
        </div>
      </div>
      <div class="flex min-w-0 flex-1 flex-col">
        <div class="flex items-center gap-1 border-b border-border-base px-2 py-1.5">
          <button
            v-for="level in levels"
            :key="level.value"
            type="button"
            class="rounded px-1.5 py-0.5 text-[0.6rem] font-bold"
            :class="chosenLevels.includes(level.value) ? level.chip : 'text-text-subtle hover:bg-bg-hover'"
            @click="toggleLevel(level.value)"
          >{{ level.label }}</button>
          <input
            v-model="logQuery"
            type="text"
            placeholder="在错误块中搜索"
            class="ml-auto w-40 rounded-md border border-border-base bg-bg-inset px-2 py-0.5 text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
          />
          <span class="text-[0.6rem] text-text-subtle">{{ filteredBlocks.length }} 块</span>
          <button
            type="button"
            class="rounded px-1.5 py-0.5 text-[0.6rem] font-bold"
            :class="tailing ? 'bg-accent-success/15 text-accent-success' : 'text-text-subtle hover:bg-bg-hover'"
            :title="tailing ? '实时监控中，点击停止' : '实时监控该日志（RimSort watchdog 语义）'"
            @click="toggleTail"
          >{{ tailing ? '● 实时' : '实时' }}</button>
          <button
            type="button"
            class="flex items-center gap-1 rounded px-1.5 py-0.5 text-[0.6rem] text-text-subtle hover:bg-bg-hover"
            title="把归因后的日志摘要上传 rentry.org 并复制链接"
            @click="uploadRentry"
          ><AppIcon name="upload" :size="11" />上传</button>
        </div>
        <div class="flex-1 overflow-y-auto p-2">
          <p v-if="!modStore.logBlocks.length" class="p-4 text-center text-xs text-text-subtle">选择日志文件查看错误块。</p>
          <p v-else-if="!filteredBlocks.length" class="p-4 text-center text-xs text-text-subtle">没有匹配的错误块</p>
          <div v-for="block in filteredBlocks" :key="block.id" class="mb-1.5 rounded-md border border-border-base bg-bg-muted p-2">
            <div class="flex items-center gap-1.5">
              <span class="rounded px-1 text-[0.6rem] font-bold" :class="levelClass(block.level)">{{ block.level }}</span>
              <span v-if="block.count > 1" class="rounded bg-bg-active px-1 text-[0.6rem] text-text-dim">×{{ block.count }}</span>
              <span v-if="block.known_pattern" class="rounded bg-accent-cool/15 px-1 text-[0.6rem] text-accent-cool">{{ block.known_pattern }}</span>
              <span class="ml-auto font-mono text-[0.6rem] text-text-subtle">行 {{ block.target_line }}</span>
              <button
                type="button"
                class="flex items-center rounded px-1 text-[0.6rem] text-text-subtle hover:bg-bg-hover hover:text-text-main"
                title="复制错误块"
                @click="copyBlock(block)"
              ><AppIcon name="copy" :size="11" /></button>
            </div>
            <p class="mt-1 break-all text-[0.68rem] leading-4 text-text-main">{{ block.message }}</p>
            <pre v-if="block.details" class="mt-1 max-h-24 overflow-y-auto whitespace-pre-wrap break-all font-mono text-[0.6rem] leading-4 text-text-subtle">{{ block.details }}</pre>
            <div v-if="block.related_mods.length" class="mt-1 flex flex-wrap gap-1">
              <button
                v-for="mod in block.related_mods"
                :key="mod"
                type="button"
                class="rounded bg-bg-active px-1 font-mono text-[0.6rem] text-text-dim hover:text-accent-primary"
                title="点击在排序页中定位"
                @click="locate(mod)"
              >[{{ mod }}]</button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 错误归因 -->
    <div v-else-if="active === 'attribution'" class="flex-1 overflow-y-auto p-3 text-xs">
      <p v-if="!summary.total_blocks" class="text-text-subtle">暂无统计数据，先在「日志」中选择文件。</p>
      <template v-else>
        <div class="grid grid-cols-4 gap-2">
          <div class="rounded-md border border-border-base bg-bg-muted p-2.5 text-center">
            <p class="text-sm font-bold text-text-main">{{ summary.total_blocks }}</p>
            <p class="text-[0.6rem] text-text-subtle">错误块</p>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-2.5 text-center">
            <p class="text-sm font-bold text-text-main">{{ summary.total_repeat_count }}</p>
            <p class="text-[0.6rem] text-text-subtle">含重复总计</p>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-2.5 text-center">
            <p class="text-sm font-bold text-accent-danger">{{ summary.by_level?.ERROR || 0 }}</p>
            <p class="text-[0.6rem] text-text-subtle">ERROR</p>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-2.5 text-center">
            <p class="text-sm font-bold text-accent-warn">{{ (summary.by_level?.WARNING || 0) + (summary.by_level?.EXCEPTION || 0) }}</p>
            <p class="text-[0.6rem] text-text-subtle">WARNING + EXCEPTION</p>
          </div>
        </div>
        <div class="mt-3 grid grid-cols-2 gap-2">
          <div class="rounded-md border border-border-base bg-bg-muted p-2.5">
            <p class="mb-1.5 text-[0.65rem] font-bold text-text-subtle">归因模式</p>
            <p v-if="!patternEntries.length" class="text-[0.65rem] text-text-subtle">无</p>
            <div v-for="[pattern, count] in patternEntries" :key="pattern" class="mb-1 flex items-center gap-2 text-[0.65rem]">
              <span class="min-w-0 flex-1 truncate font-mono text-text-dim">{{ pattern }}</span>
              <span class="text-text-subtle">×{{ count }}</span>
            </div>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-2.5">
            <p class="mb-1.5 text-[0.65rem] font-bold text-text-subtle">可疑模组</p>
            <p v-if="!suspectEntries.length" class="text-[0.65rem] text-text-subtle">日志中未发现 [package.id] 标记</p>
            <div v-for="[mod, count] in suspectEntries" :key="mod" class="mb-1 flex items-center gap-2 text-[0.65rem]">
              <span class="min-w-0 flex-1 truncate font-mono text-text-dim">{{ mod }}</span>
              <span class="text-text-subtle">×{{ count }}</span>
            </div>
          </div>
        </div>
      </template>
    </div>

    <!-- 故障排除 -->
    <div v-else-if="active === 'troubleshoot'" class="flex-1 overflow-y-auto p-2">
      <p v-if="!modStore.issues.length" class="p-4 text-center text-xs text-text-subtle">未发现问题。</p>
        <div v-for="issue in modStore.issues" :key="issue.id" class="mb-1.5 rounded-md border border-border-base bg-bg-muted p-2.5">
          <div class="flex items-center gap-1.5">
            <span class="rounded px-1 text-[0.6rem] font-bold" :class="severityClass(issue.severity)">{{ severityLabel(issue.severity) }}</span>
            <span class="rounded bg-bg-active px-1 font-mono text-[0.6rem] text-text-dim">{{ issue.type }}</span>
            <button
              v-for="mod in issue.mods"
              :key="mod"
              type="button"
              class="rounded bg-bg-active px-1 font-mono text-[0.6rem] text-text-dim hover:text-accent-primary"
              title="点击在排序页中定位"
              @click="locate(mod)"
            >{{ mod }}</button>
          </div>
        <p class="mt-1 text-[0.68rem] leading-4 text-text-main">{{ issue.message }}</p>
        <!-- 引导修复(§5 映射表):仅 missing_dependency(已装未启用)可修;其余灰字去向指引 -->
        <div v-if="issue.type === 'missing_dependency'" class="mt-1 flex items-center gap-1.5">
          <button
            v-for="mod in fixableMods(issue)"
            :key="mod"
            type="button"
            class="rounded bg-accent-success px-2 py-0.5 text-[0.6rem] font-bold text-on-accent-success hover:bg-accent-success/90"
            title="启用该模组及其已装依赖(产草稿,就地确认)"
            @click="startFix(mod, issue)"
          ><span class="flex items-center gap-1"><AppIcon name="wrench" :size="11" />修复:启用 {{ mod }}</span></button>
          <button
            v-for="mod in unfixableMissing(issue)"
            :key="`m-${mod}`"
            type="button"
            class="cursor-not-allowed rounded bg-bg-muted px-2 py-0.5 text-[0.6rem] text-text-disabled"
            title="依赖未安装,无法引导修复"
          >未安装 {{ mod }}——去补全页</button>
        </div>
        <p v-else-if="fixHint(issue)" class="mt-1 text-[0.6rem] text-text-disabled">{{ fixHint(issue) }}</p>
        <!-- 内联确认卡(kind=fix,不进排序页横幅) -->
        <div v-if="fixPlan && fixPlan.issueId === issue.id" class="mt-1.5 rounded border border-accent-primary/50 bg-accent-primary/10 p-2 text-[0.65rem]">
          <p class="font-bold">{{ fixPlan.plan.note }}</p>
          <p class="text-text-subtle">将启用 {{ fixPlan.to_enable.join('、') }};应用后自动重跑诊断。<span v-if="fixPlan.plan.changes.length" class="font-mono">{{ fixPlan.plan.changes.length }} 处变更</span></p>
          <div class="mt-1 flex gap-1">
            <button type="button" class="flex items-center gap-1 rounded bg-accent-success px-2 py-0.5 font-bold text-on-accent-success hover:bg-accent-success/90" @click="applyFix"><AppIcon name="check" :size="11" />应用</button>
            <button type="button" class="rounded bg-bg-muted px-2 py-0.5" @click="fixPlan = null">取消</button>
          </div>
        </div>
        <p v-if="issue.evidence" class="mt-0.5 break-all font-mono text-[0.6rem] text-text-subtle">{{ issue.evidence }}</p>
        <ul v-if="issue.suggested_actions?.length" class="mt-1 list-inside list-disc text-[0.65rem] text-text-dim">
          <li v-for="(action, i) in issue.suggested_actions" :key="i">{{ action }}</li>
        </ul>
      </div>
    </div>

    <!-- 日志：应用 -->
    <div v-else-if="active === 'log' && logSource === 'app'" class="flex-1 overflow-y-auto p-2">
      <div class="mb-2 flex items-center gap-2">
        <span class="text-[0.65rem] text-text-subtle">{{ modStore.appLog.path }}</span>
        <button class="ml-auto flex items-center gap-1 rounded bg-bg-muted px-2 py-0.5 text-[0.65rem] hover:bg-bg-hover" @click="loadAppLog"><AppIcon name="refresh" :size="11" />刷新</button>
      </div>
      <pre class="whitespace-pre-wrap rounded-md bg-bg-deep p-2 font-mono text-[0.6rem] leading-4 text-text-dim">{{ appLogText || '暂无应用日志' }}</pre>
    </div>

    <!-- 依赖图 -->
    <div v-else class="flex-1 overflow-y-auto p-3">
      <p class="mb-2 text-[0.65rem] text-text-subtle">箭头方向：模组 → 其依赖的模组。红色表示依赖未启用。</p>
      <div class="grid grid-cols-[repeat(auto-fill,minmax(240px,1fr))] gap-1.5">
        <div v-for="edge in edges" :key="edge.key" class="flex items-center gap-1.5 rounded-md border border-border-base bg-bg-muted px-2 py-1.5 text-[0.65rem]">
          <span class="min-w-0 flex-1 truncate text-text-main">{{ edge.from }}</span>
          <span :class="edge.missing ? 'text-accent-danger' : 'text-text-subtle'">─▶</span>
          <span class="min-w-0 flex-1 truncate" :class="edge.missing ? 'text-accent-danger' : 'text-text-dim'">{{ edge.to }}</span>
          <span v-if="edge.missing" class="rounded bg-accent-danger/15 px-1 text-[0.6rem] text-accent-danger">缺失</span>
        </div>
      </div>
      <p v-if="!edges.length" class="p-4 text-center text-xs text-text-subtle">当前列表没有依赖关系。</p>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'
import { toast } from '../lib/toast'
import TabButton from '../components/TabButton.vue'
import AppIcon from '../components/AppIcon.vue'

const modStore = useModStore()
const ui = useUiStore()
onMounted(async () => {
  await modStore.loadLogs()
  modStore.loadIssues()
  if (modStore.logFiles.length) openFile(modStore.logFiles[0].name)
})

const tabs = [
  { id: 'log', label: '日志' },
  { id: 'attribution', label: '错误归因' },
  { id: 'troubleshoot', label: '故障排除' },
  { id: 'graph', label: '依赖图' },
]
const active = computed({
  get: () => ui.diagnosticsTab,
  set: (value) => { ui.diagnosticsTab = value },
})
const activeFile = ref('')
const logSource = ref('game')
const logSources = [
  { value: 'game', label: '游戏' },
  { value: 'app', label: '应用' },
]

function setLogSource(value) {
  logSource.value = value
  if (value === 'app') loadAppLog()
}
const chosenLevels = ref([])
const logQuery = ref('')

const filteredBlocks = computed(() => {
  const normalized = logQuery.value.trim().toLowerCase()
  if (!normalized) return modStore.logBlocks
  return modStore.logBlocks.filter(
    (block) =>
      block.message.toLowerCase().includes(normalized) ||
      (block.details || '').toLowerCase().includes(normalized)
  )
})

async function copyBlock(block) {
  const text = [block.message, block.details].filter(Boolean).join('\n')
  try {
    await navigator.clipboard.writeText(text)
    toast.success('错误块已复制')
  } catch {
    toast.error('剪贴板不可用')
  }
}

// ---- 引导修复(§5):仅 missing_dependency 已装未启用可修;就地内联确认,不进排序页横幅 ----
const fixPlan = ref(null)
const allModsMap = computed(() => {
  const map = new Map()
  for (const mod of [...modStore.activeMods, ...modStore.inactiveMods]) {
    map.set(mod.packageId, mod)
  }
  return map
})

function fixableMods(issue) {
  return (issue.mods || []).filter((pid) => allModsMap.value.has(pid) && !modStore.activeIds.includes(pid))
}

function unfixableMissing(issue) {
  return (issue.mods || []).filter((pid) => !allModsMap.value.has(pid))
}

function fixHint(issue) {
  if (issue.type === 'incompatible') return '无引导修复:互斥需要你决定禁用哪一个(排序页手动处理)'
  if (issue.type === 'duplicate_package_id') return '无引导修复:去模组页「残留扫描」清理重复包'
  if (issue.type === 'rule_violation') return '无引导修复:去规则页查看相关规则'
  return ''
}

async function startFix(packageId, issue) {
  const res = await modStore.createFixPlan(packageId)
  if (res?.ok) {
    fixPlan.value = { issueId: issue.id, plan: res.plan, to_enable: res.to_enable }
  } else if (res?.error) {
    toast.error(res.error.message)
  }
}

async function applyFix() {
  const entry = fixPlan.value
  if (!entry) return
  const res = await modStore.confirmPlan(entry.plan.plan_id, modStore.currentOrderForConfirm())
  if (res?.stale) {
    // fix plan 同走 stale 保护:就地二次确认
    const retry = await modStore.confirmPlan(entry.plan.plan_id, modStore.currentOrderForConfirm(), true)
    if (!retry?.applied) {
      toast.error(retry?.error?.message || '应用失败')
      return
    }
  } else if (!res?.applied) {
    toast.error(res?.error?.message || '应用失败')
    return
  }
  fixPlan.value = null
  toast.success('修复已应用,重新诊断中…')
  await modStore.loadIssues() // 修完自动重跑诊断(MO2 startGuidedFix 语义)
}

function locate(packageId) {
  if (!modStore.activeIds.includes(packageId)) {
    toast.warning(`${packageId} 不在当前启用列表中`)
    return
  }
  ui.locateMod(packageId)
}

const levels = [
  { value: 'ERROR', label: 'ERROR', chip: 'bg-accent-danger/15 text-accent-danger' },
  { value: 'WARNING', label: 'WARNING', chip: 'bg-accent-warn/15 text-accent-warn' },
  { value: 'EXCEPTION', label: 'EXCEPTION', chip: 'bg-accent-cool/15 text-accent-cool' },
]

watch(active, (tab) => {
  if (tab === 'attribution' && activeFile.value) modStore.loadErrorSummary(activeFile.value)
  if (tab === 'log' && logSource.value === 'app') loadAppLog()
})

const appLogText = computed(() => (modStore.appLog?.lines || []).join('\n'))

async function loadAppLog() {
  await modStore.getAppLog(300)
}

const tailing = ref(false)
async function toggleTail() {
  if (!activeFile.value) return
  if (tailing.value) {
    await modStore.logTailStop(activeFile.value)
    tailing.value = false
  } else {
    const res = await modStore.logTailStart(activeFile.value)
    if (res?.ok) {
      tailing.value = true
      toast.success('实时监控已开启（每秒轮询增量）')
    }
  }
}

async function uploadRentry() {
  if (!activeFile.value) return
  await modStore.shareLogToRentry(activeFile.value)
}

async function openFile(name) {
  activeFile.value = name
  tailing.value = false
  await modStore.readLogBlocks(name, chosenLevels.value)
}

async function toggleLevel(value) {
  const index = chosenLevels.value.indexOf(value)
  if (index >= 0) chosenLevels.value.splice(index, 1)
  else chosenLevels.value.push(value)
  if (activeFile.value) await modStore.readLogBlocks(activeFile.value, chosenLevels.value)
}

const summary = computed(() => modStore.errorSummary || {})
const patternEntries = computed(() => Object.entries(summary.value.by_pattern || {}))
const suspectEntries = computed(() => Object.entries(summary.value.suspect_mods || {}))

const edges = computed(() => {
  const list = []
  for (const mod of modStore.activeMods) {
    for (const dep of mod.dependencies || []) {
      list.push({
        key: `${mod.packageId}->${dep}`,
        from: modStore.modNameMap[mod.packageId] || mod.packageId,
        to: modStore.modNameMap[dep] || dep,
        missing: !modStore.activeIds.includes(dep),
      })
    }
  }
  return list
})

function levelClass(level) {
  return {
    ERROR: 'bg-accent-danger/15 text-accent-danger',
    WARNING: 'bg-accent-warn/15 text-accent-warn',
    EXCEPTION: 'bg-accent-cool/15 text-accent-cool',
  }[level] || 'bg-bg-active text-text-dim'
}

function severityLabel(severity) {
  return { error: '错误', warning: '警告', info: '提示' }[severity] || severity
}

function formatSize(chars) {
  const size = Number(chars) || 0
  if (size >= 1024 * 1024) return `${(size / 1024 / 1024).toFixed(1)} MB`
  if (size >= 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${size} 字`
}
function severityClass(severity) {
  return {
    error: 'bg-accent-danger/15 text-accent-danger',
    warning: 'bg-accent-warn/15 text-accent-warn',
    info: 'bg-bg-active text-text-dim',
  }[severity] || 'bg-bg-active text-text-dim'
}
</script>

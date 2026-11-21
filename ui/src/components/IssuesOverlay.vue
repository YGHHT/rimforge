<template>
  <div v-if="open" class="fixed inset-0 z-40 flex items-center justify-center bg-black/50" @click.self="close">
    <div class="flex max-h-[70vh] w-[560px] flex-col rounded-md border border-border-strong bg-bg-elevated shadow-2xl">
      <div class="flex items-center border-b border-border-base px-4 py-2.5">
        <span class="text-sm font-bold text-text-main">冲突与问题</span>
        <span class="ml-auto text-[0.65rem] text-text-subtle">Esc 关闭</span>
      </div>
      <div class="flex-1 overflow-y-auto p-3 text-xs">
        <p v-if="!modStore.issues.length" class="p-4 text-center text-text-subtle">没有发现问题。</p>
        <div v-for="issue in modStore.issues" :key="issue.id" class="mb-1.5 rounded-md border border-border-base bg-bg-muted p-2.5">
          <div class="flex items-center gap-1.5">
            <span class="flex items-center gap-0.5 rounded px-1 text-[0.6rem] font-bold" :class="severityClass(issue.severity)">
              <AppIcon :name="issue.severity === 'error' ? 'x-circle' : issue.severity === 'warning' ? 'alert' : 'alert-circle'" :size="11" />{{ severityLabel(issue.severity) }}
            </span>
            <span class="rounded bg-bg-active px-1 font-mono text-[0.6rem] text-text-dim">{{ issue.type }}</span>
            <button
              type="button"
              class="ml-auto flex items-center gap-0.5 rounded px-1 text-[0.6rem] text-text-subtle hover:text-accent-primary"
              title="复制这条问题"
              @click="copyIssue(issue)"
            ><AppIcon name="copy" :size="11" />复制</button>
          </div>
          <p class="mt-1 leading-4 text-text-main">{{ issue.message }}</p>
          <p v-if="issue.evidence" class="mt-0.5 break-all font-mono text-[0.6rem] text-text-subtle">{{ issue.evidence }}</p>
          <div class="mt-1.5 flex flex-wrap items-center gap-1">
            <button
              v-for="mod in issue.mods"
              :key="mod"
              type="button"
              class="rounded bg-bg-active px-1.5 py-0.5 font-mono text-[0.6rem] text-text-dim hover:text-accent-primary"
              title="在列表中定位"
              @click="locate(mod)"
            >{{ modStore.modNameMap[mod] || mod }}</button>
            <button
              v-if="issue.type === 'cycle'"
              type="button"
              class="ml-auto rounded-md bg-bg-inset px-2 py-1 text-[0.6rem] font-bold text-accent-primary"
              title="让自动排序打破循环"
              @click="autoSort"
            >自动排序修复</button>
          </div>
          <ul v-if="issue.suggested_actions?.length" class="mt-1 list-inside list-disc text-[0.65rem] text-text-dim">
            <li v-for="(action, i) in issue.suggested_actions" :key="i">{{ action }}</li>
          </ul>
        </div>
      </div>
      <div class="flex items-center border-t border-border-base px-4 py-2">
        <button type="button" class="rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main" @click="recheck">重新检查</button>
        <button
          type="button"
          class="ml-1.5 flex items-center gap-1 rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
          title="把全部问题复制为文本,方便发帖求助或报 bug"
          @click="copyAll"
        ><AppIcon name="copy" :size="12" />复制全部</button>
        <button type="button" class="ml-auto rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main" @click="close">关闭</button>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({ open: { type: Boolean, default: false } })
const emit = defineEmits(['update:open'])
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'
import { toast } from '../lib/toast'
import AppIcon from './AppIcon.vue'

const modStore = useModStore()
const ui = useUiStore()

function close() {
  emit('update:open', false)
}

function locate(packageId) {
  const key = String(packageId).toLowerCase()
  const activeId = modStore.activeIds.find((id) => String(id).toLowerCase() === key)
  if (!activeId) {
    toast.warning(`${modStore.modNameMap[packageId] || packageId} 不在当前启用列表中`)
    return
  }
  close()
  ui.locateMod(activeId)
}

async function autoSort() {
  close()
  await modStore.autoSort()
  await modStore.loadIssues()
}

async function recheck() {
  await modStore.loadIssues()
  toast.success('已重新检查')
}

function severityLabel(severity) {
  return { error: '错误', warning: '警告', info: '提示' }[severity] || severity
}

function severityClass(severity) {
  return {
    error: 'bg-accent-danger/15 text-accent-danger',
    warning: 'bg-accent-warn/15 text-accent-warn',
    info: 'bg-bg-active text-text-dim',
  }[severity] || 'bg-bg-active text-text-dim'
}

// 复制为纯文本求助/报 bug:名称带 packageId,方便别人定位到具体模组
function issueText(issue) {
  const lines = [`[${severityLabel(issue.severity)}] ${issue.type}`, issue.message]
  if (issue.evidence) lines.push(issue.evidence)
  const mods = (issue.mods || []).map((m) => `${modStore.modNameMap[m] || m} (${m})`)
  if (mods.length) lines.push(`模组: ${mods.join('、')}`)
  if (issue.suggested_actions?.length) lines.push(`建议: ${issue.suggested_actions.join('; ')}`)
  return lines.join('\n')
}

async function copyIssue(issue) {
  try {
    await navigator.clipboard.writeText(issueText(issue))
    toast.success('已复制该问题')
  } catch {
    toast.error('剪贴板不可用')
  }
}

async function copyAll() {
  const issues = modStore.issues
  if (!issues.length) return
  const text = `RimForge 冲突与问题(共 ${issues.length} 项)\n\n${issues.map(issueText).join('\n\n')}`
  try {
    await navigator.clipboard.writeText(text)
    toast.success(`已复制 ${issues.length} 项问题`)
  } catch {
    toast.error('剪贴板不可用')
  }
}

defineExpose({ close })
</script>

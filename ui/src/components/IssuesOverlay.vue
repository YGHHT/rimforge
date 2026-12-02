<template>
  <div v-if="open" class="fixed inset-0 z-40 flex items-center justify-center bg-black/50" @click.self="close">
    <div class="flex max-h-[70vh] w-[560px] flex-col rounded-md border border-border-strong bg-bg-elevated shadow-2xl">
      <div class="flex items-center border-b border-border-base px-4 py-2.5">
        <span class="text-sm font-bold text-text-main">{{ t('冲突与问题') }}</span>
        <span class="ml-auto text-[0.65rem] text-text-subtle">{{ t('Esc 关闭') }}</span>
      </div>
      <div class="flex-1 overflow-y-auto p-3 text-xs">
        <p v-if="!modStore.issues.length" class="p-4 text-center text-text-subtle">{{ t('没有发现问题。') }}</p>
        <div v-for="issue in modStore.issues" :key="issue.id" class="mb-1.5 rounded-md border border-border-base bg-bg-muted p-2.5">
          <div class="flex items-center gap-1.5">
            <span class="flex items-center gap-0.5 rounded px-1 text-[0.6rem] font-bold" :class="severityClass(issue)">
              <AppIcon :name="softWarning(issue) ? 'alert-circle' : issue.severity === 'error' ? 'x-circle' : issue.severity === 'warning' ? 'alert' : 'alert-circle'" :size="11" />{{ severityLabel(issue) }}
            </span>
            <span class="rounded bg-bg-active px-1 font-mono text-[0.6rem] text-text-dim">{{ issue.type }}</span>
            <button
              type="button"
              class="ml-auto flex items-center gap-0.5 rounded px-1 text-[0.6rem] text-text-subtle hover:text-accent-primary"
              :title="t('复制这条问题')"
              @click="copyIssue(issue)"
            ><AppIcon name="copy" :size="11" />{{ t('复制') }}</button>
          </div>
          <p class="mt-1 leading-4 text-text-main">{{ issue.message }}</p>
          <p
            v-if="issue.evidence"
            class="mt-0.5 whitespace-pre-line break-all font-mono text-[0.6rem] text-text-subtle"
            :class="{ 'cursor-pointer line-clamp-3': evidenceFolded(issue) }"
            :title="evidenceFolded(issue) ? t('点击展开全部') : ''"
            @click="toggleEvidence(issue)"
          >{{ issue.evidence }}</p>
          <button
            v-if="evidenceFolded(issue)"
            type="button"
            class="mt-0.5 text-[0.6rem] font-bold text-accent-primary hover:underline"
            @click="toggleEvidence(issue)"
          >{{ t('展开全部') }} {{ (issue.evidence || '').split('\n').length }} {{ t('行') }}</button>
          <button
            v-else-if="evidenceExpanded(issue)"
            type="button"
            class="mt-0.5 text-[0.6rem] font-bold text-text-subtle hover:text-accent-primary"
            @click="toggleEvidence(issue)"
          >{{ t('收起') }}</button>
          <div class="mt-1.5 flex flex-wrap items-center gap-1">
            <button
              v-for="mod in issue.mods"
              :key="mod"
              type="button"
              class="rounded bg-bg-active px-1.5 py-0.5 font-mono text-[0.6rem] text-text-dim hover:text-accent-primary"
              :title="t('在列表中定位')"
              @click="locate(mod)"
            >{{ modStore.modNameMap[mod] || mod }}</button>
            <button
              v-if="issue.type === 'cycle'"
              type="button"
              class="ml-auto rounded-md bg-bg-inset px-2 py-1 text-[0.6rem] font-bold text-accent-primary"
              :title="t('让自动排序打破循环')"
              @click="autoSort"
            >{{ t('自动排序修复') }}</button>
          </div>
          <ul v-if="issue.suggested_actions?.length" class="mt-1 list-inside list-disc text-[0.65rem] text-text-dim">
            <li v-for="(action, i) in issue.suggested_actions" :key="i">{{ action }}</li>
          </ul>
        </div>
      </div>
      <div class="flex items-center border-t border-border-base px-4 py-2">
        <button type="button" class="rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main" @click="recheck">{{ t('重新检查') }}</button>
        <button
          type="button"
          class="ml-1.5 flex items-center gap-1 rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
          :title="t('把全部问题复制为文本,方便发帖求助或报 bug')"
          @click="copyAll"
        ><AppIcon name="copy" :size="12" />{{ t('复制全部') }}</button>
        <button type="button" class="ml-auto rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main" @click="close">{{ t('关闭') }}</button>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({ open: { type: Boolean, default: false } })
const emit = defineEmits(['update:open'])
import { inject, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'
import { toast } from '../lib/toast'
import AppIcon from './AppIcon.vue'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const modStore = useModStore()
const ui = useUiStore()

// 长证据(合并后的版本警告一行一个模组)默认折叠 3 行,点击展开/收起
const EVIDENCE_CLAMP_CHARS = 120
const expandedEvidence = ref(new Set())

function evidenceIsLong(issue) {
  return (issue.evidence || '').length > EVIDENCE_CLAMP_CHARS || (issue.evidence || '').includes('\n')
}
function evidenceExpanded(issue) {
  return evidenceIsLong(issue) && expandedEvidence.value.has(issue.id)
}
function evidenceFolded(issue) {
  return evidenceIsLong(issue) && !expandedEvidence.value.has(issue.id)
}
function toggleEvidence(issue) {
  const next = new Set(expandedEvidence.value)
  if (next.has(issue.id)) next.delete(issue.id)
  else next.add(issue.id)
  expandedEvidence.value = next
}

function close() {
  emit('update:open', false)
}

function locate(packageId) {
  const key = String(packageId).toLowerCase()
  // 启用区和未启用区都能定位(两个列表的行都带 data-pid);装都没装才提示
  const known =
    modStore.activeIds.find((id) => String(id).toLowerCase() === key) ||
    modStore.inactiveMods.find((mod) => String(mod.packageId).toLowerCase() === key)?.packageId
  if (!known) {
    toast.warning(t('{n0} 未安装', { n0: modStore.modNameMap[packageId] || packageId }))
    return
  }
  close()
  ui.locateMod(known)
}

async function autoSort() {
  close()
  await modStore.autoSort()
  await modStore.loadIssues()
}

async function recheck() {
  await modStore.loadIssues()
  toast.success(t('已重新检查'))
}

// 软警告(后端 Issue.soft):Waylith 1.7 官方兼容 1.6 模组,版本不匹配大概率没事——
// 仍是 warning 但按信息级图标 + 低强度配色渲染,不吓用户
function softWarning(issue) {
  return issue.soft === true && issue.severity === 'warning'
}

function severityLabel(issue) {
  if (softWarning(issue)) return t('软警告')
  return { error: t('错误'), warning: t('警告'), info: t('提示') }[issue.severity] || issue.severity
}

function severityClass(issue) {
  if (softWarning(issue)) return 'bg-accent-warn/10 text-accent-warn/70'
  return {
    error: 'bg-accent-danger/15 text-accent-danger',
    warning: 'bg-accent-warn/15 text-accent-warn',
    info: 'bg-bg-active text-text-dim',
  }[issue.severity] || 'bg-bg-active text-text-dim'
}

// 复制为纯文本求助/报 bug:名称带 packageId,方便别人定位到具体模组
function issueText(issue) {
  const lines = [`[${severityLabel(issue)}] ${issue.type}`, issue.message]
  if (issue.evidence) lines.push(issue.evidence)
  const mods = (issue.mods || []).map((m) => `${modStore.modNameMap[m] || m} (${m})`)
  if (mods.length) lines.push(t('模组: {n0}', { n0: mods.join('、') }))
  if (issue.suggested_actions?.length) lines.push(t('建议: {n0}', { n0: issue.suggested_actions.join('; ') }))
  return lines.join('\n')
}

async function copyIssue(issue) {
  try {
    await navigator.clipboard.writeText(issueText(issue))
    toast.success(t('已复制该问题'))
  } catch {
    toast.error(t('剪贴板不可用'))
  }
}

async function copyAll() {
  const issues = modStore.issues
  if (!issues.length) return
  const text = t('RimForge 冲突与问题(共 {n0} 项)\n\n{n1}', { n0: issues.length, n1: issues.map(issueText).join('\n\n') })
  try {
    await navigator.clipboard.writeText(text)
    toast.success(t('已复制 {n0} 项问题', { n0: issues.length }))
  } catch {
    toast.error(t('剪贴板不可用'))
  }
}

defineExpose({ close })
</script>

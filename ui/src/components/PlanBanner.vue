<template>
  <!-- AI 待确认横幅:有草稿才出现,永不进主布局(§7.1);多草稿 = 计数横幅 + 列表浮层 -->
  <div
    v-if="plans.length && !stale"
    data-tour="plan-banner"
    :data-explanation="t('AI 待确认横幅:查看明细、应用(两段式防覆盖手动改动)或忽略;成功后 toast 可撤销')"
    class="flex items-center gap-2 rounded-md border border-accent-primary/50 bg-accent-primary/10 px-3 py-1.5"
  >
    <span class="text-xs font-bold">{{ t('待确认') }} {{ plans.length }} {{ t('个 AI 草稿') }}</span>
    <span class="min-w-0 truncate text-[0.65rem] text-text-subtle">{{ summaryText }}</span>
    <div class="ml-auto flex shrink-0 gap-1">
      <button type="button" class="flex items-center gap-1 rounded bg-bg-inset px-2 py-0.5 text-[0.65rem] font-bold hover:bg-bg-hover" @click="listOpen = true"><AppIcon name="eye" :size="11" />{{ t('查看') }}</button>
      <button type="button" class="flex items-center gap-1 rounded bg-accent-success px-2 py-0.5 text-[0.65rem] font-bold text-on-accent-success hover:bg-accent-success/90" @click="apply(plans[0])"><AppIcon name="check" :size="11" />{{ t('应用') }}</button>
      <button type="button" class="flex items-center gap-1 rounded bg-bg-inset px-2 py-0.5 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover" @click="ignore(plans[0])"><AppIcon name="x" :size="11" />{{ t('忽略') }}</button>
    </div>
  </div>

  <!-- stale 二次确认(§7.6 原文案) -->
  <div
    v-if="stale"
    class="flex items-center gap-2 rounded-md border border-accent-warn/60 bg-accent-warn/10 px-3 py-1.5"
  >
    <span class="text-xs font-bold text-accent-warn">{{ t('将覆盖你之后的') }} {{ staleManualChanges }} {{ t('处手动改动(含未保存)') }}</span>
    <div class="ml-auto flex shrink-0 gap-1">
      <button type="button" class="rounded bg-accent-warn px-2 py-0.5 text-[0.65rem] font-bold hover:opacity-90" @click="confirmOverwrite">{{ t('仍要应用') }}</button>
      <button type="button" class="rounded bg-bg-inset px-2 py-0.5 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover" @click="stale = false">{{ t('取消') }}</button>
    </div>
  </div>

  <!-- 多草稿列表浮层 -->
  <div v-if="listOpen" class="fixed inset-0 z-40 flex items-center justify-center bg-black/40 p-6" @click.self="listOpen = false">
    <div class="flex max-h-full w-full max-w-2xl flex-col rounded-md border border-border-strong bg-bg-elevated shadow-xl">
      <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
        <span class="text-xs font-bold">{{ t('待确认 AI 草稿(') }}{{ plans.length }})</span>
        <button type="button" class="ml-auto rounded px-1.5 text-xs text-text-dim hover:bg-bg-hover" @click="listOpen = false">×</button>
      </div>
      <div class="min-h-0 flex-1 overflow-auto p-2">
        <div v-for="plan in plans" :key="plan.plan_id" class="mb-1.5 rounded-md border border-border-base bg-bg-surface p-2.5">
          <div class="flex items-center gap-2">
            <span class="text-xs font-bold">{{ plan.note || t('(无附注)') }}</span>
            <span v-if="plan.source_model" class="text-[0.6rem] text-text-subtle">{{ plan.source_model }}</span>
            <span class="ml-auto text-[0.6rem] text-text-subtle">{{ formatTime(plan.created_at) }}</span>
          </div>
          <div class="mt-1 flex flex-wrap items-center gap-1.5 text-[0.65rem]">
            <span class="rounded bg-bg-muted px-1.5 py-0.5 font-mono">{{ changeSummary(plan) }}</span>
            <span v-if="unknownCount(plan)" class="rounded bg-accent-warn/15 px-1.5 py-0.5 text-accent-warn">{{ t('未知') }} {{ unknownCount(plan) }}</span>
            <span class="rounded bg-bg-muted px-1.5 py-0.5">{{ severitySummary(plan) }}</span>
          </div>
          <div class="mt-1.5 flex gap-1">
            <button type="button" class="rounded bg-bg-muted px-2 py-0.5 text-[0.65rem] hover:bg-bg-hover" @click="viewPlan = plan">{{ t('查看') }}</button>
            <button type="button" class="rounded bg-accent-success px-2 py-0.5 text-[0.65rem] font-bold text-on-accent-success hover:bg-accent-success/90" @click="apply(plan)">{{ t('应用') }}</button>
            <button type="button" class="rounded bg-bg-muted px-2 py-0.5 text-[0.65rem] text-text-dim hover:bg-bg-hover" @click="ignore(plan)">{{ t('忽略') }}</button>
          </div>
        </div>
        <p v-if="!plans.length" class="p-4 text-center text-xs text-text-subtle">{{ t('草稿已清空') }}</p>
      </div>
    </div>
  </div>

  <!-- 单条明细浮层(采纳为规则与应用顺序解耦) -->
  <div v-if="viewPlan" class="fixed inset-0 z-40 flex items-center justify-center bg-black/40 p-6" @click.self="viewPlan = null">
    <div class="flex max-h-full w-full max-w-2xl flex-col rounded-md border border-border-strong bg-bg-elevated shadow-xl">
      <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
        <span class="text-xs font-bold">{{ t('AI 草稿明细') }}</span>
        <span v-if="viewPlan.source_model" class="text-[0.65rem] text-text-subtle">{{ viewPlan.source_model }}</span>
        <button type="button" class="ml-auto rounded px-1.5 text-xs text-text-dim hover:bg-bg-hover" @click="viewPlan = null">×</button>
      </div>
      <div class="min-h-0 flex-1 overflow-auto p-3 text-[0.7rem]">
        <p v-if="viewPlan.note" class="mb-2 leading-4">{{ viewPlan.note }}</p>

        <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">{{ t('变更(') }}{{ (viewPlan.changes || []).length }})</p>
        <div class="mb-2 max-h-40 overflow-auto rounded border border-border-base/50">
          <div
            v-for="(change, index) in viewPlan.changes || []"
            :key="index"
            class="flex items-center gap-2 border-b border-border-base/30 px-2 py-1 font-mono text-[0.65rem] last:border-b-0"
          >
            <span
              class="w-14 shrink-0 rounded px-1 text-center text-[0.6rem] font-bold"
              :class="change.op === 'add' ? 'bg-accent-success/15 text-accent-success' : change.op === 'remove' ? 'bg-accent-danger/15 text-accent-danger' : 'bg-accent-cool/15 text-accent-cool'"
            >{{ change.op }}</span>
            <span class="min-w-0 flex-1 truncate">{{ change.package_id }}</span>
            <span v-if="change.op === 'move'" class="shrink-0 text-text-subtle">#{{ change.from + 1 }} → #{{ change.to + 1 }}</span>
          </div>
          <p v-if="!(viewPlan.changes || []).length" class="p-2 text-center text-text-subtle">{{ t('无变更') }}</p>
        </div>

        <template v-if="unknownCount(viewPlan)">
          <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">{{ t('未知项') }}</p>
          <p class="mb-2 rounded border border-accent-warn/40 bg-accent-warn/10 px-2 py-1 text-[0.65rem] text-accent-warn"> {{ t('本次提交含') }} {{ unknownCount(viewPlan) }} {{ t('个未知项,已忽略;应用后这些项将不在加载顺序里') }} <span class="font-mono">({{ (viewPlan.unknown_ids || []).join(', ') }})</span>
          </p>
        </template>

        <template v-if="(viewPlan.issues || []).length">
          <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">{{ t('诊断警告(') }}{{ severitySummary(viewPlan) }})</p>
          <div class="mb-2 max-h-32 overflow-auto rounded border border-border-base/50">
            <div v-for="issue in viewPlan.issues" :key="issue.id" class="border-b border-border-base/30 px-2 py-1 text-[0.65rem] last:border-b-0">
              <span class="mr-1 font-bold" :class="issue.severity === 'error' ? 'text-accent-danger' : 'text-accent-warn'">{{ issue.severity }}</span>
              <span class="text-text-subtle">[{{ issue.type }}]</span>
              {{ issue.message }}
            </div>
          </div>
        </template>

        <template v-if="(viewPlan.reasons || []).length">
          <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">{{ t('AI 逐条理由') }}</p>
          <div class="mb-2 max-h-28 overflow-auto rounded border border-border-base/50">
            <div v-for="(reason, index) in viewPlan.reasons" :key="index" class="border-b border-border-base/30 px-2 py-1 text-[0.65rem] last:border-b-0">
              <span class="mr-1 font-mono text-text-subtle">{{ reason.package_id }}</span>{{ reason.reason }}
            </div>
          </div>
        </template>

        <div v-if="(viewPlan.constraints || []).length" class="mb-2 rounded border border-border-base bg-bg-muted p-2">
          <p class="text-[0.65rem] text-text-subtle">{{ t('本草稿附带') }} {{ viewPlan.constraints.length }} {{ t('条软约束,可采纳进用户规则(与是否应用顺序无关)') }}</p>
          <button type="button" class="mt-1 rounded bg-bg-active px-2 py-0.5 text-[0.65rem] font-bold hover:opacity-80" @click="adopt(viewPlan)">{{ t('采纳为规则') }}</button>
        </div>
      </div>
      <div class="flex items-center gap-1 border-t border-border-base p-2">
        <span v-if="adoptMessage" class="text-[0.65rem] text-text-subtle">{{ adoptMessage }}</span>
        <div class="ml-auto flex gap-1">
          <button type="button" class="rounded bg-bg-muted px-3 py-1 text-[0.7rem] text-text-dim hover:bg-bg-hover" @click="ignore(viewPlan)">{{ t('忽略') }}</button>
          <button type="button" class="rounded bg-accent-success px-3 py-1 text-[0.7rem] font-bold text-on-accent-success hover:bg-accent-success/90" @click="apply(viewPlan)">{{ t('应用') }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
// 排序页 AI 待确认横幅(批次 H):两段式应用 + toast 撤销 + 采纳为规则。
// 契约见 docs/mcp-sort-transfer.md §7.5/§7.6;细则见 docs/ui-rework-notes.md 第 2 页。
import { inject, computed, onMounted, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { toast, toastAction } from '../lib/toast'
import AppIcon from './AppIcon.vue'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const modStore = useModStore()

const plans = computed(() => modStore.plans)
const listOpen = ref(false)
const viewPlan = ref(null)
const stale = ref(false)
const staleManualChanges = ref(0)
const stalePlanId = ref(null)
const adoptMessage = ref('')

onMounted(() => {
  void modStore.loadPlans()
})

function changeSummary(plan) {
  const counts = { add: 0, remove: 0, move: 0 }
  for (const change of plan.changes || []) counts[change.op] = (counts[change.op] || 0) + 1
  const parts = []
  if (counts.add) parts.push(`+${counts.add}`)
  if (counts.remove) parts.push(`-${counts.remove}`)
  if (counts.move) parts.push(`~${counts.move}`)
  return parts.join(' ') || t('无变更')
}

function severitySummary(plan) {
  let error = 0
  let warning = 0
  for (const issue of plan.issues || []) {
    if (issue.severity === 'error') error += 1
    else warning += 1
  }
  return `${error} error / ${warning} warning`
}

function unknownCount(plan) {
  return (plan.unknown_ids || []).length
}

function formatTime(value) {
  if (!value) return ''
  return String(value).replace('T', ' ').slice(0, 16)
}

const summaryText = computed(() => {
  const plan = plans.value[0]
  if (!plan) return ''
  const bits = [changeSummary(plan), severitySummary(plan)]
  if (unknownCount(plan)) bits.push(t('未知 {n0}', { n0: unknownCount(plan) }))
  if (plan.note) bits.push(plan.note)
  return bits.join(' · ')
})

async function apply(plan) {
  // 两段式(§7.6):第一次恒传当前工作区顺序;stale 时改横幅为覆盖确认
  const res = await modStore.confirmPlan(plan.plan_id, modStore.currentOrderForConfirm())
  if (res?.stale) {
    stale.value = true
    staleManualChanges.value = res.manual_changes || 0
    stalePlanId.value = plan.plan_id
    viewPlan.value = null
    listOpen.value = false
    return
  }
  if (res?.applied) {
    stale.value = false
    viewPlan.value = null
    listOpen.value = false
    const covered = res.overwritten ? t(',覆盖 {n0} 处', { n0: res.overwritten }) : ''
    toastAction(t('已应用 {n0} 条{n1}', { n0: res.applied_order_len, n1: covered }), {
      label: t('撤销'),
      run: () => undo(plan.plan_id),
    })
  } else if (res?.error) {
    toast.error(res.error.message || res.error.code)
  }
}

async function confirmOverwrite() {
  // 二次确认:仍带最新 current_order(用户可能又拖了几下),服务端重算 N(§7.6)
  const res = await modStore.confirmPlan(stalePlanId.value, modStore.currentOrderForConfirm(), true)
  if (res?.applied) {
    stale.value = false
    const covered = res.overwritten ? t(',覆盖 {n0} 处', { n0: res.overwritten }) : ''
    toastAction(t('已应用 {n0} 条{n1}', { n0: res.applied_order_len, n1: covered }), {
      label: t('撤销'),
      run: () => undo(stalePlanId.value),
    })
  } else if (res?.error) {
    toast.error(res.error.message || res.error.code)
    stale.value = false
  }
}

async function undo(planId) {
  const res = await modStore.undoPlanApply(planId)
  if (res?.ok) toast.success(t('已撤销,回到确认前状态'))
  else if (res?.error) toast.error(res.error.message || res.error.code)
}

async function ignore(plan) {
  const res = await modStore.rejectPlan(plan.plan_id)
  if (res?.ok) {
    viewPlan.value = null
    toast.info(t('已忽略该草稿'))
  } else if (res?.error) {
    toast.error(res.error.message || res.error.code)
  }
}

async function adopt(plan) {
  const res = await modStore.adoptPlanConstraints(plan.plan_id)
  if (res?.ok) adoptMessage.value = t('已采纳 {n0} 条进用户规则(可在排序页右栏「规则」页签查看)', { n0: res.applied })
  else if (res?.error) toast.error(res.error.message || res.error.code)
}
</script>

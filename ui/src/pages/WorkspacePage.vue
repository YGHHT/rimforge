<template>
  <div class="flex h-full w-full flex-col gap-1 overflow-auto p-1">
    <div class="flex items-center gap-2 rounded-md border border-border-base bg-bg-surface px-3 py-2">
      <span class="text-xs font-bold">{{ t('工作台') }}</span>
      <span class="text-[0.65rem] text-text-subtle">{{ t('概览与最近快照;操作去模组/排序页(侧栏或 Ctrl+K 跳转)') }}</span>
      <span data-tour="workspace-status">
        <span
          class="rounded px-1.5 py-0.5 text-[0.6rem] font-bold"
          :class="modStore.isLive ? 'bg-accent-success/15 text-accent-success' : 'bg-accent-warn/15 text-accent-warn'"
        >{{ modStore.isLive ? t('已接入游戏') : t('未检测到游戏') }}</span>
      </span>
    </div>

    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="mb-2 flex items-center">
        <span class="text-xs font-bold">{{ t('概览') }}</span>
        <button class="ml-auto flex items-center gap-1 rounded bg-bg-muted px-2 py-0.5 text-[0.65rem] hover:bg-bg-hover" @click="refresh"><AppIcon name="refresh" :size="11" />{{ t('刷新') }}</button>
      </div>
      <div class="grid grid-cols-2 gap-2 text-center lg:grid-cols-4">
        <div class="rounded bg-bg-muted p-2">
          <div class="text-lg font-bold">{{ summary.total_mods ?? 0 }}</div>
          <div class="text-[0.6rem] text-text-subtle">{{ t('已安装') }}</div>
          <div class="mt-1 flex flex-wrap justify-center gap-1">
            <span v-for="(count, source) in summary.by_source || {}" :key="source" class="rounded bg-bg-active px-1.5 py-0.5 text-[0.6rem]">
              {{ source }}: {{ count }}
            </span>
          </div>
        </div>
        <div class="rounded bg-bg-muted p-2">
          <div class="text-lg font-bold">{{ summary.active_count ?? 0 }}</div>
          <div class="text-[0.6rem] text-text-subtle">{{ t('启用中') }}</div>
        </div>
        <div class="rounded bg-bg-muted p-2">
          <div class="text-lg font-bold text-accent-warn">{{ summary.broken_count ?? 0 }}</div>
          <div class="text-[0.6rem] text-text-subtle">{{ t('无法解析') }}</div>
        </div>
        <div class="cursor-pointer rounded bg-bg-muted p-2 hover:bg-bg-hover" @click="ui.navigate('diagnostics')">
          <div class="text-lg font-bold text-accent-danger">{{ errorEvents }}</div>
          <div class="text-[0.6rem] text-text-subtle">{{ t('14天错误事件') }}</div>
        </div>
      </div>
    </div>

    <!-- AI 卡:三行 = MCP 状态 / 待确认计划 / 审计一行(§7.6 数据同源) -->
    <div
      data-tour="workspace-ai-card"
      :data-explanation="t('AI 排序卡:MCP 状态、待确认草稿数与审计摘要。外部 AI 交卷后这里会亮,点「去排序页确认」处理')"
      class="rounded-md border p-3"
      :class="pendingPlans.length ? 'border-accent-primary/60 bg-accent-primary/10' : 'border-border-base bg-bg-surface'"
    >
      <div class="flex items-center gap-2">
        <span class="text-xs font-bold">{{ t('AI 排序') }}</span>
        <GuideLink tutorial="ai-sort" :title="t('AI 交卷与确认引导')" />
        <button
          type="button"
          class="flex items-center gap-1 rounded bg-bg-muted px-1.5 py-0.5 text-[0.6rem] font-bold hover:bg-bg-hover"
          :title="t('MCP 服务状态与密钥管理')"
          @click="ui.navigate('settings', { tab: 'mcp' })"
        >
          <AppIcon name="plug" :size="11" />MCP {{ mcpStatus.running ? t('运行中 :{n0}', { n0: mcpStatus.port }) : t('未启用') }}
        </button>
        <div class="ml-auto flex gap-1">
          <button v-if="pendingPlans.length" type="button" class="flex items-center gap-1 rounded bg-accent-primary px-2 py-0.5 text-[0.65rem] font-bold text-on-accent-primary hover:bg-accent-primary/90" @click="ui.navigate('sorting')">
            <AppIcon name="check" :size="12" />{{ t('去排序页确认') }} </button>
          <button type="button" class="flex items-center gap-1 rounded bg-bg-muted px-2 py-0.5 text-[0.65rem] hover:bg-bg-hover" :title="t('MCP 调用审计记录')" @click="auditOpen = true"><AppIcon name="eye" :size="11" />{{ t('审计') }}</button>
        </div>
      </div>
      <div class="mt-2 space-y-1 text-[0.65rem]">
        <div :class="pendingPlans.length ? 'font-bold text-accent-primary' : 'text-text-subtle'">
          {{ pendingPlans.length
            ? t('AI 交卷了:{n0} 个草稿待确认', { n0: pendingPlans.length })
            : t('暂无 AI 草稿') }}
        </div>
        <div class="text-text-subtle"> {{ t('最近动作:') }}{{ latestAudit ? `${latestAudit.tool} · ${latestAudit.ok ? t('成功') : t('失败')}` : t('(暂无记录)') }}
        </div>
      </div>
    </div>

    <div class="flex min-h-0 flex-1 flex-col rounded-md border border-border-base bg-bg-surface">
      <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
        <span class="text-xs font-bold">{{ t('最近快照') }}</span>
        <button class="ml-auto flex items-center gap-1 rounded bg-bg-muted px-2 py-0.5 text-[0.65rem] hover:bg-bg-hover" @click="ui.navigate('sorting')"><AppIcon name="history" :size="11" />{{ t('全部快照') }}</button>
      </div>
      <div class="flex-1 overflow-auto p-2">
        <div
          v-for="snapshot in summary.recent_snapshots || []"
          :key="snapshot.snapshot_id"
          class="mb-1 flex items-center gap-2 rounded border border-border-base/50 p-2 text-[0.65rem]"
        >
          <span class="font-bold">{{ snapshot.reason || t('快照') }}</span>
          <span class="text-text-subtle">{{ snapshot.source || '' }}</span>
          <span class="ml-auto text-text-subtle">{{ snapshot.created_at }}</span>
        </div>
        <div v-if="!(summary.recent_snapshots || []).length" class="py-4 text-center text-[0.65rem] text-text-subtle">{{ t('暂无快照') }}</div>
      </div>
    </div>

    <!-- 审计浮层:与设置→MCP 同源(mcp_get_audit,一份查询) -->
    <div v-if="auditOpen" class="fixed inset-0 z-40 flex items-center justify-center bg-black/40 p-6" @click.self="auditOpen = false">
      <div class="flex max-h-full w-full max-w-xl flex-col rounded-md border border-border-strong bg-bg-elevated shadow-xl">
        <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
          <span class="text-xs font-bold">{{ t('MCP 调用审计(近 20 条)') }}</span>
          <button type="button" class="ml-auto rounded px-1.5 text-xs text-text-dim hover:bg-bg-hover" @click="auditOpen = false">×</button>
        </div>
        <div class="min-h-0 flex-1 overflow-auto p-2 font-mono text-[0.65rem]">
          <div v-for="(item, index) in auditItems" :key="index" class="flex items-center gap-2 border-b border-border-base/30 px-1 py-1 last:border-b-0">
            <span class="shrink-0 text-text-subtle">{{ item.ts }}</span>
            <span class="min-w-0 flex-1 truncate">{{ item.tool }}</span>
            <span class="shrink-0 text-text-subtle">{{ item.key }}</span>
            <span class="shrink-0" :class="item.ok ? 'text-accent-success' : 'text-accent-danger'">{{ item.ok ? 'ok' : 'fail' }}</span>
          </div>
          <p v-if="!auditItems.length" class="p-4 text-center text-text-subtle">{{ t('暂无审计记录') }}</p>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { inject, computed, onMounted, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'
import { call } from '../lib/bridge'
import AppIcon from '../components/AppIcon.vue'
import GuideLink from '../components/GuideLink.vue'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const modStore = useModStore()
const ui = useUiStore()
const summary = computed(() => modStore.workspaceSummary || {})
const errorEvents = computed(() => summary.value.error_history?.events ?? 0)
const pendingPlans = computed(() => modStore.plans)

const mcpStatus = ref({})
const auditItems = ref([])
const auditOpen = ref(false)
const latestAudit = computed(() => auditItems.value[0] || null)

async function refresh() {
  await modStore.loadWorkspaceSummary()
  await modStore.loadPlans()
  mcpStatus.value = (await call('mcp_status')) || {}
  const audit = await call('mcp_get_audit', 20)
  if (audit?.items) auditItems.value = audit.items
}

onMounted(refresh)
</script>

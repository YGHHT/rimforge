<template>
  <div class="flex h-full w-full flex-col rounded-md border border-border-base bg-bg-surface">
    <div class="flex gap-1 border-b border-border-base p-1">
      <TabButton v-for="tab in tabs" :key="tab.id" :active="active === tab.id" @click="selectTab(tab.id)">
        {{ tab.label }}
      </TabButton>
    </div>

    <!-- 本地版本检测 -->
    <div v-if="active === 'local'" class="flex-1 overflow-y-auto p-4">
      <div class="mx-auto w-full max-w-3xl">
        <div class="mb-2 flex items-center gap-2">
          <span class="text-xs font-bold">{{ t('本地版本一致性') }}</span>
          <span class="text-[0.65rem] text-text-subtle">{{ t('About.xml 版本 vs 模组目录名') }}</span>
          <button class="ml-auto flex items-center gap-1 rounded bg-bg-active px-3 py-1 text-[0.7rem] font-bold hover:opacity-80" @click="check"><AppIcon name="zap" :size="12" />{{ t('立即检查') }}</button>
        </div>
        <div v-if="report" class="mb-2 text-[0.65rem] text-text-subtle">{{ t('共') }} {{ report.items.length }} {{ t('项，不一致') }} {{ report.mismatch_count }} {{ t('项') }}</div>
        <div class="divide-y divide-border-base rounded-md border border-border-base bg-bg-muted">
          <div v-for="item in report?.items || []" :key="item.package_id" class="flex items-center gap-2 px-3 py-2 text-[0.7rem]">
            <span class="min-w-0 flex-1 truncate">{{ item.name }}</span>
            <span class="font-mono text-text-subtle">About: {{ item.version || '—' }}</span>
            <span class="font-mono text-text-subtle">{{ t('目录:') }} {{ item.folder_version || '—' }}</span>
            <span
              class="rounded px-1.5 py-0.5 text-[0.6rem] font-bold"
              :class="item.status === 'mismatch' ? 'bg-accent-warn/20 text-accent-warn' : item.status === 'match' ? 'bg-accent-success/20 text-accent-success' : 'bg-bg-active text-text-subtle'"
            >
              {{ statusLabel(item.status) }}
            </span>
          </div>
        </div>
        <p v-if="!report" class="mt-4 text-center text-[0.7rem] text-text-subtle">{{ t('点击「立即检查」比对本地版本信息') }}</p>
      </div>
    </div>

    <!-- 工坊更新：Steam Web API 匿名检测（ACF timeupdated vs 服务器 time_updated） -->
    <div v-else-if="active === 'workshop'" class="flex-1 overflow-y-auto p-4">
      <div class="mx-auto w-full max-w-3xl">
        <div class="mb-2 flex items-center gap-2">
          <span class="text-xs font-bold">{{ t('Steam 创意工坊更新') }}</span>
          <span class="text-[0.65rem] text-text-subtle">{{ t('匿名 Web API · 无需 API key · 依据 appworkshop_294100.acf 对比') }}</span>
          <button class="ml-auto flex items-center gap-1 rounded bg-bg-active px-3 py-1 text-[0.7rem] font-bold hover:opacity-80" :disabled="checking" @click="checkWorkshop">
            <AppIcon name="zap" :size="12" />{{ checking ? t('检测中…') : t('检查工坊更新') }}
          </button>
        </div>
        <div v-if="workshopError" class="mb-2 rounded border border-amber-500/40 bg-accent-warn/10 p-2 text-[0.7rem] text-accent-warn">{{ workshopError }}</div>
        <div v-if="workshopResult" class="mb-2 text-[0.65rem] text-text-subtle">{{ t('共检测') }} {{ workshopResult.checked }} {{ t('项，有更新') }} {{ workshopResult.update_count }} {{ t('项') }}</div>
        <div class="divide-y divide-border-base rounded-md border border-border-base bg-bg-muted">
          <div v-for="item in workshopResult?.updates || []" :key="item.workshop_id" class="flex items-center gap-2 px-3 py-2 text-[0.7rem]">
            <span class="min-w-0 flex-1 truncate">{{ item.title }}</span>
            <span class="text-text-subtle">{{ t('本地') }} {{ formatStamp(item.local_timeupdated) }}</span>
            <span class="text-accent-warn">→ {{ formatStamp(item.remote_time_updated) }}</span>
            <button class="flex items-center gap-1 rounded bg-bg-muted px-2 py-0.5 text-[0.65rem] hover:bg-bg-hover" :title="t('在 Steam 打开工坊页面')" @click="modStore.openExternal(item.url)"><AppIcon name="external-link" :size="11" />{{ t('工坊页') }}</button>
          </div>
        </div>
        <p v-if="workshopResult && !workshopResult.updates.length" class="mt-3 text-center text-[0.7rem] text-text-subtle">{{ t('全部已订阅项均为最新。') }}</p>
      </div>
    </div>

    <!-- 数据库:五行状态表(社区规则库 + 四外部 DB);管理家在设置页「数据库」,本页只看状态 -->
    <div v-else class="flex-1 overflow-y-auto p-4">
      <div class="mx-auto w-full max-w-2xl divide-y divide-border-base rounded-md border border-border-base bg-bg-muted">
        <div class="flex items-center gap-2 px-3 py-2.5">
          <div class="min-w-0 flex-1">
            <p class="truncate text-xs font-bold text-text-main">{{ t('社区规则库') }}</p>
            <p class="truncate text-[0.6rem] text-text-subtle">{{ rulesDbText }}</p>
          </div>
          <button type="button" class="flex shrink-0 items-center gap-1 rounded bg-bg-muted px-2.5 py-1 text-[0.65rem] font-bold hover:bg-bg-hover hover:text-text-main" @click="ui.navigate('sorting', { sidebarTab: 'rules' })"><AppIcon name="chevron-right" :size="11" />{{ t('去排序页规则页签') }}</button>
          <button type="button" class="flex shrink-0 items-center gap-1 rounded bg-bg-inset px-2.5 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main" @click="ui.navigate('settings', { tab: 'databases' })"><AppIcon name="chevron-right" :size="11" />{{ t('去设置页配置') }}</button>
        </div>
        <div v-for="row in dbRows" :key="row.name" class="flex items-center gap-2 px-3 py-2.5">
          <div class="min-w-0 flex-1">
            <p class="truncate text-xs font-bold text-text-main">{{ row.label }}</p>
            <p class="truncate text-[0.6rem] text-text-subtle">{{ row.desc }}</p>
            <p v-if="row.error" class="truncate text-[0.6rem] text-accent-danger">{{ row.error }}</p>
          </div>
          <span
            class="shrink-0 rounded px-1.5 py-0.5 text-[0.6rem] font-bold"
            :class="row.cls"
          >{{ row.state }}</span>
          <button
            v-if="row.name === 'use_this_instead' && !row.installed"
            type="button"
            class="shrink-0 rounded bg-bg-active px-2.5 py-1 text-[0.65rem] font-bold hover:opacity-80"
            :disabled="utiLoading"
            @click="loadUti"
          ><span class="flex items-center gap-1"><AppIcon name="refresh" :size="11" />{{ utiLoading ? t('加载中…') : t('重试') }}</span></button>
          <button type="button" class="flex shrink-0 items-center gap-1 rounded bg-bg-inset px-2.5 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main" @click="ui.navigate('settings', { tab: 'databases' })"><AppIcon name="chevron-right" :size="11" />{{ t('去设置页配置') }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { inject, computed, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'
import { call } from '../lib/bridge'
import TabButton from '../components/TabButton.vue'
import AppIcon from '../components/AppIcon.vue'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const modStore = useModStore()
const ui = useUiStore()

const tabs = [
  { id: 'local', label: t('本地版本') },
  { id: 'workshop', label: t('工坊更新') },
  { id: 'db', label: t('数据库') },
]
const active = ref('local')
const report = ref(null)

async function check() {
  const res = await modStore.versionCheck()
  if (res?.items) report.value = res
}

// ---- 工坊更新 ----
const checking = ref(false)
const workshopResult = ref(null)
const workshopError = ref('')

async function checkWorkshop() {
  checking.value = true
  workshopError.value = ''
  const res = await modStore.workshopUpdateCheck()
  checking.value = false
  if (res?.ok) workshopResult.value = res
  else workshopError.value = res?.error?.message || t('检测失败')
}

const STATUS_LABELS = {
  match: t('一致'),
  mismatch: t('不一致'),
  reported_only: t('仅版本号'),
  unknown: t('无法比对'),
}

function statusLabel(status) {
  return STATUS_LABELS[status] || t('无法比对')
}

function formatStamp(seconds) {
  if (!seconds) return '—'
  return new Date(seconds * 1000).toLocaleString()
}

// ---- 数据库:五行状态(J 批联动前,use_this_instead 保留加载/重试按钮) ----
const rulesDbInfo = ref(null)
const utiLoaded = ref(false)
const utiLoading = ref(false)
const dbStatus = ref({})
const utiError = ref('')

const DB_LABELS = {
  workshop_db: t('工坊数据库(Steam Workshop DB)'),
  use_this_instead: t('替代推荐(Use This Instead)'),
  no_version_warning: t('无版本警告(No Version Warning)'),
  rimworld_versions: t('RimWorld 版本库(RimWorld Versions)'),
}

const dbRows = computed(() => {
  const status = dbStatus.value
  const modes = dbModes.value
  return Object.keys(DB_LABELS).map((name) => {
    const entry = status[name] || {}
    const mode = modes[name] || 'url'
    const installed = !!entry.installed
    let state = t('未加载')
    let cls = 'bg-bg-muted text-text-subtle'
    if (mode === 'none') {
      state = t('已停用(none)')
      cls = 'bg-bg-muted text-text-subtle'
    } else if (entry.installed) {
      state = entry.stale ? t('已过期') : t('已加载')
      cls = entry.stale ? 'bg-accent-warn/15 text-accent-warn' : 'bg-accent-success/15 text-accent-success'
    }
    return {
      name,
      label: DB_LABELS[name],
      installed,
      state,
      cls,
      desc: t('{n0} 条 · 来源 {n1}{n2}', { n0: entry.entry_count ?? 0, n1: mode, n2: entry.stale ? t(' · 过期可重载') : '' }),
      error: name === 'use_this_instead' ? utiError.value : '',
    }
  })
})

const dbModes = computed(() => {
  const map = {}
  for (const item of dbSources.value) map[item.name] = item.mode
  return map
})
const dbSources = ref([])

const rulesDbText = computed(() => {
  const info = rulesDbInfo.value
  if (!info) return t('读取中…')
  if (!info.installed) return t('未安装')
  return t('{n0} 条规则 · {n1}', { n0: info.entry_count, n1: info.stale ? t('已过期') : t('新鲜') })
})

async function loadRulesDbInfo() {
  rulesDbInfo.value = await modStore.rulesDbStatus()
}

async function loadUti() {
  utiLoading.value = true
  utiError.value = ''
  const res = await modStore.externalDbUpdate('use_this_instead')
  utiLoading.value = false
  if (res?.ok) {
    utiLoaded.value = true
    await refreshDb()
  } else if (res?.error) {
    // 错误持久显示在行内,直到成功或手动关闭(§6);不做一次性 toast
    utiError.value = res.error.message || res.error.code
  }
}

async function refreshDb() {
  const status = await modStore.externalDbsStatus()
  if (status?.items) {
    const map = {}
    for (const item of status.items) map[item.name] = item
    dbStatus.value = map
  }
  const sources = await call('external_db_sources')
  if (sources?.items) dbSources.value = sources.items
}

function selectTab(id) {
  active.value = id
  if (id === 'db') void loadRulesDbInfo()
}
</script>

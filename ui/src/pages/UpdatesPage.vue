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
          <span class="text-xs font-bold">本地版本一致性</span>
          <span class="text-[0.65rem] text-text-subtle">About.xml 版本 vs 模组目录名</span>
          <button class="ml-auto rounded bg-bg-active px-3 py-1 text-[0.7rem] font-bold hover:opacity-80" @click="check">立即检查</button>
        </div>
        <div v-if="report" class="mb-2 text-[0.65rem] text-text-subtle">共 {{ report.items.length }} 项，不一致 {{ report.mismatch_count }} 项</div>
        <div class="divide-y divide-border-base rounded-md border border-border-base bg-bg-muted">
          <div v-for="item in report?.items || []" :key="item.package_id" class="flex items-center gap-2 px-3 py-2 text-[0.7rem]">
            <span class="min-w-0 flex-1 truncate">{{ item.name }}</span>
            <span class="font-mono text-text-subtle">About: {{ item.version || '—' }}</span>
            <span class="font-mono text-text-subtle">目录: {{ item.folder_version || '—' }}</span>
            <span
              class="rounded px-1.5 py-0.5 text-[0.6rem] font-bold"
              :class="item.status === 'mismatch' ? 'bg-accent-warn/20 text-accent-warn' : item.status === 'match' ? 'bg-accent-success/20 text-accent-success' : 'bg-bg-active text-text-subtle'"
            >
              {{ statusLabel(item.status) }}
            </span>
          </div>
        </div>
        <p v-if="!report" class="mt-4 text-center text-[0.7rem] text-text-subtle">点击「立即检查」比对本地版本信息</p>
      </div>
    </div>

    <!-- 工坊更新：Steam Web API 匿名检测（ACF timeupdated vs 服务器 time_updated） -->
    <div v-else-if="active === 'workshop'" class="flex-1 overflow-y-auto p-4">
      <div class="mx-auto w-full max-w-3xl">
        <div class="mb-2 flex items-center gap-2">
          <span class="text-xs font-bold">Steam 创意工坊更新</span>
          <span class="text-[0.65rem] text-text-subtle">匿名 Web API · 无需 API key · 依据 appworkshop_294100.acf 对比</span>
          <button class="ml-auto rounded bg-bg-active px-3 py-1 text-[0.7rem] font-bold hover:opacity-80" :disabled="checking" @click="checkWorkshop">
            {{ checking ? '检测中…' : '检查工坊更新' }}
          </button>
        </div>
        <div v-if="workshopError" class="mb-2 rounded border border-amber-500/40 bg-accent-warn/10 p-2 text-[0.7rem] text-accent-warn">{{ workshopError }}</div>
        <div v-if="workshopResult" class="mb-2 text-[0.65rem] text-text-subtle">共检测 {{ workshopResult.checked }} 项，有更新 {{ workshopResult.update_count }} 项</div>
        <div class="divide-y divide-border-base rounded-md border border-border-base bg-bg-muted">
          <div v-for="item in workshopResult?.updates || []" :key="item.workshop_id" class="flex items-center gap-2 px-3 py-2 text-[0.7rem]">
            <span class="min-w-0 flex-1 truncate">{{ item.title }}</span>
            <span class="text-text-subtle">本地 {{ formatStamp(item.local_timeupdated) }}</span>
            <span class="text-accent-warn">→ {{ formatStamp(item.remote_time_updated) }}</span>
            <button class="rounded bg-bg-muted px-2 py-0.5 text-[0.65rem] hover:bg-bg-hover" @click="modStore.openExternal(item.url)">工坊页</button>
          </div>
        </div>
        <p v-if="workshopResult && !workshopResult.updates.length" class="mt-3 text-center text-[0.7rem] text-text-subtle">全部已订阅项均为最新。</p>
      </div>
    </div>

    <!-- 数据库：社区规则库状态与替代推荐 -->
    <div v-else class="flex-1 overflow-y-auto p-4">
      <div class="mx-auto w-full max-w-2xl divide-y divide-border-base rounded-md border border-border-base bg-bg-muted">
        <div class="flex items-center gap-2 px-3 py-2.5">
          <div class="min-w-0 flex-1">
            <p class="truncate text-xs font-bold text-text-main">社区规则库</p>
            <p class="truncate text-[0.6rem] text-text-subtle">{{ rulesDbText }}</p>
          </div>
          <button type="button" class="shrink-0 rounded bg-bg-active px-2.5 py-1 text-[0.65rem] font-bold hover:opacity-80" @click="ui.navigate('rules')">去规则页</button>
        </div>
        <div class="flex items-center gap-2 px-3 py-2.5">
          <div class="min-w-0 flex-1">
            <p class="truncate text-xs font-bold text-text-main">替代推荐（Use This Instead）</p>
            <p class="truncate text-[0.6rem] text-text-subtle">{{ utiLoaded ? '已加载' : '未加载。一次性下载 RimSort 社区维护的替代推荐' }}</p>
          </div>
          <button
            type="button"
            class="shrink-0 rounded bg-bg-active px-2.5 py-1 text-[0.65rem] font-bold hover:opacity-80"
            :disabled="utiLoading"
            @click="loadUti"
          >{{ utiLoading ? '加载中…' : (utiLoaded ? '重新加载' : '加载') }}</button>
        </div>
      </div>
      <p class="mx-auto mt-2 w-full max-w-2xl text-[0.65rem] leading-4 text-text-subtle">
        社区规则库的下载与更新在规则页的「社区库」中进行。
      </p>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'
import TabButton from '../components/TabButton.vue'

const modStore = useModStore()
const ui = useUiStore()

const tabs = [
  { id: 'local', label: '本地版本' },
  { id: 'workshop', label: '工坊更新' },
  { id: 'db', label: '数据库' },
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
  else workshopError.value = res?.error?.message || '检测失败'
}

const STATUS_LABELS = {
  match: '一致',
  mismatch: '不一致',
  reported_only: '仅版本号',
  unknown: '无法比对',
}

function statusLabel(status) {
  return STATUS_LABELS[status] || '无法比对'
}

function formatStamp(seconds) {
  if (!seconds) return '—'
  return new Date(seconds * 1000).toLocaleString()
}

// ---- 数据库 ----
const rulesDbInfo = ref(null)
const utiLoaded = ref(false)
const utiLoading = ref(false)

const rulesDbText = computed(() => {
  const info = rulesDbInfo.value
  if (!info) return '读取中…'
  if (!info.installed) return '未安装'
  return `${info.entry_count} 条规则 · ${info.stale ? '已过期' : '新鲜'}`
})

async function loadRulesDbInfo() {
  rulesDbInfo.value = await modStore.rulesDbStatus()
}

async function loadUti() {
  utiLoading.value = true
  const res = await modStore.externalDbUpdate('use_this_instead')
  utiLoading.value = false
  if (res?.ok) utiLoaded.value = true
}

function selectTab(id) {
  active.value = id
  if (id === 'db') void loadRulesDbInfo()
}
</script>

<template>
  <div class="flex h-full w-full flex-col rounded-md border border-border-base bg-bg-surface">
    <div class="flex gap-1 border-b border-border-base p-1">
      <TabButton v-for="tab in tabs" :key="tab.id" :active="active === tab.id" @click="active = tab.id">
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
              :class="item.status === 'mismatch' ? 'bg-amber-500/20 text-amber-400' : item.status === 'match' ? 'bg-green-500/20 text-green-400' : 'bg-bg-active text-text-subtle'"
            >
              {{ item.status === 'mismatch' ? '不一致' : item.status === 'match' ? '一致' : '无法比对' }}
            </span>
          </div>
        </div>
        <p v-if="!report" class="mt-4 text-center text-[0.7rem] text-text-subtle">点击「立即检查」比对本地版本信息</p>
      </div>
    </div>

    <!-- 应用更新 -->
    <div v-else-if="active === 'app'" class="flex-1 overflow-y-auto p-4">
      <div class="mx-auto w-full max-w-2xl rounded-md border border-border-base bg-bg-muted p-3">
        <div class="flex items-center gap-2">
          <h4 class="text-sm font-bold text-text-main">RimForge</h4>
          <span class="rounded bg-bg-active px-1 font-mono text-[0.6rem] text-text-dim">v{{ modStore.meta?.version || '0.1.0' }}</span>
        </div>
        <p class="mt-1 text-xs leading-4 text-text-subtle">检查新版本、下载与安装将在发布渠道接入后开放。</p>
        <button
          type="button"
          disabled
          class="mt-2 cursor-not-allowed rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-disabled"
        >检查更新</button>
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
        <div v-if="workshopError" class="mb-2 rounded border border-amber-500/40 bg-amber-500/10 p-2 text-[0.7rem] text-amber-400">{{ workshopError }}</div>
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

    <!-- 外部数据 -->
    <div v-else-if="active === 'external'" class="flex-1 overflow-y-auto p-4">
      <div class="mx-auto w-full max-w-2xl divide-y divide-border-base rounded-md border border-border-base bg-bg-muted">
        <div v-for="item in externalData" :key="item.name" class="flex items-center gap-2 px-3 py-2.5">
          <div class="min-w-0 flex-1">
            <p class="truncate text-xs font-bold text-text-main">{{ item.name }}</p>
            <p class="truncate text-[0.6rem] text-text-subtle">{{ item.desc }}</p>
          </div>
          <span class="rounded bg-bg-active px-1 text-[0.6rem] text-text-subtle">未接入</span>
        </div>
      </div>
      <p class="mx-auto mt-2 w-full max-w-2xl text-[0.65rem] leading-4 text-text-subtle">
        社区规则库用于规则页的社区来源；接入后可在「规则」页直接加载社区规则。
      </p>
    </div>

    <EmptyPanel
      v-else
      title="工坊数据库待接入"
      reason="build-db 构建进度与结果展示将在数据管道接入后开放。"
    />
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useModStore } from '../stores/mods'
import TabButton from '../components/TabButton.vue'
import EmptyPanel from '../components/EmptyPanel.vue'

const modStore = useModStore()

const tabs = [
  { id: 'local', label: '本地版本' },
  { id: 'app', label: '应用更新' },
  { id: 'workshop', label: '工坊更新' },
  { id: 'external', label: '外部数据' },
  { id: 'db', label: '工坊数据库' },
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

function formatStamp(seconds) {
  if (!seconds) return '—'
  return new Date(seconds * 1000).toISOString().slice(0, 16).replace('T', ' ')
}

const externalData = [
  { name: '社区规则库', desc: '社区维护的 loadAfter / loadBefore 规则集' },
  { name: 'steamDB', desc: '创意工坊物品与版本映射' },
  { name: '替代表', desc: 'use-this-instead 替代关系' },
  { name: '多人兼容表', desc: '多人环境下的兼容性标注' },
]
</script>

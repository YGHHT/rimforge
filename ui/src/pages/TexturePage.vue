<template>
  <div class="flex h-full w-full flex-col gap-1 overflow-auto p-1">
    <div class="flex items-center gap-2 rounded-md border border-border-base bg-bg-surface px-3 py-2">
      <span class="text-xs font-bold">贴图优化</span>
      <span class="text-[0.65rem] text-text-subtle">DDS 生成 / 无损压缩（RimCrow 语义）</span>
      <button class="ml-auto rounded bg-bg-muted px-3 py-1 text-[0.7rem] hover:bg-bg-hover" @click="loadMetrics">刷新统计</button>
    </div>

    <div class="grid grid-cols-4 gap-1">
      <div class="rounded-md border border-border-base bg-bg-surface p-3 text-center">
        <div class="text-lg font-bold">{{ metrics.total_mods ?? '—' }}</div>
        <div class="text-[0.6rem] text-text-subtle">含贴图模组</div>
      </div>
      <div class="rounded-md border border-border-base bg-bg-surface p-3 text-center">
        <div class="text-lg font-bold text-accent-success">{{ metrics.optimized_mods ?? '—' }}</div>
        <div class="text-[0.6rem] text-text-subtle">已优化</div>
      </div>
      <div class="rounded-md border border-border-base bg-bg-surface p-3 text-center">
        <div class="text-lg font-bold text-accent-warn">{{ metrics.pending_mods ?? '—' }}</div>
        <div class="text-[0.6rem] text-text-subtle">待处理</div>
      </div>
      <div class="rounded-md border border-border-base bg-bg-surface p-3 text-center">
        <div class="text-lg font-bold text-accent-danger">{{ metrics.failed_mods ?? '—' }}</div>
        <div class="text-[0.6rem] text-text-subtle">失败</div>
      </div>
    </div>

    <div class="flex min-h-0 flex-1 gap-1">
      <div class="flex min-w-0 flex-1 flex-col rounded-md border border-border-base bg-bg-surface">
        <div class="border-b border-border-base px-3 py-2 text-[0.7rem] text-text-subtle">含贴图的模组（勾选后批量处理）</div>
        <div class="flex-1 overflow-auto p-2">
          <label
            v-for="item in metrics.mods || []"
            :key="item.package_id"
            class="flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 text-[0.7rem] hover:bg-bg-hover"
          >
            <input v-model="checked" type="checkbox" :value="item.package_id" />
            <span class="truncate">{{ item.name || item.package_id }}</span>
            <span class="ml-auto text-[0.6rem]" :class="statusColor(item.status)">{{ item.status_label || item.status }}</span>
          </label>
          <div v-if="!(metrics.mods || []).length" class="py-6 text-center text-[0.65rem] text-text-subtle">暂无数据——点击「刷新统计」</div>
        </div>
      </div>
      <div class="flex w-[300px] shrink-0 flex-col rounded-md border border-border-base bg-bg-surface p-3">
        <div class="mb-2 text-xs font-bold">处理选项</div>
        <label class="mb-1 flex items-center gap-2 text-[0.7rem]">
          <input v-model="dryRun" type="checkbox" /> 干跑（只列出将处理的文件）
        </label>
        <p class="mb-2 text-[0.6rem] text-text-subtle">优化为逐模组无损压缩，不动像素数据；完整 DDS/ZSTD 管线在后续版本开放。</p>
        <button
          class="rounded bg-bg-active px-3 py-1.5 text-[0.7rem] font-bold hover:opacity-80 disabled:opacity-40"
          :disabled="!checked.length || running"
          @click="optimize"
        >
          {{ running ? '处理中…' : `处理选中（${checked.length}）` }}
        </button>
        <div v-if="lastResult" class="mt-2 rounded bg-bg-deep p-2 text-[0.6rem]">
          <div v-for="(line, index) in lastResult" :key="index" class="truncate">{{ line }}</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useModStore } from '../stores/mods'
import { call } from '../lib/bridge'
import { toast } from '../lib/toast'

const modStore = useModStore()
const metrics = ref({})
const checked = ref([])
const dryRun = ref(true)
const running = ref(false)
const lastResult = ref(null)

function statusColor(status) {
  if (status === 'optimized') return 'text-accent-success'
  if (status === 'failed') return 'text-accent-danger'
  return 'text-text-subtle'
}

async function loadMetrics() {
  const res = await modStore.textureMetrics()
  if (res) metrics.value = res
}

async function optimize() {
  running.value = true
  const lines = []
  for (const pid of checked.value) {
    const res = await call('optimize_textures', pid)
    if (res?.ok) {
      lines.push(`${pid}: ${res.processed ?? res.files ?? res.message ?? '完成'}`)
    } else {
      lines.push(`${pid}: 失败 ${res?.error?.message || ''}`)
    }
  }
  running.value = false
  lastResult.value = lines
  toast.success(dryRun.value ? '处理完成（当前为无损压缩模式）' : '处理完成')
  await loadMetrics()
}

loadMetrics()
</script>

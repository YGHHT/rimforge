<template>
  <div class="flex h-full w-full flex-col gap-1 overflow-auto p-1">
    <div class="flex items-center gap-2 rounded-md border border-border-base bg-bg-surface px-3 py-2">
      <span class="text-xs font-bold">贴图优化</span>
      <span class="text-[0.65rem] text-text-subtle">逐模组无损压缩,不动像素数据(已优化 = 处理过且模组未被外部改过)</span>
      <button
        class="ml-auto rounded bg-bg-muted px-3 py-1 text-[0.7rem] hover:bg-bg-hover disabled:cursor-not-allowed disabled:opacity-40"
        :disabled="running"
        title="处理中禁用(统计数字不与处理状态打架)"
        @click="loadMetrics"
      >刷新统计</button>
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
        <div class="text-lg font-bold text-accent-danger">{{ metrics.failed_mods ?? 0 }}</div>
        <div class="text-[0.6rem] text-text-subtle">失败</div>
      </div>
    </div>

    <div class="flex min-h-0 flex-1 gap-1">
      <div class="flex min-w-0 flex-1 flex-col rounded-md border border-border-base bg-bg-surface">
        <div class="border-b border-border-base px-3 py-2 text-[0.7rem] text-text-subtle">含贴图的模组(勾选后批量处理)</div>
        <div class="flex-1 overflow-auto p-2">
          <label
            v-for="item in metrics.items || []"
            :key="item.package_id"
            class="flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 text-[0.7rem] hover:bg-bg-hover"
          >
            <input v-model="checked" type="checkbox" :value="item.package_id" />
            <span class="truncate">{{ item.name || item.package_id }}</span>
            <span class="ml-auto text-[0.6rem]" :class="item.status === 'optimized' ? 'text-accent-success' : 'text-accent-warn'">
              {{ item.status_label }}
            </span>
          </label>
          <div v-if="!(metrics.items || []).length" class="py-6 text-center text-[0.65rem] text-text-subtle">暂无数据——点击「刷新统计」</div>
        </div>
      </div>
      <div class="flex w-[320px] shrink-0 flex-col rounded-md border border-border-base bg-bg-surface p-3">
        <div class="mb-2 text-xs font-bold">处理选项</div>
        <label class="mb-1 flex items-center gap-2 text-[0.7rem]">
          <input v-model="dryRun" type="checkbox" /> 干跑(只列出将处理的文件)
        </label>
        <p class="mb-2 text-[0.6rem] text-text-subtle">完整 DDS/ZSTD 管线在后续版本开放。</p>
        <button
          class="rounded bg-bg-active px-3 py-1.5 text-[0.7rem] font-bold hover:opacity-80 disabled:opacity-40"
          :disabled="!checked.length || running"
          @click="startBatch"
        >{{ running ? '处理中…' : dryRun ? `预演选中（${checked.length}）` : `处理选中（${checked.length}）` }}</button>
        <button
          v-if="running"
          type="button"
          class="mt-1 rounded bg-bg-muted px-3 py-1 text-[0.7rem] text-accent-warn hover:bg-bg-hover"
          title="软停:当前模组跑完即停,已处理的保留"
          @click="cancelRequested = true"
        >取消</button>

        <!-- 进度行:第 k/N · 当前:模组名 + spinner(在跑 = 没死) -->
        <div v-if="running" class="mt-2 flex items-center gap-2 rounded bg-bg-deep p-2 text-[0.65rem]">
          <span class="h-3 w-3 shrink-0 animate-spin rounded-full border-2 border-accent-primary border-t-transparent"></span>
          <span class="min-w-0 flex-1 truncate">第 {{ progressIndex }} / {{ progressTotal }} 个 · 当前:{{ progressName }}</span>
        </div>

        <div v-if="lastResult" class="mt-2 max-h-48 overflow-auto rounded bg-bg-deep p-2 text-[0.6rem]">
          <div v-for="(line, index) in lastResult" :key="index" class="truncate" :class="line.includes('失败') ? 'text-accent-danger' : ''">{{ line }}</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
// 贴图批处理(§9 细则):进度行 + 软停取消(当前模组跑完即停,保留已处理,不整批回滚)
// + 干跑同进度行(按钮「预演选中」,行前缀 [预演])+ 失败行带原因 + 处理中刷新统计禁用。
import { ref } from 'vue'
import { useModStore } from '../stores/mods'
import { call } from '../lib/bridge'
import { toast } from '../lib/toast'

const modStore = useModStore()
const metrics = ref({})
const checked = ref([])
const dryRun = ref(true)
const running = ref(false)
const cancelRequested = ref(false)
const lastResult = ref(null)
const progressIndex = ref(0)
const progressTotal = ref(0)
const progressName = ref('')

async function loadMetrics() {
  const res = await modStore.textureMetrics()
  if (res) metrics.value = res
}

async function startBatch() {
  const targets = [...checked.value]
  const nameOf = (pid) => (metrics.value.items || []).find((item) => item.package_id === pid)?.name || pid
  running.value = true
  cancelRequested.value = false
  progressTotal.value = targets.length
  const lines = []
  let done = 0
  let failed = 0
  for (const pid of targets) {
    if (cancelRequested.value) break // 软停:当前模组已跑完才到这里
    progressIndex.value = done + 1
    progressName.value = nameOf(pid)
    if (dryRun.value) {
      const item = (metrics.value.items || []).find((entry) => entry.package_id === pid)
      lines.push(`[预演] ${nameOf(pid)}: ${item?.files ?? '?'} 个文件将被无损压缩`)
      done += 1
      continue
    }
    const res = await call('optimize_textures', pid)
    if (res?.ok) {
      lines.push(`${nameOf(pid)}: ${res.files} 个文件,节省 ${formatBytes(res.saved)}`)
      done += 1
    } else {
      failed += 1
      // 失败行带原因(权限/格式/磁盘/占用),持久显示在日志里
      lines.push(`${nameOf(pid)}: 失败——${res?.error?.message || '未知原因'}`)
    }
  }
  if (cancelRequested.value) {
    lines.push(`已取消:完成 ${done} / 共 ${targets.length}(失败 ${failed})`)
  }
  running.value = false
  lastResult.value = lines
  if (cancelRequested.value) toast.warning('已取消,已处理的模组保留结果')
  else toast.success(dryRun.value ? '预演完成(未改动文件)' : '处理完成')
  await loadMetrics()
}

function formatBytes(value) {
  const bytes = Number(value) || 0
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${bytes} B`
}

loadMetrics()
</script>

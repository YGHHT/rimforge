<template>
  <div class="flex h-full w-full flex-col gap-1">
    <div class="flex flex-1 min-h-0 gap-1">
      <!-- 左：库矩阵 -->
      <div class="flex min-w-0 flex-1 flex-col rounded-md border border-border-base bg-bg-surface">
        <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
          <span class="text-xs font-bold">库矩阵</span>
          <span class="text-[0.65rem] text-text-subtle">{{ modStore.activeMods.length + modStore.inactiveMods.length }} 个模组</span>
          <button class="ml-auto rounded px-2 py-0.5 text-[0.65rem] text-text-subtle hover:bg-bg-hover" @click="refresh">刷新</button>
        </div>
        <div class="flex-1 overflow-auto p-2">
          <div class="grid grid-cols-2 gap-2 lg:grid-cols-4">
            <div v-for="column in columns" :key="column.key" class="rounded-md border border-border-base/60 bg-bg-deep/40">
              <div class="border-b border-border-base/60 px-2 py-1.5 text-[0.7rem] font-bold">{{ column.label }}</div>
              <div class="flex max-h-[52vh] flex-col gap-1 overflow-auto p-1.5">
                <div
                  v-for="mod in column.mods.slice(0, 60)"
                  :key="mod.packageId"
                  class="flex cursor-pointer items-center gap-2 rounded border border-border-base/40 bg-bg-surface p-1.5 hover:bg-bg-hover"
                  :title="mod.packageId"
                  @click="selected = mod"
                >
                  <img
                    v-if="modStore.thumbnails[mod.packageId]"
                    :src="modStore.thumbnails[mod.packageId]"
                    class="h-8 w-8 rounded object-cover"
                    loading="lazy"
                  />
                  <div v-else class="flex h-8 w-8 items-center justify-center rounded bg-bg-muted text-[0.6rem] text-text-subtle">
                    {{ (mod.name || '?').slice(0, 2) }}
                  </div>
                  <div class="min-w-0">
                    <div class="truncate text-[0.7rem]">{{ mod.name || mod.packageId }}</div>
                    <div class="truncate text-[0.6rem] text-text-subtle">{{ mod.version || '未知版本' }}</div>
                  </div>
                </div>
                <div v-if="!column.mods.length" class="px-2 py-3 text-center text-[0.65rem] text-text-subtle">空</div>
              </div>
            </div>
          </div>
        </div>
      </div>
      <!-- 右：时间线 + 统计 -->
      <div class="flex w-[340px] shrink-0 flex-col gap-1">
        <div class="rounded-md border border-border-base bg-bg-surface p-3">
          <div class="mb-2 text-xs font-bold">概览</div>
          <div class="grid grid-cols-2 gap-2 text-center">
            <div class="rounded bg-bg-muted p-2">
              <div class="text-lg font-bold">{{ summary.total_mods ?? 0 }}</div>
              <div class="text-[0.6rem] text-text-subtle">已安装</div>
            </div>
            <div class="rounded bg-bg-muted p-2">
              <div class="text-lg font-bold">{{ summary.active_count ?? 0 }}</div>
              <div class="text-[0.6rem] text-text-subtle">启用中</div>
            </div>
            <div class="rounded bg-bg-muted p-2">
              <div class="text-lg font-bold text-amber-400">{{ summary.broken_count ?? 0 }}</div>
              <div class="text-[0.6rem] text-text-subtle">无法解析</div>
            </div>
            <div class="cursor-pointer rounded bg-bg-muted p-2 hover:bg-bg-hover" @click="ui.navigate('diagnostics')">
              <div class="text-lg font-bold text-red-400">{{ errorEvents }}</div>
              <div class="text-[0.6rem] text-text-subtle">14天错误事件</div>
            </div>
          </div>
          <div class="mt-2 flex flex-wrap gap-1">
            <span v-for="(count, source) in summary.by_source || {}" :key="source" class="rounded bg-bg-active px-1.5 py-0.5 text-[0.6rem]">
              {{ source }}: {{ count }}
            </span>
          </div>
        </div>
        <div class="flex min-h-0 flex-1 flex-col rounded-md border border-border-base bg-bg-surface">
          <div class="border-b border-border-base px-3 py-2 text-xs font-bold">时间线（快照）</div>
          <div class="flex-1 overflow-auto p-2">
            <div
              v-for="snapshot in summary.recent_snapshots || []"
              :key="snapshot.snapshot_id"
              class="mb-1 rounded border border-border-base/50 p-2 text-[0.65rem]"
            >
              <div class="flex items-center gap-1">
                <span class="font-bold">{{ snapshot.reason || '快照' }}</span>
                <span class="ml-auto text-text-subtle">{{ snapshot.created_at }}</span>
              </div>
              <div class="mt-1 flex gap-1">
                <button class="rounded bg-bg-muted px-1.5 py-0.5 hover:bg-bg-hover" @click="restore(snapshot.snapshot_id)">恢复</button>
                <span class="text-text-subtle">{{ snapshot.source || '' }}</span>
              </div>
            </div>
            <div v-if="!(summary.recent_snapshots || []).length" class="py-4 text-center text-[0.65rem] text-text-subtle">暂无快照</div>
          </div>
        </div>
      </div>
    </div>
    <!-- 底部：选中详情条 -->
    <div v-if="selected" class="flex items-center gap-3 rounded-md border border-border-base bg-bg-surface px-3 py-2 text-xs">
      <span class="font-bold">{{ selected.name }}</span>
      <span class="text-text-subtle">{{ selected.packageId }}</span>
      <span class="text-text-subtle">{{ selected.author }}</span>
      <button class="ml-auto rounded bg-bg-muted px-2 py-1 hover:bg-bg-hover" @click="ui.navigate('inventory')">在模组页查看</button>
      <button class="rounded bg-bg-muted px-2 py-1 hover:bg-bg-hover" @click="selected = null">关闭</button>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'

const modStore = useModStore()
const ui = useUiStore()
const selected = ref(null)
const summary = computed(() => modStore.workspaceSummary || {})
const errorEvents = computed(() => summary.value.error_history?.events ?? 0)

const columns = computed(() => {
  const pool = new Map()
  for (const mod of modStore.activeMods) pool.set(mod.packageId, mod)
  for (const mod of modStore.inactiveMods) pool.set(mod.packageId, mod)
  const all = [...pool.values()]
  const group = (key) => all.filter((mod) => (mod.source || 'local') === key)
  return [
    { key: 'local', label: '本地 Mods', mods: group('local') },
    { key: 'workshop', label: '创意工坊', mods: group('workshop') },
    { key: 'core', label: '核心/DLC', mods: group('core') },
    { key: 'other', label: '其他', mods: group('self').concat(all.filter((m) => !['local', 'workshop', 'core', 'self'].includes(m.source || 'local'))) },
  ]
})

async function refresh() {
  await modStore.loadWorkspaceSummary()
  await modStore.loadThumbnails()
  await modStore.loadSnapshots()
}

async function restore(id) {
  await modStore.restoreSnapshot(id)
  await refresh()
}

onMounted(refresh)
</script>

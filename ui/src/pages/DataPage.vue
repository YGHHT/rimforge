<template>
  <div class="flex h-full w-full flex-col rounded-md border border-border-base bg-bg-surface">
    <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
      <span class="text-xs font-bold text-text-dim">快照</span>
      <span class="text-[0.65rem] text-text-subtle">保存排序时自动创建，恢复前会先备份当前状态</span>
      <div class="ml-auto flex gap-1">
        <button
          type="button"
          class="rounded-md bg-bg-muted px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
          @click="ui.navigate('transfer')"
        >导入导出 →</button>
        <button
          type="button"
          class="rounded-md bg-bg-muted px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
          @click="modStore.loadSnapshots()"
        >刷新</button>
      </div>
    </div>

    <div class="flex-1 overflow-y-auto p-2">
      <p v-if="!modStore.snapshots.length" class="p-4 text-center text-xs text-text-subtle">
        暂无快照。每次保存排序都会自动创建一份，可随时回滚。
      </p>
      <template v-for="group in groupedSnapshots" :key="group.label">
        <p class="mb-1 mt-2 px-1 text-[0.65rem] font-bold text-text-subtle">{{ group.label }}（{{ group.items.length }}）</p>
        <div
          v-for="snapshot in group.items"
          :key="snapshot.snapshot_id"
          class="mb-1.5 flex items-center gap-2 rounded-md border border-border-base bg-bg-muted px-3 py-2"
        >
          <div class="min-w-0 flex-1">
            <p class="truncate font-mono text-[0.65rem] text-text-main">{{ snapshot.snapshot_id }}</p>
            <p class="text-[0.6rem] text-text-subtle">
              {{ formatTime(snapshot.created_at) }} · {{ snapshot.reason || '快照' }} · 来源 {{ snapshot.source || '—' }} · {{ snapshot.active_ids?.length || 0 }} 项
            </p>
            <p v-if="snapshot.file" class="truncate font-mono text-[0.6rem] text-text-subtle">{{ snapshot.file }}</p>
          </div>
          <button
            type="button"
            class="rounded-md bg-bg-inset px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
            title="复制该快照的 packageId 清单"
            @click="copyOrder(snapshot)"
          >复制清单</button>
          <button
            type="button"
            class="rounded-md bg-bg-inset px-2 py-1 text-[0.65rem] font-bold text-accent-warn hover:bg-accent-warn/15"
            @click="restore(snapshot)"
          >恢复</button>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'
import { toast } from '../lib/toast'
import { confirmRestoreSnapshot } from '../lib/snapshots'

const modStore = useModStore()
const ui = useUiStore()
onMounted(() => modStore.loadSnapshots())

async function restore(snapshot) {
  const done = await confirmRestoreSnapshot(snapshot.snapshot_id)
  if (done) await modStore.loadSnapshots()
}

async function copyOrder(snapshot) {
  const ids = snapshot.active_ids || []
  if (!ids.length) {
    toast.warning('该快照没有模组清单')
    return
  }
  try {
    await navigator.clipboard.writeText(ids.join('\n'))
    toast.success(`已复制 ${ids.length} 行 packageId`)
  } catch {
    toast.error('剪贴板不可用')
  }
}

const groupedSnapshots = computed(() => {
  const groups = [
    { label: '今天', items: [] },
    { label: '更早', items: [] },
  ]
  const today = new Date().toDateString()
  for (const snapshot of modStore.snapshots) {
    const date = new Date(snapshot.created_at)
    if (!Number.isNaN(date.getTime()) && date.toDateString() === today) groups[0].items.push(snapshot)
    else groups[1].items.push(snapshot)
  }
  return groups.filter((group) => group.items.length)
})

function formatTime(value) {
  const date = new Date(value)
  if (!value || Number.isNaN(date.getTime())) return value || '—'
  return date.toLocaleString()
}
</script>

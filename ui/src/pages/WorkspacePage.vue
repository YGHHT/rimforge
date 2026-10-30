<template>
  <div class="flex h-full w-full flex-col gap-1 overflow-auto p-1">
    <div class="flex items-center gap-2 rounded-md border border-border-base bg-bg-surface px-3 py-2">
      <span class="text-xs font-bold">工作台</span>
      <span class="text-[0.65rem] text-text-subtle">概览与最近快照。模组列表在模组页，恢复在快照页</span>
      <div class="ml-auto flex gap-1">
        <button class="rounded bg-bg-muted px-2 py-1 text-[0.65rem] hover:bg-bg-hover" @click="ui.navigate('inventory')">模组页</button>
        <button class="rounded bg-bg-muted px-2 py-1 text-[0.65rem] hover:bg-bg-hover" @click="ui.navigate('sorting')">排序页</button>
        <button class="rounded bg-bg-muted px-2 py-1 text-[0.65rem] hover:bg-bg-hover" @click="refresh">刷新</button>
      </div>
    </div>

    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="mb-2 text-xs font-bold">概览</div>
      <div class="grid grid-cols-2 gap-2 text-center lg:grid-cols-4">
        <div class="rounded bg-bg-muted p-2">
          <div class="text-lg font-bold">{{ summary.total_mods ?? 0 }}</div>
          <div class="text-[0.6rem] text-text-subtle">已安装</div>
        </div>
        <div class="rounded bg-bg-muted p-2">
          <div class="text-lg font-bold">{{ summary.active_count ?? 0 }}</div>
          <div class="text-[0.6rem] text-text-subtle">启用中</div>
        </div>
        <div class="rounded bg-bg-muted p-2">
          <div class="text-lg font-bold text-accent-warn">{{ summary.broken_count ?? 0 }}</div>
          <div class="text-[0.6rem] text-text-subtle">无法解析</div>
        </div>
        <div class="cursor-pointer rounded bg-bg-muted p-2 hover:bg-bg-hover" @click="ui.navigate('diagnostics')">
          <div class="text-lg font-bold text-accent-danger">{{ errorEvents }}</div>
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
      <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
        <span class="text-xs font-bold">最近快照</span>
        <button class="ml-auto rounded bg-bg-muted px-2 py-0.5 text-[0.65rem] hover:bg-bg-hover" @click="ui.navigate('sorting')">全部快照 →</button>
      </div>
      <div class="flex-1 overflow-auto p-2">
        <div
          v-for="snapshot in summary.recent_snapshots || []"
          :key="snapshot.snapshot_id"
          class="mb-1 flex items-center gap-2 rounded border border-border-base/50 p-2 text-[0.65rem]"
        >
          <span class="font-bold">{{ snapshot.reason || '快照' }}</span>
          <span class="text-text-subtle">{{ snapshot.source || '' }}</span>
          <span class="ml-auto text-text-subtle">{{ snapshot.created_at }}</span>
        </div>
        <div v-if="!(summary.recent_snapshots || []).length" class="py-4 text-center text-[0.65rem] text-text-subtle">暂无快照</div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'

const modStore = useModStore()
const ui = useUiStore()
const summary = computed(() => modStore.workspaceSummary || {})
const errorEvents = computed(() => summary.value.error_history?.events ?? 0)

async function refresh() {
  await modStore.loadWorkspaceSummary()
}

onMounted(refresh)
</script>

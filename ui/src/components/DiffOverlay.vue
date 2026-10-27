<template>
  <div v-if="open" class="fixed inset-0 z-40 flex items-center justify-center bg-black/50" @click.self="close">
    <div class="flex max-h-[70vh] w-[560px] flex-col rounded-md border border-border-strong bg-bg-elevated shadow-2xl">
      <div class="flex items-center border-b border-border-base px-4 py-2.5">
        <span class="text-sm font-bold text-text-main">与上次保存的差异</span>
        <span class="ml-auto text-[0.65rem] text-text-subtle">Ctrl+D 呼出 · Esc 关闭</span>
      </div>
      <div class="flex-1 overflow-y-auto p-3 text-xs">
        <p v-if="!hasChanges" class="p-4 text-center text-text-subtle">当前顺序与上次保存完全一致。</p>
        <template v-else>
          <p v-if="additions.length" class="mb-1 mt-1 text-[0.65rem] font-bold text-accent-success">新增（{{ additions.length }}）</p>
          <div v-for="pid in additions" :key="`a-${pid}`" class="mb-1 rounded-md border border-accent-success/30 bg-accent-success/5 px-2 py-1.5">
            <span class="text-accent-success">＋</span> {{ nameOf(pid) }}
            <span class="ml-1 font-mono text-[0.6rem] text-text-subtle">{{ pid }}</span>
          </div>
          <p v-if="removals.length" class="mb-1 mt-2 text-[0.65rem] font-bold text-accent-danger">移除（{{ removals.length }}）</p>
          <div v-for="pid in removals" :key="`r-${pid}`" class="mb-1 rounded-md border border-accent-danger/30 bg-accent-danger/5 px-2 py-1.5">
            <span class="text-accent-danger">－</span> {{ nameOf(pid) }}
            <span class="ml-1 font-mono text-[0.6rem] text-text-subtle">{{ pid }}</span>
          </div>
          <p v-if="moves.length" class="mb-1 mt-2 text-[0.65rem] font-bold text-accent-warn">位置变化（{{ moves.length }}）</p>
          <div v-for="move in moves" :key="`m-${move.pid}`" class="mb-1 flex items-center gap-2 rounded-md border border-border-base bg-bg-muted px-2 py-1.5">
            <span class="min-w-0 flex-1 truncate">{{ nameOf(move.pid) }}</span>
            <span class="font-mono text-[0.6rem] text-text-subtle">#{{ move.savedIndex + 1 }}</span>
            <span :class="move.delta > 0 ? 'text-accent-warn' : 'text-accent-cool'">
              {{ move.delta > 0 ? '↓' : '↑' }} {{ Math.abs(move.delta) }}
            </span>
            <span class="font-mono text-[0.6rem] text-text-subtle">#{{ move.currentIndex + 1 }}</span>
          </div>
        </template>
      </div>
      <div class="flex items-center border-t border-border-base px-4 py-2">
        <span class="text-[0.65rem] text-text-subtle">保存前请确认差异符合预期；保存会自动快照。</span>
        <button type="button" class="ml-auto rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main" @click="close">关闭</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useModStore } from '../stores/mods'

const props = defineProps({ open: { type: Boolean, default: false } })
const emit = defineEmits(['update:open'])
const modStore = useModStore()

function close() {
  emit('update:open', false)
}

const additions = computed(() => {
  const saved = new Set(modStore.lastLoadedIds)
  return modStore.activeIds.filter((pid) => !saved.has(pid))
})

const removals = computed(() => {
  const current = new Set(modStore.activeIds)
  return modStore.lastLoadedIds.filter((pid) => !current.has(pid))
})

const moves = computed(() => {
  const savedIndex = new Map(modStore.lastLoadedIds.map((pid, index) => [pid, index]))
  const moves = []
  modStore.activeIds.forEach((pid, currentIndex) => {
    const saved = savedIndex.get(pid)
    if (saved !== undefined && saved !== currentIndex) {
      moves.push({ pid, savedIndex: saved, currentIndex, delta: currentIndex - saved })
    }
  })
  return moves
})

const hasChanges = computed(() => additions.value.length + removals.value.length + moves.value.length > 0)

function nameOf(pid) {
  return modStore.modNameMap[pid] || pid
}

defineExpose({ close })
</script>

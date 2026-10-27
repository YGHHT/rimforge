<template>
  <footer class="m-1 flex h-7 shrink-0 items-center gap-4 rounded-md border border-border-base bg-bg-surface px-3 text-[0.65rem] text-text-dim">
    <span>{{ t('footer.taskQueue') }} · {{ t('common.idle') }}</span>
    <button type="button" class="hover:text-text-main" @click="ui.navigate('sorting')">
      {{ modStore.isScanning ? t('common.scanning') : t('footer.scanReady') }}
    </button>
    <span>{{ t('footer.gameNotRunning') }}</span>

    <button
      type="button"
      class="ml-auto flex items-center gap-1 hover:text-text-main"
      title="MCP 运行状态（点击打开 MCP 设置）"
      @click="openMcp"
    >
      <span class="inline-block size-2 rounded-full" :class="mcpRunning ? 'bg-accent-success animate-pulse' : 'bg-text-disabled'"></span>
      MCP {{ mcpRunning ? `127.0.0.1:${mcpPort}` : t('footer.mcpNotStarted') }}
    </button>
    <span class="text-text-subtle">{{ t('footer.shortcuts') }}</span>
  </footer>
</template>

<script setup>
import { computed, inject, onBeforeUnmount, onMounted } from 'vue'
import { useUiStore } from '../stores/ui'
import { useModStore } from '../stores/mods'

const ui = useUiStore()
const modStore = useModStore()
const t = inject('t', (k) => k)

// 真实数据源与顶栏/设置 MCP 标签一致（modStore.mcp），并轻量轮询保持准确
const mcpRunning = computed(() => !!modStore.mcp?.running)
const mcpPort = computed(() => modStore.mcp?.port || 18971)

let pollTimer = null
onMounted(() => {
  void modStore.mcpRefreshStatus()
  pollTimer = setInterval(() => void modStore.mcpRefreshStatus(), 5000)
})
onBeforeUnmount(() => {
  if (pollTimer) clearInterval(pollTimer)
})

function openMcp() {
  ui.settingsTab = 'mcp'
  ui.navigate('settings')
}
</script>

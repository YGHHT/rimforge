<template>
  <footer class="flex h-7 shrink-0 items-center gap-4 rounded-md border border-border-base bg-bg-surface px-3 text-[0.65rem] text-text-dim">
    <span class="flex items-center gap-1"> {{ t('任务队列 ·') }} <span :class="activityClass">{{ activityLabel }}</span>
    </span>
    <button type="button" class="flex items-center gap-1 hover:text-text-main" @click="ui.navigate('sorting')">
      <AppIcon name="scan" :size="11" />
      {{ modStore.isScanning ? t('common.scanning') : t('footer.scanReady') }}
    </button>
    <span class="flex items-center gap-1" :class="system.game_running ? 'text-accent-success' : ''">
      <AppIcon name="play" :size="10" />
      <span :title="system.game_version ? t('游戏版本 {n0}（读取自当前环境的 ModsConfig.xml）', { n0: system.game_version }) : ''"> {{ t('游戏') }}{{ system.game_version ? ` ${system.game_version}` : '' }} · {{ system.game_running ? t('运行中') : t('未运行') }}
      </span>
    </span>

    <button
      type="button"
      class="ml-auto flex items-center gap-1 hover:text-text-main"
      :title="t('MCP 状态：HTTP {n0}；stdio {n1} 个客户端（点击打开 MCP 设置）', { n0: mcpRunning ? t('运行中') : t('未启动'), n1: stdioClients.length })"
      @click="openMcp"
    >
      <span class="inline-block size-2 rounded-full" :class="mcpConnected ? 'bg-accent-success animate-pulse' : 'bg-text-disabled'"></span>
      MCP {{ mcpLabel }}
    </button>
    <span class="text-text-subtle">{{ t('footer.shortcuts') }}</span>
  </footer>
</template>

<script setup>
import { computed, inject, onBeforeUnmount, onMounted, ref } from 'vue'
import { useUiStore } from '../stores/ui'
import { useModStore } from '../stores/mods'
import { call } from '../lib/bridge'
import AppIcon from './AppIcon.vue'

const ui = useUiStore()
const modStore = useModStore()
const t = inject('t', (k) => k)

// 真实后台状态:游戏进程(tasklist) + 任务队列活动(扫描/贴图管线) + 游戏版本,5 秒轮询
const system = ref({ game_running: false, activity: 'idle', game_version: '' })

const ACTIVITY_TEXT = { scanning: t('扫描中'), texture: t('贴图生成中'), idle: t('空闲') }
const activityLabel = computed(() => ACTIVITY_TEXT[system.value.activity] || t('空闲'))
const activityClass = computed(() =>
  system.value.activity === 'idle' ? 'text-text-subtle' : 'text-accent-warn font-bold'
)

async function refreshSystem() {
  const res = await call('system_status')
  if (res?.ok) {
    system.value = {
      game_running: !!res.game_running,
      activity: res.activity,
      // 版本读取失败(未扫描/环境缺失)时保留旧值,避免页脚数字闪烁
      game_version: res.game_version || system.value.game_version,
    }
  }
}

// 真实数据源与顶栏/设置 MCP 标签一致（modStore.mcp），并轻量轮询保持准确
const mcpRunning = computed(() => !!modStore.mcp?.running)
const mcpPort = computed(() => modStore.mcp?.port || 18971)
const stdioClients = computed(() => modStore.mcp?.stdio_clients || [])
const mcpConnected = computed(() => mcpRunning.value || stdioClients.value.length > 0)
const mcpLabel = computed(() => {
  if (mcpRunning.value) return `127.0.0.1:${mcpPort.value}`
  const count = stdioClients.value.length
  if (count > 0) return t('已连接 · stdio ×{n0}', { n0: count })
  return t('footer.mcpNotStarted')
})

let pollTimer = null
let systemTimer = null
onMounted(() => {
  void modStore.mcpRefreshStatus()
  void refreshSystem()
  pollTimer = setInterval(() => void modStore.mcpRefreshStatus(), 5000)
  systemTimer = setInterval(() => void refreshSystem(), 5000)
})
onBeforeUnmount(() => {
  if (pollTimer) clearInterval(pollTimer)
  if (systemTimer) clearInterval(systemTimer)
})

function openMcp() {
  ui.settingsTab = 'mcp'
  ui.navigate('settings')
}
</script>

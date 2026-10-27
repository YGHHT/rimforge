<template>
  <div class="flex h-full w-full flex-col gap-1 overflow-auto p-1">
    <div class="rounded-md border border-border-base bg-bg-surface p-4">
      <div class="text-sm font-bold">RimForge 快速上手</div>
      <p class="mt-1 text-[0.7rem] text-text-subtle">RimWorld 模组管理器，MCP 为一等公民——外部 AI 通过工具直接读写模组状态。</p>
    </div>

    <div class="grid grid-cols-2 gap-1">
      <div v-for="(card, index) in cards" :key="card.title" class="rounded-md border border-border-base bg-bg-surface p-3">
        <div class="flex items-center gap-2">
          <span class="flex h-5 w-5 items-center justify-center rounded-full bg-bg-active text-[0.6rem] font-bold">{{ index + 1 }}</span>
          <span class="text-xs font-bold">{{ card.title }}</span>
        </div>
        <p class="mt-1.5 text-[0.65rem] text-text-subtle">{{ card.body }}</p>
        <button
          v-if="card.action"
          class="mt-2 rounded bg-bg-muted px-2 py-1 text-[0.65rem] hover:bg-bg-hover"
          @click="go(card)"
        >
          {{ card.actionLabel }}
        </button>
      </div>
    </div>

    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="text-xs font-bold">快捷键</div>
      <div class="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 text-[0.65rem] text-text-subtle">
        <div><kbd class="rounded bg-bg-muted px-1">Ctrl+K</kbd> 命令面板</div>
        <div><kbd class="rounded bg-bg-muted px-1">Ctrl+S</kbd> 保存当前排序</div>
        <div><kbd class="rounded bg-bg-muted px-1">Ctrl+Z / Ctrl+Y</kbd> 撤销 / 重做</div>
        <div><kbd class="rounded bg-bg-muted px-1">Ctrl+D</kbd> 变更 diff</div>
        <div><kbd class="rounded bg-bg-muted px-1">F1</kbd> 帮助</div>
        <div><kbd class="rounded bg-bg-muted px-1">Ctrl+1..9</kbd> 页面跳转</div>
      </div>
    </div>

    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="text-xs font-bold">外部 AI 接入（MCP）</div>
      <pre class="mt-2 overflow-auto rounded bg-bg-deep p-2 text-[0.6rem]">{
  "mcpServers": {
    "rimforge": {
      "url": "http://127.0.0.1:18971/mcp",
      "headers": { "Authorization": "Bearer rfk_…" }
    }
  }
}</pre>
      <p class="mt-1.5 text-[0.65rem] text-text-subtle">在设置的 MCP 标签页签发配对 key 后填入；Claude Code 可直接 <code>claude mcp add rimforge -- rimforge serve-mcp</code>。</p>
    </div>
  </div>
</template>

<script setup>
import { useUiStore } from '../stores/ui'

const ui = useUiStore()

function go(card) {
  if (card.tab) ui.settingsTab = card.tab
  ui.navigate(card.action)
}

const cards = [
  { title: '检测游戏路径', body: '首次运行会自动定位 RimWorld 本体、配置与工坊目录；也可在设置页手动指定。', action: 'settings', actionLabel: '打开设置' },
  { title: '扫描模组', body: 'RimForge 在后台扫描本地与工坊模组，解析 About.xml 的依赖与排序规则。', action: 'inventory', actionLabel: '查看模组' },
  { title: '整理加载顺序', body: '在排序页拖拽调整，或用拓扑排序一键整理；保存前自动创建快照，可随时回滚。', action: 'sorting', actionLabel: '去排序' },
  { title: '连接外部 AI', body: '在设置的 MCP 标签页启动服务并签发配对 key，让 Claude 等助手读取报错并给出排序建议。', action: 'settings', tab: 'mcp', actionLabel: '打开 MCP 设置' },
]
</script>

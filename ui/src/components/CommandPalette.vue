<template>
  <div v-if="open" class="fixed inset-0 z-40 flex items-start justify-center bg-black/50 pt-24" @click.self="close">
    <div class="w-[520px] rounded-md border border-border-strong bg-bg-elevated shadow-2xl">
      <input
        ref="inputRef"
        v-model="query"
        type="text"
        placeholder="搜索页面与操作…"
        class="w-full border-b border-border-base bg-transparent px-4 py-3 text-sm text-text-main outline-none placeholder:text-text-subtle"
        @keydown="onKeydown"
      />
      <div class="max-h-80 overflow-y-auto p-1">
        <button
          v-for="(command, index) in filtered"
          :key="command.id"
          type="button"
          class="flex w-full items-center gap-2 rounded-md px-3 py-2 text-left text-xs"
          :class="index === cursor ? 'bg-accent-primary/15 text-text-main' : 'text-text-dim hover:bg-bg-hover'"
          @mouseenter="cursor = index"
          @click="run(command)"
        >
          <span class="rounded bg-bg-active px-1 text-[0.6rem] text-text-subtle">{{ command.category }}</span>
          <span class="min-w-0 flex-1 truncate">{{ command.label }}</span>
          <span v-if="command.hint" class="font-mono text-[0.6rem] text-text-subtle">{{ command.hint }}</span>
        </button>
        <p v-if="!filtered.length" class="p-4 text-center text-xs text-text-subtle">没有匹配的命令</p>
      </div>
      <div class="flex items-center gap-3 border-t border-border-base px-4 py-1.5 text-[0.6rem] text-text-subtle">
        <span>↑↓ 选择</span><span>Enter 执行</span><span>Esc 关闭</span>
        <span class="ml-auto">Ctrl+K 呼出</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { useUiStore, PAGES } from '../stores/ui'
import { useModStore } from '../stores/mods'
import { toast } from '../lib/toast'

const ui = useUiStore()
const modStore = useModStore()

const open = defineModel('open', { type: Boolean, default: false })
const query = ref('')
const cursor = ref(0)
const inputRef = ref(null)

watch(open, async (visible) => {
  if (visible) {
    query.value = ''
    cursor.value = 0
    await nextTick()
    inputRef.value?.focus()
  }
})

// 命令注册表：页面 + 高频操作。后续新功能在这里追加一条即可被面板搜到。
const commands = computed(() => {
  const list = PAGES.map((page, index) => ({
    id: `page:${page.id}`,
    category: '页面',
    label: `打开「${page.label}」`,
    hint: index < 9 ? `Ctrl+${index + 1}` : '',
    run: () => ui.navigate(page.id),
  }))
  list.push(
    {
      id: 'action:auto-sort',
      category: '排序',
      label: '自动排序',
      hint: '',
      run: async () => {
        await modStore.autoSort()
        await modStore.loadIssues()
      },
    },
    {
      id: 'action:save',
      category: '排序',
      label: '保存排序（自动快照）',
      hint: 'Ctrl+S',
      run: () => modStore.applySort(),
    },
    {
      id: 'action:reset',
      category: '排序',
      label: '重置为上次保存的顺序',
      hint: '',
      run: () => modStore.resetOrder(),
    },
    {
      id: 'action:refresh-issues',
      category: '诊断',
      label: '重新检查问题',
      hint: '',
      run: () => modStore.loadIssues(),
    },
    {
      id: 'action:rules',
      category: '规则',
      label: '打开规则编辑器',
      hint: '',
      run: () => {
        ui.rulesOpen = true
      },
    },
    {
      id: 'action:instances',
      category: '设置',
      label: '打开「环境」设置（多 ModsConfig）',
      hint: '',
      run: () => {
        ui.settingsTab = 'instances'
        ui.navigate('settings')
      },
    },
    {
      id: 'action:rescan',
      category: '排序',
      label: '扫描模组目录与 ModsConfig',
      hint: '',
      run: () => modStore.rescan(),
    },
    {
      id: 'action:diff',
      category: '排序',
      label: '查看与上次保存的差异',
      hint: 'Ctrl+D',
      run: () => {
        ui.diffOpen = true
      },
    },
    {
      id: 'action:undo',
      category: '排序',
      label: '撤销上次改动',
      hint: 'Ctrl+Z',
      run: () => modStore.undo(),
    },
    {
      id: 'action:issues',
      category: '诊断',
      label: '查看冲突与问题',
      hint: '',
      run: () => {
        ui.issuesOpen = true
      },
    },
    {
      id: 'action:help',
      category: '帮助',
      label: '打开帮助与快速上手',
      hint: 'F1',
      run: () => {
        ui.helpOpen = true
      },
    },
    {
      id: 'nav:settings-mcp',
      category: '设置',
      label: '打开 MCP 设置',
      hint: '',
      run: () => {
        ui.settingsTab = 'mcp'
        ui.navigate('settings')
      },
    },
    {
      id: 'nav:settings-appearance',
      category: '设置',
      label: '打开外观设置（字号）',
      hint: '',
      run: () => {
        ui.settingsTab = 'appearance'
        ui.navigate('settings')
      },
    },
  )
  return list
})

const filtered = computed(() => {
  const normalized = query.value.trim().toLowerCase()
  if (!normalized) return commands.value
  return commands.value.filter((command) => command.label.toLowerCase().includes(normalized))
})

watch(filtered, (list) => {
  if (cursor.value >= list.length) cursor.value = 0
})

function onKeydown(event) {
  if (event.key === 'ArrowDown') {
    event.preventDefault()
    cursor.value = Math.min(cursor.value + 1, filtered.value.length - 1)
  } else if (event.key === 'ArrowUp') {
    event.preventDefault()
    cursor.value = Math.max(cursor.value - 1, 0)
  } else if (event.key === 'Enter') {
    event.preventDefault()
    const command = filtered.value[cursor.value]
    if (command) run(command)
  } else if (event.key === 'Escape') {
    close()
  }
}

function run(command) {
  close()
  Promise.resolve(command.run()).catch((error) => toast.error(`执行失败：${error?.message || error}`))
}

function close() {
  open.value = false
}
</script>

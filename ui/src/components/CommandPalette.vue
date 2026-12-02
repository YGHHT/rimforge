<template>
  <div v-if="open" class="fixed inset-0 z-40 flex items-start justify-center bg-black/50 pt-24" @click.self="close">
    <div class="w-[520px] rounded-md border border-border-strong bg-bg-elevated shadow-2xl">
      <input
        ref="inputRef"
        v-model="query"
        type="text"
        :placeholder="t('搜索页面与操作…')"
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
        <p v-if="!filtered.length" class="p-4 text-center text-xs text-text-subtle">{{ t('没有匹配的命令') }}</p>
      </div>
      <div class="flex items-center gap-3 border-t border-border-base px-4 py-1.5 text-[0.6rem] text-text-subtle">
        <span>{{ t('↑↓ 选择') }}</span><span>{{ t('Enter 执行') }}</span><span>{{ t('Esc 关闭') }}</span>
        <span class="ml-auto">{{ t('Ctrl+K 呼出') }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { inject, computed, nextTick, ref, watch } from 'vue'
import { useUiStore, PAGES } from '../stores/ui'
import { useModStore } from '../stores/mods'
import { toast } from '../lib/toast'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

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
    category: t('页面'),
    label: t('打开「{n0}」', { n0: t(page.label) }),
    hint: index < 9 ? `Ctrl+${index + 1}` : '',
    run: () => ui.navigate(page.id),
  }))
  list.push(
    {
      id: 'action:auto-sort',
      category: t('排序'),
      label: t('自动排序'),
      hint: '',
      run: async () => {
        await modStore.autoSort()
        await modStore.loadIssues()
      },
    },
    {
      id: 'action:save',
      category: t('排序'),
      label: t('保存排序（自动快照）'),
      hint: 'Ctrl+S',
      run: () => modStore.applySort(),
    },
    {
      id: 'action:reset',
      category: t('排序'),
      label: t('重置为上次保存的顺序'),
      hint: '',
      run: () => modStore.resetOrder(),
    },
    {
      id: 'action:refresh-issues',
      category: t('诊断'),
      label: t('重新检查问题'),
      hint: '',
      run: () => modStore.loadIssues(),
    },
    {
      id: 'action:rules',
      category: t('规则'),
      label: t('打开规则编辑器'),
      hint: '',
      run: () => {
        ui.navigate('sorting', { sidebarTab: 'rules' })
      },
    },
    {
      id: 'action:instances',
      category: t('设置'),
      label: t('打开「环境」设置（多 ModsConfig）'),
      hint: '',
      run: () => {
        ui.settingsTab = 'instances'
        ui.navigate('settings')
      },
    },
    {
      id: 'action:rescan',
      category: t('排序'),
      label: t('扫描模组目录与 ModsConfig'),
      hint: '',
      run: () => modStore.rescan(),
    },
    {
      id: 'action:diff',
      category: t('排序'),
      label: t('查看与上次保存的差异'),
      hint: 'Ctrl+D',
      run: () => {
        ui.diffOpen = true
      },
    },
    {
      id: 'action:undo',
      category: t('排序'),
      label: t('撤销上次改动'),
      hint: 'Ctrl+Z',
      run: () => modStore.undo(),
    },
    {
      id: 'action:issues',
      category: t('诊断'),
      label: t('查看冲突与问题'),
      hint: '',
      run: () => {
        ui.issuesOpen = true
      },
    },
    {
      id: 'action:help',
      category: t('帮助'),
      label: t('打开帮助与快速上手'),
      hint: 'F1',
      run: () => {
        ui.helpOpen = true
      },
    },
    {
      id: 'nav:settings-mcp',
      category: t('设置'),
      label: t('打开 MCP 设置'),
      hint: '',
      run: () => ui.navigate('settings', { tab: 'mcp' }),
    },
    {
      id: 'nav:settings-appearance',
      category: t('设置'),
      label: t('打开外观设置（字号）'),
      hint: '',
      run: () => ui.navigate('settings', { tab: 'appearance' }),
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
  Promise.resolve(command.run()).catch((error) => toast.error(t('执行失败：{n0}', { n0: error?.message || error })))
}

function close() {
  open.value = false
}
</script>

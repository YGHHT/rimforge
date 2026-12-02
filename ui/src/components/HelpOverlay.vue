<template>
  <div
    v-if="open"
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
    @click.self="close"
  >
    <section
      role="dialog"
      aria-modal="true"
      aria-labelledby="help-overlay-title"
      class="w-full max-w-md rounded-md border border-border-base bg-bg-surface p-4 shadow-xl"
    >
      <header class="mb-3 flex items-center gap-2">
        <h2 id="help-overlay-title" class="text-sm font-bold text-text-main">{{ t('快捷键') }}</h2>
        <button
          type="button"
          class="ml-auto rounded px-2 py-0.5 text-xs text-text-subtle hover:bg-bg-hover hover:text-text-main"
          @click="close"
        >{{ t('关闭（Esc）') }}</button>
      </header>
      <ul class="space-y-1.5">
        <li v-for="item in shortcuts" :key="item.keys" class="flex items-center gap-3 text-xs">
          <kbd class="w-40 shrink-0 rounded border border-border-base bg-bg-inset px-1.5 py-0.5 font-mono text-[0.65rem] text-text-dim">{{ item.keys }}</kbd>
          <span class="text-text-main">{{ item.desc }}</span>
        </li>
      </ul>
      <footer class="mt-4 flex justify-end">
        <button
          type="button"
          class="rounded bg-bg-active px-3 py-1.5 text-xs font-bold hover:opacity-80"
          @click="openGuide"
        >{{ t('打开引导页') }}</button>
      </footer>
    </section>
  </div>
</template>

<script setup>
import { inject, onBeforeUnmount, onMounted } from 'vue'
import { useUiStore } from '../stores/ui'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const props = defineProps({
  open: { type: Boolean, default: false },
})
const emit = defineEmits(['update:open'])
const ui = useUiStore()

// 与 App.vue 的 onKeydown 对齐，只列出已确认存在的快捷键
const shortcuts = [
  { keys: 'F1', desc: t('打开或关闭本帮助') },
  { keys: 'Ctrl+K', desc: t('打开命令面板') },
  { keys: 'Ctrl+1 … Ctrl+9', desc: t('切换到第 1 至 9 个页面') },
  { keys: 'Ctrl+S', desc: t('排序页：应用排序') },
  { keys: 'Ctrl+Z', desc: t('排序页：撤销') },
  { keys: 'Ctrl+Shift+Z / Ctrl+Y', desc: t('排序页：重做') },
  { keys: 'Ctrl+D', desc: t('排序页：打开差异对比') },
  { keys: t('Shift+点击 / Ctrl+点击'), desc: t('排序页/模组页：连选、点选') },
  { keys: 'Ctrl+A / Ctrl+I', desc: t('排序页/模组页：全选 / 反选当前列表') },
  { keys: '↑ / ↓ / Shift+↑↓', desc: t('排序页/模组页：移动焦点 / 扩展选择') },
  { keys: 'Esc', desc: t('关闭本帮助 / 清除列表选择') },
]

function close() {
  emit('update:open', false)
}

function openGuide() {
  ui.navigate('guide')
  close()
}

function onKeydown(event) {
  if (props.open && event.key === 'Escape') close()
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

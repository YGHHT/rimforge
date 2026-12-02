<template>
  <aside class="flex h-full w-[196px] shrink-0 flex-col gap-1 rounded-md border border-border-base bg-bg-surface">
    <!-- 品牌 -->
    <div class="flex h-12 shrink-0 items-center gap-1.5 px-3">
      <span class="text-sm font-bold tracking-tight"><span class="text-accent-primary">Rim</span>Forge</span>
      <span class="rounded bg-bg-muted px-1 font-mono text-[0.6rem] text-text-subtle">v{{ version }}</span>
    </div>

    <!-- 环境:点击就地弹出切换菜单,底部入口仍去设置页管理 -->
    <div class="relative z-20 px-2">
      <button
        type="button"
        :title="modStore.isLive ? t('header.envTooltipLive') : t('header.envTooltipDebug')"
        class="flex w-full items-center gap-1.5 rounded-md border border-border-base bg-bg-muted px-2 py-1.5 text-xs text-text-dim hover:bg-bg-hover hover:text-text-main"
        @click="envMenuOpen = !envMenuOpen"
      >
        <span class="inline-block size-1.5 shrink-0 rounded-full" :class="modStore.isLive ? 'bg-accent-success' : 'bg-accent-warn'"></span>
        <span class="min-w-0 flex-1 truncate text-left font-semibold">{{ envName }}</span>
        <AppIcon name="chevron" :size="12" class="text-text-subtle transition-transform" :class="envMenuOpen ? 'rotate-180' : ''" />
      </button>
      <!-- 下拉面板:实例就地切换(默认环境由后端一并返回);透明遮罩负责外点关闭 -->
      <div v-if="envMenuOpen" class="fixed inset-0 z-10" @click="envMenuOpen = false"></div>
      <div v-if="envMenuOpen" class="absolute inset-x-2 top-full z-20 mt-1 rounded-md border border-border-base bg-bg-surface p-1 shadow-lg">
        <button
          v-for="instance in modStore.instances"
          :key="instance.id"
          type="button"
          class="flex w-full items-center gap-1.5 rounded px-2 py-1.5 text-xs"
          :class="instance.id === modStore.activeInstanceId ? 'cursor-default font-semibold text-accent-primary' : 'text-text-dim hover:bg-bg-hover hover:text-text-main'"
          :title="instance.name"
          @click="pickEnv(instance.id)"
        >
          <span class="size-1.5 shrink-0 rounded-full" :class="instance.id === modStore.activeInstanceId ? 'bg-accent-success' : 'bg-transparent'"></span>
          <span class="min-w-0 flex-1 truncate text-left">{{ instance.name }}</span>
          <span v-if="instance.id === modStore.activeInstanceId" class="rounded bg-accent-primary/15 px-1 text-[0.6rem] font-bold text-accent-primary">{{ t('header.envInUse') }}</span>
        </button>
        <div v-if="!modStore.instances.length" class="px-2 py-1 text-[0.65rem] text-text-subtle">{{ t('header.envEmptyHint') }}</div>
        <div class="mt-1 border-t border-border-base pt-1">
          <button
            type="button"
            class="flex w-full items-center gap-1.5 rounded px-2 py-1.5 text-xs text-text-dim hover:bg-bg-hover hover:text-text-main"
            @click="openEnv"
          >
            <AppIcon name="settings" :size="12" />
            <span class="flex-1 truncate text-left">{{ t('header.envManage') }}</span>
            <AppIcon name="chevron-right" :size="11" class="text-text-subtle" />
          </button>
        </div>
      </div>
    </div>

    <!-- 导航 -->
    <nav class="flex-1 overflow-y-auto px-2 pb-2" :aria-label="t('主导航')">
      <div v-for="group in ui.navGroups" :key="group.id" class="mb-2">
        <p class="px-2 pb-1 pt-1.5 text-[0.6rem] font-bold uppercase tracking-[0.14em] text-text-disabled">
          {{ t(`nav.${group.id}`) }}
        </p>
        <button
          v-for="item in group.items"
          :key="item.id"
          :data-tour="`sidebar-${item.id}`"
          :data-explanation="t('侧栏导航:跳转到{n0}页(Ctrl+1..9 快捷)', { n0: t(`nav.${item.id}`) })"
          type="button"
          class="group relative flex w-full items-center gap-2 rounded-md px-2 py-[5px] text-xs font-medium"
          :title="shortcutOf[item.id] ? `${t(`nav.${item.id}`)} · ${shortcutOf[item.id]}` : t(`nav.${item.id}`)"
          :class="ui.activePage === item.id
            ? 'bg-accent-primary/12 font-semibold text-accent-primary'
            : 'text-text-dim hover:bg-bg-hover hover:text-text-main'"
          @click="ui.navigate(item.id)"
        >
          <span
            class="absolute inset-y-1 left-0 w-0.5 rounded-full"
            :class="ui.activePage === item.id ? 'bg-accent-primary' : 'bg-transparent'"
          ></span>
          <AppIcon :name="item.icon" :size="14" />
          <span class="truncate">{{ t(`nav.${item.id}`) }}</span>
        </button>
      </div>
    </nav>

    <!-- 底部：帮助 -->
    <div class="shrink-0 border-t border-border-base p-2">
      <button
        type="button"
        class="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-xs font-medium text-text-dim hover:bg-bg-hover hover:text-text-main"
        :title="t('header.helpTooltip')"
        @click="ui.helpOpen = true"
      >
        <AppIcon name="help" :size="14" />
        <span class="flex-1 truncate text-left">{{ t('nav.help') }}</span>
        <kbd class="rounded border border-border-base bg-bg-inset px-1 py-0.5 font-mono text-[0.55rem] text-text-subtle">F1</kbd>
      </button>
    </div>
  </aside>
</template>

<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { useUiStore, PAGES } from '../stores/ui'
import { useModStore } from '../stores/mods'
import AppIcon from './AppIcon.vue'

const ui = useUiStore()
const modStore = useModStore()
const t = inject('t', (k) => k)

const envMenuOpen = ref(false)

// 就地切换:立即收起菜单,加载/toast 由 store 的 switchInstance 负责
async function pickEnv(id) {
  if (id === modStore.activeInstanceId) {
    envMenuOpen.value = false
    return
  }
  envMenuOpen.value = false
  await modStore.switchInstance(id)
}

onMounted(() => void modStore.loadInstances())

const version = computed(() => modStore.meta?.version || '0.1.0')
const envName = computed(
  () => modStore.instances.find((item) => item.id === modStore.activeInstanceId)?.name || t('header.envDefault')
)

// App.vue 只响应 Ctrl+1..9，超出部分不显示快捷键提示
const shortcutOf = Object.fromEntries(PAGES.slice(0, 9).map((page, index) => [page.id, `Ctrl+${index + 1}`]))

function openEnv() {
  envMenuOpen.value = false
  ui.settingsTab = 'instances'
  ui.navigate('settings')
}
</script>

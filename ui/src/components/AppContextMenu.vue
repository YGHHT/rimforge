<template>
  <Teleport to="body">
    <template v-if="menu.open">
      <div class="fixed inset-0 z-[850]" @click="menu.close()" @contextmenu.prevent="menu.close()"></div>
      <div
        class="fixed z-[851] min-w-[180px] rounded-md border border-border-strong bg-bg-elevated p-1 shadow-2xl"
        :style="{ left: `${menu.x}px`, top: `${menu.y}px` }"
        role="menu"
      >
        <button
          v-for="(item, index) in menu.items"
          :key="index"
          type="button"
          class="flex w-full items-center gap-2 rounded px-2 py-1.5 text-left text-xs"
          :class="item.danger ? 'text-accent-danger hover:bg-accent-danger/10' : 'text-text-dim hover:bg-bg-hover hover:text-text-main'"
          role="menuitem"
          @click="run(item)"
        >
          <AppIcon v-if="item.icon" :name="item.icon" :size="13" />
          <span class="flex-1 truncate">{{ item.label }}</span>
        </button>
      </div>
    </template>
  </Teleport>
</template>

<script setup>
import { onBeforeUnmount, onMounted } from 'vue'
import { useContextMenuStore } from '../stores/contextMenu'
import AppIcon from './AppIcon.vue'

const menu = useContextMenuStore()

function run(item) {
  menu.close()
  item.action?.()
}

function onKeydown(event) {
  if (menu.open && event.key === 'Escape') {
    event.stopPropagation()
    menu.close()
  }
}

onMounted(() => window.addEventListener('keydown', onKeydown, true))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown, true))
</script>

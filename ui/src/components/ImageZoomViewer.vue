<template>
  <Teleport to="body">
    <Transition name="image-zoom">
      <div
        v-if="open && src"
        class="fixed inset-0 z-[70] flex flex-col items-center justify-center bg-black/85 p-5"
        role="dialog"
        aria-modal="true"
        :aria-label="t('预览原图')"
        @click="emit('close')"
      >
        <div class="absolute left-1/2 top-2 h-1 w-10 -translate-x-1/2 rounded-full bg-white/30"></div>
        <p class="absolute left-4 top-3 text-xs text-white/70">{{ title }}</p>
        <button
          type="button"
          class="absolute right-4 top-3 rounded bg-white/10 px-2 py-1 text-xs text-white hover:bg-white/20"
          @click.stop="emit('close')"
        >{{ t('关闭 (Esc)') }}</button>
        <img
          :src="src"
          :alt="title || t('原图预览')"
          class="max-h-[calc(100vh-4rem)] max-w-full object-contain shadow-2xl"
          draggable="false"
          @click.stop
        />
        <p class="mt-2 text-[0.65rem] text-white/60">{{ t('点击遮罩或按 Esc 关闭') }}</p>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
// ImageZoomViewer:把 building-native-ui 的「缩略图 → 原图」Zoom 过渡思路
// 落到 pywebview/Vue 壳层:Teleport 全屏层 + 短过渡 + 可关闭把手/提示。
import { inject } from 'vue'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

defineProps({
  open: { type: Boolean, default: false },
  src: { type: String, default: '' },
  title: { type: String, default: '' },
})
const emit = defineEmits(['close'])
</script>

<style scoped>
.image-zoom-enter-active,
.image-zoom-leave-active {
  transition: opacity 240ms ease, transform 240ms cubic-bezier(0.2, 0.8, 0.2, 1);
}
.image-zoom-enter-from,
.image-zoom-leave-to {
  opacity: 0;
  transform: scale(0.94);
}
.image-zoom-enter-to,
.image-zoom-leave-from {
  opacity: 1;
  transform: scale(1);
}
@media (prefers-reduced-motion: reduce) {
  .image-zoom-enter-active,
  .image-zoom-leave-active {
    transition-duration: 1ms;
  }
}
</style>

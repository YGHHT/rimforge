<template>
  <!-- 移植自 RimCrow frontend/src/shared/components/tabs/SegmentedTabs.vue (MIT),按 RimForge 色板适配;≤4 项规则见 pages-spec -->
  <div
    class="relative grid w-fit select-none items-center overflow-hidden rounded-md bg-bg-inset p-0.5"
    :style="{ gridTemplateColumns: `repeat(${optionCount}, minmax(0, 1fr))` }"
  >
    <!-- 滑动指示块:宽度 = 100%/选项数,位移 = 当前索引 × 100% -->
    <div
      class="absolute bottom-0.5 top-0.5 left-0.5 z-0 rounded bg-bg-active transition-transform duration-200 ease-out"
      :style="{
        width: `calc((100% - 4px) / ${optionCount})`,
        transform: `translateX(${currentIndex * 100}%)`,
      }"
    ></div>

    <button
      v-for="(item, index) in options"
      :key="index"
      type="button"
      class="relative z-10 flex h-6 min-w-0 items-center justify-center overflow-hidden rounded px-2 leading-none transition-colors duration-200 outline-none"
      :class="modelValue === item.id ? 'font-bold text-text-main' : 'text-text-subtle hover:text-text-main'"
      :title="item.title"
      @click="selectItem(item)"
    >
      <span class="block max-w-full truncate">{{ item.title }}</span>
    </button>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  // 选项形如 { id, title, title? };≤4 项时保持等宽分段,超出改用 TabButton 组
  options: { type: Array, required: true, default: () => [] },
  modelValue: { type: [String, Number], default: '' },
})

const emit = defineEmits(['update:modelValue', 'change'])

const optionCount = computed(() => Math.max(1, props.options.length))

const currentIndex = computed(() => {
  const idx = props.options.findIndex((opt) => opt.id === props.modelValue)
  return idx === -1 ? 0 : idx
})

const selectItem = (item) => {
  emit('update:modelValue', item.id)
  emit('change', item.id)
}
</script>

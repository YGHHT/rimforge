<template>
  <!-- 移植自 RimCrow frontend/src/shared/components/input/CommonSwitch.vue (MIT),按 RimForge 色板适配 -->
  <div
    :aria-disabled="disabled"
    class="flex select-none items-center justify-between aria-disabled:pointer-events-none aria-disabled:opacity-50"
    :class="mini ? 'gap-2 px-1 py-0' : 'rounded-md bg-bg-muted px-3 py-2'"
  >
    <div class="flex min-w-0 flex-col">
      <span class="text-[0.7rem] font-bold tracking-wide text-text-main">{{ label }}</span>
      <span v-if="description && !mini" class="mt-0.5 text-[0.62rem] text-text-subtle">{{ description }}</span>
    </div>

    <button
      type="button"
      class="relative shrink-0 overflow-hidden rounded-full border transition-all duration-300"
      :class="[
        modelValue ? 'border-accent-primary/40 bg-accent-primary/20' : 'border-border-base bg-bg-inset',
        mini ? 'h-5 w-9.5' : 'h-6 w-10',
      ]"
      :title="title"
      :aria-checked="modelValue"
      role="switch"
      @click="$emit('update:modelValue', !modelValue)"
    >
      <!-- 滑块 -->
      <div
        class="absolute rounded-full transition-all duration-300 ease-out"
        :class="[
          modelValue ? 'bg-accent-primary' : 'bg-text-subtle/50',
          mini ? 'top-[0.2rem] h-3 w-3' : 'top-1 h-3.5 w-3.5',
          modelValue ? (mini ? 'left-[1.45rem]' : 'left-5') : 'left-0.5',
        ]"
      ></div>
    </button>
  </div>
</template>

<script setup>
defineProps({
  label: String,
  description: String,
  title: String,
  modelValue: Boolean,
  mini: Boolean,
  disabled: Boolean,
})

defineEmits(['update:modelValue'])
</script>

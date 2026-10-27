<template>
  <div class="flex h-full w-full flex-col gap-1 overflow-auto p-1">
    <div class="flex items-center gap-2 rounded-md border border-border-base bg-bg-surface px-3 py-2">
      <span class="text-xs font-bold">残留扫描</span>
      <span class="text-[0.65rem] text-text-subtle">孤儿目录 / 重复包名 / 共存版本（本地+工坊）</span>
      <button class="ml-auto rounded bg-bg-active px-3 py-1 text-[0.7rem] font-bold hover:opacity-80" :disabled="scanning" @click="scan">
        {{ scanning ? '扫描中…' : '开始扫描' }}
      </button>
    </div>

    <div v-for="section in sections" :key="section.key" class="rounded-md border border-border-base bg-bg-surface">
      <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
        <span class="text-xs font-bold" :class="section.color">{{ section.label }}</span>
        <span class="text-[0.65rem] text-text-subtle">{{ (report[section.key] || []).length }} 项</span>
        <label class="ml-auto flex items-center gap-1 text-[0.65rem] text-text-subtle">
          <input type="checkbox" :checked="allChecked(section.key)" @change="toggleAll(section.key, $event.target.checked)" /> 全选
        </label>
      </div>
      <div class="max-h-56 overflow-auto p-2">
        <label
          v-for="(item, index) in report[section.key] || []"
          :key="index"
          class="flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 text-[0.7rem] hover:bg-bg-hover"
        >
          <input v-model="checked" type="checkbox" :value="item.path" />
          <span class="truncate font-mono text-text-dim">{{ item.path }}</span>
          <span class="ml-auto shrink-0 text-text-subtle">{{ item.package_id || item.detail }}</span>
        </label>
        <div v-if="!(report[section.key] || []).length" class="py-3 text-center text-[0.65rem] text-text-subtle">未发现</div>
      </div>
    </div>

    <div class="sticky bottom-0 flex items-center gap-2 rounded-md border border-border-base bg-bg-surface px-3 py-2">
      <span class="text-[0.7rem] text-text-subtle">已勾选 {{ checked.length }} 项</span>
      <button
        class="ml-auto rounded bg-red-500/80 px-3 py-1.5 text-[0.7rem] font-bold text-white hover:bg-red-500 disabled:opacity-40"
        :disabled="!checked.length"
        @click="confirmDelete"
      >
        清理选中（二次确认）
      </button>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useModStore } from '../stores/mods'
import { call } from '../lib/bridge'
import { toast } from '../lib/toast'

const modStore = useModStore()
const report = ref({})
const scanning = ref(false)
const checked = ref([])

const sections = [
  { key: 'orphans', label: '孤儿目录', color: 'text-amber-400' },
  { key: 'duplicates', label: '重复包名', color: 'text-orange-400' },
  { key: 'coexisting', label: '共存版本', color: 'text-red-400' },
]

function allChecked(key) {
  const items = report.value[key] || []
  return items.length > 0 && items.every((item) => checked.value.includes(item.path))
}

function toggleAll(key, value) {
  const paths = (report.value[key] || []).map((item) => item.path)
  if (value) checked.value = [...new Set([...checked.value, ...paths])]
  else checked.value = checked.value.filter((path) => !paths.includes(path))
}

async function scan() {
  scanning.value = true
  checked.value = []
  const res = await call('scan_residue_now')
  scanning.value = false
  if (res?.ok) report.value = res
  else if (res?.error) toast.error(res.error.message)
}

async function confirmDelete() {
  const names = checked.value.map((path) => path.split(/[\\/]/).pop()).slice(0, 6).join('、')
  if (!window.confirm(`确认删除以下 ${checked.value.length} 项？\n${names}${checked.value.length > 6 ? '…' : ''}\n\n此操作不可撤销。`)) return
  const res = await call('delete_residue', checked.value, true)
  if (res?.ok) {
    toast.success(`已清理 ${res.removed.length} 项`)
    await scan()
    await modStore.loadWorkspace()
  } else if (res?.error) {
    toast.error(res.error.message)
    if (res.errors?.length) toast.warning(res.errors.join('；'))
  }
}

scan()
</script>

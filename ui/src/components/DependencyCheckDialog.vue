<template>
  <!-- 排序前补货确认层(RimSort Dependency Manager 语义):列出启用区缺的硬依赖,
       未启用可勾选一键补齐,未安装只读提示(附工坊链接);确认后继续自动排序 -->
  <div
    v-if="open"
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/50"
    @click.self="cancel"
  >
    <div class="flex max-h-[75vh] w-[560px] flex-col rounded-md border border-border-strong bg-bg-elevated shadow-2xl">
      <div class="flex items-center border-b border-border-base px-4 py-2.5">
        <span class="flex items-center gap-1.5 text-sm font-bold text-text-main"><AppIcon name="alert" :size="14" class="text-accent-warn" />{{ t('排序前检查：缺依赖') }}</span>
        <span class="ml-auto text-[0.6rem] text-text-subtle">{{ t('勾选补齐 → 继续排序') }}</span>
        <button
          type="button"
          class="ml-2 rounded px-1.5 text-base leading-none text-text-dim hover:bg-bg-hover hover:text-text-main"
          :title="t('关闭（Esc）')"
          @click="cancel"
        >×</button>
      </div>
      <div class="min-h-0 flex-1 overflow-y-auto p-3 text-xs">
        <template v-if="report">
          <p v-if="report.inactive.length" class="mb-1 flex items-center text-[0.65rem] font-bold text-accent-success"> {{ t('未启用（') }}{{ report.inactive.length }}{{ t('）—— 本机已有，勾选即启用') }} <button type="button" class="ml-auto text-[0.6rem] font-normal underline hover:no-underline" @click="toggleAll">{{ allSelected ? t('清空选择') : t('全选') }}</button>
          </p>
          <label
            v-for="row in report.inactive"
            :key="row.package_id"
            class="mb-1 flex cursor-pointer items-center gap-2 rounded-md border border-accent-success/30 bg-accent-success/5 px-2 py-1.5 hover:bg-accent-success/15"
            :title="requiredHint(row)"
          >
            <input type="checkbox" class="shrink-0 accent-accent-primary" :checked="isSelected(row.package_id)" @click.stop="toggle(row.package_id)" />
            <span class="min-w-0 flex-1 truncate">{{ row.name }} <span class="ml-1 font-mono text-[0.6rem] text-text-subtle">{{ row.package_id }}</span></span>
            <span class="shrink-0 text-[0.6rem] text-text-subtle">{{ SOURCE_LABELS[row.source] || t('本地') }}</span>
          </label>
          <p v-if="report.uninstalled.length" class="mb-1 mt-2 text-[0.65rem] font-bold text-accent-danger"> {{ t('未安装（') }}{{ report.uninstalled.length }}{{ t('）—— 本机没有，只能手动补货') }} </p>
          <div
            v-for="row in report.uninstalled"
            :key="row.package_id"
            class="mb-1 flex items-center gap-2 rounded-md border border-accent-danger/30 bg-accent-danger/5 px-2 py-1.5"
            :title="requiredHint(row)"
          >
            <span class="min-w-0 flex-1 truncate"><span class="text-accent-danger">－</span> {{ row.name }} <span class="ml-1 font-mono text-[0.6rem] text-text-subtle">{{ row.package_id }}</span></span>
            <a
              v-if="row.url"
              :href="row.url"
              target="_blank"
              rel="noreferrer"
              class="shrink-0 text-[0.6rem] text-accent-cool underline hover:no-underline"
              :title="t('打开声明的下载/工坊页面')"
            >{{ t('去下载') }}</a>
          </div>
        </template>
      </div>
      <div class="flex items-center gap-1 border-t border-border-base px-4 py-2">
        <span class="min-w-0 flex-1 truncate text-[0.65rem] text-text-subtle">{{ footerHint }}</span>
        <button
          v-if="selectedCount"
          type="button"
          class="rounded-md bg-accent-success px-2.5 py-1 text-xs font-bold text-on-accent-success hover:bg-accent-success/90"
          :title="t('启用勾选的依赖（追加到列表末尾），然后自动排序把它们排到正确位置')"
          @click="apply"
        >{{ t('启用所选并排序（') }}{{ selectedCount }}）</button>
        <button type="button" class="rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main" :title="t('忽略缺依赖，直接自动排序')" @click="$emit('skip')">{{ t('直接排序') }}</button>
        <button type="button" class="rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main" @click="cancel">{{ t('取消') }}</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { inject, computed, ref, watch } from 'vue'
import AppIcon from './AppIcon.vue'
import { useModStore } from '../stores/mods'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const props = defineProps({
  open: { type: Boolean, default: false },
  report: { type: Object, default: null },
})
const emit = defineEmits(['update:open', 'apply', 'skip'])

const modStore = useModStore()

const SOURCE_LABELS = { workshop: t('工坊'), local: t('本地'), core: t('本体/DLC'), self: t('内置') }

// 勾选状态跨打开重置:默认全选未启用项——补货场景下用户大概率全要
const selectedPids = ref([])

watch(
  () => props.open,
  (open) => {
    if (open) {
      selectedPids.value = (props.report?.inactive || []).map((row) => row.package_id)
    } else {
      selectedPids.value = []
    }
  },
)

const selectedCount = computed(() => selectedPids.value.length)
const allSelected = computed(
  () => (props.report?.inactive || []).length > 0
    && (props.report?.inactive || []).every((row) => isSelected(row.package_id)),
)
const footerHint = computed(() => {
  const uninstalled = props.report?.uninstalled?.length || 0
  return uninstalled
    ? t('有 {n0} 个依赖本机没装，不影响本次排序，但缺它对应模组可能报错。', { n0: uninstalled })
    : t('启用后会追加到列表末尾，自动排序会把它们排到正确位置。')
})

function isSelected(pid) {
  return selectedPids.value.includes(pid)
}

function toggle(pid) {
  selectedPids.value = isSelected(pid)
    ? selectedPids.value.filter((id) => id !== pid)
    : [...selectedPids.value, pid]
}

function toggleAll() {
  selectedPids.value = allSelected.value
    ? []
    : (props.report?.inactive || []).map((row) => row.package_id)
}

function requiredHint(row) {
  const names = (row.required_by || []).map((pid) => modStore.modNameMap[pid] || pid)
  return names.length ? t('被需要：{n0}', { n0: names.join('、') }) : ''
}

function apply() {
  emit('apply', [...selectedPids.value])
}

function cancel() {
  emit('update:open', false)
}
</script>

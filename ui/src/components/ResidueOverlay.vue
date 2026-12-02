<template>
  <div class="fixed inset-0 z-40 flex items-center justify-center bg-black/40 p-6" @click.self="$emit('close')">
    <div class="flex max-h-full w-full max-w-3xl flex-col rounded-md border border-border-strong bg-bg-elevated shadow-xl">
      <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
        <span class="text-xs font-bold">{{ t('残留扫描') }}</span>
        <span class="text-[0.65rem] text-text-subtle">{{ t('孤儿目录 / 重复包名 / 共存版本 · 模组设置文件清理([RC] 弹窗语义)') }}</span>
        <button type="button" class="ml-auto rounded px-1.5 text-xs text-text-dim hover:bg-bg-hover hover:text-text-main" @click="$emit('close')">×</button>
      </div>

      <div class="flex min-h-0 flex-1 flex-col overflow-auto p-2">
        <div class="flex gap-1">
          <TabButton :active="tab === 'residue'" @click="tab = 'residue'">{{ t('残留扫描') }}</TabButton>
          <TabButton :active="tab === 'settings'" @click="openSettings">{{ t('模组设置文件') }}</TabButton>
        </div>

        <!-- 残留扫描 -->
        <template v-if="tab === 'residue'">
          <div class="mt-1 flex items-center gap-2 rounded-md border border-border-base bg-bg-surface px-3 py-2">
            <span class="text-[0.65rem] text-text-subtle">{{ t('扫描结果可勾选删除,二次确认;也可自行去文件夹清理') }}</span>
            <button class="ml-auto rounded bg-bg-active px-3 py-1 text-[0.7rem] font-bold hover:opacity-80" :disabled="scanning" @click="scan">
              {{ scanning ? t('扫描中…') : t('开始扫描') }}
            </button>
          </div>

          <div v-for="section in sections" :key="section.key" class="mt-1 rounded-md border border-border-base bg-bg-surface">
            <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
              <span class="text-xs font-bold" :class="section.color">{{ section.label }}</span>
              <span class="text-[0.65rem] text-text-subtle">{{ (report[section.key] || []).length }} {{ t('项') }}</span>
              <label class="ml-auto flex items-center gap-1 text-[0.65rem] text-text-subtle">
                <input type="checkbox" :checked="allChecked(section.key)" @change="toggleAll(section.key, $event.target.checked)" /> {{ t('全选') }} </label>
            </div>
            <div class="max-h-44 overflow-auto p-2">
              <div
                v-for="(item, index) in report[section.key] || []"
                :key="index"
                class="flex items-center gap-2 rounded px-2 py-1.5 text-[0.7rem] hover:bg-bg-hover"
              >
                <label class="flex min-w-0 flex-1 cursor-pointer items-center gap-2">
                  <input v-model="checked" type="checkbox" :value="item.path" />
                  <span class="truncate font-mono text-text-dim">{{ item.path }}</span>
                  <span class="ml-auto shrink-0 text-text-subtle">{{ item.package_id || item.detail }}</span>
                </label>
                <button
                  v-if="section.key !== 'orphans' && item.package_id && !ignoredIds.includes(item.package_id)"
                  type="button"
                  class="shrink-0 rounded px-1 text-[0.6rem] text-text-subtle underline hover:text-text-main"
                  :title="t('忽略此包：重复/共存不再提示（RimSort ignore list 语义）')"
                  @click="ignorePackage(item.package_id)"
                >{{ t('忽略') }}</button>
              </div>
              <div v-if="!(report[section.key] || []).length" class="py-3 text-center text-[0.65rem] text-text-subtle">{{ t('未发现') }}</div>
            </div>
          </div>

          <div v-if="ignoredIds.length" class="mt-1 flex flex-wrap items-center gap-1 rounded-md border border-border-base bg-bg-surface px-3 py-2">
            <span class="text-[0.65rem] font-bold text-text-subtle">{{ t('已忽略') }} {{ ignoredIds.length }} {{ t('个包（点击恢复）') }}</span>
            <button
              v-for="pid in ignoredIds"
              :key="pid"
              type="button"
              class="rounded bg-bg-muted px-1.5 py-0.5 font-mono text-[0.6rem] text-text-dim hover:text-accent-danger"
              :title="t('恢复提示 {n0}', { n0: pid })"
              @click="unignorePackage(pid)"
            >{{ pid }} ×</button>
          </div>

          <div class="sticky bottom-0 mt-1 flex items-center gap-2 rounded-md border border-border-base bg-bg-surface px-3 py-2">
            <span class="text-[0.7rem] text-text-subtle">{{ t('已勾选') }} {{ checked.length }} {{ t('项') }}</span>
            <button
              class="ml-auto rounded bg-accent-danger/80 px-3 py-1.5 text-[0.7rem] font-bold text-on-accent-danger hover:bg-accent-danger disabled:opacity-40"
              :disabled="!checked.length"
              @click="confirmDelete"
            > {{ t('清理选中（二次确认）') }} </button>
          </div>
        </template>

        <!-- 模组设置文件 -->
        <template v-else>
          <div class="mt-1 flex items-center gap-2 rounded-md border border-border-base bg-bg-surface px-3 py-2">
            <span class="text-xs font-bold">{{ t('模组设置文件') }}</span>
            <span class="text-[0.65rem] text-text-subtle">{{ t('ModSettings.xml 条目，删除前自动备份') }}</span>
            <button class="ml-auto rounded bg-bg-active px-3 py-1 text-[0.7rem] font-bold hover:opacity-80" @click="loadSettings">{{ t('刷新') }}</button>
          </div>
          <div class="mt-1 rounded-md border border-border-base bg-bg-surface p-2">
            <p v-if="settingsInfo && !settingsInfo.items.length" class="p-3 text-center text-xs text-text-subtle">{{ settingsInfo.note || t('没有模组设置条目。') }}</p>
            <p v-else-if="!settingsInfo" class="p-3 text-center text-xs text-text-subtle">{{ t('点击「刷新」读取 ModSettings.xml。') }}</p>
            <div v-else>
              <p class="mb-2 break-all font-mono text-[0.6rem] text-text-subtle">{{ settingsInfo.path }}</p>
              <div
                v-for="row in settingsInfo.items"
                :key="row.index"
                class="mb-1 flex items-center gap-2 rounded-md border border-border-base bg-bg-muted px-2 py-1.5 text-xs"
              >
                <span class="min-w-0 flex-1 truncate text-text-main">{{ row.owner }}</span>
                <span class="text-[0.6rem] text-text-subtle">{{ row.children }} {{ t('个字段') }}</span>
                <button type="button" class="rounded px-1 text-[0.6rem] text-accent-danger underline" @click="deleteSettings(row)">{{ t('删除') }}</button>
              </div>
              <p class="mt-2 text-[0.6rem] text-text-subtle">{{ t('删除前自动备份为 *.rimforge-backup；删除后需重启游戏生效。') }}</p>
            </div>
          </div>
        </template>
      </div>
    </div>
  </div>
</template>

<script setup>
// 模组页「残留扫描」浮层:原残留清理独立页迁入(16→11 折叠,docs/pages-spec.md §8)。
import { inject, onMounted, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { useConfirmStore } from '../stores/confirm'
import { call } from '../lib/bridge'
import { toast } from '../lib/toast'
import TabButton from './TabButton.vue'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

defineEmits(['close'])

const modStore = useModStore()
const confirm = useConfirmStore()
const tab = ref('residue')
const report = ref({})
const ignoredIds = ref([])
const scanning = ref(false)
const checked = ref([])
const settingsInfo = ref(null)

const sections = [
  { key: 'orphans', label: t('孤儿目录'), color: 'text-accent-warn' },
  { key: 'duplicates', label: t('重复包名'), color: 'text-accent-primary' },
  { key: 'coexisting', label: t('共存版本'), color: 'text-accent-danger' },
]

onMounted(() => {
  void scan()
})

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
  if (res?.ok) {
    report.value = res
    ignoredIds.value = res.ignored_ids || []
  } else if (res?.error) toast.error(res.error.message)
}

async function ignorePackage(packageId) {
  const res = await call('residue_ignore', packageId)
  if (res?.ok) {
    toast.info(t('已忽略 {n0}，重复/共存不再提示', { n0: packageId }))
    await scan()
  } else if (res?.error) toast.error(res.error.message)
}

async function unignorePackage(packageId) {
  const res = await call('residue_unignore', packageId)
  if (res?.ok) {
    toast.info(t('已恢复提示 {n0}', { n0: packageId }))
    await scan()
  } else if (res?.error) toast.error(res.error.message)
}

async function confirmDelete() {
  const names = checked.value.map((path) => path.split(/[\\/]/).pop()).slice(0, 6).join('、')
  const ok = await confirm.ask({
    title: t('确认删除以下 {n0} 项？', { n0: checked.value.length }),
    message: t('{n0}{n1}\n\n此操作不可撤销。', { n0: names, n1: checked.value.length > 6 ? '…' : '' }),
    confirmLabel: t('删除'),
    danger: true,
  })
  if (!ok) return
  // 后端返回 removed / errors：部分成功时两者可同时存在
  const res = await call('delete_residue', checked.value, true)
  const removed = res?.removed?.length || 0
  if (removed) toast.success(t('已清理 {n0} 项', { n0: removed }))
  if (res?.errors?.length) toast.error(res.errors.join('；'))
  if (res?.error) toast.error(res.error.message)
  if (removed || res?.errors?.length) {
    await scan()
    await modStore.loadWorkspace()
  }
}

function openSettings() {
  tab.value = 'settings'
  if (!settingsInfo.value) void loadSettings()
}

async function loadSettings() {
  const res = await modStore.modSettingsInfo()
  if (res && res.ok === false) {
    settingsInfo.value = null
    toast.error(res.error?.message || t('读取失败'))
  } else {
    settingsInfo.value = res
  }
}

async function deleteSettings(row) {
  const ok = await confirm.ask({
    title: t('删除「{n0}」的设置条目？', { n0: row.owner }),
    message: t('删除前会自动备份为 *.rimforge-backup，删除后需重启游戏生效。'),
    confirmLabel: t('删除'),
    danger: true,
  })
  if (!ok) return
  const res = await modStore.modSettingsDelete(row.owner)
  if (res?.error) {
    toast.error(res.error.message)
    return
  }
  // 没有匹配时后端不改写文件（备份仍会生成），这里明确告知
  if (res?.removed) toast.success(t('已删除 {n0} 条，备份在 {n1}', { n0: res.removed, n1: res.backup }))
  else toast.warning(t('没有匹配的设置条目，文件未改动'))
  settingsInfo.value = await modStore.modSettingsInfo()
}
</script>

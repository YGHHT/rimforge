<template>
  <!-- 收起态:小药丸挂在右上,不挡右下角的保存/扫描按钮区;点击展开回停靠面板 -->
  <button
    v-if="open && collapsed"
    type="button"
    class="fixed right-3 top-16 z-40 flex items-center gap-2 rounded-md border border-border-strong bg-bg-elevated px-2.5 py-1.5 text-[0.65rem] shadow-lg hover:border-accent-primary/60"
    :title="t('展开差异面板')"
    @click="collapsed = false"
  >
    <span class="font-bold text-text-main">{{ title }}</span>
    <span class="text-accent-success">+{{ additions.length }}</span>
    <span class="text-accent-danger">−{{ removals.length }}</span>
    <span class="text-accent-cool">⇅{{ moves.length }}</span>
    <span class="text-text-dim">{{ t('展开') }}</span>
  </button>
  <!-- 分组/快照对比 = 右侧停靠面板(无遮罩):左侧模组详情与列表保持可见、可点;
       默认(与上次保存)仍是居中模态。差异行可点击 → 左侧详情联动。 -->
  <div
    v-else-if="open"
    :class="docked
      ? 'fixed inset-y-0 right-0 z-40 flex w-[420px] flex-col border-l border-border-strong bg-bg-elevated shadow-2xl'
      : 'fixed inset-0 z-40 flex items-center justify-center bg-black/50'"
    @click.self="onShellClick"
  >
    <div :class="docked ? 'flex h-full min-h-0 w-full flex-col' : 'flex max-h-[70vh] w-[560px] flex-col rounded-md border border-border-strong bg-bg-elevated shadow-2xl'">
      <div class="flex items-center border-b border-border-base px-4 py-2.5">
        <span class="text-sm font-bold text-text-main">{{ title }}</span>
        <span v-if="docked" class="ml-auto text-[0.6rem] text-text-subtle">{{ t('点差异行 → 左侧看模组详情') }}</span>
        <span v-else class="ml-auto text-[0.65rem] text-text-subtle">{{ t('Ctrl+D 呼出 · Esc 关闭') }}</span>
        <button
          v-if="docked"
          type="button"
          class="ml-2 rounded px-1.5 text-base leading-none text-text-dim hover:bg-bg-hover hover:text-text-main"
          :title="t('关闭对比（Esc）')"
          @click="close"
        >×</button>
      </div>
      <!-- 停靠面板分页签:多启用/缺少/位置变化各看各的,不再挤成一长列;选择跨页签保留 -->
      <div v-if="docked && hasChanges" class="flex items-center gap-1 border-b border-border-base px-2 py-1.5">
        <button
          v-for="tab in tabs"
          :key="tab.key"
          type="button"
          class="rounded-md px-2 py-1 text-[0.65rem] font-bold"
          :class="activeTab === tab.key ? TAB_STYLES[tab.key] : 'text-text-dim hover:bg-bg-hover hover:text-text-main'"
          @click="activeTab = tab.key"
        >{{ tab.label }}（{{ tab.count }}）</button>
      </div>
      <div class="min-h-0 flex-1 overflow-y-auto p-3 text-xs">
        <p v-if="!hasChanges" class="p-4 text-center text-text-subtle">
          {{ docked ? t('当前排序与这份清单完全一致。') : t('当前顺序与上次保存完全一致。') }}
        </p>
        <template v-else>
          <p v-if="additions.length && sectionVisible('added')" class="mb-1 mt-1 flex items-center text-[0.65rem] font-bold text-accent-success">
            <span v-if="!docked">{{ addSectionLabel }}（{{ additions.length }}）</span>
            <button type="button" class="ml-auto text-[0.6rem] font-normal underline hover:no-underline" @click="toggleSection('added')">{{ allAddedSelected ? t('清空选择') : t('全选') }}</button>
          </p>
          <div
            v-for="pid in additions"
            v-show="sectionVisible('added')"
            :key="`a-${pid}`"
            class="mb-1 flex cursor-pointer items-center gap-2 rounded-md border border-accent-success/30 bg-accent-success/5 px-2 py-1.5 hover:bg-accent-success/15"
            :title="addRowHint"
            @click="inspect(pid)"
          >
            <input
              v-if="canToggle(pid)"
              type="checkbox"
              class="shrink-0 accent-accent-primary"
              :checked="isSelected(pid)"
              @click.stop="toggle(pid)"
            />
            <span class="min-w-0 flex-1 truncate"><span class="text-accent-success">＋</span> {{ nameOf(pid) }} <span class="ml-1 font-mono text-[0.6rem] text-text-subtle">{{ pid }}</span></span>
          </div>
          <p v-if="removals.length && sectionVisible('removed')" class="mb-1 mt-2 flex items-center text-[0.65rem] font-bold text-accent-danger">
            <span v-if="!docked">{{ removeSectionLabel }}（{{ removals.length }}）</span>
            <button type="button" class="ml-auto text-[0.6rem] font-normal underline hover:no-underline" @click="toggleSection('removed')">{{ allRemovedSelected ? t('清空选择') : t('全选') }}</button>
          </p>
          <div
            v-for="pid in removals"
            v-show="sectionVisible('removed')"
            :key="`r-${pid}`"
            class="mb-1 flex cursor-pointer items-center gap-2 rounded-md border border-accent-danger/30 bg-accent-danger/5 px-2 py-1.5 hover:bg-accent-danger/15"
            :title="removeRowHint"
            @click="inspect(pid)"
          >
            <input
              v-if="canToggle(pid)"
              type="checkbox"
              class="shrink-0 accent-accent-primary"
              :checked="isSelected(pid)"
              @click.stop="toggle(pid)"
            />
            <span class="min-w-0 flex-1 truncate"><span class="text-accent-danger">－</span> {{ nameOf(pid) }} <span class="ml-1 font-mono text-[0.6rem] text-text-subtle">{{ pid }}</span></span>
          </div>
          <p v-if="moves.length && !docked" class="mb-1 mt-2 text-[0.65rem] font-bold text-accent-warn">{{ t('位置变化（') }}{{ moves.length }}）</p>
          <div
            v-for="move in moves"
            v-show="sectionVisible('moved')"
            :key="`m-${move.pid}`"
            class="mb-1 flex cursor-pointer items-center gap-2 rounded-md border border-border-base bg-bg-muted px-2 py-1.5 hover:bg-bg-hover"
            :title="t('点击查看该模组详情')"
            @click="inspect(move.pid)"
          >
            <span class="min-w-0 flex-1 truncate">{{ nameOf(move.pid) }}</span>
            <span class="font-mono text-[0.6rem] text-text-subtle">#{{ move.savedIndex + 1 }}</span>
            <span :class="move.delta > 0 ? 'text-accent-warn' : 'text-accent-cool'">
              {{ move.delta > 0 ? '↓' : '↑' }} {{ Math.abs(move.delta) }}
            </span>
            <span class="font-mono text-[0.6rem] text-text-subtle">#{{ move.currentIndex + 1 }}</span>
          </div>
        </template>
      </div>
      <div class="flex items-center gap-1 border-t border-border-base px-4 py-2">
        <span v-if="docked && selectedPids.length" class="text-[0.65rem] font-bold text-text-main">{{ t('已选') }} {{ selectedPids.length }} {{ t('项') }}</span>
        <span v-else class="min-w-0 flex-1 truncate text-[0.65rem] text-text-subtle">{{ footerHint }}</span>
        <button
          v-if="docked && selectedPids.length"
          type="button"
          class="rounded-md bg-accent-primary/90 px-2.5 py-1 text-xs font-bold text-on-accent-primary hover:bg-accent-primary"
          :title="t('勾选项放到对方区：多启用 → 停用，缺少 → 启用（保持清单相对顺序）；快捷键回车')"
          @click="applySelected"
        >{{ t('放到对方区（') }}{{ selectedPids.length }}）</button>
        <button
          v-if="docked"
          type="button"
          class="rounded-md bg-accent-success px-2.5 py-1 text-xs font-bold text-on-accent-success hover:bg-accent-success/90"
          :class="selectedPids.length ? '' : 'ml-auto'"
          :title="t('把当前启用列表写入 ModsConfig（自动快照，可回滚）')"
          @click="saveCurrent"
        >{{ t('保存当前排序') }}</button>
        <button type="button" class="rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main" @click="close">{{ t('关闭') }}</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { inject, computed, onBeforeUnmount, ref, watch } from 'vue'
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const props = defineProps({ open: { type: Boolean, default: false } })
const emit = defineEmits(['update:open'])
const modStore = useModStore()
const ui = useUiStore()

// 停靠面板可收起成小药丸:收起后右下角保存/扫描按钮区恢复可点
const collapsed = ref(false)
// 停靠面板当前页签:多启用/缺少/位置变化三类差异分开看
const activeTab = ref('added')

// 对比基线可切换:默认 = 上次保存;分组/快照页签的「对比」按钮会注入
// { kind, title, ids },让同一个差异浮层服务"当前排序 vs 任意已存清单"。
const baseline = computed(() => ui.diffBaseline)
// 分组/快照对比 → 右侧停靠不遮罩,左侧模组详情保持可见
const docked = computed(() => !!baseline.value)
const baselineIds = computed(() =>
  baseline.value?.ids?.length ? baseline.value.ids : modStore.lastLoadedIds,
)
const title = computed(() => (baseline.value ? t('与「{n0}」的差异', { n0: baseline.value.title }) : t('与上次保存的差异')))
const footerHint = computed(() => {
  if (baseline.value?.kind === 'group') {
    return t('「应用」会把这份分组替换当前启用列表；这里的差异只是预览，不影响当前排序。')
  }
  if (baseline.value?.kind === 'snapshot') {
    return t('「恢复」会把当前状态先备份为安全快照；这里的差异只是预览，不影响当前排序。')
  }
  return t('保存前请确认差异符合预期；保存会自动快照。')
})

// 区块标题随基线切换:默认(vs 上次保存)是"你改了什么";分组/快照基线是
// "与这份清单比,多启用了什么/缺什么"——回车动作分别是停用/启用。
const addSectionLabel = computed(() => (baseline.value ? t('多启用') : t('新增')))
const removeSectionLabel = computed(() => (baseline.value ? t('缺少') : t('移除')))
const addRowHint = computed(() =>
  baseline.value ? t('勾选后回车/按钮 → 停用') : t('点击行查看该模组详情'),
)
const removeRowHint = computed(() =>
  baseline.value ? t('勾选后回车/按钮 → 启用（保持清单相对顺序）') : t('点击行查看该模组详情'),
)

function close() {
  emit('update:open', false)
}

function onShellClick() {
  if (!docked.value) close() // 停靠模式没有遮罩,点面板空白不关
}

// 点差异行 → 排序页监听 rimforge-inspect-mod,选中该模组并滚动到它,左侧详情同步
function inspect(pid) {
  window.dispatchEvent(new CustomEvent('rimforge-inspect-mod', { detail: pid }))
}

// ---- 勾选 + 回车放到对方区(仅停靠模式) ----
// 新增行 = 分组有/当前停用 → 回车启用;移除行 = 当前启用/分组没有 → 回车停用;
// 位置变化行不参与(区没变)。启用插入位置取基线序中它后面第一个已启用的模组,
// 逐个接受时保持基线相对顺序,而不是一律甩到启用列表末尾。
const selectedPids = ref([])
const additionSet = computed(() => new Set(additions.value))
const removalSet = computed(() => new Set(removals.value))

function canToggle(pid) {
  return (
    modStore.activeMods.some((item) => item.packageId === pid) ||
    modStore.inactiveMods.some((item) => item.packageId === pid)
  )
}

function isSelected(pid) {
  return selectedPids.value.includes(pid)
}

function toggle(pid) {
  selectedPids.value = isSelected(pid)
    ? selectedPids.value.filter((id) => id !== pid)
    : [...selectedPids.value, pid]
}

const allAddedSelected = computed(
  () => additions.value.length > 0 && additions.value.every((pid) => isSelected(pid)),
)
const allRemovedSelected = computed(
  () => removals.value.length > 0 && removals.value.every((pid) => isSelected(pid)),
)

function toggleSection(which) {
  const list = which === 'added' ? additions.value : removals.value
  const allSelected = which === 'added' ? allAddedSelected.value : allRemovedSelected.value
  const rest = selectedPids.value.filter((pid) => !list.includes(pid))
  selectedPids.value = allSelected
    ? rest
    : [...new Set([...rest, ...list.filter((pid) => canToggle(pid))])]
}

function insertionPidFor(pid) {
  const base = baseline.value?.ids || []
  const active = new Set(modStore.activeIds)
  for (let i = base.indexOf(pid) + 1; i < base.length; i++) {
    if (active.has(base[i])) return base[i]
  }
  return null
}

function applySelected() {
  // 方向语义:多启用(当前启用、基线没有) → 停用;缺少(基线有、当前停用) → 启用。
  // 之前两组动作写反,对已启用模组调 enableMods 会在 store 里静默空转。
  const disableTargets = selectedPids.value.filter((pid) => additionSet.value.has(pid) && canToggle(pid))
  const enableTargets = selectedPids.value.filter((pid) => removalSet.value.has(pid) && canToggle(pid))
  if (!disableTargets.length && !enableTargets.length) return
  for (const pid of disableTargets) modStore.disableMods([pid])
  for (const pid of enableTargets) modStore.enableMods([pid], insertionPidFor(pid))
  selectedPids.value = selectedPids.value.filter(
    (pid) => !disableTargets.includes(pid) && !enableTargets.includes(pid),
  )
}

function isTypingTarget(target) {
  const tag = target?.tagName
  return !!target?.isContentEditable || tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT'
}

// 回车 = 勾选项放到对方区:capture 阶段拦下,优先于排序页的列表回车;
// 没有勾选或焦点在输入框时放行给原有行为。
function onPanelKeydown(event) {
  if (!props.open || !docked.value) return
  if (isTypingTarget(event.target)) return
  if (event.key !== 'Enter' || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return
  if (!selectedPids.value.length) return
  event.preventDefault()
  event.stopImmediatePropagation()
  applySelected()
}

function onEsc(event) {
  if (event.key === 'Escape' && props.open) close()
}

// 对比完直接在面板里保存当前排序,不用先收面板
async function saveCurrent() {
  await modStore.applySort()
}

watch(
  () => props.open,
  (open) => {
    if (open) {
      collapsed.value = false
      window.addEventListener('keydown', onEsc)
      window.addEventListener('keydown', onPanelKeydown, true)
    } else {
      window.removeEventListener('keydown', onEsc)
      window.removeEventListener('keydown', onPanelKeydown, true)
    }
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onEsc)
  window.removeEventListener('keydown', onPanelKeydown, true)
})

const additions = computed(() => {
  const saved = new Set(baselineIds.value)
  return modStore.activeIds.filter((pid) => !saved.has(pid))
})

const removals = computed(() => {
  const current = new Set(modStore.activeIds)
  return baselineIds.value.filter((pid) => !current.has(pid))
})

const moves = computed(() => {
  const savedIndex = new Map(baselineIds.value.map((pid, index) => [pid, index]))
  const moves = []
  modStore.activeIds.forEach((pid, currentIndex) => {
    const saved = savedIndex.get(pid)
    if (saved !== undefined && saved !== currentIndex) {
      moves.push({ pid, savedIndex: saved, currentIndex, delta: currentIndex - saved })
    }
  })
  return moves
})

const hasChanges = computed(() => additions.value.length + removals.value.length + moves.value.length > 0)

// 已处理的行从差异里消失,勾选状态同步清理
// (必须放在 additions/removals 声明之后:watch 的 getter 在 setup 期就会求值)
watch(
  () => [additions.value, removals.value],
  () => {
    selectedPids.value = selectedPids.value.filter(
      (pid) => additionSet.value.has(pid) || removalSet.value.has(pid),
    )
  },
)

// ---- 停靠面板页签:三类差异各自独立页签,不再一长列挤到底 ----
// 居中模态(vs 上次保存)保持三段连排;勾选状态跨页签保留,底部"已选 N"汇总。
const TAB_STYLES = {
  added: 'bg-accent-success/15 text-accent-success',
  removed: 'bg-accent-danger/15 text-accent-danger',
  moved: 'bg-accent-warn/15 text-accent-warn',
}
const tabs = computed(() =>
  [
    { key: 'added', label: addSectionLabel.value, count: additions.value.length },
    { key: 'removed', label: removeSectionLabel.value, count: removals.value.length },
    { key: 'moved', label: t('位置变化'), count: moves.value.length },
  ].filter((tab) => tab.count > 0),
)

function sectionVisible(key) {
  return !docked.value || activeTab.value === key
}

// 打开或换基线 → 落到第一个非空页签;当前页签被"放到对方区"处理空了 → 自动切走
watch(
  () => [props.open, baseline.value?.title],
  ([open]) => {
    if (open) activeTab.value = tabs.value[0]?.key || 'added'
  },
  { immediate: true },
)
watch(tabs, (list) => {
  if (list.length && !list.some((tab) => tab.key === activeTab.value)) {
    activeTab.value = list[0].key
  }
})

function nameOf(pid) {
  return modStore.modNameMap[pid] || pid
}

defineExpose({ close })
</script>

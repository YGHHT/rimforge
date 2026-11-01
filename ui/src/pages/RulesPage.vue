<template>
  <div class="grid h-full w-full grid-cols-[200px_1fr_320px] gap-1">
    <!-- 左：来源导航 -->
    <section class="flex flex-col rounded-md border border-border-base bg-bg-surface">
      <div class="border-b border-border-base px-3 py-2 text-xs font-bold text-text-dim">来源</div>
      <div class="flex-1 overflow-y-auto p-2">
        <button
          v-for="source in sources"
          :key="source.id"
          type="button"
          class="mb-1 block w-full rounded-md px-2 py-1.5 text-left text-xs"
          :class="activeSource === source.id
            ? 'bg-accent-primary/15 text-accent-primary'
            : 'text-text-dim hover:bg-bg-hover'"
          @click="activeSource = source.id"
        >
          <span class="float-right text-[0.6rem] text-text-subtle">{{ source.count }}</span>
          {{ source.label }}
        </button>
        <p class="mt-3 px-2 text-[0.6rem] leading-4 text-text-subtle">
          合并链：内置 → 工坊 → 动态 → <span class="text-accent-primary">用户</span> → 社区 → 原生，越靠后优先级越高。用户规则持久化在 data/user_rules.json，并参与自动排序与诊断。
        </p>
      </div>
    </section>

    <!-- 中：规则列表 -->
    <section class="flex min-w-0 flex-col rounded-md border border-border-base bg-bg-surface">
      <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
        <span class="text-xs font-bold text-text-dim">规则列表</span>
        <span class="rounded-md bg-bg-muted px-1.5 py-0.5 text-[0.65rem] text-text-subtle">{{ visibleRules.length }} 条</span>
        <input
          v-if="activeSource === 'mod'"
          v-model="query"
          type="text"
          placeholder="搜索"
          class="ml-auto w-40 rounded-md border border-border-base bg-bg-inset px-2 py-1 text-xs text-text-main outline-none focus:border-accent-primary/60"
        />
      </div>
      <div class="flex-1 overflow-y-auto">
        <!-- 模组自带 -->
        <template v-if="activeSource === 'mod'">
          <button
            v-for="(rule, index) in visibleRules"
            :key="index"
            type="button"
            class="flex w-full items-center gap-2 border-b border-border-base/50 px-3 py-1.5 text-left text-xs"
            :class="selectedIndex === index ? 'bg-accent-primary/10 text-text-main' : 'text-text-dim hover:bg-bg-hover'"
            @click="select(index)"
          >
            <span class="rounded px-1 text-[0.6rem]" :class="typeClass(rule.type)">{{ rule.type }}</span>
            <span class="min-w-0 flex-1 truncate">{{ rule.owner }}</span>
            <span class="text-text-subtle">→</span>
            <span class="min-w-0 flex-1 truncate font-mono text-[0.65rem]">{{ rule.target }}</span>
          </button>
          <p v-if="!visibleRules.length" class="p-4 text-center text-xs text-text-subtle">没有匹配的规则</p>
        </template>
        <!-- 用户规则 -->
        <template v-else-if="activeSource === 'user'">
          <div
            v-for="rule in modStore.userRules"
            :key="`${rule.owner}-${rule.type}-${rule.target}`"
            class="w-full border-b border-border-base/50 px-3 py-1.5 text-xs text-text-dim"
          >
            <div class="flex items-center gap-2">
              <span class="rounded px-1 text-[0.6rem]" :class="typeClass(rule.type)">{{ rule.type }}</span>
              <span class="min-w-0 flex-1 truncate">{{ rule.owner }}</span>
              <span class="text-text-subtle">→</span>
              <span class="min-w-0 flex-1 truncate font-mono text-[0.65rem]">{{ rule.target }}</span>
              <span
                v-if="rule.origin === 'ai_draft'"
                class="shrink-0 rounded bg-accent-primary/20 px-1 text-[0.6rem] font-bold text-accent-primary"
                title="来自 AI 草稿「采纳为规则」,可删除"
              >AI</span>
              <button
                type="button"
                class="flex shrink-0 items-center rounded p-0.5 text-accent-cool hover:bg-bg-hover"
                title="编辑备注"
                @click="startEdit(rule)"
              ><AppIcon name="pencil" :size="11" /></button>
              <button
                type="button"
                class="flex shrink-0 items-center rounded p-0.5 text-accent-danger hover:bg-bg-hover"
                title="删除规则"
                @click="modStore.removeUserRule(rule.owner, rule.type, rule.target)"
              ><AppIcon name="trash" :size="11" /></button>
            </div>
            <p v-if="rule.reason" class="mt-0.5 truncate text-[0.6rem] text-text-subtle" :title="rule.reason">理由:{{ rule.reason }}</p>
            <div v-if="editing && editKey === `${rule.owner}|${rule.type}|${rule.target}`" class="mt-1 flex gap-1">
              <input
                v-model="editComment"
                placeholder="备注/comment(可选)"
                class="min-w-0 flex-1 rounded border border-border-base bg-bg-inset px-2 py-1 text-[0.65rem]"
                @keydown.enter="saveEdit(rule)"
              />
              <button type="button" class="flex items-center gap-1 rounded bg-bg-active px-2 text-[0.65rem] font-bold hover:opacity-80" @click="saveEdit(rule)"><AppIcon name="save" :size="11" />保存备注</button>
              <button type="button" class="rounded bg-bg-muted px-2 text-[0.65rem]" @click="editing = false">取消</button>
            </div>
          </div>
          <p v-if="!modStore.userRules.length" class="p-4 text-center text-xs text-text-subtle">还没有用户规则，在右侧添加。</p>
        </template>
        <!-- 社区规则库 -->
        <template v-else-if="activeSource === 'community'">
          <div class="flex items-center gap-2 border-b border-border-base/50 px-3 py-1.5 text-[0.65rem]">
            <span class="min-w-0 flex-1 truncate text-text-subtle">{{ rulesDbSummary }}</span>
            <button
              type="button"
              class="flex shrink-0 items-center gap-1 rounded bg-bg-muted px-2 py-0.5 font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
              @click="updateRulesDb"
            ><AppIcon name="download" :size="11" />{{ rulesDbInfo?.installed ? '更新社区规则库' : '下载社区规则库' }}</button>
          </div>
          <div
            v-for="(rule, index) in communityRules"
            :key="index"
            class="flex w-full items-center gap-2 border-b border-border-base/50 px-3 py-1.5 text-xs text-text-dim"
          >
            <span class="rounded px-1 text-[0.6rem]" :class="typeClass(rule.type)">{{ rule.type }}</span>
            <span class="min-w-0 flex-1 truncate">{{ rule.owner }}</span>
            <span class="text-text-subtle">→</span>
            <span class="min-w-0 flex-1 truncate font-mono text-[0.65rem]">{{ rule.target }}</span>
            <span v-if="rule.comment" class="w-32 truncate text-[0.6rem] text-text-subtle" :title="rule.comment">{{ rule.comment }}</span>
          </div>
          <p v-if="!communityRules.length" class="p-4 text-center text-xs text-text-subtle">
            社区规则库未安装，点击上方「下载社区规则库」获取社区维护的数千条规则。
          </p>
        </template>
        <p v-else class="p-4 text-center text-xs text-text-subtle">该来源暂无规则（待社区规则库接入）。</p>
      </div>
      <!-- 冲突面板 -->
      <div v-if="conflicts.length" data-tour="rules-conflicts" data-explanation="规则冲突面板:两层规则互相矛盾时列在这里;点「刷新」重算" class="max-h-44 overflow-auto border-t border-border-base p-2">
        <div class="mb-1 flex items-center gap-2">
          <span class="text-[0.65rem] font-bold text-accent-danger">规则冲突（{{ conflicts.length }}）</span>
          <button class="ml-auto flex items-center rounded bg-bg-muted p-0.5 text-[0.6rem] hover:bg-bg-hover" title="重新计算规则冲突" @click="modStore.loadRuleConflicts()"><AppIcon name="refresh" :size="11" /></button>
        </div>
        <div v-for="conflict in conflicts" :key="conflict.id" class="mb-1 rounded border border-accent-danger/30 bg-accent-danger/5 p-1.5 text-[0.6rem]">
          <span class="rounded bg-accent-danger/15 px-1 font-bold">{{ conflict.type }}</span>
          <span class="ml-1 text-text-dim">{{ conflict.message }}</span>
        </div>
      </div>
    </section>

    <!-- 右：编辑器 / 详情 -->
    <section class="flex flex-col rounded-md border border-border-base bg-bg-surface">
      <div class="border-b border-border-base px-3 py-2 text-xs font-bold text-text-dim">
        {{ activeSource === 'user' ? '添加用户规则' : '规则详情' }}
      </div>
      <div class="flex-1 overflow-y-auto p-3 text-xs text-text-dim">
        <!-- 用户规则编辑器 -->
        <div v-if="activeSource === 'user'" class="space-y-2">
          <div>
            <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">所属模组 (packageId)</p>
            <input
              v-model="form.owner"
              type="text"
              list="mod-pids"
              placeholder="如 unlimitedhugs.hugslib"
              class="w-full rounded-md border border-border-base bg-bg-inset px-2 py-1.5 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
            />
            <datalist id="mod-pids">
              <option v-for="mod in modStore.activeMods" :key="mod.packageId" :value="mod.packageId" />
            </datalist>
          </div>
          <div>
            <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">规则类型</p>
            <select v-model="form.type" class="w-full rounded-md border border-border-base bg-bg-inset px-2 py-1.5 text-xs text-text-main outline-none">
              <option value="loadAfter">loadAfter（在目标之后加载）</option>
              <option value="loadBefore">loadBefore（在目标之前加载）</option>
              <option value="incompatibleWith">incompatibleWith（不兼容）</option>
            </select>
          </div>
          <div>
            <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">目标模组 (packageId)</p>
            <input
              v-model="form.target"
              type="text"
              list="mod-pids"
              placeholder="如 brrainz.harmony"
              class="w-full rounded-md border border-border-base bg-bg-inset px-2 py-1.5 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
            />
          </div>
          <div>
            <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">备注 / comment(可选,规则页可见)</p>
            <input
              v-model="form.comment"
              type="text"
              placeholder="为什么加这条规则"
              class="w-full rounded-md border border-border-base bg-bg-inset px-2 py-1.5 text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
            />
          </div>
          <button
            type="button"
            class="flex w-full items-center justify-center gap-1 rounded-md bg-accent-primary/90 px-2 py-1.5 text-xs font-bold text-on-accent-primary hover:bg-accent-primary"
            @click="addRule"
          ><AppIcon name="plus" :size="12" />添加规则</button>
          <p class="text-[0.65rem] leading-4 text-text-subtle">
            用户规则参与自动排序、冲突检测和 MCP 工具（get_mod_rules / diagnose_load_order）。
          </p>
        </div>
        <!-- 模组规则详情 -->
        <template v-else>
          <p v-if="!selected" class="text-text-subtle">从列表中选择一条规则查看详情。</p>
          <div v-else>
            <dl class="space-y-1.5">
              <div class="flex"><dt class="w-16 shrink-0 text-text-subtle">类型</dt><dd>{{ selected.type }}</dd></div>
              <div class="flex"><dt class="w-16 shrink-0 text-text-subtle">所属模组</dt><dd class="min-w-0 break-all">{{ selected.owner }}</dd></div>
              <div class="flex"><dt class="w-16 shrink-0 text-text-subtle">目标</dt><dd class="min-w-0 break-all font-mono text-[0.65rem]">{{ selected.target }}</dd></div>
              <div class="flex"><dt class="w-16 shrink-0 text-text-subtle">来源</dt><dd>模组自带（About.xml / 依赖声明）</dd></div>
            </dl>
            <div class="mt-2 flex gap-1">
              <button
                type="button"
                class="flex items-center gap-1 rounded-md bg-bg-inset px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
                @click="locate(selected.owner)"
              ><AppIcon name="pin" :size="11" />定位所属模组</button>
              <button
                type="button"
                class="flex items-center gap-1 rounded-md bg-bg-inset px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
                @click="locate(selected.target)"
              ><AppIcon name="pin" :size="11" />定位目标模组</button>
            </div>
            <p v-if="!targetKnown" class="mt-2 rounded-md border border-accent-warn/30 bg-accent-warn/10 p-1.5 text-[0.65rem] text-accent-warn">
              目标模组不在当前启用列表中。
            </p>
          </div>
        </template>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'
import { toast } from '../lib/toast'
import AppIcon from '../components/AppIcon.vue'

const modStore = useModStore()
const ui = useUiStore()
onMounted(() => {
  modStore.loadWorkspace()
  modStore.loadUserRules()
  modStore.loadCommunityRulesDb()
  modStore.loadRuleConflicts()
  void loadRulesDbInfo()
})

const rulesDbInfo = ref(null)
const rulesDbSummary = computed(() => {
  const info = rulesDbInfo.value
  if (!info) return '社区规则库状态读取中…'
  if (!info.installed) return '社区规则库未安装'
  const updated = info.updated_at ? new Date(info.updated_at * 1000).toLocaleDateString() : '—'
  return `${info.entry_count} 条规则 · ${info.stale ? '已过期' : '新鲜'} · 更新于 ${updated}`
})

async function loadRulesDbInfo() {
  rulesDbInfo.value = await modStore.rulesDbStatus()
}

async function updateRulesDb() {
  const res = await modStore.rulesDbUpdate()
  if (res?.ok) {
    await loadRulesDbInfo()
    await modStore.loadCommunityRulesDb()
  }
}

const activeSource = ref('mod')
const query = ref('')
const selectedIndex = ref(null)
const form = reactive({ owner: '', type: 'loadAfter', target: '', comment: '' })
const editing = ref(false)
const editKey = ref('')
const editComment = ref('')

function startEdit(rule) {
  editKey.value = `${rule.owner}|${rule.type}|${rule.target}`
  editComment.value = rule.comment || ''
  editing.value = true
}

async function saveEdit(rule) {
  const res = await modStore.setUserRuleMeta(rule.owner, rule.type, rule.target, editComment.value)
  if (res?.ok) {
    editing.value = false
    toast.success('备注已保存')
  }
}

const sources = computed(() => [
  { id: 'mod', label: '模组自带', count: rules.value.length },
  { id: 'user', label: '用户', count: modStore.userRules.length },
  { id: 'community', label: '社区库', count: modStore.communityRules.length },
  { id: 'builtin', label: '内置', count: 0 },
  { id: 'dynamic', label: '动态（会话）', count: 0 },
])

const communityRules = computed(() => modStore.communityRules || [])
const conflicts = computed(() => modStore.ruleConflicts || [])

const rules = computed(() => {
  const list = []
  for (const mod of modStore.activeMods) {
    for (const target of mod.loadAfter || []) {
      list.push({ type: 'loadAfter', owner: mod.packageId, target })
    }
    for (const target of mod.loadBefore || []) {
      list.push({ type: 'loadBefore', owner: mod.packageId, target })
    }
    for (const target of mod.incompatibleWith || []) {
      list.push({ type: 'incompatibleWith', owner: mod.packageId, target })
    }
    for (const target of mod.dependencies || []) {
      if (!(mod.loadAfter || []).includes(target)) {
        list.push({ type: 'depends', owner: mod.packageId, target })
      }
    }
  }
  return list
})

const visibleRules = computed(() => {
  const normalized = query.value.trim().toLowerCase()
  if (!normalized) return rules.value
  return rules.value.filter(
    (rule) => rule.owner.toLowerCase().includes(normalized) || rule.target.toLowerCase().includes(normalized)
  )
})

const selected = computed(() => visibleRules.value[selectedIndex.value] || null)
const targetKnown = computed(() =>
  selected.value ? modStore.activeIds.includes(selected.value.target) : false
)

function select(index) {
  selectedIndex.value = index
}

async function addRule() {
  if (!form.owner.trim() || !form.target.trim()) {
    toast.warning('所属模组和目标都不能为空')
    return
  }
  const res = await modStore.addUserRule(form.owner, form.type, form.target, form.comment)
  if (res?.ok) {
    form.owner = ''
    form.target = ''
    form.comment = ''
  }
}

function locate(packageId) {
  if (!modStore.activeIds.includes(packageId)) {
    toast.warning(`${packageId} 不在当前启用列表中`)
    return
  }
  ui.locateMod(packageId)
}

function typeClass(type) {
  return {
    loadAfter: 'bg-accent-cool/15 text-accent-cool',
    loadBefore: 'bg-accent-primary/15 text-accent-primary',
    incompatibleWith: 'bg-accent-danger/15 text-accent-danger',
    depends: 'bg-bg-active text-text-dim',
  }[type] || 'bg-bg-active text-text-dim'
}
</script>

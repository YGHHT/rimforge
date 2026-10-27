<template>
  <div class="flex h-full w-full flex-col rounded-md border border-border-base bg-bg-surface">
    <div class="flex gap-1 border-b border-border-base p-1">
      <TabButton v-for="tab in tabs" :key="tab.id" :active="active === tab.id" @click="active = tab.id">
        {{ tab.label }}
      </TabButton>
      <button
        v-if="active === 'history' || active === 'backup'"
        type="button"
        class="ml-auto mr-1 self-center rounded-md bg-bg-muted px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
        @click="modStore.loadSnapshots()"
      >刷新</button>
    </div>

    <!-- 历史快照 -->
    <div v-if="active === 'history'" class="flex-1 overflow-y-auto p-2">
      <p v-if="!modStore.snapshots.length" class="p-4 text-center text-xs text-text-subtle">
        暂无快照。每次保存排序都会自动创建一份，可随时回滚。
      </p>
      <div
        v-for="snapshot in modStore.snapshots"
        :key="snapshot.snapshot_id"
        class="mb-1.5 flex items-center gap-2 rounded-md border border-border-base bg-bg-muted px-3 py-2"
      >
        <div class="min-w-0 flex-1">
          <p class="truncate font-mono text-[0.65rem] text-text-main">{{ snapshot.snapshot_id }}</p>
          <p class="text-[0.6rem] text-text-subtle">
            {{ formatTime(snapshot.created_at) }} · {{ snapshot.reason }} · 来源 {{ snapshot.source }} · {{ snapshot.active_ids?.length || 0 }} 项
          </p>
        </div>
        <button
          type="button"
          class="rounded-md bg-bg-inset px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
          title="复制该快照的 packageId 清单"
          @click="copyOrder(snapshot)"
        >复制清单</button>
        <button
          type="button"
          class="rounded-md bg-bg-inset px-2 py-1 text-[0.65rem] font-bold text-accent-warn hover:bg-accent-warn/15"
          @click="restore(snapshot)"
        >恢复</button>
      </div>
    </div>

    <!-- 备份（按时间分档） -->
    <div v-else-if="active === 'backup'" class="flex-1 overflow-y-auto p-2">
      <p v-if="!modStore.snapshots.length" class="p-4 text-center text-xs text-text-subtle">暂无备份文件。</p>
      <template v-for="group in groupedSnapshots" :key="group.label">
        <p class="mb-1 mt-2 px-1 text-[0.65rem] font-bold text-text-subtle">{{ group.label }}（{{ group.items.length }}）</p>
        <div
          v-for="snapshot in group.items"
          :key="snapshot.snapshot_id"
          class="mb-1 flex items-center gap-2 rounded-md border border-border-base bg-bg-muted px-3 py-2"
        >
          <p class="min-w-0 flex-1 truncate font-mono text-[0.65rem] text-text-dim">{{ snapshot.file }}</p>
          <p class="text-[0.6rem] text-text-subtle">{{ formatTime(snapshot.created_at) }}</p>
        </div>
      </template>
    </div>

    <!-- 导入导出 -->
    <div v-else-if="active === 'io'" class="flex-1 overflow-y-auto p-4">
      <div class="mx-auto w-full max-w-2xl space-y-3">
        <div class="rounded-md border border-border-base bg-bg-muted p-3">
          <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">导出当前排序（复制到剪贴板）</p>
          <div class="flex gap-1.5">
            <button type="button" class="rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main" @click="modStore.exportOrder('text')">文本列表</button>
            <button type="button" class="rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main" @click="modStore.exportOrder('json')">JSON</button>
            <button type="button" class="rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main" @click="modStore.exportOrder('csv')">CSV</button>
            <button type="button" class="rounded-md bg-accent-cool/15 px-2.5 py-1 text-xs font-bold text-accent-cool hover:bg-accent-cool/25" title="六格式完整导入导出在传输页" @click="ui.navigate('transfer')">完整传输 →</button>
          </div>
        </div>
        <div class="rounded-md border border-border-base bg-bg-muted p-3">
          <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">导入排序（粘贴 文本 / JSON / CSV，未识别项跳过）</p>
          <textarea
            v-model="importText"
            rows="5"
            placeholder="每行一个 packageId，或粘贴 {&quot;activeMods&quot;: [...]}"
            class="w-full rounded-md border border-border-base bg-bg-inset px-2 py-1.5 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
          ></textarea>
          <div class="mt-2 flex items-center gap-2">
            <button type="button" class="rounded-md bg-accent-primary/90 px-2.5 py-1 text-xs font-bold text-on-accent-primary hover:bg-accent-primary" @click="doImport">应用导入</button>
            <button type="button" class="rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main" @click="importText = ''">清空</button>
          </div>
        </div>
        <div class="rounded-md border border-border-base bg-bg-muted p-3">
          <p class="mb-1.5 text-[0.65rem] font-bold text-text-subtle">更多格式（待接入）</p>
          <div class="flex flex-wrap gap-1">
            <span v-for="format in pendingFormats" :key="format" class="rounded bg-bg-active px-1.5 py-0.5 text-[0.6rem] text-text-subtle">{{ format }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 分享码 -->
    <div v-else class="flex-1 overflow-y-auto p-4">
      <div class="mx-auto w-full max-w-2xl space-y-3">
        <div class="rounded-md border border-border-base bg-bg-muted p-3">
          <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">生成分享码（当前启用顺序）</p>
          <button
            type="button"
            class="rounded-md bg-accent-primary/90 px-2.5 py-1 text-xs font-bold text-on-accent-primary hover:bg-accent-primary"
            @click="generateShare"
          >生成 RC- 分享码</button>
          <div v-if="shareCode" class="mt-2 rounded-md border border-border-base bg-bg-inset p-2">
            <code class="block break-all font-mono text-[0.65rem] text-text-main">{{ shareCode }}</code>
            <button type="button" class="mt-1 text-[0.65rem] text-accent-cool underline" @click="copyShare">复制分享码</button>
          </div>
        </div>
        <div class="rounded-md border border-border-base bg-bg-muted p-3">
          <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">导入分享码（未识别的模组会跳过并提示）</p>
          <textarea
            v-model="shareInput"
            rows="3"
            placeholder="粘贴 RC- 开头的分享码"
            class="w-full rounded-md border border-border-base bg-bg-inset px-2 py-1.5 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
          ></textarea>
          <button
            type="button"
            class="mt-2 rounded-md bg-accent-primary/90 px-2.5 py-1 text-xs font-bold text-on-accent-primary hover:bg-accent-primary"
            @click="applyShare"
          >应用分享码</button>
        </div>
        <p class="text-[0.65rem] leading-4 text-text-subtle">
          分享码是压缩后的模组顺序，只包含 packageId 清单，不含规则；接收方需要已安装其中模组才能完整还原。
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'
import { toast } from '../lib/toast'
import TabButton from '../components/TabButton.vue'

const modStore = useModStore()
const ui = useUiStore()
onMounted(() => modStore.loadSnapshots())

const tabs = [
  { id: 'history', label: '历史快照' },
  { id: 'backup', label: '备份' },
  { id: 'io', label: '导入导出' },
  { id: 'share', label: '分享码' },
]
const active = ref('history')
const importText = ref('')

const pendingFormats = ['ModsConfig.xml 直读', 'ModList.xml', 'RML 快照互换', 'RimPy 格式', 'Workshop ID 列表', '存档内嵌清单']

async function doImport() {
  if (!importText.value.trim()) {
    toast.warning('请先粘贴要导入的内容')
    return
  }
  await modStore.importOrder(importText.value)
}

const shareCode = ref('')
const shareInput = ref('')

async function generateShare() {
  const res = await modStore.makeShareCode()
  if (res?.code) {
    shareCode.value = res.code
    toast.success(`已生成 ${res.count} 项的分享码`)
  }
}

async function copyShare() {
  try {
    await navigator.clipboard.writeText(shareCode.value)
    toast.success('分享码已复制')
  } catch {
    toast.error('剪贴板不可用')
  }
}

async function applyShare() {
  if (!shareInput.value.trim()) {
    toast.warning('请先粘贴分享码')
    return
  }
  await modStore.applyShareCode(shareInput.value)
}

async function restore(snapshot) {
  if (!window.confirm(`恢复快照 ${snapshot.snapshot_id}？当前排序会先自动备份。`)) return
  await modStore.restoreSnapshot(snapshot.snapshot_id)
}

async function copyOrder(snapshot) {
  const text = (snapshot.active_ids || []).join('\n')
  if (!text) {
    toast.warning('该快照没有模组清单')
    return
  }
  try {
    await navigator.clipboard.writeText(text)
    toast.success(`已复制 ${snapshot.active_ids.length} 行 packageId`)
  } catch {
    toast.error('剪贴板不可用')
  }
}

const groupedSnapshots = computed(() => {
  const groups = [
    { label: '今天', items: [] },
    { label: '更早', items: [] },
  ]
  const today = new Date().toISOString().slice(0, 10)
  for (const snapshot of modStore.snapshots) {
    const day = String(snapshot.created_at || '').slice(0, 10)
    if (day === today) groups[0].items.push(snapshot)
    else groups[1].items.push(snapshot)
  }
  return groups.filter((group) => group.items.length)
})

function formatTime(value) {
  if (!value) return '—'
  return String(value).replace('T', ' ').slice(0, 19)
}
</script>

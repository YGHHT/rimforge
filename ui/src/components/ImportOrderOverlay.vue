<template>
  <div class="fixed inset-0 z-40 flex items-center justify-center bg-black/40 p-6" @click.self="$emit('close')">
    <div class="flex max-h-full w-full max-w-2xl flex-col rounded-md border border-border-strong bg-bg-elevated shadow-xl">
      <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
        <span class="text-xs font-bold">{{ t('导入清单') }}</span>
        <span class="text-[0.65rem] text-text-subtle">{{ t('只进不出:ModList.xml / RimWorld .rml / 存档 .rws / RimPy XML / RimSort JSON / 纯文本 / RC- 分享码 等十格式自动识别') }}</span>
        <button type="button" class="ml-auto rounded px-1.5 text-xs text-text-dim hover:bg-bg-hover hover:text-text-main" @click="$emit('close')">×</button>
      </div>

      <div class="flex min-h-0 flex-1 flex-col overflow-auto p-2">
        <div
          class="rounded-md border-2 border-dashed p-2.5 text-center text-[0.7rem] text-text-subtle"
          :class="dragging ? 'border-accent-cool/60 bg-accent-cool/5' : 'border-border-base/60'"
          @dragover.prevent="dragging = true"
          @dragleave="dragging = false"
          @drop.prevent="onDrop"
        > {{ t('拖放文件到此处，或') }} <button type="button" class="text-accent-cool hover:underline" @click="pickFile">{{ t('选择文件') }}</button>
          <input ref="fileInput" type="file" accept=".xml,.rml,.rws,.json,.txt,.list" class="hidden" @change="onFile" />
        </div>
        <textarea
          v-model="importText"
          rows="6"
          :placeholder="t('粘贴清单内容，格式自动识别')"
          class="mt-2 min-h-[110px] w-full resize-none rounded-md border border-border-base bg-bg-inset p-2 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
        ></textarea>
        <div class="mt-2 flex items-center gap-2">
          <span class="text-[0.65rem] text-text-subtle">{{ t('识别格式') }}</span>
          <span class="rounded bg-bg-muted px-1.5 py-0.5 text-[0.65rem] font-bold">{{ formatLabel }}</span>
          <button type="button" class="ml-auto rounded bg-bg-muted px-2 py-1 text-[0.65rem] hover:bg-bg-hover" @click="pasteFromClipboard">{{ t('从剪贴板粘贴') }}</button>
        </div>
        <div v-if="importPreview" class="mt-2 rounded border border-border-base/50 bg-bg-deep/60 p-2 text-[0.65rem]">
          <div class="mb-1">{{ t('可解析') }} <b>{{ importPreview.resolved.length }}</b> {{ t('项，未知') }} <b class="text-accent-warn">{{ importPreview.unknown.length }}</b> {{ t('项') }}</div>
          <div class="max-h-28 overflow-auto font-mono text-[0.6rem] text-text-subtle">
            <div v-for="pid in importPreview.resolved.slice(0, 60)" :key="pid">{{ pid }}</div>
            <div v-for="entry in importPreview.unknown.slice(0, 20)" :key="entry" class="text-accent-warn">{{ t('未知：') }}{{ entry }}</div>
          </div>
        </div>
      </div>

      <div class="flex items-center gap-1 border-t border-border-base p-2">
        <span class="text-[0.6rem] text-text-subtle">{{ t('应用前会自动快照，可随时回滚') }}</span>
        <div class="ml-auto flex gap-1">
          <button type="button" class="rounded bg-bg-muted px-3 py-1.5 text-[0.7rem] hover:bg-bg-hover" @click="runImport(false)">{{ t('预览') }}</button>
          <button type="button" class="rounded bg-bg-active px-3 py-1.5 text-[0.7rem] font-bold hover:opacity-80" @click="runImport(true)">{{ t('应用') }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
// 排序页「导入清单」浮层:原传输页导入半边迁入(16→11 折叠,docs/pages-spec.md §11)。
// 只进不出:这里只有导入;对外仅保留排序页的「复制排序」纯文本。
import { inject, computed, ref, watch } from 'vue'
import { useModStore } from '../stores/mods'
import { toast } from '../lib/toast'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const props = defineProps({ preset: { type: String, default: '' } })

defineEmits(['close'])

const modStore = useModStore()

const FORMAT_LABELS = {
  share_code: t('RC- 分享码'),
  rimsort_json: 'JSON（RimSort）',
  modlist_xml: 'ModList.xml',
  rml: t('RimWorld .rml 列表'),
  savegame: t('RimWorld 存档 (.rws)'),
  rimpy_xml: 'RimPy XML',
  text: t('纯文本 / 序号 CSV / packageId 列表'),
}

const importText = ref(props.preset || '')
watch(
  () => props.preset,
  (value) => {
    if (value) importText.value = value
  },
)
const dragging = ref(false)
const fileInput = ref(null)
const importPreview = ref(null)

// 格式按文本即时识别，规则与后端 detect_format 一致
const detectedFormat = computed(() => detectFormat(importText.value))
const formatLabel = computed(() => (importText.value.trim() ? FORMAT_LABELS[detectedFormat.value] : '—'))

// 文本改动后，旧的预览结果失效
watch(importText, () => {
  importPreview.value = null
})

function detectFormat(text) {
  const clean = text.replace(/^\uFEFF/, '').trim()
  if (!clean) return ''
  if (clean.startsWith('RC-')) return 'share_code'
  if (clean.startsWith('{') || clean.startsWith('[')) return 'rimsort_json'
  if (clean.startsWith('<')) {
    const head = clean.slice(0, 600).toLowerCase()
    if (head.includes('savegame')) return 'savegame'
    if (head.includes('savedmodlist') || head.includes('modsteamids')) return 'rml'
    return head.includes('modsconfigdata') || head.includes('activemods') ? 'modlist_xml' : 'rimpy_xml'
  }
  return 'text'
}

// 序号,packageId（CSV）：序号必须从 1 连续递增才会去掉，避免误伤逗号分隔的工坊 ID
function normalizeCsv(text) {
  const lines = text.split(/\r?\n/).map((line) => line.trim()).filter(Boolean)
  const numbered = lines.length > 0 && lines.every((line, index) => line.startsWith(`${index + 1},`))
  return numbered ? lines.map((line) => line.slice(line.indexOf(',') + 1).trim()).join('\n') : text
}

// 后端 RimSort JSON 读取器只接受对象，裸数组在前端包成 { activeMods: [...] }
function buildPayload(text, format) {
  if (format === 'rimsort_json' && text.startsWith('[')) {
    return JSON.stringify({ activeMods: JSON.parse(text) })
  }
  if (format === 'text') return normalizeCsv(text)
  return text
}

async function runImport(apply) {
  const text = importText.value.trim()
  if (!text) {
    toast.warning(t('请先粘贴、拖入或选择清单内容'))
    return
  }
  let payload
  try {
    payload = buildPayload(text, detectedFormat.value)
  } catch (error) {
    toast.error(t('JSON 解析失败：{n0}', { n0: error.message }))
    return
  }
  // apply=true 时 store 会自行提示成功并刷新工作区，这里只处理失败与预览
  const res = await modStore.importOrderV2(detectedFormat.value, payload, apply)
  if (res?.ok) importPreview.value = res
  else if (res?.error) toast.error(res.error.message)
  else if (res?.debug) toast.info(t('调试模式下不可导入'))
}

function pickFile() {
  fileInput.value?.click()
}

function onDrop(event) {
  dragging.value = false
  const file = event.dataTransfer?.files?.[0]
  if (file) readFile(file)
}

function onFile(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (file) readFile(file)
}

async function readFile(file) {
  importText.value = await file.text()
  await runImport(false)
}

async function pasteFromClipboard() {
  try {
    importText.value = await navigator.clipboard.readText()
  } catch {
    toast.error(t('无法读取剪贴板'))
    return
  }
  await runImport(false)
}
</script>

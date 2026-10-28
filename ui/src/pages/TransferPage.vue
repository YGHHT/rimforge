<template>
  <div class="flex h-full w-full flex-col gap-1 overflow-auto p-1">
    <div class="flex items-center gap-2 rounded-md border border-border-base bg-bg-surface px-3 py-2">
      <span class="text-xs font-bold">传输</span>
      <span class="text-[0.65rem] text-text-subtle">清单导入导出：ModList.xml / RimPy XML / RimSort JSON / packageId 列表 / 纯文本 / RC- 分享码 / JSON / CSV。模组包 zip 在下方</span>
    </div>

    <div class="flex min-h-[320px] flex-1 gap-1">
      <!-- 导入 -->
      <div class="flex min-w-0 flex-1 flex-col rounded-md border border-border-base bg-bg-surface">
        <div class="border-b border-border-base px-3 py-2 text-xs font-bold">导入清单</div>
        <div
          class="m-2 rounded-md border-2 border-dashed p-2.5 text-center text-[0.7rem] text-text-subtle"
          :class="dragging ? 'border-accent-cool/60 bg-accent-cool/5' : 'border-border-base/60'"
          @dragover.prevent="dragging = true"
          @dragleave="dragging = false"
          @drop.prevent="onDrop"
        >
          拖放文件到此处，或
          <button type="button" class="text-accent-cool hover:underline" @click="pickFile">选择文件</button>
          <input ref="fileInput" type="file" class="hidden" @change="onFile" />
        </div>
        <textarea
          v-model="importText"
          rows="6"
          placeholder="粘贴清单内容，格式自动识别"
          class="mx-2 min-h-[120px] flex-1 resize-none rounded-md border border-border-base bg-bg-inset p-2 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
        ></textarea>
        <div class="mx-2 mt-2 flex items-center gap-2">
          <span class="text-[0.65rem] text-text-subtle">识别格式</span>
          <span class="rounded bg-bg-muted px-1.5 py-0.5 text-[0.65rem] font-bold">{{ formatLabel }}</span>
          <button type="button" class="ml-auto rounded bg-bg-muted px-2 py-1 text-[0.65rem] hover:bg-bg-hover" @click="pasteFromClipboard">从剪贴板粘贴</button>
        </div>
        <div class="m-2 flex gap-1">
          <button type="button" class="rounded bg-bg-muted px-3 py-1.5 text-[0.7rem] hover:bg-bg-hover" @click="runImport(false)">预览</button>
          <button type="button" class="rounded bg-bg-active px-3 py-1.5 text-[0.7rem] font-bold hover:opacity-80" @click="runImport(true)">应用</button>
        </div>
        <div v-if="importPreview" class="mx-2 mb-2 rounded border border-border-base/50 bg-bg-deep/60 p-2 text-[0.65rem]">
          <div class="mb-1">可解析 <b>{{ importPreview.resolved.length }}</b> 项，未知 <b class="text-accent-warn">{{ importPreview.unknown.length }}</b> 项</div>
          <div class="max-h-32 overflow-auto font-mono text-[0.6rem] text-text-subtle">
            <div v-for="pid in importPreview.resolved.slice(0, 60)" :key="pid">{{ pid }}</div>
            <div v-for="entry in importPreview.unknown.slice(0, 20)" :key="entry" class="text-accent-warn">未知：{{ entry }}</div>
          </div>
        </div>
      </div>

      <!-- 导出 -->
      <div class="flex w-[360px] shrink-0 flex-col rounded-md border border-border-base bg-bg-surface">
        <div class="border-b border-border-base px-3 py-2 text-xs font-bold">导出清单</div>
        <div class="p-2">
          <label
            v-for="fmt in formats"
            :key="fmt.value"
            class="mb-1 flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 text-[0.7rem] hover:bg-bg-hover"
            :class="{ 'bg-bg-active': exportFormat === fmt.value }"
          >
            <input v-model="exportFormat" type="radio" :value="fmt.value" />
            <span class="font-bold">{{ fmt.label }}</span>
            <span class="text-text-subtle">{{ fmt.hint }}</span>
          </label>
        </div>
        <div class="mx-2 pb-2">
          <button type="button" class="w-full rounded bg-bg-active px-2 py-1.5 text-[0.7rem] font-bold hover:opacity-80" @click="doExport">生成并复制到剪贴板</button>
        </div>
        <pre v-if="exportText" class="mx-2 mb-2 max-h-48 overflow-auto whitespace-pre-wrap rounded bg-bg-deep p-2 font-mono text-[0.6rem]">{{ exportText }}</pre>
      </div>
    </div>

    <!-- 模组包 zip（原工具页迁入） -->
    <div class="grid grid-cols-1 gap-1 md:grid-cols-2">
      <div class="rounded-md border border-border-base bg-bg-surface p-3">
        <p class="mb-2 text-xs font-bold text-text-dim">导出模组为 zip</p>
        <div class="flex gap-1.5">
          <select v-model="zipPid" class="min-w-0 flex-1 rounded-md border border-border-base bg-bg-inset px-2 py-1.5 text-xs text-text-main outline-none">
            <option value="" disabled>选择模组</option>
            <option v-for="mod in exportable" :key="mod.packageId" :value="mod.packageId">{{ mod.name }}</option>
          </select>
          <button
            type="button"
            :disabled="!zipPid"
            class="rounded-md bg-bg-inset px-2.5 py-1.5 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main disabled:cursor-not-allowed disabled:text-text-disabled"
            @click="doExportZip"
          >导出</button>
        </div>
        <p class="mt-2 text-[0.6rem] text-text-subtle">写入 data/exports/。演示数据没有本地目录，无法导出。</p>
      </div>
      <div class="rounded-md border border-border-base bg-bg-surface p-3">
        <p class="mb-2 text-xs font-bold text-text-dim">导入模组 zip</p>
        <div class="flex gap-1.5">
          <input
            v-model="zipPath"
            type="text"
            placeholder="zip 文件完整路径"
            class="min-w-0 flex-1 rounded-md border border-border-base bg-bg-inset px-2 py-1.5 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
          />
          <button
            type="button"
            class="rounded-md bg-bg-inset px-2.5 py-1.5 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
            @click="doImportZip"
          >导入</button>
        </div>
        <p class="mt-2 text-[0.6rem] text-text-subtle">解压到本地 Mods 目录并重新扫描。</p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useModStore } from '../stores/mods'
import { toast } from '../lib/toast'

const modStore = useModStore()

const formats = [
  { value: 'modlist_xml', label: 'ModList.xml', hint: 'RimWorld 原生' },
  { value: 'rimpy_xml', label: 'RimPy XML', hint: 'loadOrder' },
  { value: 'rimsort_json', label: 'RimSort JSON', hint: 'activeMods' },
  { value: 'json', label: 'JSON', hint: '简版 activeMods' },
  { value: 'csv', label: 'CSV', hint: '序号,packageId' },
  { value: 'workshop_ids', label: 'packageId 列表', hint: '每行一个' },
  { value: 'text', label: '纯文本', hint: '每行一个' },
  { value: 'share_code', label: 'RC- 分享码', hint: 'RimCrow 兼容' },
]

const FORMAT_LABELS = {
  share_code: 'RC- 分享码',
  rimsort_json: 'JSON（RimSort）',
  modlist_xml: 'ModList.xml',
  rimpy_xml: 'RimPy XML',
  text: '纯文本 / 序号 CSV / packageId 列表',
}

const importText = ref('')
const dragging = ref(false)
const fileInput = ref(null)
const importPreview = ref(null)
const exportFormat = ref('rimsort_json')
const exportText = ref('')

// 格式按文本即时识别，规则与后端 detect_format 一致
const detectedFormat = computed(() => detectFormat(importText.value))
const formatLabel = computed(() => (importText.value.trim() ? FORMAT_LABELS[detectedFormat.value] : '—'))

// 文本改动后，旧的预览结果失效
watch(importText, () => {
  importPreview.value = null
})

function detectFormat(text) {
  const clean = text.trim()
  if (!clean) return ''
  if (clean.startsWith('RC-')) return 'share_code'
  if (clean.startsWith('{') || clean.startsWith('[')) return 'rimsort_json'
  if (clean.startsWith('<')) {
    const head = clean.slice(0, 400).toLowerCase()
    return head.includes('modsconfigdata') || head.includes('activemods') ? 'modlist_xml' : 'rimpy_xml'
  }
  return 'text'
}

// 序号,packageId（本页 CSV 导出格式）：序号必须从 1 连续递增才会去掉，避免误伤逗号分隔的工坊 ID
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
    toast.warning('请先粘贴、拖入或选择清单内容')
    return
  }
  let payload
  try {
    payload = buildPayload(text, detectedFormat.value)
  } catch (error) {
    toast.error(`JSON 解析失败：${error.message}`)
    return
  }
  // apply=true 时 store 会自行提示成功并刷新工作区，这里只处理失败与预览
  const res = await modStore.importOrderV2(detectedFormat.value, payload, apply)
  if (res?.ok) importPreview.value = res
  else if (res?.error) toast.error(res.error.message)
  else if (res?.demo) toast.info('演示模式下不可导入')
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
    toast.error('无法读取剪贴板')
    return
  }
  await runImport(false)
}

async function doExport() {
  // store.exportOrder 会自行复制到剪贴板并提示
  const res = await modStore.exportOrder(exportFormat.value)
  if (res?.text !== undefined) exportText.value = res.text
}

// ---- 模组包 zip ----
const zipPid = ref('')
const zipPath = ref('')
const exportable = computed(() =>
  [...modStore.activeMods, ...modStore.inactiveMods].filter((mod) => mod.packageId)
)

async function doExportZip() {
  const res = await modStore.exportModZip(zipPid.value)
  if (res?.ok) toast.success(`已导出：${res.path}（${formatBytes(res.bytes)}）`)
  else if (res?.error) toast.error(res.error.message)
}

async function doImportZip() {
  const path = zipPath.value.trim()
  if (!path) {
    toast.warning('请填写 zip 路径')
    return
  }
  // store.importModZip 自行提示结果并刷新
  await modStore.importModZip(path)
}

function formatBytes(value) {
  const bytes = Number(value) || 0
  if (bytes >= 1024 * 1024 * 1024) return `${(bytes / 1024 / 1024 / 1024).toFixed(2)} GB`
  if (bytes >= 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${bytes} B`
}
</script>

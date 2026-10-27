<template>
  <div class="flex h-full w-full flex-col gap-1 overflow-auto p-1">
    <div class="flex items-center gap-2 rounded-md border border-border-base bg-bg-surface px-3 py-2">
      <span class="text-xs font-bold">传输</span>
      <span class="text-[0.65rem] text-text-subtle">六格式导入导出：ModList.xml / RimPy XML / RimSort JSON / Workshop ID / 纯文本 / RC-</span>
    </div>

    <div class="flex flex-1 min-h-0 gap-1">
      <!-- 导入 -->
      <div class="flex min-w-0 flex-1 flex-col rounded-md border border-border-base bg-bg-surface">
        <div class="border-b border-border-base px-3 py-2 text-xs font-bold">导入</div>
        <div
          class="m-2 flex-1 rounded-md border-2 border-dashed border-border-base/60 p-3 text-center text-[0.7rem] text-text-subtle"
          :class="{ 'border-blue-400/60 bg-blue-400/5': dragging }"
          @dragover.prevent="dragging = true"
          @dragleave="dragging = false"
          @drop.prevent="onDrop"
        >
          拖放文件到此处，或
          <button class="text-blue-400 hover:underline" @click="pickFile">选择文件</button>
          <input ref="fileInput" type="file" class="hidden" @change="onFile" />
        </div>
        <div class="mx-2 mb-2 flex items-center gap-2">
          <span class="text-[0.65rem] text-text-subtle">格式：</span>
          <span class="rounded bg-bg-muted px-1.5 py-0.5 text-[0.65rem] font-bold">{{ detectedFormat || '自动识别' }}</span>
          <button class="ml-auto rounded bg-bg-muted px-2 py-1 text-[0.65rem] hover:bg-bg-hover" @click="pasteImport">从剪贴板粘贴</button>
        </div>
        <div v-if="importPreview" class="mx-2 mb-2 rounded border border-border-base/50 bg-bg-deep/60 p-2 text-[0.65rem]">
          <div class="mb-1">识别到 <b>{{ importPreview.resolved.length }}</b> 项可解析，<b class="text-amber-400">{{ importPreview.unknown.length }}</b> 项未知</div>
          <div class="max-h-32 overflow-auto font-mono text-[0.6rem] text-text-subtle">
            <div v-for="pid in importPreview.resolved.slice(0, 50)" :key="pid">{{ pid }}</div>
          </div>
        </div>
        <div class="mx-2 mb-2 flex gap-1">
          <button class="rounded bg-bg-muted px-3 py-1.5 text-[0.7rem] hover:bg-bg-hover" @click="doImport(false)">预览</button>
          <button class="rounded bg-bg-active px-3 py-1.5 text-[0.7rem] font-bold hover:opacity-80" @click="doImport(true)">应用</button>
        </div>
      </div>

      <!-- 导出 -->
      <div class="flex w-[380px] shrink-0 flex-col rounded-md border border-border-base bg-bg-surface">
        <div class="border-b border-border-base px-3 py-2 text-xs font-bold">导出</div>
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
        <div class="mx-2 flex gap-1 pb-2">
          <button class="flex-1 rounded bg-bg-active px-2 py-1.5 text-[0.7rem] font-bold hover:opacity-80" @click="doExport">生成并复制</button>
        </div>
        <pre v-if="exportText" class="mx-2 mb-2 max-h-40 overflow-auto rounded bg-bg-deep p-2 text-[0.6rem]">{{ exportText }}</pre>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useModStore } from '../stores/mods'
import { toast } from '../lib/toast'

const modStore = useModStore()
const dragging = ref(false)
const fileInput = ref(null)
const importText = ref('')
const detectedFormat = ref('')
const importPreview = ref(null)
const exportFormat = ref('rimsort_json')
const exportText = ref('')

const formats = [
  { value: 'modlist_xml', label: 'ModList.xml', hint: 'RimWorld 原生' },
  { value: 'rimpy_xml', label: 'RimPy XML', hint: 'loadOrder' },
  { value: 'rimsort_json', label: 'RimSort JSON', hint: 'activeMods' },
  { value: 'workshop_ids', label: 'Workshop ID 列表', hint: '纯 ID' },
  { value: 'text', label: '纯文本', hint: '每行一个' },
  { value: 'share_code', label: 'RC- 分享码', hint: 'RimCrow 兼容' },
]

function onDrop(event) {
  dragging.value = false
  const file = event.dataTransfer?.files?.[0]
  if (file) readFile(file)
}

function pickFile() {
  fileInput.value?.click()
}

function onFile(event) {
  const file = event.target?.files?.[0]
  if (file) readFile(file)
}

async function readFile(file) {
  importText.value = await file.text()
  detect()
  await doImport(false)
}

function detect() {
  const text = importText.value.trim()
  if (text.startsWith('RC-')) detectedFormat.value = 'share_code'
  else if (text.startsWith('{') || text.startsWith('[')) detectedFormat.value = 'rimsort_json'
  else if (text.startsWith('<')) {
    const head = text.slice(0, 400).toLowerCase()
    detectedFormat.value = head.includes('modsconfigdata') || head.includes('activemods') ? 'modlist_xml' : 'rimpy_xml'
  } else detectedFormat.value = 'text'
}

async function pasteImport() {
  try {
    importText.value = await navigator.clipboard.readText()
    detect()
    await doImport(false)
  } catch {
    toast.error('无法读取剪贴板')
  }
}

async function doImport(apply) {
  if (!importText.value.trim()) {
    toast.warning('没有可导入的内容')
    return
  }
  if (!detectedFormat.value) detect()
  const res = await modStore.importOrderV2(detectedFormat.value, importText.value, apply)
  if (res?.ok) {
    importPreview.value = res
    if (apply) {
      toast.success(`已应用 ${res.resolved.length} 项${res.unknown.length ? `，${res.unknown.length} 项未知跳过` : ''}`)
    }
  } else if (res?.error) toast.error(res.error.message)
}

async function doExport() {
  const res = await modStore.exportOrder(exportFormat.value)
  if (res?.text !== undefined) {
    exportText.value = res.text
    if (exportFormat.value === 'share_code') {
      toast.success(`分享码已生成（${res.count} 项）`)
    } else {
      try {
        await navigator.clipboard.writeText(res.text)
        toast.success(`已复制 ${res.count} 项（${exportFormat.value}）`)
      } catch {
        toast.warning('复制失败，但内容已生成')
      }
    }
  }
}
</script>

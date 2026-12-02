<template>
  <div class="flex h-full w-full flex-col gap-1 overflow-auto p-1">
    <div class="flex items-center gap-2 rounded-md border border-border-base bg-bg-surface px-3 py-2">
      <span class="text-xs font-bold">{{ t('贴图优化') }}</span>
      <span class="text-[0.65rem] text-text-subtle">{{ t('PNG → DDS/ZSTD 完整管线(todds 编码);原图永不改动,输出为同目录旁路文件') }}</span>
      <span
        class="flex shrink-0 items-center gap-1 rounded px-1.5 py-0.5 text-[0.6rem] font-bold"
        :class="toddsState.installed ? 'bg-accent-success/15 text-accent-success' : 'bg-accent-warn/15 text-accent-warn'"
        :title="t('todds 是 DDS 编码引擎,首次使用需下载(仅 Windows)')"
      >
        <AppIcon :name="toddsState.installed ? 'check' : 'download'" :size="11" />
        todds {{ toddsState.installed ? toddsState.version || t('已就绪') : t('未下载') }}
      </span>
      <button
        v-if="!toddsState.installed"
        type="button"
        class="flex items-center gap-1 rounded bg-accent-primary px-2.5 py-1 text-[0.65rem] font-bold text-on-accent-primary hover:bg-accent-primary"
        :disabled="toddsDownloading"
        @click="downloadTodds"
      ><AppIcon name="download" :size="11" />{{ toddsWithText }}</button>
      <button
        class="ml-auto flex items-center gap-1 rounded bg-bg-muted px-3 py-1 text-[0.7rem] hover:bg-bg-hover disabled:cursor-not-allowed disabled:opacity-40"
        :disabled="task.running"
        :title="t('处理中禁用(统计数字不与处理状态打架)')"
        @click="loadMetrics"
      ><AppIcon name="refresh" :size="12" />{{ t('刷新统计') }}</button>
    </div>

    <!-- 选项卡:变更即存 settings.json,生成时按已存选项执行 -->
    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="mb-2 flex items-center gap-2">
        <span class="text-xs font-bold">{{ t('管线选项') }}</span>
        <span class="text-[0.6rem] text-text-subtle">{{ t('变更自动保存;点击「生成」按当前选项执行') }}</span>
      </div>
      <div class="grid grid-cols-2 gap-2 text-[0.7rem] lg:grid-cols-4">
        <label class="flex flex-col gap-1">
          <span class="text-[0.6rem] font-bold text-text-subtle">{{ t('输出格式') }}</span>
          <select v-model="options.output_format" class="rounded border border-border-base bg-bg-inset px-2 py-1 text-[0.7rem]" @change="saveOptions">
            <option value="dds">{{ t('DDS(推荐,游戏 1.6+ 原生读取)') }}</option>
            <option value="zstd">{{ t('DDS.ZSTD(更省磁盘,需 Image Opt)') }}</option>
          </select>
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-[0.6rem] font-bold text-text-subtle">{{ t('缩放比例') }}</span>
          <select v-model="scaleText" class="rounded border border-border-base bg-bg-inset px-2 py-1 text-[0.7rem]" @change="saveOptions">
            <option value="1">{{ t('不缩放(最稳,不损画质)') }}</option>
            <option value="0.8">{{ t('80%(轻度)') }}</option>
            <option value="0.75">{{ t('75%(轻度)') }}</option>
            <option value="0.6">{{ t('60%(均衡,推荐)') }}</option>
            <option value="0.5">{{ t('50%(均衡,推荐)') }}</option>
            <option value="0.4">{{ t('40%(激进)') }}</option>
            <option value="0.25">{{ t('25%(非常激进)') }}</option>
            <option value="0.2">{{ t('20%(非常激进)') }}</option>
          </select>
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-[0.6rem] font-bold text-text-subtle">{{ t('最小清晰度(缩放下限,px)') }}</span>
          <input v-model.number="options.max_size" type="number" min="0" step="16" class="rounded border border-border-base bg-bg-inset px-2 py-1 text-[0.7rem]" @change="saveOptions" />
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-[0.6rem] font-bold text-text-subtle">{{ t('处理方式') }}</span>
          <select v-model="options.process_mode" class="rounded border border-border-base bg-bg-inset px-2 py-1 text-[0.7rem]" @change="saveOptions">
            <option value="scaled_only_overwrite">{{ t('覆盖生成(推荐)') }}</option>
            <option value="all_skip_existing">{{ t('增量补齐(只补缺失)') }}</option>
            <option value="all_overwrite">{{ t('全部覆盖') }}</option>
          </select>
        </label>
      </div>
      <div class="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[0.65rem] text-text-dim">
        <label class="flex items-center gap-1.5">
          <input v-model="options.generate_mipmaps" type="checkbox" @change="saveOptions" /> {{ t('生成 Mipmap(远距离更平滑,体积略增)') }} </label>
        <label class="flex items-center gap-1.5" :title="t('过小(<最小清晰度)或过大(>2048px)的源图保留原尺寸不缩放')">
          <input v-model="options.skip_small_textures" type="checkbox" @change="saveOptions" /> {{ t('跳过超范围贴图') }} </label>
        <label class="flex items-center gap-1.5" :title="t('启动游戏前同步补齐启用列表的贴图输出(首次可能较久,完成后再启动)')">
          <input v-model="autoBeforeLaunch" type="checkbox" @change="saveAutoBeforeLaunch" /> {{ t('启动游戏前自动补齐') }} </label>
        <label class="flex items-center gap-1.5" :title="t('RimSort todds_dry_run 语义:只扫描并报告待生成数量,不写任何文件')">
          <input v-model="options.dry_run" type="checkbox" @change="saveOptions" /> {{ t('试运行(不写文件)') }} </label>
        <span class="text-[0.6rem] text-text-subtle">{{ t('遮罩贴图(*_m.png)恒定原尺寸生成,不参与缩放。') }}</span>
      </div>
    </div>

    <div class="grid grid-cols-4 gap-1">
      <div class="rounded-md border border-border-base bg-bg-surface p-3 text-center">
        <div class="text-lg font-bold">{{ metrics.total_mods ?? '—' }}</div>
        <div class="text-[0.6rem] text-text-subtle">{{ t('含贴图模组') }}</div>
      </div>
      <div class="rounded-md border border-border-base bg-bg-surface p-3 text-center">
        <div class="text-lg font-bold text-accent-success">{{ metrics.optimized_mods ?? '—' }}</div>
        <div class="text-[0.6rem] text-text-subtle">{{ t('已优化') }}</div>
      </div>
      <div class="rounded-md border border-border-base bg-bg-surface p-3 text-center">
        <div class="text-lg font-bold text-accent-warn">{{ metrics.pending_mods ?? '—' }}</div>
        <div class="text-[0.6rem] text-text-subtle">{{ t('待处理') }}</div>
      </div>
      <div class="rounded-md border border-border-base bg-bg-surface p-3 text-center">
        <div class="text-lg font-bold text-accent-danger">{{ metrics.failed_mods ?? 0 }}</div>
        <div class="text-[0.6rem] text-text-subtle">{{ t('上次运行失败项') }}</div>
      </div>
    </div>

    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="flex flex-wrap items-center gap-2">
        <span class="text-xs font-bold">{{ t('贴图冲突') }}</span>
        <span class="text-[0.6rem] text-text-subtle">{{ t('两个已启用模组在相同相对路径下都有贴图；上面的模组会被后面的覆盖，按需调整加载顺序') }}</span>
        <button
          type="button"
          class="ml-auto flex items-center gap-1 rounded bg-bg-muted px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover disabled:opacity-40"
          :disabled="conflictsLoading"
          @click="loadConflicts"
        ><AppIcon name="scan" :size="11" />{{ conflictsLoading ? t('扫描中…') : t('扫描冲突') }}</button>
      </div>
      <p v-if="!conflicts.length" class="mt-2 text-[0.65rem] text-text-subtle"> {{ t('尚未扫描，或没有同路径冲突。扫描会读取已启用模组的 Textures 目录，只读，不改文件。') }} </p>
      <div v-else class="mt-2 space-y-2">
        <div v-for="conflict in conflicts.slice(0, 30)" :key="conflict.rel_path" class="rounded-md border border-border-base bg-bg-muted p-2">
          <p class="break-all font-mono text-[0.6rem] text-text-subtle">{{ conflict.rel_path }} · {{ conflict.count }} {{ t('个模组') }}</p>
          <div class="mt-1.5 flex flex-wrap gap-2">
            <div v-for="mod in conflict.mods.slice(0, 4)" :key="mod.package_id" class="w-28">
              <img
                v-if="mod.preview"
                :src="mod.preview"
                class="h-24 w-28 rounded border border-border-base bg-bg-deep object-contain"
                :alt="mod.name"
                loading="lazy"
              />
              <div v-else class="flex h-24 w-28 items-center justify-center rounded border border-dashed border-border-base text-[0.55rem] text-text-subtle">{{ t('无预览') }}</div>
              <p class="mt-0.5 truncate text-[0.6rem] text-text-dim" :title="mod.name">{{ mod.name }}</p>
            </div>
          </div>
        </div>
        <p v-if="conflicts.length > 30" class="text-[0.6rem] text-text-subtle">{{ t('还有') }} {{ conflicts.length - 30 }} {{ t('组未显示。') }}</p>
      </div>
    </div>

    <div class="flex min-h-0 flex-1 gap-1">
      <div class="flex min-w-0 flex-1 flex-col rounded-md border border-border-base bg-bg-surface">
        <div class="flex items-center justify-between border-b border-border-base px-3 py-2 text-[0.7rem] text-text-subtle">
          <span>{{ t('含贴图的模组(勾选后批量处理)') }}</span>
          <div class="flex items-center gap-1">
            <button
              type="button"
              class="flex items-center gap-1 rounded bg-bg-muted px-1.5 py-0.5 text-[0.6rem] font-bold text-text-dim hover:bg-bg-hover disabled:opacity-40"
              :disabled="!(metrics.items || []).length"
              @click="selectAllItems"
            ><AppIcon name="check" :size="10" />{{ t('全选') }}</button>
            <button
              type="button"
              class="flex items-center gap-1 rounded bg-bg-muted px-1.5 py-0.5 text-[0.6rem] font-bold text-text-dim hover:bg-bg-hover disabled:opacity-40"
              :title="t('只勾选待处理与部分优化的模组')"
              :disabled="!(metrics.items || []).length"
              @click="selectUnfinished"
            ><AppIcon name="alert" :size="10" />{{ t('未完成') }}</button>
            <button
              type="button"
              class="flex items-center gap-1 rounded bg-bg-muted px-1.5 py-0.5 text-[0.6rem] font-bold text-text-dim hover:bg-bg-hover disabled:opacity-40"
              :disabled="!(metrics.items || []).length"
              @click="invertSelection"
            ><AppIcon name="arrows" :size="10" />{{ t('反选') }}</button>
            <button
              type="button"
              class="flex items-center gap-1 rounded bg-bg-muted px-1.5 py-0.5 text-[0.6rem] font-bold text-text-dim hover:bg-bg-hover disabled:opacity-40"
              :disabled="!checked.length"
              @click="checked = []"
            ><AppIcon name="x" :size="10" />{{ t('清空') }}</button>
          </div>
        </div>
        <div class="flex-1 overflow-auto p-2">
          <label
            v-for="item in metrics.items || []"
            :key="item.package_id"
            class="flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 text-[0.7rem] hover:bg-bg-hover"
          >
            <input v-model="checked" type="checkbox" :value="item.package_id" />
            <span class="truncate">{{ item.name || item.package_id }}</span>
            <span class="shrink-0 text-[0.6rem] text-text-subtle" :title="t('PNG 源图 · DDS 输出 · ZSTD 输出')">
              PNG {{ item.png_count }} · DDS {{ item.dds_count }} · ZSTD {{ item.zstd_count }}
            </span>
            <span class="ml-auto shrink-0 text-[0.6rem]" :class="statusClass(item.status)">{{ item.status_label }}</span>
          </label>
          <div v-if="!(metrics.items || []).length" class="py-6 text-center text-[0.65rem] text-text-subtle">{{ t('暂无数据——点击「刷新统计」') }}</div>
        </div>
      </div>
      <div class="flex w-[340px] shrink-0 flex-col rounded-md border border-border-base bg-bg-surface p-3">
        <div class="mb-2 text-xs font-bold">{{ t('执行') }}</div>
        <button
          class="flex items-center justify-center gap-1 rounded bg-bg-active px-3 py-1.5 text-[0.7rem] font-bold hover:opacity-80 disabled:opacity-40"
          :disabled="!checked.length || task.running || !toddsState.installed"
          :title="toddsState.installed ? (options.dry_run ? t('只扫描待生成数量,不写任何文件') : t('按当前选项生成所选模组的贴图输出')) : t('先下载 todds 工具')"
          @click="startGenerate"
        ><AppIcon name="play" :size="12" />{{ task.running ? t('处理中…') : t('{n0}选中（{n1}）', { n0: options.dry_run ? t('试运行') : t('生成'), n1: checked.length }) }}</button>
        <button
          v-if="task.running"
          type="button"
          class="mt-1 flex items-center justify-center gap-1 rounded bg-bg-muted px-3 py-1 text-[0.7rem] text-accent-warn hover:bg-bg-hover"
          :title="t('软停:当前批次跑完即停,已生成的保留')"
          @click="cancelGenerate"
        ><AppIcon name="x" :size="12" />{{ t('取消') }}</button>
        <div class="mt-2 grid grid-cols-2 gap-1">
          <button
            type="button"
            class="flex items-center justify-center gap-1 rounded bg-bg-muted px-2 py-1 text-[0.65rem] hover:bg-bg-hover disabled:opacity-40"
            :disabled="!checked.length || task.running"
            :title="t('删除所选模组已生成的 DDS/ZSTD 输出(原图不动)')"
            @click="cleanSelected"
          ><AppIcon name="trash" :size="11" />{{ t('清理选中输出') }}</button>
          <button
            type="button"
            class="flex items-center justify-center gap-1 rounded bg-bg-muted px-2 py-1 text-[0.65rem] hover:bg-bg-hover disabled:opacity-40"
            :disabled="task.running"
            :title="t('扫描全部已装模组,删除没有对应源 PNG 的孤立输出')"
            @click="cleanOrphans"
          ><AppIcon name="scan" :size="11" />{{ t('清理孤立输出') }}</button>
        </div>
        <p class="mt-2 text-[0.6rem] leading-4 text-text-subtle"> {{ t('生成前建议关闭游戏(避免文件占用)。ZSTD 需安装 Image Opt 模组才能被游戏读取;旧版本游戏读 DDS 需 Graphics Settings+。') }} </p>

        <!-- 进度:批次信息 + 日志(在跑 = 没死) -->
        <div v-if="task.running" class="mt-2 rounded bg-bg-deep p-2 text-[0.65rem]">
          <div class="flex items-center gap-2">
            <span class="h-3 w-3 shrink-0 animate-spin rounded-full border-2 border-accent-primary border-t-transparent"></span>
            <span class="min-w-0 flex-1 truncate">{{ task.message }}</span>
            <span class="shrink-0 font-bold">{{ task.progress }}%</span>
          </div>
          <div class="mt-1.5 h-1.5 overflow-hidden rounded bg-bg-active">
            <div class="h-full rounded bg-accent-primary transition-all" :style="{ width: `${task.progress}%` }"></div>
          </div>
        </div>
        <div v-if="task.logs.length" class="mt-2 max-h-40 overflow-auto rounded bg-bg-deep p-2 text-[0.6rem]">
          <div v-for="(line, index) in task.logs" :key="index" class="truncate" :class="line.includes(t('失败')) ? 'text-accent-danger' : ''">{{ line }}</div>
        </div>
      </div>
    </div>

    <!-- 历史记录:最近 3 次运行 -->
    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="mb-1.5 flex items-center gap-2">
        <span class="text-xs font-bold">{{ t('运行历史') }}</span>
        <span class="text-[0.6rem] text-text-subtle">{{ t('最近') }} {{ history.length }} {{ t('次;完整记录在 data/texture/history/') }}</span>
        <button type="button" class="ml-auto flex items-center rounded p-0.5 text-text-subtle hover:bg-bg-hover hover:text-text-main" :title="t('刷新历史')" @click="loadHistory"><AppIcon name="refresh" :size="11" /></button>
      </div>
      <div v-if="!history.length" class="text-center text-[0.65rem] text-text-subtle">{{ t('还没有运行记录') }}</div>
      <div v-for="run in history" :key="run.file" class="mb-1 flex items-center gap-2 rounded border border-border-base/50 bg-bg-muted px-2 py-1 text-[0.65rem]">
        <span class="shrink-0 font-bold" :class="run.status === 'done' ? 'text-accent-success' : run.status === 'failed' ? 'text-accent-danger' : 'text-accent-warn'">
          {{ statusLabel(run.status) }}
        </span>
        <span class="shrink-0 text-text-subtle">{{ formatStamp(run.finished_at) }}</span>
        <span class="min-w-0 flex-1 truncate text-text-dim">{{ run.message }}</span>
        <span class="shrink-0 text-[0.6rem] text-text-subtle"> {{ t('生成') }} {{ run.totals?.generated ?? 0 }}<template v-if="run.totals?.zstd"> · ZSTD {{ run.totals.zstd }}</template><template v-if="run.totals?.failed"> {{ t('· 失败') }} {{ run.totals.failed }}</template>
        </span>
      </div>
    </div>
  </div>
</template>

<script setup>
// 贴图优化中心(完整 DDS/ZSTD 管线,RimCrow 语义):
// todds 自动下载 → 选项即存 → 分桶生成(遮罩/最小清晰度/回退) → ZSTD → 清理/历史。
// 后端在 texture_pipeline.py;本页只发指令 + 轮询任务状态。
import { inject, computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { call } from '../lib/bridge'
import { toast } from '../lib/toast'
import { useConfirmStore } from '../stores/confirm'
import AppIcon from '../components/AppIcon.vue'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const modStore = useModStore()
const confirm = useConfirmStore()

const metrics = ref({})
const checked = ref([])
const conflicts = ref([])
const conflictsLoading = ref(false)
const toddsState = ref({ installed: false, version: '', path: '' })
const toddsDownloading = ref(false)
const history = ref([])
const task = reactive({ running: false, progress: 0, message: '', logs: [] })
const autoBeforeLaunch = ref(false)
const options = reactive({
  output_format: 'dds',
  generate_mipmaps: true,
  scale_factor: 1.0,
  max_size: 128,
  process_mode: 'scaled_only_overwrite',
  skip_small_textures: true,
  dry_run: false,
})

// select 用字符串值,写回 options 时转数字
const scaleText = computed({
  get: () => String(options.scale_factor),
  set: (value) => {
    options.scale_factor = Number(value) || 1.0
  },
})

const toddsWithText = computed(() => (toddsDownloading.value ? t('下载中…') : t('下载 todds')))

const STATUS_TEXT = { done: t('完成'), failed: t('失败'), cancelled: t('已取消'), running: t('运行中') }

function statusLabel(status) {
  return STATUS_TEXT[status] || status
}

function statusClass(status) {
  return (
    {
      optimized: 'text-accent-success',
      partial: 'text-accent-warn',
      pending: 'text-text-subtle',
    }[status] || 'text-text-subtle'
  )
}

// ---- 批量勾选:全选 / 只选未完成(待处理+部分优化) / 反选 ----
const metricItems = () => metrics.value.items || []

function selectAllItems() {
  checked.value = metricItems().map((item) => item.package_id)
}

function selectUnfinished() {
  checked.value = metricItems().filter((item) => item.status !== 'optimized').map((item) => item.package_id)
}

function invertSelection() {
  const picked = new Set(checked.value)
  checked.value = metricItems().map((item) => item.package_id).filter((id) => !picked.has(id))
}

function formatStamp(seconds) {
  if (!seconds) return '—'
  return new Date(seconds * 1000).toLocaleString()
}

function formatBytes(value) {
  const bytes = Number(value) || 0
  if (bytes >= 1024 ** 3) return `${(bytes / 1024 ** 3).toFixed(2)} GB`
  if (bytes >= 1024 ** 2) return `${(bytes / 1024 ** 2).toFixed(1)} MB`
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${bytes} B`
}

async function loadMetrics() {
  const res = await modStore.textureMetrics()
  if (res) {
    metrics.value = res
    if (res.todds) toddsState.value = res.todds
  }
}

async function loadOptions() {
  const res = await call('texture_options_get')
  if (res?.ok) {
    Object.assign(options, res.options || {})
    autoBeforeLaunch.value = !!res.auto_before_launch
  }
}

async function saveOptions() {
  const res = await call('texture_options_set', { ...options })
  if (res?.ok) Object.assign(options, res.options || {})
  else if (res?.error) toast.error(res.error.message)
}

async function saveAutoBeforeLaunch() {
  const res = await call('texture_options_set', null, autoBeforeLaunch.value)
  if (res?.ok) autoBeforeLaunch.value = !!res.auto_before_launch
}

async function downloadTodds() {
  toddsDownloading.value = true
  const res = await call('texture_todds_download')
  toddsDownloading.value = false
  if (res?.ok) {
    toddsState.value = res
    toast.success(t('todds 已就绪:{n0}', { n0: res.path }))
  } else if (res?.error) toast.error(res.error.message)
}

let pollTimer = null

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

function applyTask(payload) {
  task.running = !!payload.running
  task.progress = payload.progress || 0
  task.message = payload.message || ''
  task.logs = payload.logs || []
}

function startPolling() {
  stopPolling()
  pollTimer = setInterval(async () => {
    const res = await call('texture_generate_status')
    const payload = res?.task
    if (!payload) return
    applyTask(payload)
    if (!payload.running) {
      stopPolling()
      await Promise.all([loadMetrics(), loadHistory()])
      if (payload.status === 'done') toast.success(payload.message || t('贴图生成完成'))
      else if (payload.status === 'failed') toast.error(payload.message || t('贴图生成失败'))
      else if (payload.status === 'cancelled') toast.warning(t('已取消,已生成的模组保留结果'))
    }
  }, 1000)
}

async function startGenerate() {
  const res = await call('texture_generate_start', checked.value)
  if (res?.ok) {
    applyTask(res.task || {})
    startPolling()
  } else if (res?.error) toast.error(res.error.message)
}

async function cancelGenerate() {
  const res = await call('texture_generate_cancel')
  if (!res?.ok && res?.message) toast.info(res.message)
}

async function cleanSelected() {
  const ids = [...checked.value]
  const preview = await call('texture_clean_preview', ids, true, false)
  if (!preview?.ok) {
    if (preview?.error) toast.error(preview.error.message)
    return
  }
  if (!preview.count) {
    toast.info(t('所选模组没有已生成的输出'))
    return
  }
  const ok = await confirm.ask({
    title: t('清理已生成的贴图输出?'),
    message: t('将删除 {n0} 个 DDS/ZSTD 文件({n1})。原图 PNG 不受影响,之后可随时重新生成。', { n0: preview.count, n1: formatBytes(preview.bytes) }),
    confirmLabel: t('删除'),
    danger: true,
  })
  if (!ok) return
  const result = await call('texture_clean_execute', ids, true, false)
  if (result?.ok) {
    toast.success(t('已删除 {n0} 个文件,释放 {n1}', { n0: result.deleted, n1: formatBytes(result.freed_bytes) }))
    await loadMetrics()
  }
}

async function cleanOrphans() {
  const preview = await call('texture_clean_preview', [], true, true)
  if (!preview?.ok) {
    if (preview?.error) toast.error(preview.error.message)
    return
  }
  if (!preview.count) {
    toast.info(t('没有孤立输出(所有输出都有对应源图)'))
    return
  }
  const ok = await confirm.ask({
    title: t('清理孤立贴图输出?'),
    message: t('将删除 {n0} 个没有对应源 PNG 的 DDS/ZSTD 文件({n1})。这些输出游戏不会读取,删除可释放空间。', { n0: preview.count, n1: formatBytes(preview.bytes) }),
    confirmLabel: t('删除'),
    danger: true,
  })
  if (!ok) return
  const result = await call('texture_clean_execute', [], true, true)
  if (result?.ok) toast.success(t('已删除 {n0} 个文件,释放 {n1}', { n0: result.deleted, n1: formatBytes(result.freed_bytes) }))
}

async function loadHistory() {
  const res = await call('texture_history')
  if (res) history.value = res.items || []
}

async function loadConflicts() {
  if (conflictsLoading.value) return
  conflictsLoading.value = true
  try {
    const res = await call('texture_conflicts', true)
    conflicts.value = res?.items || []
    if (!conflicts.value.length) toast.info(t('没有发现同路径贴图冲突'))
  } finally {
    conflictsLoading.value = false
  }
}

onMounted(async () => {
  await Promise.all([loadMetrics(), loadOptions(), loadHistory()])
  // 恢复可能仍在运行的任务(daemon 线程随进程存活,重开窗口少见但兜底)
  const res = await call('texture_generate_status')
  if (res?.task?.running) {
    applyTask(res.task)
    startPolling()
  }
})

onBeforeUnmount(stopPolling)
</script>

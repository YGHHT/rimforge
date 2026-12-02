<template>
  <div class="space-y-3 text-xs">
    <div class="flex items-center gap-2">
      <span class="text-[0.65rem] font-bold text-text-subtle">{{ t('环境（多个 ModsConfig.xml 配置）') }}</span>
      <span class="rounded-md bg-bg-muted px-1.5 py-0.5 text-[0.6rem] text-text-subtle">{{ visibleInstances.length }} {{ t('个') }}</span>
      <span v-if="modStore.settings?.debug || !modStore.isLive" class="rounded bg-accent-warn/15 px-1.5 py-0.5 text-[0.6rem] text-accent-warn">{{ modStore.settings?.debug ? t('调试模式') : t('未检测到游戏') }}</span>
    </div>
    <p class="rounded-md border border-dashed border-border-base px-2 py-1.5 text-[0.65rem] leading-4 text-text-subtle"> {{ t('一个环境对应一个 ModsConfig.xml，其他环境指向游戏配置目录，切换后自动重扫并刷新排序页。') }} <span v-if="modStore.settings?.debug_unlock">{{ t('调试环境的 XML 固定在安装目录') }} <span class="font-mono">data/ModsConfig.xml</span>{{ t('，可随时切换回空状态测试。') }}</span>
    </p>

    <div class="grid grid-cols-[repeat(auto-fill,minmax(280px,1fr))] gap-2">
      <div
        v-for="instance in visibleInstances"
        :key="instance.id"
        class="rounded-md border p-3"
        :class="instance.id === modStore.activeInstanceId ? 'border-accent-primary/50 bg-accent-primary/5' : 'border-border-base bg-bg-muted'"
      >
        <div class="flex items-center gap-2">
          <h4 class="min-w-0 flex-1 truncate text-sm font-bold text-text-main">{{ instance.name }}</h4>
          <span v-if="isDebugInstance(instance)" class="rounded bg-bg-muted px-1 text-[0.6rem] text-text-subtle">{{ t('调试环境') }}</span>
          <span v-if="instance.id === modStore.activeInstanceId" class="rounded bg-accent-primary/15 px-1 text-[0.6rem] font-bold text-accent-primary">{{ t('使用中') }}</span>
        </div>
        <dl class="mt-2 space-y-1 text-xs text-text-subtle">
          <div class="flex"><dt class="w-20 shrink-0">ModsConfig</dt><dd class="min-w-0 flex-1 break-all font-mono text-[0.65rem]">{{ instance.config_path || '—' }}</dd></div>
          <div class="flex"><dt class="w-20 shrink-0">{{ t('创建时间') }}</dt><dd>{{ formatTime(instance.created_at) }}</dd></div>
        </dl>
        <div class="mt-2 flex gap-1">
          <button
            type="button"
            :disabled="instance.id === modStore.activeInstanceId"
            :class="instance.id === modStore.activeInstanceId
              ? 'cursor-not-allowed rounded-md bg-bg-inset px-2 py-1 text-[0.6rem] font-bold text-text-disabled'
              : 'rounded-md bg-accent-primary/90 px-2 py-1 text-[0.6rem] font-bold text-on-accent-primary hover:bg-accent-primary'"
            @click="modStore.switchInstance(instance.id)"
          >{{ t('切换到此环境') }}</button>
          <button
            type="button"
            :disabled="instance.id === modStore.activeInstanceId || isDebugInstance(instance)"
            :title="isDebugInstance(instance) ? t('调试环境不可删除') : undefined"
            :class="instance.id === modStore.activeInstanceId || isDebugInstance(instance)
              ? 'cursor-not-allowed rounded-md bg-bg-inset px-2 py-1 text-[0.6rem] font-bold text-text-disabled'
              : 'rounded-md bg-bg-inset px-2 py-1 text-[0.6rem] font-bold text-accent-danger hover:bg-accent-danger/10'"
            @click="removeInstance(instance)"
          >{{ t('删除') }}</button>
        </div>
      </div>
    </div>

    <div class="max-w-xl rounded-md border border-border-base bg-bg-muted p-3">
      <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">{{ t('添加环境（指向另一个 ModsConfig.xml，如另一个版本目录或备份）') }}</p>
      <div class="flex gap-1.5">
        <input
          v-model="form.name"
          type="text"
          :placeholder="t('名称，如 1.5 存档环境')"
          class="w-44 rounded-md border border-border-base bg-bg-inset px-2 py-1.5 text-xs text-text-main outline-none focus:border-accent-primary/60"
        />
        <input
          v-model="form.configPath"
          type="text"
          :placeholder="t('ModsConfig.xml 路径（留空自动创建独立配置）')"
          class="min-w-0 flex-1 rounded-md border border-border-base bg-bg-inset px-2 py-1.5 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
        />
        <button
          type="button"
          class="rounded-md bg-bg-inset px-2.5 py-1.5 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
          @click="create"
        >{{ t('创建') }}</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { inject, computed, onMounted, reactive, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { useConfirmStore } from '../stores/confirm'
import { toast } from '../lib/toast'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const modStore = useModStore()
const confirm = useConfirmStore()
onMounted(() => modStore.loadInstances())

// 调试环境 = 安装目录 data/ModsConfig.xml（与后端删除守卫同口径,endswith 判定,
// 避免 C:\mydata\modsconfig.xml 这类路径被 includes 误判）。入口随 debug_unlock
// 门禁默认隐藏;正在使用中时始终显示,否则用户会找不到切回来的路。
function isDebugInstance(instance) {
  const path = String(instance.config_path || '').toLowerCase()
  return path.endsWith('data/modsconfig.xml') || path.endsWith('data\\modsconfig.xml')
}

const visibleInstances = computed(() =>
  modStore.instances.filter(
    (instance) =>
      !isDebugInstance(instance) || modStore.settings?.debug_unlock || instance.id === modStore.activeInstanceId,
  ),
)

const form = reactive({ name: '', configPath: '' })

async function create() {
  if (!form.name.trim()) {
    toast.warning(t('请填写环境名称'))
    return
  }
  // 路径留空时后端自动在 data/profiles/<名称>/ 生成独立空配置
  const res = await modStore.createInstance(form.name, form.configPath)
  if (res?.ok) {
    form.name = ''
    form.configPath = ''
  }
}

// 克隆当前环境（RimSort InstanceService 语义）：复制配置 + 可选复制本地 Mods
const cloneName = ref('')
const cloneMods = ref(false)

async function clone() {
  if (!cloneName.value.trim()) {
    toast.warning(t('请填写新环境名称'))
    return
  }
  const res = await modStore.cloneInstance(cloneName.value.trim(), cloneMods.value)
  if (res?.ok) cloneName.value = ''
}

async function removeInstance(instance) {
  const ok = await confirm.ask({
    title: t('删除环境「{n0}」？', { n0: instance.name }),
    message: t('不会删除 ModsConfig.xml 文件本身。'),
    confirmLabel: t('删除'),
    danger: true,
  })
  if (!ok) return
  await modStore.deleteInstance(instance.id)
}

function formatTime(value) {
  if (!value) return '—'
  return String(value).replace('T', ' ').slice(0, 19)
}
</script>

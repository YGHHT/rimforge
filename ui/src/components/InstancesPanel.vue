<template>
  <div class="space-y-3 text-xs">
    <div class="flex items-center gap-2">
      <span class="text-[0.65rem] font-bold text-text-subtle">环境（多个 ModsConfig.xml 配置）</span>
      <span class="rounded-md bg-bg-muted px-1.5 py-0.5 text-[0.6rem] text-text-subtle">{{ modStore.instances.length }} 个</span>
      <span v-if="modStore.settings?.debug || !modStore.isLive" class="rounded bg-accent-warn/15 px-1.5 py-0.5 text-[0.6rem] text-accent-warn">{{ modStore.settings?.debug ? '调试模式' : '未检测到游戏' }}</span>
    </div>
    <p class="rounded-md border border-dashed border-border-base px-2 py-1.5 text-[0.65rem] leading-4 text-text-subtle">
      一个环境对应一个 ModsConfig.xml。调试环境的 XML 固定在安装目录 <span class="font-mono">data/ModsConfig.xml</span>，可随时切换回空状态测试；其他环境指向游戏配置目录。切换后自动重扫并刷新排序页。
    </p>

    <div class="grid grid-cols-[repeat(auto-fill,minmax(280px,1fr))] gap-2">
      <div
        v-for="instance in modStore.instances"
        :key="instance.id"
        class="rounded-md border p-3"
        :class="instance.id === modStore.activeInstanceId ? 'border-accent-primary/50 bg-accent-primary/5' : 'border-border-base bg-bg-muted'"
      >
        <div class="flex items-center gap-2">
          <h4 class="min-w-0 flex-1 truncate text-sm font-bold text-text-main">{{ instance.name }}</h4>
          <span v-if="instance.config_path.toLowerCase().includes('data/modsconfig.xml') || instance.config_path.toLowerCase().includes('data\\modsconfig.xml')" class="rounded bg-bg-muted px-1 text-[0.6rem] text-text-subtle">调试环境</span>
          <span v-if="instance.id === modStore.activeInstanceId" class="rounded bg-accent-primary/15 px-1 text-[0.6rem] font-bold text-accent-primary">使用中</span>
        </div>
        <dl class="mt-2 space-y-1 text-xs text-text-subtle">
          <div class="flex"><dt class="w-20 shrink-0">ModsConfig</dt><dd class="min-w-0 flex-1 break-all font-mono text-[0.65rem]">{{ instance.config_path || '—' }}</dd></div>
          <div class="flex"><dt class="w-20 shrink-0">创建时间</dt><dd>{{ formatTime(instance.created_at) }}</dd></div>
        </dl>
        <div class="mt-2 flex gap-1">
          <button
            type="button"
            :disabled="instance.id === modStore.activeInstanceId"
            :class="instance.id === modStore.activeInstanceId
              ? 'cursor-not-allowed rounded-md bg-bg-inset px-2 py-1 text-[0.6rem] font-bold text-text-disabled'
              : 'rounded-md bg-accent-primary/90 px-2 py-1 text-[0.6rem] font-bold text-on-accent-primary hover:bg-accent-primary'"
            @click="modStore.switchInstance(instance.id)"
          >切换到此环境</button>
          <button
            type="button"
            :disabled="instance.id === modStore.activeInstanceId"
            :class="instance.id === modStore.activeInstanceId
              ? 'cursor-not-allowed rounded-md bg-bg-inset px-2 py-1 text-[0.6rem] font-bold text-text-disabled'
              : 'rounded-md bg-bg-inset px-2 py-1 text-[0.6rem] font-bold text-accent-danger hover:bg-accent-danger/10'"
            @click="removeInstance(instance)"
          >删除</button>
        </div>
      </div>
    </div>

    <div class="max-w-xl rounded-md border border-border-base bg-bg-muted p-3">
      <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">添加环境（指向另一个 ModsConfig.xml，如另一个版本目录或备份）</p>
      <div class="flex gap-1.5">
        <input
          v-model="form.name"
          type="text"
          placeholder="名称，如 1.5 存档环境"
          class="w-44 rounded-md border border-border-base bg-bg-inset px-2 py-1.5 text-xs text-text-main outline-none focus:border-accent-primary/60"
        />
        <input
          v-model="form.configPath"
          type="text"
          placeholder="ModsConfig.xml 路径（留空自动创建独立配置）"
          class="min-w-0 flex-1 rounded-md border border-border-base bg-bg-inset px-2 py-1.5 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
        />
        <button
          type="button"
          class="rounded-md bg-bg-inset px-2.5 py-1.5 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
          @click="create"
        >创建</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { useConfirmStore } from '../stores/confirm'
import { toast } from '../lib/toast'

const modStore = useModStore()
const confirm = useConfirmStore()
onMounted(() => modStore.loadInstances())

const form = reactive({ name: '', configPath: '' })

async function create() {
  if (!form.name.trim()) {
    toast.warning('请填写环境名称')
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
    toast.warning('请填写新环境名称')
    return
  }
  const res = await modStore.cloneInstance(cloneName.value.trim(), cloneMods.value)
  if (res?.ok) cloneName.value = ''
}

async function removeInstance(instance) {
  const ok = await confirm.ask({
    title: `删除环境「${instance.name}」？`,
    message: '不会删除 ModsConfig.xml 文件本身。',
    confirmLabel: '删除',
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

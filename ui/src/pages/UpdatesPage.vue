<template>
  <div class="flex h-full w-full flex-col rounded-md border border-border-base bg-bg-surface">
    <div class="flex gap-1 border-b border-border-base p-1">
      <TabButton v-for="tab in tabs" :key="tab.id" :active="active === tab.id" @click="active = tab.id">
        {{ tab.label }}
      </TabButton>
    </div>

    <!-- 应用更新 -->
    <div v-if="active === 'app'" class="flex-1 overflow-y-auto p-4">
      <div class="mx-auto w-full max-w-2xl rounded-md border border-border-base bg-bg-muted p-3">
        <div class="flex items-center gap-2">
          <h4 class="text-sm font-bold text-text-main">RimForge</h4>
          <span class="rounded bg-bg-active px-1 font-mono text-[0.6rem] text-text-dim">v{{ modStore.meta?.version || '0.1.0' }}</span>
        </div>
        <p class="mt-1 text-xs leading-4 text-text-subtle">检查新版本、下载与安装将在发布渠道接入后开放。</p>
        <button
          type="button"
          disabled
          class="mt-2 cursor-not-allowed rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-disabled"
        >检查更新</button>
      </div>
    </div>

    <EmptyPanel
      v-else-if="active === 'workshop'"
      title="工坊更新待接入"
      reason="依赖 Steam 集成，用于已订阅项的更新检测与批量更新。"
    />

    <!-- 外部数据 -->
    <div v-else-if="active === 'external'" class="flex-1 overflow-y-auto p-4">
      <div class="mx-auto w-full max-w-2xl divide-y divide-border-base rounded-md border border-border-base bg-bg-muted">
        <div v-for="item in externalData" :key="item.name" class="flex items-center gap-2 px-3 py-2.5">
          <div class="min-w-0 flex-1">
            <p class="truncate text-xs font-bold text-text-main">{{ item.name }}</p>
            <p class="truncate text-[0.6rem] text-text-subtle">{{ item.desc }}</p>
          </div>
          <span class="rounded bg-bg-active px-1 text-[0.6rem] text-text-subtle">未接入</span>
        </div>
      </div>
      <p class="mx-auto mt-2 w-full max-w-2xl text-[0.65rem] leading-4 text-text-subtle">
        社区规则库用于规则页的社区来源；接入后可在「规则」页直接加载社区规则。
      </p>
    </div>

    <EmptyPanel
      v-else
      title="工坊数据库待接入"
      reason="build-db 构建进度与结果展示将在数据管道接入后开放。"
    />
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useModStore } from '../stores/mods'
import TabButton from '../components/TabButton.vue'
import EmptyPanel from '../components/EmptyPanel.vue'

const modStore = useModStore()

const tabs = [
  { id: 'app', label: '应用更新' },
  { id: 'workshop', label: '工坊更新' },
  { id: 'external', label: '外部数据' },
  { id: 'db', label: '工坊数据库' },
]
const active = ref('app')

const externalData = [
  { name: '社区规则库', desc: '社区维护的 loadAfter / loadBefore 规则集' },
  { name: 'steamDB', desc: '创意工坊物品与版本映射' },
  { name: '替代表', desc: 'use-this-instead 替代关系' },
  { name: '多人兼容表', desc: '多人环境下的兼容性标注' },
]
</script>

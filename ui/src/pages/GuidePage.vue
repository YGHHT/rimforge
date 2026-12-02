<template>
  <div class="flex h-full w-full flex-col gap-1 overflow-auto p-1">
    <div class="rounded-md border border-border-base bg-bg-surface p-4">
      <div class="text-sm font-bold">{{ t('RimForge 功能引导') }}</div>
      <p class="mt-1 text-[0.7rem] text-text-subtle"> {{ t('RimWorld 模组管理器,MCP 一等公民——外部 AI 可读取模组状态、提交排序草稿(唯一写路径') }} <code>submit_load_order</code>{{ t(',落盘由你在 UI 确认)。') }} </p>
      <button type="button" class="mt-2 flex items-center gap-1.5 rounded bg-accent-primary px-3 py-1 text-xs font-bold text-on-accent-primary hover:bg-accent-primary/90" @click="replay">
        <AppIcon name="play" :size="13" />{{ t('重新播放功能引导') }} </button>
      <span v-if="unfinished" class="ml-2 text-[0.65rem] text-accent-warn">{{ t('上次未完成——重播会从对应步骤继续') }}</span>
    </div>

    <!-- 教程库:八套,可重播(§14) -->
    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="text-xs font-bold">{{ t('教程库') }}</div>
      <div class="mt-2 grid grid-cols-1 gap-1.5 md:grid-cols-2">
        <div
          v-for="item in tutorials"
          :key="item.name"
          class="flex items-center gap-2 rounded border border-border-base/60 bg-bg-muted px-2.5 py-2"
        >
          <div class="min-w-0 flex-1">
            <p class="text-xs font-bold">{{ item.displayName }}</p>
            <p class="text-[0.6rem] text-text-subtle">{{ item.desc }}</p>
          </div>
          <button type="button" class="flex shrink-0 items-center gap-1 rounded bg-bg-active px-2 py-1 text-[0.65rem] font-bold hover:opacity-80" @click="play(item.name)">
            <AppIcon name="play" :size="11" />{{ record[item.name] === 'done' ? t('重播') : record[item.name] === 'skipped' ? t('再看一次') : t('播放') }}
          </button>
        </div>
      </div>
    </div>

    <!-- 从其他工具迁移对照卡(R15):老用户一跳找到入口 -->
    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="text-xs font-bold">{{ t('从其他工具迁移?') }}</div>
      <div class="mt-2 grid grid-cols-1 gap-1.5 md:grid-cols-3">
        <div class="rounded border border-border-base/60 bg-bg-muted p-2.5 text-[0.65rem] leading-4">
          <p class="mb-1 text-xs font-bold">{{ t('RimSort 用户') }}</p>
          <p>{{ t('清单导入/对比 → 「对比」页;导出 → 排序页「复制排序」') }}</p>
          <p>{{ t('Modlist History → 排序页「备份」页签') }}</p>
          <p>{{ t('RuleEditor → 排序页右栏「规则」页签;Databases → 设置「数据库」页签') }}</p>
          <p>{{ t('duplicate/missing 面板 → 诊断页') }}</p>
        </div>
        <div class="rounded border border-border-base/60 bg-bg-muted p-2.5 text-[0.65rem] leading-4">
          <p class="mb-1 text-xs font-bold">{{ t('RimCrow 用户') }}</p>
          <p>{{ t('工作台/库矩阵 → 工作台 + 模组页') }}</p>
          <p>{{ t('RC- 分享码 → 「对比」页直接粘贴') }}</p>
          <p>{{ t('规则来源优先级 → 排序页右栏「规则」页签(可调)') }}</p>
          <p>{{ t('残留清理/贴图优化 → 模组页浮层 / 贴图页') }}</p>
        </div>
        <div class="rounded border border-border-base/60 bg-bg-muted p-2.5 text-[0.65rem] leading-4">
          <p class="mb-1 text-xs font-bold">{{ t('BetterModSort 用户') }}</p>
          <p>{{ t('AI 排序 → 同样流程:AI 交卷 → 你确认 → 可回滚') }}</p>
          <p>{{ t('报错归因五类 → 诊断页(含错误历史)') }}</p>
          <p>{{ t('软约束 IncompatibleReason → 草稿「采纳为规则」,理由进规则页签') }}</p>
        </div>
      </div>
    </div>

    <!-- 五步快速上手(与 firststeps 一一对应) -->
    <div class="grid grid-cols-2 gap-1 md:grid-cols-5">
      <div v-for="(step, index) in quickSteps" :key="step.title" class="rounded-md border border-border-base bg-bg-surface p-2.5">
        <div class="flex items-center gap-1.5">
          <span class="flex h-5 w-5 items-center justify-center rounded-full bg-bg-active text-[0.6rem] font-bold">{{ index + 1 }}</span>
          <span class="text-xs font-bold">{{ step.title }}</span>
        </div>
        <p class="mt-1 text-[0.65rem] text-text-subtle">{{ step.body }}</p>
        <button type="button" class="mt-1.5 flex items-center gap-1 rounded bg-bg-muted px-2 py-0.5 text-[0.65rem] hover:bg-bg-hover" @click="step.run">{{ step.action }}<AppIcon name="chevron-right" :size="11" /></button>
      </div>
    </div>

    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="text-xs font-bold">{{ t('快捷键') }}</div>
      <div class="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 text-[0.65rem] text-text-subtle">
        <div><kbd class="rounded bg-bg-muted px-1">Ctrl+K</kbd> {{ t('命令面板') }}</div>
        <div><kbd class="rounded bg-bg-muted px-1">Ctrl+S</kbd> {{ t('保存当前排序') }}</div>
        <div><kbd class="rounded bg-bg-muted px-1">Ctrl+Z / Ctrl+Y</kbd> {{ t('撤销 / 重做(拖拽用)') }}</div>
        <div><kbd class="rounded bg-bg-muted px-1">Ctrl+D</kbd> {{ t('变更 diff') }}</div>
        <div><kbd class="rounded bg-bg-muted px-1">F1</kbd> {{ t('帮助') }}</div>
        <div><kbd class="rounded bg-bg-muted px-1">Ctrl+1..9</kbd> {{ t('页面跳转') }}</div>
      </div>
    </div>

    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="text-xs font-bold">{{ t('外部 AI 接入(MCP)') }}</div>
      <pre class="mt-2 overflow-auto rounded bg-bg-deep p-2 text-[0.6rem]">{
  "mcpServers": {
    "rimforge": {
      "url": "http://127.0.0.1:18971/mcp",
      "headers": { "Authorization": "Bearer rfk_…" }
    }
  }
}</pre>
      <p class="mt-1.5 text-[0.65rem] text-text-subtle">{{ t('在设置的 MCP 标签页签发配对 key 后填入；Claude Code 用') }} <code>claude mcp add --transport http rimforge http://127.0.0.1:18971/mcp --header "Authorization: Bearer rfk_…"</code>{{ t('。完整步骤见') }} <code>docs/mcp-client-setup.md</code>。</p>
    </div>
  </div>
</template>

<script setup>
// 引导页 = 教程库入口(§14):重播 + 分章节 + 迁移对照;TourOverlay 挂壳层,这里只发指令。
import { inject, computed } from 'vue'
import { useUiStore } from '../stores/ui'
import { useModStore } from '../stores/mods'
import { TUTORIAL_LIST } from '../lib/tutorials'
import { toast } from '../lib/toast'
import AppIcon from '../components/AppIcon.vue'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const ui = useUiStore()
const modStore = useModStore()

const tutorials = [
  { name: 'firststeps', displayName: t('功能引导(首次启动)'), desc: t('五步:接游戏 → 模组库 → 排序 → 后悔药 → 连 AI') },
  { name: 'sorting', displayName: t('排序怎么玩'), desc: t('拖拽跨栏 / 右键 / 自动排序 / 备份回滚') },
  { name: 'conflicts', displayName: t('冲突怎么看'), desc: t('规则三层来源 / 冲突面板 / 归因') },
  { name: 'interlocks', displayName: t('联锁怎么用'), desc: t('原子组:整组移动 / 创建 / 解除') },
  { name: 'groups', displayName: t('分组怎么用'), desc: t('存清单为方案 / 应用 / 对比差异') },
  { name: 'backup', displayName: t('备份与回滚'), desc: t('保存即快照 / 恢复 / 安全备份') },
  { name: 'dependencies', displayName: t('缺依赖怎么补'), desc: t('排序前检查 / 补全页 / 工坊来源') },
  { name: 'ai-sort', displayName: t('AI 排序怎么用'), desc: t('MCP 交卷 → 横幅确认 → 撤销') },
]

const record = computed(() => ui.tutorialRecord())
const unfinished = computed(() => !record.value.firststeps && ui.tutorialOrigin() !== null)

function play(name) {
  if (ui.startTutorial(name)) toast.info(t('教程开始:{n0}', { n0: t(TUTORIAL_LIST.find((item) => item.name === name)?.displayName || name) }))
}

function replay() {
  // 重播:清除 firststeps 完成标记再放(步骤 0 只在从未选过来源时出现,§14)
  play('firststeps')
}

const quickSteps = [
  { title: t('接上游戏'), body: t('首次运行自动定位;也可手动指定路径。'), action: t('打开设置'), run: () => ui.navigate('settings', { tab: 'paths' }) },
  { title: t('认识模组库'), body: t('后台扫描本地与工坊模组,解析依赖与规则。'), action: t('查看模组'), run: () => ui.navigate('inventory') },
  { title: t('学会排序'), body: t('拖拽调整或自动排序;保存前自动快照。'), action: t('去排序'), run: () => ui.navigate('sorting') },
  { title: t('保存与后悔药'), body: t('Ctrl+S 保存;「备份」页签任一快照一键恢复。'), action: t('看备份'), run: () => ui.navigate('sorting') },
  { title: t('连接 AI'), body: t('MCP 启动 + 发 key;AI 交卷你确认,随时撤销。'), action: t('打开 MCP 设置'), run: () => ui.navigate('settings', { tab: 'mcp' }) },
]
</script>

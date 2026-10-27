<template>
  <div v-if="open" class="fixed inset-0 z-40 flex items-center justify-center bg-black/50" @click.self="close">
    <div class="flex max-h-[80vh] w-[620px] flex-col rounded-md border border-border-strong bg-bg-elevated shadow-2xl">
      <div class="flex items-center border-b border-border-base px-4 py-2.5">
        <span class="text-sm font-bold text-text-main">帮助与快速上手</span>
        <span class="ml-auto text-[0.65rem] text-text-subtle">F1 呼出 · Esc 关闭</span>
      </div>
      <div class="flex-1 overflow-y-auto p-4 text-xs">
        <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">快速上手</p>
        <ol class="mb-4 list-inside list-decimal space-y-1 text-text-dim">
          <li>顶栏确认当前环境；未检测到游戏时处于演示模式（黄点提示）。</li>
          <li>排序页：拖拽调整顺序，拖到「停用列表」停用；改完点「保存」（自动快照）。</li>
          <li>不确定改了什么？点侧栏下方「查看改动」（Ctrl+D）看与上次保存的差异。</li>
          <li>诊断页贴入/选择日志看错误归因；工具页做贴图压缩、残留清理、模组导入导出。</li>
          <li>设置页启动 MCP 服务，外部 AI 即可通过密钥读取报错或修改排序。</li>
        </ol>

        <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">快捷键</p>
        <div class="mb-4 grid grid-cols-2 gap-1.5">
          <div v-for="item in shortcuts" :key="item.keys" class="flex items-center gap-2 rounded-md border border-border-base bg-bg-muted px-2 py-1.5">
            <kbd class="rounded border border-border-base bg-bg-inset px-1.5 py-0.5 font-mono text-[0.6rem] text-text-dim">{{ item.keys }}</kbd>
            <span class="text-text-dim">{{ item.desc }}</span>
          </div>
        </div>

        <p class="mb-2 text-[0.65rem] font-bold text-text-subtle">数据与安全</p>
        <ul class="list-inside list-disc space-y-1 text-text-dim">
          <li>每次保存前自动创建快照，可在「数据」页随时回滚；恢复快照前也会先备份当前态。</li>
          <li>所有写盘都是原子替换，进程中断不会留下半截 ModsConfig.xml。</li>
          <li>MCP 服务只监听 127.0.0.1；密钥只显示一次，作用域分只读/读写。</li>
          <li>界面字号在「设置 → 外观」调节；所有设置持久化在 data/settings.json。</li>
        </ul>
      </div>
      <div class="flex items-center border-t border-border-base px-4 py-2">
        <span class="text-[0.65rem] text-text-subtle">更多上下文相关操作试试 Ctrl+K 命令面板。</span>
        <button type="button" class="ml-auto rounded-md bg-bg-inset px-2.5 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main" @click="close">关闭</button>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({ open: { type: Boolean, default: false } })
const emit = defineEmits(['update:open'])

const shortcuts = [
  { keys: 'Ctrl 1..9', desc: '切换页面' },
  { keys: 'Ctrl K', desc: '命令面板' },
  { keys: 'Ctrl S', desc: '保存排序（自动快照）' },
  { keys: 'Ctrl Z', desc: '撤销排序改动' },
  { keys: 'Ctrl Shift Z', desc: '重做' },
  { keys: 'Ctrl D', desc: '查看与上次保存的差异' },
  { keys: 'F1', desc: '本帮助' },
]

function close() {
  emit('update:open', false)
}

defineExpose({ close })
</script>

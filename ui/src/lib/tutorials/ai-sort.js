// ai-sort:AI 排序主题教程(工作台 AI 卡/引导页触发)
export default {
  name: 'ai-sort',
  displayName: 'AI 排序怎么用',
  steps: [
    {
      text: '前提:设置→MCP 启动服务并给客户端发 key;外部 AI 经 HTTP 提交排序草稿。',
      target: 'workspace-ai-card',
      wait: 'click',
      color: 'blue',
      navigate: { page: 'workspace' },
    },
    {
      text: 'AI 交卷后,排序页顶部出现横幅:note + 变更统计 + 诊断警告;「查看」看逐条明细与理由。',
      target: 'plan-banner',
      wait: 'click',
      color: 'blue',
      navigate: { page: 'sorting' },
    },
    {
      text: '应用走两段式:若你这期间手动拖过,会提示「将覆盖 N 处手动改动」,确认才落盘。',
      target: 'plan-banner',
      wait: 'click',
      color: 'blue',
    },
    {
      text: '应用成功 toast 带「撤销」——一键回到确认前;备份页签也有完整历史。',
      target: 'sorting-backup-tab',
      wait: 'target',
      color: 'green',
    },
  ],
}

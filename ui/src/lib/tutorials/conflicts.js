// conflicts:冲突主题教程(排序页规则页签/诊断页菜单触发)
export default {
  name: 'conflicts',
  displayName: '冲突怎么看',
  steps: [
    {
      text: '规则三层合并:About.xml → 社区库 → 用户规则,越靠后优先级越高,用户规则覆盖一切。',
      wait: 'click',
      color: 'blue',
      navigate: { page: 'sorting', params: { sidebarTab: 'rules' } },
      action: ({ ui }) => { ui.sidebarTab = 'rules' },
    },
    {
      text: '规则冲突在页底冲突面板;来源优先级以后可直接在合并链上调整。',
      target: 'rules-conflicts',
      wait: 'click',
      color: 'blue',
    },
    {
      text: '报错归因在诊断页:日志块 → 模式聚类 → 可疑模组,AI 排序也吃这份归因数据。',
      target: 'diagnostics-tab',
      wait: 'click',
      color: 'blue',
      navigate: { page: 'diagnostics' },
    },
  ],
}

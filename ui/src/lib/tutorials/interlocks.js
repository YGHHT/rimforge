// interlocks:联锁主题教程(排序页联锁页签「看引导」/ 引导页触发)
export default {
  name: 'interlocks',
  displayName: '联锁怎么用',
  steps: [
    {
      text: '联锁 = 原子组:组内模组在自动排序和拖拽时保持相邻、整组移动,相对顺序不变。适合「前置 + 内容包」、同系列模组、语言包这种拆开就出问题的组合。',
      target: 'sorting-active-list',
      wait: 'click',
      color: 'blue',
      navigate: { page: 'sorting' },
    },
    {
      text: '创建:在启用列表按 Ctrl/Shift 选至少 2 项,多选工具条里点「创建联锁」;一个模组只能属于一个联锁。',
      target: 'sorting-active-list',
      wait: 'click',
      color: 'blue',
    },
    {
      text: '查看与解除:右侧「联锁」页签列出所有原子组和成员,点「解除」拆组;行上的「联锁」徽标显示它跟谁绑在一起。成员被工坊取消订阅/删目录后自动跳过,页签标「缺 N」并给「清理失效」;同名不同作者但复用同一 packageId 会标「换源」,等你确认。',
      target: 'sorting-interlock-tab',
      wait: 'click',
      color: 'blue',
      action: ({ ui }) => { ui.sidebarTab = 'interlock' },
    },
    {
      text: '自动排序时联锁组落在组内最早的位置,链内顺序保持不变。它只是 RimForge 的本地编排,不写进 About.xml / ModsConfig,拆组也不会删模组。',
      target: 'sorting-autosort',
      wait: 'target',
      color: 'green',
    },
  ],
}

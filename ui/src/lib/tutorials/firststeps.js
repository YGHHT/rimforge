// firststeps:步骤 0(你从哪个工具来)+ 五步;触发 = 首启自动(路径已检测)/ 引导页重播
export default {
  name: 'firststeps',
  displayName: '功能引导(首次启动)',
  steps: [
    {
      text: '开始之前——你从哪个工具过来?选完我会把对应的导入入口讲给你。(可跳过,以后能在引导页重播)',
      wait: 'origin',
      color: 'blue',
    },
    {
      text: '第一步:接上游戏。绿色「已接入」就绪;黄字则点这里去设置游戏路径。',
      target: 'workspace-status',
      wait: 'click',
      color: 'blue',
      navigate: { page: 'workspace' },
    },
    {
      text: '第二步:认识模组库。所有已安装模组在这里,点「模组」去看看。',
      target: 'sidebar-inventory',
      wait: 'target',
      color: 'green',
      navigate: { page: 'inventory' },
    },
    {
      text: '第三步:学会排序。左看详情、中停用、右启用;拖拽跨栏、右键更多操作;「自动排序」一键按规则排。',
      target: 'sorting-active-list',
      wait: 'click',
      color: 'blue',
      navigate: { page: 'sorting' },
    },
    {
      text: '第四步:保存与后悔药。Ctrl+S 保存(自动快照);「备份」页签可随时恢复到任一历史状态。',
      target: 'sorting-backup-tab',
      wait: 'target',
      color: 'green',
    },
    {
      text: '第五步:连接 AI。这张卡显示 MCP 状态;外部 AI 通过 MCP 提交排序草稿,你在这里看到「AI 交卷了」再确认。现在先看看,不接也能正常用。',
      target: 'workspace-ai-card',
      wait: 'click',
      color: 'blue',
      navigate: { page: 'workspace' },
    },
  ],
}

// sorting:排序主题教程(排序页菜单/引导页触发)
export default {
  name: 'sorting',
  displayName: '排序怎么玩',
  steps: [
    {
      text: '拖拽跨栏:停用列表 ↔ 启用列表,插入线画在目标行的上/下半,落点即序号。',
      target: 'sorting-active-list',
      wait: 'click',
      color: 'blue',
      navigate: { page: 'sorting' },
    },
    {
      text: '右键任意行:复制 packageId、置顶、上移/下移、设为临时、查看规则。',
      target: 'sorting-active-list',
      wait: 'click',
      color: 'blue',
    },
    {
      text: '「自动排序」按规则 + tier 分层一键排;破环时会给解释。',
      target: 'sorting-autosort',
      wait: 'target',
      color: 'green',
    },
    {
      text: '改完记得保存(Ctrl+S);想反悔去「备份」页签,任一快照一键恢复。',
      target: 'sorting-backup-tab',
      wait: 'target',
      color: 'green',
    },
  ],
}

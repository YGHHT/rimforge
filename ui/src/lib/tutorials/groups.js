// groups:分组主题教程(排序页分组页签「看引导」/ 引导页触发)
export default {
  name: 'groups',
  displayName: '分组怎么用',
  steps: [
    {
      text: '分组 = 把当前启用清单存成可复用方案:「本体 + 主线」「轻量档」「截图档」都能各存一份。分组只活在 RimForge 里,不改 ModsConfig。',
      target: 'sorting-group-tab',
      wait: 'click',
      color: 'blue',
      navigate: { page: 'sorting' },
      action: ({ ui }) => { ui.sidebarTab = 'group' },
    },
    {
      text: '保存:在「分组」页签输入名称,点「保存当前」,当前启用列表连同顺序一起存下来。',
      target: 'sorting-group-save',
      wait: 'click',
      color: 'blue',
    },
    {
      text: '应用与对比:点「应用」会整份替换当前启用列表;点「对比」只打开差异浮层,看新增/停用/顺序变化,不动当前排序。',
      target: 'sorting-group-list',
      wait: 'click',
      color: 'blue',
    },
    {
      text: '应用分组后只是改了界面,点「保存」才写进 ModsConfig(保存前自动快照,可随时回滚)。',
      target: 'sorting-save-button',
      wait: 'click',
      color: 'blue',
    },
  ],
}

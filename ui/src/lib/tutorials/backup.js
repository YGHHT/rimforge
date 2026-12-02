// backup:保存与快照主题教程(排序页备份页签「看引导」/ 引导页触发)
export default {
  name: 'backup',
  displayName: '备份与回滚',
  steps: [
    {
      text: '保存 = 写入 ModsConfig + 自动留一份快照,Ctrl+S 同效。清单与磁盘一致时不会重复写盘,也不会堆空快照。',
      target: 'sorting-save-button',
      wait: 'click',
      color: 'blue',
      navigate: { page: 'sorting' },
    },
    {
      text: '后悔药在「备份」页签:每次保存和恢复都会留下快照,挑一份恢复就能回到当时的顺序。',
      target: 'sorting-backup-tab',
      wait: 'click',
      color: 'blue',
      action: ({ ui }) => { ui.sidebarTab = 'backup' },
    },
    {
      text: '恢复前会先把当前状态备份成安全快照;拿不准就先点「对比」看差异,再决定恢复。快照只存启用顺序,不存模组文件,删快照不影响模组。',
      target: 'sorting-backup-list',
      wait: 'click',
      color: 'blue',
    },
  ],
}

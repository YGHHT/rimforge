// dependencies:依赖补货主题教程(补全页「看引导」/ 引导页触发)
export default {
  name: 'dependencies',
  displayName: '缺依赖怎么补',
  steps: [
    {
      text: '自动排序前会先查硬依赖:启用区声明了 modDependencies 但依赖未启用/未安装才会弹补货窗;loadAfter 是软规则,缺了不拦路。',
      target: 'sorting-autosort',
      wait: 'click',
      color: 'blue',
      navigate: { page: 'sorting' },
    },
    {
      text: '补全页是同一检查的常驻版:点「分析」,列出所有缺失依赖、谁在依赖它、以及来源建议。',
      target: 'supplement-analyze',
      wait: 'click',
      color: 'blue',
      navigate: { page: 'supplement' },
    },
    {
      text: '「已安装未启用」回排序页勾一下就能补;「未安装」按工坊/GitHub 搜索下载,订阅后回来自动进停用列表。',
      target: 'supplement-missing',
      wait: 'click',
      color: 'blue',
    },
  ],
}

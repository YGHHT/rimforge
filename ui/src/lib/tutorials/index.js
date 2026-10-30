// 教程注册表:加教程 = 加一个配置文件 + 这里一行,不改任何界面代码(§14)
import firststeps from './firststeps'
import sorting from './sorting'
import conflicts from './conflicts'
import aiSort from './ai-sort'

export const TUTORIALS = {
  firststeps,
  sorting,
  conflicts,
  'ai-sort': aiSort,
}

export const TUTORIAL_LIST = [
  firststeps,
  sorting,
  conflicts,
  aiSort,
]

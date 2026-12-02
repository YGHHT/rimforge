import { useConfirmStore } from '../stores/confirm'
import { useModStore } from '../stores/mods'
import { t } from '../i18n/index.js'

// 快照恢复的统一入口：先确认，再恢复。
// store 会在恢复前把当前状态备份为安全快照，因此只需要用户确认一次。
export async function confirmRestoreSnapshot(snapshotId) {
  const confirm = useConfirmStore()
  const ok = await confirm.ask({
    title: t('恢复快照 {n0}？', { n0: snapshotId }),
    message: t('当前排序会先自动备份。'),
    confirmLabel: t('恢复'),
  })
  if (!ok) return false
  const modStore = useModStore()
  await modStore.restoreSnapshot(snapshotId)
  return true
}

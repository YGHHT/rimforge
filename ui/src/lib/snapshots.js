import { useConfirmStore } from '../stores/confirm'
import { useModStore } from '../stores/mods'

// 快照恢复的统一入口：先确认，再恢复。
// store 会在恢复前把当前状态备份为安全快照，因此只需要用户确认一次。
export async function confirmRestoreSnapshot(snapshotId) {
  const confirm = useConfirmStore()
  const ok = await confirm.ask({
    title: `恢复快照 ${snapshotId}？`,
    message: '当前排序会先自动备份。',
    confirmLabel: '恢复',
  })
  if (!ok) return false
  const modStore = useModStore()
  await modStore.restoreSnapshot(snapshotId)
  return true
}

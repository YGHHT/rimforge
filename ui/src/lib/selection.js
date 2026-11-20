// 列表多选语义：普通点击单选，Shift 按可见顺序连选，Ctrl/Cmd 切换单项。
// 返回新的选中数组与锚点，调用方只负责把结果写回组件状态。
export function nextSelection(current, visibleIds, packageId, anchorId, { shift = false, toggle = false } = {}) {
  if (shift && anchorId) {
    const from = visibleIds.indexOf(anchorId)
    const to = visibleIds.indexOf(packageId)
    if (from >= 0 && to >= 0) {
      const start = Math.min(from, to)
      const end = Math.max(from, to)
      return { ids: visibleIds.slice(start, end + 1), anchor: anchorId }
    }
    return { ids: [packageId], anchor: packageId }
  }
  if (toggle) {
    const set = new Set(current)
    if (set.has(packageId)) set.delete(packageId)
    else set.add(packageId)
    return { ids: [...set], anchor: packageId }
  }
  return { ids: [packageId], anchor: packageId }
}

export function selectAll(visibleIds) {
  return { ids: [...visibleIds], anchor: visibleIds[0] ?? null }
}

export function invertSelection(current, visibleIds) {
  const held = new Set(current)
  const ids = visibleIds.filter((id) => !held.has(id))
  return { ids, anchor: ids[0] ?? null }
}

// 键盘上下移动：没有当前项时从列表头/尾进入；Shift 用锚点扩成范围。
export function stepSelection(visibleIds, currentId, delta, { extend = false, anchorId = null, current = [] } = {}) {
  if (!visibleIds.length) return null
  const index = currentId ? visibleIds.indexOf(currentId) : -1
  const from = index >= 0 ? index : (delta > 0 ? -1 : visibleIds.length)
  const to = Math.min(Math.max(from + delta, 0), visibleIds.length - 1)
  const nextId = visibleIds[to]
  if (!nextId) return null
  if (extend && anchorId) {
    return { ...nextSelection(current, visibleIds, nextId, anchorId, { shift: true }), focus: nextId }
  }
  return { ids: [nextId], anchor: nextId, focus: nextId }
}

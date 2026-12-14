/**
 * 成员 D：risk_profile.json 的共享加载器
 *
 * 右侧栏的榜单表与雷达图读同一份 JSON（单份约 0.5MB，含 11 个周快照 × 100 条榜单），
 * 若各自 fetch 会重复请求；这里用模块级 Promise 缓存，保证切换教学周时零网络开销，
 * 切换班次时按 courseKey 各缓存一份。
 */

const cache = new Map()

export function riskProfileUrl(courseKey) {
  const base = (import.meta.env.BASE_URL || '/').replace(/\/+$/, '')
  return `${base}/data/${courseKey}/risk_profile.json`
}

export function loadRiskProfile(courseKey, { force = false } = {}) {
  if (force) cache.delete(courseKey)
  if (cache.has(courseKey)) return cache.get(courseKey)

  const request = fetch(riskProfileUrl(courseKey), { cache: 'no-cache' }).then((res) => {
    if (res.status === 404) {
      throw new Error(`该班次暂无风险数据（缺 ${courseKey}/risk_profile.json）`)
    }
    if (!res.ok) throw new Error(`加载 ${courseKey}/risk_profile.json 失败（HTTP ${res.status}）`)
    return res.json()
  })

  cache.set(courseKey, request)
  // 失败不缓存，方便用户切回该班次时重新拉取
  request.catch(() => {
    if (cache.get(courseKey) === request) cache.delete(courseKey)
  })
  return request
}

/** 快照周次升序数组，例如 [3, 6, 9, ..., 33] */
export function weekKeysOf(payload) {
  const snapshots = payload?.snapshots || {}
  return Object.keys(snapshots)
    .map(Number)
    .filter((n) => Number.isFinite(n))
    .sort((a, b) => a - b)
}

/**
 * 滑块步长（逐周 1）与快照步长（3 周）不一致时，回退到「不大于当前周的最大快照周」。
 * 早于首个快照周（第 0–2 周尚未出分）必须返回 null 走空状态，不能兜到第 3 周，
 * 否则会和成员 C 的散点图一样把开课初期误画成已有测评数据。
 */
export function resolveSnapshotWeek(keys, week) {
  if (!keys.length) return null
  let picked = null
  for (const k of keys) {
    if (k <= week) picked = k
    else break
  }
  return picked
}

/** 风险等级 → 中文短名 */
export const RISK_LABEL = { high: '高危', medium: '中危', low: '低危' }

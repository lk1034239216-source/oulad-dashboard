<template>
  <div class="bs-wrap">
    <div class="bs-bar">
      <span class="bs-sub" v-if="activeWeek !== null">
        W{{ activeWeek }} 快照 · {{ snapshotSize }} 人<span v-if="clippedCount"> · 截断 {{ clippedCount }}</span>
      </span>
      <span class="bs-sub bs-sub--muted" v-else>暂无该周数据</span>

      <div class="bs-chips">
        <button
          v-for="q in QUADRANTS"
          :key="q.key"
          type="button"
          class="bs-chip"
          :class="{ 'is-active': selectedQuadrant === q.key }"
          :style="{ '--chip': q.color }"
          :title="q.tip"
          @click="toggleQuadrant(q.key)"
        >
          {{ q.tag }}
        </button>
      </div>
    </div>

    <div class="bs-body">
      <div v-if="state === 'empty'" class="bs-empty">暂无该周测评数据</div>
      <div v-else-if="state === 'error'" class="bs-empty">{{ errorText }}</div>
      <div v-else ref="chartEl" class="bs-chart"></div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts'
import theme from '../assets/echarts-theme.json'

const props = defineProps({
  courseKey: { type: String, default: 'FFF_2014J' },
  currentWeek: { type: Number, default: 16 },
  selectedStudentId: { type: String, default: null },
  selectedQuadrant: { type: String, default: null },
  data: { type: Object, default: null }
})

const emit = defineEmits(['update:selectedStudentId', 'update:selectedQuadrant'])

const Q_COLOR = theme.quadrantColors
const C = theme.semanticColors
const RISK_COLOR = { high: C.high, medium: C.medium, low: C.low }

const QUADRANTS = [
  { key: 'Q1_标杆', tag: 'Q1', short: 'Q1 标杆', color: Q_COLOR['Q1_标杆'], tip: 'Q1 标杆 · 高投入高分：可作同伴示范' },
  { key: 'Q2_高潜', tag: 'Q2', short: 'Q2 高潜', color: Q_COLOR['Q2_高潜'], tip: 'Q2 高潜 · 低投入高分：效率型，可提要求' },
  { key: 'Q3_高危', tag: 'Q3', short: 'Q3 高危', color: Q_COLOR['Q3_高危'], tip: 'Q3 高危 · 低投入低分：优先约谈' },
  { key: 'Q4_低效', tag: 'Q4', short: 'Q4 低效', color: Q_COLOR['Q4_低效'], tip: 'Q4 低效 · 高投入低分：方法需答疑' }
]

const chartEl = ref(null)
const payload = ref(props.data)
const state = ref('loading')
const errorText = ref('')
const activeWeek = ref(null)
const snapshotSize = ref(0)
const clippedCount = ref(0)

let chart = null
let resizeObserver = null
let currentSnapshot = null
let currentRows = []
let themeReady = false

/* 同班次数据在组件卸载后仍复用，避免来回切课程反复拉 1.7MB */
const payloadCache = new Map()

/* 主题由 main.js 统一注册；组件侧兜底注册一次，避免单独挂载时退化成默认亮色 */
function ensureTheme() {
  if (themeReady) return
  echarts.registerTheme('oulad-dark', theme)
  themeReady = true
}

const snapshots = computed(() => payload.value?.snapshots || {})
const weekKeys = computed(() =>
  Object.keys(snapshots.value)
    .map(Number)
    .sort((a, b) => a - b)
)

/* 滑块步长与快照步长不一致时，回退到不大于当前周的最大快照周；
   若当前周早于最小快照周（第 0–2 周），必须返回 null 走空状态，不能兜到第一个快照 */
function resolveWeek(week) {
  const keys = weekKeys.value
  if (!keys.length) return null
  let picked = null
  for (const k of keys) {
    if (k <= week) picked = k
    else break
  }
  return picked
}

function quantile(arr, q) {
  if (!arr.length) return 0
  const sorted = [...arr].sort((a, b) => a - b)
  const pos = (sorted.length - 1) * q
  const base = Math.floor(pos)
  const rest = pos - base
  return sorted[base + 1] !== undefined
    ? sorted[base] + rest * (sorted[base + 1] - sorted[base])
    : sorted[base]
}

function toggleQuadrant(key) {
  emit('update:selectedQuadrant', props.selectedQuadrant === key ? null : key)
}

async function loadData() {
  if (props.data) {
    payload.value = props.data
    state.value = 'ready'
    return
  }
  const key = props.courseKey
  if (payloadCache.has(key)) {
    payload.value = payloadCache.get(key)
    state.value = 'ready'
    return
  }
  try {
    const res = await fetch(`${import.meta.env.BASE_URL}data/${key}/behavior_scatter.json`)
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const json = await res.json()
    payloadCache.set(key, json)
    payload.value = json
    state.value = 'ready'
  } catch (err) {
    state.value = 'error'
    errorText.value = `数据加载失败：${err.message}`
  }
}

/* 长尾极值把中位数附近的点全挤到左侧，X 轴按 99 分位截断 */
function buildOption(snap) {
  const rows = snap.students || []
  const clicks = rows.map((r) => r.clicks)
  const p99 = Math.ceil(quantile(clicks, 0.99))
  const xMax = Math.max(p99, 10)
  const median = snap.ref_lines?.median_clicks ?? 0
  const avgScore = snap.ref_lines?.avg_score ?? 0
  const axisMax = Math.max(xMax, median * 1.2)
  clippedCount.value = rows.filter((r) => r.clicks > axisMax).length

  const focus = props.selectedQuadrant
  const RISK_OPACITY = { high: 0.85, medium: 0.65, low: 0.42 }
  /* 中栏这一格只有 ~150px-200px 高、近 2k 个点，低危点降低透明度突出高危学生 */
  const points = rows.map((r) => {
    const dimmed = focus && r.quadrant !== focus
    return {
      id: r.id,
      value: [r.clicks, r.score],
      symbolSize: 3.8 + Math.min(Math.max(r.late_rate, 0), 1) * 10,
      itemStyle: {
        color: RISK_COLOR[r.risk_level] || C.textMuted,
        opacity: dimmed ? 0.06 : (RISK_OPACITY[r.risk_level] ?? 0.6),
        borderColor: dimmed ? 'transparent' : 'rgba(255,255,255,0.8)',
        borderWidth: dimmed ? 0 : 0.5
      },
      quadrant: r.quadrant,
      lateRate: r.late_rate,
      riskLevel: r.risk_level
    }
  })

  /* markArea 每块必须恰好两个坐标；名字直接用象限 key，便于点击回传 */
  const area = (key, from, to) => [
    {
      name: key,
      coord: from,
      itemStyle: { color: Q_COLOR[key], opacity: focus && focus !== key ? 0.01 : 0.05 },
      label: {
        show: true,
        position: 'inside',
        color: Q_COLOR[key],
        fontSize: 11,
        fontWeight: 500,
        opacity: focus && focus !== key ? 0.14 : 0.55,
        formatter: QUADRANTS.find((q) => q.key === key)?.tag || key
      }
    },
    { coord: to }
  ]

  return {
    backgroundColor: 'transparent',
    animationDuration: 320,
    grid: { left: 8, right: 14, top: 12, bottom: 4, containLabel: true },
    tooltip: {
      trigger: 'item',
      formatter: (p) => {
        const d = p.data
        if (!d || !d.id) return ''
        const dot = (c) => `<span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:${c};margin-right:6px"></span>`
        const late = Number.isFinite(d.lateRate) ? `${(d.lateRate * 100).toFixed(0)}%` : '—'
        const quad = QUADRANTS.find((q) => q.key === d.quadrant)?.short || '—'
        const level = d.riskLevel || '—'
        return [
          `<div style="font-weight:600;margin-bottom:4px">学生 ${d.id}</div>`,
          `<div>累计点击：${d.value[0]} 次</div>`,
          `<div>加权均分：${Number(d.value[1]).toFixed(1)} 分</div>`,
          `<div>逾期缺交率：${late}</div>`,
          `<div style="margin-top:4px">${dot(RISK_COLOR[d.riskLevel] || C.textMuted)}${quad} · ${level}</div>`
        ].join('')
      }
    },
    legend: { show: false },
    xAxis: {
      type: 'value',
      min: 0,
      max: axisMax,
      splitNumber: 4,
      axisLabel: {
        color: C.textMuted,
        fontSize: 10,
        hideOverlap: true,
        formatter: (v) => (v >= 1000 ? `${+(v / 1000).toFixed(1)}k` : v)
      },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: C.gridLine, type: 'dashed', opacity: 0.8 } }
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: 100,
      splitNumber: 4,
      axisLabel: { color: C.textMuted, fontSize: 10, hideOverlap: true },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: C.gridLine, type: 'dashed', opacity: 0.8 } }
    },
    dataZoom: [{ type: 'inside', xAxisIndex: 0, filterMode: 'none' }],
    series: [
      {
        name: '全班学生',
        type: 'scatter',
        data: points,
        /* 不开 large 模式：large 走位图快路径，会忽略逐点 symbolSize/itemStyle，
           而本图恰恰靠点大小表示迟交率、颜色表示风险等级。2k 点用 progressive 足够流畅 */
        large: false,
        progressive: 800,
        progressiveThreshold: 1500,
        emphasis: {
          focus: 'self',
          itemStyle: { borderColor: '#0F172A', borderWidth: 1.5 }
        },
        markLine: {
          silent: true,
          symbol: 'none',
          label: { show: false },
          data: [
            { xAxis: median, lineStyle: { color: C.textSecondary, type: 'dashed', width: 1 } },
            { yAxis: avgScore, lineStyle: { color: C.avg, type: 'dashed', width: 1 } }
          ]
        },
        markArea: {
          silent: false,
          data: [
            area('Q1_标杆', [median, avgScore], [axisMax, 100]),
            area('Q2_高潜', [0, avgScore], [median, 100]),
            area('Q3_高危', [0, 0], [median, avgScore]),
            area('Q4_低效', [median, 0], [axisMax, avgScore])
          ]
        }
      },
      {
        name: '选中学生',
        type: 'effectScatter',
        coordinateSystem: 'cartesian2d',
        zlevel: 2,
        rippleEffect: { scale: 3.2, brushType: 'stroke' },
        symbolSize: 12,
        itemStyle: { color: '#1D4ED8', shadowBlur: 10, shadowColor: 'rgba(37,99,235,0.45)' },
        data: []
      }
    ]
  }
}

/* 空/错误状态必须把头部统计和图表实例一起清干净：
   否则会残留上一周的"在读人数/截断数"，且 chart 会绑在已被 v-if 移除的 DOM 上 */
function resetChartState() {
  activeWeek.value = null
  snapshotSize.value = 0
  clippedCount.value = 0
  currentSnapshot = null
  currentRows = []
  if (resizeObserver) {
    resizeObserver.disconnect()
    resizeObserver = null
  }
  if (chart) {
    chart.dispose()
    chart = null
  }
}

function observeResize() {
  if (!chartEl.value || !window.ResizeObserver) return
  if (!resizeObserver) resizeObserver = new ResizeObserver(handleResize)
  resizeObserver.disconnect()
  resizeObserver.observe(chartEl.value)
}

/* v-if 切换会重建 DOM，实例必须跟着重建，否则 setOption 画在已脱离文档的旧节点上 */
function ensureChart() {
  if (chart && chart.getDom() !== chartEl.value) {
    chart.dispose()
    chart = null
  }
  if (!chart) {
    ensureTheme()
    chart = echarts.init(chartEl.value, 'oulad-dark')
    chart.on('click', (params) => {
      if (params?.componentType === 'markArea' && params.name) {
        toggleQuadrant(params.name)
        return
      }
      const id = params?.data?.id
      if (id) emit('update:selectedStudentId', String(id))
    })
    observeResize()
  }
  return chart
}

function render() {
  if (state.value === 'error') {
    resetChartState()
    return
  }
  const week = resolveWeek(props.currentWeek)
  const snap = week === null ? null : snapshots.value[String(week)]
  if (!snap || !snap.students?.length) {
    resetChartState()
    state.value = 'empty'
    return
  }
  state.value = 'ready'
  activeWeek.value = week
  currentSnapshot = snap
  currentRows = snap.students
  snapshotSize.value = snap.students.length

  nextTick(() => {
    if (!chartEl.value) return
    const c = ensureChart()
    c.setOption(buildOption(snap), true)
    highlight(props.selectedStudentId)
  })
}

/* 右栏点名单后，中栏散点在这里闪一下并弹出 Tooltip */
function highlight(studentId) {
  if (!chart || !currentSnapshot) return
  const idx = currentRows.findIndex((r) => String(r.id) === String(studentId))
  if (idx < 0) {
    /* setOption 的 series 是按索引合并的，必须用 {} 占住第一个系列，否则会清空主散点 */
    chart.setOption({ series: [{}, { name: '选中学生', data: [] }] })
    return
  }
  const row = currentRows[idx]
  chart.setOption({
    series: [
      {},
      {
        name: '选中学生',
        /* 高亮圈也要带全字段，否则 Tooltip 里会是 NaN% 和 undefined */
        data: [
          {
            id: row.id,
            value: [row.clicks, row.score],
            quadrant: row.quadrant,
            lateRate: row.late_rate,
            riskLevel: row.risk_level
          }
        ]
      }
    ]
  })
  chart.dispatchAction({ type: 'showTip', seriesIndex: 0, dataIndex: idx })
}

function handleResize() {
  chart?.resize()
}

onMounted(async () => {
  window.addEventListener('resize', handleResize)
  await loadData()
  render()
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  resizeObserver?.disconnect()
  resizeObserver = null
  chart?.dispose()
  chart = null
})

watch(() => props.currentWeek, render)
watch(
  () => props.courseKey,
  async () => {
    state.value = 'loading'
    resetChartState()
    await loadData()
    render()
  }
)
watch(() => props.selectedStudentId, (id) => highlight(id))
/* 象限筛选只改透明度与聚焦，重建一次配置最省事，也能同步刷新坐标区水印 */
watch(
  () => props.selectedQuadrant,
  () => {
    if (state.value !== 'ready' || !currentSnapshot || !chart) return
    chart.setOption(buildOption(currentSnapshot), true)
    highlight(props.selectedStudentId)
  }
)
/* 父组件异步传 data（或切课程时同时换 data）时也要重画，否则会一直停在本地 fetch 的旧数据 */
watch(
  () => props.data,
  (val) => {
    if (!val) return
    payload.value = val
    state.value = 'ready'
    render()
  }
)
</script>

<style scoped>
.bs-wrap {
  display: flex;
  flex-direction: column;
  width: 100%;
  height: 100%;
  min-height: 0;
  overflow: hidden;
}

.bs-bar {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  flex-wrap: nowrap;
  min-height: 18px;
  padding: 0 0 2px;
}

.bs-sub {
  font-size: 11px;
  line-height: 1.2;
  color: var(--text-muted, #64748b);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.bs-sub--muted {
  opacity: 0.7;
}

.bs-axes {
  margin-left: 0.35rem;
  opacity: 0.6;
}

.bs-chips {
  margin-left: auto;
  display: flex;
  gap: 0.22rem;
  flex: 0 0 auto;
}

.bs-chip {
  padding: 0 0.3rem;
  font-size: 10px;
  line-height: 1.5;
  min-width: 1.7rem;
  color: var(--chip, #8b98ad);
  background: transparent;
  border: 1px solid var(--chip, #8b98ad);
  border-radius: 0.5rem;
  cursor: pointer;
  opacity: 0.68;
  transition: opacity 0.15s, background 0.15s, color 0.15s;
}

.bs-chip:hover {
  opacity: 1;
}

.bs-chip.is-active {
  color: #FFFFFF;
  background: var(--chip, #64748b);
  font-weight: 600;
  opacity: 1;
}

.bs-body {
  flex: 1 1 auto;
  min-height: 0;
  position: relative;
}

.bs-chart {
  width: 100%;
  height: 100%;
}

.bs-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  font-size: var(--font-size-body, 13px);
  color: var(--text-muted, #8b98ad);
}
</style>

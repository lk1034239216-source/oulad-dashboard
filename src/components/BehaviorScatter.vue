<template>
  <div class="bs-wrap">
    <div class="bs-head">
      <span class="bs-title">班级学情四象限</span>
      <span class="bs-sub" v-if="activeWeek !== null">
        第 {{ activeWeek }} 周快照 · 在读 {{ snapshotSize }} 人<span v-if="clippedCount"> · X 轴截断 {{ clippedCount }} 个极值</span>
      </span>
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
  data: { type: Object, default: null }
})

const emit = defineEmits(['update:selectedStudentId'])

const Q_COLOR = theme.quadrantColors
const C = theme.semanticColors
const RISK_COLOR = { high: C.high, medium: C.medium, low: C.low }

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

/* 主题由 main.js 统一注册；组件侧兜底注册一次，避免 B 的框架未就绪时退化成默认亮色主题 */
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

/* 滑块步长与快照步长不一致时，回退到不大于当前周的最大快照周 */
function resolveWeek(week) {
  const keys = weekKeys.value
  if (!keys.length) return null
  let picked = keys[0]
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

async function loadData() {
  if (props.data) {
    payload.value = props.data
    state.value = 'ready'
    return
  }
  try {
    const res = await fetch(`${import.meta.env.BASE_URL}data/${props.courseKey}/behavior_scatter.json`)
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    payload.value = await res.json()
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

  const points = rows.map((r) => ({
    id: r.id,
    value: [r.clicks, r.score],
    symbolSize: 6 + Math.min(Math.max(r.late_rate, 0), 1) * 16,
    itemStyle: {
      color: RISK_COLOR[r.risk_level] || C.textMuted,
      opacity: 0.82,
      borderColor: 'rgba(255,255,255,.22)',
      borderWidth: 0.5
    },
    quadrant: r.quadrant,
    lateRate: r.late_rate,
    riskLevel: r.risk_level
  }))

  const area = (name, from, to, labelPos, color) => [
    {
      name,
      coord: from,
      itemStyle: { color, opacity: 0.04 },
      label: { show: true, position: labelPos, color, fontSize: 12, opacity: 0.85 }
    },
    { coord: to }
  ]

  return {
    backgroundColor: 'transparent',
    animationDuration: 320,
    grid: { left: 52, right: 28, top: 44, bottom: 40, containLabel: true },
    tooltip: {
      trigger: 'item',
      formatter: (p) => {
        const d = p.data
        if (!d || !d.id) return ''
        const dot = (c) => `<span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:${c};margin-right:6px"></span>`
        return [
          `<div style="font-weight:600;margin-bottom:4px">学生 ${d.id}</div>`,
          `<div>累计点击：${d.value[0]} 次</div>`,
          `<div>加权均分：${d.value[1].toFixed(1)} 分</div>`,
          `<div>逾期缺交率：${(d.lateRate * 100).toFixed(0)}%</div>`,
          `<div style="margin-top:4px">${dot(RISK_COLOR[d.riskLevel] || C.textMuted)}${d.quadrant} · ${d.riskLevel}</div>`
        ].join('')
      }
    },
    legend: { show: false },
    toolbox: {
      right: 16,
      top: 8,
      iconStyle: { borderColor: C.textMuted },
      feature: {
        dataZoom: { yAxisIndex: 'none', title: { zoom: '框选缩放', back: '撤销缩放' } },
        restore: { title: '还原' }
      }
    },
    xAxis: {
      type: 'value',
      name: '累计点击量',
      nameTextStyle: { color: C.textMuted, fontSize: 12, padding: [0, 0, 6, 0] },
      min: 0,
      max: axisMax,
      splitLine: { lineStyle: { color: C.gridLine, type: 'dashed' } },
      axisLabel: { color: C.textMuted }
    },
    yAxis: {
      type: 'value',
      name: '测评均分',
      nameTextStyle: { color: C.textMuted, fontSize: 12, padding: [0, 0, 6, 0] },
      min: 0,
      max: 100,
      splitLine: { lineStyle: { color: C.gridLine, type: 'dashed' } },
      axisLabel: { color: C.textMuted }
    },
    dataZoom: [{ type: 'inside', xAxisIndex: 0, filterMode: 'none' }],
    series: [
      {
        name: '全班学生',
        type: 'scatter',
        data: points,
        large: points.length > 1500,
        largeThreshold: 1500,
        progressive: 800,
        emphasis: {
          focus: 'self',
          itemStyle: { borderColor: '#FFFFFF', borderWidth: 1.5 }
        },
        markLine: {
          silent: true,
          symbol: 'none',
          label: { show: false },
          lineStyle: { color: C.avg, type: 'dashed', width: 1 },
          data: [{ xAxis: median }, { yAxis: avgScore }]
        },
        markArea: {
          silent: true,
          data: [
            area('Q1 标杆', [median, avgScore], [axisMax, 100], 'insideTopRight', Q_COLOR['Q1_标杆']),
            area('Q2 高潜', [0, avgScore], [median, 100], 'insideTopLeft', Q_COLOR['Q2_高潜']),
            area('Q3 高危', [0, 0], [median, avgScore], 'insideBottomLeft', Q_COLOR['Q3_高危']),
            area('Q4 低效', [median, 0], [axisMax, avgScore], 'insideBottomRight', Q_COLOR['Q4_低效'])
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
        itemStyle: { color: '#FFFFFF', shadowBlur: 12, shadowColor: 'rgba(255,255,255,.65)' },
        data: []
      }
    ]
  }
}

function render() {
  const week = resolveWeek(props.currentWeek)
  activeWeek.value = week
  if (week === null) {
    state.value = 'empty'
    currentSnapshot = null
    currentRows = []
    return
  }
  if (state.value === 'error') return
  const snap = snapshots.value[String(week)]
  if (!snap || !snap.students?.length) {
    state.value = 'empty'
    return
  }
  state.value = 'ready'
  currentSnapshot = snap
  currentRows = snap.students
  snapshotSize.value = currentRows.length

  nextTick(() => {
    if (!chartEl.value) return
    if (!chart) {
      ensureTheme()
      chart = echarts.init(chartEl.value, 'oulad-dark')
      chart.on('click', (params) => {
        const id = params?.data?.id
        if (id) emit('update:selectedStudentId', String(id))
      })
    }
    chart.setOption(buildOption(snap), true)
    highlight(props.selectedStudentId)
  })
}

/* 右栏点名单后，中栏散点在这里闪一下并弹出 Tooltip */
function highlight(studentId) {
  if (!chart || !currentSnapshot) return
  const idx = currentRows.findIndex((r) => String(r.id) === String(studentId))
  if (idx < 0) {
    chart.setOption({ series: [{ name: '选中学生', data: [] }] })
    return
  }
  const row = currentRows[idx]
  chart.setOption({
    series: [
      {},
      { name: '选中学生', data: [{ id: row.id, value: [row.clicks, row.score] }] }
    ]
  })
  chart.dispatchAction({ type: 'showTip', seriesIndex: 0, dataIndex: idx })
}

function handleResize() {
  chart?.resize()
}

onMounted(async () => {
  await loadData()
  render()
  if (window.ResizeObserver && chartEl.value) {
    resizeObserver = new ResizeObserver(handleResize)
    resizeObserver.observe(chartEl.value)
  } else {
    window.addEventListener('resize', handleResize)
  }
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  window.removeEventListener('resize', handleResize)
  chart?.dispose()
  chart = null
})

watch(() => props.currentWeek, render)
watch(
  () => props.courseKey,
  async () => {
    state.value = 'loading'
    chart?.dispose()
    chart = null
    await loadData()
    render()
  }
)
watch(() => props.selectedStudentId, (id) => highlight(id))
</script>

<style scoped>
.bs-wrap {
  display: flex;
  flex-direction: column;
  width: 100%;
  height: 100%;
  min-height: 240px;
  background: var(--bg-panel, #151e32);
  border: 1px solid var(--border-panel, #2a3a55);
  border-radius: var(--panel-radius, 8px);
  box-sizing: border-box;
  overflow: hidden;
}

.bs-head {
  display: flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
  padding: var(--panel-padding, 14px) var(--panel-padding, 14px) 6px;
}

.bs-title {
  font-size: var(--font-size-title, 16px);
  font-weight: 600;
  color: var(--text-primary, #e5e7eb);
}

.bs-sub {
  font-size: var(--font-size-caption, 12px);
  color: var(--text-muted, #8b98ad);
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
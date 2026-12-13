<template>
  <div class="rc-wrap">
    <div class="rc-head">
      <span class="rc-sub" v-if="summary">{{ summary }}</span>
    </div>
    <div class="rc-body">
      <div v-if="state === 'loading'" class="rc-empty">数据加载中…</div>
      <div v-else-if="state === 'error'" class="rc-empty">{{ errorText }}</div>
      <div v-else-if="state === 'empty'" class="rc-empty">该班次暂无资源点击数据</div>
      <!-- 容器常驻，只切显隐；用 v-if 会销毁 DOM 导致 ECharts 实例失联 -->
      <div ref="chartEl" v-show="state === 'ready'" class="rc-chart"></div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts'
import theme from '../assets/echarts-theme.json'

const props = defineProps({
  courseKey: { type: String, default: 'FFF_2014J' },
  data: { type: Object, default: null }
})

const C = theme.semanticColors
const PASS_COLOR = C.low
const FAIL_COLOR = C.high

const chartEl = ref(null)
const state = ref('loading')
const errorText = ref('')
const summary = ref('')

let chart = null
let chartHost = null
let resizeObserver = null
let payload = null
let themeReady = false

function ensureTheme() {
  if (themeReady) return
  echarts.registerTheme('oulad-dark', theme)
  themeReady = true
}

async function loadData() {
  if (props.data) {
    payload = props.data
    render()
    return
  }
  state.value = 'loading'
  try {
    const res = await fetch(
      `${import.meta.env.BASE_URL}data/${props.courseKey}/assessment_resource.json`
    )
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    payload = await res.json()
    render()
  } catch (err) {
    state.value = 'error'
    errorText.value = `数据加载失败：${err.message}`
  }
}

function buildOption(data, box) {
  const rows = data.resource_comparison || []
  if (!rows.length) {
    state.value = 'empty'
    return null
  }

  // 字号与左右留白随卡片宽度缩放，避免大屏下显得过小
  const w = box?.width || 320
  const fontSize = Math.min(13, Math.max(9, Math.round(w * 0.036)))
  const axisLeft = Math.min(150, Math.max(62, Math.round(w * 0.32)))
  const axisRight = Math.min(70, Math.max(34, Math.round(w * 0.14)))

  const labels = rows.map((r) => r.label)
  const failValues = rows.map((r) => -r.fail_avg_clicks)
  const passValues = rows.map((r) => r.pass_avg_clicks)
  const ratios = rows.map((r) => r.ratio ?? 0)

  const maxFail = Math.max(...rows.map((r) => r.fail_avg_clicks), 1)
  const maxPass = Math.max(...rows.map((r) => r.pass_avg_clicks), 1)
  const bound = Math.ceil(Math.max(maxFail, maxPass) * 1.15)

  const avgRatio = ratios.filter((r) => r > 0)
  summary.value = avgRatio.length
    ? `优生组平均为困难组的 ${(avgRatio.reduce((a, b) => a + b, 0) / avgRatio.length).toFixed(1)} 倍`
    : ''

  return {
    grid: { left: axisLeft, right: axisRight, top: 28, bottom: 24, containLabel: false },
    legend: {
      data: ['优生组（Pass/Distinction）', '困难组（Fail/Withdrawn）'],
      top: 0,
      left: 0,
      itemGap: 10,
      itemWidth: 9,
      itemHeight: 9,
      textStyle: { fontSize: Math.max(9, fontSize - 2) }
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(24,144,255,0.06)' } },
      formatter: (params) => {
        if (!params.length) return ''
        const idx = params[0].dataIndex
        const row = rows[idx]
        return [
          `<b>${row.label}</b>（${row.activity_type}）`,
          `优生组生均：<b>${row.pass_avg_clicks}</b> 次`,
          `困难组生均：<b>${row.fail_avg_clicks}</b> 次`,
          `相差倍数：<b>${row.ratio ?? '—'}×</b>`
        ].join('<br/>')
      }
    },
    xAxis: {
      type: 'value',
      min: -bound,
      max: bound,
      axisLabel: {
        fontSize: fontSize,
        formatter: (v) => Math.abs(v)
      }
    },
    yAxis: [
      {
        type: 'category',
        data: labels,
        axisTick: { show: false },
        axisLabel: { fontSize: fontSize },
        axisLine: { lineStyle: { color: C.border } }
      },
      {
        // 右侧第二条类目轴只用来挂“倍数”，天然与柱子垂直居中，不会错位
        type: 'category',
        data: labels,
        position: 'right',
        axisTick: { show: false },
        axisLine: { show: false },
        axisLabel: {
          margin: 8,
          formatter: (value, index) => {
            const r = ratios[index]
            if (!r) return '—'
            const tone = r >= 4 ? 'good' : r >= 2 ? 'mid' : 'low'
            return `{${tone}|${r}×}`
          },
          rich: {
            good: { color: C.low, fontSize: fontSize, fontWeight: 600 },
            mid: { color: C.medium, fontSize: fontSize, fontWeight: 600 },
            low: { color: C.high, fontSize: fontSize, fontWeight: 600 }
          }
        }
      }
    ],
    series: [
      {
        name: '困难组（Fail/Withdrawn）',
        type: 'bar',
        stack: 'compare',
        barWidth: '52%',
        itemStyle: { color: FAIL_COLOR, borderRadius: [3, 0, 0, 3] },
        data: failValues
      },
      {
        name: '优生组（Pass/Distinction）',
        type: 'bar',
        stack: 'compare',
        barWidth: '52%',
        itemStyle: { color: PASS_COLOR, borderRadius: [0, 3, 3, 0] },
        data: passValues,
        markPoint: {
          symbol: 'circle',
          symbolSize: 0.1,
          label: { show: false }
        }
      }
    ]
  }
}

async function render() {
  if (!payload) return
  // 先切到 ready 让容器有尺寸，再按真实宽高算字号（容器隐藏时量不到尺寸）
  state.value = 'ready'
  await nextTick()
  const el = chartEl.value
  if (!el || !el.clientHeight) return
  const option = buildOption(payload, { width: el.clientWidth, height: el.clientHeight })
  if (!option) return
  ensureTheme()
  // 容器被替换过就重建实例，避免画到已经不在页面上的旧节点
  if (!chart || chartHost !== el) {
    chart?.dispose()
    chart = echarts.init(el, 'oulad-dark', { renderer: 'canvas' })
    chartHost = el
  }
  chart.setOption(option, true)
  chart.resize()
}

function handleResize() {
  if (!chart || !chartEl.value?.clientHeight) return
  const el = chartEl.value
  const option = buildOption(payload, { width: el.clientWidth, height: el.clientHeight })
  if (option) chart.setOption(option, true)
  chart.resize()
}

onMounted(async () => {
  if (chartEl.value) {
    resizeObserver = new ResizeObserver(handleResize)
    resizeObserver.observe(chartEl.value)
  }
  await loadData()
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  chart?.dispose()
  chart = null
  chartHost = null
})

watch(
  () => props.courseKey,
  () => {
    if (props.data) return
    chart?.clear()
    loadData()
  }
)
</script>

<style scoped>
.rc-wrap {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

.rc-head {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  padding-bottom: 0.25rem;
}

.rc-sub {
  flex: 1 1 auto;
  min-width: 0;
  font-size: 0.72rem;
  color: var(--text-sub, #8b98ad);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rc-hint {
  display: none;
}

.rc-body {
  flex: 1 1 auto;
  min-height: 0;
  position: relative;
}

.rc-chart {
  width: 100%;
  height: 100%;
}

.rc-empty {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-sub, #8b98ad);
  font-size: 0.82rem;
}
</style>
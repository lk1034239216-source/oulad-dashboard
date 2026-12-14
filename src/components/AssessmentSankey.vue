<template>
  <div class="sankey-wrap">
    <div class="sankey-head">
      <div class="sankey-head-main">
        <span class="sankey-sub" v-if="summary">{{ summary }}</span>
        <span class="sankey-legend" title="正常推进 / 迟交或缺考 / 已退课">
          <i class="dot dot-ok"></i>正常
          <i class="dot dot-warn"></i>迟交
          <i class="dot dot-lost"></i>退课
        </span>
      </div>
      <span class="sankey-chain" v-if="nodeChain">考核节点：{{ nodeChain }}</span>
    </div>
    <div class="sankey-body">
      <div v-if="state === 'loading'" class="sankey-empty">数据加载中…</div>
      <div v-else-if="state === 'error'" class="sankey-empty">{{ errorText }}</div>
      <div v-else-if="state === 'empty'" class="sankey-empty">该班次暂无考核提交流程数据</div>
      <!-- 容器常驻，只切显隐；用 v-if 会销毁 DOM 导致 ECharts 实例失联 -->
      <div ref="chartEl" v-show="state === 'ready'" class="sankey-chart"></div>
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
const STATE_COLOR = {
  正常推进: C.low,
  迟交或缺考: C.medium,
  已退课: C.high
}

const chartEl = ref(null)
const state = ref('loading')
const errorText = ref('')
const summary = ref('')
const nodeChain = ref('')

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

const STATE_OK = '正常推进'

const STATE_SHORT = {
  正常推进: '正常',
  迟交或缺考: '迟交',
  已退课: '退课'
}

function nodeState(name) {
  if (!name) return ''
  const parts = name.split('-')
  return parts.length > 1 ? parts[parts.length - 1] : ''
}

function nodeColor(name) {
  return STATE_COLOR[nodeState(name)] || C.avg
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
  const sankey = data.sankey || {}
  const nodes = sankey.nodes || []
  const links = sankey.links || []

  if (!nodes.length || !links.length) {
    state.value = 'empty'
    return null
  }

  // 卡片宽度在不同屏幕上差别很大，字号和间距按容器实际宽度缩放
  const w = box?.width || 320
  const h = box?.height || 300
  const fontSize = Math.min(14, Math.max(9, Math.round(w * 0.042)))
  const nodeWidth = Math.min(16, Math.max(8, Math.round(w * 0.045)))
  const nodeGap = Math.min(18, Math.max(8, Math.round(h * 0.016)))
  const columns = [sankey.root || '初始注册', ...(sankey.assessment_nodes || []).map((n) => n.label)]
  const plotRight = 10
  const plotWidth = Math.max(80, w - 2 - plotRight)
  const colX = (i) => 2 + ((plotWidth - nodeWidth) * i) / Math.max(1, columns.length - 1)

  // 每个节点的流出口径，用于计算“占上一节点转化率”
  const outTotal = new Map()
  for (const link of links) {
    outTotal.set(link.source, (outTotal.get(link.source) || 0) + link.value)
  }

  const rootOut = outTotal.get(sankey.root || '初始注册') || 0
  const lastLabels = (sankey.assessment_nodes || []).map((n) => n.label)
  const finalLabel = lastLabels[lastLabels.length - 1]
  const finalLost = links
    .filter((l) => l.target === `${finalLabel}-已退课`)
    .reduce((sum, l) => sum + l.value, 0)
  summary.value = rootOut
    ? `${rootOut} 人 → 流失 ${finalLost}（${((finalLost / rootOut) * 100).toFixed(1)}%）`
    : ''
  // 考核节点按周次串成一行，替代压在节点上的长标签
  nodeChain.value = lastLabels.map((l) => l.split('·').pop()).join(' → ')

  return {
    tooltip: {
      trigger: 'item',
      formatter: (params) => {
        if (params.dataType === 'edge') {
          const src = params.data.source
          const dst = params.data.target
          const value = params.data.value
          const base = outTotal.get(src) || 0
          const rate = base ? ((value / base) * 100).toFixed(1) : '0.0'
          return [
            `${src} → ${dst}`,
            `流转人数：<b>${value}</b> 人`,
            `占「${src}」：<b>${rate}%</b>`
          ].join('<br/>')
        }
        const name = params.name
        const inflow = links
          .filter((l) => l.target === name)
          .reduce((sum, l) => sum + l.value, 0)
        const outflow = outTotal.get(name) || 0
        if (!inflow && outflow) return `${name}<br/>流出：<b>${outflow}</b> 人`
        return `${name}<br/>流入：<b>${inflow}</b> 人${outflow ? `<br/>流出：<b>${outflow}</b> 人` : ''}`
      }
    },
    series: [
      {
        type: 'sankey',
        left: 2,
        right: plotRight,
        top: 10,
        bottom: 8,
        nodeWidth: nodeWidth,
        nodeGap: nodeGap,
        nodeAlign: 'justify',
        layoutIterations: 48,
        draggable: false,
        emphasis: {
          focus: 'adjacency',
          lineStyle: { opacity: 0.55 }
        },
        label: {
          color: '#1E293B',
          fontSize: fontSize,
          lineHeight: fontSize + 3,
          distance: 4,
          backgroundColor: 'rgba(255,255,255,0.92)',
          borderColor: '#E2E8F0',
          borderWidth: 1,
          padding: [2, 4],
          borderRadius: 3,
          // 节点只留三态简称；考核节点名放到头部一行“W3 → W19 → W34”，
          // 窄卡片里两行标签会和相邻列的标签叠在一起
          formatter: (p) => STATE_SHORT[nodeState(p.name)] || ''
        },
        lineStyle: {
          color: 'gradient',
          opacity: 0.24,
          curveness: 0.5
        },
        itemStyle: {
          borderWidth: 0
        },
        data: nodes.map((n) => ({
          name: n.name,
          itemStyle: { color: nodeColor(n.name) },
          label: {
            // 根节点名称已由列头承担，末列文字放左侧避免超出画布
            show: !!nodeState(n.name),
            position: n.name.startsWith(finalLabel) ? 'left' : 'right'
          }
        })),
        links: links.map((l) => ({
          source: l.source,
          target: l.target,
          value: l.value
        }))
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
  // 尺寸变了要重算字号/边距，否则大屏下文字依旧很小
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
.sankey-wrap {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

.sankey-head {
  flex: 0 0 auto;
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
  padding-bottom: 0.25rem;
}

.sankey-head-main {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
}

.sankey-chain {
  font-size: 0.66rem;
  color: var(--text-sub, #8b98ad);
  opacity: 0.8;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sankey-sub {
  font-size: 0.72rem;
  color: var(--text-sub, #8b98ad);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sankey-legend {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  font-size: 0.7rem;
  color: var(--text-sub, #8b98ad);
  white-space: nowrap;
}

.dot {
  display: inline-block;
  width: 0.45rem;
  height: 0.45rem;
  border-radius: 50%;
  margin-right: 0.2rem;
}

.dot-ok { background: var(--risk-low, #10b981); }
.dot-warn { background: var(--risk-medium, #f59e0b); }
.dot-lost { background: var(--risk-high, #ef4444); }

.sankey-body {
  flex: 1 1 auto;
  min-height: 0;
  position: relative;
}

.sankey-chart {
  width: 100%;
  height: 100%;
}

.sankey-empty {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-sub, #8b98ad);
  font-size: 0.82rem;
}
</style>
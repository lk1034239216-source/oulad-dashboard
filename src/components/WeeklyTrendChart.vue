<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts'
import theme from '../assets/echarts-theme.json'
import { useDashboardStore } from '../stores/dashboard'

const store = useDashboardStore()

const chartEl = ref(null)
let chart = null
let resizeObserver = null
let themeReady = false

function ensureTheme() {
  if (themeReady) return
  echarts.registerTheme('oulad-dark', theme)
  themeReady = true
}

const weeklySeries = computed(() => store.overviewTrend?.weekly_series || [])
const ddlMarkers = computed(() => store.overviewTrend?.ddl_markers || [])

const shortDdlLabel = (label) => {
  const match = String(label || '').match(/\(([^)]+)\)/)
  if (match) return match[1]
  return String(label || 'DDL').slice(0, 8)
}

function buildOption() {
  const series = weeklySeries.value
  const weeks = series.map((d) => Number(d.week))
  const xLabels = weeks.map((w) => `W${w}`)
  const clicks = series.map((d) => Number(d.total_clicks ?? 0))
  const withdrawn = series.map((d) => Number(d.new_withdrawn ?? 0))

  const weekMap = new Map(series.map((d) => [Number(d.week), d]))
  const ddlByWeek = new Map()
  for (const m of ddlMarkers.value) {
    const w = Number(m.week)
    if (!ddlByWeek.has(w)) ddlByWeek.set(w, [])
    ddlByWeek.get(w).push(m)
  }

  const markLineData = []
  for (const [w, items] of ddlByWeek.entries()) {
    const idx = weeks.indexOf(w)
    if (idx === -1) continue
    const mergedText = items.map((m) => shortDdlLabel(m.label)).join('/')
    markLineData.push({
      xAxis: idx,
      lineStyle: { color: '#FAAD14', type: 'dashed', width: 1.2, opacity: 0.78 },
      label: {
        show: true,
        formatter: mergedText,
        color: '#FAAD14',
        fontSize: 10,
        position: 'insideEndTop',
        distance: 4
      }
    })
  }

  const currentIdx = weeks.indexOf(Number(store.currentWeek))
  if (currentIdx !== -1) {
    markLineData.push({
      xAxis: currentIdx,
      lineStyle: { color: '#38BDF8', type: 'solid', width: 2 },
      label: {
        show: true,
        formatter: `当前 W${store.currentWeek}`,
        color: '#E5E7EB',
        backgroundColor: 'rgba(24, 144, 255, 0.85)',
        borderRadius: 3,
        padding: [2, 5],
        fontSize: 10,
        position: 'insideStartTop'
      }
    })
  }

  return {
    backgroundColor: 'transparent',
    animationDuration: 350,
    grid: {
      left: 52,
      right: 44,
      top: 34,
      bottom: 24,
      containLabel: false
    },
    legend: {
      top: 2,
      right: 8,
      itemWidth: 12,
      itemHeight: 8,
      textStyle: { color: '#A9B4C7', fontSize: 11 },
      data: ['周总点击量', '当周新增退课']
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'shadow',
        shadowStyle: { color: 'rgba(24, 144, 255, 0.08)' }
      },
      backgroundColor: '#151E32',
      borderColor: '#2A3A55',
      borderWidth: 1,
      padding: [10, 12],
      textStyle: { color: '#E5E7EB', fontSize: 12, lineHeight: 20 },
      formatter: (params) => {
        if (!Array.isArray(params) || !params.length) return ''
        const idx = params[0].dataIndex
        const w = weeks[idx]
        const row = weekMap.get(w)
        if (!row) return ''
        const wTitle = w < 0 ? `开课前第 ${Math.abs(w)} 周 (W${w})` : `第 ${w} 周 (W${w})`
        const ratePct = (Number(row.active_rate ?? 0) * 100).toFixed(1)
        const lines = [
          `<div style="font-weight:600;margin-bottom:4px;">${wTitle}</div>`,
          `<div><span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:#1890FF;margin-right:6px;"></span>周总点击量：<b>${Number(row.total_clicks).toLocaleString('zh-CN')}</b> 次</div>`,
          `<div><span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:#FF4D4F;margin-right:6px;"></span>新增退课：<b>${row.new_withdrawn}</b> 人</div>`,
          `<div style="color:#A9B4C7;">在读 ${Number(row.enrolled_count).toLocaleString('zh-CN')} 人 · 活跃率 ${ratePct}%</div>`
        ]
        const ddls = ddlByWeek.get(w)
        if (ddls && ddls.length) {
          const ddlNames = ddls.map((d) => `${d.label} (${d.weight}%)`).join('、')
          lines.push(`<div style="color:#FAAD14;">● 考核节点：${ddlNames}</div>`)
        }
        return lines.slice(0, 5).join('')
      }
    },
    xAxis: {
      type: 'category',
      data: xLabels,
      boundaryGap: true,
      axisLine: { lineStyle: { color: '#2A3A55' } },
      axisLabel: {
        color: '#8B98AD',
        fontSize: 11,
        interval: (index) => {
          const w = weeks[index]
          return w === -2 || w === 0 || w % 5 === 0 || w === 35
        }
      }
    },
    yAxis: [
      {
        type: 'value',
        name: '点击量',
        nameTextStyle: { color: '#8B98AD', fontSize: 11, align: 'left', padding: [0, 0, 0, -24] },
        axisLabel: {
          color: '#8B98AD',
          fontSize: 11,
          formatter: (val) => (val >= 10000 ? `${(val / 10000).toFixed(0)}w` : val)
        },
        splitLine: { lineStyle: { color: '#1E2A44', type: 'dashed' } }
      },
      {
        type: 'value',
        name: '退课(人)',
        nameTextStyle: { color: '#8B98AD', fontSize: 11, align: 'right', padding: [0, -18, 0, 0] },
        minInterval: 1,
        axisLabel: { color: '#8B98AD', fontSize: 11 },
        splitLine: { show: false }
      }
    ],
    series: [
      {
        name: '周总点击量',
        type: 'line',
        yAxisIndex: 0,
        smooth: 0.3,
        showSymbol: false,
        symbolSize: 6,
        lineStyle: { width: 2.2, color: '#1890FF' },
        itemStyle: { color: '#1890FF' },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(24, 144, 255, 0.34)' },
            { offset: 1, color: 'rgba(24, 144, 255, 0.02)' }
          ])
        },
        data: clicks,
        markLine: {
          symbol: ['none', 'none'],
          silent: true,
          data: markLineData
        }
      },
      {
        name: '当周新增退课',
        type: 'bar',
        yAxisIndex: 1,
        barMaxWidth: 10,
        itemStyle: {
          color: 'rgba(255, 77, 79, 0.72)',
          borderRadius: [3, 3, 0, 0]
        },
        data: withdrawn
      }
    ]
  }
}

function initOrRender() {
  if (!weeklySeries.value.length || !chartEl.value) return
  // 容器隐藏时量不到尺寸，等 ResizeObserver 回调里再来一次
  if (!chartEl.value.clientHeight) return
  ensureTheme()
  if (!chart) {
    chart = echarts.init(chartEl.value, 'oulad-dark')
    chart.on('click', (params) => {
      const idx = params?.dataIndex
      const row = weeklySeries.value[idx]
      if (row && row.week !== undefined) {
        store.setWeek(row.week)
      }
    })
  }
  chart.setOption(buildOption(), true)
}

onMounted(async () => {
  await nextTick()
  if (chartEl.value && typeof ResizeObserver !== 'undefined') {
    // 尺寸变化时重画，兼顾「从加载态切换为图表」时容器刚出现的场景
    resizeObserver = new ResizeObserver(() => {
      if (!chartEl.value?.clientHeight) return
      initOrRender()
    })
    resizeObserver.observe(chartEl.value)
  }
  initOrRender()
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  resizeObserver = null
  chart?.dispose()
  chart = null
})

watch(
  [() => store.overviewTrend, () => store.currentWeek],
  async () => {
    await nextTick()
    initOrRender()
  },
  { deep: false }
)
</script>

<template>
  <div class="trend-wrap">
    <div v-if="store.overviewError" class="trend-empty">{{ store.overviewError }}</div>
    <div v-else-if="!weeklySeries.length" class="trend-empty">
      {{ store.overviewLoading ? '正在加载周度时序数据…' : '暂无该课程周度趋势数据' }}
    </div>
    <!-- 容器常驻只切显隐：用 v-else 会销毁 DOM，切换班次后 ECharts 实例就失联了 -->
    <div ref="chartEl" v-show="!store.overviewError && weeklySeries.length" class="trend-chart" />
  </div>
</template>

<style scoped>
.trend-wrap {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 0;
}

.trend-chart {
  width: 100%;
  height: 100%;
}

.trend-empty {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--font-size-body, 13px);
  color: var(--text-muted, #8b98ad);
}
</style>

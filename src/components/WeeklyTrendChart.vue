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

const formatDdlLabels = (markers) => {
  let cmaSeq = 0
  const byWeek = new Map()
  const sorted = [...markers].sort((a, b) => Number(a.week) - Number(b.week))
  for (const m of sorted) {
    const w = Number(m.week)
    const raw = String(m.label || 'DDL')
    const paren = raw.match(/\(([^)]+)\)/)
    let tag = paren ? paren[1] : raw.slice(0, 8)
    if (/^CMA\b/i.test(tag)) {
      cmaSeq += 1
      tag = `CMA${cmaSeq}`
    }
    if (!byWeek.has(w)) byWeek.set(w, [])
    const list = byWeek.get(w)
    if (!list.includes(tag)) list.push(tag)
  }
  return byWeek
}

function buildOption() {
  const series = weeklySeries.value
  const weeks = series.map((d) => Number(d.week))
  const xLabels = weeks.map((w) => `W${w}`)
  const clicks = series.map((d) => Number(d.total_clicks ?? 0))
  const withdrawn = series.map((d) => Number(d.new_withdrawn ?? 0))

  const weekMap = new Map(series.map((d) => [Number(d.week), d]))
  const ddlRawByWeek = new Map()
  for (const m of ddlMarkers.value) {
    const w = Number(m.week)
    if (!ddlRawByWeek.has(w)) ddlRawByWeek.set(w, [])
    ddlRawByWeek.get(w).push(m)
  }
  const ddlTagsByWeek = formatDdlLabels(ddlMarkers.value)

  const markLineData = []
  let lastUpperWeek = -999
  for (const [w, tags] of ddlTagsByWeek.entries()) {
    const idx = weeks.indexOf(w)
    if (idx === -1) continue
    const mergedText = tags.join('/')
    const isCrowded = w - lastUpperWeek <= 4
    if (!isCrowded) lastUpperWeek = w
    markLineData.push({
      xAxis: idx,
      lineStyle: { color: '#F59E0B', type: 'dashed', width: 1.2, opacity: 0.72 },
      label: {
        show: true,
        formatter: mergedText,
        color: '#B45309',
        fontSize: 10,
        fontWeight: 500,
        position: isCrowded ? 'insideEndTop' : 'end',
        rotate: 0,
        distance: isCrowded ? 4 : 3,
        backgroundColor: 'rgba(255, 255, 255, 0.86)',
        padding: [1, 3],
        borderRadius: 2
      }
    })
  }

  const currentIdx = weeks.indexOf(Number(store.currentWeek))
  if (currentIdx !== -1) {
    markLineData.push({
      xAxis: currentIdx,
      lineStyle: { color: '#2563EB', type: 'solid', width: 1.8 },
      label: {
        show: true,
        formatter: `W${store.currentWeek}`,
        color: '#FFFFFF',
        backgroundColor: '#2563EB',
        borderRadius: 4,
        padding: [2, 6],
        fontSize: 10,
        fontWeight: 600,
        position: 'end',
        rotate: 0,
        distance: 18
      }
    })
  }

  return {
    backgroundColor: 'transparent',
    animationDuration: 320,
    grid: {
      left: 46,
      right: 40,
      top: 56,
      bottom: 22,
      containLabel: false
    },
    legend: {
      top: 0,
      left: 'center',
      itemWidth: 11,
      itemHeight: 7,
      itemGap: 16,
      textStyle: { color: '#475569', fontSize: 11 },
      data: ['周总点击量', '当周新增退课']
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'shadow',
        shadowStyle: { color: 'rgba(37, 99, 235, 0.06)' }
      },
      backgroundColor: 'rgba(255, 255, 255, 0.96)',
      borderColor: '#E2E8F0',
      borderWidth: 1,
      padding: [10, 12],
      textStyle: { color: '#0F172A', fontSize: 12, lineHeight: 20 },
      extraCssText: 'border-radius:8px;box-shadow:0 8px 24px rgba(15,23,42,.10);',
      formatter: (params) => {
        if (!Array.isArray(params) || !params.length) return ''
        const idx = params[0].dataIndex
        const w = weeks[idx]
        const row = weekMap.get(w)
        if (!row) return ''
        const wTitle = w < 0 ? `开课前第 ${Math.abs(w)} 周 (W${w})` : `第 ${w} 周 (W${w})`
        const ratePct = (Number(row.active_rate ?? 0) * 100).toFixed(1)
        const lines = [
          `<div style="font-weight:600;margin-bottom:4px;color:#0F172A;">${wTitle}</div>`,
          `<div><span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:#2563EB;margin-right:6px;"></span>周总点击量：<b>${Number(row.total_clicks).toLocaleString('zh-CN')}</b> 次</div>`,
          `<div><span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:#EF4444;margin-right:6px;"></span>新增退课：<b>${row.new_withdrawn}</b> 人</div>`,
          `<div style="color:#475569;">在读 ${Number(row.enrolled_count).toLocaleString('zh-CN')} 人 · 活跃率 ${ratePct}%</div>`
        ]
        const ddls = ddlRawByWeek.get(w)
        if (ddls && ddls.length) {
          const ddlNames = ddls.map((d) => `${d.label} (${d.weight}%)`).join('、')
          lines.push(`<div style="color:#D97706;">● 考核节点：${ddlNames}</div>`)
        }
        return lines.slice(0, 5).join('')
      }
    },
    xAxis: {
      type: 'category',
      data: xLabels,
      boundaryGap: true,
      axisLine: { lineStyle: { color: '#CBD5E1' } },
      axisTick: { show: false },
      axisLabel: {
        color: '#64748B',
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
        nameGap: 36,
        nameTextStyle: { color: '#64748B', fontSize: 11, align: 'left', padding: [0, 0, 0, -26] },
        axisLabel: {
          color: '#64748B',
          fontSize: 11,
          formatter: (val) => (val >= 10000 ? `${(val / 10000).toFixed(0)}w` : val)
        },
        splitLine: { lineStyle: { color: '#E2E8F0', type: 'dashed' } }
      },
      {
        type: 'value',
        name: '退课(人)',
        nameGap: 36,
        nameTextStyle: { color: '#64748B', fontSize: 11, align: 'right', padding: [0, -18, 0, 0] },
        minInterval: 1,
        axisLabel: { color: '#64748B', fontSize: 11 },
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
        lineStyle: { width: 2.2, color: '#2563EB' },
        itemStyle: { color: '#2563EB' },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(37, 99, 235, 0.20)' },
            { offset: 1, color: 'rgba(37, 99, 235, 0.01)' }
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
        barMaxWidth: 9,
        itemStyle: {
          color: 'rgba(239, 68, 68, 0.72)',
          borderRadius: [3, 3, 0, 0]
        },
        data: withdrawn
      }
    ]
  }
}

function initOrRender() {
  if (!weeklySeries.value.length || !chartEl.value) return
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
    resizeObserver = new ResizeObserver(() => {
      if (!chartEl.value?.clientHeight) return
      initOrRender()
      chart?.resize()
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
    <!-- 容器常驻只切显隐，避免切换班次销毁 DOM 导致 ECharts 实例失联 -->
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
  color: var(--text-muted, #64748b);
}
</style>

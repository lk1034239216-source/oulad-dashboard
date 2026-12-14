<template>
  <div class="srd">
    <div class="srd__head">
      <template v-if="state === 'ready' && student">
        <span class="srd__name">学生 {{ student.id_student }}</span>
        <span class="srd__badge" :style="badgeStyle">
          {{ RISK_LABEL[student.risk_level] || student.risk_level }}
        </span>
        <span class="srd__score">风险分 {{ Number(student.risk_score).toFixed(3) }}</span>
      </template>
      <template v-else-if="state === 'ready' && selectedId">
        <span class="srd__name">学生 {{ selectedId }}</span>
        <span class="srd__hint">本周未进入预警榜单</span>
      </template>
      <template v-else>
        <span class="srd__name">个体 vs 班级均值</span>
        <span class="srd__hint">点击左侧榜单任意学生</span>
      </template>
      <span class="srd__week" v-if="activeWeek !== null">第 {{ activeWeek }} 周</span>
    </div>

    <div v-if="state === 'ready'" class="srd__body">
      <div ref="chartEl" class="srd__chart"></div>
    </div>
    <div v-else class="srd__empty">
      {{ state === 'error' ? errorText : '暂无该周测评数据' }}
      <small v-if="state === 'empty'">第 0–2 周尚未出分，拖动时间轴至第 3 周后再看</small>
    </div>

    <div v-if="state === 'ready' && student && weak" class="srd__foot">
      <span v-if="allZero" class="srd__gap srd__gap--flat">
        完全失联 · 五维均为 0（开课以来零点击、全部缺考）
      </span>
      <template v-else>
        <span class="srd__gap" :style="{ color: weak.delta < 0 ? '#FF7875' : '#95DE64' }">
          短板 · {{ weak.name }} {{ weak.value.toFixed(1) }}
          <i>（班 {{ weak.classValue.toFixed(1) }}）</i>
        </span>
        <span v-if="strong && strong.delta > 0" class="srd__gap" style="color: #95DE64">
          优势 · {{ strong.name }} {{ strong.value.toFixed(1) }}
        </span>
        <span v-else class="srd__gap srd__gap--flat">五维均未高于班级均值</span>
      </template>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'
import theme from '../assets/echarts-theme.json'
import {
  RISK_LABEL,
  loadRiskProfile,
  resolveSnapshotWeek,
  weekKeysOf
} from '../composables/useRiskProfile'

const props = defineProps({
  courseKey: { type: String, default: 'FFF_2014J' },
  currentWeek: { type: Number, default: 16 },
  selectedStudentId: { type: String, default: null },
  data: { type: Object, default: null }
})

const C = theme.semanticColors
const RISK_COLOR = { high: C.high, medium: C.medium, low: C.low }

const payload = ref(props.data)
const state = ref('loading')
const errorText = ref('')
const activeWeek = ref(null)
const chartEl = ref(null)

let chart = null
let resizeObserver = null
let themeReady = false

const snapshots = computed(() => payload.value?.snapshots || {})
const weekKeys = computed(() => weekKeysOf(payload.value))
const snapshot = computed(() =>
  activeWeek.value === null ? null : snapshots.value[String(activeWeek.value)]
)
const dimensions = computed(() => payload.value?.radar_dimensions || [])
const classAvg = computed(() => snapshot.value?.class_avg_radar || [])
const selectedId = computed(() =>
  props.selectedStudentId === null ? null : String(props.selectedStudentId)
)
const student = computed(() => {
  if (!selectedId.value) return null
  return (snapshot.value?.alert_list || []).find(
    (r) => String(r.id_student) === selectedId.value
  ) || null
})

// 完全失联型学生五维全为 0，雷达图会缩成圆心一个点，需要文案解释而不是让人以为图表坏了
const allZero = computed(() => {
  const values = student.value?.radar_values || []
  return values.length > 0 && values.every((v) => (Number(v) || 0) === 0)
})

const badgeStyle = computed(() => {
  const color = RISK_COLOR[student.value?.risk_level] || C.textMuted
  return {
    color,
    borderColor: `${color}66`,
    background: `${color}1f`
  }
})

/** 五维中相对班级均值差距最大的一维（负值即短板）；优势仅在确实高于班级均值时展示 */
function extrema() {
  const dims = dimensions.value
  const values = student.value?.radar_values || []
  if (!dims.length || !values.length || !student.value) return { weak: null, strong: null }
  let weak = null
  let strong = null
  dims.forEach((d, i) => {
    const v = Number(values[i]) || 0
    const c = Number(classAvg.value[i]) || 0
    const item = { name: d.name, value: v, classValue: c, delta: v - c }
    if (!weak || item.delta < weak.delta) weak = item
    if (!strong || item.delta > strong.delta) strong = item
  })
  return { weak, strong }
}

const ext = computed(extrema)
const weak = computed(() => ext.value.weak)
const strong = computed(() => ext.value.strong)

function ensureTheme() {
  if (themeReady) return
  echarts.registerTheme('oulad-dark', theme)
  themeReady = true
}

function buildOption() {
  const dims = dimensions.value
  const indicator = dims.map((d) => ({ name: d.name, max: d.max || 100 }))
  const avg = classAvg.value.map((v) => Number(v) || 0)
  const color = RISK_COLOR[student.value?.risk_level] || C.avg

  const series = [
    {
      name: '班级均值',
      type: 'radar',
      symbolSize: 3,
      lineStyle: { color: C.avg, width: 1.3, type: 'dashed', opacity: 0.9 },
      itemStyle: { color: C.avg },
      areaStyle: { color: C.avg, opacity: 0.05 },
      emphasis: { lineStyle: { width: 2 } },
      data: [{ value: avg, name: '班级均值' }]
    }
  ]

  if (student.value) {
    series.push({
      name: `学生 ${student.value.id_student}`,
      type: 'radar',
      symbolSize: 5,
      lineStyle: { color, width: 2 },
      itemStyle: { color },
      areaStyle: { color, opacity: 0.22 },
      emphasis: { lineStyle: { width: 2.6 }, areaStyle: { opacity: 0.32 } },
      data: [{ value: (student.value.radar_values || []).map((v) => Number(v) || 0), name: '该生' }]
    })
  }

  return {
    backgroundColor: 'transparent',
    animationDuration: 360,
    legend: {
      bottom: 0,
      itemWidth: 10,
      itemHeight: 6,
      textStyle: { color: C.textSecondary, fontSize: 11 },
      data: series.map((s) => s.name)
    },
    tooltip: {
      trigger: 'item',
      formatter: () => {
        const values = student.value?.radar_values || []
        const rows = dims.map((d, i) => {
          const cur = Number(values[i])
          const avgV = Number(avg[i])
          if (!student.value || !Number.isFinite(cur)) {
            return `<div>${d.name}：<b>${avgV.toFixed(1)}</b></div>`
          }
          const diff = cur - avgV
          const sign = diff >= 0 ? '+' : ''
          const colorText = diff >= 0 ? '#95DE64' : '#FF7875'
          return `<div>${d.name}：<b>${cur.toFixed(1)}</b> <span style="color:${C.textMuted}">/ 班 ${avgV.toFixed(1)}</span> <span style="color:${colorText}">${sign}${diff.toFixed(1)}</span></div>`
        })
        const title = student.value
          ? `学生 ${student.value.id_student} · ${RISK_LABEL[student.value.risk_level]}`
          : '班级五维均值'
        return `<div style="font-weight:600;margin-bottom:6px">${title}</div>${rows.join('')}`
      }
    },
    radar: {
      indicator,
      center: ['50%', '46%'],
      radius: '62%',
      splitNumber: 4,
      axisName: { color: C.textSecondary, fontSize: 11 },
      axisLine: { lineStyle: { color: C.gridLine } },
      splitLine: { lineStyle: { color: C.gridLine } },
      splitArea: {
        areaStyle: { color: ['rgba(255,255,255,0.012)', 'rgba(255,255,255,0.03)'] }
      }
    },
    series
  }
}

async function loadData() {
  if (props.data) {
    payload.value = props.data
    return
  }
  state.value = 'loading'
  try {
    payload.value = await loadRiskProfile(props.courseKey)
  } catch (err) {
    state.value = 'error'
    errorText.value = err.message || '风险数据加载失败'
    payload.value = null
  }
}

function applyWeek() {
  if (!payload.value) return
  const week = resolveSnapshotWeek(weekKeys.value, props.currentWeek)
  if (week === null || !snapshots.value[String(week)]) {
    activeWeek.value = null
    state.value = 'empty'
    return
  }
  activeWeek.value = week
  state.value = 'ready'
}

function ensureChart() {
  if (chart && chart.getDom() !== chartEl.value) {
    chart.dispose()
    chart = null
  }
  if (!chart && chartEl.value) {
    ensureTheme()
    chart = echarts.init(chartEl.value, 'oulad-dark')
  }
  return chart
}

function render() {
  if (state.value !== 'ready') {
    chart?.dispose()
    chart = null
    return
  }
  nextTick(() => {
    if (!chartEl.value) return
    const c = ensureChart()
    c.setOption(buildOption(), true)
  })
}

function handleResize() {
  chart?.resize()
}

onMounted(async () => {
  window.addEventListener('resize', handleResize)
  await loadData()
  applyWeek()
  render()
  if (chartEl.value && window.ResizeObserver) {
    resizeObserver = new ResizeObserver(handleResize)
    resizeObserver.observe(chartEl.value)
  }
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  resizeObserver?.disconnect()
  resizeObserver = null
  chart?.dispose()
  chart = null
})

watch(
  () => props.currentWeek,
  () => {
    applyWeek()
    render()
  }
)

watch(
  () => props.courseKey,
  async () => {
    await loadData()
    applyWeek()
    render()
  }
)

watch(
  () => props.selectedStudentId,
  () => render()
)

watch(
  () => props.data,
  (val) => {
    if (!val) return
    payload.value = val
    applyWeek()
    render()
  }
)
</script>

<style scoped>
.srd {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

.srd__head {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  gap: 8px;
  padding-bottom: 2px;
  min-width: 0;
}

.srd__name {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary, #e5e7eb);
  white-space: nowrap;
}

.srd__badge {
  padding: 0 7px;
  border: 1px solid;
  border-radius: 999px;
  font-size: 11px;
  line-height: 17px;
  white-space: nowrap;
}

.srd__score {
  font-family: var(--font-family-num, 'DIN Alternate', sans-serif);
  font-size: 12px;
  color: var(--text-secondary, #a9b4c7);
  white-space: nowrap;
}

.srd__hint {
  font-size: 11px;
  color: var(--text-muted, #8b98ad);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.srd__week {
  margin-left: auto;
  font-size: 11px;
  color: var(--text-muted, #8b98ad);
  white-space: nowrap;
}

.srd__body {
  flex: 1 1 auto;
  min-height: 0;
}

.srd__chart {
  width: 100%;
  height: 100%;
}

.srd__empty {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  font-size: 13px;
  color: var(--text-muted, #8b98ad);
}

.srd__empty small {
  font-size: 11px;
  opacity: 0.75;
}

.srd__foot {
  flex: 0 0 auto;
  display: flex;
  gap: 10px;
  padding-top: 2px;
  font-size: 11px;
  white-space: nowrap;
  overflow: hidden;
}

.srd__gap i {
  font-style: normal;
  color: var(--text-muted, #8b98ad);
}

.srd__gap--flat {
  color: var(--text-muted, #8b98ad);
}
</style>

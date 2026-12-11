<script setup>
import { computed } from 'vue'
import { useDashboardStore } from '../stores/dashboard'

const store = useDashboardStore()

const stats = computed(() => store.currentWeekStats)
const prevStats = computed(() => store.prevWeekStats)

const hasRiskData = computed(() => {
  const series = store.overviewTrend?.weekly_series
  if (!Array.isArray(series) || !series.length) return false
  return series.some((item) => Number(item.high_risk_count) > 0)
})

const activeRatePct = computed(() => {
  if (!stats.value) return '—'
  return `${(Number(stats.value.active_rate ?? 0) * 100).toFixed(1)}%`
})

const activeRateColor = computed(() => {
  if (!stats.value) return 'var(--text-primary, #e5e7eb)'
  const r = Number(stats.value.active_rate ?? 0)
  if (r >= 0.7) return 'var(--risk-low, #52c41a)'
  if (r >= 0.5) return 'var(--risk-medium, #faad14)'
  return 'var(--risk-high, #ff4d4f)'
})

const activeRateDelta = computed(() => {
  if (!stats.value || !prevStats.value) return null
  const diff = (Number(stats.value.active_rate ?? 0) - Number(prevStats.value.active_rate ?? 0)) * 100
  const sign = diff >= 0 ? '+' : ''
  return {
    text: `${sign}${diff.toFixed(1)}%`,
    positive: diff >= 0
  }
})

const scoreValue = computed(() => {
  if (!stats.value) return 0
  return Number(stats.value.cumulative_avg_score ?? 0)
})

const isPreAssessment = computed(() => Number(store.currentWeek) <= 1 && scoreValue.value === 0)

const scoreColor = computed(() => {
  if (!stats.value || isPreAssessment.value) return 'var(--text-muted, #8b98ad)'
  const s = scoreValue.value
  if (s >= 70) return 'var(--risk-low, #52c41a)'
  if (s >= 60) return 'var(--risk-medium, #faad14)'
  return 'var(--risk-high, #ff4d4f)'
})

const highRiskCount = computed(() => Number(stats.value?.high_risk_count ?? 0))

const highRiskRatio = computed(() => {
  const enrolled = Number(stats.value?.enrolled_count ?? 0)
  if (!enrolled || !hasRiskData.value) return null
  return ((highRiskCount.value / enrolled) * 100).toFixed(1)
})

const highRiskTone = computed(() => {
  if (!hasRiskData.value) return 'var(--text-muted, #8b98ad)'
  const enrolled = Number(stats.value?.enrolled_count ?? 0)
  const ratio = enrolled > 0 ? highRiskCount.value / enrolled : 0
  if (ratio >= 0.15 || highRiskCount.value >= 200) return 'var(--risk-high, #ff4d4f)'
  if (ratio >= 0.05 || highRiskCount.value >= 50) return 'var(--risk-medium, #faad14)'
  return 'var(--risk-low, #52c41a)'
})
</script>

<template>
  <div v-if="store.overviewError" class="kpi-state">{{ store.overviewError }}</div>
  <div v-else-if="!stats" class="kpi-state">
    {{ store.overviewLoading ? '正在加载本周核心指标…' : '暂无该周统计指标' }}
  </div>

  <div v-else class="kpi-grid">
    <!-- 1. 在读人数 -->
    <article class="kpi-card kpi-card--info">
      <div class="kpi-card__label">当前在读人数</div>
      <div class="kpi-card__value">{{ Number(stats.enrolled_count).toLocaleString('zh-CN') }}</div>
      <div class="kpi-card__sub">
        <span v-if="stats.new_withdrawn > 0" class="tone-high">
          本周退课 +{{ stats.new_withdrawn }} 人
        </span>
        <span v-else class="tone-muted">本周无新增退课</span>
      </div>
    </article>

    <!-- 2. 本周活跃率 -->
    <article class="kpi-card" :style="{ '--card-accent': activeRateColor }">
      <div class="kpi-card__label">本周活跃率</div>
      <div class="kpi-card__value" :style="{ color: activeRateColor }">{{ activeRatePct }}</div>
      <div class="kpi-card__sub">
        <span>活跃 {{ Number(stats.active_students).toLocaleString('zh-CN') }} 人</span>
        <span
          v-if="activeRateDelta"
          :class="activeRateDelta.positive ? 'tone-low' : 'tone-high'"
        >
          ({{ activeRateDelta.text }})
        </span>
      </div>
    </article>

    <!-- 3. 累计测评均分 -->
    <article class="kpi-card" :style="{ '--card-accent': scoreColor }">
      <div class="kpi-card__label">累计测评均分</div>
      <div class="kpi-card__value" :style="{ color: scoreColor }">
        {{ scoreValue.toFixed(2) }}
      </div>
      <div class="kpi-card__sub">
        <span v-if="isPreAssessment" class="tone-muted">开课初期 · 尚未出分</span>
        <span v-else class="tone-muted">截至第 {{ stats.week }} 周加权均分</span>
      </div>
    </article>

    <!-- 4. 高危待干预人数 -->
    <article class="kpi-card" :style="{ '--card-accent': highRiskTone }">
      <div class="kpi-card__label">
        高危待干预
        <span class="status-dot" :style="{ background: highRiskTone }" />
      </div>
      <div class="kpi-card__value" :style="{ color: highRiskTone }">
        {{ highRiskCount.toLocaleString('zh-CN') }}
      </div>
      <div class="kpi-card__sub">
        <span v-if="!hasRiskData" class="tone-muted">待成员 D 风险表同步</span>
        <span v-else class="tone-muted">占在读 {{ highRiskRatio }}%</span>
      </div>
    </article>
  </div>
</template>

<style scoped>
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.55rem;
}

.kpi-card {
  --card-accent: var(--metric-avg, #1890ff);
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 0.2rem;
  padding: 0.5rem 0.65rem;
  border-radius: 0.42rem;
  background: rgba(11, 17, 32, 0.58);
  border: 1px solid var(--border-panel, #2a3a55);
  border-left: 3px solid var(--card-accent);
  min-width: 0;
}

.kpi-card--info {
  --card-accent: var(--metric-avg, #1890ff);
}

.kpi-card__label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: var(--font-size-caption, 12px);
  color: var(--text-secondary, #a9b4c7);
  white-space: nowrap;
}

.kpi-card__value {
  font-family: var(--font-family-num, 'DIN Alternate', sans-serif);
  font-variant-numeric: tabular-nums;
  font-size: 1.55rem;
  line-height: 1.15;
  font-weight: 700;
  color: var(--text-primary, #e5e7eb);
  letter-spacing: 0.02em;
}

.kpi-card__sub {
  font-size: 0.72rem;
  color: var(--text-muted, #8b98ad);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.status-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex: 0 0 auto;
}

.tone-high {
  color: var(--risk-high, #ff4d4f);
}

.tone-low {
  color: var(--risk-low, #52c41a);
}

.tone-muted {
  color: var(--text-muted, #8b98ad);
}

.kpi-state {
  min-height: 4.3rem;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--font-size-body, 13px);
  color: var(--text-muted, #8b98ad);
}
</style>

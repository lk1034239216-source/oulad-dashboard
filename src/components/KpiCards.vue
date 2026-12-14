<script setup>
import { computed } from 'vue'
import { useDashboardStore } from '../stores/dashboard'
import HelpTip from './HelpTip.vue'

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
  if (!stats.value) return 'var(--text-primary, #0f172a)'
  const r = Number(stats.value.active_rate ?? 0)
  if (r >= 0.7) return '#059669'
  if (r >= 0.5) return '#D97706'
  return '#DC2626'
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
  if (!stats.value || isPreAssessment.value) return 'var(--text-muted, #64748b)'
  const s = scoreValue.value
  if (s >= 70) return '#059669'
  if (s >= 60) return '#D97706'
  return '#DC2626'
})

const highRiskCount = computed(() => Number(stats.value?.high_risk_count ?? 0))

const highRiskRatio = computed(() => {
  const enrolled = Number(stats.value?.enrolled_count ?? 0)
  if (!enrolled || !hasRiskData.value) return null
  return ((highRiskCount.value / enrolled) * 100).toFixed(1)
})

const highRiskTone = computed(() => {
  if (!hasRiskData.value) return 'var(--text-muted, #64748b)'
  const enrolled = Number(stats.value?.enrolled_count ?? 0)
  const ratio = enrolled > 0 ? highRiskCount.value / enrolled : 0
  if (ratio >= 0.15 || highRiskCount.value >= 200) return '#DC2626'
  if (ratio >= 0.05 || highRiskCount.value >= 50) return '#D97706'
  return '#059669'
})
</script>

<template>
  <section class="kpi-strip" aria-label="本周核心督学指标">
    <div v-if="store.overviewError" class="kpi-state">{{ store.overviewError }}</div>
    <div v-else-if="!stats" class="kpi-state">
      {{ store.overviewLoading ? '正在加载本周核心指标…' : '暂无该周统计指标' }}
    </div>

    <div v-else class="kpi-grid">
      <!-- 1. 在读人数 -->
      <article class="kpi-item">
        <div class="kpi-item__label">
          <span class="label-with-help">
            当前在读人数
            <HelpTip size="sm" title="当前在读人数" text="截至当前教学周仍未办理退课的在读学生总数（已剔除开课前注销样本）；下方红标提示当周新增退课人数。" />
          </span>
        </div>
        <div class="kpi-item__value">{{ Number(stats.enrolled_count).toLocaleString('zh-CN') }}</div>
        <div class="kpi-item__sub">
          <span v-if="stats.new_withdrawn > 0" class="pill pill--danger">
            本周退课 +{{ stats.new_withdrawn }} 人
          </span>
          <span v-else class="pill pill--neutral">本周无新增退课</span>
        </div>
      </article>

      <!-- 2. 本周活跃率 -->
      <article class="kpi-item">
        <div class="kpi-item__label">
          <span class="label-with-help">
            本周活跃率
            <HelpTip size="sm" title="本周活跃率" text="本周在学习平台产生点击行为的在读人数占当前在读总人数的比例，括号内为较上一教学周的环比百分点变化。" />
          </span>
        </div>
        <div class="kpi-item__value" :style="{ color: activeRateColor }">{{ activeRatePct }}</div>
        <div class="kpi-item__sub">
          <span class="sub-text">活跃 {{ Number(stats.active_students).toLocaleString('zh-CN') }} 人</span>
          <span
            v-if="activeRateDelta"
            class="pill"
            :class="activeRateDelta.positive ? 'pill--success' : 'pill--danger'"
          >
            {{ activeRateDelta.text }}
          </span>
        </div>
      </article>

      <!-- 3. 累计测评均分 -->
      <article class="kpi-item">
        <div class="kpi-item__label">
          <span class="label-with-help">
            累计测评均分
            <HelpTip size="sm" title="累计测评均分" text="截至当前周已到达截止日（DDL）的测评加权平均分（缺考按 0 分计）；第 -2 至第 1 周尚未有作业截止时显示 0.00。" />
          </span>
        </div>
        <div class="kpi-item__value" :style="{ color: scoreColor }">
          {{ scoreValue.toFixed(2) }}
        </div>
        <div class="kpi-item__sub">
          <span v-if="isPreAssessment" class="pill pill--neutral">开课初期 · 尚未出分</span>
          <span v-else class="sub-text">截至第 {{ stats.week }} 周加权均分</span>
        </div>
      </article>

      <!-- 4. 高危待干预人数 -->
      <article class="kpi-item">
        <div class="kpi-item__label">
          <span class="label-with-help">
            高危待干预
            <HelpTip size="sm" title="高危待干预" text="综合风险分 Risk > 0.6 的学生人数（由均分 40%、连续未登录 35%、逾期率 25% 加权计算），与右侧高危督学榜单统计完全一致。" />
          </span>
          <span class="status-dot" :style="{ background: highRiskTone }" />
        </div>
        <div class="kpi-item__value" :style="{ color: highRiskTone }">
          {{ highRiskCount.toLocaleString('zh-CN') }}
        </div>
        <div class="kpi-item__sub">
          <span v-if="!hasRiskData" class="pill pill--neutral">待风险表同步</span>
          <span v-else class="pill pill--danger">占在读 {{ highRiskRatio }}%</span>
        </div>
      </article>
    </div>
  </section>
</template>

<style scoped>
.kpi-strip {
  background: var(--bg-panel, #ffffff);
  border: 1px solid var(--border-panel, #e2e8f0);
  border-radius: var(--panel-radius, 10px);
  box-shadow: var(--panel-shadow, 0 1px 3px rgba(15, 23, 42, 0.05));
  padding: 0.55rem 0.25rem;
}

.kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.kpi-item {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 0.22rem;
  padding: 0.15rem 0.85rem;
  min-width: 0;
}

.kpi-item + .kpi-item {
  border-left: 1px solid #F1F5F9;
}

.kpi-item__label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 0.76rem;
  font-weight: 500;
  color: var(--text-muted, #64748b);
  white-space: nowrap;
}

.label-with-help {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
}

.kpi-item__value {
  font-family: var(--font-family-num, 'DIN Alternate', sans-serif);
  font-variant-numeric: tabular-nums;
  font-size: 1.6rem;
  line-height: 1.12;
  font-weight: 700;
  color: var(--text-primary, #0f172a);
  letter-spacing: 0.01em;
}

.kpi-item__sub {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.72rem;
  color: var(--text-muted, #64748b);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sub-text {
  overflow: hidden;
  text-overflow: ellipsis;
}

.pill {
  display: inline-flex;
  align-items: center;
  padding: 0.06rem 0.38rem;
  border-radius: 999px;
  font-size: 0.68rem;
  font-weight: 500;
  line-height: 1.35;
}

.pill--danger {
  color: #DC2626;
  background: #FEF2F2;
}

.pill--success {
  color: #059669;
  background: #ECFDF5;
}

.pill--neutral {
  color: #64748B;
  background: #F1F5F9;
}

.status-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex: 0 0 auto;
}

.kpi-state {
  min-height: 4.1rem;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--font-size-body, 13px);
  color: var(--text-muted, #64748b);
}
</style>

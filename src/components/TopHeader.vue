<script setup>
import { computed } from 'vue'
import { useDashboardStore } from '../stores/dashboard'

const store = useDashboardStore()

const weekLabel = computed(() => {
  const w = Number(store.currentWeek)
  if (!Number.isFinite(w)) return '—'
  return w < 0 ? `开课前第 ${Math.abs(w)} 周` : `第 ${w} 周`
})

const phaseLabel = computed(() => {
  const w = Number(store.currentWeek)
  if (!Number.isFinite(w)) return ''
  if (w < 0) return '开课预热'
  if (w <= 5) return '初期建立'
  if (w <= 20) return '期中督学'
  return '结课冲刺'
})

const totalStudentsText = computed(() => {
  const n = store.currentCourseMeta?.total_students || store.currentWeekStats?.enrolled_count || 0
  return n > 0 ? `在册 ${n.toLocaleString('zh-CN')} 人` : ''
})
</script>

<template>
  <header class="dash-header">
    <div class="dash-header__left">
      <span class="brand-mark" aria-hidden="true" />
      <div class="dash-header__title">课程督学与学情预警工作台</div>
      <span class="course-badge">
        {{ store.currentCourseMeta.display_name }}
        <template v-if="totalStudentsText"> · {{ totalStudentsText }}</template>
      </span>
    </div>

    <div class="dash-header__right">
      <button
        v-if="store.selectedStudentId"
        type="button"
        class="student-chip"
        title="点击取消锁定该学生"
        @click="store.selectStudent(null)"
      >
        已锁定学生 #{{ store.selectedStudentId }}
        <span class="student-chip__close">×</span>
      </button>

      <label class="select-wrap" aria-label="切换授课程班次">
        <span class="select-wrap__label">授课班次</span>
        <select
          class="course-select"
          :value="store.selectedCourse"
          @change="store.setCourse($event.target.value)"
        >
          <option v-for="c in store.courseOptions" :key="c.course_key" :value="c.course_key">
            {{ c.display_name }}
          </option>
        </select>
      </label>

      <span class="chip week-chip">
        <span class="week-chip__dot" />
        <span class="week-chip__text">{{ weekLabel }}</span>
        <span v-if="phaseLabel" class="week-chip__phase">{{ phaseLabel }}</span>
      </span>
    </div>
  </header>
</template>

<style scoped>
.dash-header__left {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  min-width: 0;
}

.brand-mark {
  width: 4px;
  height: 1.25rem;
  border-radius: 999px;
  background: var(--metric-avg, #2563eb);
  flex: 0 0 auto;
}

.course-badge {
  font-size: 0.76rem;
  font-weight: 500;
  color: #1D4ED8;
  background: #EFF6FF;
  border: 1px solid #BFDBFE;
  border-radius: 999px;
  padding: 0.18rem 0.65rem;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.select-wrap {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
}

.select-wrap__label {
  font-size: 0.78rem;
  color: var(--text-muted, #64748b);
}

.course-select {
  font-size: 0.82rem;
  font-weight: 500;
  color: var(--text-primary, #0f172a);
  background: #FFFFFF;
  border: 1px solid #CBD5E1;
  border-radius: 0.42rem;
  padding: 0.28rem 0.6rem;
  outline: none;
  cursor: pointer;
  transition: border-color 0.2s, box-shadow 0.2s;
}

.course-select:hover,
.course-select:focus {
  border-color: var(--metric-avg, #2563eb);
  box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.12);
}

.week-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.42rem;
  color: var(--text-primary, #0f172a);
  background: #F8FAFC;
  border-color: #E2E8F0;
}

.week-chip__dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--metric-avg, #2563eb);
}

.week-chip__text {
  font-weight: 600;
}

.week-chip__phase {
  color: #1D4ED8;
  font-size: 0.75rem;
  font-weight: 500;
  padding-left: 0.4rem;
  border-left: 1px solid #CBD5E1;
}

.student-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.78rem;
  font-weight: 500;
  color: #DC2626;
  background: #FEF2F2;
  border: 1px solid #FECACA;
  border-radius: 999px;
  padding: 0.22rem 0.68rem;
  cursor: pointer;
  transition: background 0.2s;
}

.student-chip:hover {
  background: #FEE2E2;
}

.student-chip__close {
  font-weight: 700;
  opacity: 0.8;
}

@media (max-width: 1480px) {
  .course-badge {
    display: none;
  }
}
</style>

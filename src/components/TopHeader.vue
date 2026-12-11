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
      <div class="dash-header__title">课程督学与学情预警大屏</div>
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
        <span class="select-wrap__label">班次</span>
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
        {{ weekLabel }}
        <span v-if="phaseLabel" class="week-chip__phase">{{ phaseLabel }}</span>
      </span>
    </div>
  </header>
</template>

<style scoped>
.dash-header__left {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  min-width: 0;
}

.course-badge {
  font-size: 0.78rem;
  color: var(--text-secondary, #a9b4c7);
  background: rgba(24, 144, 255, 0.1);
  border: 1px solid rgba(24, 144, 255, 0.25);
  border-radius: 999px;
  padding: 0.18rem 0.65rem;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.select-wrap {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
}

.select-wrap__label {
  font-size: 0.78rem;
  color: var(--text-muted, #8b98ad);
}

.course-select {
  font-size: 0.82rem;
  color: var(--text-primary, #e5e7eb);
  background: rgba(14, 25, 43, 0.92);
  border: 1px solid var(--border-panel, #2a3a55);
  border-radius: 0.35rem;
  padding: 0.26rem 0.55rem;
  outline: none;
  cursor: pointer;
  transition: border-color 0.2s;
}

.course-select:hover,
.course-select:focus {
  border-color: var(--metric-avg, #1890ff);
}

.week-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  color: var(--text-primary, #e5e7eb);
  background: rgba(21, 30, 50, 0.85);
}

.week-chip__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--metric-avg, #1890ff);
  box-shadow: 0 0 8px var(--metric-avg, #1890ff);
}

.week-chip__phase {
  color: var(--metric-avg, #1890ff);
  font-size: 0.76rem;
  padding-left: 0.3rem;
  border-left: 1px solid var(--border-panel, #2a3a55);
}

.student-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.78rem;
  color: #fff;
  background: rgba(255, 77, 79, 0.18);
  border: 1px solid rgba(255, 77, 79, 0.55);
  border-radius: 999px;
  padding: 0.22rem 0.65rem;
  cursor: pointer;
  transition: background 0.2s;
}

.student-chip:hover {
  background: rgba(255, 77, 79, 0.32);
}

.student-chip__close {
  font-weight: 700;
  opacity: 0.85;
}

@media (max-width: 1480px) {
  .course-badge {
    display: none;
  }
}
</style>

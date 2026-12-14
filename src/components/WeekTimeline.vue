<script setup>
import { ref, computed, watch, onBeforeUnmount } from 'vue'
import { useDashboardStore } from '../stores/dashboard'

const store = useDashboardStore()

// 成员 C 散点图快照为 3 周步长（第 3, 6, ..., 33 周），提供逐周与 3 周同步两种步进模式
const SYNC_WEEKS = [3, 6, 9, 12, 15, 18, 21, 24, 27, 30, 33]
const syncStep3 = ref(false)
const isPlaying = ref(false)
let playTimer = null

const minWeek = computed(() => Number(store.currentCourseMeta?.min_week ?? -2))
const maxWeek = computed(() => Number(store.currentCourseMeta?.max_week ?? 35))
const ddlMarkers = computed(() => store.overviewTrend?.ddl_markers || [])

const availableWeeks = computed(() => {
  if (!syncStep3.value) {
    const arr = []
    for (let w = minWeek.value; w <= maxWeek.value; w += 1) arr.push(w)
    return arr
  }
  return SYNC_WEEKS.filter((w) => w >= minWeek.value && w <= maxWeek.value)
})

const ddlDots = computed(() => {
  const span = maxWeek.value - minWeek.value
  if (span <= 0) return []
  const seen = new Map()
  for (const m of ddlMarkers.value) {
    const w = Number(m.week)
    if (w < minWeek.value || w > maxWeek.value) continue
    const prev = seen.get(w)
    seen.set(w, prev ? `${prev} / ${m.label}` : m.label)
  }
  return Array.from(seen.entries()).map(([week, title]) => ({
    week,
    title: `W${week}: ${title}`,
    left: `${((week - minWeek.value) / span) * 100}%`
  }))
})

function nearestWeek(target, list) {
  if (!list.length) return target
  let best = list[0]
  let bestDist = Math.abs(best - target)
  for (const w of list) {
    const d = Math.abs(w - target)
    if (d < bestDist) {
      best = w
      bestDist = d
    }
  }
  return best
}

function handleSliderInput(event) {
  const raw = Number(event.target.value)
  if (!syncStep3.value) {
    store.setWeek(raw)
    return
  }
  store.setWeek(nearestWeek(raw, availableWeeks.value))
}

function stepWeek(delta) {
  const list = availableWeeks.value
  if (!list.length) return
  const cur = nearestWeek(store.currentWeek, list)
  const idx = list.indexOf(cur)
  const nextIdx = (idx + delta + list.length) % list.length
  store.setWeek(list[nextIdx])
}

function toggleStepMode() {
  syncStep3.value = !syncStep3.value
  if (syncStep3.value) {
    store.setWeek(nearestWeek(store.currentWeek, availableWeeks.value))
  }
}

function stopPlay() {
  isPlaying.value = false
  if (playTimer !== null) {
    clearInterval(playTimer)
    playTimer = null
  }
}

function togglePlay() {
  if (isPlaying.value) {
    stopPlay()
    return
  }
  isPlaying.value = true
  playTimer = setInterval(() => {
    stepWeek(1)
  }, 950)
}

watch(() => store.selectedCourse, stopPlay)
onBeforeUnmount(stopPlay)
</script>

<template>
  <div class="timeline-bar">
    <div class="timeline-controls">
      <button
        type="button"
        class="tl-btn tl-btn--primary"
        :title="isPlaying ? '暂停播放' : '自动推进教学周'"
        @click="togglePlay"
      >
        {{ isPlaying ? '暂停' : '播放' }}
      </button>
      <button type="button" class="tl-btn tl-btn--icon" title="上一周" @click="stepWeek(-1)">◀</button>
      <button type="button" class="tl-btn tl-btn--icon" title="下一周" @click="stepWeek(1)">▶</button>
    </div>

    <span class="bound-label">W{{ minWeek }}</span>

    <div class="timeline-track-wrap">
      <input
        class="timeline-slider"
        type="range"
        :min="minWeek"
        :max="maxWeek"
        :step="1"
        :value="store.currentWeek"
        aria-label="教学周时间轴滑块"
        @input="handleSliderInput"
      />
      <div class="timeline-ddls">
        <button
          v-for="dot in ddlDots"
          :key="dot.week"
          type="button"
          class="ddl-dot"
          :class="{ 'is-active': dot.week === store.currentWeek }"
          :style="{ left: dot.left }"
          :title="dot.title"
          @click="store.setWeek(dot.week)"
        />
      </div>
    </div>

    <span class="bound-label">W{{ maxWeek }}</span>

    <button
      type="button"
      class="tl-btn tl-mode"
      :class="{ 'is-sync': syncStep3 }"
      title="切换逐周浏览或与散点图 3 周快照步长同步"
      @click="toggleStepMode"
    >
      {{ syncStep3 ? '3周同步' : '逐周步长' }}
    </button>
  </div>
</template>

<style scoped>
.timeline-bar {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding-top: 0.42rem;
  border-top: 1px solid #F1F5F9;
}

.timeline-controls {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  flex: 0 0 auto;
}

.tl-btn {
  height: 1.65rem;
  padding: 0 0.55rem;
  font-size: 0.74rem;
  font-weight: 500;
  color: var(--text-secondary, #475569);
  background: #FFFFFF;
  border: 1px solid #CBD5E1;
  border-radius: 0.35rem;
  cursor: pointer;
  transition: border-color 0.2s, background 0.2s, color 0.2s;
  white-space: nowrap;
}

.tl-btn--icon {
  padding: 0 0.42rem;
  font-size: 0.68rem;
}

.tl-btn:hover {
  border-color: var(--metric-avg, #2563eb);
  color: var(--metric-avg, #2563eb);
  background: #F8FAFC;
}

.tl-btn--primary {
  border-color: #BFDBFE;
  background: #EFF6FF;
  color: #1D4ED8;
}

.tl-btn--primary:hover {
  background: #DBEAFE;
  border-color: #93C5FD;
}

.tl-mode.is-sync {
  border-color: #FCD34D;
  color: #B45309;
  background: #FFFBEB;
}

.bound-label {
  flex: 0 0 auto;
  font-size: 0.7rem;
  font-variant-numeric: tabular-nums;
  color: var(--text-muted, #64748b);
}

.timeline-track-wrap {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 0.18rem;
  padding-top: 0.15rem;
}

.timeline-slider {
  -webkit-appearance: none;
  appearance: none;
  width: 100%;
  height: 4px;
  margin: 0;
  border-radius: 999px;
  background: #E2E8F0;
  outline: none;
  cursor: pointer;
}

.timeline-slider::-webkit-slider-thumb {
  -webkit-appearance: none;
  appearance: none;
  width: 13px;
  height: 13px;
  border-radius: 50%;
  background: #2563EB;
  border: 2px solid #FFFFFF;
  box-shadow: 0 1px 4px rgba(37, 99, 235, 0.45);
  cursor: pointer;
  transition: transform 0.15s;
}

.timeline-slider::-webkit-slider-thumb:hover {
  transform: scale(1.15);
}

.timeline-slider::-moz-range-thumb {
  width: 13px;
  height: 13px;
  border-radius: 50%;
  background: #2563EB;
  border: 2px solid #FFFFFF;
  box-shadow: 0 1px 4px rgba(37, 99, 235, 0.45);
  cursor: pointer;
}

.timeline-ddls {
  position: relative;
  height: 8px;
  margin: 0 6px;
}

.ddl-dot {
  position: absolute;
  top: 50%;
  width: 6px;
  height: 6px;
  padding: 0;
  border: 1px solid #FFFFFF;
  border-radius: 50%;
  background: #F59E0B;
  transform: translate(-50%, -50%);
  cursor: pointer;
  transition: transform 0.15s, background 0.15s;
}

.ddl-dot.is-active,
.ddl-dot:hover {
  background: #EF4444;
  transform: translate(-50%, -50%) scale(1.35);
}
</style>

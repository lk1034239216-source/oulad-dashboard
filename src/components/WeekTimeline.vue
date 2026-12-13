<script setup>
import { ref, computed, watch, onBeforeUnmount } from 'vue'
import { useDashboardStore } from '../stores/dashboard'

const store = useDashboardStore()

// 成员 C 散点图快照为 3 周步长（第 3, 6, ..., 33 周），默认提供逐周与 3 周同步两种步进模式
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
      <button type="button" class="tl-btn" title="上一周" @click="stepWeek(-1)">◀</button>
      <button type="button" class="tl-btn" title="下一周" @click="stepWeek(1)">▶</button>
    </div>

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
      <div class="timeline-scale">
        <span>W{{ minWeek }}</span>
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
        <span>W{{ maxWeek }}</span>
      </div>
    </div>

    <button
      type="button"
      class="tl-btn tl-mode"
      :class="{ 'is-sync': syncStep3 }"
      title="切换逐周浏览或与散点图 3 周快照步长同步"
      @click="toggleStepMode"
    >
      {{ syncStep3 ? '步长 3 周 (散点同步)' : '逐周步长' }}
    </button>
  </div>
</template>

<style scoped>
.timeline-bar {
  display: flex;
  align-items: center;
  gap: 0.65rem;
}

.timeline-controls {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  flex: 0 0 auto;
}

.tl-btn {
  height: 1.75rem;
  padding: 0 0.55rem;
  font-size: 0.75rem;
  color: var(--text-primary, #e5e7eb);
  background: rgba(11, 17, 32, 0.75);
  border: 1px solid var(--border-panel, #2a3a55);
  border-radius: 0.32rem;
  cursor: pointer;
  transition: border-color 0.2s, background 0.2s;
  white-space: nowrap;
}

.tl-btn:hover {
  border-color: var(--metric-avg, #1890ff);
  background: var(--bg-panel-hover, #1c2740);
}

.tl-btn--primary {
  border-color: rgba(24, 144, 255, 0.65);
  background: rgba(24, 144, 255, 0.18);
  color: #fff;
}

.tl-mode.is-sync {
  border-color: var(--risk-medium, #faad14);
  color: var(--risk-medium, #faad14);
  background: rgba(250, 173, 20, 0.12);
}

.timeline-track-wrap {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
}

.timeline-slider {
  width: 100%;
  margin: 0;
  accent-color: var(--metric-avg, #1890ff);
  cursor: pointer;
  height: 1rem;
}

.timeline-scale {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 0.68rem;
  color: var(--text-muted, #8b98ad);
  line-height: 1;
}

.timeline-ddls {
  position: absolute;
  left: 0.4rem;
  right: 0.4rem;
  top: 50%;
  height: 0.5rem;
  transform: translateY(-50%);
  pointer-events: none;
}

.ddl-dot {
  position: absolute;
  top: 50%;
  width: 6px;
  height: 6px;
  padding: 0;
  border: none;
  border-radius: 50%;
  background: var(--risk-medium, #faad14);
  transform: translate(-50%, -50%);
  opacity: 0.85;
  pointer-events: auto;
  cursor: pointer;
}

.ddl-dot.is-active,
.ddl-dot:hover {
  background: var(--risk-high, #ff4d4f);
  transform: translate(-50%, -50%) scale(1.35);
}
</style>

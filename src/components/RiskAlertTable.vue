<template>
  <div class="rat">
    <!-- 表头：本周真实风险分布（stats 来自 JSON，榜单被截断到 Top 100 也不影响人数口径） -->
    <div class="rat__bar">
      <div class="rat__summary" v-if="state === 'ready'">
        <span class="rat__week">第 {{ activeWeek }} 周</span>
        <span class="rat__dot"></span>
        <span>在读 {{ stats.enrolled ?? '—' }}</span>
        <span class="rat__dot"></span>
        <span class="rat__high">高危 {{ stats.high ?? 0 }}</span>
        <span class="rat__medium">中危 {{ stats.medium ?? 0 }}</span>
        <span class="rat__muted" v-if="truncated">展示前 {{ alertList.length }}</span>
      </div>
      <div class="rat__summary" v-else>本周高危学生督学榜单</div>

      <div class="rat__tools">
        <button
          type="button"
          class="rat__chip"
          :class="{ 'is-active': filter === 'all' }"
          @click="filter = 'all'"
        >
          全部 {{ alertList.length }}
        </button>
        <button
          type="button"
          class="rat__chip rat__chip--high"
          :class="{ 'is-active': filter === 'high' }"
          @click="filter = 'high'"
        >
          仅高危 {{ highInList }}
        </button>
        <input
          v-model.trim="keyword"
          class="rat__search"
          type="search"
          inputmode="numeric"
          placeholder="搜索学号"
          aria-label="按学号搜索"
        />
      </div>
    </div>

    <div v-if="state === 'loading'" class="rat__empty">正在加载风险数据…</div>
    <div v-else-if="state === 'error'" class="rat__empty">{{ errorText }}</div>
    <div v-else-if="state === 'empty'" class="rat__empty">
      暂无该周测评数据
      <small>第 0–2 周尚未出分，拖动时间轴至第 3 周后再看</small>
    </div>
    <template v-else>
      <div class="rat__head">
        <span class="col-rank">#</span>
        <span class="col-id">学生</span>
        <span class="col-level">等级</span>
        <span class="col-idle">未登录</span>
        <span class="col-score">风险分</span>
      </div>
      <div ref="listEl" class="rat__list">
        <button
          v-for="(row, i) in filteredList"
          :key="row.id_student"
          type="button"
          class="row"
          :class="{ 'is-selected': isSelected(row.id_student) }"
          :data-id="row.id_student"
          @click="pick(row)"
        >
          <div class="row__top">
            <span class="col-rank">{{ String(i + 1).padStart(2, '0') }}</span>
            <span class="col-id">{{ row.id_student }}</span>
            <span class="col-level" :style="{ color: colorOf(row.risk_level) }">
              {{ RISK_LABEL[row.risk_level] || row.risk_level }}
            </span>
            <span class="col-idle">{{ row.inactive_days }} 天</span>
            <span class="col-score" :style="{ color: colorOf(row.risk_level) }">
              {{ Number(row.risk_score).toFixed(3) }}
            </span>
          </div>
          <div v-if="row.tags && row.tags.length" class="row__tags">
            <span v-for="tag in row.tags" :key="tag" class="row__tag">{{ tag }}</span>
          </div>
          <span class="row__track">
            <i
              :style="{
                width: `${Math.min(Math.max(Number(row.risk_score), 0), 1) * 100}%`,
                background: colorOf(row.risk_level)
              }"
            ></i>
          </span>
        </button>

        <p v-if="!filteredList.length" class="rat__none">
          {{ keyword ? `未找到学号包含「${keyword}」的学生` : '当前筛选条件下没有学生' }}
        </p>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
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
  // 便于脱离大屏单独测试：父组件可直接传入解析好的 JSON
  data: { type: Object, default: null }
})

const emit = defineEmits(['update:selectedStudentId'])

const RISK_COLOR = { high: '#FF4D4F', medium: '#FAAD14', low: '#52C41A' }

const payload = ref(props.data)
const state = ref('loading')
const errorText = ref('')
const activeWeek = ref(null)
const filter = ref('all')
const keyword = ref('')
const listEl = ref(null)

const snapshots = computed(() => payload.value?.snapshots || {})
const weekKeys = computed(() => weekKeysOf(payload.value))
const snapshot = computed(() =>
  activeWeek.value === null ? null : snapshots.value[String(activeWeek.value)]
)
const alertList = computed(() => snapshot.value?.alert_list || [])
const stats = computed(() => snapshot.value?.stats || {})
// 榜单被截断到 Top N，因此"仅高危"按钮显示的是榜单内的高危条数，
// 全班真实高危人数由表头的 stats.high 给出
const highInList = computed(() => alertList.value.filter((r) => r.risk_level === 'high').length)
// 在读人数 > 榜单条数才提示"展示前 N"，避免小班或未截断时出现误导
const truncated = computed(() => Number(stats.value.enrolled || 0) > alertList.value.length)

const filteredList = computed(() => {
  const rows = alertList.value.filter((r) =>
    filter.value === 'high' ? r.risk_level === 'high' : true
  )
  const kw = keyword.value
  if (!kw) return rows
  return rows.filter((r) => String(r.id_student).includes(kw))
})

function colorOf(level) {
  return RISK_COLOR[level] || '#8B98AD'
}

function isSelected(id) {
  return props.selectedStudentId !== null && String(props.selectedStudentId) === String(id)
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

/** 解析当前应展示的快照周；第 0–2 周没有快照，走空状态 */
function applyWeek() {
  if (!payload.value) return
  const week = resolveSnapshotWeek(weekKeys.value, props.currentWeek)
  if (week === null || !snapshots.value[String(week)]?.alert_list?.length) {
    activeWeek.value = null
    state.value = 'empty'
    return
  }
  activeWeek.value = week
  state.value = 'ready'
}

/**
 * 切换教学周/班次后：DoD 要求"默认选中新一周的第 1 名高危学生"。
 * 这里不做"能否保留原选中学生"的判断，一律以新快照榜首为准，
 * 保证拖动时间轴后右栏与雷达图永远落在同一个学生上，不会出现空选中。
 */
function selectFirstOfWeek() {
  if (state.value !== 'ready' || !alertList.value.length) return
  const first = String(alertList.value[0].id_student)
  const current = props.selectedStudentId === null ? null : String(props.selectedStudentId)
  if (first !== current) emit('update:selectedStudentId', first)
  nextTick(() => {
    listEl.value?.scrollTo({ top: 0 })
    scrollToSelected()
  })
}

function pick(row) {
  const id = String(row.id_student)
  // store.selectStudent 对相同 id 是「再点一次取消」，这里主动拦截，避免点中输入框抖动
  if (id !== String(props.selectedStudentId ?? '')) {
    emit('update:selectedStudentId', id)
  }
}

function scrollToSelected() {
  const el = listEl.value?.querySelector('.row.is-selected')
  el?.scrollIntoView({ block: 'nearest' })
}

function handleSelectChange() {
  nextTick(scrollToSelected)
}

onMounted(async () => {
  await loadData()
  applyWeek()
  selectFirstOfWeek()
})

watch(
  () => props.currentWeek,
  () => {
    applyWeek()
    selectFirstOfWeek()
  }
)

watch(
  () => props.courseKey,
  async () => {
    await loadData()
    applyWeek()
    selectFirstOfWeek()
  }
)

watch(() => props.selectedStudentId, handleSelectChange)

watch(
  () => props.data,
  (val) => {
    if (!val) return
    payload.value = val
    applyWeek()
    selectFirstOfWeek()
  }
)

// 筛选/搜索后若选中项被过滤掉，仍保持 store 里的选中学生不变（雷达图继续可用），
// 只把列表滚回顶部，避免用户误以为"选中丢了"
watch([filter, keyword], () => {
  nextTick(() => listEl.value?.scrollTo({ top: 0 }))
})
</script>

<style scoped>
.rat {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}

.rat__bar {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  gap: 8px;
  padding-bottom: 6px;
}

.rat__summary {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  font-size: 12px;
  color: var(--text-secondary, #a9b4c7);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rat__week {
  color: var(--text-primary, #e5e7eb);
  font-weight: 600;
}

.rat__dot {
  width: 3px;
  height: 3px;
  border-radius: 50%;
  background: var(--text-muted, #8b98ad);
  opacity: 0.6;
}

.rat__high {
  color: var(--risk-high, #ff4d4f);
  font-weight: 600;
}

.rat__medium {
  color: var(--risk-medium, #faad14);
}

.rat__muted {
  color: var(--text-muted, #8b98ad);
}

.rat__tools {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 6px;
  flex: 0 0 auto;
}

.rat__chip {
  padding: 2px 8px;
  border-radius: 999px;
  border: 1px solid var(--border-panel, #2a3a55);
  background: transparent;
  color: var(--text-secondary, #a9b4c7);
  font-size: 11px;
  line-height: 18px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.rat__chip:hover {
  border-color: rgba(56, 189, 248, 0.5);
  color: #e5e7eb;
}

.rat__chip.is-active {
  background: rgba(56, 189, 248, 0.16);
  border-color: rgba(56, 189, 248, 0.6);
  color: #e5e7eb;
}

.rat__chip--high.is-active {
  background: rgba(255, 77, 79, 0.18);
  border-color: rgba(255, 77, 79, 0.65);
  color: #ffd7d7;
}

.rat__search {
  width: 86px;
  padding: 2px 8px;
  border-radius: 999px;
  border: 1px solid var(--border-panel, #2a3a55);
  background: rgba(255, 255, 255, 0.04);
  color: var(--text-primary, #e5e7eb);
  font-size: 11px;
  line-height: 18px;
  outline: none;
}

.rat__search::placeholder {
  color: var(--text-muted, #8b98ad);
}

.rat__search:focus {
  border-color: rgba(56, 189, 248, 0.6);
}

.rat__head {
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 2px 6px 4px;
  font-size: 11px;
  color: var(--text-muted, #8b98ad);
  border-bottom: 1px solid var(--grid-line, #1e2a44);
}

.rat__list {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  overflow-x: hidden;
  padding: 2px 2px 6px;
  scrollbar-width: thin;
  scrollbar-color: rgba(56, 189, 248, 0.35) transparent;
}

.rat__list::-webkit-scrollbar {
  width: 5px;
}

.rat__list::-webkit-scrollbar-thumb {
  background: rgba(56, 189, 248, 0.35);
  border-radius: 3px;
}

.col-rank {
  flex: 0 0 22px;
  text-align: center;
  font-family: var(--font-family-num, 'DIN Alternate', sans-serif);
  color: var(--text-muted, #8b98ad);
}

.col-id {
  flex: 0 0 62px;
  font-family: var(--font-family-num, 'DIN Alternate', sans-serif);
  font-size: 12px;
  color: var(--text-primary, #e5e7eb);
  letter-spacing: 0.02em;
}

.col-level {
  flex: 0 0 30px;
  font-size: 11px;
  text-align: center;
}

.col-idle {
  flex: 1 1 auto;
  font-size: 11px;
  color: var(--text-muted, #8b98ad);
  text-align: right;
}

.col-score {
  flex: 0 0 44px;
  text-align: right;
  font-family: var(--font-family-num, 'DIN Alternate', sans-serif);
  font-size: 12px;
  font-weight: 600;
}

.row {
  position: relative;
  display: block;
  width: 100%;
  margin-top: 2px;
  padding: 5px 6px 7px;
  border: 1px solid transparent;
  border-radius: 5px;
  background: transparent;
  text-align: left;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease;
}

.row:hover {
  background: rgba(255, 255, 255, 0.04);
  border-color: rgba(255, 255, 255, 0.06);
}

.row.is-selected {
  background: linear-gradient(90deg, rgba(56, 189, 248, 0.18), rgba(56, 189, 248, 0.02));
  border-color: rgba(56, 189, 248, 0.55);
}

.row__top {
  display: flex;
  align-items: center;
  gap: 6px;
}

.row__tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 4px;
  padding-left: 28px;
}

.row__tag {
  padding: 0 6px;
  border-radius: 3px;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 255, 255, 0.07);
  color: var(--text-secondary, #a9b4c7);
  font-size: 10px;
  line-height: 16px;
  white-space: nowrap;
}

.row.is-selected .row__tag {
  background: rgba(56, 189, 248, 0.12);
  border-color: rgba(56, 189, 248, 0.28);
}

.row__track {
  position: absolute;
  left: 6px;
  right: 6px;
  bottom: 2px;
  height: 2px;
  border-radius: 1px;
  background: rgba(255, 255, 255, 0.07);
  overflow: hidden;
}

.row__track i {
  display: block;
  height: 100%;
  border-radius: 1px;
  opacity: 0.85;
  transition: width 0.35s ease;
}

.rat__empty {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  font-size: 13px;
  color: var(--text-muted, #8b98ad);
}

.rat__empty small {
  font-size: 11px;
  opacity: 0.75;
}

.rat__none {
  margin: 18px 0;
  text-align: center;
  font-size: 12px;
  color: var(--text-muted, #8b98ad);
}
</style>

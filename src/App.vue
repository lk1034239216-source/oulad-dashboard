<script setup>
import { onMounted } from 'vue'
import { useDashboardStore } from './stores/dashboard'
import PanelCard from './components/PanelCard.vue'

const store = useDashboardStore()

// 顶部班次下拉：等成员 A 产出 public/data/courses.json 后自动填充
onMounted(async () => {
  try {
    const list = await store.fetchJson('courses.json')
    if (Array.isArray(list)) store.courses = list
  } catch {
    // courses.json 还没生成时静默降级为默认班次
  }
})
</script>

<template>
  <div class="dashboard">
    <header class="dash-header">
      <div class="dash-header__title">课程督学与学情预警大屏</div>
      <div class="dash-header__right">
        <select
          class="course-select"
          :value="store.selectedCourse"
          @change="store.setCourse($event.target.value)"
        >
          <option v-for="c in store.courseOptions" :key="c.code" :value="c.code">
            {{ c.label || c.code }}
          </option>
        </select>
        <span class="chip">教学周：{{ store.currentWeek < 0 ? '—' : `第 ${store.currentWeek} 周` }}</span>
      </div>
    </header>

    <main class="dash-grid">
      <!-- 左栏 30%：成员 B 教学瓶颈诊断 -->
      <div class="dash-col">
        <PanelCard title="考核节点流失路径" note="桑基图 · 成员 B" class="flex-3">
          <div class="placeholder">
            <strong>AssessmentSankey.vue</strong>
            <span>开课 → TMA1 → TMA2 → 期末，状态流转</span>
          </div>
        </PanelCard>
        <PanelCard title="优生 vs 困难生资源使用对比" note="成员 B" class="flex-2">
          <div class="placeholder">
            <strong>ResourceCompareChart.vue</strong>
            <span>六大类 VLE 资源生均点击对比</span>
          </div>
        </PanelCard>
      </div>

      <!-- 中栏 40%：成员 A + 成员 C -->
      <div class="dash-col--center">
        <PanelCard title="本周核心指标" note="KPI 卡片组 · 成员 A">
          <div class="placeholder" style="min-height: 4.5rem">
            <strong>KpiCards.vue</strong>
            <span>在读人数 · 本周活跃率 · 累计均分 · 高危人数</span>
          </div>
        </PanelCard>

        <PanelCard title="周度交互与退课趋势" note="双轴图 + DDL 标线 · 成员 A">
          <div class="placeholder">
            <strong>WeeklyTrendChart.vue</strong>
            <span>点击量 / 活跃人数 与 退课人数双轴</span>
          </div>
        </PanelCard>

        <PanelCard title="教学周时间轴" note="Timeline 滑块 · 成员 A">
          <div class="placeholder" style="min-height: 3rem">
            <strong>WeekTimeline.vue</strong>
            <span>拖动切换当前教学周</span>
          </div>
        </PanelCard>

        <PanelCard title="班级学情四象限" note="散点图 · 成员 C">
          <div class="placeholder">
            <strong>BehaviorScatter.vue</strong>
            <span>学习投入 vs 测评成绩</span>
          </div>
        </PanelCard>
      </div>

      <!-- 右栏 30%：成员 D 靶向督学 -->
      <div class="dash-col">
        <PanelCard title="本周高危学生督学榜单" note="成员 D" class="flex-3">
          <div class="placeholder">
            <strong>RiskAlertTable.vue</strong>
            <span>异常原因标签 · 点击行下钻</span>
          </div>
        </PanelCard>
        <PanelCard title="学生 vs 班级均值 五维雷达" note="成员 D" class="flex-2">
          <div class="placeholder">
            <strong>StudentRadar.vue</strong>
            <span>选中学生与班级均值双层对比</span>
          </div>
        </PanelCard>
      </div>
    </main>
  </div>
</template>

<style scoped>
.course-select {
  font-size: 0.85rem;
  color: var(--text-main);
  background: rgba(14, 25, 43, 0.9);
  border: 1px solid var(--border-panel);
  border-radius: 0.35rem;
  padding: 0.25rem 0.5rem;
  outline: none;
}
</style>
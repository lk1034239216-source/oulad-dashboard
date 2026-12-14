<script setup>
import { onMounted, watch } from 'vue'
import { useDashboardStore } from './stores/dashboard'
import PanelCard from './components/PanelCard.vue'
import TopHeader from './components/TopHeader.vue'
import KpiCards from './components/KpiCards.vue'
import WeeklyTrendChart from './components/WeeklyTrendChart.vue'
import WeekTimeline from './components/WeekTimeline.vue'
import BehaviorScatter from './components/BehaviorScatter.vue'
import AssessmentSankey from './components/AssessmentSankey.vue'
import ResourceCompareChart from './components/ResourceCompareChart.vue'
import RiskAlertTable from './components/RiskAlertTable.vue'
import StudentRadar from './components/StudentRadar.vue'

const store = useDashboardStore()

onMounted(() => {
  store.loadCourses()
})

watch(
  () => store.selectedCourse,
  () => {
    store.loadOverviewTrend()
  },
  { immediate: true }
)
</script>

<template>
  <div class="dashboard">
    <TopHeader />

    <main class="dash-grid">
      <!-- 左栏 30%：教学瓶颈诊断 -->
      <div class="dash-col">
        <PanelCard title="考核节点流失路径" note="三阶段考核状态流转" class="flex-3">
          <AssessmentSankey :course-key="store.selectedCourse" />
        </PanelCard>
        <PanelCard title="优生 vs 困难生资源使用对比" note="六类 VLE 资源生均点击" class="flex-2">
          <ResourceCompareChart :course-key="store.selectedCourse" />
        </PanelCard>
      </div>

      <!-- 中栏 40%：本周态势与学情分层 -->
      <div class="dash-col--center">
        <KpiCards />

        <PanelCard title="周度交互与退课趋势" note="点击量与退课潮时序对比" :loading="store.overviewLoading">
          <div class="trend-panel">
            <div class="trend-panel__chart">
              <WeeklyTrendChart />
            </div>
            <WeekTimeline />
          </div>
        </PanelCard>

        <PanelCard title="班级学情四象限分层" note="学习投入 × 测评成绩">
          <BehaviorScatter
            :course-key="store.selectedCourse"
            :current-week="store.currentWeek"
            :selected-student-id="store.selectedStudentId"
            :selected-quadrant="store.selectedQuadrant"
            @update:selected-student-id="store.selectStudent"
            @update:selected-quadrant="store.setQuadrant"
          />
        </PanelCard>
      </div>

      <!-- 右栏 30%：靶向督学与个体下钻 -->
      <div class="dash-col">
        <PanelCard title="本周高危学生督学榜单" note="按综合风险分降序 · 点击下钻" class="flex-3">
          <RiskAlertTable
            :course-key="store.selectedCourse"
            :current-week="store.currentWeek"
            :selected-student-id="store.selectedStudentId"
            @update:selected-student-id="store.selectStudent"
          />
        </PanelCard>
        <PanelCard title="学生 vs 班级均值 五维雷达" note="个体五维短板 vs 班级均值" class="flex-2">
          <StudentRadar
            :course-key="store.selectedCourse"
            :current-week="store.currentWeek"
            :selected-student-id="store.selectedStudentId"
          />
        </PanelCard>
      </div>
    </main>
  </div>
</template>

<style scoped>
.trend-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  gap: 0.35rem;
}

.trend-panel__chart {
  flex: 1 1 auto;
  min-height: 0;
}
</style>

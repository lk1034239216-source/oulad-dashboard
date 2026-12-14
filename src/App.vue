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
      <!-- 左栏 30%：成员 B 教学瓶颈诊断 -->
      <div class="dash-col">
        <PanelCard title="考核节点流失路径" note="桑基图 · 成员 B" class="flex-3">
          <AssessmentSankey :course-key="store.selectedCourse" />
        </PanelCard>
        <PanelCard title="优生 vs 困难生资源使用对比" note="成员 B" class="flex-2">
          <ResourceCompareChart :course-key="store.selectedCourse" />
        </PanelCard>
      </div>

      <!-- 中栏 40%：成员 A + 成员 C -->
      <div class="dash-col--center">
        <PanelCard title="本周核心指标" note="KPI 卡片组 · 成员 A" :loading="store.overviewLoading">
          <KpiCards />
        </PanelCard>

        <PanelCard title="周度交互与退课趋势" note="双轴图 + DDL 标线 · 成员 A" :loading="store.overviewLoading">
          <WeeklyTrendChart />
        </PanelCard>

        <PanelCard title="教学周时间轴" note="Timeline 滑块 · 成员 A">
          <WeekTimeline />
        </PanelCard>

        <PanelCard title="班级学情四象限分层" note="学习投入 × 测评成绩 · 成员 C">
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

      <!-- 右栏 30%：成员 D 靶向督学 -->
      <div class="dash-col">
        <PanelCard title="本周高危学生督学榜单" note="成员 D" class="flex-3">
          <RiskAlertTable
            :course-key="store.selectedCourse"
            :current-week="store.currentWeek"
            :selected-student-id="store.selectedStudentId"
            @update:selected-student-id="store.selectStudent"
          />
        </PanelCard>
        <PanelCard title="学生 vs 班级均值 五维雷达" note="成员 D" class="flex-2">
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
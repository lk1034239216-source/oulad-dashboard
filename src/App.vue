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
        <PanelCard
          title="考核节点流失路径"
          note="三阶段考核状态流转"
          help="展示从开课注册到核心考核节点的学生流向（正常推进 / 迟交缺考 / 已退课）。鼠标悬停连线可查看流转人数及占上一节点的转化率，帮助定位集中流失节点。"
          class="flex-3"
        >
          <AssessmentSankey :course-key="store.selectedCourse" />
        </PanelCard>
        <PanelCard
          title="优生 vs 困难生资源使用对比"
          note="六类 VLE 资源生均点击"
          help="对比及格/优秀组（Pass/Distinction）与不及格/退课组（Fail/Withdrawn）在六类教学资源上的生均点击次数，右侧倍数越高说明该资源与学业表现差异越显著。"
          class="flex-2"
        >
          <ResourceCompareChart :course-key="store.selectedCourse" />
        </PanelCard>
      </div>

      <!-- 中栏 40%：本周态势与学情分层 -->
      <div class="dash-col--center">
        <KpiCards />

        <PanelCard
          title="周度交互与退课趋势"
          note="点击量与退课潮时序对比"
          help="蓝色面积图反映每周全班总点击量，红色柱状图统计当周新增退课人数，黄色虚线标出作业截止周（DDL）。点击图表任意周次或拖动底部时间轴滑块可切换全屏教学周。"
          :loading="store.overviewLoading"
        >
          <div class="trend-panel">
            <div class="trend-panel__chart">
              <WeeklyTrendChart />
            </div>
            <WeekTimeline />
          </div>
        </PanelCard>

        <PanelCard
          title="班级学情四象限分层"
          note="学习投入 × 测评成绩"
          help="以累计点击量（横轴）与测评均分（纵轴）将学生分为 Q1 标杆、Q2 高潜、Q3 高危、Q4 低效四类；气泡大小表示逾期率，颜色表示风险等级。点击 Q1–Q4 胶囊可聚焦筛选，点击散点可联动右侧雷达图。"
        >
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
        <PanelCard
          title="本周高危学生督学榜单"
          note="按综合风险分降序 · 点击下钻"
          help="按综合风险分（均分 40% + 连续未登录 35% + 逾期率 25%）降序展示前 100 名预警学生。支持按「仅高危」筛选或学号搜索，点击任意行即可在雷达图与散点图中同步高亮定位。"
          class="flex-3"
        >
          <RiskAlertTable
            :course-key="store.selectedCourse"
            :current-week="store.currentWeek"
            :selected-student-id="store.selectedStudentId"
            @update:selected-student-id="store.selectStudent"
          />
        </PanelCard>
        <PanelCard
          title="学生 vs 班级均值 五维雷达"
          note="个体五维短板 vs 班级均值"
          help="对比当前选中学生在学习出勤、测评得分、课件互动、提交时效与论坛参与五个维度的归一化得分（0–100）与班级均值，底部自动提炼该生最显著的短板与优势。"
          class="flex-2"
        >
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

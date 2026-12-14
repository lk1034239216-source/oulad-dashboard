---
title: "基于点击流日志的在线学习者流失风险预警与学情画像系统 (oulad-dashboard)"
abstract: "第 9 小组数据可视化期末项目总览文档，涵盖任课教师单课程督学定位、3-4-3 大屏架构、Python-JSON 数据流水线、快速启动方式、团队分工进度、全组统一视觉与 Tooltip 规范及跨模块联调契约。"
date: 2026-12-14
keywords: ["OULAD", "学习分析", "流失预警", "Vue 3", "ECharts 5", "数据可视化"]
status: "active"
---

# oulad-dashboard

**《基于点击流日志的在线学习者流失风险预警与学情画像系统》· 第 9 小组**

---

## 一、项目简介与核心定位

本项目基于英国开放大学公开学习分析数据集 **OULAD（Open University Learning Analytics Dataset）**，面向**教授单门课程的一线任课教师**打造微观测学与学情预警可视化大屏。系统默认演示班次为 **`FFF_2014J`**（STEM 核心课），并支持通过顶部下拉框切换至备选班次 **`BBB_2014J`** 与 **`CCC_2014J`**。

全屏围绕任课教师每周督学最关心的 4 个闭环问题展开：
1. **全局稳不稳（成员 A）**：截至本周班里在读多少人？周活跃率是否下滑？作业截止周（DDL）前后是否出现集中退课潮？
2. **教学卡在哪（成员 B）**：学生在具体哪一次考核/作业节点集中流失？及格/优秀组与不及格/退课组在六大类 VLE 资源使用上差距何在？
3. **班级怎么分层（成员 C）**：全班学生在“学习投入 vs 测评成绩”四象限中如何分布？谁属于“高投入低分（需答疑）”，谁属于“低投入低分（高危摆烂）”？
4. **这周找谁谈话（成员 D）**：本周急需干预的高危学生榜单是谁？触犯了哪些可解释预警规则？相对班级均值的五维短板在哪里？

---

## 二、系统架构与技术栈

### 2.1 技术栈

- **数据清洗与建模层**：Python 3（`pandas`、`numpy`）— 流式处理千万级点击流日志并聚合为轻量级静态 JSON 契约文件。
- **前端可视化层**：Vue 3.5 + Vite 6 + Pinia 2 + ECharts 5 — 采用前后端静态 JSON 解耦，无后端服务依赖，开箱即跑。

### 2.2 3-4-3 大屏布局与两级数据流水线

```text
[OULAD 原始 CSV (data_raw/)]
       │
       ▼ (成员 A：scripts/00_clean_base.py)
[阶段 1：data_interim/clean_base/ 统一清洗底座] ──────────┐
       │                                                   │
       ▼ (成员 D：04_gen_risk_profile.py)                  ▼ (成员 B：02_gen_assessment_resource.py)
[阶段 2：data_interim/risk_weekly.csv 唯一风险表]    [assessment_resource.json]
       │                                                   │
       ├──────────────────────┬──────────────────────┐     │
       ▼ (成员 D)             ▼ (成员 C)             ▼ (成员 A)
[risk_profile.json]   [behavior_scatter.json]  [overview_trend.json] + [courses.json]
```

大屏采用 **30%（左栏）- 40%（中栏）- 30%（右栏）** 三栏全屏响应式布局（适配 `1920×1080` 与 `1440×900`）：
- **顶栏 Header**：`TopHeader.vue`（课程班次切换、当前教学周与学业阶段指示、已锁定学生清理徽标）
- **左栏 30%（教学瓶颈诊断 · 成员 B）**：`AssessmentSankey.vue` + `ResourceCompareChart.vue`
- **中栏 40%（态势与分层 · 成员 A & 成员 C）**：`KpiCards.vue` → `WeeklyTrendChart.vue`（底部嵌入 `WeekTimeline.vue`）→ `BehaviorScatter.vue`
- **右栏 30%（靶向督学 · 成员 D）**：`RiskAlertTable.vue` + `StudentRadar.vue`
- **全屏交互引导**：`HelpTip.vue`（各卡片标题与 KPI 指标旁均配备 `?` 悬浮使用说明）

### 2.3 三大跨组件联动流向（Pinia `useDashboardStore`）

1. **切换班次（`selectedCourse`）**：顶部下拉框切换后，各模块自动拉取对应 `public/data/{course_key}/` 下的 JSON 并重置到该班次 `default_week`（16 周）。
2. **拖动时间轴（`currentWeek`）**：`WeekTimeline.vue` 拖动/播放或点击 `WeeklyTrendChart.vue` 周次时，同步更新顶部 KPI、趋势图高亮线、四象限散点图快照以及右栏高危榜单与雷达图。
3. **点击学生下钻（`selectedStudentId`）**：在散点图或右栏高危榜单点击任意学生，高亮定位散点图对应气泡并同步更新个体五维雷达图与顶栏锁定标签。

---

## 三、项目目录结构

```text
期末项目/
├── index.html                          # 前端入口页
├── package.json                        # Vue 3 / Vite 6 / Pinia 2 / ECharts 5 依赖配置
├── vite.config.js                      # Vite 构建与开发服务器配置
├── data_interface_spec.md              # 前后端 JSON 数据接口与联调规范 (v1.0)
├── team_task_allocation.md             # 四人纵向包干分工任务书 (v2.0)
├── git_collaboration_guide.md          # 团队 Git 分支隔离与 PR 协作指南
├── scripts/
│   ├── README.md                       # 清洗脚本运行说明与 clean_base 字段契约
│   ├── 00_clean_base.py                # [成员 A] 公共清洗底座脚本（流式过滤 studentVle）
│   ├── 01_gen_overview_trend.py        # [成员 A] 生成 courses.json 与 overview_trend.json
│   ├── 02_gen_assessment_resource.py   # [成员 B] 生成考核节点三态流失与资源对比 JSON
│   ├── 03_gen_behavior_scatter.py      # [成员 C] 生成三班次四象限散点图快照 JSON
│   ├── 04_gen_risk_profile.py          # [成员 D] 生成风险评分中间表与画像 JSON
│   └── make_preview.py                 # [成员 C] 独立散点图本地预览页生成脚本
├── public/data/
│   ├── courses.json                    # [成员 A] 全局课程班次元数据与周范围
│   ├── FFF_2014J/
│   │   ├── overview_trend.json         # [成员 A] 38 周 KPI 与点击/退课趋势
│   │   ├── assessment_resource.json    # [成员 B] 考核节点流失路径与资源对比
│   │   ├── behavior_scatter.json       # [成员 C] 11 个关键周四象限快照 (1.76 MB)
│   │   └── risk_profile.json           # [成员 D] 第 3–33 周高危榜单与五维雷达
│   ├── BBB_2014J/
│   │   ├── overview_trend.json         # [成员 A] 备选班次时序数据
│   │   ├── assessment_resource.json    # [成员 B] 备选班次考核与资源对比
│   │   ├── behavior_scatter.json       # [成员 C] 四象限快照 (1.77 MB)
│   │   └── risk_profile.json           # [成员 D] 备选班次风险画像
│   └── CCC_2014J/
│       ├── overview_trend.json         # [成员 A] 备选班次时序数据
│       ├── assessment_resource.json    # [成员 B] 备选班次考核与资源对比
│       ├── behavior_scatter.json       # [成员 C] 四象限快照 (1.79 MB)
│       └── risk_profile.json           # [成员 D] 备选班次风险画像
├── src/
│   ├── main.js                         # 引入 variables.css/global.css 并全局注册 ECharts 主题
│   ├── App.vue                         # 3-4-3 大屏主布局、全模块挂载与使用说明注入
│   ├── stores/dashboard.js             # Pinia 全局状态与 JSON 缓存拉取器
│   ├── composables/useRiskProfile.js   # [成员 D] risk_profile.json 共享加载与缓存器
│   ├── assets/echarts-theme.json       # 全组统一 ECharts 浅色学术主题
│   ├── styles/
│   │   ├── variables.css               # 语义色标与字体 CSS 变量（浅色学术工作台）
│   │   └── global.css                  # 大屏 3-4-3 栅格与浅色画布基础样式
│   └── components/
│       ├── PanelCard.vue               # [成员 B] 统一卡片外框、悬浮说明入口与加载遮罩
│       ├── HelpTip.vue                 # [成员 A] Teleport 防裁切悬浮使用说明气泡
│       ├── TopHeader.vue               # [成员 A] 班次切换、当前周与学生锁定徽标
│       ├── KpiCards.vue                # [成员 A] 四项核心督学指标带
│       ├── WeeklyTrendChart.vue        # [成员 A] 周度点击量面积图与退课双轴图 + DDL 标线
│       ├── WeekTimeline.vue            # [成员 A] 教学周时间轴（含播放与 3 周步长同步模式）
│       ├── AssessmentSankey.vue        # [成员 B] 考核节点流失路径桑基图（悬停路径高亮）
│       ├── ResourceCompareChart.vue    # [成员 B] 优生 vs 困难生六类资源双向对比图
│       ├── BehaviorScatter.vue         # [成员 C] 班级学情四象限多维散点图
│       ├── RiskAlertTable.vue          # [成员 D] 本周高危学生督学预警榜单
│       └── StudentRadar.vue            # [成员 D] 个体 vs 班级均值五维能力雷达图
├── data_raw/                           # [已忽略] OULAD 原始 CSV（严禁入库，线下共享）
└── data_interim/                       # [已忽略] clean_base/ 与 risk_weekly.csv 中间表
```

---

## 四、快速启动指南

### 4.1 启动前端大屏（无需原始 CSV）

仓库内已包含预生成的轻量级静态 JSON（`public/data/`），克隆后可直接运行或构建前端项目：

```bash
# 1. 安装依赖（Node.js >= 18）
npm install

# 2. 启动本地开发预览服务器（默认 http://localhost:5173）
npm run dev

# 3. 生产环境打包校验
npm run build
```

> 若仅需独立预览成员 C 的四象限散点图，也可运行 `python scripts/make_preview.py` 生成单页预览 HTML。

### 4.2 复现 Python 数据清洗与 JSON 生成

如需从原始 OULAD 数据集重新生成中间表与静态 JSON，请先将 7 份 OULAD 原始 CSV 放入 `data_raw/` 目录（`courses.csv`、`assessments.csv`、`vle.csv`、`studentInfo.csv`、`studentRegistration.csv`、`studentAssessment.csv`、`studentVle.csv`），再依次执行：

```bash
# 第 1 步：生成统一清洗底座 data_interim/clean_base/（默认 FFF_2014J, BBB_2014J, CCC_2014J）
python scripts/00_clean_base.py

# 第 2 步：计算全组唯一风险表 data_interim/risk_weekly.csv 与画像 JSON
python scripts/04_gen_risk_profile.py --courses FFF_2014J BBB_2014J CCC_2014J

# 第 3 步：生成课程元数据与周度趋势 JSON（courses.json & overview_trend.json）
python scripts/01_gen_overview_trend.py

# 第 4 步：生成考核节点流失与资源对比 JSON（assessment_resource.json）
python scripts/02_gen_assessment_resource.py

# 第 5 步：生成四象限散点图快照（--course ALL 按 courses.json 全量生成，单文件 <= 2MB）
python scripts/03_gen_behavior_scatter.py --course ALL --max-mb 2.0
```

> **说明**：`03_gen_behavior_scatter.py` 优先读取 `clean_base/` 的扁平 CSV（`students_clean.csv`、`student_vle_weekly.csv` 等）与 `data_interim/risk_weekly.csv`；两者缺失时回退 `data_raw/` 现场复现清洗与风险公式，因此也可单独运行该脚本。

更多关于 `clean_base/` 各表字段契约的细节请查阅 [scripts/README.md](scripts/README.md)。

---

## 五、团队分工与当前进度

| 成员 | 专属分支 | 负责脚本与数据 | 负责前端组件 | 当前仓库进度 |
| :--- | :--- | :--- | :--- | :--- |
| **成员 A** | `feat/member-a-trend` | `00_clean_base.py`<br>`01_gen_overview_trend.py`<br>`courses.json` / `overview_trend.json` | `TopHeader.vue`、`KpiCards.vue`<br>`WeeklyTrendChart.vue`、`WeekTimeline.vue`<br>`HelpTip.vue`（使用说明气泡） | **已合入 `main`（并完成浅色学术风重构）**：三班次趋势 JSON 与成员 D 高危人数已 100% 对齐 |
| **成员 B** | `feat/member-b-sankey` | `02_gen_assessment_resource.py`<br>`assessment_resource.json` | 3-4-3 布局骨架、`dashboard.js`<br>`PanelCard.vue`、`AssessmentSankey.vue`<br>`ResourceCompareChart.vue` | **已合入 `main`**：完成 3 班次考核节点流失与资源对比 JSON 及左栏 2 个图表组件 |
| **成员 C** | `feat/member-c-scatter` | `03_gen_behavior_scatter.py`<br>`behavior_scatter.json` | `echarts-theme.json`、`variables.css`<br>`BehaviorScatter.vue` | **已合入 `main`**：三班次快照（`--course ALL`）、双源归一化与象限筛选联动已完成；`FFF`/`BBB` 与 D 对齐（`CCC` 可选重跑同步） |
| **成员 D** | `feat/member-d` | `04_gen_risk_profile.py`<br>`risk_weekly.csv` / `risk_profile.json` | `useRiskProfile.js`<br>`RiskAlertTable.vue`、`StudentRadar.vue` | **已合入 `main`**：三班次（第 3–33 周）`risk_profile.json` 及右栏榜单、五维雷达图已全部上线联调 |

---

## 六、全组统一视觉与 Tooltip 样式规范（浅色学术工作台）

全组六张图共用这一套视觉规范，改色值先在 `src/assets/echarts-theme.json` 与 `src/styles/variables.css` 统一调整，不要在组件里硬编码。

### 6.1 唯一语义色标

| 语义 | 色值 | 用途 |
| :--- | :--- | :--- |
| 高危 / 预警 / 流失 | `#EF4444` | 风险等级 `high`、退课流失柱/流向 |
| 中危 / 迟交 | `#F59E0B` | 风险等级 `medium`、迟交缺考、DDL 标线 |
| 正常 / 优生 | `#10B981` | 风险等级 `low`、及格优秀组 |
| 班级均值 / 主色 | `#2563EB` | 参考线、均值层、主趋势线与交互高亮 |
| 工作台底色 | `#F4F6F9` | 页面画布背景 |
| 卡片背景 | `#FFFFFF` | `PanelCard` 与指标带容器 |
| 边框 / 网格线 | `#E2E8F0` | 卡片描边、坐标轴分割线 |

四象限标签配色：`Q1_标杆` `#10B981` · `Q2_高潜` `#2563EB` · `Q3_高危` `#EF4444` · `Q4_低效` `#F59E0B`

### 6.2 字体与字号层级

```text
font-family: 'Microsoft YaHei', 'PingFang SC', 'Hiragino Sans GB', system-ui, sans-serif
KPI 数字 26px（等宽数字，用 DIN Alternate 优先）
卡片标题 15px / 600
正文与图例 13px
坐标轴与说明文字 12px · 颜色 #64748B
```

### 6.3 Tooltip 规范

- 背景 `rgba(255, 255, 255, 0.96)`、描边 `#E2E8F0`、圆角 8px、内边距 `10×12`
- 正文 12px `#0F172A`、行高 20；辅助值用 `#475569` / `#64748B`
- 内容顺序固定：**标题行（学生 ID / 周次 / 类目）→ 指标行（名称：数值 单位）→ 语义行（风险等级或考核节点，前面带色点）**
- 单条 Tooltip 不超过 5 行，禁止塞长句

### 6.4 接入方式

项目已在 `src/main.js` 中按顺序引入 `./styles/variables.css`、`./styles/global.css` 并全局注册 ECharts 主题（保留 `'oulad-dark'` 主题注册名以兼容全组现有组件调用）：

```js
// src/main.js
import * as echarts from 'echarts'
import theme from './assets/echarts-theme.json'
import './styles/variables.css'
import './styles/global.css'

echarts.registerTheme('oulad-dark', theme)

// 任意图表组件内
const chart = echarts.init(dom, 'oulad-dark')
```

`src/styles/variables.css` 提供同一套色值的 CSS 变量，供卡片容器、表格、文字使用，保证图表与 DOM 部分不串色。

---

## 七、核心数据契约与联调备注

### 7.1 全局统一口径

1. **主键与类型约束**：`id_student` 一律强制转为去空白字符串（避免大整数精度丢失或跨表匹配失效），`id_assessment` 一律使用 `int64`；`clean_base/` 读取时须显式指定 `dtype={"id_student": str}`。
2. **退课样本与教学周映射**：剔除 `date_unregistration < 0` 的开课前注销无效样本；VLE 与考核周次统一按 `week = clip(floor(date / 7), -2, 35)` 映射（第 36 周及以后的极少数点击并入第 35 周）。
3. **缺失值与 JSON 合法性**：所有导出 JSON 禁止出现 `NaN`、`Infinity` 或 `null`；缺考成绩统一填 `0` 并标记 `is_missing = 1`，无点击填 `0`。

### 7.2 散点图、桑基图口径与渲染约定

1. **四象限散点图的周步长是 3，不是 2**：`FFF_2014J` 共 2,170 名有效学生，按步长 2 输出约 2.9 MB，超过 2 MB 单文件上限；脚本 `scripts/03_gen_behavior_scatter.py` 默认 `--step 3` 输出 11 个快照（第 3, 6, …, 33 周），三班次单文件均控制在 1.76–1.79 MB。成员 A 的 `WeekTimeline.vue` 已提供**「逐周步长 / 步长 3 周 (散点同步)」**双模式切换（且 `BehaviorScatter.vue` 内置就近不大于当前周的回退逻辑）。
2. **第 0–2 周空状态约定**：开课前至第 2 周尚未有作业截止，全员成绩为 0（若强行划分会被误判为“标杆”），因此散点图快照从第 3 周起算；当 `currentWeek < 3` 时散点图显示“暂无该周测评数据”，`KpiCards.vue` 对应显示“开课初期 · 尚未出分”。
3. **`ref_lines.median_clicks` 保持浮点精度**：如 `479.5`（偶数样本时中位数落在两数均值），脚本分象限判定与前端十字参考线使用同一个原始值（`03_gen_behavior_scatter.py` 保留 1 位小数），组件侧不得再次取整。
4. **关闭 ECharts `large` 模式**：`large` 走位图快路径会忽略逐点 `symbolSize`（迟交率）与 `itemStyle`（风险色标），散点图已改用 `progressive` 渲染，兼顾 1600+ 散点流畅度与多通道视觉编码。
5. **象限筛选与状态复位**：点击散点图右上 `Q1`~`Q4` 胶囊或图中象限水印可聚焦该类学生（其余象限点降至 `0.06` 透明度），选中状态写入 `store.selectedQuadrant`，供右栏联动；切换班次/周次时组件内部统一清理旧实例并重建，空状态不保留上一周头部统计。
6. **桑基图考核节点选取规则（成员 B）**：`scripts/02_gen_assessment_resource.py` 选取学期首/中/末 3 个有实际提交记录的考核节点（规避 OULAD 期末 `Exam` 无提交明细导致全班被判缺考的问题）；同类型同天重复考核保留提交记录最多的一条；开放窗口机考 `CMA` 的 `is_late` 不可信，仅按提交/缺考区分状态。

### 7.3 `risk_weekly.csv` 上下游协同约定

成员 D 的 `scripts/04_gen_risk_profile.py` 可产出覆盖 `FFF_2014J`、`BBB_2014J`、`CCC_2014J` 全三班次的 `data_interim/risk_weekly.csv`（共 194,451 行，`-2..35` 全 38 周）：
- **成员 A（已合入 `main`）**：已重跑 `python scripts/01_gen_overview_trend.py`，三班次全部 33 个周快照的 `high_risk_count` 均已与成员 D `risk_profile.json` 完成 100% 对齐（W15 分别为 `203` / `223` / `382`）。
- **成员 C（已合入 `main`）**：`FFF_2014J` / `BBB_2014J` 的散点图 `risk_level` 与成员 D 榜单 100% 一致；`CCC_2014J` 的 `behavior_scatter.json` 为早先按内置公式生成（W15 为 `419`），如需完全对齐可在本地拿到三班次 `risk_weekly.csv` 后执行 `python scripts/03_gen_behavior_scatter.py --course CCC_2014J --max-mb 2.0` 刷新。

---

## 八、协作规范与配套文档

- **接口契约**：[data_interface_spec.md](data_interface_spec.md)
- **详细分工**：[team_task_allocation.md](team_task_allocation.md)
- **Git 协作指南**：[git_collaboration_guide.md](git_collaboration_guide.md)
- **清洗脚本说明**：[scripts/README.md](scripts/README.md)

**Git 协作三条铁律**：
1. 严禁上传 `data_raw/`、`data_interim/` 或任何 `.csv` 原始/中间大文件（已由 `.gitignore` 屏蔽）。
2. 严禁直接向 `main` 分支 `push`，每人仅在专属 `feat/member-*` 分支开发后通过 Pull Request 合流。
3. 开工先 `git pull origin main` 同步最新进展，合流推荐保留 Merge Commit 以便队友无冲突拉取。

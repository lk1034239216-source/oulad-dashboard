# 《基于点击流日志的在线学习者流失风险预警与学情画像系统》数据接口与联调规范

> **版本**：v1.0（任课教师单课程督学视角重构版）  
> **适用范围**：Python 数据预处理脚本产出 $\leftrightarrow$ Vue 3 + ECharts 前端大屏渲染  
> **核心原则**：前后端通过静态 JSON 文件契约解耦；全组共享统一的学生主键、教学周口径与风险等级枚举。

---

## 一、 全局基础约定

### 1. 数据目录结构
所有 Python 脚本清洗聚合生成的 JSON 文件，统一存放于前端项目的 `public/data/` 目录下，按**课程班次标识**（`{course_key}`，格式为 `{code_module}_{code_presentation}`，如 `FFF_2014J`）分文件夹管理：

```text
public/
└── data/
    ├── courses.json                    # [成员 A] 全局课程与班次元数据列表
    └── FFF_2014J/                      # 单课程班次数据目录（默认演示班次）
        ├── overview_trend.json         # [成员 A] 顶部 KPI 与周度时序趋势数据
        ├── assessment_resource.json    # [成员 B] 考核节点流失路径与资源偏好数据
        ├── behavior_scatter.json       # [成员 C] 班级学情四象限散点图数据
        └── risk_profile.json           # [成员 D] 高危督学预警榜单与个体五维雷达图数据
```

### 2. 全局字段命名与类型规范
为避免跨图表联动失效，全组必须严格遵守以下字段类型与取值范围：

| 统一字段名 | 数据类型 | 口径与取值规范 | 示例 |
| :--- | :--- | :--- | :--- |
| `course_key` | `String` | 课程模块与开课学期拼接，大写下划线分隔 | `"FFF_2014J"` |
| `id_student` | `String` | **强制转为字符串**，防止前端大整数精度丢失或比对失败 | `"584008"` |
| `week` | `Integer` | 教学周次，由原始 `date` 按 $\lfloor \text{date} / 7 \rfloor$ 映射，统一截断至 `[-2, 35]` | `12` |
| `risk_score` | `Float` | 综合学业风险指数，保留 3 位小数，取值范围 `[0, 1]` | `0.785` |
| `risk_level` | `String` | 风险等级枚举：`"high"` ($>0.6$)、`"medium"` ($[0.3, 0.6]$)、`"low"` ($<0.3$) | `"high"` |
| `final_result` | `String` | 学业状态枚举：`"Pass"`, `"Distinction"`, `"Fail"`, `"Withdrawn"` | `"Withdrawn"` |
| 浮点数精度 | `Float` | 百分比与均值统一保留 **2 位小数**；比率字段（如 `late_rate`）统一用 `0~1` 小数表示 | `0.35` |
| 缺失值处理 | `Number` | 禁止出现 `NaN`、`Infinity` 或 `null`；缺考成绩统一填 `0`，无点击统一填 `0` | `0` |

### 3. 统一视觉色标约定（由成员 C 维护至 `theme.json`）
* 🔴 **高风险 / 预警 / 流失**：`#FF4D4F`
* 🟡 **中风险 / 轻度倦怠 / 迟交**：`#FAAD14`
* 🟢 **低风险 / 正常 / 优生**：`#52C41A`
* 🔵 **班级均值 / 主色调**：`#1890FF`

---

## 二、 前端全局状态与跨组件通信协议（由成员 B 搭建）

成员 B 在 Vue 3（推荐使用 Pinia `useDashboardStore`）中维护以下全局响应式状态，四位成员的图表组件通过监听（`watch`）这些状态实现全屏联动：

```typescript
interface DashboardState {
  selectedCourse: string;          // 当前选中的课程班次，默认 "FFF_2014J"
  currentWeek: number;             // 当前模拟的教学周，默认 16（期中督学窗口）
  selectedStudentId: string | null;// 当前点击下钻的学生 ID，默认 null（未选中时默认展示榜单第 1 名）
  selectedQuadrant: string | null; // 可选：散点图筛选的象限标签
}
```

**核心联动触发流向**：
1. **切换课程**（成员 A 下拉框修改 `selectedCourse`） $\to$ A、B、C、D 四个模块重新拉取对应 `{course_key}` 目录下的 JSON。
2. **拖动教学周**（成员 A 时间轴修改 `currentWeek`） $\to$ 同步更新成员 A 的顶部 KPI、成员 C 的散点图切片、成员 D 的高危榜单与雷达图。
3. **点击高危学生**（成员 D 表格点击行修改 `selectedStudentId`） $\to$ 同步刷新成员 D 的五维雷达图，同时触发成员 C 的散点图高亮定位该生气泡并弹出 Tooltip。

---

## 三、 分模块数据接口详细规范

### 接口 0：全局课程元数据（负责人：成员 A）
* **文件路径**：`public/data/courses.json`
* **业务用途**：渲染大屏顶部 Header 的“我所授课程/班次”切换下拉框，并提供时间轴边界。

```json
{
  "default_course": "FFF_2014J",
  "courses": [
    {
      "course_key": "FFF_2014J",
      "code_module": "FFF",
      "code_presentation": "2014J",
      "display_name": "FFF 课程 - 2014秋季班 (STEM核心课)",
      "total_students": 2365,
      "min_week": -2,
      "max_week": 35,
      "default_week": 16
    }
  ]
}
```

---

### 接口 1：顶部 KPI 与周度时序趋势（负责人：成员 A）
* **文件路径**：`public/data/{course_key}/overview_trend.json`
* **业务用途**：渲染中栏顶部 KPI 卡片（随 `currentWeek` 动态变化）与中栏中部的周度交互/退课双轴面积折线图（含作业 DDL 标线）。

| 字段路径 | 类型 | 说明 |
| :--- | :--- | :--- |
| `ddl_markers` | `Array` | 本课程各次作业/考试截止周次，用于 ECharts `markLine` 渲染 |
| `weekly_series` | `Array` | 按 `week` 升序排列的周度指标数组，前端根据 `currentWeek` 直接索引对应 KPI |
| `weekly_series[].active_rate` | `Float` | 当周活跃率（当周有点击的在读人数 / 当周在读总人数），取值 `0~1` |
| `weekly_series[].high_risk_count` | `Integer` | 截至该周 `risk_level === "high"` 的学生数（需与成员 D 榜单高危总数一致） |

```json
{
  "course_key": "FFF_2014J",
  "ddl_markers": [
    { "week": 3, "label": "作业1 (TMA1)", "weight": 12.5 },
    { "week": 7, "label": "作业2 (TMA2)", "weight": 12.5 },
    { "week": 14, "label": "期中测评 (TMA3)", "weight": 25.0 }
  ],
  "weekly_series": [
    {
      "week": 12,
      "enrolled_count": 1980,
      "active_students": 1544,
      "active_rate": 0.78,
      "total_clicks": 84520,
      "new_withdrawn": 24,
      "cumulative_avg_score": 71.45,
      "high_risk_count": 186
    }
  ]
}
```

---

### 接口 2：考核节点流失路径与资源使用差异（负责人：成员 B）
* **文件路径**：`public/data/{course_key}/assessment_resource.json`
* **业务用途**：渲染左栏上方的“作业/考核节点流失桑基图”与左栏下方的“优生 vs 困难生教学资源使用对比图”。

| 字段路径 | 类型 | 说明 |
| :--- | :--- | :--- |
| `sankey.nodes` | `Array` | 桑基图节点集合（开课注册 $\to$ 各次核心作业状态 $\to$ 最终状态） |
| `sankey.links` | `Array` | 节点间的人数流向矩阵，`value` 为流转学生数 |
| `resource_comparison` | `Array` | 六大类 VLE 教学资源的生均点击量对比（及格/优秀组 vs 不及格/退课组） |

```json
{
  "course_key": "FFF_2014J",
  "sankey": {
    "nodes": [
      { "name": "初始注册" },
      { "name": "TMA1-按时提交" },
      { "name": "TMA1-迟交/缺考" },
      { "name": "TMA1前退课" },
      { "name": "TMA2-按时提交" },
      { "name": "TMA2-流失/缺考" }
    ],
    "links": [
      { "source": "初始注册", "target": "TMA1-按时提交", "value": 1650 },
      { "source": "初始注册", "target": "TMA1-迟交/缺考", "value": 490 },
      { "source": "初始注册", "target": "TMA1前退课", "value": 225 },
      { "source": "TMA1-按时提交", "target": "TMA2-按时提交", "value": 1480 },
      { "source": "TMA1-按时提交", "target": "TMA2-流失/缺考", "value": 170 }
    ]
  },
  "resource_comparison": [
    {
      "activity_type": "oucontent",
      "label": "核心课件",
      "pass_avg_clicks": 420.5,
      "fail_avg_clicks": 115.2
    },
    {
      "activity_type": "forumng",
      "label": "讨论论坛",
      "pass_avg_clicks": 185.3,
      "fail_avg_clicks": 38.6
    },
    {
      "activity_type": "quiz",
      "label": "在线测验",
      "pass_avg_clicks": 142.8,
      "fail_avg_clicks": 41.0
    },
    {
      "activity_type": "subpage",
      "label": "子页面导航",
      "pass_avg_clicks": 96.4,
      "fail_avg_clicks": 32.1
    },
    {
      "activity_type": "url",
      "label": "外部链接",
      "pass_avg_clicks": 45.2,
      "fail_avg_clicks": 12.8
    },
    {
      "activity_type": "resource",
      "label": "补充资料",
      "pass_avg_clicks": 34.0,
      "fail_avg_clicks": 9.5
    }
  ]
}
```

---

### 接口 3：班级学情四象限多维散点图（负责人：成员 C）
* **文件路径**：`public/data/{course_key}/behavior_scatter.json`
* **业务用途**：渲染中栏下方的多维散点图，展示指定 `currentWeek` 下全班学生的“投入 vs 成绩”分布，支持按 `selectedStudentId` 高亮定位。
* **体积优化约定**：为控制单文件体积、保证浏览器渲染流畅，`students` 列表采用紧凑键值，且仅输出在当前周仍处于在读状态（未提前退课）的样本；若全周次切片体积超过 5MB，可约定仅保留关键教学周（如 `week % 2 == 0` 或作业 DDL 后一周），时间轴滑块按步长 `2` 拖动。

| 字段路径 | 类型 | 说明 |
| :--- | :--- | :--- |
| `snapshots["16"].ref_lines` | `Object` | 十字象限参考线：`median_clicks`（X轴中位数）、`avg_score`（Y轴均值） |
| `students[].id` | `String` | 学生 ID（对应全局 `id_student`） |
| `students[].clicks` | `Integer` | 截至该周的累计总点击量（X轴） |
| `students[].score` | `Float` | 截至该周的已提交作业加权平均分（Y轴，缺考记 0） |
| `students[].late_rate` | `Float` | 截至该周的作业逾期/缺交率，取值 `0~1`（映射气泡大小） |
| `students[].risk_level` | `String` | 风险等级枚举 `"high" | "medium" | "low"`（映射气泡颜色） |
| `students[].quadrant` | `String` | 四象限分层标签：`"Q1_标杆"`, `"Q2_高潜"`, `"Q3_高危"`, `"Q4_低效"` |

```json
{
  "course_key": "FFF_2014J",
  "snapshots": {
    "16": {
      "ref_lines": {
        "median_clicks": 680,
        "avg_score": 68.5
      },
      "students": [
        {
          "id": "584008",
          "clicks": 145,
          "score": 42.0,
          "late_rate": 0.67,
          "risk_level": "high",
          "quadrant": "Q3_高危"
        },
        {
          "id": "584112",
          "clicks": 920,
          "score": 54.5,
          "late_rate": 0.0,
          "risk_level": "medium",
          "quadrant": "Q4_低效"
        }
      ]
    }
  }
}
```

---

### 接口 4：高危督学预警榜单与个体五维雷达图（负责人：成员 D）
* **文件路径**：`public/data/{course_key}/risk_profile.json`
* **业务用途**：渲染右栏上方的“高危退学预警排行榜”与右栏下方的“学生个体 vs 班级均值双层五维雷达图”。

| 字段路径 | 类型 | 说明 |
| :--- | :--- | :--- |
| `radar_dimensions` | `Array` | 五维雷达图固定维度定义，满分统一归一化至 `100` |
| `snapshots["16"].class_avg_radar` | `Array` | 该周全班五维均值数组，顺序与 `radar_dimensions` 严格对应 |
| `snapshots["16"].alert_list` | `Array` | 按 `risk_score` 降序排列的预警学生列表（建议前端展示 Top 100 高危/中危学生以保流畅） |
| `alert_list[].tags` | `Array` | 面向教师的督学异常原因标签（如 `"连续14天未登录"`、`"作业逾期率>50%"`、`"测验均分<60"`） |
| `alert_list[].radar_values` | `Array` | 该生五维能力得分数组 `[出勤, 得分, 互动, 时效, 论坛]`，范围 `[0, 100]` |

```json
{
  "course_key": "FFF_2014J",
  "radar_dimensions": [
    { "key": "attendance", "name": "学习出勤", "max": 100 },
    { "key": "score", "name": "测评得分", "max": 100 },
    { "key": "interaction", "name": "课件互动", "max": 100 },
    { "key": "timeliness", "name": "提交时效", "max": 100 },
    { "key": "forum", "name": "论坛参与", "max": 100 }
  ],
  "snapshots": {
    "16": {
      "class_avg_radar": [76.5, 68.5, 62.0, 81.2, 48.4],
      "alert_list": [
        {
          "id_student": "584008",
          "risk_score": 0.842,
          "risk_level": "high",
          "inactive_days": 18,
          "avg_score": 42.0,
          "late_rate": 0.67,
          "tags": ["连续18天未登录", "作业逾期率67%", "成绩预警"],
          "radar_values": [22.0, 42.0, 18.5, 33.0, 5.0]
        },
        {
          "id_student": "591023",
          "risk_score": 0.765,
          "risk_level": "high",
          "inactive_days": 12,
          "avg_score": 48.5,
          "late_rate": 0.50,
          "tags": ["连续12天未登录", "成绩预警"],
          "radar_values": [35.0, 48.5, 29.0, 50.0, 12.0]
        }
      ]
    }
  }
}
```

---

## 四、 核心指标口径一致性约束（防数据打架）

由于成员 A、C、D 的数据均涉及学生维度的 `risk_score` 与 `week` 切片，为避免“右侧榜单显示某生是红色高危，中间散点图却显示黄色中危”的穿帮情况，约定如下生产流水线：

1. **统一中间底座表（成员 A 产出并共享）**：
   * 剔除 `date_unregistration < 0` 的无效样本。
   * 统一计算 `week = floor(date / 7)`，限定在 `[-2, 35]`。
   * 缺失作业得分统一填充为 `0`，标记 `is_missing = 1`。
2. **风险评分公式唯一口径（成员 D 计算并同步中间结果给 A、C）**：
   $$Risk = 0.4 \times \left(1 - \frac{Score_{avg}}{100}\right) + 0.35 \times Norm(InactiveDays) + 0.25 \times LateRate$$
   * $Norm(InactiveDays) = \min\left(\frac{\text{截至当周末的连续未登录天数}}{28}, 1.0\right)$（以 4 周 28 天作为完全失联上限，避免跨班次极值干扰）。
   * 成员 D 算出 `(course_key, week, id_student, risk_score, risk_level)` 的中间 CSV 后，成员 A 直接按周统计 `high_risk_count`，成员 C 直接 `left join` 拿到 `risk_level`。

---

## 五、 联调自测验收清单（提交代码前必检）

- [ ] **JSON 合法性**：所有文件均能通过 `JSON.parse()`，无 `NaN`、`Infinity` 或尾随逗号。
- [ ] **主键对齐**：从成员 D 的 `alert_list` 中任取前 5 个 `id_student`，均能在成员 C 对应 `week` 的 `students` 数组中检索到，且两者的 `risk_level` 与 `avg_score` 完全一致。
- [ ] **总数对齐**：成员 A 某周的 `high_risk_count` 等于成员 D 该周 `risk_level === "high"` 的人数。
- [ ] **空状态容错**：当教学周拖动至 `Week -2` 至 `Week 1`（尚未有作业出分）时，成员 C 和 D 的前端组件能正常渲染不报错（得分默认显示 0）。
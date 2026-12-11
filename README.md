# oulad-dashboard

《基于点击流日志的在线学习者流失风险预警与学情画像系统》· 第 9 小组

---

## 一、图表字体与 Tooltip 样式规范（v1.0 · 成员 C 维护）

全组六张图共用这一套视觉规范，改色值先在这里改，不要在组件里硬编码。

### 1.1 唯一语义色标

| 语义 | 色值 | 用途 |
| :--- | :--- | :--- |
| 高危 / 预警 / 流失 | `#FF4D4F` | 风险等级 high、退课流失流向 |
| 中危 / 迟交 | `#FAAD14` | 风险等级 medium、迟交缺考 |
| 正常 / 优生 | `#52C41A` | 风险等级 low、及格优秀组 |
| 班级均值 / 主色 | `#1890FF` | 参考线、均值层、主按钮 |
| 大屏底色 | `#0B1120` | 页面背景 |
| 卡片背景 | `#151E32` | PanelCard 容器 |
| 边框 / 网格线 | `#2A3A55` / `#1E2A44` | 卡片描边、坐标轴分割线 |

四象限标签配色：`Q1_标杆` `#52C41A` · `Q2_高潜` `#1890FF` · `Q3_高危` `#FF4D4F` · `Q4_低效` `#FAAD14`

### 1.2 字体与字号层级

```text
font-family: 'Microsoft YaHei', 'PingFang SC', 'Hiragino Sans GB', sans-serif
KPI 数字 28px（等宽数字，用 DIN Alternate 优先）
卡片标题 16px / 600
正文与图例 13px
坐标轴与说明文字 12px · 颜色 #8B98AD
```

### 1.3 Tooltip 规范

- 背景 `#151E32`、描边 `#2A3A55`、圆角 8px、内边距 10×12
- 正文 12px `#E5E7EB`、行高 20；辅助值用 `#8B98AD`
- 内容顺序固定：**标题行（学生 ID / 类目）→ 指标行（名称：数值 单位）→ 语义行（风险等级，前面带色点）**
- 单条 tooltip 不超过 5 行，禁止塞长句

### 1.4 接入方式

```js
// main.js
import * as echarts from 'echarts'
import theme from './assets/echarts-theme.json'
echarts.registerTheme('oulad-dark', theme)

// 任意组件
const chart = echarts.init(dom, 'oulad-dark')
```

`src/styles/variables.css` 提供同一套色值的 CSS 变量，供卡片容器、表格、文字使用，保证图表与 DOM 部分不串色。

---

## 二、数据契约的已知约定（联调前必读）

1. **四象限散点图的周步长是 3，不是 2。** `FFF_2014J` 共 2170 名学生，按步长 2 输出约 2.9MB，超过任务书约定的 2MB 单文件上限；按步长 3 输出 11 个快照、1.76MB。**成员 A 的时间轴滑块请按 3 拖动**，否则会跳到没有快照的周（前端已做就近回退，但数值会看着"没变"）。
2. **第 0–2 周没有快照**，因为此时还没有作业截止，全员成绩为 0，四象限会被误判成"标杆"。组件遇到缺省周显示"暂无该周测评数据"，这是 spec 第五节要求的空状态。
3. **`risk_level` 目前由 `scripts/03_gen_behavior_scatter.py` 兜底计算**（严格按 spec 第 314 行公式）。成员 D 的 `data_interim/risk_weekly.csv` 落地后，重跑脚本会自动改为读取该表，无需改代码。
4. 学生的 `id` 一律为字符串，与 `risk_profile.json` 的 `alert_list[].id_student` 可直接对齐。

---

## 三、成员 C 的产物清单

| 产物 | 路径 | 说明 |
| :--- | :--- | :--- |
| 数据脚本 | `scripts/03_gen_behavior_scatter.py` | 产出四象限快照，自动适配 A 的底座与 D 的风险表 |
| 数据文件 | `public/data/FFF_2014J/behavior_scatter.json` | 11 个周快照，含十字参考线与四象限标签 |
| 组件 | `src/components/BehaviorScatter.vue` | 散点图 + 参考线 + 象限水印 + 点选联动 + 框选缩放 |
| 主题 | `src/assets/echarts-theme.json` | 全组 ECharts 主题（深色） |
| 样式变量 | `src/styles/variables.css` | 与主题同源的 CSS 变量 |
| 本地预览 | `preview/behavior-scatter-preview.html` | 不依赖 B 的框架，双击即可看效果、截图发群 |

重新生成数据：

```bash
python scripts/03_gen_behavior_scatter.py --course FFF_2014J --max-mb 2.0
python scripts/make_preview.py
```

脚本默认 `--step 3`，与上面的交付口径一致；体积守卫仍会在超 2MB 时自动放大步长。

---

## 四、数值口径与实现备注（v1.1 · 联调时容易被问到的几处）

1. **`ref_lines.median_clicks` 是浮点数**（如 `479.5`，因为偶数人时中位数会落在两数中间）。脚本的分象限判定和前端画的十字参考线**用的是同一个值**，组件侧不要再取整，否则会出现"点在线上却被算成低投入"的矛盾。
2. **第 0 周被跳过、第 1–2 周不在快照表里**。原因是没有作业截止时全员成绩为 0，四象限会整体误判成"标杆/高潜"。组件遇到"当前周早于最早快照周"会显示空状态，不会拿第 3 周的数据顶替。
3. **VLE 的教学周按 `week = floor(date/7)` 截断到 `[-2, 35]`**，与 spec 一致。副作用是第 36 周及以后的点击会并入第 35 周；当前最大快照是第 33 周，不受影响，但如果以后把步长改到能取到第 35 周，需要重新评估这个口径（这条要和成员 A 一起定，不能单方面改）。
4. **组件关闭了 ECharts 的 `large` 模式**。`large` 走位图快路径，会忽略逐点 `symbolSize` / `itemStyle`，而本图恰恰靠点大小表示迟交率、颜色表示风险等级；1600+ 个点改用 `progressive` 渲染，实测流畅。
5. **`id_student` 一律字符串、`id_assessment` 一律 int64**，脚本在读入后统一 `normalize_keys()` 转换。成员 A 的 `clean_base` 里 parquet 的键常是 int64，不统一会让点击和成绩静默变成 0。
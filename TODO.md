# 成员 B 开发待办

## 公共框架（已完成 ✅）
- [x] Vue 3 + Vite + Pinia + ECharts 5 初始化
- [x] 3-4-3 大屏栅格布局（1920×1080 / 1440×900 自适应）
- [x] `src/stores/dashboard.js` 全局状态与 JSON 读取工具
- [x] `PanelCard.vue` 统一卡片容器

## 专项 Python（等数据）
- [ ] `scripts/02_gen_assessment_resource.py`
  - [ ] 考核节点流失流向矩阵（桑基 nodes / links，无环路）
  - [ ] 优生 vs 困难生六大类资源生均点击（oucontent / forumng / quiz / subpage / url / resource）
- [ ] 产出 `public/data/FFF_2014J/assessment_resource.json`

## 前端组件
- [ ] `AssessmentSankey.vue` 考核节点流失桑基图
  - [ ] 绿/黄/红区分正常推进 / 迟交预警 / 退课流失
  - [ ] Tooltip 展示人数与上一节点转化率
  - [ ] 悬停高亮完整路径
- [ ] `ResourceCompareChart.vue` 资源使用对比图
  - [ ] 双向对比柱状图或分组玫瑰图
  - [ ] 点击图例单独查看某一组

## 实验报告
- [ ] 《课程考核节点流失路径与教学资源利用差异的可视诊断》

## 待解决
- [ ] `data_raw/` 缺少 OULAD 原始 CSV
- [ ] 等成员 A 产出 `clean_base/` 中间表
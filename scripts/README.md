---
title: "OULAD 数据清洗与上游接口产出说明（成员 A）"
abstract: "说明 scripts/00_clean_base.py 与 scripts/01_gen_overview_trend.py 的运行方式、data_interim/clean_base/ 中间表字段口径，以及团队联调更新流程。"
date: 2026-12-03
keywords: ["OULAD", "数据清洗", "clean_base", "数据接口", "成员A"]
status: "active"
---

# OULAD 数据清洗与上游接口产出说明（成员 A）

## 1. 快速运行（队友本地复现）

确保 `data_raw/` 已放置完整 OULAD 原始 CSV 文件，在项目根目录执行：

```bash
# 第 1 步：生成统一清洗底座表 data_interim/clean_base/（默认 FFF_2014J, BBB_2014J, CCC_2014J）
python scripts/00_clean_base.py

# 第 2 步：生成全局课程元数据与周度时序 JSON（public/data/courses.json 与 overview_trend.json）
python scripts/01_gen_overview_trend.py
```

> **提示**：待成员 D 完成 `data_interim/risk_weekly.csv` 后，重新运行一次 `python scripts/01_gen_overview_trend.py` 即可自动填入准确的 `high_risk_count`。

---

## 2. `data_interim/clean_base/` 清洗表字段契约

所有中间表均遵循 `data_interface_spec.md` 统一口径：
- `id_student` 已统一清洗为去空白字符串（加载时请务必指定 `dtype={"id_student": str}`）。
- `date_unregistration < 0` 的开课前注销无效样本已全部剔除。
- `week` 统一按 `clip(floor(date / 7), -2, 35)` 映射。

| 文件名 | 主要用途与下游使用方 | 核心字段说明 |
| :--- | :--- | :--- |
| `courses_clean.csv` | 课程班次元数据 | `course_key`, `code_module`, `code_presentation`, `module_presentation_length`, `min_week`, `max_week` |
| `students_clean.csv` | 学生档案与退课周次（全员） | `course_key`, `id_student`, `final_result`, `date_registration`, `date_unregistration`, `week_unregistration`, `is_withdrawn` |
| `assessments_clean.csv` | 考核计划与 DDL 周次（A/B/C/D） | `course_key`, `id_assessment`, `assessment_type`, `date`, `week`, `weight`, `is_date_imputed` |
| `student_assessment_clean.csv` | 学生测评成绩与逾期状态（A/B/C/D） | `course_key`, `id_assessment`, `due_date`, `due_week`, `weight`, `id_student`, `date_submitted`, `submitted_week`, `score`, `is_missing`, `is_late` |
| `vle_clean.csv` | VLE 教学资源字典（B） | `course_key`, `id_site`, `activity_type`, `week_from`, `week_to` |
| `student_vle_clean.csv` | 清洗后点击流明细（D 计算连续未登录天数 / B 资源细分） | `course_key`, `id_student`, `id_site`, `activity_type`, `date`, `week`, `sum_click` |
| `student_vle_weekly.csv` | 按 `(course_key, week, id_student)` 预聚合表（A/C/D 加速读取） | `course_key`, `week`, `id_student`, `weekly_clicks`, `active_days`, `last_active_date` |
| `student_vle_activity.csv` | 按 `(course_key, id_student, activity_type)` 预聚合表（B 加速读取） | `course_key`, `id_student`, `activity_type`, `total_clicks` |
| `manifest.json` | 清洗批次统计摘要与行数校验 | `target_courses`, `row_counts`, `course_student_counts` |

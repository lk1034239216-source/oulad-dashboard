"""生成课程元数据与周度时序态势 JSON（成员 A 专项数据处理脚本）。

依赖：
- data_interim/clean_base/（由 scripts/00_clean_base.py 生成）
- 可选：data_interim/risk_weekly.csv（由成员 D 的 04_gen_risk_profile.py 生成）
  若尚未存在，则 high_risk_count 暂时填 0 并在控制台提示，待成员 D 产出后重跑本脚本即可自动对齐。

产出：
- public/data/courses.json
- public/data/{course_key}/overview_trend.json
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = PROJECT_ROOT / "data_interim" / "clean_base"
RISK_WEEKLY_PATH = PROJECT_ROOT / "data_interim" / "risk_weekly.csv"
PUBLIC_DATA_DIR = PROJECT_ROOT / "public" / "data"

DEFAULT_COURSE = "FFF_2014J"
DEFAULT_WEEK = 16
MIN_WEEK = -2
MAX_WEEK = 35

COURSE_DISPLAY_NAMES = {
    "FFF_2014J": "FFF 课程 - 2014秋季班 (STEM核心课)",
    "BBB_2014J": "BBB 课程 - 2014秋季班 (社科基础课)",
    "CCC_2014J": "CCC 课程 - 2014秋季班 (计算机STEM课)",
}


def assert_no_invalid_json_numbers(obj: object, path: str = "$") -> None:
    """递归校验导出对象不包含 NaN 或 Infinity。"""
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            raise ValueError(f"检测到非法 JSON 数值 {obj}，位置: {path}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            assert_no_invalid_json_numbers(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            assert_no_invalid_json_numbers(item, f"{path}[{idx}]")


def load_risk_weekly() -> pd.DataFrame | None:
    """加载成员 D 产出的 risk_weekly.csv（若存在）。"""
    if not RISK_WEEKLY_PATH.exists():
        print(
            f"[提示] 未检测到 {RISK_WEEKLY_PATH.relative_to(PROJECT_ROOT)}，"
            "overview_trend.json 中的 high_risk_count 将暂时置为 0；"
            "待成员 D 产出该表后重新运行本脚本即可完成全量对齐。"
        )
        return None

    df = pd.read_csv(RISK_WEEKLY_PATH, dtype={"id_student": str})
    required_cols = {"course_key", "week", "id_student", "risk_level"}
    missing_cols = required_cols - set(df.columns)
    if missing_cols:
        raise ValueError(f"risk_weekly.csv 缺少必要列: {sorted(missing_cols)}")
    return df


def build_ddl_markers(course_ass: pd.DataFrame) -> list[dict]:
    """构建各课程的作业/考试 DDL 标线列表。"""
    markers: list[dict] = []
    tma_idx = 0
    cma_weeks_added: set[int] = set()

    for _, row in course_ass.sort_values(["date", "id_assessment"]).iterrows():
        atype = str(row["assessment_type"])
        week = int(row["week"])
        weight = round(float(row["weight"]), 2)

        if atype == "TMA":
            tma_idx += 1
            label = f"期中测评 (TMA{tma_idx})" if weight >= 25.0 and tma_idx == 3 else f"作业{tma_idx} (TMA{tma_idx})"
            markers.append({"week": week, "label": label, "weight": weight})
        elif atype == "Exam":
            markers.append({"week": week, "label": "期末考试 (Exam)", "weight": weight})
        elif atype == "CMA" and weight > 0 and week not in cma_weeks_added:
            cma_weeks_added.add(week)
            markers.append({"week": week, "label": f"机考测验 (CMA W{week})", "weight": weight})

    return markers


def compute_cumulative_avg_score(
    enrolled_ids: np.ndarray,
    due_ass: pd.DataFrame,
    sa_course: pd.DataFrame,
    week: int,
) -> float:
    """计算截至当周（due_week <= week）在读学生的累计均分（缺考记 0）。"""
    if len(enrolled_ids) == 0 or due_ass.empty:
        return 0.0

    due_ids = due_ass["id_assessment"].to_numpy()
    sub_sa = sa_course[
        sa_course["id_assessment"].isin(due_ids)
        & (sa_course["submitted_week"] <= week)
        & sa_course["id_student"].isin(enrolled_ids)
    ]

    weights = due_ass.set_index("id_assessment")["weight"]
    total_weight = float(weights.sum())

    if sub_sa.empty:
        return 0.0

    # 为每个在读学生构造截至当周的得分矩阵（未提交或缺失成绩均计 0）
    piv = (
        sub_sa.pivot_table(
            index="id_student",
            columns="id_assessment",
            values="score",
            aggfunc="max",
            fill_value=0.0,
        )
        .reindex(index=enrolled_ids, columns=due_ids, fill_value=0.0)
    )

    if total_weight > 0:
        student_scores = (piv.to_numpy() * weights.reindex(due_ids).to_numpy()).sum(axis=1) / total_weight
    else:
        student_scores = piv.to_numpy().mean(axis=1)

    return round(float(student_scores.mean()), 2)


def generate_overview_for_course(
    course_key: str,
    students_c: pd.DataFrame,
    ass_c: pd.DataFrame,
    sa_c: pd.DataFrame,
    vle_wk_c: pd.DataFrame,
    risk_c: pd.DataFrame | None,
) -> dict:
    """生成单个课程班次的 overview_trend.json 字典。"""
    ddl_markers = build_ddl_markers(ass_c)
    weekly_series: list[dict] = []

    unreg_series = students_c["week_unregistration"]
    all_ids = students_c["id_student"].to_numpy()

    for week in range(MIN_WEEK, MAX_WEEK + 1):
        enrolled_mask = unreg_series.isna() | (unreg_series > week)
        enrolled_ids = all_ids[enrolled_mask.to_numpy()]
        enrolled_count = int(len(enrolled_ids))

        new_withdrawn = int((unreg_series == week).sum())

        wk_vle = vle_wk_c[vle_wk_c["week"] == week]
        if wk_vle.empty:
            total_clicks = 0
            active_students = 0
        else:
            total_clicks = int(wk_vle["weekly_clicks"].sum())
            active_students = int(
                wk_vle[
                    wk_vle["id_student"].isin(enrolled_ids) & (wk_vle["weekly_clicks"] > 0)
                ]["id_student"].nunique()
            )

        active_rate = round(active_students / enrolled_count, 2) if enrolled_count > 0 else 0.0
        active_rate = min(max(active_rate, 0.0), 1.0)

        due_ass = ass_c[ass_c["week"] <= week]
        cumulative_avg_score = compute_cumulative_avg_score(
            enrolled_ids=enrolled_ids,
            due_ass=due_ass,
            sa_course=sa_c,
            week=week,
        )

        if risk_c is not None:
            wk_risk = risk_c[(risk_c["week"] == week) & (risk_c["risk_level"] == "high")]
            high_risk_count = int(wk_risk["id_student"].nunique())
        else:
            high_risk_count = 0

        weekly_series.append(
            {
                "week": week,
                "enrolled_count": enrolled_count,
                "active_students": active_students,
                "active_rate": active_rate,
                "total_clicks": total_clicks,
                "new_withdrawn": new_withdrawn,
                "cumulative_avg_score": cumulative_avg_score,
                "high_risk_count": high_risk_count,
            }
        )

    return {
        "course_key": course_key,
        "ddl_markers": ddl_markers,
        "weekly_series": weekly_series,
    }


def main() -> None:
    if not CLEAN_DIR.exists():
        raise FileNotFoundError(f"未找到清洗后目录 {CLEAN_DIR}，请先运行 scripts/00_clean_base.py")

    courses_df = pd.read_csv(CLEAN_DIR / "courses_clean.csv")
    students_df = pd.read_csv(CLEAN_DIR / "students_clean.csv", dtype={"id_student": str})
    ass_df = pd.read_csv(CLEAN_DIR / "assessments_clean.csv")
    sa_df = pd.read_csv(CLEAN_DIR / "student_assessment_clean.csv", dtype={"id_student": str})
    vle_wk_df = pd.read_csv(CLEAN_DIR / "student_vle_weekly.csv", dtype={"id_student": str})
    risk_df = load_risk_weekly()

    PUBLIC_DATA_DIR.mkdir(parents=True, exist_ok=True)

    courses_meta: list[dict] = []
    # 保证默认课程排在第一位
    courses_sorted = courses_df.sort_values(
        by="course_key",
        key=lambda s: s.map(lambda x: (0 if x == DEFAULT_COURSE else 1, x)),
    )

    for _, crow in courses_sorted.iterrows():
        ck = str(crow["course_key"])
        st_c = students_df[students_df["course_key"] == ck].copy()
        as_c = ass_df[ass_df["course_key"] == ck].copy()
        sa_c = sa_df[sa_df["course_key"] == ck].copy()
        vk_c = vle_wk_df[vle_wk_df["course_key"] == ck].copy()
        rk_c = risk_df[risk_df["course_key"] == ck].copy() if risk_df is not None else None

        courses_meta.append(
            {
                "course_key": ck,
                "code_module": str(crow["code_module"]),
                "code_presentation": str(crow["code_presentation"]),
                "display_name": COURSE_DISPLAY_NAMES.get(
                    ck, f"{crow['code_module']} 课程 - {crow['code_presentation']}"
                ),
                "total_students": int(len(st_c)),
                "min_week": int(crow["min_week"]),
                "max_week": int(crow["max_week"]),
                "default_week": DEFAULT_WEEK,
            }
        )

        overview_payload = generate_overview_for_course(
            course_key=ck,
            students_c=st_c,
            ass_c=as_c,
            sa_c=sa_c,
            vle_wk_c=vk_c,
            risk_c=rk_c,
        )
        assert_no_invalid_json_numbers(overview_payload)

        course_out_dir = PUBLIC_DATA_DIR / ck
        course_out_dir.mkdir(parents=True, exist_ok=True)
        out_path = course_out_dir / "overview_trend.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(overview_payload, f, ensure_ascii=False, indent=2)
        print(f"已生成 {out_path.relative_to(PROJECT_ROOT)} (周数={len(overview_payload['weekly_series'])})")

    courses_payload = {
        "default_course": DEFAULT_COURSE if any(c["course_key"] == DEFAULT_COURSE for c in courses_meta) else courses_meta[0]["course_key"],
        "courses": courses_meta,
    }
    assert_no_invalid_json_numbers(courses_payload)

    courses_out = PUBLIC_DATA_DIR / "courses.json"
    with open(courses_out, "w", encoding="utf-8") as f:
        json.dump(courses_payload, f, ensure_ascii=False, indent=2)
    print(f"已生成 {courses_out.relative_to(PROJECT_ROOT)} (班次数={len(courses_meta)})")


if __name__ == "__main__":
    main()

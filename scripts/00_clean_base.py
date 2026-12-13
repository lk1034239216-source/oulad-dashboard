"""OULAD 原始数据统一清洗脚本（成员 A 公共支撑任务）。

严格遵循《data_interface_spec.md》与《team_task_allocation.md》约定：
1. 强制将 id_student 转为字符串类型，防止精度丢失或跨表比对失败。
2. 关联 studentRegistration.csv，剔除 date_unregistration < 0 的开课前无效注销样本。
3. 统一教学周口径：week = clip(floor(date / 7), -2, 35)。
4. 清洗 studentAssessment.csv：缺失 score 填 0 并标记 is_missing = 1，衍生 is_late = (date_submitted > due_date)。
5. 分块流式过滤 450MB+ 的 studentVle.csv，产出标准清洗表及周/资源预聚合表至 data_interim/clean_base/。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data_raw"
CLEAN_DIR = PROJECT_ROOT / "data_interim" / "clean_base"

MIN_WEEK = -2
MAX_WEEK = 35
DEFAULT_COURSES = ["FFF_2014J", "BBB_2014J", "CCC_2014J"]


def calc_week(series: pd.Series) -> pd.Series:
    """将按天计数的 date 映射并截断至 [-2, 35] 教学周。"""
    weeks = np.floor(series.astype(float) / 7.0)
    return np.clip(weeks, MIN_WEEK, MAX_WEEK).astype(int)


def normalize_id_student(series: pd.Series) -> pd.Series:
    """统一将 id_student 转为去空白的字符串（去除潜在 .0 后缀）。"""
    return (
        series.astype(str)
        .str.strip()
        .str.replace(r"\.0$", "", regex=True)
    )


def parse_target_courses(raw_courses: list[str] | None, all_courses: pd.DataFrame) -> list[str]:
    """解析并校验目标 course_key 列表。"""
    available = set(all_courses["course_key"].tolist())
    if not raw_courses:
        targets = DEFAULT_COURSES
    elif len(raw_courses) == 1 and raw_courses[0].upper() == "ALL":
        targets = sorted(available)
    else:
        targets = raw_courses

    missing = [c for c in targets if c not in available]
    if missing:
        raise ValueError(f"以下 course_key 在 courses.csv 中不存在: {missing}")
    return targets


def clean_courses(target_courses: list[str]) -> pd.DataFrame:
    """清洗课程元数据表 courses.csv。"""
    df = pd.read_csv(RAW_DIR / "courses.csv")
    df["course_key"] = df["code_module"].astype(str) + "_" + df["code_presentation"].astype(str)
    df = df[df["course_key"].isin(target_courses)].copy()
    df["min_week"] = MIN_WEEK
    df["max_week"] = MAX_WEEK
    cols = [
        "course_key",
        "code_module",
        "code_presentation",
        "module_presentation_length",
        "min_week",
        "max_week",
    ]
    return df[cols].sort_values("course_key").reset_index(drop=True)


def clean_students(target_courses: list[str]) -> pd.DataFrame:
    """关联 studentInfo 与 studentRegistration，剔除开课前注销样本。"""
    info = pd.read_csv(RAW_DIR / "studentInfo.csv", dtype={"id_student": str})
    reg = pd.read_csv(RAW_DIR / "studentRegistration.csv", dtype={"id_student": str})

    info["id_student"] = normalize_id_student(info["id_student"])
    reg["id_student"] = normalize_id_student(reg["id_student"])

    df = info.merge(
        reg,
        on=["code_module", "code_presentation", "id_student"],
        how="left",
        validate="one_to_one",
    )
    df["course_key"] = df["code_module"].astype(str) + "_" + df["code_presentation"].astype(str)
    df = df[df["course_key"].isin(target_courses)].copy()

    pre_unreg_mask = df["date_unregistration"].notna() & (df["date_unregistration"] < 0)
    removed_count = int(pre_unreg_mask.sum())
    df = df[~pre_unreg_mask].copy()

    df["imd_band"] = df["imd_band"].fillna("Unknown")
    df["date_registration"] = df["date_registration"].fillna(0).astype(int)
    df["is_withdrawn"] = df["date_unregistration"].notna().astype(int)

    unreg_week = pd.Series(pd.NA, index=df.index, dtype="Int64")
    has_unreg = df["date_unregistration"].notna()
    unreg_week.loc[has_unreg] = calc_week(df.loc[has_unreg, "date_unregistration"])
    df["week_unregistration"] = unreg_week

    cols = [
        "course_key",
        "code_module",
        "code_presentation",
        "id_student",
        "gender",
        "region",
        "highest_education",
        "imd_band",
        "age_band",
        "num_of_prev_attempts",
        "studied_credits",
        "disability",
        "final_result",
        "date_registration",
        "date_unregistration",
        "week_unregistration",
        "is_withdrawn",
    ]
    print(f"[students] 过滤前剔除 date_unregistration < 0 样本 {removed_count} 条，保留 {len(df)} 条。")
    return df[cols].sort_values(["course_key", "id_student"]).reset_index(drop=True)


def clean_assessments(courses_df: pd.DataFrame) -> pd.DataFrame:
    """清洗 assessments.csv，补全缺失 Exam 截止日并映射教学周。"""
    df = pd.read_csv(RAW_DIR / "assessments.csv")
    df["course_key"] = df["code_module"].astype(str) + "_" + df["code_presentation"].astype(str)
    df = df.merge(
        courses_df[["course_key", "module_presentation_length"]],
        on="course_key",
        how="inner",
    )

    df["is_date_imputed"] = df["date"].isna().astype(int)
    df["date"] = df["date"].fillna(df["module_presentation_length"]).astype(int)
    df["week"] = calc_week(df["date"])
    df["weight"] = df["weight"].fillna(0.0).astype(float)

    cols = [
        "course_key",
        "code_module",
        "code_presentation",
        "id_assessment",
        "assessment_type",
        "date",
        "week",
        "weight",
        "is_date_imputed",
    ]
    return df[cols].sort_values(["course_key", "date", "id_assessment"]).reset_index(drop=True)


def clean_student_assessments(
    assessments_df: pd.DataFrame,
    students_df: pd.DataFrame,
) -> pd.DataFrame:
    """清洗 studentAssessment.csv：缺考填 0，标记 is_missing 与 is_late。"""
    sa = pd.read_csv(RAW_DIR / "studentAssessment.csv", dtype={"id_student": str})
    sa["id_student"] = normalize_id_student(sa["id_student"])

    ass_meta = assessments_df[
        ["id_assessment", "course_key", "assessment_type", "date", "week", "weight"]
    ].rename(columns={"date": "due_date", "week": "due_week"})

    df = sa.merge(ass_meta, on="id_assessment", how="inner")
    valid_students = students_df[["course_key", "id_student"]].drop_duplicates()
    df = df.merge(valid_students, on=["course_key", "id_student"], how="inner")

    df["is_missing"] = df["score"].isna().astype(int)
    df["score"] = df["score"].fillna(0.0).astype(float)
    df["date_submitted"] = df["date_submitted"].astype(int)
    df["submitted_week"] = calc_week(df["date_submitted"])
    df["is_late"] = (df["date_submitted"] > df["due_date"]).astype(int)
    df["is_banked"] = df["is_banked"].fillna(0).astype(int)

    cols = [
        "course_key",
        "id_assessment",
        "assessment_type",
        "due_date",
        "due_week",
        "weight",
        "id_student",
        "date_submitted",
        "submitted_week",
        "is_banked",
        "score",
        "is_missing",
        "is_late",
    ]
    return df[cols].sort_values(["course_key", "due_date", "id_student"]).reset_index(drop=True)


def clean_vle(target_courses: list[str]) -> pd.DataFrame:
    """清洗 vle.csv 资源字典表。"""
    df = pd.read_csv(RAW_DIR / "vle.csv")
    df["course_key"] = df["code_module"].astype(str) + "_" + df["code_presentation"].astype(str)
    df = df[df["course_key"].isin(target_courses)].copy()
    cols = [
        "course_key",
        "code_module",
        "code_presentation",
        "id_site",
        "activity_type",
        "week_from",
        "week_to",
    ]
    return df[cols].sort_values(["course_key", "id_site"]).reset_index(drop=True)


def clean_student_vle_stream(
    target_courses: list[str],
    students_df: pd.DataFrame,
    vle_df: pd.DataFrame,
    out_dir: Path,
    chunksize: int = 500_000,
) -> tuple[int, pd.DataFrame, pd.DataFrame]:
    """流式清洗 studentVle.csv，同时产出明细表、周聚合表与资源类型聚合表。"""
    target_pairs = {
        tuple(c.split("_", 1))
        for c in target_courses
    }
    valid_student_keys = set(zip(students_df["course_key"], students_df["id_student"]))
    vle_activity_map = vle_df[["course_key", "id_site", "activity_type"]].drop_duplicates()

    detail_path = out_dir / "student_vle_clean.csv"
    if detail_path.exists():
        detail_path.unlink()

    weekly_parts: list[pd.DataFrame] = []
    activity_parts: list[pd.DataFrame] = []
    total_rows = 0
    wrote_header = False

    reader: Iterable[pd.DataFrame] = pd.read_csv(
        RAW_DIR / "studentVle.csv",
        dtype={
            "code_module": str,
            "code_presentation": str,
            "id_student": str,
            "id_site": "int64",
            "date": "int32",
            "sum_click": "int32",
        },
        chunksize=chunksize,
    )

    target_modules = {m for m, _ in target_pairs}
    target_pres = {p for _, p in target_pairs}

    for chunk in reader:
        chunk = chunk[
            chunk["code_module"].isin(target_modules)
            & chunk["code_presentation"].isin(target_pres)
        ]
        if chunk.empty:
            continue

        chunk = chunk.copy()
        chunk["course_key"] = chunk["code_module"] + "_" + chunk["code_presentation"]
        chunk = chunk[chunk["course_key"].isin(target_courses)]
        if chunk.empty:
            continue

        chunk["id_student"] = normalize_id_student(chunk["id_student"])
        valid_mask = [
            key in valid_student_keys
            for key in zip(chunk["course_key"], chunk["id_student"])
        ]
        chunk = chunk[valid_mask]
        if chunk.empty:
            continue

        chunk["week"] = calc_week(chunk["date"])
        chunk = chunk.merge(vle_activity_map, on=["course_key", "id_site"], how="left")
        chunk["activity_type"] = chunk["activity_type"].fillna("unknown")

        out_chunk = chunk[
            ["course_key", "id_student", "id_site", "activity_type", "date", "week", "sum_click"]
        ]
        out_chunk.to_csv(detail_path, mode="a", header=not wrote_header, index=False)
        wrote_header = True
        total_rows += len(out_chunk)

        wk_agg = (
            out_chunk.groupby(["course_key", "week", "id_student"], as_index=False)
            .agg(
                weekly_clicks=("sum_click", "sum"),
                active_days=("date", "nunique"),
                last_active_date=("date", "max"),
            )
        )
        weekly_parts.append(wk_agg)

        act_agg = (
            out_chunk.groupby(["course_key", "id_student", "activity_type"], as_index=False)
            .agg(total_clicks=("sum_click", "sum"))
        )
        activity_parts.append(act_agg)

    if weekly_parts:
        weekly_df = (
            pd.concat(weekly_parts, ignore_index=True)
            .groupby(["course_key", "week", "id_student"], as_index=False)
            .agg(
                weekly_clicks=("weekly_clicks", "sum"),
                active_days=("active_days", "sum"),
                last_active_date=("last_active_date", "max"),
            )
            .sort_values(["course_key", "week", "id_student"])
            .reset_index(drop=True)
        )
    else:
        weekly_df = pd.DataFrame(
            columns=["course_key", "week", "id_student", "weekly_clicks", "active_days", "last_active_date"]
        )

    if activity_parts:
        activity_df = (
            pd.concat(activity_parts, ignore_index=True)
            .groupby(["course_key", "id_student", "activity_type"], as_index=False)
            .agg(total_clicks=("total_clicks", "sum"))
            .sort_values(["course_key", "id_student", "activity_type"])
            .reset_index(drop=True)
        )
    else:
        activity_df = pd.DataFrame(
            columns=["course_key", "id_student", "activity_type", "total_clicks"]
        )

    return total_rows, weekly_df, activity_df


def run(target_courses_arg: list[str] | None) -> None:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)

    all_courses_raw = pd.read_csv(RAW_DIR / "courses.csv")
    all_courses_raw["course_key"] = (
        all_courses_raw["code_module"].astype(str) + "_" + all_courses_raw["code_presentation"].astype(str)
    )
    target_courses = parse_target_courses(target_courses_arg, all_courses_raw)
    print(f"目标清洗班次: {target_courses}")

    courses_df = clean_courses(target_courses)
    students_df = clean_students(target_courses)
    assessments_df = clean_assessments(courses_df)
    sa_df = clean_student_assessments(assessments_df, students_df)
    vle_df = clean_vle(target_courses)

    courses_df.to_csv(CLEAN_DIR / "courses_clean.csv", index=False)
    students_df.to_csv(CLEAN_DIR / "students_clean.csv", index=False)
    assessments_df.to_csv(CLEAN_DIR / "assessments_clean.csv", index=False)
    sa_df.to_csv(CLEAN_DIR / "student_assessment_clean.csv", index=False)
    vle_df.to_csv(CLEAN_DIR / "vle_clean.csv", index=False)

    vle_rows, weekly_df, activity_df = clean_student_vle_stream(
        target_courses=target_courses,
        students_df=students_df,
        vle_df=vle_df,
        out_dir=CLEAN_DIR,
    )
    weekly_df.to_csv(CLEAN_DIR / "student_vle_weekly.csv", index=False)
    activity_df.to_csv(CLEAN_DIR / "student_vle_activity.csv", index=False)

    manifest = {
        "target_courses": target_courses,
        "week_range": [MIN_WEEK, MAX_WEEK],
        "row_counts": {
            "courses_clean": int(len(courses_df)),
            "students_clean": int(len(students_df)),
            "assessments_clean": int(len(assessments_df)),
            "student_assessment_clean": int(len(sa_df)),
            "vle_clean": int(len(vle_df)),
            "student_vle_clean": int(vle_rows),
            "student_vle_weekly": int(len(weekly_df)),
            "student_vle_activity": int(len(activity_df)),
        },
        "course_student_counts": {
            ck: int(cnt)
            for ck, cnt in students_df["course_key"].value_counts().sort_index().items()
        },
    }
    with open(CLEAN_DIR / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print("清洗完成，产出汇总:")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="清洗 OULAD 原始数据至 data_interim/clean_base/")
    parser.add_argument(
        "--courses",
        nargs="+",
        default=None,
        help="要清洗的课程班次列表（如 FFF_2014J BBB_2014J），传入 ALL 表示全部 22 个班次",
    )
    args = parser.parse_args()
    run(args.courses)


if __name__ == "__main__":
    main()

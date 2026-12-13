"""
scripts/03_gen_behavior_scatter.py  —— 成员 C · 四象限散点图数据生成

产出：public/data/{course_key}/behavior_scatter.json
口径：data_interface_spec.md 接口 3 + 第四节（统一中间底座表 / 风险评分唯一口径）

用法：
    python scripts/03_gen_behavior_scatter.py                        # 只跑 FFF_2014J
    python scripts/03_gen_behavior_scatter.py --course ALL           # 跑 courses.json 里的全部班次
    python scripts/03_gen_behavior_scatter.py --course BBB_2014J
    python scripts/03_gen_behavior_scatter.py --step 3 --max-mb 2.0

数据来源优先级：
    1) data_interim/clean_base/*.csv                 —— 成员 A 的扁平底座（00_clean_base.py 产出）
    2) data_raw/                                     —— 底座未就绪时的兜底，按 A 的清洗规则现场复现
风险等级来源优先级：
    1) data_interim/risk_weekly.csv                  —— 成员 D 的唯一风险表（04_gen_risk_profile.py 产出）
    2) 脚本内置公式                                   —— 按 spec 第 314 行的 Risk 公式复现

两条数据源最终都归一化成同一套内部契约（见 load_dataset 的返回值说明），
build_snapshots 只认这套契约，因此换源不会影响任何计算口径。
"""

import argparse
import bisect
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data_raw"
INTERIM = ROOT / "data_interim"
CLEAN = INTERIM / "clean_base"
OUT_ROOT = ROOT / "public" / "data"

WEEK_MIN, WEEK_MAX = -2, 35
ALL_WEEKS = list(range(WEEK_MIN, WEEK_MAX + 1))

VALID_LEVELS = {"high", "medium", "low"}

QUADRANT = {
    (True, True): "Q1_标杆",     # 高投入 高分
    (False, True): "Q2_高潜",    # 低投入 高分
    (False, False): "Q3_高危",   # 低投入 低分
    (True, False): "Q4_低效",    # 高投入 低分
}


def log(msg):
    print(msg, flush=True)


def course_parts(course_key):
    module, presentation = course_key.split("_", 1)
    return module, presentation


def to_week(dates):
    """统一教学周口径：week = clip(floor(date / 7), -2, 35)。"""
    return np.clip(np.floor_divide(np.asarray(dates, dtype=np.float64), 7), WEEK_MIN, WEEK_MAX)


# ---------------------------------------------------------------------------
# 数据源 1：成员 A 的 clean_base（扁平 CSV，00_clean_base.py 产出）
# ---------------------------------------------------------------------------
def load_from_clean_base(course_key):
    """
    从 data_interim/clean_base/ 读取并归一化。

    A 的产出是**扁平的 CSV**（不是按班次分目录、也不是 parquet），因此这里按
    course_key 列过滤。缺任何一张必需表就返回 None，交给 raw 兜底。
    """
    need = ["students_clean", "assessments_clean", "student_assessment_clean", "student_vle_weekly"]
    if not all((CLEAN / f"{n}.csv").is_file() for n in need):
        return None

    students = pd.read_csv(CLEAN / "students_clean.csv", dtype={"id_student": str})
    students = students[students.course_key == course_key]
    if students.empty:
        return None

    # 退课周：优先用 date_unregistration 现算，缺失记 inf（= 全程在读）
    unreg = students["date_unregistration"]
    unreg_week = np.where(
        unreg.notna(), np.floor_divide(unreg.fillna(0).astype(float), 7), np.inf
    )

    weekly = pd.read_csv(CLEAN / "student_vle_weekly.csv", dtype={"id_student": str})
    weekly = weekly[weekly.course_key == course_key][
        ["id_student", "week", "weekly_clicks", "last_active_date"]
    ].rename(columns={"weekly_clicks": "clicks"})

    assess = pd.read_csv(CLEAN / "assessments_clean.csv")
    assess = assess[assess.course_key == course_key][["id_assessment", "date", "weight"]]

    sa = pd.read_csv(CLEAN / "student_assessment_clean.csv", dtype={"id_student": str})
    sa = sa[sa.course_key == course_key]
    # A 把"缺考"拆成 is_missing 与 is_late 两个标记，本图的"逾期缺交率"要合并两者
    sa = pd.DataFrame(
        {
            "id_student": sa["id_student"],
            "id_assessment": sa["id_assessment"].astype("int64"),
            "score": sa["score"].astype(float).fillna(0.0),
            "late": ((sa["is_late"].fillna(0) != 0) | (sa["is_missing"].fillna(0) != 0)).astype(int),
        }
    )

    log("[source] 使用成员 A 的 clean_base（%d 名学生）" % len(students))
    return _pack(students, unreg_week, weekly, assess, sa)


# ---------------------------------------------------------------------------
# 数据源 2：data_raw 兜底（按 A 的清洗规则现场复现）
# ---------------------------------------------------------------------------
def load_from_raw(course_key):
    """按 A 的清洗规则从原始 CSV 现场聚合出同一套内部契约。"""
    module, presentation = course_parts(course_key)

    info = pd.read_csv(RAW / "studentInfo.csv", dtype={"id_student": str})
    info = info[(info.code_module == module) & (info.code_presentation == presentation)].copy()

    reg = pd.read_csv(RAW / "studentRegistration.csv", dtype={"id_student": str})
    reg = reg[(reg.code_module == module) & (reg.code_presentation == presentation)].copy()

    # 剔除开课前注销（date_unregistration < 0）的无效样本
    bad = set(reg.loc[reg.date_unregistration.notna() & (reg.date_unregistration < 0), "id_student"])
    if bad:
        info = info[~info.id_student.isin(bad)].copy()
        reg = reg[~reg.id_student.isin(bad)].copy()

    students = info.merge(
        reg[["id_student", "date_unregistration"]], on="id_student", how="left"
    )
    unreg = students["date_unregistration"]
    unreg_week = np.where(
        unreg.notna(), np.floor_divide(unreg.fillna(0).astype(float), 7), np.inf
    )

    assessments = pd.read_csv(RAW / "assessments.csv")
    assessments = assessments[
        (assessments.code_module == module) & (assessments.code_presentation == presentation)
    ].copy()
    # Exam 截止日常为空：A 的处理是用课程长度补齐，这里必须保持一致，否则该考核点会被判为"未到期"
    length = int(
        pd.read_csv(RAW / "courses.csv")
        .loc[
            lambda d: (d.code_module == module) & (d.code_presentation == presentation),
            "module_presentation_length",
        ]
        .iloc[0]
    )
    assessments["date"] = assessments["date"].fillna(length).astype(float)
    assessments["weight"] = assessments["weight"].fillna(0.0).astype(float)
    assess = assessments[["id_assessment", "date", "weight"]]

    sa = pd.read_csv(RAW / "studentAssessment.csv", dtype={"id_student": str, "score": "float64"})
    sa = sa[sa.id_assessment.isin(set(assess.id_assessment))].copy()
    sa = sa.merge(assessments[["id_assessment", "date"]].rename(columns={"date": "due_date"}),
                  on="id_assessment", how="inner")
    # 未交（date_submitted 为空）或晚于截止日都算逾期缺交
    late = (sa.date_submitted.isna() | (sa.date_submitted > sa.due_date)).astype(int)
    sa = pd.DataFrame(
        {
            "id_student": sa["id_student"],
            "id_assessment": sa["id_assessment"].astype("int64"),
            "score": sa["score"].fillna(0.0).astype(float),
            "late": late,
        }
    )
    sa = sa[sa.id_student.isin(set(info.id_student))]

    parts = []
    for chunk in pd.read_csv(
        RAW / "studentVle.csv",
        usecols=["code_module", "code_presentation", "id_student", "date", "sum_click"],
        dtype={
            "code_module": "category",
            "code_presentation": "category",
            "id_student": "int64",
            "date": "int32",
            "sum_click": "int32",
        },
        chunksize=2_000_000,
    ):
        hit = (chunk.code_module.astype(str) == module) & (
            chunk.code_presentation.astype(str) == presentation
        )
        if hit.any():
            parts.append(chunk.loc[hit, ["id_student", "date", "sum_click"]])
    if not parts:
        raise SystemExit(
            "[error] data_raw/studentVle.csv 里没有 %s 的记录，请确认课程代码与 presentation" % course_key
        )
    vle = pd.concat(parts, ignore_index=True)
    vle["id_student"] = vle["id_student"].astype(str)
    vle["week"] = to_week(vle["date"])

    # 与 A 的 student_vle_weekly 同构：按 (学生, 周) 聚合出点击量与该周最后活跃日
    weekly = (
        vle.groupby(["id_student", "week"], as_index=False)
        .agg(clicks=("sum_click", "sum"), last_active_date=("date", "max"))
    )

    log("[source] clean_base 未就绪，按清洗规则从 data_raw 构建（course=%s）" % course_key)
    return _pack(students, unreg_week, weekly, assess, sa)


def _pack(students, unreg_week, weekly, assess, sa):
    """把各源统一成内部契约（build_snapshots 唯一认的结构）。"""
    students = (
        students[["id_student", "final_result"]]
        .drop_duplicates("id_student")
        .sort_values("id_student")
        .reset_index(drop=True)
    )
    unreg_week = np.asarray(unreg_week, dtype=np.float64)
    # unreg_week 需与排序后的 students 对齐
    if len(unreg_week) == len(students):
        align = pd.DataFrame({"id_student": students["id_student"], "u": unreg_week})
        align = align.drop_duplicates("id_student").set_index("id_student")
        unreg_week = align.loc[students["id_student"], "u"].to_numpy(dtype=np.float64)
    else:
        raise SystemExit("[error] unreg_week 与 students 长度不一致，数据源可能重复")

    weekly = weekly.copy()
    weekly["id_student"] = weekly["id_student"].astype(str)
    weekly["week"] = weekly["week"].astype(int)
    weekly["clicks"] = weekly["clicks"].astype(np.int64)

    assess = assess.copy()
    assess["id_assessment"] = assess["id_assessment"].astype("int64")
    assess["date"] = assess["date"].astype(float)
    assess["weight"] = assess["weight"].astype(float)
    assess = assess.drop_duplicates("id_assessment").reset_index(drop=True)

    sa = sa.copy()
    sa["id_student"] = sa["id_student"].astype(str)
    sa["id_assessment"] = sa["id_assessment"].astype("int64")

    return {
        "students": students,
        "unreg_week": unreg_week,
        "weekly": weekly,
        "assess": assess,
        "sa": sa,
    }


def load_dataset(course_key):
    ds = load_from_clean_base(course_key)
    if ds is None:
        ds = load_from_raw(course_key)
    return ds


# ---------------------------------------------------------------------------
# 成员 D 的风险表
# ---------------------------------------------------------------------------
def load_risk_table(course_key):
    """读成员 D 的 risk_weekly.csv；不存在或该课程无合法记录则返回 None。"""
    for path in (INTERIM / "risk_weekly.csv", CLEAN / "risk_weekly.csv"):
        if not path.is_file():
            continue
        df = pd.read_csv(path, dtype={"id_student": str})
        need = {"course_key", "week", "id_student", "risk_level"}
        if not need.issubset(df.columns):
            log("[risk] %s 缺少必需列 %s，忽略" % (path.name, need - set(df.columns)))
            continue
        df = df[df.course_key == course_key]
        if "risk_level" in df.columns:
            df["risk_level"] = df["risk_level"].astype(str).str.strip().str.lower()
            df = df[df.risk_level.isin(VALID_LEVELS)]
        if df.empty:
            log("[risk] %s 里没有 %s 的合法记录，回退内置公式" % (path.name, course_key))
            continue
        log("[risk] 使用成员 D 的 risk_weekly.csv（%s，%d 行）" % (course_key, len(df)))
        return df
    return None


# ---------------------------------------------------------------------------
# 快照构建
# ---------------------------------------------------------------------------
def build_snapshots(course_key, ds, step, risk_df):
    students = ds["students"]
    student_ids = students["id_student"].to_numpy()
    unreg_week = ds["unreg_week"]
    weekly = ds["weekly"]
    assess = ds["assess"]
    sa = ds["sa"]

    idx_of = {sid: i for i, sid in enumerate(student_ids)}
    n = len(student_ids)

    # 累计点击：学生 × 周 的点击矩阵沿周累加
    click_frame = (
        weekly.pivot_table(index="id_student", columns="week", values="clicks",
                           aggfunc="sum", fill_value=0)
        .reindex(columns=ALL_WEEKS, fill_value=0)
        .fillna(0)
        .reindex(student_ids, fill_value=0)
    )
    cum_values = click_frame.cumsum(axis=1).to_numpy(dtype=np.int64)

    # 截至某周的最后活跃日：按周 cummax，等价于"该周及之前最后一次点击的日期"
    la_frame = (
        weekly.pivot_table(index="id_student", columns="week", values="last_active_date",
                           aggfunc="max")
        .reindex(columns=ALL_WEEKS)
        .reindex(student_ids)
    )
    la_cum = la_frame.cummax(axis=1).to_numpy(dtype=np.float64)

    # 作业矩阵：学生 × 考核点（分数 / 逾期缺交标记 / 截止日 / 权重）
    assess_ids = assess["id_assessment"].to_numpy()
    a_idx = {aid: i for i, aid in enumerate(assess_ids)}
    deadline = assess["date"].to_numpy(dtype=np.float64)
    weight = assess["weight"].to_numpy(dtype=np.float64)
    deadline_week = to_week(np.nan_to_num(deadline, nan=0.0))

    scores = np.zeros((n, len(assess_ids)), dtype=np.float64)
    late = np.ones((n, len(assess_ids)), dtype=np.float64)  # 默认缺交
    for row in sa.itertuples(index=False):
        r = idx_of.get(row.id_student)
        c = a_idx.get(row.id_assessment)
        if r is None or c is None:
            continue
        scores[r, c] = min(max(float(row.score), 0.0), 100.0)
        late[r, c] = 1.0 if row.late else 0.0

    risk_lookup = {}
    if risk_df is not None:
        for row in risk_df.itertuples(index=False):
            risk_lookup[(row.week, row.id_student)] = row.risk_level
    risk_hits = 0

    valid_assess = ~np.isnan(deadline)
    weeks = list(range(0, WEEK_MAX + 1, step))
    snapshots, skipped = {}, []

    for w in weeks:
        enrolled = unreg_week > w
        if not enrolled.any():
            continue

        # 尚无作业截止的周不产出快照：此时全员成绩为 0，四象限会全部误判为"标杆/高潜"
        due = valid_assess & (deadline_week <= w)
        if not due.any():
            skipped.append(w)
            continue

        wsum = float(weight[due].sum())
        if wsum > 0:
            score_vec = (scores[:, due] * weight[due]).sum(axis=1) / wsum
        else:
            # 权重全为 0 的极端班次退化为简单平均，避免整周成绩判成 0
            score_vec = scores[:, due].mean(axis=1)
        late_vec = late[:, due].mean(axis=1)

        col = ALL_WEEKS.index(w)
        clicks_vec = cum_values[:, col]
        week_end = (w + 1) * 7 - 1

        last_la = la_cum[:, col]
        inactive_days = np.where(np.isnan(last_la), 28.0, np.clip(week_end - last_la, 0, 28))

        keep = np.where(enrolled)[0]
        clicks_k = clicks_vec[keep]
        score_k = np.round(score_vec[keep], 1)
        late_k = np.round(late_vec[keep], 2)
        inactive_k = inactive_days[keep]

        ref_median = float(np.median(clicks_k)) if len(clicks_k) else 0.0
        ref_avg = float(np.round(score_k.mean(), 1)) if len(score_k) else 0.0

        # 风险：优先 D 的表，缺失或取值非法则按 spec 第 314 行公式复现
        risk_levels = []
        for j, i in enumerate(keep):
            sid = student_ids[i]
            lvl = risk_lookup.get((w, sid))
            if lvl in VALID_LEVELS:
                risk_hits += 1
            else:
                risk = (
                    0.4 * (1.0 - score_k[j] / 100.0)
                    + 0.35 * min(inactive_k[j] / 28.0, 1.0)
                    + 0.25 * float(late_k[j])
                )
                lvl = "high" if risk > 0.6 else ("medium" if risk >= 0.3 else "low")
            risk_levels.append(lvl)

        rows = []
        for j, i in enumerate(keep):
            hi_click = clicks_k[j] >= ref_median
            hi_score = score_k[j] >= ref_avg
            rows.append(
                {
                    "id": str(student_ids[i]),
                    "clicks": int(clicks_k[j]),
                    "score": float(score_k[j]),
                    "late_rate": float(late_k[j]),
                    "risk_level": risk_levels[j],
                    "quadrant": QUADRANT[(bool(hi_click), bool(hi_score))],
                }
            )
        rows.sort(key=lambda r: r["id"])
        snapshots[str(w)] = {
            # 中位数保留完整精度：判定用 12.5 就必须在图上画在 12.5，不能用 int() 截成 12
            "ref_lines": {"median_clicks": round(ref_median, 1), "avg_score": ref_avg},
            "students": rows,
        }

    meta = {
        "week_step": step,
        "weeks": [int(k) for k in snapshots.keys()],
        "weeks_skipped_no_score": skipped,
        "student_total": int(n),
        "risk_source": "risk_weekly.csv(D)" if risk_hits else "builtin-spec-formula",
        "ref_line_rule": "clicks>=median & score>=avg 分四象限；每周边界独立计算",
    }
    return snapshots, meta


def dumps(payload):
    return json.dumps(payload, ensure_ascii=False, indent=None, separators=(",", ":"))


def resolve_courses(arg):
    if arg.upper() != "ALL":
        return [arg]
    meta = OUT_ROOT / "courses.json"
    if not meta.is_file():
        raise SystemExit("[error] public/data/courses.json 不存在，无法使用 --course ALL")
    data = json.loads(meta.read_text(encoding="utf-8"))
    keys = [c["course_key"] for c in data.get("courses", [])]
    if not keys:
        raise SystemExit("[error] courses.json 里没有 courses 列表")
    return keys


def build_one(course_key, ds, risk_df, step_arg, max_mb):
    """对单个班次生成并落盘，返回 (路径, 字节数, step, meta)。"""
    step = max(1, step_arg)
    limit = int(max_mb * 1024 * 1024)
    while True:
        snapshots, meta = build_snapshots(course_key, ds, step, risk_df)
        payload = {
            "course_key": course_key,
            "generator": "scripts/03_gen_behavior_scatter.py",
            "meta": meta,
            "snapshots": snapshots,
        }
        text = dumps(payload)
        size = len(text.encode("utf-8"))
        if size <= limit:
            break
        if step >= 8:
            log("[size] 警告：step 已到 %d 仍为 %.2f MB，超过 %.2f MB 上限，请人工确认"
                % (step, size / 1024 / 1024, max_mb))
            break
        log("[size] step=%d 输出 %.2f MB 超过 %.2f MB，步长放大到 %d 重算"
            % (step, size / 1024 / 1024, max_mb, step + 1))
        step += 1

    out_dir = OUT_ROOT / course_key
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "behavior_scatter.json"
    out_path.write_text(text, encoding="utf-8")
    return out_path, size, step, meta, snapshots


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--course", default="FFF_2014J", help="班次 key，或 ALL 表示 courses.json 全部班次")
    ap.add_argument("--step", type=int, default=3, help="教学周采样步长，默认 3（与 README 交付口径一致）")
    ap.add_argument("--max-mb", type=float, default=2.0, help="单份 JSON 体积上限(MB)，超限自动放大步长")
    args = ap.parse_args()

    courses = resolve_courses(args.course)
    log("[plan] 目标班次: %s" % ", ".join(courses))

    for course_key in courses:
        ds = load_dataset(course_key)
        risk_df = load_risk_table(course_key)
        out_path, size, step, meta, snapshots = build_one(
            course_key, ds, risk_df, args.step, args.max_mb
        )

        log("[out] %s" % out_path.relative_to(ROOT))
        log("[out] %.2f MB, 周步长=%d, 快照数=%d, 学生数=%d"
            % (size / 1024 / 1024, step, len(snapshots), meta["student_total"]))
        log("[out] 风险来源: %s" % meta["risk_source"])

        for w in meta["weeks"][:4]:
            snap = snapshots.get(str(w))
            if not snap:
                continue
            q = {}
            for s in snap["students"]:
                q[s["quadrant"]] = q.get(s["quadrant"], 0) + 1
            log("   week %3d 在读数 %5d  中位数点击 %7.1f  均分 %6.1f  %s"
                % (w, len(snap["students"]), snap["ref_lines"]["median_clicks"],
                   snap["ref_lines"]["avg_score"], q))

        bad = [k for k, v in snapshots.items() if any(
            (s["score"] != s["score"]) or (s["late_rate"] != s["late_rate"]) for s in v["students"])]
        log("[check] NaN 检查: %s\n" % ("通过" if not bad else ("异常周 " + ",".join(bad))))


if __name__ == "__main__":
    sys.exit(main())

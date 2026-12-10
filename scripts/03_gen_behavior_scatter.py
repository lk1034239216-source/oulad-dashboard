"""
scripts/03_gen_behavior_scatter.py  —— 成员 C · 四象限散点图数据生成

产出：public/data/{course_key}/behavior_scatter.json
口径：data_interface_spec.md 接口 3 + 第四节（统一中间底座表 / 风险评分唯一口径）

用法：
    python scripts/03_gen_behavior_scatter.py
    python scripts/03_gen_behavior_scatter.py --course FFF_2014J --step 2
    python scripts/03_gen_behavior_scatter.py --max-mb 2.0

数据来源优先级：
    1) data_interim/clean_base/{course_key}/  —— 成员 A 产出的统一底座（就绪后自动切换）
    2) data_raw/                              —— 底座未就绪时的兜底，按 A 的清洗规则现场复现
风险等级来源优先级：
    1) data_interim/risk_weekly.csv            —— 成员 D 的唯一风险表（就绪后自动切换）
    2) 脚本内置公式                             —— 按 spec 第 314 行的 Risk 公式复现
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
OUT_ROOT = ROOT / "public" / "data"

WEEK_MIN, WEEK_MAX = -2, 35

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


def normalize_keys(tables):
    """统一主外键类型：id_student 全转字符串、id_assessment 全转 int64。

    A 的 clean_base 里 parquet 的 id_student 常是 int64，而 studentInfo 被转成了 str；
    两边不一致时 reindex / idx_of 会大面积匹配失败，点击和成绩会静默变成 0。
    """
    for name, df in tables.items():
        if not isinstance(df, pd.DataFrame):
            continue
        if "id_student" in df.columns:
            tables[name] = df.assign(id_student=df["id_student"].astype(str))
        if "id_assessment" in df.columns:
            tables[name] = tables[name].assign(
                id_assessment=tables[name]["id_assessment"].astype("int64")
            )
    return tables


def read_clean_base(course_key):
    """读成员 A 的底座表；目录不存在或缺表时返回 None。"""
    base = INTERIM / "clean_base" / course_key
    if not base.is_dir():
        return None
    wanted = ["studentInfo", "studentVle", "studentAssessment", "assessments", "studentRegistration"]
    tables = {}
    for name in wanted:
        for suffix in (".parquet", ".csv"):
            path = base / (name + suffix)
            if path.is_file():
                if suffix == ".parquet":
                    tables[name] = pd.read_parquet(path)
                else:
                    tables[name] = pd.read_csv(
                        path,
                        dtype={"id_student": str, "id_assessment": "Int64"},
                    )
                break
        if name not in tables:
            return None
    log("[source] 使用成员 A 的 clean_base: %s" % base)
    return normalize_keys(tables)


def read_raw(course_key):
    """按 A 的清洗规则从原始 CSV 现场构建底座（兜底路径）。"""
    module, presentation = course_parts(course_key)

    courses = pd.read_csv(RAW / "courses.csv")
    length = int(
        courses.loc[
            (courses.code_module == module) & (courses.code_presentation == presentation),
            "module_presentation_length",
        ].iloc[0]
    )

    info = pd.read_csv(RAW / "studentInfo.csv", dtype={"id_student": str})
    info = info[(info.code_module == module) & (info.code_presentation == presentation)].copy()

    reg = pd.read_csv(RAW / "studentRegistration.csv", dtype={"id_student": str})
    reg = reg[(reg.code_module == module) & (reg.code_presentation == presentation)].copy()

    # 剔除开课前注销（date_unregistration < 0）的无效样本
    bad = reg.loc[reg.date_unregistration.notna() & (reg.date_unregistration < 0), "id_student"]
    if len(bad):
        info = info[~info.id_student.isin(set(bad))].copy()
        reg = reg[~reg.id_student.isin(set(bad))].copy()

    assessments = pd.read_csv(RAW / "assessments.csv")
    assessments = assessments[
        (assessments.code_module == module) & (assessments.code_presentation == presentation)
    ].copy()

    sa = pd.read_csv(
        RAW / "studentAssessment.csv",
        dtype={"id_student": str, "score": "float64"},
    )
    sa = sa[sa.id_assessment.isin(set(assessments.id_assessment))].copy()
    sa = sa[sa.id_student.isin(set(info.id_student))].copy()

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

    # 统一教学周口径：week = floor(date / 7)，截断至 [-2, 35]
    vle["week"] = np.clip(np.floor_divide(vle.date, 7), WEEK_MIN, WEEK_MAX)

    log("[source] clean_base 未就绪，按清洗规则从 data_raw 构建（course=%s, 长度=%d 天）" % (course_key, length))
    return {
        "studentInfo": info,
        "studentVle": vle,
        "studentAssessment": sa,
        "assessments": assessments,
        "studentRegistration": reg,
        "_course_length": length,
    }


def load_risk_table(course_key):
    """读成员 D 的 risk_weekly.csv；不存在或该课程无记录则返回 None。"""
    for path in (INTERIM / "risk_weekly.csv", INTERIM / "clean_base" / "risk_weekly.csv"):
        if path.is_file():
            df = pd.read_csv(path, dtype={"id_student": str})
            need = {"course_key", "week", "id_student", "risk_level"}
            if need.issubset(df.columns):
                df = df[df.course_key == course_key]
                df["risk_level"] = df["risk_level"].astype(str).str.strip().str.lower()
                df = df[df.risk_level.isin(VALID_LEVELS)]
                if df.empty:
                    log("[risk] %s 里没有 %s 的合法 risk_level，回退内置公式" % (path.name, course_key))
                    continue
                log("[risk] 使用成员 D 的 risk_weekly.csv（%d 行）" % len(df))
                return df
            log("[risk] %s 缺少必需列 %s，忽略" % (path.name, need - set(df.columns)))
    return None


def build_snapshots(course_key, tables, step, risk_df):
    info = tables["studentInfo"]
    vle = tables["studentVle"]
    sa = tables["studentAssessment"]
    assessments = tables["assessments"]
    reg = tables["studentRegistration"]

    students = info[["id_student", "final_result"]].drop_duplicates("id_student").reset_index(drop=True)
    student_ids = students.id_student.to_numpy()
    idx_of = {sid: i for i, sid in enumerate(student_ids)}
    n = len(student_ids)

    # 累计点击：按 (学生, 周) 聚合后沿周累加
    weekly = vle.groupby(["id_student", "week"], sort=False)["sum_click"].sum()
    cum_frame = (
        weekly.unstack(fill_value=0)
        .reindex(columns=range(WEEK_MIN, WEEK_MAX + 1), fill_value=0)
        .fillna(0)
        .sort_index()
    )
    cum_frame = cum_frame.cumsum(axis=1)
    cum_frame = cum_frame.reindex(student_ids, fill_value=0)
    cum_weeks = list(cum_frame.columns)
    cum_values = cum_frame.to_numpy(dtype=np.int64)

    # 每周活跃末次日期：用于连续未登录天数
    last_dates = {}
    order = vle.sort_values("date")
    for sid, dates in order.groupby("id_student", sort=False)["date"].apply(np.asarray).items():
        last_dates[sid] = dates

    # 作业矩阵：学生 × 考核点（分数 / 迟交标记 / 截止日 / 权重）
    assess = assessments[["id_assessment", "date", "weight", "assessment_type"]].copy()
    assess_ids = assess.id_assessment.to_numpy()
    a_idx = {aid: i for i, aid in enumerate(assess_ids)}
    deadline = assess.date.to_numpy(dtype=np.float64)
    weight = assess.weight.to_numpy(dtype=np.float64)
    deadline_week = np.clip(np.floor_divide(np.nan_to_num(deadline, nan=0.0), 7), WEEK_MIN, WEEK_MAX)

    scores = np.zeros((n, len(assess_ids)), dtype=np.float64)
    late = np.ones((n, len(assess_ids)), dtype=np.float64)  # 默认缺交
    for row in sa.itertuples(index=False):
        r = idx_of.get(row.id_student)
        c = a_idx.get(row.id_assessment)
        if r is None or c is None:
            continue
        score = 0.0 if pd.isna(row.score) else float(row.score)
        scores[r, c] = min(max(score, 0.0), 100.0)
        late[r, c] = 1.0 if (pd.isna(row.date_submitted) or row.date_submitted > deadline[c]) else 0.0

    # 在读判定
    reg_map = {}
    for row in reg.itertuples(index=False):
        d = row.date_unregistration
        reg_map[row.id_student] = np.inf if pd.isna(d) else math.floor(d / 7)
    unreg_week = np.array([reg_map.get(sid, np.inf) for sid in student_ids])

    # 风险等级
    risk_lookup = {}
    if risk_df is not None:
        for row in risk_df.itertuples(index=False):
            risk_lookup[(row.week, row.id_student)] = row.risk_level
    risk_hits = 0

    valid_assess = ~np.isnan(deadline)

    weeks = list(range(0, WEEK_MAX + 1, step))
    snapshots = {}
    skipped = []
    for w in weeks:
        enrolled = unreg_week > w
        if not enrolled.any():
            continue

        # 尚无作业截止的周不产出快照：此时全员成绩为 0，四象限会全部误判为“标杆/高潜”
        due = valid_assess & (deadline_week <= w)
        if not due.any():
            skipped.append(w)
            continue

        wsum = weight[due].sum()
        if wsum > 0:
            score_vec = (scores[:, due] * weight[due]).sum(axis=1) / wsum
        else:
            score_vec = np.zeros(n)
        late_vec = late[:, due].mean(axis=1)

        col = cum_weeks.index(w)
        clicks_vec = cum_values[:, col]
        week_end = (w + 1) * 7 - 1

        inactive_days = np.zeros(n)
        for i, sid in enumerate(student_ids):
            arr = last_dates.get(sid)
            if arr is None or len(arr) == 0:
                inactive_days[i] = 28.0
                continue
            pos = bisect.bisect_right(arr, week_end)
            if pos == 0:
                inactive_days[i] = 28.0
            else:
                inactive_days[i] = float(week_end - arr[pos - 1])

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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--course", default="FFF_2014J")
    ap.add_argument("--step", type=int, default=3, help="教学周采样步长，默认 3（与 README 交付口径一致）")
    ap.add_argument("--max-mb", type=float, default=2.0, help="单份 JSON 体积上限(MB)，超限自动放大步长")
    args = ap.parse_args()

    course_key = args.course
    tables = read_clean_base(course_key)
    if tables is None:
        tables = read_raw(course_key)
    tables = normalize_keys(tables)

    risk_df = load_risk_table(course_key)

    step = max(1, args.step)
    limit = int(args.max_mb * 1024 * 1024)
    while True:
        snapshots, meta = build_snapshots(course_key, tables, step, risk_df)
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
            log("[size] 警告：step 已到 %d 仍为 %.2f MB，超过 %.2f MB 上限，请人工确认是否可接受"
                % (step, size / 1024 / 1024, args.max_mb))
            break
        log("[size] step=%d 输出 %.2f MB 超过 %.2f MB，步长放大到 %d 重算"
            % (step, size / 1024 / 1024, args.max_mb, step + 1))
        step += 1

    out_dir = OUT_ROOT / course_key
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "behavior_scatter.json"
    out_path.write_text(text, encoding="utf-8")

    log("[out] %s" % out_path.relative_to(ROOT))
    log("[out] %.2f MB, 周步长=%d, 快照数=%d, 学生数=%d"
        % (size / 1024 / 1024, step, len(snapshots), meta["student_total"]))
    log("[out] 风险来源: %s" % meta["risk_source"])

    for w in meta["weeks"][:6]:
        snap = snapshots.get(str(w))
        if snap:
            q = {}
            for s in snap["students"]:
                q[s["quadrant"]] = q.get(s["quadrant"], 0) + 1
            log("   week %3d 在读数 %5d  中位数点击 %7.1f  均分 %6.1f  %s"
                % (w, len(snap["students"]), snap["ref_lines"]["median_clicks"],
                   snap["ref_lines"]["avg_score"], q))

    bad = [k for k, v in snapshots.items() if any(
        (s["score"] != s["score"]) or (s["late_rate"] != s["late_rate"]) for s in v["students"])]
    log("[check] NaN 检查: %s" % ("通过" if not bad else ("异常周 " + ",".join(bad))))


if __name__ == "__main__":
    sys.exit(main())
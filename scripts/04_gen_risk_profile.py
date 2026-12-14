#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
scripts/04_gen_risk_profile.py
=================================================================================
成员 D 专项脚本：高危预警建模与个体短板画像（全组唯一风险口径）

功能
---------------------------------------------------------------------------------
1. 按教学周计算每位在读学生的综合风险指数 Risk 与 risk_level（high/medium/low）；
2. 计算 [学习出勤, 测评得分, 课件互动, 提交时效, 论坛参与] 五维能力（0~100）
   以及该周全班五维均值 class_avg_radar；
3. 按规则为高危/中危学生生成 1~3 个中文督学标签（拒登录、逾期、低分、零论坛……）；
4. 产出两份交付物：
   - data_interim/risk_weekly.csv   （中间表，不进 Git，回传成员 A / 成员 C）
         字段：course_key, week, id_student, risk_score, risk_level
   - public/data/{course_key}/risk_profile.json
         （接口 4：右栏榜单 RiskAlertTable.vue + 雷达图 StudentRadar.vue 的数据契约）
   - risk_weekly.csv 同时给成员 A 按周统计 high_risk_count，给成员 C 左连接
     散点图气泡颜色，因此**必须先于 A、C 出表**（第 1 周强依赖节点 2）。

模型口径（与《数据接口与前后端联调规范》§4 完全一致，任何改动都要通知 A、C）
---------------------------------------------------------------------------------
    Risk = 0.40 * (1 - Score_avg / 100)
         + 0.35 * Norm(InactiveDays)          Norm(x) = min(x / 28, 1.0)
         + 0.25 * LateRate

    high : Risk > 0.6      medium : 0.3 <= Risk <= 0.6      low : Risk < 0.3
    （等级按四舍五入到 3 位小数后的 Risk 判定，保证与 CSV / 其他成员口径一致）

    Score_avg   ：截至当周已到截止日（assessments.date <= 周日）的作业加权均分，
                  缺考/未交记 0 分，权重取 assessments.weight
    InactiveDays：截至周日的连续未登录天数；本周从未登录过则以「报名日与第 0 天
                  的较晚者」起算，并截断到 [0, +inf)
    LateRate    ：截至当周应交作业中「未提交 或 提交晚于截止日」的比例，取值 0~1

五维画像口径（0~100，雷达图 radar_values 的顺序）
---------------------------------------------------------------------------------
    学习出勤 attendance  = 100 * (1 - Norm(InactiveDays))
    测评得分 score       = Score_avg（天然 0~100）
    课件互动 interaction = 100 * min(当周累计课件类点击 / 全班 P95, 1)
    提交时效 timeliness  = 100 * (1 - LateRate)；当周无应交作业时记 0（空状态兜底）
    论坛参与 forum       = 100 * min(当周累计论坛点击 / 全班 P95, 1)

    说明：用 P95 而不是最大值做分母，避免个别“刷屏型”学生把全班压到接近 0。

已知边界（答辩可主动说明，避免被问倒）
---------------------------------------------------------------------------------
    第一次考核截止日之前的周（本数据集 FFF_2014J 约为 week <= 2），由于还没有
    任何可计分的作业，Score_avg 按规范兜底为 0，公式会给出 Risk = 0.40 的“中危基线”，
    即全班集中在 medium 档。这是公式与“空状态填 0”约定共同导致的正常现象，
    前端应按规范 §五 显示“暂无该周测评数据”提示，时间轴默认停在 week 16 即可。
    如需演示开课初期的相对差异，可改用 `--step 2` 只看 week >= 4 的快照。

数据来源
---------------------------------------------------------------------------------
    默认 --source auto：若存在 data_interim/clean_base/{course_key}/ 则读取成员 A 的
    底座表；否则回落到 data_raw/ 的原始 CSV，并按 A 的 00_clean_base.py 同一套规则
    在内存中完成等价清洗（含剔除开课前注销样本、week = floor(date/7) 截断 [-2,35]、
    缺考 score 填 0、is_missing / is_late 衍生）。A 交付底座表后无需改代码。

用法
---------------------------------------------------------------------------------
    # 默认班次，生成 FFF_2014J 的两份交付物
    python scripts/04_gen_risk_profile.py

    # 追加备选班次（第 3 周要求补的第二个班次）
    python scripts/04_gen_risk_profile.py --courses FFF_2014J BBB_2014J

    # 强制走成员 A 的底座表（交付后联调时用）
    python scripts/04_gen_risk_profile.py --source clean

    # 调试：只算少量周、每班只留 20 人榜单
    python scripts/04_gen_risk_profile.py --step 4 --top 20

运行环境
---------------------------------------------------------------------------------
    C:\\Miniconda\\envs\\DataVisual\\python.exe（Python 3.12 + pandas 3.x）
=================================================================================
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

# Windows 控制台默认 GBK，个别符号（如 √）会导致 UnicodeEncodeError，
# 这里统一降级为 replace，保证脚本在 cmd / PowerShell / VS Code 终端都不会崩。
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(errors="replace")
    except (AttributeError, OSError):
        pass

# ---------------------------------------------------------------------------
# 0. 全局常量与路径
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parents[1]

DEFAULT_RAW_DIR = PROJECT_ROOT / "data_raw"
DEFAULT_INTERIM_DIR = PROJECT_ROOT / "data_interim"
DEFAULT_PUBLIC_DIR = PROJECT_ROOT / "public" / "data"

# 教学周口径：与成员 A 的 00_clean_base.py 保持一致
WEEK_MIN = -2
WEEK_MAX = 35

# 默认演示班次（见 team_task_allocation.md）
DEFAULT_COURSES = ["FFF_2014J"]

# 榜单 / 快照参数
# 口径取舍：右栏必须与成员 A 的 KPI 严格同周，否则 week 16 时 KPI 显示 214、
# 右栏却回退到第 15 周的 203，同屏两个"高危"数字立刻穿帮。
# 因此这里逐周输出（第 3–33 周，31 个快照）。31 × 100 条榜单实测约 1.4MB，
# 仍在 2MB 上限内；成员 C 的散点图受 2170 人限制只能 3 周一步，属已记录的已知限制。
SNAPSHOT_STEP = 1      # 快照周步长：逐周
SNAPSHOT_ANCHOR = 3    # 起始快照周：第 0–2 周尚未出分，按团队约定走空状态
TOP_N = 100            # 每周榜单条数上限（防 JSON 过大）
MAX_JSON_MB = 2.0      # 单份 JSON 体积上限

# 风险模型权重（唯一口径，禁止各成员自行改动）
W_SCORE = 0.40
W_INACTIVE = 0.35
W_LATE = 0.25
INACTIVE_CAP_DAYS = 28.0   # 4 周完全失联视为 1.0
LEVEL_HIGH = 0.6
LEVEL_MEDIUM = 0.3

# 论坛资源标识（vle.activity_type）
FORUM_ACTIVITY_TYPE = "forumng"

# 五维雷达图固定维度（顺序即 radar_values 的顺序，前端不得重排）
RADAR_DIMENSIONS = [
    {"key": "attendance", "name": "学习出勤", "max": 100},
    {"key": "score", "name": "测评得分", "max": 100},
    {"key": "interaction", "name": "课件互动", "max": 100},
    {"key": "timeliness", "name": "提交时效", "max": 100},
    {"key": "forum", "name": "论坛参与", "max": 100},
]


# ---------------------------------------------------------------------------
# 1. 通用工具
# ---------------------------------------------------------------------------
def log(msg: str = "") -> None:
    print(msg, flush=True)


def read_csv(path: Path, **kwargs) -> pd.DataFrame:
    """读取 OULAD CSV（utf-8-sig 兼容 BOM，缺文件时给出中文可读报错）。"""
    if not path.exists():
        raise SystemExit(f"[错误] 找不到数据文件：{path}")
    return pd.read_csv(path, encoding="utf-8-sig", **kwargs)


def split_course_key(course_key: str) -> tuple[str, str]:
    """把 'FFF_2014J' 拆成 ('FFF', '2014J')。"""
    parts = course_key.split("_")
    if len(parts) != 2 or not all(parts):
        raise SystemExit(
            f"[错误] course_key 必须形如 {{code_module}}_{{code_presentation}}，收到：{course_key!r}"
        )
    return parts[0], parts[1]


def week_end_day(week: int) -> int:
    """教学周 w 覆盖第 [7w, 7w+6] 天，返回该周最后一天的 date 值。"""
    return week * 7 + 6


def safe_round(x: float, digits: int) -> float:
    """round 的安全版本：NaN / inf 一律归 0，保证 JSON 里不出现非法数字。"""
    v = float(x)
    if math.isnan(v) or math.isinf(v):
        return 0.0
    return round(v, digits)


def empty_frame(columns: dict[str, str]) -> pd.DataFrame:
    """按指定 dtype 造一个空 DataFrame，避免 merge 后列变成 object 导致后续数值运算报错。"""
    return pd.DataFrame({name: pd.Series(dtype=dtype) for name, dtype in columns.items()})


# ---------------------------------------------------------------------------
# 2. 底座表装载（成员 A 的 clean_base，或原始 CSV 的等价清洗）
# ---------------------------------------------------------------------------
@dataclass
class CourseBase:
    """单个班次的标准化底座表（所有字段已按接口规范统一类型）。"""

    course_key: str
    code_module: str
    code_presentation: str
    max_week: int
    students: pd.DataFrame       # id_student(int64), final_result, date_registration, date_unregistration
    assessments: pd.DataFrame    # id_assessment, assessment_type, date(截止日), weight
    submissions: pd.DataFrame    # id_student, id_assessment, date_submitted, score, is_missing
    events: pd.DataFrame         # id_student, date, clicks, forum_click, content_click


def load_course_meta(raw_dir: Path) -> pd.DataFrame:
    """读取 courses.csv，提供 module_presentation_length 以推算班次最大教学周。"""
    path = raw_dir / "courses.csv"
    if not path.exists():
        return pd.DataFrame(columns=["code_module", "code_presentation", "module_presentation_length"])
    df = read_csv(path)
    df["module_presentation_length"] = pd.to_numeric(
        df["module_presentation_length"], errors="coerce"
    )
    return df


def resolve_max_week(course_key: str, course_meta: pd.DataFrame) -> int:
    """由 module_presentation_length 推算最大周次，并按规范截断到 35。"""
    mod, pres = split_course_key(course_key)
    if course_meta.empty:
        return WEEK_MAX
    row = course_meta[
        (course_meta["code_module"] == mod) & (course_meta["code_presentation"] == pres)
    ]
    if row.empty:
        return WEEK_MAX
    length = float(row.iloc[0]["module_presentation_length"])
    if math.isnan(length) or length <= 0:
        return WEEK_MAX
    return int(min(WEEK_MAX, length // 7))


def load_students(raw_dir: Path, mod: str, pres: str) -> pd.DataFrame:
    """学生主表 + 报名表：剔除开课前注销（date_unregistration < 0）的无效样本。"""
    info = read_csv(
        raw_dir / "studentInfo.csv",
        usecols=["code_module", "code_presentation", "id_student", "final_result"],
    )
    info = info[(info["code_module"] == mod) & (info["code_presentation"] == pres)].copy()

    reg = read_csv(
        raw_dir / "studentRegistration.csv",
        usecols=[
            "code_module",
            "code_presentation",
            "id_student",
            "date_registration",
            "date_unregistration",
        ],
    )
    reg = reg[(reg["code_module"] == mod) & (reg["code_presentation"] == pres)].copy()
    reg = reg.drop_duplicates("id_student")

    df = info.merge(
        reg[["id_student", "date_registration", "date_unregistration"]],
        on="id_student",
        how="left",
        validate="one_to_one",
    )
    df["id_student"] = df["id_student"].astype("int64")
    for col in ("date_registration", "date_unregistration"):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    total = len(df)
    df = df[~df["date_unregistration"].lt(0)].copy()   # 开课前已注销 -> 剔除
    dropped = total - len(df)
    if dropped:
        log(f"  · 剔除开课前注销样本 {dropped:,} 人，剩余在读名单 {len(df):,} 人")
    return df.reset_index(drop=True)


def load_assessments(raw_dir: Path, mod: str, pres: str) -> pd.DataFrame:
    """考核表：date 为截止日，weight 为加权均分权重。"""
    asm = read_csv(
        raw_dir / "assessments.csv",
        usecols=[
            "code_module",
            "code_presentation",
            "id_assessment",
            "assessment_type",
            "date",
            "weight",
        ],
    )
    asm = asm[(asm["code_module"] == mod) & (asm["code_presentation"] == pres)].copy()
    asm["id_assessment"] = asm["id_assessment"].astype("int64")
    asm["date"] = pd.to_numeric(asm["date"], errors="coerce")
    asm["weight"] = pd.to_numeric(asm["weight"], errors="coerce").fillna(0.0)

    no_deadline = int(asm["date"].isna().sum())
    if no_deadline:
        log(f"  · 警告：{no_deadline} 个考核节点缺少截止日期，已跳过（不参与均分与逾期计算）")
    asm = asm.dropna(subset=["date"]).copy()
    asm["date"] = asm["date"].astype("int64")

    asm = asm[["id_assessment", "assessment_type", "date", "weight"]].drop_duplicates("id_assessment")
    return asm.reset_index(drop=True)


def load_submissions(raw_dir: Path, assessments: pd.DataFrame) -> pd.DataFrame:
    """作业提交表：缺考/缺失 score 统一填 0，并衍生 is_missing。"""
    if assessments.empty:
        return empty_frame(
            {
                "id_student": "int64",
                "id_assessment": "int64",
                "date_submitted": "float64",
                "score": "float64",
                "is_missing": "int8",
            }
        )

    sa = read_csv(
        raw_dir / "studentAssessment.csv",
        usecols=["id_assessment", "id_student", "date_submitted", "score"],
    )
    valid_ids = set(assessments["id_assessment"].tolist())
    sa = sa[sa["id_assessment"].isin(valid_ids)].copy()
    sa["id_student"] = sa["id_student"].astype("int64")
    sa["id_assessment"] = sa["id_assessment"].astype("int64")
    sa["date_submitted"] = pd.to_numeric(sa["date_submitted"], errors="coerce")

    score = pd.to_numeric(sa["score"], errors="coerce")
    sa["is_missing"] = score.isna().astype("int8")
    sa["score"] = score.fillna(0.0)

    missing = int(sa["is_missing"].sum())
    if missing:
        log(f"  · 缺考/无成绩记录 {missing:,} 条，score 已填 0")
    return sa[["id_student", "id_assessment", "date_submitted", "score", "is_missing"]].reset_index(drop=True)


def load_site_flags(raw_dir: Path, mod: str, pres: str) -> pd.Series:
    """把 id_site 映射成「是否论坛类资源」，用于区分课件互动与论坛参与两维。"""
    vle = read_csv(
        raw_dir / "vle.csv",
        usecols=["id_site", "code_module", "code_presentation", "activity_type"],
    )
    vle = vle[(vle["code_module"] == mod) & (vle["code_presentation"] == pres)].copy()
    vle["id_site"] = vle["id_site"].astype("int64")
    vle = vle.drop_duplicates("id_site")
    flags = (vle["activity_type"] == FORUM_ACTIVITY_TYPE).astype(bool)
    return pd.Series(flags.to_numpy(), index=vle["id_site"].to_numpy(), name="is_forum")


def load_raw_events(
    raw_dir: Path,
    targets: dict[tuple[str, str], str],
    chunksize: int = 2_000_000,
) -> dict[str, pd.DataFrame]:
    """
    一次扫描 studentVle.csv（10.6M 行 / 433MB），按需过滤出目标班次，
    聚合成「学生 × 日期」粒度的点击宽表：
        id_student, date, clicks（总点击）, forum_click（论坛点击）, content_click（课件类点击）
    """
    path = raw_dir / "studentVle.csv"
    if not path.exists():
        raise SystemExit(f"[错误] 找不到点击流文件：{path}")

    parts: dict[str, list[pd.DataFrame]] = {key: [] for key in targets.values()}
    kept = {key: 0 for key in targets.values()}
    usecols = ["code_module", "code_presentation", "id_student", "id_site", "date", "sum_click"]

    log("  · 扫描 studentVle.csv（10.6M 行），请稍候 ……")
    reader = pd.read_csv(
        path,
        usecols=usecols,
        dtype={
            "code_module": "str",
            "code_presentation": "str",
            "id_student": "int64",
            "id_site": "int64",
            "date": "int16",
            "sum_click": "int32",
        },
        chunksize=chunksize,
        encoding="utf-8-sig",
    )
    for chunk in reader:
        for (mod, pres), key in targets.items():
            mask = (chunk["code_module"] == mod) & (chunk["code_presentation"] == pres)
            if mask.any():
                parts[key].append(
                    chunk.loc[mask, ["id_student", "id_site", "date", "sum_click"]].copy()
                )
                kept[key] += int(mask.sum())

    events: dict[str, pd.DataFrame] = {}
    for key, frames in parts.items():
        if not frames:
            events[key] = empty_frame(
                {
                    "id_student": "int64",
                    "date": "int64",
                    "clicks": "int64",
                    "forum_click": "int64",
                    "content_click": "int64",
                }
            )
            continue
        ev = pd.concat(frames, ignore_index=True)
        flags = ev["id_site"].map(load_site_flags(raw_dir, *split_course_key(key)))
        flags = flags.fillna(False).astype(bool)
        ev["forum_click"] = np.where(flags, ev["sum_click"], 0)
        ev["content_click"] = np.where(flags, 0, ev["sum_click"])
        ev = (
            ev.groupby(["id_student", "date"], as_index=False)[
                ["sum_click", "forum_click", "content_click"]
            ]
            .sum()
            .rename(columns={"sum_click": "clicks"})
        )
        ev["date"] = ev["date"].astype("int64")
        events[key] = ev
        log(f"  · {key}：命中原始点击 {kept[key]:,} 条，聚合为 {len(ev):,} 个「学生-日期」单元")

    return events


def load_clean_base(course_key: str, interim_dir: Path) -> CourseBase:
    """
    读取成员 A 的 data_interim/clean_base/{course_key}/ 底座表。

    约定文件名与字段（A 若调整了命名，只需改这里）：
        students.csv           id_student, final_result, date_registration, date_unregistration
        assessments.csv        id_assessment, assessment_type, date, weight
        student_assessment.csv id_student, id_assessment, date_submitted, score, is_missing
        student_vle.csv        id_student, date, activity_type, sum_click
    """
    base_dir = interim_dir / "clean_base" / course_key
    if not base_dir.exists():
        raise SystemExit(
            f"[错误] 找不到成员 A 的底座表目录：{base_dir}\n"
            f"       请先执行 scripts/00_clean_base.py，或改用 --source raw 直接从 data_raw 计算。"
        )

    required = {
        "students.csv": ["id_student", "final_result", "date_registration", "date_unregistration"],
        "assessments.csv": ["id_assessment", "assessment_type", "date", "weight"],
        "student_assessment.csv": ["id_student", "id_assessment", "date_submitted", "score"],
        "student_vle.csv": ["id_student", "date", "activity_type", "sum_click"],
    }
    loaded: dict[str, pd.DataFrame] = {}
    for name, cols in required.items():
        path = base_dir / name
        if not path.exists():
            raise SystemExit(
                f"[错误] 底座表缺少文件：{path}\n"
                f"       成员 A 的 clean_base 应包含：{', '.join(required)}"
            )
        df = read_csv(path)
        missing_cols = [c for c in cols if c not in df.columns]
        if missing_cols:
            raise SystemExit(
                f"[错误] 底座表 {name} 缺少字段：{missing_cols}\n       实际字段：{list(df.columns)}"
            )
        loaded[name] = df

    mod, pres = split_course_key(course_key)

    students = loaded["students.csv"].copy()
    students["id_student"] = students["id_student"].astype(str).astype("int64")
    for col in ("date_registration", "date_unregistration"):
        students[col] = pd.to_numeric(students[col], errors="coerce")
    students = students[~students["date_unregistration"].lt(0)].reset_index(drop=True)

    assessments = loaded["assessments.csv"].copy()
    assessments["id_assessment"] = assessments["id_assessment"].astype("int64")
    assessments["date"] = pd.to_numeric(assessments["date"], errors="coerce")
    assessments["weight"] = pd.to_numeric(assessments["weight"], errors="coerce").fillna(0.0)
    assessments = assessments.dropna(subset=["date"]).copy()
    assessments["date"] = assessments["date"].astype("int64")

    submissions = loaded["student_assessment.csv"].copy()
    submissions["id_student"] = submissions["id_student"].astype(str).astype("int64")
    submissions["id_assessment"] = submissions["id_assessment"].astype("int64")
    submissions["score"] = pd.to_numeric(submissions["score"], errors="coerce").fillna(0.0)
    submissions["date_submitted"] = pd.to_numeric(submissions["date_submitted"], errors="coerce")
    if "is_missing" not in submissions.columns:
        submissions["is_missing"] = 0

    vle = loaded["student_vle.csv"].copy()
    vle["id_student"] = vle["id_student"].astype(str).astype("int64")
    vle["date"] = pd.to_numeric(vle["date"], errors="coerce").fillna(0).astype("int64")
    vle["sum_click"] = pd.to_numeric(vle["sum_click"], errors="coerce").fillna(0).astype("int64")
    is_forum = vle["activity_type"].astype(str).eq(FORUM_ACTIVITY_TYPE)
    vle["forum_click"] = np.where(is_forum, vle["sum_click"], 0)
    vle["content_click"] = np.where(is_forum, 0, vle["sum_click"])
    events = (
        vle.groupby(["id_student", "date"], as_index=False)[["sum_click", "forum_click", "content_click"]]
        .sum()
        .rename(columns={"sum_click": "clicks"})
    )

    return CourseBase(
        course_key=course_key,
        code_module=mod,
        code_presentation=pres,
        max_week=WEEK_MAX,
        students=students,
        assessments=assessments[["id_assessment", "assessment_type", "date", "weight"]],
        submissions=submissions[["id_student", "id_assessment", "date_submitted", "score", "is_missing"]],
        events=events,
    )


def build_base(
    course_key: str,
    args: argparse.Namespace,
    events: pd.DataFrame | None,
    course_meta: pd.DataFrame,
) -> CourseBase:
    """按 --source 组装单个班次的底座表。"""
    mod, pres = split_course_key(course_key)
    max_week = resolve_max_week(course_key, course_meta)

    if args.source == "clean" or (args.source == "auto" and (args.interim_dir / "clean_base" / course_key).exists()):
        base = load_clean_base(course_key, args.interim_dir)
        base.max_week = max_week
        log(f"  · 数据来源：成员 A 的 clean_base/{course_key}")
        return base

    if args.source == "auto":
        log("  · 数据来源：data_raw 原始 CSV（clean_base 尚未就绪，按 A 的清洗规则在内存中等价处理）")

    students = load_students(args.raw_dir, mod, pres)
    assessments = load_assessments(args.raw_dir, mod, pres)
    submissions = load_submissions(args.raw_dir, assessments)
    ev = events if events is not None else empty_frame(
        {"id_student": "int64", "date": "int64", "clicks": "int64", "forum_click": "int64", "content_click": "int64"}
    )

    return CourseBase(
        course_key=course_key,
        code_module=mod,
        code_presentation=pres,
        max_week=max_week,
        students=students,
        assessments=assessments,
        submissions=submissions,
        events=ev,
    )


# ---------------------------------------------------------------------------
# 3. 风险模型与五维画像（核心算法）
# ---------------------------------------------------------------------------
def build_student_week_table(
    base: CourseBase, weeks: Iterable[int]
) -> tuple[pd.DataFrame, dict[int, list[float]]]:
    """
    逐周计算全班在读学生的风险与五维指标。

    返回
    ----
    table       : 每行 = (week, id_student)，含 CSV / JSON 所需的全部中间列
    class_avg   : {week: [五维均值]}，与 RADAR_DIMENSIONS 顺序对应
    """
    students = base.students[
        ["id_student", "final_result", "date_registration", "date_unregistration"]
    ].copy()
    students["date_registration"] = students["date_registration"].fillna(0.0)

    # 「学生 × 应交考核」清单：一次笛卡尔积，之后每周只需按截止日过滤
    exp = students[["id_student"]].merge(
        base.assessments[["id_assessment", "date", "weight"]], how="cross"
    )
    if not exp.empty:
        exp = exp.merge(
            base.submissions[["id_student", "id_assessment", "date_submitted", "score"]],
            on=["id_student", "id_assessment"],
            how="left",
            validate="one_to_one",
        )
        exp = exp.rename(columns={"date": "deadline"})

    events = base.events
    frames: list[pd.DataFrame] = []
    class_avg: dict[int, list[float]] = {}

    for week in weeks:
        cutoff = week_end_day(week)

        # ---- 3.1 当周仍在读名单（未退课 或 退课日晚于本周日）----
        inread = students[
            students["date_unregistration"].isna() | (students["date_unregistration"] > cutoff)
        ]

        # ---- 3.2 已到截止日的考核：加权均分 + 逾期率 ----
        due_cols = {
            "id_student": "int64",
            "score_avg": "float64",
            "late_rate": "float64",
            "due_count": "int64",
        }
        if exp.empty:
            due_metrics = empty_frame(due_cols)
        else:
            due = exp[exp["deadline"] <= cutoff]
            if due.empty:
                due_metrics = empty_frame(due_cols)
            else:
                submitted = due["date_submitted"].to_numpy(dtype=float)
                deadline = due["deadline"].to_numpy(dtype=float)
                late = np.isnan(submitted) | (submitted > deadline)
                eff_score = np.nan_to_num(due["score"].to_numpy(dtype=float), nan=0.0)
                weight = due["weight"].to_numpy(dtype=float)

                tmp = pd.DataFrame(
                    {
                        "id_student": due["id_student"].to_numpy(),
                        "weight": weight,
                        "wscore": eff_score * weight,
                        "late": late.astype(float),
                    }
                )
                agg = tmp.groupby("id_student", as_index=False).agg(
                    weight_sum=("weight", "sum"),
                    wscore_sum=("wscore", "sum"),
                    late_sum=("late", "sum"),
                    due_count=("late", "size"),
                )
                agg["score_avg"] = np.where(
                    agg["weight_sum"] > 0, agg["wscore_sum"] / agg["weight_sum"], 0.0
                )
                agg["late_rate"] = agg["late_sum"] / agg["due_count"].astype(float)
                due_metrics = agg[["id_student", "score_avg", "late_rate", "due_count"]]

        # ---- 3.3 截至本周的点击累计与最后一次登录日 ----
        click_cols = {
            "id_student": "int64",
            "clicks": "int64",
            "forum_click": "int64",
            "content_click": "int64",
            "last_date": "float64",
        }
        cur = events[events["date"] <= cutoff]
        if cur.empty:
            click_metrics = empty_frame(click_cols)
        else:
            click_metrics = cur.groupby("id_student", as_index=False).agg(
                clicks=("clicks", "sum"),
                forum_click=("forum_click", "sum"),
                content_click=("content_click", "sum"),
                last_date=("date", "max"),
            )
            click_metrics["last_date"] = click_metrics["last_date"].astype("float64")

        # ---- 3.4 合并成「当周在读学生画像表」----
        df = inread.merge(due_metrics, on="id_student", how="left").merge(
            click_metrics, on="id_student", how="left"
        )
        for col, fill in (
            ("clicks", 0.0),
            ("forum_click", 0.0),
            ("content_click", 0.0),
            ("score_avg", 0.0),
            ("late_rate", 0.0),
            ("due_count", 0.0),
        ):
            df[col] = df[col].fillna(fill)
        if df.empty:
            continue

        # ---- 3.5 连续未登录天数：本周无点击则从「报名日/第 0 天」起算 ----
        last = df["last_date"].to_numpy(dtype=float)
        registered = df["date_registration"].to_numpy(dtype=float)
        basis = np.where(np.isnan(last), np.maximum(registered, 0.0), last)
        inactive_days = np.maximum(cutoff - basis, 0.0)
        df["inactive_days"] = inactive_days

        # ---- 3.6 综合风险指数（唯一口径）----
        score_norm = np.clip(1.0 - df["score_avg"].to_numpy(dtype=float) / 100.0, 0.0, 1.0)
        inactive_norm = np.minimum(inactive_days / INACTIVE_CAP_DAYS, 1.0)
        late_rate = df["late_rate"].to_numpy(dtype=float)
        risk = W_SCORE * score_norm + W_INACTIVE * inactive_norm + W_LATE * late_rate

        df["risk_score"] = np.round(np.clip(risk, 0.0, 1.0), 3)
        df["risk_level"] = np.select(
            [df["risk_score"] > LEVEL_HIGH, df["risk_score"] >= LEVEL_MEDIUM],
            ["high", "medium"],
            default="low",
        )

        # ---- 3.7 五维能力归一化（0~100）----
        p95_content = float(df["content_click"].quantile(0.95))
        p95_forum = float(df["forum_click"].quantile(0.95))

        r_attendance = 100.0 * (1.0 - inactive_norm)
        r_score = np.clip(df["score_avg"].to_numpy(dtype=float), 0.0, 100.0)
        r_interaction = (
            100.0 * np.minimum(df["content_click"].to_numpy(dtype=float) / p95_content, 1.0)
            if p95_content > 0
            else np.zeros(len(df))
        )
        r_timeliness = np.where(
            df["due_count"].to_numpy(dtype=float) > 0, 100.0 * (1.0 - late_rate), 0.0
        )
        r_forum = (
            100.0 * np.minimum(df["forum_click"].to_numpy(dtype=float) / p95_forum, 1.0)
            if p95_forum > 0
            else np.zeros(len(df))
        )

        radar = np.column_stack([r_attendance, r_score, r_interaction, r_timeliness, r_forum])
        radar = np.round(np.clip(radar, 0.0, 100.0), 1)

        df["r_attendance"] = radar[:, 0]
        df["r_score"] = radar[:, 1]
        df["r_interaction"] = radar[:, 2]
        df["r_timeliness"] = radar[:, 3]
        df["r_forum"] = radar[:, 4]
        df["week"] = week

        class_avg[week] = [safe_round(v, 1) for v in radar.mean(axis=0)]
        frames.append(df)

    if not frames:
        return pd.DataFrame(), class_avg

    table = pd.concat(frames, ignore_index=True)
    table["id_student"] = table["id_student"].astype("int64")
    table["inactive_days"] = table["inactive_days"].round().astype("int64")
    return table, class_avg


# ---------------------------------------------------------------------------
# 4. 可解释标签
# ---------------------------------------------------------------------------
def build_tags(row: pd.Series) -> list[str]:
    """
    规则驱动的中文督学标签：仅在 high / medium 学生上生成 1~3 个，
    顺序即教师阅读优先级（失联 > 逾期 > 低分/未交 > 零互动）。
    """
    if row["risk_level"] == "low":
        return []

    tags: list[str] = []
    if row["inactive_days"] >= 14:
        tags.append(f"连续{int(row['inactive_days'])}天未登录")
    if row["late_rate"] > 0.5:
        tags.append(f"作业逾期率{int(round(row['late_rate'] * 100))}%")
    if row["due_count"] == 0:
        tags.append("尚未提交任何作业")
    elif row["score_avg"] < 60:
        tags.append(f"测评均分{int(round(row['score_avg']))}分")
    if row["forum_click"] == 0:
        tags.append("零论坛互动")
    if not tags:
        tags.append("学习投入偏低")
    return tags[:3]


# ---------------------------------------------------------------------------
# 5. 写出交付物
# ---------------------------------------------------------------------------
def write_risk_weekly_csv(all_rows: pd.DataFrame, interim_dir: Path) -> Path:
    """
    回传 A / C 的中间表：course_key, week, id_student, risk_score, risk_level。

    若已存在历史文件，则只覆盖本次涉及的班次、保留其他班次的行，
    避免“这次跑 BBB、上次跑 FFF”时把 FFF 的数据冲掉。
    """
    out = all_rows[["course_key", "week", "id_student", "risk_score", "risk_level"]].copy()
    out["id_student"] = out["id_student"].astype(str)      # 强制字符串，防前端精度丢失

    interim_dir.mkdir(parents=True, exist_ok=True)
    path = interim_dir / "risk_weekly.csv"

    if path.exists():
        try:
            old = pd.read_csv(path, dtype={"id_student": "str", "risk_level": "str"}, encoding="utf-8-sig")
            keep = old[~old["course_key"].isin(set(out["course_key"].unique()))]
            if not keep.empty:
                out = pd.concat([keep[out.columns], out], ignore_index=True)
                log(f"  · 已合并 {len(keep):,} 行历史班次数据")
        except (OSError, ValueError, KeyError) as exc:
            log(f"  · 警告：旧 risk_weekly.csv 无法合并（{exc}），将直接覆盖")

    out = out.sort_values(["course_key", "week", "risk_score"], ascending=[True, True, False])
    out.to_csv(path, index=False, encoding="utf-8-sig", float_format="%.3f")
    log(f"  · 已写出 {path}（{len(out):,} 行）")
    return path


def dump_json_guarded(obj: dict, path: Path, limit_mb: float = MAX_JSON_MB) -> Path:
    """
    写 JSON：优先 2 空格缩进便于 review；若体积超过上限则自动改为紧凑格式。
    allow_nan=False 会在出现 NaN/Infinity 时直接抛错，避免前端 JSON.parse 崩溃。
    """
    try:
        text = json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)
    except ValueError as exc:
        raise SystemExit(f"[错误] risk_profile.json 含非法数值（NaN/Infinity）：{exc}") from exc

    size_mb = len(text.encode("utf-8")) / 1024 / 1024
    if size_mb > limit_mb:
        text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        size_mb = len(text.encode("utf-8")) / 1024 / 1024
        log(f"  · JSON 超过 {limit_mb}MB，已自动改用紧凑格式（{size_mb:.2f}MB）")
    else:
        log(f"  · JSON 体积 {size_mb:.2f}MB（上限 {limit_mb}MB）")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text + "\n", encoding="utf-8")
    log(f"  · 已写出 {path}")
    return path


def build_risk_profile(
    course_key: str,
    table: pd.DataFrame,
    class_avg: dict[int, list[float]],
    step: int,
    top_n: int,
    anchor: int = SNAPSHOT_ANCHOR,
) -> tuple[dict, dict[int, dict[str, int]]]:
    """组装接口 4 的 risk_profile.json 结构，并顺带返回每周风险分布统计。

    快照周次 = anchor + k*step 且 >= anchor，默认即 3, 6, ..., 33，
    与成员 C 的 behavior_scatter.json 周次集合逐一对齐。
    """
    snapshot_weeks = sorted(
        int(w) for w in table["week"].unique() if int(w) >= anchor and (int(w) - anchor) % step == 0
    )

    snapshots: dict[str, dict] = {}
    stats: dict[int, dict[str, int]] = {}

    for week in snapshot_weeks:
        week = int(week)
        sub = table[table["week"] == week].sort_values(
            ["risk_score", "id_student"], ascending=[False, True]
        )
        level_counts = sub["risk_level"].value_counts()
        stats[week] = {
            "enrolled": int(len(sub)),
            "high": int(level_counts.get("high", 0)),
            "medium": int(level_counts.get("medium", 0)),
            "low": int(level_counts.get("low", 0)),
        }

        alerts: list[dict] = []
        for _, row in sub.head(top_n).iterrows():
            alerts.append(
                {
                    "id_student": str(int(row["id_student"])),
                    "risk_score": safe_round(row["risk_score"], 3),
                    "risk_level": str(row["risk_level"]),
                    "inactive_days": int(row["inactive_days"]),
                    "avg_score": safe_round(row["score_avg"], 2),
                    "late_rate": safe_round(row["late_rate"], 2),
                    "tags": build_tags(row),
                    "radar_values": [
                        safe_round(row["r_attendance"], 1),
                        safe_round(row["r_score"], 1),
                        safe_round(row["r_interaction"], 1),
                        safe_round(row["r_timeliness"], 1),
                        safe_round(row["r_forum"], 1),
                    ],
                }
            )

        snapshots[str(week)] = {
            # 额外附加的统计字段（接口规范之外的增量字段，不影响既有约定）：
            # alert_list 被截断到 Top N，前端表头需要真实的高危/在读人数，不能靠数榜单条数
            "stats": stats[week],
            "class_avg_radar": class_avg.get(week, [0.0] * len(RADAR_DIMENSIONS)),
            "alert_list": alerts,
        }

    payload = {
        "course_key": course_key,
        "radar_dimensions": RADAR_DIMENSIONS,
        "snapshots": snapshots,
    }
    return payload, stats


# ---------------------------------------------------------------------------
# 6. 自测验收（提交前必检，对应规范 §5 联调清单）
# ---------------------------------------------------------------------------
def _reject_constant(value: str):
    raise ValueError(f"非法常量 {value}（JSON 中不允许 NaN/Infinity）")


def validate_json(path: Path) -> dict:
    """严格校验 JSON：可解析、无 NaN、字段完整、榜单降序、五维范围合法。"""
    raw = path.read_text(encoding="utf-8")
    data = json.loads(raw, parse_constant=_reject_constant)

    assert data["course_key"], "缺少 course_key"
    dims = data["radar_dimensions"]
    assert len(dims) == 5, f"radar_dimensions 应为 5 维，实际 {len(dims)}"
    for dim in dims:
        assert dim["max"] == 100, f"维度 {dim['key']} 满分必须为 100"

    snapshots = data["snapshots"]
    assert snapshots, "snapshots 为空"

    total_alerts = 0
    for week_key, snap in snapshots.items():
        assert week_key.lstrip("-").isdigit(), f"snapshots 的键必须是周次字符串，收到 {week_key!r}"
        avg = snap["class_avg_radar"]
        assert len(avg) == 5 and all(0 <= v <= 100 for v in avg), f"week {week_key} 的 class_avg_radar 非法"

        alerts = snap["alert_list"]
        total_alerts += len(alerts)
        prev_risk = 2.0
        seen: set[str] = set()
        for alert in alerts:
            required = {
                "id_student", "risk_score", "risk_level", "inactive_days",
                "avg_score", "late_rate", "tags", "radar_values",
            }
            missing = required - set(alert)
            assert not missing, f"week {week_key} 的榜单缺少字段 {missing}"
            assert isinstance(alert["id_student"], str), "id_student 必须是字符串"
            assert alert["id_student"] not in seen, f"week {week_key} 榜单出现重复学生 {alert['id_student']}"
            seen.add(alert["id_student"])
            assert 0.0 <= alert["risk_score"] <= 1.0, "risk_score 超出 [0,1]"
            assert alert["risk_score"] <= prev_risk + 1e-9, f"week {week_key} 榜单未按 risk_score 降序"
            prev_risk = alert["risk_score"]
            assert alert["risk_level"] in {"high", "medium", "low"}, "risk_level 枚举非法"
            assert 0.0 <= alert["late_rate"] <= 1.0, "late_rate 超出 [0,1]"
            assert len(alert["radar_values"]) == 5, "radar_values 必须 5 维"
            assert all(0 <= v <= 100 for v in alert["radar_values"]), "radar_values 超出 [0,100]"
            assert 1 <= len(alert["tags"]) <= 3 or alert["risk_level"] == "low", "高危/中危学生应有 1~3 个标签"

    return {
        "snapshots": len(snapshots),
        "alerts": total_alerts,
        "size_mb": round(len(raw.encode("utf-8")) / 1024 / 1024, 2),
    }


def print_week_summary(course_key: str, stats: dict[int, dict[str, int]], top_n: int) -> None:
    """打印每周风险分布，方便和成员 A 的 KPI、成员 C 的散点图核对。"""
    if not stats:
        return
    log("")
    log(f"  {course_key} 每周风险分布（可直接与成员 A 的 high_risk_count 对照）")
    log("  ┌──────┬────────┬────────┬────────┬────────┬──────────────┐")
    log("  │  week│  在读  │  高危  │  中危  │  低危  │ 榜单(截断)   │")
    log("  ├──────┼────────┼────────┼────────┼────────┼──────────────┤")
    for week in sorted(stats):
        s = stats[week]
        capped = f"{min(s['high'] + s['medium'] + s['low'], top_n):>6}"
        log(
            f"  │{week:>6}│{s['enrolled']:>8}│{s['high']:>8}│{s['medium']:>8}│{s['low']:>8}│{capped:>14}│"
        )
    log("  └──────┴────────┴────────┴────────┴────────┴──────────────┘")


# ---------------------------------------------------------------------------
# 7. 命令行入口
# ---------------------------------------------------------------------------
def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="成员 D：生成 risk_weekly.csv 与 risk_profile.json（高危预警与五维画像）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--courses",
        nargs="+",
        default=DEFAULT_COURSES,
        metavar="COURSE_KEY",
        help=f"目标班次，默认 {DEFAULT_COURSES[0]}；可一次传多个，如 FFF_2014J BBB_2014J",
    )
    parser.add_argument(
        "--source",
        choices=["auto", "raw", "clean"],
        default="auto",
        help="数据来源：auto=有 clean_base 就用，否则回落原始 CSV；raw=强制原始 CSV；clean=强制成员 A 底座表",
    )
    parser.add_argument(
        "--step",
        type=int,
        default=SNAPSHOT_STEP,
        help="快照周步长，默认 3（与成员 C 散点图一致：第 3,6,…,33 周）",
    )
    parser.add_argument(
        "--anchor",
        type=int,
        default=SNAPSHOT_ANCHOR,
        help="首个快照周，默认 3（第 0–2 周尚未出分，走空状态）",
    )
    parser.add_argument("--top", type=int, default=TOP_N, help="每周榜单条数，默认 100")
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR, help="原始 CSV 目录")
    parser.add_argument("--interim-dir", type=Path, default=DEFAULT_INTERIM_DIR, help="中间表输出目录")
    parser.add_argument("--public-dir", type=Path, default=DEFAULT_PUBLIC_DIR, help="public/data 目录")
    parser.add_argument("--chunksize", type=int, default=2_000_000, help="studentVle.csv 分块行数")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    t_start = time.time()

    log("=" * 78)
    log("成员 D：高危预警建模与个体短板画像")
    log(f"班次：{', '.join(args.courses)}")
    log(f"数据源：{args.source}    快照：第 {args.anchor} 周起、步长 {args.step} 周    榜单上限：{args.top} 条")
    log("=" * 78)

    course_meta = load_course_meta(args.raw_dir)

    # 一次扫描点击流，同时服务所有目标班次
    targets: dict[tuple[str, str], str] = {}
    for key in args.courses:
        targets[split_course_key(key)] = key
    events_by_course: dict[str, pd.DataFrame] = {}
    if args.source != "clean":
        events_by_course = load_raw_events(args.raw_dir, targets, chunksize=args.chunksize)

    all_frames: list[pd.DataFrame] = []
    validation_reports: list[tuple[str, dict]] = []

    for course_key in args.courses:
        log("")
        log(f"── 处理班次 {course_key} " + "─" * 40)
        base = build_base(course_key, args, events_by_course.get(course_key), course_meta)
        weeks = list(range(WEEK_MIN, base.max_week + 1))
        log(f"  · 教学周范围：[{WEEK_MIN}, {base.max_week}]，共 {len(weeks)} 周")

        table, class_avg = build_student_week_table(base, weeks)
        if table.empty:
            log("  · 警告：该班次没有任何可用记录，跳过")
            continue
        table.insert(0, "course_key", course_key)
        all_frames.append(table)

        payload, stats = build_risk_profile(
            course_key, table, class_avg, args.step, args.top, args.anchor
        )
        json_path = dump_json_guarded(payload, args.public_dir / course_key / "risk_profile.json")

        report = validate_json(json_path)
        validation_reports.append((course_key, report))
        print_week_summary(course_key, stats, args.top)

    if not all_frames:
        raise SystemExit("[错误] 所有班次都没有生成数据，请检查 data_raw 或 --courses 参数")

    combined = pd.concat(all_frames, ignore_index=True)
    csv_path = write_risk_weekly_csv(combined, args.interim_dir)

    # ---- 汇总与验收 ----
    log("")
    log("=" * 78)
    log("自测验收（对应《数据接口与联调规范》§5 提交前必检）")
    log("=" * 78)
    for course_key, report in validation_reports:
        log(
            f"  [OK] {course_key}：JSON 可解析、无 NaN/Infinity，"
            f"{report['snapshots']} 个周快照 / {report['alerts']} 条榜单，体积 {report['size_mb']}MB（上限 2MB）"
        )
    log(f"  [OK] 中间表：{csv_path.name} 共 {len(combined):,} 行，字段 course_key/week/id_student/risk_score/risk_level")

    # 与成员 A / C 的对齐口径抽查（取快照周第一条榜单学生的原始数据）
    snapshot_set = {
        w
        for w in combined["week"].unique()
        if int(w) >= args.anchor and (int(w) - args.anchor) % args.step == 0
    }
    sample = combined[combined["week"].isin(snapshot_set)].sort_values(
        ["course_key", "week", "risk_score"], ascending=[True, True, False]
    )
    if not sample.empty:
        top1 = sample.groupby(["course_key", "week"], as_index=False).head(1)
        log(
            f"  [OK] 榜单第 1 名抽查：{len(top1)} 个周快照均有学生，"
            f"最高风险 {top1['risk_score'].max():.3f}"
        )

    log("")
    log("下一步：把 data_interim/risk_weekly.csv 发给成员 A（统计 high_risk_count）"
        "和成员 C（散点图 risk_level 左连接）")
    log(f"总耗时 {time.time() - t_start:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())

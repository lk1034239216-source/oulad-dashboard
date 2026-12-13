"""考核节点流失路径与教学资源使用差异生成脚本（成员 B 专项任务）。

输入（成员 A 的清洗产物 data_interim/clean_base/）：
- students_clean.csv          学生主表（含 final_result、退课日期）
- assessments_clean.csv       考核元数据（含 due_date、weight）
- student_assessment_clean.csv 学生逐次考核提交记录（is_missing / is_late）
- student_vle_activity.csv    学生按资源类型的累计点击量

输出：
- public/data/{course_key}/assessment_resource.json
  - sankey.nodes / sankey.links   考核节点流失桑基图（无环、流向守恒）
  - resource_comparison           六大类资源生均点击（优生组 vs 困难组）
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = PROJECT_ROOT / "data_interim" / "clean_base"
PUBLIC_DATA_DIR = PROJECT_ROOT / "public" / "data"

# 桑基图里每个考核节点拆分的三种状态，与前端绿/黄/红配色一一对应
STATE_OK = "正常推进"
STATE_WARN = "迟交或缺考"
STATE_LOST = "已退课"
STATE_ORDER = [STATE_OK, STATE_WARN, STATE_LOST]

ROOT_NODE = "初始注册"

# 六大类核心资源：activity_type -> 中文标签
RESOURCE_TYPES = {
    "oucontent": "核心课件",
    "forumng": "讨论论坛",
    "quiz": "在线测验",
    "subpage": "子页面导航",
    "url": "外部链接",
    "resource": "补充资料",
}

PASS_RESULTS = {"Pass", "Distinction"}
FAIL_RESULTS = {"Fail", "Withdrawn"}

MAX_ASSESSMENT_NODES = 3


def load_clean_tables() -> dict[str, pd.DataFrame]:
    """读取清洗后的中间表，id_student 统一为字符串。"""
    students = pd.read_csv(CLEAN_DIR / "students_clean.csv", dtype={"id_student": str})
    assessments = pd.read_csv(CLEAN_DIR / "assessments_clean.csv", dtype={"id_assessment": str})
    student_assessment = pd.read_csv(
        CLEAN_DIR / "student_assessment_clean.csv",
        dtype={"id_student": str, "id_assessment": str},
    )
    activity = pd.read_csv(CLEAN_DIR / "student_vle_activity.csv", dtype={"id_student": str})
    return {
        "students": students,
        "assessments": assessments,
        "student_assessment": student_assessment,
        "activity": activity,
    }


def pick_core_assessments(
    course_ass: pd.DataFrame,
    course_sa: pd.DataFrame,
    max_nodes: int = MAX_ASSESSMENT_NODES,
) -> pd.DataFrame:
    """挑选桑基图用的核心考核节点：取学期首、中、末三个代表节点。

    规则：
    1. 同一类型同一天的考核在 OULAD 里常有重复行（如 7 条同一天的 CMA），
       先去重，只保留实际提交记录最多的那条；
    2. 只保留真正有提交记录的考核：OULAD 的 Exam 在 studentAssessment 里没有成绩明细，
       若拿 Exam 当节点会把全班都算成缺考；
    3. 按时间排序后取首、中（±）、末三个节点，末节点作为结课考核的终态。
    """
    sub_counts = course_sa["id_assessment"].value_counts()
    dedup = course_ass.copy()
    dedup["_subs"] = dedup["id_assessment"].map(lambda aid: int(sub_counts.get(aid, 0)))
    dedup = (
        dedup.sort_values("_subs", ascending=False)
        .drop_duplicates(subset=["assessment_type", "date"], keep="first")
        .drop(columns=["_subs"])
    )

    ordered = dedup[dedup["id_assessment"].isin(sub_counts.index)].copy()
    ordered = ordered.sort_values(["week", "date"]).reset_index(drop=True)

    if ordered.empty:
        raise ValueError("该班次所有考核都没有提交记录，无法构建流失路径")

    total = len(ordered)
    if total <= max_nodes:
        picks = list(range(total))
    else:
        picks = sorted({0, total // 2, total - 1})[:max_nodes]

    selected = ordered.loc[picks].copy()
    selected["node_label"] = selected.apply(
        lambda r: f"{r['assessment_type']}·W{int(r['week'])}", axis=1
    )
    return selected


def resolve_state(row_state: str, withdrawn_before: bool) -> str:
    """把单次考核的提交状态映射为桑基图三态，退课具有粘性。"""
    if withdrawn_before:
        return STATE_LOST
    return row_state


def build_student_states(
    course_students: pd.DataFrame,
    core_ass: pd.DataFrame,
    course_sa: pd.DataFrame,
) -> pd.DataFrame:
    """为每位学生计算各核心考核节点的状态，输出 student_id + 各节点状态列。"""
    sa_index = course_sa.set_index(["id_student", "id_assessment"])

    records: list[dict] = []
    for student in course_students.itertuples(index=False):
        unreg = getattr(student, "date_unregistration")
        unreg_date = float(unreg) if pd.notna(unreg) else None

        row: dict = {"id_student": student.id_student}
        lost_flag = False
        for node in core_ass.itertuples(index=False):
            due = int(node.date)
            if not lost_flag and unreg_date is not None and unreg_date < due:
                lost_flag = True

            if lost_flag:
                row[node.node_label] = STATE_LOST
                continue

            key = (student.id_student, node.id_assessment)
            if key not in sa_index.index:
                row[node.node_label] = STATE_WARN
                continue

            rec = sa_index.loc[key]
            if isinstance(rec, pd.DataFrame):
                rec = rec.iloc[0]
            # CMA 是机考型测验，学生在开放窗口内提交都算按时，
            # is_late 在这类考核上几乎恒为 1（实测 CCC 的 CMA 有 98% 被判迟交），
            # 因此只看是否缺考，不采信其 is_late 标记。
            is_late = int(rec["is_late"]) == 1 and node.assessment_type != "CMA"
            if int(rec["is_missing"]) == 1 or is_late:
                row[node.node_label] = STATE_WARN
            else:
                row[node.node_label] = STATE_OK
        records.append(row)

    return pd.DataFrame(records)


def build_sankey(states: pd.DataFrame, core_ass: pd.DataFrame) -> dict:
    """由学生状态矩阵聚合出桑基图 nodes / links，保证流向守恒。"""
    node_names: list[str] = [ROOT_NODE]
    for label in core_ass["node_label"]:
        for state in STATE_ORDER:
            node_names.append(f"{label}-{state}")

    link_counter: dict[tuple[str, str], int] = {}
    labels = list(core_ass["node_label"])

    def add_link(src: str, dst: str) -> None:
        link_counter[(src, dst)] = link_counter.get((src, dst), 0) + 1

    first_label = labels[0]
    for row in states.itertuples(index=False):
        add_link(ROOT_NODE, f"{first_label}-{getattr(row, first_label)}")

    for prev_label, cur_label in zip(labels, labels[1:]):
        for row in states.itertuples(index=False):
            src_state = getattr(row, prev_label)
            dst_state = getattr(row, cur_label)
            add_link(f"{prev_label}-{src_state}", f"{cur_label}-{dst_state}")

    links = [
        {"source": src, "target": dst, "value": int(value)}
        for (src, dst), value in sorted(link_counter.items(), key=lambda kv: (-kv[1], kv[0]))
        if value > 0
    ]
    used = {link["source"] for link in links} | {link["target"] for link in links}
    nodes = [{"name": name} for name in node_names if name in used]

    return {
        "root": ROOT_NODE,
        "assessment_nodes": [
            {"label": label, "assessment_id": str(aid), "due_week": int(week)}
            for label, aid, week in zip(
                core_ass["node_label"], core_ass["id_assessment"], core_ass["week"]
            )
        ],
        "states": STATE_ORDER,
        "nodes": nodes,
        "links": links,
    }


def build_resource_comparison(course_students: pd.DataFrame, activity: pd.DataFrame) -> list[dict]:
    """计算优生组（Pass/Distinction）与困难组（Fail/Withdrawn）六大类资源的生均点击量。"""
    grouped = course_students[["id_student", "final_result"]].copy()
    grouped["group"] = grouped["final_result"].map(
        lambda r: "pass" if r in PASS_RESULTS else ("fail" if r in FAIL_RESULTS else None)
    )
    grouped = grouped[grouped["group"].notna()]

    clicks = activity.merge(grouped[["id_student", "group"]], on="id_student", how="inner")
    clicks = clicks[clicks["activity_type"].isin(RESOURCE_TYPES)]

    # 先按学生汇总（同一学生同一资源类型只有一行，这里做兜底求和）
    per_student = clicks.groupby(["group", "activity_type", "id_student"], as_index=False)[
        "total_clicks"
    ].sum()

    group_sizes = grouped.groupby("group")["id_student"].nunique()

    result: list[dict] = []
    for activity_type, label in RESOURCE_TYPES.items():
        row: dict = {"activity_type": activity_type, "label": label}
        for group, key in (("pass", "pass_avg_clicks"), ("fail", "fail_avg_clicks")):
            subset = per_student[(per_student["group"] == group) & (per_student["activity_type"] == activity_type)]
            total = float(subset["total_clicks"].sum())
            size = int(group_sizes.get(group, 0))
            row[key] = round(total / size, 2) if size else 0.0
        pass_avg = row["pass_avg_clicks"]
        fail_avg = row["fail_avg_clicks"]
        row["ratio"] = round(pass_avg / fail_avg, 2) if fail_avg > 0 else None
        result.append(row)

    return result


def generate_for_course(course_key: str, tables: dict[str, pd.DataFrame]) -> dict:
    """生成单个班次的 assessment_resource.json 内容。"""
    students = tables["students"]
    assessments = tables["assessments"]
    student_assessment = tables["student_assessment"]
    activity = tables["activity"]

    course_students = students[students["course_key"] == course_key].copy()
    course_ass = assessments[assessments["course_key"] == course_key].copy()
    course_sa = student_assessment[student_assessment["course_key"] == course_key].copy()
    course_activity = activity[activity["course_key"] == course_key].copy()

    if course_students.empty or course_ass.empty:
        raise ValueError(f"{course_key} 缺少学生或考核数据，请先确认 00_clean_base.py 已跑通")

    core_ass = pick_core_assessments(course_ass, course_sa)
    states = build_student_states(course_students, core_ass, course_sa)
    sankey = build_sankey(states, core_ass)
    resource_comparison = build_resource_comparison(course_students, course_activity)

    result_counts = course_students["final_result"].value_counts().to_dict()

    return {
        "course_key": course_key,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "student_total": int(len(course_students)),
        "final_result_counts": {str(k): int(v) for k, v in result_counts.items()},
        "sankey": sankey,
        "resource_comparison": resource_comparison,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="生成考核节点流失与资源对比数据")
    parser.add_argument(
        "--courses",
        nargs="+",
        default=None,
        help="要生成的班次列表（如 FFF_2014J BBB_2014J），缺省为清洗表中出现的全部班次",
    )
    args = parser.parse_args()

    tables = load_clean_tables()
    available = sorted(tables["students"]["course_key"].unique().tolist())
    targets = args.courses or available

    missing = [c for c in targets if c not in available]
    if missing:
        raise ValueError(f"以下班次不在清洗表中: {missing}，可选项: {available}")

    print(f"目标班次: {targets}")
    for course_key in targets:
        payload = generate_for_course(course_key, tables)
        out_dir = PUBLIC_DATA_DIR / course_key
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / "assessment_resource.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        link_total = sum(link["value"] for link in payload["sankey"]["links"])
        print(
            f"[{course_key}] 学生 {payload['student_total']} 人，"
            f"桑基节点 {len(payload['sankey']['nodes'])} 个 / 流向 {len(payload['sankey']['links'])} 条 / 累计 {link_total} 人次"
        )
        for item in payload["resource_comparison"]:
            print(
                f"    {item['label']}: 优生 {item['pass_avg_clicks']} vs 困难 {item['fail_avg_clicks']}"
                f"（倍数 {item['ratio']}）"
            )
    print("生成完成")


if __name__ == "__main__":
    main()
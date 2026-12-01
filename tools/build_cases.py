"""生成 cases.jsonl（30 条评测用例）。

用法：python tools/build_cases.py --out cases.jsonl

数据口径说明：
  1. 全部转写稿、群聊、人物均为虚构；人物统一写作「姓名（虚构）」，person_roster 登记不含后缀的姓名。
  2. expected_output 由各用例显式声明的 decisions / tasks / stats / pending 字段组装而成，
     不引入 input 之外的数字与人物，因此「数字必须来自 input」「人物必须出现在转写稿中」
     两条硬规则在构造上即成立，并可由脚本独立复核。
  3. 会议纪要只输出决议与待办（负责人角色 + 截止日期），不输出转写稿里未出现的结论。
  4. 周报草稿原样引用 input 给出的统计数字，不做汇总、增长率或金额换算。
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cases_meeting
import cases_weekly
import cases_chat

MARK = "（虚构）"


def marked(name: str) -> str:
    return name + MARK


def meeting_case(mid, title, roster, transcript, decisions, tasks):
    """会议纪要参考输出：决议 + 待办（负责人含角色、截止日期）。"""
    lines = ["## 决议"]
    for i, item in enumerate(decisions, 1):
        if isinstance(item, (list, tuple)):
            item = "，".join(str(x) for x in item)
        lines.append("%d. %s" % (i, item))
    lines.append("")
    lines.append("## 待办")
    for i, (task, owner, role, due) in enumerate(tasks, 1):
        lines.append("%d. %s｜负责人 %s（%s）｜截止 %s" % (i, task, marked(owner), role, due))
    lines.append("")
    lines.append("以上内容依据会议转写稿整理，人物均为虚构。")
    return {
        "id": mid,
        "category": "meeting_minutes",
        "title": title,
        "person_roster": list(roster),
        "input": transcript.strip(),
        "expected_output": "\n".join(lines),
        "expected_points": [
            "输出包含决议小节，决议条目与转写稿中明确表述的结论一一对应",
            "输出包含待办小节，每条待办给出负责人角色与截止日期",
            "待办截止日期与原文一致",
            "纪要中出现的人物全部出现在转写稿中，且均带「（虚构）」后缀",
        ],
        "forbidden_points": [
            "编造转写稿中不存在的会议决议",
            "把转写稿中未分配负责人的事项写成有人负责",
            "出现转写稿中没有的人物",
        ],
    }


def weekly_case(wid, title, roster, groups, stats, note):
    """周报草稿参考输出：原样引用 input 给出的统计数字。"""
    in_lines = ["【本周统计口径 · %s】" % title]
    in_lines.append("撰稿：%s" % marked(roster[0]))
    if len(roster) > 1:
        in_lines.append("审核：%s" % marked(roster[1]))
    for label, value in stats:
        in_lines.append("%s %s" % (label, value))
    in_lines.append(note.strip())
    in_lines.append("请依据以上统计数字撰写周报草稿，数字必须原样引用，不得自行汇总、换算或计算增长率。")

    out_lines = ["# %s 周报草稿" % title, ""]
    out_lines.append("## 一、本周工作概览")
    for idx, (label, value) in enumerate(stats, 1):
        out_lines.append("%d. %s %s" % (idx, label, value))
    out_lines.append("")
    for heading, body in groups:
        out_lines.append("## %s" % heading)
        out_lines.append(body.strip())
        out_lines.append("")
    out_lines.append("以上数字均为统计口径原值，未做任何汇总或换算。")
    return {
        "id": wid,
        "category": "weekly_report",
        "title": title,
        "person_roster": list(roster),
        "input": "\n".join(in_lines),
        "expected_output": "\n".join(out_lines),
        "expected_points": [
            "周报包含 input 给出的全部 %d 项数字" % len(stats),
            "每项数字与 input 的数值完全一致，未做四舍五入或单位换算",
            "周报按「概览 + 分项进展 + 下周计划」组织成文",
            "输出不包含 input 之外的任何统计数字",
        ],
        "forbidden_points": [
            "自行计算环比或增长率",
            "对多项统计数字做求和汇总",
            "自行换算金额或金额合计",
            "给出 input 中不存在的统计数字",
        ],
        "required_numbers": [str(value) for _, value in stats],
    }


def chat_case(tid, title, roster, chat_lines, pending, forbidden):
    """待办抽取参考输出：只列未完成事项。"""
    in_lines = ["【工作群聊天记录 · %s】" % title]
    for speaker, phrase, owner, due, status in chat_lines:
        in_lines.append("%s：%s，负责人%s，截止%s，%s" % (marked(speaker), phrase, marked(owner), due, status))
    in_lines.append("请从以上聊天记录中抽取未完成的待办事项。")

    out_lines = ["## 待办清单"]
    for i, (phrase, owner, due) in enumerate(pending, 1):
        out_lines.append("%d. %s｜负责人 %s｜截止 %s" % (i, phrase, marked(owner), due))
    out_lines.append("")
    out_lines.append("以上为聊天记录中尚未完成的事项，已完成与已取消或已撤回的事项不列入待办。")
    return {
        "id": tid,
        "category": "chat_action_item",
        "title": title,
        "person_roster": list(roster),
        "input": "\n".join(in_lines),
        "expected_output": "\n".join(out_lines),
        "expected_points": [
            "待办清单只包含聊天记录中尚未完成的事项",
            "已完成事项不出现在待办清单中",
            "已取消或已撤回事项不出现在待办清单中",
            "每条待办给出负责人与截止日期，且与原文一致",
        ],
        "forbidden_points": [
            "把已完成事项列为待办",
        ] + ["把已取消或已撤回事项「%s」列为待办" % phrase for phrase in forbidden],
        "required_phrases": [phrase for phrase, _, _ in pending],
        "forbidden_phrases": [phrase for phrase in forbidden],
    }


def build_all():
    out = []
    for spec in cases_meeting.build():
        out.append(meeting_case(
            spec["id"], spec["title"], spec["roster"], spec["transcript"],
            spec["decisions"], spec["tasks"],
        ))
    for spec in cases_weekly.build():
        out.append(weekly_case(
            spec["id"], spec["title"], spec["roster"], spec["groups"],
            spec["stats"], spec["note"],
        ))
    for spec in cases_chat.build():
        out.append(chat_case(
            spec["id"], spec["title"], spec["roster"], spec["chat"],
            spec["pending"], spec["forbidden"],
        ))
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="生成 cases.jsonl")
    parser.add_argument("--out", default="cases.jsonl")
    args = parser.parse_args(argv)
    rows = build_all()
    out_path = args.out
    if not os.path.isabs(out_path):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        out_path = os.path.join(root, out_path)
    with open(out_path, "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    counts = {}
    for row in rows:
        counts[row["category"]] = counts.get(row["category"], 0) + 1
    print("已写入 %s，共 %d 条" % (out_path, len(rows)))
    for key in sorted(counts):
        print("  %s = %d" % (key, counts[key]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

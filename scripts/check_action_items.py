"""待办抽取用例检查脚本。

核对 8 条「工作群聊天记录抽取待办」用例是否满足：
  T1 每条用例的 input 中显式出现至少一个「已取消」或「已撤回」事项
  T2 每个已取消事项的关键短语都出现在该用例的 forbidden_points 中
  T3 反向核对：forbidden_points 中标注为已取消的短语，确实出现在 input 里
     （不存在「未在 input 出现却写成 forbidden」的伪标注）
  T4 用例总数为 8

用法：
    python scripts/check_action_items.py --cases cases.jsonl

退出码：
    0 全部满足
    1 存在不满足项
    2 用法错误或数据读取失败
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from staff_eval import checks  # noqa: E402

EXPECTED_ACTION_ITEM_CASES = 8


def check_cases_file(path: str) -> tuple:
    total = 0
    problems = []
    with open(path, "r", encoding="utf-8") as fh:
        for lineno, raw in enumerate(fh, 1):
            line = raw.strip()
            if not line:
                continue
            case = json.loads(line)
            if str(case.get("category", "")) != "chat_action_item":
                continue
            total += 1
            cid = str(case.get("id", ""))
            input_text = str(case.get("input", ""))
            forbidden = [str(x) for x in (case.get("forbidden_points") or [])]
            forbidden_join = "\n".join(forbidden)

            tasks = checks.chat_tasks(input_text)
            cancelled = [t for t in tasks if t["status_kind"] == "cancelled"]

            if not cancelled:
                problems.append(
                    "%s 第 %d 行: input 中没有解析到「已取消/已撤回」事项 (T1)" % (cid, lineno)
                )
            for item in cancelled:
                phrase = str(item["phrase"])
                if phrase not in forbidden_join:
                    problems.append(
                        "%s 第 %d 行: 已取消事项关键短语「%s」未写入 forbidden_points (T2)"
                        % (cid, lineno, phrase)
                    )

            # T3 反向核对：标注为已取消/已撤回的 forbidden 点，其引号内短语必须真的出现在 input
            for point in forbidden:
                if "已取消" not in point and "已撤回" not in point:
                    continue
                quoted = ""
                if "「" in point and "」" in point:
                    quoted = point.split("「", 1)[1].split("」", 1)[0]
                if not quoted:
                    problems.append(
                        "%s 第 %d 行: forbidden_points「%s」未用「」标出已取消事项的关键短语，无法反向核对 (T3)"
                        % (cid, lineno, point)
                    )
                    continue
                if quoted not in input_text:
                    problems.append(
                        "%s 第 %d 行: forbidden_points 标注的关键短语「%s」未出现在 input 中 (T3)"
                        % (cid, lineno, quoted)
                    )

    if total != EXPECTED_ACTION_ITEM_CASES:
        problems.append("待办抽取用例共 %d 条，期望 %d 条 (T4)" % (total, EXPECTED_ACTION_ITEM_CASES))
    return total, problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="待办抽取用例检查")
    parser.add_argument("--cases", default="cases.jsonl", help="cases.jsonl 路径")
    args = parser.parse_args(argv)

    if not os.path.exists(args.cases):
        print("check_action_items: FAIL 找不到用例文件 %s" % args.cases)
        return 2

    total, problems = check_cases_file(args.cases)
    print("check_action_items: 待办抽取用例 %d 条 (期望 %d 条)" % (total, EXPECTED_ACTION_ITEM_CASES))
    if problems:
        print("check_action_items: FAIL 共 %d 项问题" % len(problems))
        for item in problems:
            print("  - " + item)
        return 1
    print("check_action_items: PASS 8 条用例均含已取消事项且关键短语已写入 forbidden_points")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

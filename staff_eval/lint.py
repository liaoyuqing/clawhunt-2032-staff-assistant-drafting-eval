"""eval-lint：评测集结构校验。

校验项：
  L01 用例总数与 suite.yaml 声明一致（本套件为 30）
  L02 三类分布与 suite.yaml 声明一致（12 / 10 / 8）
  L03 必填字段齐全且非空
  L04 id 唯一
  L05 expected_points 非空
  L06 周报用例必须声明 required_numbers（统计数字）
  L07 待办用例必须声明 required_phrases / forbidden_phrases
  L08 人物名单中的每个名字在 input 中都必须带「（虚构）」后缀
  L09 会议纪要用例的参考输出必须含决议与待办小节
  L10 input 不得为空、expected_output 不得为空
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Tuple

from . import cases as cases_mod
from . import checks

EXPECTED_COUNTS = {
    "meeting_minutes": 12,
    "weekly_report": 10,
    "chat_action_item": 8,
}
TOTAL = 30

REQUIRED_FIELDS = (
    "id",
    "category",
    "title",
    "input",
    "expected_output",
    "expected_points",
    "forbidden_points",
)


def lint_case(case: Dict[str, Any]) -> List[str]:
    problems: List[str] = []
    cid = str(case.get("id", "<no-id>"))
    for field in REQUIRED_FIELDS:
        value = case.get(field)
        if value is None or (isinstance(value, (str, list, dict)) and len(value) == 0):
            problems.append("[L03] %s 缺少必填字段 %s" % (cid, field))
    if not str(case.get("input", "")).strip():
        problems.append("[L10] %s input 为空" % cid)
    if not str(case.get("expected_output", "")).strip():
        problems.append("[L10] %s expected_output 为空" % cid)
    if not case.get("expected_points"):
        problems.append("[L05] %s expected_points 为空" % cid)
    category = str(case.get("category", ""))
    if category == "weekly_report" and not case.get("required_numbers"):
        problems.append("[L06] %s 周报用例必须声明 required_numbers" % cid)
    if category == "chat_action_item":
        if not case.get("required_phrases"):
            problems.append("[L07] %s 待办用例必须声明 required_phrases" % cid)
        if not case.get("forbidden_phrases"):
            problems.append("[L07] %s 待办用例必须声明 forbidden_phrases" % cid)
    if category == "meeting_minutes":
        out = str(case.get("expected_output", ""))
        for section in ("决议", "待办"):
            if section not in out:
                problems.append("[L09] %s 参考输出缺少「%s」小节" % (cid, section))
    roster = [str(x) for x in (case.get("person_roster") or [])]
    input_text = str(case.get("input", ""))
    for name in roster:
        if name not in input_text:
            problems.append("[L08] %s 人物 %s 未出现在 input" % (cid, name))
            continue
        for hit in checks._roster_hits(input_text, [name]):
            if not checks._is_marked(input_text, name, hit[1]):
                problems.append(
                    "[L08] %s 人物 %s 在 input 中出现但未带「（虚构）」后缀" % (cid, name)
                )
                break
    return problems


def lint_dataset(cases: List[Dict[str, Any]]) -> Tuple[List[str], Dict[str, Any]]:
    problems: List[str] = []
    stats: Dict[str, Any] = {}
    if len(cases) != TOTAL:
        problems.append("[L01] 用例总数为 %d，期望 %d" % (len(cases), TOTAL))
    counts = cases_mod.category_counts(cases)
    stats["category_counts"] = counts
    for category, expected in EXPECTED_COUNTS.items():
        actual = counts.get(category, 0)
        if actual != expected:
            problems.append(
                "[L02] 类别 %s 实际 %d 条，期望 %d 条" % (category, actual, expected)
            )
    extra = sorted(set(counts) - set(EXPECTED_COUNTS))
    if extra:
        problems.append("[L02] 出现未声明的类别: %s" % ", ".join(extra))
    seen: Dict[str, int] = {}
    for case in cases:
        cid = str(case.get("id", ""))
        seen[cid] = seen.get(cid, 0) + 1
        problems.extend(lint_case(case))
    for cid, n in sorted(seen.items()):
        if n > 1:
            problems.append("[L04] id %s 重复出现 %d 次" % (cid, n))
    stats["total"] = len(cases)
    stats["unique_ids"] = len(seen)
    return problems, stats


def main(argv: List[str]) -> int:
    cases = cases_mod.load_cases()
    problems, stats = lint_dataset(cases)
    print("eval-lint: suite=staff_assistant.drafting")
    print("eval-lint: 用例总数 = %d (期望 30)" % stats["total"])
    for category, expected in sorted(EXPECTED_COUNTS.items()):
        print(
            "eval-lint: 类别 %s = %d (期望 %d)"
            % (category, stats["category_counts"].get(category, 0), expected)
        )
    print("eval-lint: 唯一 id 数 = %d" % stats["unique_ids"])
    if problems:
        print("eval-lint: FAIL 共 %d 项问题" % len(problems))
        for item in problems:
            print("  - " + item)
        return 1
    print("eval-lint: PASS 全部结构校验通过")
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(main(sys.argv[1:]))

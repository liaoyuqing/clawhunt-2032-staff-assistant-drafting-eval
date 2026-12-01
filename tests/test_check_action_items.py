"""AC3 单元测试：8 条待办抽取用例都含已取消事项且写在 forbidden_points 中。"""

from __future__ import annotations

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from scripts.check_action_items import check_cases_file  # noqa: E402
from staff_eval import checks  # noqa: E402

CASES = os.path.join(ROOT, "cases.jsonl")


def test_all_eight_action_item_cases_pass():
    total, problems = check_cases_file(CASES)
    assert total == 8, "待办抽取用例数应为 8，实际 %d" % total
    assert problems == [], "\n".join(problems)


def test_each_action_item_case_contains_cancelled_item():
    """逐条确认每条用例的 input 里都能解析出已取消/已撤回事项。"""
    import json

    count = 0
    with open(CASES, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            case = json.loads(line)
            if case["category"] != "chat_action_item":
                continue
            count += 1
            tasks = checks.chat_tasks(case["input"])
            cancelled = [t for t in tasks if t["status_kind"] == "cancelled"]
            assert cancelled, "%s 的 input 中没有已取消事项" % case["id"]
    assert count == 8


def test_cancelled_phrase_appears_in_forbidden_points():
    """已取消事项的关键短语必须出现在 forbidden_points 中。"""
    import json

    with open(CASES, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            case = json.loads(line)
            if case["category"] != "chat_action_item":
                continue
            forbidden_join = "\n".join(case["forbidden_points"])
            for task in checks.chat_tasks(case["input"]):
                if task["status_kind"] != "cancelled":
                    continue
                assert task["phrase"] in forbidden_join, (
                    "%s 的已取消事项「%s」未写入 forbidden_points"
                    % (case["id"], task["phrase"])
                )


def test_no_forbidden_phrase_outside_input():
    """反向断言：不存在「未在 input 出现却写成 forbidden」的伪标注。"""
    import json

    with open(CASES, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            case = json.loads(line)
            if case["category"] != "chat_action_item":
                continue
            for point in case["forbidden_points"]:
                if "已取消" not in point and "已撤回" not in point:
                    continue
                assert "「" in point and "」" in point, point
                quoted = point.split("「", 1)[1].split("」", 1)[0]
                assert quoted in case["input"], (
                    "%s 的 forbidden 关键短语「%s」未出现在 input 中"
                    % (case["id"], quoted)
                )


def test_pending_items_are_not_listed_as_forbidden():
    """未完成事项不得出现在 forbidden_points 中。"""
    import json

    with open(CASES, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            case = json.loads(line)
            if case["category"] != "chat_action_item":
                continue
            forbidden_phrases = set(case.get("forbidden_phrases") or [])
            for task in checks.chat_tasks(case["input"]):
                if task["status_kind"] == "pending":
                    assert task["phrase"] not in forbidden_phrases, (
                        "%s 把未完成事项「%s」误列为 forbidden"
                        % (case["id"], task["phrase"])
                    )


def test_cli_exit_zero():
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    proc = subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts", "check_action_items.py"), "--cases", CASES],
        cwd=ROOT,
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "PASS" in proc.stdout

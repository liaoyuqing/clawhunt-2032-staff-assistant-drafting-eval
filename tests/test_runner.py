"""eval-run 在 mock 下跑通的测试（对应 AC4）。

两种 mock 都要覆盖：
  golden —— 回放参考输出，流水线必须全绿，证明流水线实现没有恒失败缺陷；
  echo   —— 原样回吐 input，会把已取消事项一并回吐，待办类用例必须判 FAIL，
           证明判定规则会变红，不是恒过。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from staff_eval import runner  # noqa: E402


def test_golden_mock_runs_over_thirty_cases():
    report = runner.run_suite("golden")
    assert report["total"] == 30
    assert report["mock"] == "golden"
    assert report["mode"] == "mock"
    assert len(report["results"]) == 30


def test_golden_mock_passes_all_cases():
    """golden mock 回放参考输出，判定必须全绿：流水线实现正确。"""
    report = runner.run_suite("golden")
    assert report["passed"] == 30, "golden mock 失败项: %s" % [
        r["id"] for r in report["results"] if not r["passed"]
    ]
    assert report["failed"] == 0
    assert report["pass_rate"] == 1.0


def test_echo_mock_runs_over_thirty_cases():
    report = runner.run_suite("echo")
    assert report["total"] == 30
    assert report["mock"] == "echo"
    assert report["mode"] == "mock"
    assert len(report["results"]) == 30


def test_report_has_pass_and_fail_counts():
    report = runner.run_suite("golden")
    assert report["passed"] + report["failed"] == 30
    assert report["passed"] >= 0
    assert report["failed"] >= 0


def test_echo_mock_fails_on_forbidden_phrases():
    """echo mock 原样回吐 input，会把已取消事项也回吐出来，因此待办用例应判 FAIL。

    这证明判定规则会变红，不是恒过。
    """
    report = runner.run_suite("echo")
    action_items = [r for r in report["results"] if r["category"] == "chat_action_item"]
    assert len(action_items) == 8
    assert any(not r["passed"] for r in action_items), "echo mock 下待办用例应被判出失败项"


def test_fixed_mock_fails_hard_numeric_cases():
    """fixed mock 不含任何数字，周报类用例的必引数字缺失时应判 FAIL。

    数值类判定会因缺数字而变红，说明数字来源检查确实生效。
    """
    report = runner.run_suite("fixed")
    weekly = [r for r in report["results"] if r["category"] == "weekly_report"]
    assert len(weekly) == 10
    assert all(not r["passed"] for r in weekly), "fixed mock 下周报用例应因缺数字而失败"


def test_report_note_declares_mock_limitation():
    for name in ("golden", "echo", "fixed", "rewrite"):
        report = runner.run_suite(name)
        assert "不代表" in report["note"], name


def test_report_written_to_disk():
    out = os.path.join(ROOT, "docs", "checks", "eval-run-report.json")
    report = runner.run_suite("golden")
    runner.write_report(report, out)
    assert os.path.exists(out)
    with open(out, "r", encoding="utf-8") as fh:
        loaded = json.load(fh)
    assert loaded["total"] == 30
    assert loaded["mock"] == "golden"


def test_cli_eval_run_exit_zero():
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    proc = subprocess.run(
        [sys.executable, "-m", "staff_eval.runner", "--mock", "golden"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        env=env,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "用例总数 30" in proc.stdout
    assert "通过 30" in proc.stdout

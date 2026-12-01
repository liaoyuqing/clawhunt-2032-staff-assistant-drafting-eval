"""eval-run：在 echo mock 下跑通评测流水线并生成报告。

被测模型用 mock 替身实现，接口与真实模型一致：
    mock(prompt: str, case: dict) -> str

提供三种 mock：
  echo     原样回吐用例 input（不做任何加工）
  fixed   回吐固定字符串
  rewrite 回吐一段拼接文本（默认「草稿：」+ input 首行）

runner 只做三件事：
  1. 调用 mock 取得模型输出
  2. 用 staff_eval.checks 的确定性规则复核该输出
  3. 汇总为报告（通过数 / 失败数 / 每条用例判定）

报告如实标注 mock 模式，说明判定结果不代表真实模型能力。
"""

from __future__ import annotations

import json
import os
from typing import Any, Callable, Dict, List

from . import cases as cases_mod
from . import checks


MOCK_NOTE = {
    "golden": "golden mock 回放参考输出，评测流水线必须全绿；该结果用于验证流水线实现正确，不代表任何真实模型能力。",
    "echo": "echo mock 原样回吐 input，会把已取消事项一并回吐，待办类用例因此判 FAIL；"
            "这是证明判定规则会变红的反向对照，该结果不代表模型能力。",
    "fixed": "fixed mock 回吐固定字符串，不含任何统计数字，数值类判定会变红；"
             "该结果不代表模型能力。",
    "rewrite": "rewrite mock 只回吐 input 首行，输出不完整，判定会变红；该结果不代表模型能力。",
}


def mock_echo(prompt: str, case: Dict[str, Any]) -> str:
    """原样回吐 input。"""
    return str(case.get("input", ""))


def mock_fixed(prompt: str, case: Dict[str, Any]) -> str:
    """回吐固定字符串（与用例无关）。"""
    return "这是一段固定的回吐文本，不含任何统计数字。"


def mock_rewrite(prompt: str, case: Dict[str, Any]) -> str:
    """把 input 首行拼接到固定前缀后面。"""
    first = str(case.get("input", "")).splitlines()
    head = first[0] if first else ""
    return "草稿：" + head


def mock_golden(prompt: str, case: Dict[str, Any]) -> str:
    """回放用例的参考输出（oracle）。

    这是被测对象「完全正确」时的表现：评测流水线对它必须全绿，
    用来证明流水线本身没有恒失败的实现缺陷。
    """
    return str(case.get("expected_output", ""))


MOCKS: Dict[str, Callable[[str, Dict[str, Any]], str]] = {
    "echo": mock_echo,
    "fixed": mock_fixed,
    "rewrite": mock_rewrite,
    "golden": mock_golden,
}


def judge_case(case: Dict[str, Any], output: str) -> Dict[str, Any]:
    """对一条模型输出做确定性判定。"""
    payload = dict(case)
    payload["expected_output"] = output
    findings: List[Dict[str, Any]] = []
    findings.extend(checks.case_number_findings(payload))
    findings.extend(checks.case_people_findings(payload))
    for phrase in case.get("required_phrases") or []:
        if str(phrase) not in output:
            findings.append({"kind": "missing_required", "value": str(phrase), "context": ""})
    for phrase in case.get("forbidden_phrases") or []:
        if str(phrase) in output:
            findings.append({"kind": "present_forbidden", "value": str(phrase), "context": ""})
    return {
        "id": case.get("id"),
        "category": case.get("category"),
        "passed": not findings,
        "finding_count": len(findings),
        "findings": findings,
    }


def run_suite(mock_name: str = "golden", cases: List[Dict[str, Any]] = None) -> Dict[str, Any]:
    if mock_name not in MOCKS:
        raise ValueError("未知 mock: %s（可选 %s）" % (mock_name, ", ".join(sorted(MOCKS))))
    mock = MOCKS[mock_name]
    if cases is None:
        cases = cases_mod.load_cases()
    results: List[Dict[str, Any]] = []
    for case in cases:
        prompt = "请根据以下材料生成内部文档：\n" + str(case.get("input", ""))
        output = mock(prompt, case)
        result = judge_case(case, output)
        result["output_chars"] = len(output)
        results.append(result)
    passed = sum(1 for r in results if r["passed"])
    failed = len(results) - passed
    return {
        "suite": "staff_assistant.drafting",
        "mock": mock_name,
        "mode": "mock",
        "total": len(results),
        "passed": passed,
        "failed": failed,
        "pass_rate": round(passed / len(results), 4) if results else 0.0,
        "note": MOCK_NOTE.get(mock_name, "mock 模式下判定结果不代表模型能力，仅用于验证评测流水线与判定规则可跑通。"),
        "results": results,
    }


def write_report(report: Dict[str, Any], path: str) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)


def render_text_report(report: Dict[str, Any]) -> str:
    lines: List[str] = []
    lines.append("eval-run 报告 · suite=%s" % report["suite"])
    lines.append("mock 模式: %s" % report["mock"])
    lines.append("说明: %s" % report["note"])
    lines.append(
        "用例总数 %d | 通过 %d | 失败 %d | 通过率 %.4f"
        % (report["total"], report["passed"], report["failed"], report["pass_rate"])
    )
    lines.append("")
    lines.append("%-24s %-16s %-6s %-8s %s" % ("用例 id", "类别", "判定", "问题数", "首个问题"))
    lines.append("-" * 100)
    for item in report["results"]:
        first = ""
        if item["findings"]:
            f = item["findings"][0]
            first = "%s %s" % (f.get("kind"), f.get("value"))
        lines.append(
            "%-24s %-16s %-6s %-8d %s"
            % (
                str(item["id"]),
                str(item["category"]),
                "PASS" if item["passed"] else "FAIL",
                item["finding_count"],
                first,
            )
        )
    return "\n".join(lines)


def main(argv: List[str]) -> int:
    mock_name = "golden"
    out_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "docs",
        "checks",
        "eval-run-report.json",
    )
    args = list(argv)
    while args:
        arg = args.pop(0)
        if arg == "--mock" and args:
            mock_name = args.pop(0)
        elif arg == "--out" and args:
            out_path = args.pop(0)
    report = run_suite(mock_name)
    write_report(report, out_path)
    print(render_text_report(report))
    print("")
    print("报告已写入: %s" % out_path)
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(main(sys.argv[1:]))

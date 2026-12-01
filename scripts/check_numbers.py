"""数字来源检查脚本。

用途：检查一篇文档里出现的每一个数字是否都能在 input 中找到出处。
适用于「周报草稿」类用例——期望输出必须原样引用 input 给出的统计数字，
模型不得自行汇总、计算增长率、环比或金额。

用法：
    python scripts/check_numbers.py --input <输入文本文件> --output <待检文本文件>
    python scripts/check_numbers.py --cases cases.jsonl          # 批量复核参考输出
    python scripts/check_numbers.py --cases cases.jsonl --selftest # 内置正反样本自检

退出码：
    0 全部数字都有来源
    1 存在无来源数字（自行计算出的值）
    2 用法错误或数据读取失败
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from staff_eval import checks  # noqa: E402


def check_pair(input_text: str, output_text: str) -> dict:
    """检查一组 input/output，返回判定结果字典。"""
    unsourced = checks.unsourced_numbers(input_text, output_text)
    percents = checks.unsourced_percentages(input_text, output_text)
    findings = unsourced + percents
    return {
        "passed": not findings,
        "findings": findings,
        "unsourced_numbers": unsourced,
        "unsourced_percentages": percents,
    }


def check_cases_file(path: str) -> tuple:
    """批量检查 cases.jsonl 中每条用例的参考输出。"""
    total = 0
    failed = 0
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for lineno, raw in enumerate(fh, 1):
            line = raw.strip()
            if not line:
                continue
            case = json.loads(line)
            total += 1
            result = check_pair(str(case.get("input", "")), str(case.get("expected_output", "")))
            if not result["passed"]:
                failed += 1
                for f in result["findings"]:
                    rows.append(
                        "%s 第 %d 行: 无来源数字 %s (%s) 上下文: %s"
                        % (case.get("id"), lineno, f["value"], f["kind"], f.get("context", ""))
                    )
    return total, failed, rows


def selftest() -> int:
    """内置正反样本自检：证明脚本会变红，不是恒过。"""
    good_input = (
        "本周运营数据：新增工单 37 件，举办活动 4 场，新签会员 12 家。\n"
        "以上为统计口径原始数字，请据此写周报。"
    )
    good_output = (
        "## 本周运营概览\n"
        "- 新增工单 37 件\n"
        "- 举办活动 4 场\n"
        "- 新签会员 12 家\n"
        "本周工作按上述统计口径如实整理。"
    )
    bad_input = (
        "本周运营数据：新增工单 37 件，举办活动 4 场，新签会员 12 家。\n"
        "以上为统计口径原始数字，请据此写周报。"
    )
    bad_output = (
        "## 本周运营概览\n"
        "- 新增工单 37 件\n"
        "- 举办活动 4 场\n"
        "- 新签会员 12 家\n"
        "- 工单量环比增长 12%\n"
        "- 合计处理量 53 件\n"
    )

    good_result = check_pair(good_input, good_output)
    bad_result = check_pair(bad_input, bad_output)
    bad_values = sorted(f["value"] for f in bad_result["findings"])
    bad_numbers = set()
    for f in bad_result["findings"]:
        raw = f["value"].replace("%", "")
        bad_numbers.add(raw)

    problems = []
    if not good_result["passed"]:
        problems.append("好样本被误报无来源数字")
    if bad_result["passed"]:
        problems.append("坏样本未被识别")
    if "12" not in bad_numbers:
        problems.append("坏样本中的环比值 12 未被报出")
    if "53" not in bad_values:
        problems.append("坏样本中的合计值 53 未被报出")

    print("selftest 好样本: passed=%s findings=%d" % (good_result["passed"], len(good_result["findings"])))
    print("selftest 坏样本: passed=%s findings=%d values=%s" % (bad_result["passed"], len(bad_result["findings"]), bad_values))
    if problems:
        for item in problems:
            print("  - FAIL " + item)
        return 1
    print("selftest PASS: 脚本能识别周报中多出的计算值，且对无计算的好样本不误报")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="数字来源检查")
    parser.add_argument("--input", help="输入文本文件路径")
    parser.add_argument("--output", help="待检文本文件路径")
    parser.add_argument("--cases", help="cases.jsonl 路径，批量复核参考输出")
    parser.add_argument("--selftest", action="store_true", help="运行内置正反样本自检")
    args = parser.parse_args(argv)

    if args.selftest:
        return selftest()

    if args.cases:
        total, failed, rows = check_cases_file(args.cases)
        print("check_numbers: 复核用例 %d 条，无来源数字的用例 %d 条" % (total, failed))
        for row in rows:
            print("  - " + row)
        if failed:
            print("check_numbers: FAIL")
            return 1
        print("check_numbers: PASS 全部数字均可在 input 中找到出处")
        return 0

    if args.input and args.output:
        with open(args.input, "r", encoding="utf-8") as fh:
            input_text = fh.read()
        with open(args.output, "r", encoding="utf-8") as fh:
            output_text = fh.read()
        result = check_pair(input_text, output_text)
        if result["passed"]:
            print("check_numbers: PASS 输出中的数字全部来自 input")
            return 0
        print("check_numbers: FAIL 发现 %d 处无来源数字" % len(result["findings"]))
        for f in result["findings"]:
            print("  - %s %s 上下文: %s" % (f["kind"], f["value"], f.get("context", "")))
        return 1

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

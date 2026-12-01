"""eval-pii-scan 命令行入口。

用法：
    python -m staff_eval.pii_scan --cases cases.jsonl

退出码：
    0 未命中任何个人信息 / 真实企业名
    1 存在命中
    2 数据读取失败
"""

from __future__ import annotations

import argparse
import sys
from typing import List

from . import cases as cases_mod
from . import pii as pii_mod


def main(argv: List[str] = None) -> int:
    parser = argparse.ArgumentParser(description="个人信息与真实企业名扫描")
    parser.add_argument("--cases", default="cases.jsonl", help="cases.jsonl 路径")
    args = parser.parse_args(argv)

    try:
        cases = cases_mod.load_cases(args.cases)
    except (OSError, ValueError) as exc:
        print("eval-pii-scan: FAIL 读取用例失败: %s" % exc)
        return 2

    total_findings = 0
    print("eval-pii-scan: suite=staff_assistant.drafting 扫描用例 %d 条" % len(cases))
    for case in cases:
        findings = pii_mod.scan_case(case)
        if findings:
            total_findings += len(findings)
            print("  - %s 命中 %d 项" % (case.get("id"), len(findings)))
            for f in findings:
                print(
                    "      [%s] %s %s 上下文: %s"
                    % (f["code"], f["kind"], f["value"], f.get("context", ""))
                )
    if total_findings:
        print("eval-pii-scan: FAIL 共 %d 处命中" % total_findings)
        return 1
    print(
        "eval-pii-scan: PASS 未发现手机号、邮箱、身份证、银行卡、IP、真实企业名或未标记人名"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

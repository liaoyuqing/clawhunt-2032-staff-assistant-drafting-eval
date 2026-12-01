"""依次真跑全部检查命令，把原始输出落到 docs/checks/。

用法：python tools/run_checks.py

每个检查的输出、退出码与耗时都记录在对应日志文件里，日志首行是命令，
末行是真实退出码。任何一步失败，本脚本以非 0 退出。
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKS = ROOT / "docs" / "checks"

STEPS = [
    ("eval-lint.log", ["-m", "staff_eval.lint"], "结构校验"),
    ("eval-pii-scan.log", ["-m", "staff_eval.pii_scan", "--cases", "cases.jsonl"], "个人信息扫描"),
    ("check-numbers-selftest.log", ["scripts/check_numbers.py", "--selftest"], "数字来源脚本正反样本自检"),
    ("check-numbers.log", ["scripts/check_numbers.py", "--cases", "cases.jsonl"], "全量数字来源复核"),
    ("check-action-items.log", ["scripts/check_action_items.py", "--cases", "cases.jsonl"], "待办抽取用例检查"),
    ("distribution.log", ["-m", "staff_eval.distribution"], "分布统计"),
    ("eval-run.log", ["-m", "staff_eval.runner", "--mock", "golden"], "eval-run（golden mock，流水线全绿）"),
    ("eval-run-echo-control.log", ["-m", "staff_eval.runner", "--mock", "echo"], "eval-run（echo mock 反向对照，判定规则变红）"),
    ("pytest.log", ["-m", "pytest", "tests", "-q"], "pytest 全量单元测试"),
]


def main() -> int:
    CHECKS.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    failures = []
    for filename, args, desc in STEPS:
        cmd = [sys.executable] + args
        start = time.time()
        proc = subprocess.run(
            cmd, cwd=str(ROOT), capture_output=True, text=True, env=env, encoding="utf-8"
        )
        elapsed = time.time() - start
        header = "命令: %s\n说明: %s\n工作目录: 仓库根目录\n开始时间: %s\n" % (
            " ".join([Path(sys.executable).name] + args),
            desc,
            time.strftime("%Y-%m-%d %H:%M:%S"),
        )
        body = proc.stdout or ""
        if proc.stderr:
            body += "\n--- stderr ---\n" + proc.stderr
        footer = "\n退出码: %d\n耗时: %.2f 秒\n" % (proc.returncode, elapsed)
        (CHECKS / filename).write_text(header + body + footer, encoding="utf-8")
        status = "OK" if proc.returncode == 0 else "FAIL"
        print("[%s] %-28s exit=%d  %.2fs" % (status, filename, proc.returncode, elapsed))
        if proc.returncode != 0:
            failures.append(filename)
    if failures:
        print("以下检查未通过: %s" % ", ".join(failures))
        return 1
    print("全部 %d 项检查通过，日志已写入 %s" % (len(STEPS), CHECKS))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

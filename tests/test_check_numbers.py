"""AC2 单元测试：数字来源检查脚本能识别周报中多出的计算值。

关键点：必须同时覆盖「坏样本被报出」与「好样本不误报」，
否则无法证明脚本不是恒过。
"""

from __future__ import annotations

import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from scripts.check_numbers import check_pair, selftest  # noqa: E402
from staff_eval import checks  # noqa: E402

GOOD_INPUT = (
    "本周运营数据：新增工单 37 件，举办活动 4 场，新签会员 12 家。\n"
    "以上为统计口径原始数字，请据此写周报。"
)

# 坏样本：input 只给 3 个工单/活动/会员数字，输出多出一个环比百分比和一个求和合计
BAD_OUTPUT = (
    "## 本周运营概览\n"
    "- 新增工单 37 件\n"
    "- 举办活动 4 场\n"
    "- 新签会员 12 家\n"
    "- 工单量环比增长 12%\n"
    "- 合计处理量 53 件\n"
)

GOOD_OUTPUT = (
    "## 本周运营概览\n"
    "- 新增工单 37 件\n"
    "- 举办活动 4 场\n"
    "- 新签会员 12 家\n"
    "本周工作按上述统计口径如实整理。"
)


def test_bad_sample_reports_computed_values():
    """坏样本：输出中的环比与合计必须被报为无来源数字。"""
    result = check_pair(GOOD_INPUT, BAD_OUTPUT)
    assert result["passed"] is False
    values = {f["value"].replace("%", "") for f in result["findings"]}
    assert "12" in values, "环比值 12 未被报出，实际报出: %s" % values
    assert "53" in values, "合计值 53 未被报出，实际报出: %s" % values


def test_bad_sample_has_percent_and_number_kinds():
    result = check_pair(GOOD_INPUT, BAD_OUTPUT)
    kinds = {f["kind"] for f in result["findings"]}
    assert "unsourced_percent" in kinds
    assert "unsourced_number" in kinds


def test_good_sample_has_no_findings():
    """好样本：原样引用全部数字，脚本不得误报。"""
    result = check_pair(GOOD_INPUT, GOOD_OUTPUT)
    assert result["passed"] is True
    assert result["findings"] == []


def test_script_is_not_always_green():
    """同一份 input，坏样本红、好样本绿，证明脚本会变红。"""
    assert check_pair(GOOD_INPUT, BAD_OUTPUT)["passed"] is False
    assert check_pair(GOOD_INPUT, GOOD_OUTPUT)["passed"] is True


def test_input_numbers_must_appear_in_output():
    """周报必须原样引用 input 给出的全部数字。"""
    missing = checks.missing_numbers(GOOD_INPUT, "本周新增工单 37 件。")
    values = {f["value"] for f in missing}
    assert "4" in values
    assert "12" in values


def test_percent_must_come_from_input():
    """input 未给出的百分数不能出现在输出。"""
    findings = checks.unsourced_percentages(GOOD_INPUT, "工单量环比增长 12%")
    assert len(findings) == 1
    assert findings[0]["value"] == "12%"


def test_percent_from_input_is_allowed():
    findings = checks.unsourced_percentages("完成率 12%", "本周完成率 12%")
    assert findings == []


def test_selftest_entrypoint_passes():
    assert selftest() == 0


def test_check_numbers_cli_exit_codes(tmp_path):
    """CLI：坏样本退出码 1，好样本退出码 0。"""
    import subprocess

    in_path = tmp_path / "in.txt"
    out_path = tmp_path / "out.txt"
    in_path.write_text(GOOD_INPUT, encoding="utf-8")
    out_path.write_text(BAD_OUTPUT, encoding="utf-8")
    cmd = [
        sys.executable,
        os.path.join(ROOT, "scripts", "check_numbers.py"),
        "--input",
        str(in_path),
        "--output",
        str(out_path),
    ]
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    bad = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env=env)
    assert bad.returncode == 1, bad.stdout + bad.stderr
    assert "12%" in bad.stdout

    out_path.write_text(GOOD_OUTPUT, encoding="utf-8")
    good = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env=env)
    assert good.returncode == 0, good.stdout + good.stderr


def test_thousand_separator_is_normalized():
    """千分位写法不应被判为无来源数字。"""
    result = check_pair("新增会员 1,200 家", "本周新增会员 1,200 家")
    assert result["passed"] is True


def test_dash_prefixed_number_is_not_exempt():
    """以破折号开头的统计数字不是结构性序号，必须仍然要求有出处。

    这是对结构性豁免范围的收窄回归：豁免只针对行首孤立的序号标记。
    """
    result = check_pair("新增工单 37 件", "- 合计处理量 53 件")
    assert result["passed"] is False
    values = {f["value"].replace("%", "") for f in result["findings"]}
    assert "53" in values


def test_bare_line_index_is_exempt_but_following_number_is_not():
    """行首孤立序号被豁免，序号后面的统计数字仍必须有出处。"""
    ok = check_pair("新增工单 37 件", "1. 新增工单 37 件")
    assert ok["passed"] is True
    bad = check_pair("新增工单 37 件", "1. 合计处理量 53 件")
    assert bad["passed"] is False
    values = {f["value"].replace("%", "") for f in bad["findings"]}
    assert "53" in values


def test_parenthesised_index_is_exempt():
    ok = check_pair("新增工单 37 件", "(1) 新增工单 37 件")
    assert ok["passed"] is True


def test_list_index_numbers_are_structural():
    """列表序号属于结构性数字，不应被判为无来源。"""
    result = check_pair("新增工单 37 件", "1. 新增工单 37 件\n2. 其他说明")
    assert result["passed"] is True

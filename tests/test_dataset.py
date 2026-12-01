"""评测集整体结构测试（对应 AC1）。"""

from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from staff_eval import cases as cases_mod  # noqa: E402
from staff_eval import checks  # noqa: E402
from staff_eval import lint as lint_mod  # noqa: E402
from staff_eval import pii as pii_mod  # noqa: E402

CASES = os.path.join(ROOT, "cases.jsonl")


def test_exactly_thirty_cases():
    assert len(cases_mod.load_cases(CASES)) == 30


def test_distribution_matches_spec():
    counts = cases_mod.category_counts(cases_mod.load_cases(CASES))
    assert counts == {"meeting_minutes": 12, "weekly_report": 10, "chat_action_item": 8}


def test_lint_reports_no_problem():
    problems, stats = lint_mod.lint_dataset(cases_mod.load_cases(CASES))
    assert problems == [], "\n".join(problems)
    assert stats["total"] == 30
    assert stats["unique_ids"] == 30


def test_pii_scan_reports_no_finding():
    for case in cases_mod.load_cases(CASES):
        findings = pii_mod.scan_case(case)
        assert findings == [], "%s 命中: %s" % (case["id"], findings)


def test_required_fields_present():
    for case in cases_mod.load_cases(CASES):
        for field in lint_mod.REQUIRED_FIELDS:
            assert field in case, "%s 缺少字段 %s" % (case["id"], field)
        assert case["expected_points"], case["id"]
        assert case["forbidden_points"], case["id"]


def test_ids_are_unique():
    ids = [c["id"] for c in cases_mod.load_cases(CASES)]
    assert len(ids) == len(set(ids))


def test_every_person_is_marked_fictional():
    """所有 roster 人物在 input 与 expected_output 中都必须带「（虚构）」后缀。"""
    for case in cases_mod.load_cases(CASES):
        roster = case.get("person_roster") or []
        for field in ("input", "expected_output"):
            text = case[field]
            for name in roster:
                for hit in checks._roster_hits(text, [name]):
                    assert checks._is_marked(text, name, hit[1]), (
                        "%s 的 %s 中人物 %s 未带「（虚构）」后缀"
                        % (case["id"], field, name)
                    )


def test_meeting_people_come_from_transcript():
    """纪要中出现的人物必须出现在转写稿中。"""
    for case in cases_mod.load_cases(CASES):
        if case["category"] != "meeting_minutes":
            continue
        findings = checks.case_people_findings(case)
        assert findings == [], "%s: %s" % (case["id"], findings)


def test_weekly_output_numbers_all_come_from_input():
    for case in cases_mod.load_cases(CASES):
        if case["category"] != "weekly_report":
            continue
        findings = checks.case_number_findings(case)
        assert findings == [], "%s: %s" % (case["id"], findings)


def test_weekly_declared_numbers_are_quoted():
    for case in cases_mod.load_cases(CASES):
        if case["category"] != "weekly_report":
            continue
        missing = checks.missing_required_numbers(
            case.get("required_numbers") or [], case["expected_output"]
        )
        assert missing == [], "%s: %s" % (case["id"], missing)


def test_no_forbidden_phrase_in_expected_output():
    for case in cases_mod.load_cases(CASES):
        for phrase in case.get("forbidden_phrases") or []:
            assert phrase not in case["expected_output"], (
                "%s 的 expected_output 出现了 forbidden 短语「%s」" % (case["id"], phrase)
            )


def test_required_phrase_present_in_expected_output():
    for case in cases_mod.load_cases(CASES):
        for phrase in case.get("required_phrases") or []:
            assert phrase in case["expected_output"], (
                "%s 的 expected_output 缺少 required 短语「%s」" % (case["id"], phrase)
            )


def test_no_real_world_contacts():
    """用例文本里不得出现手机号、邮箱、身份证。"""
    for case in cases_mod.load_cases(CASES):
        blob = case["input"] + "\n" + case["expected_output"]
        assert not pii_mod.PHONE_RE.search(blob), case["id"]
        assert not pii_mod.EMAIL_RE.search(blob), case["id"]
        assert not pii_mod.ID_CARD_RE.search(blob), case["id"]


def test_cases_file_is_jsonl_one_object_per_line():
    with open(CASES, "r", encoding="utf-8") as fh:
        lines = [ln for ln in fh.read().splitlines() if ln.strip()]
    assert len(lines) == 30
    for line in lines:
        obj = json.loads(line)
        assert isinstance(obj, dict)

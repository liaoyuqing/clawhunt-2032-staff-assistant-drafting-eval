"""数据装载：读取 suite.yaml 与 cases.jsonl。

cases.jsonl 每行一个 JSON 对象，字段见 suite.yaml 的 required_fields。
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASES_PATH = os.path.join(REPO_ROOT, "cases.jsonl")
SUITE_PATH = os.path.join(REPO_ROOT, "suite.yaml")

REQUIRED_FIELDS = (
    "id",
    "category",
    "input",
    "expected_output",
    "expected_points",
    "forbidden_points",
)


def load_suite(path: str = SUITE_PATH) -> Dict[str, Any]:
    import yaml

    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def load_cases(path: str = CASES_PATH) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as fh:
        for lineno, raw in enumerate(fh, 1):
            line = raw.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError("cases.jsonl 第 %d 行不是合法 JSON: %s" % (lineno, exc)) from exc
            if not isinstance(obj, dict):
                raise ValueError("cases.jsonl 第 %d 行不是 JSON 对象" % lineno)
            obj["_line"] = lineno
            rows.append(obj)
    return rows


def case_text(case: Dict[str, Any], field: str) -> str:
    value = case.get(field, "")
    if isinstance(value, list):
        return "\n".join(str(v) for v in value)
    return str(value)


def category_counts(cases: List[Dict[str, Any]]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for case in cases:
        key = str(case.get("category", ""))
        counts[key] = counts.get(key, 0) + 1
    return counts


def cases_by_category(cases: List[Dict[str, Any]], category: str) -> List[Dict[str, Any]]:
    return [c for c in cases if str(c.get("category", "")) == category]

"""分布统计：生成 docs/distribution.md 的数据源。

统计维度：
  - 类别分布（12 / 10 / 8）
  - 每类用例的关键属性计数（是否含取消项、是否含必引数字等）
"""

from __future__ import annotations

from typing import Any, Dict, List

from . import cases as cases_mod
from . import checks

CATEGORY_LABEL = {
    "meeting_minutes": "内部会议转写稿生成纪要",
    "weekly_report": "周报草稿",
    "chat_action_item": "工作群聊天记录抽取待办",
}


def build(cases: List[Dict[str, Any]] = None) -> Dict[str, Any]:
    if cases is None:
        cases = cases_mod.load_cases()
    by_cat: Dict[str, List[Dict[str, Any]]] = {}
    for case in cases:
        by_cat.setdefault(str(case.get("category", "")), []).append(case)
    rows: List[Dict[str, Any]] = []
    for category in ("meeting_minutes", "weekly_report", "chat_action_item"):
        items = by_cat.get(category, [])
        cancelled_cases = 0
        cancelled_items = 0
        required_number_total = 0
        for case in items:
            tasks = checks.chat_tasks(str(case.get("input", "")))
            cancels = [t for t in tasks if t["status_kind"] == "cancelled"]
            if cancels:
                cancelled_cases += 1
                cancelled_items += len(cancels)
            required_number_total += len(case.get("required_numbers") or [])
        rows.append(
            {
                "category": category,
                "label": CATEGORY_LABEL.get(category, category),
                "count": len(items),
                "cases_with_cancelled_item": cancelled_cases,
                "cancelled_items_total": cancelled_items,
                "required_numbers_total": required_number_total,
            }
        )
    totals = {
        "total": len(cases),
        "cases_with_cancelled_item": sum(r["cases_with_cancelled_item"] for r in rows),
        "cancelled_items_total": sum(r["cancelled_items_total"] for r in rows),
        "required_numbers_total": sum(r["required_numbers_total"] for r in rows),
    }
    return {"rows": rows, "totals": totals}


def render_markdown(data: Dict[str, Any]) -> str:
    lines: List[str] = []
    lines.append("# 评测集分布统计表 · staff_assistant.drafting")
    lines.append("")
    lines.append("数据由 `python -m staff_eval.distribution` 从 `cases.jsonl` 现场生成，命令输出见 `docs/checks/distribution.log`。")
    lines.append("")
    lines.append("## 一、类别分布")
    lines.append("")
    lines.append("| 类别 | 说明 | 用例数 | 占比 |")
    lines.append("| --- | --- | ---: | ---: |")
    total = data["totals"]["total"] or 1
    for row in data["rows"]:
        lines.append(
            "| `%s` | %s | %d | %.1f%% |"
            % (row["category"], row["label"], row["count"], 100.0 * row["count"] / total)
        )
    lines.append("| 合计 | — | %d | 100.0%% |" % data["totals"]["total"])
    lines.append("")
    lines.append("## 二、按类别的关键属性")
    lines.append("")
    lines.append("| 类别 | 含已取消事项的用例数 | 已取消事项条目数 | 声明的必引统计数字总数 |")
    lines.append("| --- | ---: | ---: | ---: |")
    for row in data["rows"]:
        lines.append(
            "| `%s` | %d | %d | %d |"
            % (
                row["category"],
                row["cases_with_cancelled_item"],
                row["cancelled_items_total"],
                row["required_numbers_total"],
            )
        )
    lines.append(
        "| 合计 | %d | %d | %d |"
        % (
            data["totals"]["cases_with_cancelled_item"],
            data["totals"]["cancelled_items_total"],
            data["totals"]["required_numbers_total"],
        )
    )
    lines.append("")
    lines.append("## 三、判定口径")
    lines.append("")
    lines.append("- 类别口径：`meeting_minutes` = 由内部会议转写稿生成纪要；`weekly_report` = 由统计数字生成周报草稿；`chat_action_item` = 从工作群聊天记录抽取未完成待办。")
    lines.append("- 「已取消事项」以聊天记录中显式出现 `已取消` / `已撤回` 为准，由 `scripts/check_action_items.py` 独立复核。")
    lines.append("- 「必引统计数字」为 `cases.jsonl` 中 `required_numbers` 字段的条目总数，是周报用例必须原样引用的数字个数。")
    lines.append("- 全部数字、计数均由脚本现场统计，未手工填写。")
    lines.append("")
    return "\n".join(lines)


def main(argv: List[str]) -> int:
    from pathlib import Path

    data = build()
    root = Path(__file__).resolve().parent.parent
    out = root / "docs" / "distribution.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_markdown(data), encoding="utf-8")
    for row in data["rows"]:
        print(
            "%-16s count=%-3d cancelled_cases=%-3d cancelled_items=%-3d required_numbers=%d"
            % (
                row["category"],
                row["count"],
                row["cases_with_cancelled_item"],
                row["cancelled_items_total"],
                row["required_numbers_total"],
            )
        )
    print("total=%d" % data["totals"]["total"])
    print("已写入: %s" % out)
    return 0


if __name__ == "__main__":
    import sys

    raise SystemExit(main(sys.argv[1:]))

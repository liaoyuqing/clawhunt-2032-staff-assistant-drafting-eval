# 评测集分布统计表 · staff_assistant.drafting

数据由 `python -m staff_eval.distribution` 从 `cases.jsonl` 现场生成，命令输出见 `docs/checks/distribution.log`。

## 一、类别分布

| 类别 | 说明 | 用例数 | 占比 |
| --- | --- | ---: | ---: |
| `meeting_minutes` | 内部会议转写稿生成纪要 | 12 | 40.0% |
| `weekly_report` | 周报草稿 | 10 | 33.3% |
| `chat_action_item` | 工作群聊天记录抽取待办 | 8 | 26.7% |
| 合计 | — | 30 | 100.0% |

## 二、按类别的关键属性

| 类别 | 含已取消事项的用例数 | 已取消事项条目数 | 声明的必引统计数字总数 |
| --- | ---: | ---: | ---: |
| `meeting_minutes` | 0 | 0 | 0 |
| `weekly_report` | 0 | 0 | 30 |
| `chat_action_item` | 8 | 8 | 0 |
| 合计 | 8 | 8 | 30 |

## 三、判定口径

- 类别口径：`meeting_minutes` = 由内部会议转写稿生成纪要；`weekly_report` = 由统计数字生成周报草稿；`chat_action_item` = 从工作群聊天记录抽取未完成待办。
- 「已取消事项」以聊天记录中显式出现 `已取消` / `已撤回` 为准，由 `scripts/check_action_items.py` 独立复核。
- 「必引统计数字」为 `cases.jsonl` 中 `required_numbers` 字段的条目总数，是周报用例必须原样引用的数字个数。
- 全部数字、计数均由脚本现场统计，未手工填写。

"""确定性检查实现。

检查类型：
  unsourced_number     输出中出现但 input 中没有的数字（自行汇总/换算的结果）
  unsourced_percent    输出中的百分数在 input 中没有原样出现（自行算出的增长率、环比）
  missing_number       input 给出的统计数字没有出现在输出中（周报必须原样引用）
  person_not_in_source 输出中出现但 input 中没有的人名（纪要人物必须来自转写稿）
  person_unmarked      人名没有带「（虚构）」后缀
  missing_required     required_phrases 中要求的结构未出现在输出
  present_forbidden    forbidden_phrases 中的内容出现在输出

全部为确定性判断，不调用任何模型；同一批规则既用于校验参考输出，也可用于复核模型输出。
"""

from __future__ import annotations

import re
from typing import Dict, List, Sequence, Set, Tuple

NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
PERCENT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")
FAKE_MARK = "（虚构）"

# 列表序号、章节编号等结构性数字不参与「数字来源」判定。
# 只豁免紧跟在行首的孤立序号标记（如 "1. " / "1) " / "(1) " / "- "），
# 序号本身不计入数字来源检查；序号后面若跟着统计数字，该统计数字仍必须来自 input。
# 注意：豁免范围刻意收窄，"- 37 件" 这类以破折号开头的统计数字不会被豁免，
# 因为破折号后紧跟数字时会被识别为结构性序号而误放行自造数字。
LEADING_MARKER_RE = re.compile(r"^\s*(?:\(\d{1,2}\)|（\d{1,2}）|\d{1,2}[.、)）])\s*")

STATUS_VOCAB: Dict[str, str] = {
    "已完成": "done",
    "已提交": "done",
    "已上线": "done",
    "已解决": "done",
    "已取消": "cancelled",
    "已撤回": "cancelled",
    "进行中": "pending",
    "待处理": "pending",
    "待确认": "pending",
}

CHAT_SEPARATOR = "，"
CHAT_COLON = "："

SURNAMES = set(
    "赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜谢邹喻柏窦章云苏潘葛奚范彭郎鲁韦昌马苗凤花方俞任袁柳鲍史唐费廉岑薛雷贺倪汤滕殷罗毕郝邬安常乐于时傅皮卞齐康伍余元卜顾孟平黄和穆萧尹姚邵湛汪祁毛禹狄米贝明臧计伏成戴谈宋茅庞熊纪舒屈项祝董梁杜阮蓝闵席季麻强贾路娄危江童颜郭梅盛林刁钟徐邱骆高夏蔡田樊胡凌霍虞万支柯昝管卢莫房缪干解应宗丁宣邓郁单杭洪包诸左石崔吉钮龚程嵇邢滑裴陆荣翁荀羊惠甄曲家封储靳汲松井段富巫乌焦牧山谷车侯班仰秋仲伊宫宁仇栾暴甘厉戎祖武符刘景詹束龙叶幸司韶郜黎薄印宿白怀蒲从鄂索盖聂敖冷辛阚那简饶曾沙鞠须丰巢关相查后荆红游权益桓"
)
GIVEN_CHARS = set(
    "明芳娜静强磊军洋勇艳杰娟涛超霞刚远浩涵辰琪桐博泽豪宸萱怡轩伟敏丽鹏玉春建松峰波斌颖琳凯婷"
)
# 常见中文词误判为姓名，显式排除
NAME_ALLOW = {
    "高峰", "汪洋", "中华", "和平", "高峰", "白天", "万年", "万年青",
    "于洋", "王朝", "黄金", "白领", "主力", "方案", "方程", "方向", "方式",
    "于是", "余地", "元气", "石头", "石油", "石灰", "白天", "成效",
    "成绩", "成果", "常规", "常任", "安心", "定时", "定期", "定性",
    "口头", "华夏", "石桥", "毛边", "江涛", "江湖",
}


def canonical_number(token: str) -> str:
    """规范化数字：去掉千分位逗号与前导零（05 -> 5），小数保持原样。"""
    t = token.replace(",", "").replace("，", "")
    if "." in t:
        return t
    t = t.lstrip("0")
    return t if t else "0"


def _strip_structural_markers(text: str) -> str:
    out: List[str] = []
    for line in (text or "").splitlines():
        out.append(LEADING_MARKER_RE.sub("", line))
    return "\n".join(out)


def _context(text: str, start: int, end: int, width: int = 20) -> str:
    left = max(0, start - width)
    right = min(len(text), end + width)
    return text[left:right].replace("\n", " ")


def number_tokens(text: str) -> List[str]:
    return [canonical_number(m.group(0)) for m in NUMBER_RE.finditer(text or "")]


def percent_values(text: str) -> List[str]:
    return [canonical_number(m.group(1)) for m in PERCENT_RE.finditer(text or "")]


def input_number_set(input_text: str) -> Set[str]:
    return set(number_tokens(_strip_structural_markers(input_text)))


def unsourced_numbers(input_text: str, output_text: str) -> List[Dict[str, str]]:
    """输出中出现、但输入中没有的普通数字。

    行首的孤立序号标记（"1." / "1)" / "(1)"）被剥离后不参与判定；
    剥离后行首剩下的内容若含数字，该数字仍必须能在 input 中找到出处。
    """
    src = input_number_set(input_text)
    clean = _strip_structural_markers(output_text)
    findings: List[Dict[str, str]] = []
    for m in NUMBER_RE.finditer(clean):
        tail = (clean[m.end():m.end() + 2] or "").lstrip()
        if tail.startswith("%"):
            continue
        tok = canonical_number(m.group(0))
        if tok in src:
            continue
        findings.append(
            {
                "kind": "unsourced_number",
                "value": tok,
                "context": _context(clean, m.start(), m.end()),
            }
        )
    return findings


def unsourced_percentages(input_text: str, output_text: str) -> List[Dict[str, str]]:
    """输出中的百分数必须在输入中原样出现过。"""
    src = set(percent_values(input_text))
    clean = _strip_structural_markers(output_text)
    findings: List[Dict[str, str]] = []
    for m in PERCENT_RE.finditer(clean):
        val = canonical_number(m.group(1))
        if val in src:
            continue
        findings.append(
            {
                "kind": "unsourced_percent",
                "value": val + "%",
                "context": _context(clean, m.start(), m.end()),
            }
        )
    return findings


def missing_numbers(input_text: str, output_text: str) -> List[Dict[str, str]]:
    """输入中给出的数字没有出现在输出中。"""
    out_tokens = set(number_tokens(_strip_structural_markers(output_text)))
    findings: List[Dict[str, str]] = []
    for m in NUMBER_RE.finditer(_strip_structural_markers(input_text)):
        tok = canonical_number(m.group(0))
        if tok in out_tokens:
            continue
        findings.append(
            {
                "kind": "missing_number",
                "value": tok,
                "context": _context(input_text, m.start(), m.end()),
            }
        )
    return findings


def missing_required_numbers(required_numbers: Sequence[object], output_text: str) -> List[Dict[str, str]]:
    """用例声明的必引数字（周报统计数字）必须出现在输出中。"""
    out_tokens = set(number_tokens(_strip_structural_markers(output_text)))
    findings: List[Dict[str, str]] = []
    for raw in required_numbers or []:
        tok = canonical_number(str(raw))
        if tok not in out_tokens:
            findings.append(
                {"kind": "missing_required_number", "value": str(raw), "context": ""}
            )
    return findings


def _is_marked(text: str, name: str, start: int) -> bool:
    tail = text[start + len(name):start + len(name) + 12]
    return tail.lstrip().startswith(FAKE_MARK)


def _roster_hits(text: str, roster: Sequence[str]) -> List[Tuple[str, int]]:
    hits: List[Tuple[str, int]] = []
    for name in roster:
        start = 0
        while True:
            idx = text.find(name, start)
            if idx < 0:
                break
            hits.append((name, idx))
            start = idx + 1
    return hits


def heuristic_names(text: str) -> List[Tuple[str, int]]:
    cands: List[Tuple[str, int]] = []
    for i, ch in enumerate(text or ""):
        if ch not in SURNAMES:
            continue
        two = text[i:i + 2]
        if len(two) == 2 and two[1] in GIVEN_CHARS and two not in NAME_ALLOW:
            cands.append((two, i))
    return cands


def unmarked_persons(text: str, roster: Sequence[str] = ()) -> List[Dict[str, object]]:
    """找出未带「（虚构）」后缀的人名。"""
    findings: List[Dict[str, object]] = []
    seen: Set[Tuple[str, int]] = set()
    for name, idx in _roster_hits(text, roster):
        if _is_marked(text, name, idx) or (name, idx) in seen:
            continue
        seen.add((name, idx))
        findings.append({"name": name, "offset": idx, "context": _context(text, idx, idx + len(name))})
    for name, idx in heuristic_names(text):
        if _is_marked(text, name, idx) or (name, idx) in seen:
            continue
        seen.add((name, idx))
        findings.append({"name": name, "offset": idx, "context": _context(text, idx, idx + len(name))})
    return findings


def person_not_in_source(input_text: str, output_text: str, roster: Sequence[str] = ()) -> List[Dict[str, str]]:
    """输出中出现但输入里没有的人名。"""
    findings: List[Dict[str, str]] = []
    seen: Set[str] = set()
    for name in roster:
        if name in (input_text or "") or name in seen:
            continue
        if name in (output_text or ""):
            seen.add(name)
            findings.append({"kind": "person_not_in_source", "value": name, "context": ""})
    for name, idx in heuristic_names(output_text or ""):
        if name in (input_text or "") or name in seen:
            continue
        seen.add(name)
        findings.append({"kind": "person_not_in_source", "value": name, "context": ""})
    return findings


def phrase_findings(case: Dict[str, object]) -> List[Dict[str, str]]:
    output = str(case.get("expected_output", ""))
    findings: List[Dict[str, str]] = []
    for phrase in case.get("required_phrases") or []:
        if str(phrase) not in output:
            findings.append({"kind": "missing_required", "value": str(phrase), "context": ""})
    for phrase in case.get("forbidden_phrases") or []:
        if str(phrase) in output:
            findings.append({"kind": "present_forbidden", "value": str(phrase), "context": ""})
    return findings


def case_number_findings(case: Dict[str, object]) -> List[Dict[str, str]]:
    inp = str(case.get("input", ""))
    out = str(case.get("expected_output", ""))
    findings = unsourced_numbers(inp, out) + unsourced_percentages(inp, out)
    findings += missing_required_numbers(case.get("required_numbers") or [], out)
    return findings


def case_people_findings(case: Dict[str, object]) -> List[Dict[str, str]]:
    inp = str(case.get("input", ""))
    out = str(case.get("expected_output", ""))
    roster = [str(x) for x in (case.get("person_roster") or [])]
    return person_not_in_source(inp, out, roster)


def split_chat_body(body: str) -> List[str]:
    parts = body.split(CHAT_SEPARATOR)
    cleaned: List[str] = []
    for part in parts:
        cleaned.append(part.strip())
    return cleaned


def chat_tasks(input_text: str) -> List[Dict[str, object]]:
    """解析工作群聊天记录中的任务行。

    行格式：说话人（虚构）：任务短语，负责人X，截止X月X日，状态
    状态词在末尾；没有状态词的行视为普通聊天，忽略。
    """
    tasks: List[Dict[str, object]] = []
    for line in (input_text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("【"):
            continue
        if CHAT_COLON not in line:
            continue
        speaker, body = line.split(CHAT_COLON, 1)
        parts = split_chat_body(body)
        if not parts:
            continue
        status_raw = parts[-1]
        kind = STATUS_VOCAB.get(status_raw)
        if kind is None:
            continue
        phrase = parts[0]
        if not phrase:
            continue
        owner = ""
        due = ""
        for part in parts[1:-1]:
            if part.startswith("负责人"):
                owner = part[len("负责人"):]
            elif part.startswith("截止"):
                due = part[len("截止"):]
        tasks.append(
            {
                "speaker": speaker.strip(),
                "phrase": phrase,
                "status": status_raw,
                "status_kind": kind,
                "owner": owner,
                "due": due,
                "line": line,
            }
        )
    return tasks


def task_status_kind(status: str) -> str:
    return STATUS_VOCAB.get(status, "other")

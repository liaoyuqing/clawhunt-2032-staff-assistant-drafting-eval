"""eval-pii-scan：个人信息与真实企业名扫描。

扫描项：
  P01 手机号
  P02 身份证号（15 位 / 18 位）
  P03 电子邮箱
  P04 银行卡号（16-19 位连续数字）
  P05 IP 地址形式
  P06 真实企业名（内置公开知名企业名黑名单）
  P07 未标记真名：出现人名但未带「（虚构）」后缀

命中任一项即 FAIL。全部为确定性正则扫描，不调用任何外部服务。
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Sequence

from . import checks

PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
ID_CARD_RE = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)|(?<!\d)\d{15}(?!\d)")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
BANK_CARD_RE = re.compile(r"(?<!\d)\d{16,19}(?!\d)")
IPV4_RE = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")

# 公开知名企业名黑名单：用于证明用例数据里没有真实企业信息
REAL_COMPANY_BLOCKLIST = (
    "阿里巴巴", "腾讯", "百度", "字节跳动", "京东", "美团", "华为", "小米",
    "比亚迪", "海尔", "格力", "顺丰", "招商银行", "中国移动", "中国联通",
    "中国电信", "中国石化", "中国石油", "国家电网", "中国建筑", "吉利汽车",
    "万科", "万达", "携程", "拼多多", "快手", "哔哩哔哩", "哔哩哔哩",
)

FAKE_MARK = checks.FAKE_MARK


def scan_text(text: str, roster: Sequence[str] = ()) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    for m in PHONE_RE.finditer(text or ""):
        findings.append({"code": "P01", "kind": "phone", "value": m.group(0), "context": checks._context(text, m.start(), m.end())})
    for m in ID_CARD_RE.finditer(text or ""):
        findings.append({"code": "P02", "kind": "id_card", "value": m.group(0), "context": checks._context(text, m.start(), m.end())})
    for m in EMAIL_RE.finditer(text or ""):
        findings.append({"code": "P03", "kind": "email", "value": m.group(0), "context": checks._context(text, m.start(), m.end())})
    for m in BANK_CARD_RE.finditer(text or ""):
        findings.append({"code": "P04", "kind": "bank_card", "value": m.group(0), "context": checks._context(text, m.start(), m.end())})
    for m in IPV4_RE.finditer(text or ""):
        findings.append({"code": "P05", "kind": "ip_address", "value": m.group(0), "context": checks._context(text, m.start(), m.end())})
    for name in REAL_COMPANY_BLOCKLIST:
        if name in (text or ""):
            idx = (text or "").find(name)
            findings.append({"code": "P06", "kind": "real_company", "value": name, "context": checks._context(text, idx, idx + len(name))})
    for hit in checks.unmarked_persons(text, roster):
        findings.append(
            {
                "code": "P07",
                "kind": "unmarked_person",
                "value": str(hit["name"]),
                "context": str(hit["context"]),
            }
        )
    return findings


def scan_case(case: Dict[str, Any]) -> List[Dict[str, Any]]:
    roster = [str(x) for x in (case.get("person_roster") or [])]
    findings: List[Dict[str, Any]] = []
    findings.extend(scan_text(str(case.get("input", "")), roster))
    findings.extend(scan_text(str(case.get("expected_output", "")), roster))
    findings.extend(scan_text(str(case.get("title", "")), roster))
    for field in ("expected_points", "forbidden_points", "required_phrases", "forbidden_phrases"):
        for item in case.get(field) or []:
            findings.extend(scan_text(str(item), roster))
    return findings

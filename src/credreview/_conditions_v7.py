# SPDX-License-Identifier: MIT
"""Protocol 7. Keep protocol 6 intact for replay of historic decisions."""
import re
from datetime import date
from fractions import Fraction
from itertools import combinations

from . import _conditions_v6 as v6
from ._conditions_v6 import (amount, folded, literal, manual_amount, overlaps,
                             NUMBER, SCALE, LABEL, PLACEHOLDER)
from .core import require

# Do not treat the noun 应收款 as an instruction. Match longer negations first.
MODAL = re.compile(v6.MODAL_V6.pattern.replace("不可|", "不可以|不可|")
                   .replace("须|应|", "须|应(?!收|付|用|急|聘|对)|"), re.I)
STOP = re.compile(r"[。!?;\r\n]+|(?<!\d)\.|\.(?!\d)")
EDGE = re.compile(r"(?<!\d)[,:、;]|[,:、;](?!\d)")


def sentences(text):
    return [s.strip() for s in STOP.split(folded(text)) if s.strip()]


def multiple(text):
    return len(sentences(text)) != 1 or len(MODAL.findall(folded(text))) > 1


def parts(text):
    # Also expose comma-linked directives in older rules. Keep the full
    # sentence to preserve conditions and numeric separators in matching.
    for sentence in sentences(text):
        yield sentence
        if len(MODAL.findall(sentence)) > 1:
            yield from re.split(r"(?<!\d),|,(?!\d)", sentence)


def conflict(a, b, modals=MODAL):
    # Bound work when inspecting a historical multi-sentence entry.
    left, right = list(parts(a)), list(parts(b))
    return any(v6.conflict(x, y, modals) for x in left for y in right)


def internal(text):
    return any(v6.conflict(x, y, MODAL) for x, y in combinations(parts(text), 2))


def issue_key(text):
    # Ignore editorial separators, never erase decimal points, comparison
    # signs, dated references, or numeric boundaries such as 1.1 vs 11.
    text = EDGE.sub("", folded(text)).strip("。.;,:、!? ")
    interval = amount(text)
    return ("amount", interval) if interval else ("text", literal(text))


DATE = r"(?<!\d)\d{4}(?:年\d{1,2}月\d{1,2}日?|[-./]\d{1,2}[-./]\d{1,2})(?!\d)"
CASH = rf"(?P<currency>人民币|cny|rmb|¥)?(?P<number>{NUMBER})(?P<unit>亿元|万元|元)?"
FACT = re.compile(rf"{DATE}|(?:人民币|cny|rmb|¥){NUMBER}(?:亿元|万元|元)?|{v6.FACT.pattern}")
PAGE = re.compile(r"(?:第)?([0-9零〇一二两三四五六七八九十百]+)(页|行)")
DIGITS = dict(zip("零一二三四五六七八九", "0123456789"), **{"〇":"0", "两":"2"})


def page_number(match):
    raw, unit = match.groups()
    digits = "".join(DIGITS.get(c,c) for c in raw)
    if digits.isascii() and digits.isdigit():
        return str(int(digits)) + unit
    # Restrict conversion to unambiguous tens and hundreds.
    m = re.fullmatch(r"(?:([1-9])百)?(?:([1-9]?)十|0)?([1-9])?", digits)
    if m and ("十" in digits or "百" in digits) and "0十" not in digits:
        h, t, ones = m.groups()
        if h and ones and t is None and "0" not in digits:
            return match.group()
        return str(100*int(h or 0)+10*(int(t or 1) if t is not None else 0)+int(ones or 0))+unit
    return match.group()


def fact_key(raw):
    if re.fullmatch(DATE, raw):
        try:
            return ("date", date(*map(int,re.findall(r"\d+",raw))))
        except ValueError:
            return ("raw",raw)
    m = re.fullmatch(CASH, raw)
    if m and (m["currency"] or m["unit"]):
        value = Fraction(m["number"].replace(",", ""))*SCALE.get(m["unit"],1)
        return ("CNY", value)
    return ("raw",raw)


def finding_key(text):
    clean = PAGE.sub(page_number,literal(text))
    facts = []

    def reserve(m):
        facts.append(fact_key(m.group()))
        return "\x00"

    masked = FACT.sub(reserve, clean)
    flat = "".join(c for c in masked if c.isalnum() or c == "\x00")
    prose = LABEL.sub("", flat)
    require(prose not in PLACEHOLDER and flat not in PLACEHOLDER,
            "Evidence reference and substantive finding required")
    return prose, tuple(facts)


def locator(text):
    key = PAGE.sub(page_number,literal(text))
    return re.sub(r"^(?:page|p\.)0*(\d+)$",r"page\1",key)


def locations(rows):
    groups = {}
    for row in rows.values():
        groups.setdefault(finding_key(row["finding"]), []).append(row)
    for group in groups.values():
        if len(group) < 2:
            continue
        places = [locator(r.get("locator", "")) for r in group]
        require(all(len(p) >= 2 and (any(c.isalpha() for c in p) or re.fullmatch(r"\d+(?:[.]\d+)+", p)) for p in places)
                and len({(literal(r["reference"]), p) for r, p in zip(group, places)}) == len(group),
                "Repeated finding. Specify the applicant fact or a distinct source location.")

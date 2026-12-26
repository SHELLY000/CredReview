# SPDX-License-Identifier: MIT
"""Version 6 comparisons. Interpret only a single explicit CNY amount per clause."""
import operator
import re
import unicodedata
from fractions import Fraction

from .core import require

OPERATORS = {
    "<=": ("≤", "<=", "不超过", "不高于", "至多", "小于等于", "at most", "no more than"),
    ">=": ("≥", ">=", "不少于", "不低于", "至少", "大于等于", "at least", "no less than"),
    ">": (">", "大于", "超过", "高于", "more than", "above", "over"),
    "<": ("<", "小于", "低于", "不足", "不满", "less than", "below", "under"),
    "=": ("=", "等于", "为", "exactly", "equal to", "equals"),
}
OPS = {word: op for op, words in OPERATORS.items() for word in words}
OP = "|".join(map(re.escape, sorted(OPS, key=len, reverse=True)))
NUMBER = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?"
AMOUNT = re.compile(
    rf"(?P<op>{OP})\s*(?:人民币\s*)?(?:(?P<n>{NUMBER})\s*(?P<unit>亿元|万元|元)"
    rf"|(?:cny|rmb|¥)\s*(?P<cny>{NUMBER})(?![0-9万亿]|[.,][0-9]))")
SCALE = {"亿元": 100000000, "万元": 10000, "元": 1}
MONEY = re.compile(r"人民币|cny|rmb|¥|金额|[0-9一二三四五六七八九十百千万亿]\s*元")


def folded(text):
    return unicodedata.normalize("NFKC", text).casefold()


def literal(text):
    # Keep comparison signs, decimal points, dates and article boundaries.
    return re.sub(r"\s+", "", folded(text)).strip("。.;,:、!?")


def amount(text):
    value = folded(text)
    matches = list(AMOUNT.finditer(value))
    if len(matches) != 1:
        return None
    match = matches[0]
    before, after = value[:match.start()], value[match.end():]
    if (re.search(r"[0-9]|[<>≤≥=]|(?:并且|或者|介于|大约|左右|以上|以下|以内|以外)", before+after)
            or before.endswith(("不", "未", "非", "约", "not "))):
        return None
    number = (match["n"] or match["cny"]).replace(",", "")
    return (literal(before), literal(after), OPS[match["op"]], Fraction(number)*SCALE.get(match["unit"], 1))


def manual_amount(text):
    return bool(MONEY.search(folded(text)) and not amount(text))


def overlaps(left, right):
    # Intersect two half-lines or singletons, retaining open and closed endpoints.
    lower, upper = [], []
    for op, x in (left, right):
        if op in ("=", ">=", ">"):
            lower.append((x, op == ">"))
        if op in ("=", "<=", "<"):
            upper.append((x, op == "<"))
    if not lower or not upper:
        return True
    lo, hi = max(lower)[0], min(upper)[0]
    if lo != hi:
        return lo < hi
    # A singleton can be inside a strict half-line. Test the candidate
    # against both predicates, not the openness of an unrelated endpoint.
    predicates = {"<":operator.lt, ">":operator.gt, "=":operator.eq,
                  "<=":operator.le, ">=":operator.ge}
    return all(predicates[op](lo, x) for op, x in (left, right))


# Exemption removes an obligation, permission allows the action.
# Neither is a prohibition. Only compare opposing duties or permissions.
OPPOSED = {frozenset(pair) for pair in (("must","deny"),("may","deny"),("must","exempt"))}
MODAL_V6 = re.compile(
    r"(?:一律|均|都|一概)?(?:"
    r"(?P<exempt>无需|不必|不需要|\b(?:need\s+not|do(?:es)?\s+not\s+have\s+to)\b)|"
    r"(?P<deny>不得|不应当|不应|不能|不允许|禁止|不可|严禁|"
    r"\b(?:must|shall|should|may|can)\s+not\b|\bcannot\b)|"
    r"(?P<may>允许|可以|准予|\b(?:may|can)\b)|"
    r"(?P<must>必须|须要|应当|须|应|\b(?:must|shall|should)\b))", re.I)


def instructions(text, modals=MODAL_V6):
    value = folded(text)
    for m in modals.finditer(value):
        left, right = value[:m.start()], value[m.end():]
        a, b = amount(left), amount(right)
        key, condition = (literal(left), literal(right)), None
        if bool(a) != bool(b) and amount(value):
            key = (a[:2], literal(right)) if a else (literal(left), b[:2])
            condition = (a or b)[2:]
        yield key, condition, m.lastgroup


def conflict(a, b, modals=MODAL_V6):
    for key, interval, allowed in instructions(a, modals):
        for other, bound, positive in instructions(b, modals):
            if key == other and frozenset((allowed, positive)) in OPPOSED and (interval is None or overlaps(interval, bound)):
                return True
    return False



SERIAL = r"[0-9零〇一二两三四五六七八九十百]+"
PLACEHOLDER = {"材料已核查完毕", "核查完毕", "核查已完成", "已核查完毕",
               "verificationcomplete", "documentschecked", "checkcomplete",
               "已完成核查", "已核查通过", "已核查", "已核实", "verified", "checked"}
# Preserve numbers inside dates, amounts, ratios, quantities and section IDs.
# A bare word such as '金额' does not establish that an amount is present.
FACT = re.compile(
    r"\d{4}[-/.年]\d{1,2}[-/.月]\d{1,2}日?|\d{1,2}[-/]\d{1,2}[-/]\d{4}|"
    rf"(?:cny|rmb|¥|人民币){NUMBER}|"
    rf"(?:{NUMBER}|{SERIAL})(?:亿元|万元|元|%|年|月|日|次|份|件|天|笔|户|倍|人|条|页|行)|"
    r"\d+(?:[.:/]\d+)+")
LABEL = re.compile(
    rf"(?:第?{SERIAL}号|编号{SERIAL})(?=材料)|"
    rf"(?<=材料)(?:编号|第)?{SERIAL}号?|"
    rf"^(?:第?{SERIAL}号|(?:item|no|record){SERIAL})|(?:第?{SERIAL}号?)$")


def finding_key(text):
    clean = literal(text)
    facts = []

    def reserve(m):
        facts.append(m.group())
        return "\x00"

    masked = FACT.sub(reserve, clean)
    # Keep a typed sequence so a source digit is never confused with a token.
    flat = "".join(c for c in masked if c.isalnum() or c == "\x00")
    prose = LABEL.sub("", flat)
    require(prose not in PLACEHOLDER and flat not in PLACEHOLDER,
            "Evidence reference and substantive finding required")
    return prose, tuple(facts)


def locations(rows):
    groups = {}
    for row in rows.values():
        groups.setdefault(finding_key(row["finding"]), []).append(row)
    for group in groups.values():
        if len(group) < 2:
            continue
        places = [literal(r.get("locator", "")) for r in group]
        require(all(len(p) >= 2 and (any(c.isalpha() for c in p) or re.fullmatch(r"\d+(?:[.]\d+)+", p)) for p in places)
                and len({(literal(r["reference"]), p) for r, p in zip(group, places)}) == len(group),
                "Repeated finding. Specify the applicant fact or a distinct source location.")

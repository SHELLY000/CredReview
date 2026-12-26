# SPDX-License-Identifier: MIT
"""Version 5 comparisons. Interpret only a single explicit CNY amount per clause."""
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
    rf"|(?:cny|rmb|¥)\s*(?P<cny>{NUMBER})(?![0-9.,万亿]))")
SCALE = {"亿元": 100000000, "万元": 10000, "元": 1}
MONEY = re.compile(r"人民币|cny|rmb|¥|金额|[0-9一二三四五六七八九十百千万亿]\s*元")


def folded(text):
    return unicodedata.normalize("NFKC", text).casefold()


def literal(text):
    # Keep comparison signs, decimal points, dates and article boundaries.
    return re.sub(r"\s+", "", folded(text)).rstrip("。.;")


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
    return lo < hi or (lo == hi and not any(opened for _, opened in lower + upper))


def instructions(text, modals):
    value = folded(text)
    for m in modals.finditer(value):
        left, right = value[:m.start()], value[m.end():]
        a, b = amount(left), amount(right)
        key, condition = (literal(left), literal(right)), None
        if bool(a) != bool(b) and amount(value):
            key = (a[:2], literal(right)) if a else (literal(left), b[:2])
            condition = (a or b)[2:]
        yield key, condition, m.lastgroup == "allow"


def conflict(a, b, modals):
    for key, interval, allowed in instructions(a, modals):
        for other, bound, positive in instructions(b, modals):
            if key == other and allowed != positive and (interval is None or overlaps(interval, bound)):
                return True
    return False


SERIAL = r"[0-9零〇一二两三四五六七八九十百]+"
PREFIX = re.compile(rf"^(?:(?:第?{SERIAL}号|编号{SERIAL})材料|第?{SERIAL}号|(?:item|no|record){SERIAL})")
PLACEHOLDER = {"材料已核查完毕", "核查完毕", "核查已完成", "已核查完毕",
               "verificationcomplete", "documentschecked", "checkcomplete",
               "已完成核查", "已核查通过", "已核查", "已核实", "verified", "checked"}


def finding_key(text):
    clean = literal(text)
    flat = "".join(c for c in clean if c.isalnum())
    probe = re.sub(rf"(?:第?{SERIAL}号?)$", "", PREFIX.sub("", flat))
    require(probe not in PLACEHOLDER and flat not in PLACEHOLDER,
            "Evidence reference and substantive finding required")
    # Never strip the digits from a reported amount, date or measured quantity.
    if MONEY.search(clean) or re.search(r"\d{4}[-/.年]|\d[.:/]\d|\d[%年月日次]", clean):
        return clean
    return probe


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

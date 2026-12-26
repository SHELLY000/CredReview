# SPDX-License-Identifier: MIT
"""Protocol 8 checks. Originals are retained in the event. Keys are transient."""
from itertools import combinations
from fractions import Fraction
import re

from . import _conditions_v6 as v6
from . import _conditions_v7 as v7
from ._conditions_v6 import (amount, folded, literal, manual_amount, overlaps,
                             NUMBER, SCALE, LABEL, PLACEHOLDER)
from ._conditions_v7 import issue_key, locator
from .core import require


# In compounds such as 供应商 and 对应, 应 has no deontic force.
MODAL = re.compile(
    v7.MODAL.pattern.replace("须|应(?!", "须|(?<![供对响适相顺反感效接答呼策照报])应(?!"),
    re.I,
)
# A decimal point or a common embedded abbreviation is not a sentence end.
ABBREV = re.compile(r"(?:\b(?:ltd|inc|co|corp|no|mr|ms|dr|dept)|(?:\b[a-z]\.)+[a-z])\.$", re.I)
SEPARATOR = re.compile(r"[。!?;\r\n]+|(?<!\d)\.|\.(?!\d)")
PAREN = re.compile(r"\([^()]*\)|【[^【】]*】|\[[^\[\]]*\]")
# Keep numeric grouping and ordinary modifiers. Isolate coordinated actions,
# even if the author used only one modal for the whole sentence.
ACTION = (r"留存|留档|存档|归档|保存|保留|提交|核查|核实|核验|记录|登记|备查|上传|"
          r"计入|排除|复核|附上|提供|补充|保管|报送|留底|存证|提交|签署|"
          r"\b(?:keep|retain|save|file|archive|store|preserve|log|check|verify|record|submit|include|exclude|attach)\b")
JOIN = re.compile(r"\s*(?:,\s*|、\s*)?(?:并且|并|同时|以及|另行|还要|且|及|\b(?:and|then|also)\b)\s*"
                  rf"(?=(?:另行|同时|另|应|要|also\s+)?(?:{ACTION}))",re.I)
DIVIDE = re.compile(r"(?<!\d),|,(?!\d)|、")


def sentences(text):
    text = folded(text)
    start = 0
    for m in SEPARATOR.finditer(text):
        if m.group() == "." and ABBREV.search(text[:m.end()]) and text[m.end():].strip():
            continue
        if segment := text[start:m.start()].strip():
            yield segment
        start = m.end()
    if segment := text[start:].strip():
        yield segment


def components(sentence):
    """Expose candidate duties without losing the original for comparison."""
    if not MODAL.search(sentence):
        return [sentence]
    plain = PAREN.sub("", sentence).strip()
    notes = [m.group()[1:-1].strip() for m in PAREN.finditer(sentence)]
    pieces = []
    for part in JOIN.split(plain):
        chunks = [c.strip() for c in DIVIDE.split(part) if c.strip()]
        if len(chunks) > 1 and any(
            not MODAL.search(c) and re.search(ACTION, c) for c in chunks
        ):
            pieces.extend(chunks)
        elif part.strip():
            pieces.append(part.strip())
    return pieces + [n for n in notes if n]


def multiple(text):
    rules = list(sentences(text))
    return (len(rules) != 1 or len(MODAL.findall(rules[0])) > 1
            or len(components(rules[0])) > 1)


def parts(text):
    for sentence in sentences(text):
        yield sentence
        if len(MODAL.findall(sentence)) > 1:
            yield from DIVIDE.split(sentence)
        for fragment in components(sentence):
            if fragment != sentence:
                yield fragment


def conflict(a, b, modals=MODAL):
    left, right = tuple(parts(a)), tuple(parts(b))
    return any(v6.conflict(x, y, modals) for x in left for y in right)


def internal(text):
    return any(v6.conflict(x, y, MODAL) for x, y in combinations(parts(text), 2))


# Match typed facts before removing formatting. Preserve signs and predicates
# as separate dimensions, e.g. < -5万元 and >= -5万元 are different findings.
RELATION = {**v6.OPS, "等于":"=", "为":"=", "不等于":"!=", "≠":"!=", "!=":"!=",
            "小于":"<", "大于":">", "少于":"<", "多于":">", "不大于":"<=", "不小于":">="}
REL = "|".join(map(re.escape,sorted(RELATION,key=len,reverse=True)))
CURRENCY = r"(?:人民币|cny|rmb|¥)"
SIGN = r"[+\-−负正]"
VALUE = (rf"(?P<rel>{REL})?(?P<outer>{SIGN})?"
         rf"(?:(?P<currency>{CURRENCY})(?P<inner>{SIGN})?(?P<foreign>{NUMBER})(?P<scale>亿元|万元|元)?"
         rf"|(?P<local>{NUMBER})(?P<unit>亿元|万元|元)(?:人民币)?)")
FACT = re.compile(rf"{v7.DATE}|{VALUE}|{v6.FACT.pattern}")


def finding_key(text):
    clean = v7.PAGE.sub(v7.page_number, literal(text))
    facts = []

    def reserve(m):
        if m.group("local") or m.group("foreign"):
            digits = m.group("local") or m.group("foreign")
            value = Fraction(digits.replace(",", ""))*SCALE.get(m.group("unit") or m.group("scale"),1)
            sign = m.group("outer") or m.group("inner")
            if m.group("outer") and m.group("inner"):
                facts.append(("raw",m.group()))
            else:
                if sign in ("-", "−", "负"):
                    value = -value
                facts.append(("CNY",RELATION.get(m.group("rel"),"="),value))
        else:
            facts.append(v7.fact_key(m.group()))
        return "\x00"

    masked = FACT.sub(reserve, clean)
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
        places = [locator(r.get("locator", "")) for r in group]
        require(all(len(p) >= 2 and (any(c.isalpha() for c in p) or re.fullmatch(r"\d+(?:[.]\d+)+", p)) for p in places)
                and len({(literal(r["reference"]), p) for r, p in zip(group, places)}) == len(group),
                "Repeated finding. Specify the applicant fact or a distinct source location.")

# SPDX-License-Identifier: MIT
"""Protocol 9. Interpret a clause separately from its unchanged source text."""
import re
from fractions import Fraction
from itertools import combinations

from . import _conditions_v6 as v6, _conditions_v7 as v7, _conditions_v8 as v8
from ._conditions_v8 import (
    amount, folded, literal, manual_amount, overlaps, NUMBER, SCALE, LABEL, PLACEHOLDER,
    issue_key, locator, MODAL, PAREN, DIVIDE, sentences,
)
from .core import require


# Separate an obligation from an action mentioned in a subject, e.g.
# "买方提供的凭证，必须归档". Never discard the original qualifier.
ACTION = re.compile(v8.ACTION + r"|附送|另附|附交|随附|附具|建档|归入|登记|上报|附(?!件|属|近)", re.I)
CHINESE_LINK = re.compile(r"并且|并|同时|以及|另行|还要|且|及")
ENGLISH_LINK = re.compile(r"\b(?:and|then|also)\b", re.I)
COMPLETED = re.compile(r"(?:计入|排除|纳入|采纳|归档|\bcount(?:ed)?|\binclude[ds]?|\bexclude[ds]?)$", re.I)
EXPLANATION = re.compile(r"^(?:含|不含|包括|即|以下简称|下称|指|简称|原称|含税|未税|税后|税前)")
DELIMITER = re.compile(r"(?<!\d),|,(?!\d)|、|(?<!\d):|:(?!\d)")


def _parts_of_sentence(sentence):
    modal = MODAL.search(sentence)
    if not modal:
        return [sentence]
    extras = []

    def note(match):
        inside = match.group()[1:-1].strip()
        if (not inside or (not MODAL.search(inside) and
                (not ACTION.search(inside) or EXPLANATION.match(inside)))):
            return match.group()
        extras.append(inside)
        return ""

    text = PAREN.sub(note, sentence).strip()
    modal = MODAL.search(text)
    if not modal:
        return [part for part in [text, *extras] if part]
    # The subject is kept intact unless a preceding fragment is a directive.
    start = 0
    for sep in DELIMITER.finditer(text, 0, modal.start()):
        prefix = text[start:sep.start()].strip()
        if (ACTION.search(prefix) and not re.search(r"的[^的]*$", prefix)
                and not re.search(r"^(?:对|对于|根据|按照|若|当|经|如|按|凡|在)", prefix)):
            extras.append(prefix)
            start = sep.end()
    end = len(text)
    for divider in (DELIMITER, CHINESE_LINK, ENGLISH_LINK):
        for sep in divider.finditer(text, modal.end()):
            primary = text[modal.end():sep.start()].strip(" ,、")
            tail = text[sep.end():].strip(" ,、")
            if not primary or not tail:
                continue
            if (COMPLETED.search(primary) or ACTION.search(tail) or MODAL.search(tail)):
                end = min(end, sep.start())
                break
    if end < len(text):
        extras.append(text[end:].strip(" ,、:"))
    main = text[start:end].strip(" ,、:")
    return [v for v in [main, *extras] if v]


def reading(text):
    """Return a review aid, never an editable substitute for the proposal."""
    clauses = list(sentences(text))
    fragments = [s for clause in clauses for s in _parts_of_sentence(clause)]
    main = fragments[0] if fragments else ""
    match = MODAL.search(main)
    return dict(subject=main[:match.start()].strip(" ,") if match else "",
                direction=match.lastgroup if match else "unspecified",
                action=main[match.end():].strip() if match else main,
                additional=fragments[1:], split_required=(
                    len(clauses) != 1 or len(fragments) != 1 or len(MODAL.findall(main)) > 1))


def multiple(text):
    return reading(text)["split_required"]


def parts(text):
    for sentence in sentences(text):
        yield sentence
        if len(MODAL.findall(sentence)) > 1:
            yield from DIVIDE.split(sentence)
        for fragment in _parts_of_sentence(sentence):
            if fragment != sentence:
                yield fragment
            # An alias must not hide an otherwise identical opposing duty.
            if PAREN.search(fragment):
                yield PAREN.sub("", fragment).strip()


def conflict(a, b, modals=MODAL):
    left, right = tuple(parts(a)), tuple(parts(b))
    return any(v6.conflict(x, y, modals) for x in left for y in right)


def internal(text):
    return any(v6.conflict(x, y, MODAL) for x, y in combinations(parts(text), 2))


# Match typed facts before removing formatting. Preserve signs and predicates
# as separate dimensions, e.g. < -5万元 and >= -5万元 are different findings.
RELATION = {**v6.OPS, "等于":"=", "为":"=", "不等于":"!=", "≠":"!=", "!=":"!=",
            "小于":"<", "大于":">", "少于":"<", "多于":">", "不大于":"<=", "不小于":">="}
# literal() removes whitespace. Compare phrases using the same compact form.
RELATION = {name.replace(" ", ""): op for name, op in RELATION.items()}
REL = "|".join(map(re.escape,sorted(RELATION,key=len,reverse=True)))
CURRENCY = r"(?:人民币|cny|rmb|¥)"
SIGN = r"[+\-−负正]"
VALUE = (rf"(?P<rel>{REL})?(?P<outer>{SIGN})?"
         rf"(?:(?P<currency>{CURRENCY})(?P<inner>{SIGN})?(?P<foreign>{NUMBER})(?P<scale>亿元|万元|元)?"
         rf"|(?P<local>{NUMBER})(?P<unit>亿元|万元|元)(?:人民币)?)")
RATE = rf"(?P<comparison>{REL})?(?P<polarity>{SIGN})?(?P<percent>{NUMBER})%"
FACT = re.compile(rf"{v7.DATE}|{RATE}|{VALUE}|{v6.FACT.pattern}")


def finding_key(text):
    clean = v7.PAGE.sub(v7.page_number, literal(text))
    facts = []

    def reserve(m):
        if m.group("percent"):
            value = Fraction(m.group("percent").replace(",", ""))
            if m.group("polarity") in ("-", "−", "负"):
                value = -value
            facts.append(("percent", RELATION.get(m.group("comparison"), "="), value))
        elif m.group("local") or m.group("foreign"):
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

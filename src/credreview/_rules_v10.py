# SPDX-License-Identifier: MIT
"""Frozen for historical replay only. Protocol 10: controlled English allocation rules with explicit scope and bounds.

A publication carries both the original English clause and a server-derived
reading. Only the latter and the canonical grammar determine automatic overlap.
"""
import re
from decimal import Decimal
from .core import RuleError, require
from . import _conditions_v6 as v6
from . import conditions as historical

SUBJECTS = ("receipts", "receivables", "loans", "contracts", "invoices", "payments", "documents")
GROUPS = (("domestic", "foreign"), ("matured", "unmatured"), ("fixed rate", "floating rate"),
          ("buyer-confirmed", "unconfirmed"), ("supplier-confirmed",))
SCOPE = ("all",) + tuple(q for group in GROUPS for q in group)
WORDS = {"<":"below","<=":"at most","=":"exactly",">=":"at least",">":"above"}
EFFECTS = {"include":"must count", "exclude":"must not count",
           "retain":"must be retained", "verify":"must be verified", "file":"must be filed"}
LATIN = re.compile(r"""[A-Za-z0-9 \n\t\r.,:;()'"/%+&$=<>!_?–—≥≤≠−-]+""")
NUMBER = re.compile(r"(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,2})?")
FORM = re.compile(r"(.+?)\s*,?\s*\b(must not|shall not|must|shall|may|need not)\s+"
                  r"(count|be included|be retained|be verified|be filed)(?: towards cash flow)?$")
PROCEDURE = re.compile(r"^(verify|check|review|request|confirm|compare|require|retain|keep|file|"
                       r"attach|archive|record|preserve|safeguard|photocopy|document|collect|inspect|retire|"
                       r"withdraw|remove|replace|examine|validate|obtain|apply|assess|use)\s+(.+)$")
HINT = "Use one English rule. Select a subject, scope and action or describe one evidence check in English."


def english(text):
    return (isinstance(text,str) and 5<=len(text.strip())<=500
            and bool(LATIN.fullmatch(text)) and bool(re.search('[A-Za-z]',text)))


def compose(spec):
    """Use only enumerated values. Keep money as decimal text, never a float."""
    require(isinstance(spec,dict) and set(spec) <= {"subject","scope","action","operator","amount"},
            "Invalid rule fields")
    subj,scope,action=spec.get("subject"),spec.get("scope","all"),spec.get("action")
    require(subj in SUBJECTS and scope in SCOPE and isinstance(action,str) and action in EFFECTS,
            "Choose an English subject, scope and action")
    op,value=spec.get("operator",""),spec.get("amount","")
    require(isinstance(op,str) and isinstance(value,str),"Use decimal text for CNY")
    require((not op and not value) or (op in WORDS and NUMBER.fullmatch(value)),
            "Choose an operator and enter CNY with at most two decimal places")
    require(op!="<" or Decimal(value)>0,"Empty CNY interval",409)
    qual="" if scope=="all" else " ("+scope+")"
    limit=(" "+WORDS[op]+" CNY "+format(Decimal(value),".2f")) if op else ""
    return subj.capitalize()+qual+limit+" "+EFFECTS[action]+"."


def source(data):
    if "rule" not in data:
        return data.get("clause")
    text=compose(data["rule"])
    require("clause" not in data or data["clause"]==text,"Rule fields and clause disagree",409)
    return text


def _fields(subject):
    subject=subject.strip(" ,")
    subject=re.sub(r"\bfixed-rate\b","fixed rate",subject)
    subject=re.sub(r"\bfloating-rate\b","floating rate",subject)
    bound=v6.amount(subject)
    if bound:
        raw_number=v6.AMOUNT.search(subject)["cny"]
        require(raw_number and NUMBER.fullmatch(raw_number.replace(",","")),HINT,409)
    op=value=""
    if bound:
        subject=subject[:v6.AMOUNT.search(subject).start()].strip()
        require(not bound[1],HINT,409)
        op=bound[2]
        cents=bound[3]*100
        require(cents.denominator==1 and 0<=cents<=99999999999999,"Use whole CNY cents",409)
        value=f"{int(cents)//100}.{int(cents)%100:02d}"
    scope="all"
    for q in SCOPE[1:]:
        if subject.startswith(q+" "):
            scope,subject=q,subject[len(q)+1:]
            break
        if subject.endswith("("+q+")"):
            scope,subject=q,subject[:-(len(q)+2)].strip()
            break
    require(subject in SUBJECTS,HINT,409)
    require(op!="<" or value!="0.00","Empty CNY interval",409)
    return subject,scope,op,value


def reading(text):
    require(english(text),HINT,409)
    line=" ".join(text.lower().split()).rstrip(".")
    require(not re.search(r";|(?<![0-9])\. |\b(?:and|then|also)\s+(?:the |all |each )?(?:attach|keep|archive|file|retain|exclude|include|count|photocopy|safeguard)\b",line),
            "One instruction per rule. Separate the evidence duty.",409)
    # Recast evidence templates as single imperatives. Keep the full qualifier
    # for human review, never stripping a modifier to infer an allocation.
    duty=re.fullmatch(r"(?:each|every|the) (?:applicant|analyst|reviewer|auditor) "
                      r"(?:must|shall) (retain|verify|file|archive|preserve|record|attach) (.+)",line)
    passive=re.fullmatch(r"((?:documents|invoices|contracts|records|receipts) "
                         r"(?:retained|signed|issued|submitted|verified) by (?:the )?"
                         r"(?:buyer|supplier|applicant|auditor|analyst)),? "
                         r"(?:must|shall) be (filed|verified|retained|archived)",line)
    if duty:
        line=duty[1]+" "+duty[2]
    elif passive:
        verb={"filed":"file","verified":"verify","retained":"retain","archived":"archive"}[passive[2]]
        line=verb+" "+passive[1]
    m=FORM.fullmatch(line)
    if m:
        raw,modal,action=m.groups()
        subject,scope,op,value=_fields(raw)
        direction={"must not":"deny","shall not":"deny","may":"may","need not":"exempt"}.get(modal,"must")
        act={"be included":"count","be retained":"retain","be filed":"file","be verified":"verify"}.get(action,action)
        return dict(kind="allocation" if act=="count" else "evidence",subject=subject,
                    scope=scope,action=act,direction=direction,operator=op,amount=value,
                    additional=[],split_required=False)
    # Procedural instructions remain available for evidence not anticipated by
    # the form. Never infer an allocation permission from an evidence note.
    require(not re.search(r"\b(?:must|shall|may|cannot|should|include|exclude|count|ignore|disregard|omit|qualify)\b",line),
            "One instruction per rule. Use the English allocation fields.",409)
    m=PROCEDURE.fullmatch(line)
    require(m and not re.search(r"\b(?:and|or|then|also|but)\b|,\s*(?:check|keep|file|attach|retain|verify)\b",line),
            HINT,409)
    return dict(kind="procedure",subject=m.group(2),scope="manual",direction="must",action=m.group(1),
                operator="",amount="",additional=[],split_required=False)


def valid(text):
    try:
        reading(text)
    except RuleError:
        return False
    return True


def conflict(a,b):
    if not valid(a) or not valid(b):
        return historical.conflict(a,b)
    x,y=reading(a),reading(b)
    if x['kind']=='procedure' or y['kind']=='procedure':
        return False
    if x['subject']!=y['subject'] or x['action']!=y['action']:
        return False
    if frozenset([x["direction"],y["direction"]]) not in v6.OPPOSED:
        return False
    # Different dimensions may intersect. Only same-axis opposites are disjoint.
    if x['scope']!=y['scope'] and any(x['scope'] in g and y['scope'] in g for g in GROUPS):
        return False
    lo,hi=_interval(x)
    lower,upper=_interval(y)
    return max(lo,lower)<=min(hi,upper)


def _interval(rule):
    """Inclusive integer cents. No payable value lies strictly between adjacent cents."""
    if not rule['operator']:
        return 0, float('inf')
    n=int(Decimal(rule['amount'])*100)
    return {'>':(n+1,float('inf')), '>=':(n,float('inf')), '=':(n,n),
            '<':(0,n-1), '<=':(0,n)}[rule['operator']]


issue_key = historical.issue_key
manual_amount = historical.manual_amount


def locations(rows):
    """A serial number on an otherwise empty English form is not a finding."""
    for row in rows.values():
        words=" ".join(re.findall("[a-z]+",row["finding"].casefold()))
        require(words not in ("verified document","document checked","document verified",
                              "checked document","reviewed document","document reviewed"),
                "Evidence reference and substantive finding required")
    historical.locations(rows)

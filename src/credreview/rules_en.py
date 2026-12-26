# SPDX-License-Identifier: MIT
"""Protocols 11–14: controlled English allocation rules with explicit scope and bounds.

A publication carries both the original English clause and a server-derived
reading. Only the latter and the canonical grammar determine automatic overlap.
"""
import re
import hashlib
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
CURRENT_PROTOCOL = 14
ENGLISH_PROTOCOLS = (11, 12, 13, 14)
VERBS = ("verify|check|review|request|confirm|compare|require|retain|keep|file|"
         "attach|archive|record|preserve|safeguard|photocopy|document|collect|inspect|retire|"
         "withdraw|remove|replace|examine|validate|obtain|apply|assess|use")
PROCEDURE = re.compile(rf"^({VERBS})\s+(.+)$")
# The historical comma rule must still reproduce prior publication decisions.
LEGACY_SECOND = re.compile(rf"^(.+?),\s*({VERBS})\b")
# Do not infer a second duty from a separator alone (e.g. a list of nouns).
# A verb after punctuation is ambiguous even when the operator omits spaces.
SECOND = re.compile(rf"""[,/&:+.!?()–—-]\s*["']?\s*(?:then |also |please |to )*(?:{VERBS})\b""")
# From protocol 14, examine the whole object phrase, irrespective of the
# separator or intervening modifiers. Preserve protocol 13's earlier checks.
ACTION_WORD = re.compile(rf"\b(?:{VERBS})\b")
# These final nouns are common in single-object evidence instructions.
# A controlled action must have an object. Ambiguous wording elsewhere
# requires clarification, even if the author intended a noun.
FINAL_NOUN = re.compile(r"\b(?:the|a|an) [a-z -]+ (?:record|document|file|request|review|check)$")


def _extra_action(phrase):
    for token in ACTION_WORD.finditer(phrase):
        if token.end() == len(phrase) and FINAL_NOUN.search(phrase):
            continue
        return True
    return False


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


def reading(text, *, protocol=CURRENT_PROTOCOL):
    require(protocol in ENGLISH_PROTOCOLS, "Unknown English reading protocol")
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
    require(m and not re.search(r"\b(?:and|or|then|also|but)\b",line),HINT,409)
    rest=m.group(2)
    second = SECOND.search(rest) if protocol >= 13 else LEGACY_SECOND.match(rest)
    if protocol >= 14 and not second:
        second = _extra_action(rest)
    require(not second,"One instruction per rule. Split the second evidence duty.",409)
    return dict(kind="procedure",subject=rest,scope="manual",direction="must",action=m.group(1),
                operator="",amount="",additional=[],split_required=False)


def valid(text, *, protocol=CURRENT_PROTOCOL):
    try:
        reading(text, protocol=protocol)
    except RuleError:
        return False
    return True


def needs_split(text):
    """Recognise archived compound duties that now require separate review."""
    try:
        reading(text)
    except RuleError as exc:
        return "One instruction" in str(exc)
    return False


def _explicit_object(text):
    """Only draw scope conclusions for an exact named object, never for prose."""
    raw = re.sub(r"^(?:the|all) +", "", text.strip())
    if raw + "s" in SUBJECTS:
        raw += "s"
    try:
        subject,scope,op,value = _fields(raw)
    except RuleError:
        return None
    return dict(subject=subject,scope=scope,operator=op,amount=value)


def _disjoint(x,y):
    if x['subject'] != y['subject']:
        return True
    if x['scope'] != y['scope'] and any(x['scope'] in g and y['scope'] in g for g in GROUPS):
        return True
    lo,hi=_interval(x)
    lower,upper=_interval(y)
    return max(lo,lower)>min(hi,upper)


def conflict_state(a, b, *, protocol=CURRENT_PROTOCOL):
    """Three-valued comparison: conflict / compatible / unknown.

    An unresolved overlap blocks publication. Restate the duty with an
    explicit object or replace the active rule under policy review.
    """
    require(protocol in ENGLISH_PROTOCOLS, "Unknown English comparison protocol")
    if not valid(a, protocol=protocol) or not valid(b, protocol=protocol):
        # Keep legacy conflict detection for clauses outside the English grammar.
        return "conflict" if historical.conflict(a,b) else "unknown"
    x,y=reading(a, protocol=protocol),reading(b, protocol=protocol)
    if x['kind']=='procedure' or y['kind']=='procedure':
        proc,other=(x,y) if x['kind']=='procedure' else (y,x)
        if other['kind']=='procedure':
            return "compatible"
        # An imperative can restate a forbidden allocation in different words.
        # Only that case needs human review; an unrelated evidence check stays
        # compatible (e.g. "Verify seasonal receipts" vs "Receipts must count").
        verb={"archive":"file","attach":"file","keep":"retain","preserve":"retain",
              "safeguard":"retain","photocopy":"retain","record":"retain",
              "check":"verify","review":"verify","inspect":"verify","validate":"verify",
              "confirm":"verify","compare":"verify","examine":"verify"}.get(proc['action'],proc['action'])
        if other['direction'] not in ('deny','exempt'):
            return "compatible"
        # Filing and retention are both custody duties: "must not be filed" and
        # "keep/retain/preserve documents" can contradict each other. Treat the
        # whole custody family as one axis so a forbidden duty cannot be
        # restated with a different custody verb.
        custody={"file","retain"}
        if verb==other['action'] or (verb in custody and other['action'] in custody):
            obj=_explicit_object(proc["subject"])
            if obj and _disjoint(obj,other):
                return "compatible"
            return "unknown"
        return "compatible"
    # Protocol 11 compared two structured clauses by exact action only.
    # Retain that historical decision when replaying an old publication.
    # Filing is not necessarily retention. The vocabulary cannot know
    # whether one implies the other under a particular custody policy.
    if protocol >= 12 and {x["action"], y["action"]} == {"file", "retain"}:
        if frozenset((x["direction"], y["direction"])) in v6.OPPOSED and not _disjoint(x, y):
            return "unknown"
        return "compatible"
    if x['subject']!=y['subject'] or x['action']!=y['action']:
        return "compatible"
    if frozenset([x["direction"],y["direction"]]) not in v6.OPPOSED:
        return "compatible"
    return "compatible" if _disjoint(x,y) else "conflict"


def conflict(a,b):
    """Backward-compatible boolean view; unknown is not a clean bill of health."""
    return conflict_state(a,b)=="conflict"


def unresolved(a,b):
    return conflict_state(a,b)=="unknown"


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

def preview_digest(clause):
    return hashlib.sha256(clause.encode("utf-8")).hexdigest()[:16]


def check_preview(data, clause):
    """A submitted preview must describe this text. Headless clients may omit it."""
    if "clause_digest" in data:
        require(bool(data["clause_digest"]), "Preview the clause before submitting.",409)
        require(data["clause_digest"] == preview_digest(clause),
                "Clause changed since preview. Review the latest text.",409)

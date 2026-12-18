"""Institution-wide notices. Private case material stays out of the notice board."""
import re
import json
import os
import unicodedata
from datetime import datetime, timedelta
from .core import now
from .core import description, integer, require, ROLES

EVENTS = ("rule_published", "rule_opinion")
THRESHOLD = 2


def target(s):
    if s["phase"] == "authorised":
        a = s["authorisation"]
        chosen = a["candidate"]
        if chosen and (chosen not in s["baseline"] or a.get("reconsidered")):
            return a["seq"], "decision", chosen
    if s["phase"] == "released":
        p = s.get("pending_revision")
        if p and p.get("approval") and (p["kind"] == "policy" or p.get("candidate")):
            return p["approval"]["seq"], p["kind"], p.get("candidate")
    return None


def active(s):
    t = target(s)
    notices = s.get("notices", [])
    return notices[-1] if t and notices and notices[-1]["authority"] == t[0] else None


def public_text(s, value, label):
    text = description(value, label, minimum=5, maximum=500)
    for c in s["candidates"]:
        token = c["id"]
        require(not re.search(r"(?<![A-Za-z0-9_-])" + re.escape(token) + r"(?![A-Za-z0-9_-])", text, re.I),
                "Public text must omit applicant identifiers")
    return text


def normal(text):
    value = unicodedata.normalize("NFKC", text).casefold()
    return "".join(c for c in value if c.isalnum())


def comparisons(s, values, strict=True):
    required = {c["id"] for c in s["candidates"]}
    require(isinstance(values, dict) and set(values) == required,
            "Check every shortlisted applicant", 409)
    rows = {k: description(v, "private comparison", minimum=3, maximum=400)
            for k, v in values.items()}
    if strict:
        keys = [normal(v) for v in rows.values()]
        require(all(len(k) >= 5 and k not in {"checked", "notapplicable", "unknown", "verified",
                    "已完成核查", "已核查通过"} for k in keys) and len(set(keys)) == len(rows),
                "Record distinct evidence and findings for each applicant")
    return rows


def prior_notice(s):
    """Keep a blocked thread across a withdrawal or a change of authorisation."""
    if active(s):
        return active(s)
    t = target(s)
    if not t:
        return None
    # Only a later response on the same thread supersedes a blocking comment.
    answered = {n.get("previous") for n in s.get("notices", []) if n.get("response")}
    for n in reversed(s.get("notices", [])):
        if n["kind"] == t[1] and n["blocked"] and n["seq"] not in answered:
            return n
        if (n["kind"] == t[1] and n.get("thread") and n["seq"] not in answered
                and n["seq"] not in {x.get("rule_id") for x in s["decision_log"]}):
            return n
    return None


def scope(db, s):
    events = [json.loads(row[0]) for row in db.execute(
        "SELECT document FROM events WHERE kind IN ('batch_opened','rule_published',"
        "'released','revision_registered') ORDER BY seq")]
    return rules(events, s["domain"], s["data_class"])


def period():
    value = os.environ.get("CREDREVIEW_NOTICE_MINUTES", "0")
    require(value.isascii() and value.isdigit() and len(value) <= 6, "Invalid notice period")
    return integer(int(value), "notice minutes", 0, 525600)


def deadline(n):
    return (datetime.fromisoformat(n["posted"]) +
            timedelta(minutes=n.get("minutes", 0))).isoformat(timespec="milliseconds")


def resolve_scope(data, ids):
    require(isinstance(ids, list) and data.get("scope_ids", []) == ids and all(type(x) is int for x in data.get("scope_ids", [])),
            "Notice changed. Check the current rule list.", 409)
    action = data.get("operation", "add" if not ids else None)
    require(action in ("add", "replace", "retire"), "Choose a rule operation")
    old = data.get("replaces")
    require((action == "add" and old is None) or
            (action != "add" and type(old) is int and old in ids),
            "Select a current rule to replace or retire")
    return {"scope_ids": ids, "operation": action, "replaces": old}


def make(s, actor, kind, data, *, replay=False, current_ids=None):
    t = target(s)
    require(t and not s.get("pending_revision", {}).get("closure"), "No pending exception or policy", 409)
    authority, mode, candidate = t
    cur = active(s)
    if kind == "rule_published":
        strict = not replay or s.get("public_review", 0) >= 2 or "operation" in data
        if strict:
            cur = prior_notice(s)
        require(integer(data.get("authority"),"authority",1,2**53-1) == authority, "Approval changed",409)
        previous = cur["seq"] if cur else None
        require(type(data.get("previous")) is type(previous) and data.get("previous") == previous, "Notice changed. Refresh.",409)
        clause = public_text(s,data.get("clause"),"general rule")
        if mode == "policy":
            require(clause == s["pending_revision"]["clause"],"Publish the exact reviewed policy clause")
        rows = data.get("checks")
        checks = comparisons(s, rows, strict)
        base = {"authority":authority,"kind":mode,"candidate":candidate,"clause":clause,
                "rationale":public_text(s,data.get("rationale"),"public rationale"),
                "checks":checks,"previous":previous}
        if strict:
            ids = data.get("scope_ids") if replay else current_ids
            require(isinstance(ids, list), "Missing list of current rules")
            base.update(resolve_scope(data, ids))
            base["minutes"] = integer(data.get("minutes"), "notice minutes", 0, 525600) if replay else period()
            if cur and (cur["blocked"] or cur.get("thread")):
                base["thread"] = cur.get("thread", cur["seq"])
                base["refiled"] = cur["authority"] != authority or bool(cur.get("refiled"))
                base["same_text"] = any(
                    n["candidate"] == candidate and normal(n["clause"]) == normal(clause)
                    for n in s["notices"] if n["seq"] == base["thread"] or
                    n.get("thread") == base["thread"])
            if any(ch.isdecimal() for ch in clause):
                base["boundary"] = public_text(s, data.get("boundary"), "threshold comparison")
                require(len(normal(base["boundary"])) >= 10, "Explain both sides of the threshold")
            if base["operation"] == "retire":
                require(mode == "policy", "Retirement requires a policy revision")
        if cur:
            base["response"] = public_text(s,data.get("response"),"public response")
        return base
    require(cur and not cur["blocked"] and integer(data.get("notice"),"notice",1,2**53-1)==cur["seq"],
            "Notice changed or suspended. Refresh.",409)
    vote = data.get("opinion")
    require(vote in ("approve","reject","object"),"Choose an explicit opinion")
    if vote != "object":
        require(len(cur["approvals"]) < THRESHOLD,"Review is complete",409)
        excluded = {cur["actor"],*s["reviewers"],*s.get("assessment_actors",[]),
                    *(row["actor"] for row in s["decision_log"])}
        require(actor not in excluded and actor not in cur["approvals"],"Independent supervisors required",403)
    extra = {}
    if vote == "approve" and cur.get("refiled"):
        choice = data.get("disposition")
        require(choice in ("addressed", "unrelated") and
                (choice != "unrelated" or not cur["same_text"]),
                "Review the earlier objection and record its disposition")
        require(all(o.get("disposition") == choice for o in cur["opinions"]
                    if o["opinion"] == "approve"), "Supervisors disagree. Object and republish.", 409)
        extra["disposition"] = choice
    return {**extra,"notice":cur["seq"],"opinion":vote,"comment":public_text(s,data.get("comment"),"public comment"),
            "authority":authority,"candidate":candidate,"kind":mode,"draft_hash":cur["hash"]}


def project_notice(s, e):
    p = e["payload"]
    row = {**p, "seq":e["seq"],"actor":e["actor"],"hash":e["hash"]}
    if e["type"]=="rule_published":
        s.setdefault("notices",[]).append({**row,"posted":e["timestamp"],"opinions":[],"approvals":[],"blocked":False})
    else:
        item = s["notices"][-1]
        item["opinions"].append(row)
        if p["opinion"]=="approve":
            item["approvals"].append(e["actor"])
        else:
            item["blocked"]=True


def ready(n):
    return bool(n and not n["blocked"] and len(n["approvals"])==THRESHOLD)


def seal(s, at=None):
    if not target(s):
        return {}
    n=active(s)
    require(ready(n),"Public rule review required before registration",409)
    require((at or now()) >= deadline(n), "Public rule review period has not ended", 409)
    return {"mandate":n["opinions"][-1]["seq"],"rule_id":n["seq"],"rule_hash":n["hash"]}


def ensure(db, s, data):
    proof=seal(s)
    if not proof:
        require(not any(k in data for k in ("rule_id","rule_hash","mandate")), "Notice changed", 409)
    if proof:
        require(all(type(data.get(k)) is type(v) and data[k] == v for k, v in proof.items()),
                "Notice changed. Refresh before registration.", 409)
        n = active(s)
        require(n.get("scope_ids") == [x["id"] for x in scope(db, s)],
                "Notice changed. Republish under the current rules.", 409)
        for actor in active(s)["approvals"]:
            require(db.execute("SELECT 1 FROM users WHERE name=? AND role='supervisor' AND active=1",
                               (actor,)).fetchone(),"Supervisor inactive. Publish again.",409)
    return proof


def rules(events, domain, data_class):
    # Addenda remain in force across policy labels in the same decision domain.
    scope=set()
    notices={}
    result=[]
    for e in events:
        p=e["payload"]
        if e["type"]=="batch_opened" and (p["domain"],p.get("data_class"))==(domain,data_class):
            scope.add(e["batch"])
        if e["batch"] not in scope:
            continue
        if e["type"]=="rule_published":
            notices[e["seq"]]=p
        if e["type"] in ("released","revision_registered") and "rule_id" in p:
            item = notices[p["rule_id"]]
            result = [r for r in result if r["id"] != item.get("replaces")]
            if item.get("operation") != "retire":
                result.append({"id":p["rule_id"], "clause":item["clause"], "registered":e["seq"]})
    return result


def coverage(s, data, *, replay=False):
    if not s.get("standards"):
        return {}
    values=data.get("standards_checked")
    require(isinstance(values,dict) and set(values)=={c["id"] for c in s["candidates"]},
            "Apply the published standards to the entire shortlist",409)
    return {"standards_checked":comparisons(s, values, not replay or s.get("public_review",0) >= 2)}


def validate_staff(events):
    roles,enabled={},set()
    entries, contexts, drafts = {}, {}, {}
    for e in events:
        kind,p,actor=e["type"],e["payload"],e["actor"]
        if kind == "batch_opened":
            contexts[e["batch"]] = (p["domain"],p.get("data_class"))
        if kind == "rule_published":
            drafts[e["seq"]] = p
        if kind == "rule_published" or (kind in ("released","revision_registered") and "rule_id" in p):
            draft = p if kind == "rule_published" else drafts[p["rule_id"]]
            if "scope_ids" in draft:
                actual = rules(events[:e["seq"]-1], *contexts[e["batch"]])
                require(draft["scope_ids"] == [r["id"] for r in actual], "Stale rule list")
        if kind=="user_created":
            roles[p["username"]]=p["role"]
            enabled.add(p["username"])
        elif kind=="user_status":
            (enabled.add if p["active"] else enabled.discard)(p["username"])
        elif kind=="rule_published":
            require(actor in enabled and roles.get(actor)=="analyst","Invalid publication actor")
            entries[e["seq"]]=[]
        elif kind=="rule_opinion":
            require(actor in enabled and (p["opinion"]=="object" or roles.get(actor)=="supervisor"),
                    "Invalid oversight actor")
            if p["opinion"]=="approve":
                entries[p["notice"]].append(actor)
        elif kind in ("released","revision_registered") and "rule_id" in p:
            require(all(a in enabled for a in entries[p["rule_id"]]),"Inactive supervisor")
        elif kind=="batch_opened" and p.get("public_review"):
            require(p.get("standards",[])==rules(events[:e["seq"]-1],p["domain"],p["data_class"]),
                    "Published rule snapshot mismatch")


def submit(store, actor, batch, data, kind):
    from .core import project
    with store.tx(write=True) as db:
        roles=("analyst",) if kind=="rule_published" else (
            tuple(ROLES) if data.get("opinion")=="object" else ("supervisor",))
        store.guard(db,actor,*roles)
        if kind=="rule_opinion":
            notice=integer(data.get("notice"),"notice",1,2**53-1)
            row=db.execute("SELECT batch FROM events WHERE kind='rule_published' AND seq=?",(notice,)).fetchone()
            require(row,"Unknown notice",404)
            batch=row[0]
        s=project(store.events(db,batch))
        ids = [x["id"] for x in scope(db,s)] if kind == "rule_published" else None
        return store.append(db,actor,kind,batch,make(s,actor,kind,data,current_ids=ids))


def describe(s,db):
    t=target(s)
    if not t:
        return None
    n=active(s)
    current = scope(db,s)
    previous = prior_notice(s)
    stale = bool(n and n.get("scope_ids") != [x["id"] for x in current])
    ok=ready(n) and not stale and now() >= deadline(n)
    if ok:
        ok=all(db.execute("SELECT active FROM users WHERE name=?",(name,)).fetchone()[0] for name in n["approvals"])
    return {"proof":seal(s) if ok else {}, "current":current, "stale":stale,
            "previous":previous["seq"] if previous else None, "minutes":period(),
            "deadline":deadline(n) if n else None,
            "authority":t[0],"kind":t[1],"notice":n["seq"] if n else None,"ready":ok,
            "blocked":bool(n and n["blocked"]),"count":len(n["approvals"]) if n else 0}


def board(store, actor):
    from .core import project
    out=[]
    with store.tx() as db:
        store.guard(db,actor,*ROLES)
        for batch, in db.execute("SELECT DISTINCT batch FROM events WHERE kind='rule_published'"):
            events=store.events(db,batch)
            s=project(events)
            applied={e["payload"]["rule_id"] for e in events if "rule_id" in e["payload"]}
            for n in s["notices"]:
                status=("adopted" if n["seq"] in applied else "closed" if n is not active(s)
                        else "blocked" if n["blocked"] else "approved" if ready(n) else "open")
                if status in ("approved","open") and s.get("pending_revision",{}).get("closure"):
                    status="paused"
                if status=="approved" and not describe(s,db)["ready"]:
                    status="waiting" if now() < deadline(n) else "paused"
                out.append(dict(id=n["seq"],status=status,domain=s["domain"],data_class=s["data_class"],
                    clause=n["clause"],rationale=n["rationale"],previous=n["previous"],response=n.get("response"),
                    boundary=n.get("boundary"), operation=n.get("operation","add"),replaces=n.get("replaces"),
                    refiling=n.get("refiled",False),same_text=n.get("same_text",False),
                    posted=n["posted"], deadline=deadline(n), scope_ids=n.get("scope_ids",[]),
                    checked=len(n["checks"]),digest=n["hash"],count=len(n["approvals"]),signed=actor in n["approvals"],
                    opinions=[{"opinion":v["opinion"],"comment":v["comment"],"disposition":v.get("disposition")} for v in n["opinions"]]))
    return sorted(out,key=lambda x:-x["id"])

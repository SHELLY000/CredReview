# SPDX-License-Identifier: MIT
"""Institution-wide notices. Private case material stays out of the notice board."""
import re
import json
import os
import unicodedata
from datetime import datetime, timedelta
from .core import now
from functools import partial
from . import _conditions_v5 as legacy
from . import _conditions_v6 as v6
from . import _conditions_v7 as v7
from . import rules_en, _rules_v10
from . import conditions as current_checks, _conditions_v8 as protocol8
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


# Only clear pairs with the same surrounding wording are machine-detectable.
# No equivalence of arbitrary legal text is assumed.
MODALS = current_checks.MODAL
LEGACY_MODALS = re.compile(
    r"(?:一律|均|都|一概)?(?P<deny>不得|不应当|不应|不能|不允许|禁止|不可|严禁|无需|不必|"
    r"\b(?:must|shall|should|may|can)\s+not\b|\bcannot\b)|"
    r"(?:一律|均|都|一概)?(?P<allow>必须|须要|应当|允许|可以|准予|须|应|"
    r"\b(?:must|shall|should|may|can)\b)", re.I)


def oppositions(clause):
    text = unicodedata.normalize("NFKC", clause)
    out = set()
    for m in LEGACY_MODALS.finditer(text):
        key = (normal(text[:m.start()]), normal(text[m.end():]))
        if any(key):
            out.add((key, m.lastgroup == "allow"))
    return out


def check_addition(clause, active_rules, removed=None, *, protocol=rules_en.CURRENT_PROTOCOL):
    if protocol == 10:
        # v0.3.9 through v0.3.12 shared a wire format. Replay the original
        # admissible grammar. Current preflight handles tightened conditions.
        _rules_v10.reading(clause)
        for rule in active_rules:
            if rule["id"] == removed:
                continue
            if removed is not None and not _rules_v10.valid(rule["clause"]):
                continue
            require(_rules_v10.valid(rule["clause"]), "Invalid protocol 10 rule",409)
            require(not _rules_v10.conflict(clause,rule["clause"]), "Protocol 10 conflict",409)
        return
    if protocol in rules_en.ENGLISH_PROTOCOLS:
        rules_en.reading(clause, protocol=protocol)
        for rule in active_rules:
            if rule["id"] == removed:
                continue
            if removed is not None and not rules_en.valid(rule["clause"], protocol=protocol):
                continue  # Other historical repairs still block new batches.
            require(rules_en.valid(rule["clause"], protocol=protocol), f"Review legacy rule #{rule['id']} before adding a rule.",409)
            state=rules_en.conflict_state(clause, rule["clause"], protocol=protocol)
            require(state!="conflict", f"Rule conflict #{rule['id']}. Use policy revision.",409)
            require(state!="unknown",
                    f"Rule #{rule['id']} cannot be compared automatically. Restate the duty "
                    "with a disjoint scope or submit a reviewed policy replacement.",409)
        return
    if protocol in (7, 8, 9):
        parser = {7: v7, 8: protocol8, 9: current_checks}[protocol]
        require(not parser.multiple(clause),
                "One instruction per rule. Split the text and put reasons in the rationale.", 409)
    if protocol in (5, 6, 7, 8, 9):
        compare = {5: partial(legacy.conflict, modals=LEGACY_MODALS),
                   6: v6.conflict, 7: v7.conflict, 8: protocol8.conflict, 9: current_checks.conflict}[protocol]
        for rule in active_rules:
            if rule["id"] != removed and compare(clause, rule["clause"]):
                require(False, f"Rule conflict #{rule['id']}. Use policy revision.", 409)
        return
    # Keep protocol 4 replay byte-for-byte compatible.
    inverse = {(k, not yes) for k, yes in oppositions(clause)}
    for rule in active_rules:
        if rule["id"] != removed and inverse & oppositions(rule["clause"]):
            require(False, f"Rule conflict #{rule['id']}. Use policy revision.", 409)


def check_snapshot(active_rules, *, protocol=rules_en.CURRENT_PROTOCOL):
    # Older databases may already contain opposing clauses. Keep their past
    # snapshots readable while requiring a policy repair before a new batch.
    for i, item in enumerate(active_rules):
        check_addition(item["clause"], active_rules[:i], protocol=protocol)


def compare_ids(notice):
    if notice.get("operation") == "retire":
        return []
    return [str(i) for i in notice["scope_ids"] if i != notice.get("replaces")]


def compatibility(s, notice, data, *, supervisor=False):
    expected = set(compare_ids(notice))
    answers = data.get("compatibility", {})
    require(isinstance(answers, dict) and set(answers) == expected,
            "Compatibility required for each retained rule")
    result = {}
    for key in sorted(expected):
        reason = public_text(s, answers[key], "compatibility finding")
        require(len(normal(reason)) >= 10 and
                (not supervisor or normal(reason) != normal(notice["compatibility"][key])),
                "Compatibility requires an independent explanation")
        result[key] = reason
    return result


def check_locations(rows):
    # A shared contract is valid. Distinguish its provisions when findings
    # differ only by numbering, spacing, case or punctuation.
    groups = {}
    for item in rows.values():
        stem = re.sub(r"\d+$", "", normal(item["finding"]))
        require(stem not in {"材料已核查完毕","核查完毕","核查已完成","已核查完毕",
                             "verificationcomplete","documentschecked","checkcomplete"},
                "Evidence reference and substantive finding required")
        groups.setdefault(stem, []).append(item)
    for group in groups.values():
        if len(group) < 2:
            continue
        places = [normal(row.get("locator", "")) for row in group]
        require(all(len(x) >= 2 and not x.isdecimal() for x in places)
                and len({(normal(row["reference"]), x) for row, x in zip(group, places)}) == len(group),
                "Repeated finding. Specify the applicant fact or a distinct source location.")


LIMIT_HINT = re.compile(
    r"至少|至多|不低于|不高于|不少于|不多于|超过|不满|低于|高于|上限|下限|"
    r"[一二两三四五六七八九十百千万]\s*(?:次|宗|项|件|张|份|回|周|季|人|家|档|级|场|小时|轮|倍)|"
    r"\b(?:at least|at most|no more than|less than|more than|minimum|maximum|exceeds?)\b", re.I)


def limit_requested(previous):
    return bool(previous and (previous.get("limit_required") or
                any(o.get("request_limit") for o in previous["opinions"])))


def private_checks(s, values, *, modern=True, precise=True, checks=current_checks):
    """Keep evidence locators private, separate from the analyst's findings."""
    require(isinstance(values, dict) and set(values) == {c["id"] for c in s["candidates"]},
            "Check every shortlisted applicant", 409)
    rows = {}
    for key, row in values.items():
        require(isinstance(row, dict), "Evidence reference and finding required")
        ref = description(row.get("reference"), "private reference", minimum=3, maximum=160)
        finding = description(row.get("finding"), "private finding", minimum=5, maximum=400)
        label = normal(ref)
        prose = re.sub(r"\d", "", normal(finding))
        # A compact percentage such as 核对利率<5% has four non-numeric
        # characters. Count a typed rate as one detail, from protocol 9 onward.
        rate_detail = (checks in (current_checks, _rules_v10, rules_en) and len(prose) == 4
                       and any(m.group("percent") for m in current_checks.FACT.finditer(current_checks.literal(finding))))
        require(len(label) >= 3 and label not in {"none", "null", "missing", "unknown", "checked"}
                and (len(prose) >= 5 or rate_detail) and prose not in
                {"checked", "notapplicable", "unknown", "verified", "已完成核查", "已核查通过"}
                and label != normal(finding), "Evidence reference and substantive finding required")
        rows[key] = {"reference": ref, "finding": finding}
        if modern and row.get("locator"):
            rows[key]["locator"] = description(row["locator"], "private location", minimum=2, maximum=160)
    if modern:
        (checks.locations if precise else check_locations)(rows)
    elif len({(normal(r["reference"]), normal(r["finding"])) for r in rows.values()}) != len(rows):
        require(False,
            "Record distinct evidence and findings for each applicant")
    return rows


# A language hint supplements the explicit declaration. It cannot establish fairness.
QUANTITIES = re.compile(
    r"\d|[〇零壹贰叁肆伍陆柒捌玖拾佰仟萬亿億]|[一二两三四五六七八九十百千万]{2,}"
    r"|[一二两三四五六七八九十百千万](?:分|元|岁|成|日|年|月|天|期|倍|笔|户|个|万|千|百)"
    r"|\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|"
    r"forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion)\b", re.I)


def requires_sample(clause, declared):
    require(type(declared) is bool, "Declare whether the clause sets a threshold")
    return declared or bool(QUANTITIES.search(unicodedata.normalize("NFKC", clause)))


def opinion_state(notice):
    opinions = notice["opinions"] if notice else []
    last = opinions[-1] if opinions else None
    # The first dissent suspends this notice, so only one dissent can be open on it.
    return {"seen_opinion": last["seq"] if last else 0,
            "responding_to": last["seq"] if last and last["opinion"] != "approve" else None}


def reviewed_change(pending, current):
    require("operation" in pending, "Policy proposal predates this protocol. Withdraw and resubmit.", 409)
    if pending["operation"] != "add":
        require(any(r["id"] == pending["replaces"] and r["clause"] == pending["old_clause"]
                    for r in current), "Rule target changed. Withdraw and resubmit.", 409)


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
        updated = not replay or s.get("public_review", 0) >= 3 or "seen_opinion" in data
        if strict:
            cur = prior_notice(s)
        if updated:
            seen = opinion_state(cur)
            require(all(type(data.get(k)) is type(v) and data.get(k) == v for k,v in seen.items()),
                    "Opinion changed. Review the latest comments.", 409)
        require(integer(data.get("authority"),"authority",1,2**53-1) == authority, "Approval changed",409)
        previous = cur["seq"] if cur else None
        require(type(data.get("previous")) is type(previous) and data.get("previous") == previous, "Notice changed. Refresh.",409)
        clause = public_text(s,rules_en.source(data),"general rule")
        if not replay:
            rules_en.check_preview(data,clause)
        if mode == "policy":
            require(clause == s["pending_revision"]["clause"],"Publish the exact reviewed policy clause")
        rows = data.get("checks")
        v14 = not replay or s.get("public_review",0) >= 14 or data.get("review_protocol") == 14
        v13 = v14 or s.get("public_review",0) >= 13 or data.get("review_protocol") == 13
        v12 = v13 or s.get("public_review",0) >= 12 or data.get("review_protocol") == 12
        v11 = v12 or s.get("public_review",0) >= 11 or data.get("review_protocol") == 11
        v10 = v11 or s.get("public_review",0) >= 10 or data.get("review_protocol") == 10
        v9 = v10 or s.get("public_review",0) >= 9 or data.get("review_protocol") == 9
        v8 = v9 or s.get("public_review",0) >= 8 or data.get("review_protocol") == 8
        current = v8 or s.get("public_review",0) >= 7 or data.get("review_protocol") == 7
        latest = current or s.get("public_review",0) >= 6 or data.get("review_protocol") == 6
        checks_api = rules_en if v11 else _rules_v10 if v10 else current_checks if v9 else protocol8 if v8 else v7 if current else v6 if latest else legacy
        precise = latest or s.get("public_review",0) >= 5 or data.get("review_protocol") == 5
        modern = precise or s.get("public_review",0) >= 4 or data.get("review_protocol") == 4
        compare_text = checks_api.issue_key if current else checks_api.literal if precise else normal
        checks = private_checks(s, rows, modern=modern, precise=precise, checks=checks_api) if updated else comparisons(s, rows, strict)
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
                    n["candidate"] == candidate and compare_text(n["clause"]) == compare_text(clause)
                    for n in s["notices"] if n["seq"] == base["thread"] or
                    n.get("thread") == base["thread"])
            if updated:
                base.update(seen)
                if mode == "decision":
                    require(base["operation"] == "add",
                            "Policy review required for replacement or retirement", 409)
                else:
                    approved = s["pending_revision"]
                    require("operation" in approved and all(base[k] == approved[k]
                            for k in ("operation", "replaces")),
                            "Policy operation differs from approved proposal", 409)
                base["limited"] = data.get("limited")
                needs_boundary = requires_sample(clause, base["limited"])
                if modern:
                    if v10:
                        base["reading"] = (rules_en.reading(clause, protocol=14 if v14 else 13 if v13 else 12 if v12 else 11)
                                           if v11 else _rules_v10.reading(clause))
                    elif v9:
                        base["reading"] = current_checks.reading(clause)
                    base["review_protocol"] = 14 if v14 else 13 if v13 else 12 if v12 else 11 if v11 else 10 if v10 else 9 if v9 else 8 if v8 else 7 if current else 6 if latest else 5 if precise else 4
                    if precise and checks_api.manual_amount(clause):
                        base["manual_amount"] = True
                        needs_boundary = True
                    base["limit_required"] = limit_requested(cur)
                    needs_boundary = (needs_boundary or base["limit_required"] or
                                      bool(LIMIT_HINT.search(unicodedata.normalize("NFKC", clause))))
                    base["compatibility"] = compatibility(s, base, data)
            else:
                needs_boundary = any(ch.isdecimal() for ch in clause)
            if needs_boundary:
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
    if cur.get("review_protocol") in range(4, rules_en.CURRENT_PROTOCOL + 1):
        if vote == "approve":
            extra["compatibility"] = compatibility(s, cur, data, supervisor=True)
        if data.get("request_limit"):
            require(vote == "object" and data["request_limit"] is True,
                    "Request a comparison by filing an objection")
            extra["request_limit"] = True
    if vote == "approve" and "limited" in cur and cur.get("boundary"):
        extra["sample"] = public_text(s, data.get("sample"), "supervisor boundary finding")
        require(len(normal(extra["sample"])) >= 10 and normal(extra["sample"]) != normal(cur["boundary"]),
                "Explain the independent boundary comparison")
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
        require(n.get("review_protocol") == rules_en.CURRENT_PROTOCOL, "Notice changed. Republish under the current rules.", 409)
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
    if not replay or s.get("public_review",0) >= 3 or any(isinstance(v,dict) for v in values.values()):
        v14 = not replay or s.get("public_review",0) >= 14 or data.get("coverage_protocol") == 14
        v13 = v14 or s.get("public_review",0) >= 13 or data.get("coverage_protocol") == 13
        v12 = v13 or s.get("public_review",0) >= 12 or data.get("coverage_protocol") == 12
        v11 = v12 or s.get("public_review",0) >= 11 or data.get("coverage_protocol") == 11
        v10 = v11 or s.get("public_review",0) >= 10 or data.get("coverage_protocol") == 10
        v9 = v10 or s.get("public_review",0) >= 9 or data.get("coverage_protocol") == 9
        v8 = v9 or s.get("public_review",0) >= 8 or data.get("coverage_protocol") == 8
        current = v8 or s.get("public_review",0) >= 7 or data.get("coverage_protocol") == 7
        latest = current or s.get("public_review",0) >= 6 or data.get("coverage_protocol") == 6
        checks_api = rules_en if v11 else _rules_v10 if v10 else current_checks if v9 else protocol8 if v8 else v7 if current else v6 if latest else legacy
        precise = latest or s.get("public_review",0) >= 5 or data.get("coverage_protocol") == 5
        modern = precise or s.get("public_review",0)>=4 or any("locator" in v for v in values.values() if isinstance(v,dict))
        result = {"standards_checked":private_checks(s, values, modern=modern, precise=precise, checks=checks_api)}
        if v14 and s.get("public_review",0) < 14:
            result["coverage_protocol"] = 14
        elif v13 and s.get("public_review",0) < 13:
            result["coverage_protocol"] = 13
        elif v12 and s.get("public_review",0) < 12:
            result["coverage_protocol"] = 12
        elif v11 and s.get("public_review",0) < 11:
            result["coverage_protocol"] = 11
        elif v10 and s.get("public_review",0) < 10:
            result["coverage_protocol"] = 10
        elif v9 and s.get("public_review",0) < 9:
            result["coverage_protocol"] = 9
        elif v8 and s.get("public_review",0) < 8:
            result["coverage_protocol"] = 8
        elif current and s.get("public_review",0) < 7:
            result["coverage_protocol"] = 7
        elif latest and s.get("public_review",0) < 6:
            result["coverage_protocol"] = 6
        elif precise and s.get("public_review",0) < 5:
            result["coverage_protocol"] = 5
        return result
    return {"standards_checked":comparisons(s, values, s.get("public_review",0) >= 2)}


def validate_staff(events):
    roles,enabled={},set()
    entries, contexts, drafts = {}, {}, {}
    for e in events:
        kind,p,actor=e["type"],e["payload"],e["actor"]
        if kind == "batch_opened":
            contexts[e["batch"]] = (p["domain"],p.get("data_class"))
        if kind == "revision_proposed" and p.get("kind") == "policy" and "operation" in p:
            reviewed_change(p, rules(events[:e["seq"]-1], *contexts[e["batch"]]))
        if kind == "rule_published":
            drafts[e["seq"]] = p
        if kind == "rule_published" or (kind in ("released","revision_registered") and "rule_id" in p):
            draft = p if kind == "rule_published" else drafts[p["rule_id"]]
            if "scope_ids" in draft:
                actual = rules(events[:e["seq"]-1], *contexts[e["batch"]])
                if draft.get("review_protocol") in range(4, rules_en.CURRENT_PROTOCOL + 1) and draft["operation"]!="retire":
                    check_addition(draft["clause"], actual, draft.get("replaces"), protocol=draft["review_protocol"])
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
            if p["public_review"] >= 4:
                require(p["public_review"] in range(4, rules_en.CURRENT_PROTOCOL + 1), "Unknown review protocol")
                check_snapshot(p.get("standards",[]), protocol=p["public_review"])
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
        ids = None
        if kind == "rule_published":
            current = scope(db, s)
            ids = [x["id"] for x in current]
            pending = s.get("pending_revision", {})
            if pending.get("kind") == "policy":
                reviewed_change(pending, current)
        payload = make(s,actor,kind,data,current_ids=ids)
        if kind == "rule_published" and payload["operation"] != "retire":
            check_addition(payload["clause"], current, payload["replaces"])
        return store.append(db,actor,kind,batch,payload)


def describe(s,db):
    t=target(s)
    if not t:
        return None
    n=active(s)
    current = scope(db,s)
    previous = prior_notice(s)
    stale = bool(n and (n.get("review_protocol") != rules_en.CURRENT_PROTOCOL or n.get("scope_ids") != [x["id"] for x in current]))
    ok=ready(n) and not stale and now() >= deadline(n)
    if ok:
        ok=all(db.execute("SELECT active FROM users WHERE name=?",(name,)).fetchone()[0] for name in n["approvals"])
    return {**opinion_state(previous), "require_limit":limit_requested(previous), "proof":seal(s) if ok else {}, "current":current, "stale":stale,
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
                    clause=n["clause"],reading=n.get("reading"),rationale=n["rationale"],previous=n["previous"],response=n.get("response"),
                    responding_to=n.get("responding_to"),limited=n.get("limited"), manual_amount=n.get("manual_amount",False),
                    compatibility=n.get("compatibility",{}), limit_required=n.get("limit_required",False),
                    boundary=n.get("boundary"), operation=n.get("operation","add"),replaces=n.get("replaces"),
                    refiling=n.get("refiled",False),same_text=n.get("same_text",False),
                    posted=n["posted"], deadline=deadline(n), scope_ids=n.get("scope_ids",[]),
                    checked=len(n["checks"]),digest=n["hash"],count=len(n["approvals"]),signed=actor in n["approvals"],
                    opinions=[{"seq":v["seq"],"compatibility":v.get("compatibility",{}),"request_limit":v.get("request_limit",False),"sample":v.get("sample"),"opinion":v["opinion"],"comment":v["comment"],"disposition":v.get("disposition")} for v in n["opinions"]]))
        live = {}
        for row in out:
            key = row["domain"], row["data_class"]
            if key not in live:
                live[key] = {r["id"] for r in scope(db,row)}
            row["in_force"] = row["id"] in live[key]
    return sorted(out,key=lambda x:-x["id"])

def preflight(bundle):
    """Read-only comparison of active rules in each verified export scope."""
    from .core import verify_bundle
    checkpoint = verify_bundle(bundle)
    events = bundle["events"]
    scopes = {(e["payload"]["domain"], e["payload"].get("data_class"))
              for e in events if e["type"] == "batch_opened"}
    report = []
    for domain, kind in sorted(scopes, key=str):
        active = rules(events, domain, kind)
        pairs = [[a["id"], b["id"]] for i, a in enumerate(active)
                 for b in active[i+1:] if rules_en.conflict(a["clause"], b["clause"])]
        undetermined = [[a["id"], b["id"]] for i, a in enumerate(active)
                        for b in active[i+1:] if rules_en.unresolved(a["clause"], b["clause"])]
        pairs.extend([a["id"], a["id"]] for a in active if current_checks.internal(a["clause"]))
        legacy_rules = [a["id"] for a in active if not rules_en.valid(a["clause"])]
        split = [a["id"] for a in active if a["id"] in legacy_rules and (current_checks.multiple(a["clause"]) or rules_en.needs_split(a["clause"]))]
        review = [a["id"] for a in active if current_checks.manual_amount(a["clause"])]
        report.append(dict(domain=domain, data_class=kind, active=len(active),
                           conflicts=pairs, unresolved=undetermined, manual_amount=review,
                           split_required=split, revision_required=legacy_rules))
    return {"checkpoint":checkpoint, "scopes":report}

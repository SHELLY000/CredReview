# SPDX-License-Identifier: MIT
"""Append-only corrections and prospective policy versions. No automatic grading."""
from __future__ import annotations

from collections import defaultdict
import re

from .core import admissible, description, integer, require


def attachment(data):
    value = data.get("file_sha256", "")
    require(isinstance(value, str) and (not value or re.fullmatch("[a-f0-9]{64}", value)),
            "Expected a SHA-256 file digest")
    return {"file_sha256": value} if value else {}


def support(data):
    return {"reason": description(data.get("reason"), minimum=5),
            "reference": description(data.get("reference"), "evidence reference", maximum=400),
            **attachment(data)}


def repairable(clause):
    """Only a previously accepted, now split-required instruction is eligible."""
    from .rules_en import valid, needs_split
    return valid(clause, protocol=12) and needs_split(clause)


def latest_policy(state):
    # A retired case can host a repair only for its own registered successor.
    for row in reversed(state.get("revisions", [])):
        if row["kind"] == "policy" and row.get("registration"):
            return row["policy"]
    return None


def proposal(state, actor, data, *, replay=False, current=()):
    require(state["phase"] == "released" and not state.get("pending_revision"),
            "A registered case without a pending revision is required", 409)
    base = integer(data.get("base"), "Prior decision", 1, 2**53-1)
    require(base == state["revision_head"], "Case changed. Refresh before proposing.", 409)
    kind = data.get("kind")
    require(kind in ("decision", "policy"), "Choose a decision or policy revision")
    result = {"kind": kind, "base": base,
              "topic": description(data.get("topic"), "new circumstance", maximum=120), **support(data)}
    if kind == "decision":
        candidate = data.get("candidate")
        require("candidate" in data and (candidate is None or admissible(state, candidate)),
                "A correction cannot override the batch eligibility or budget limits")
        require(candidate != state["effective"]["candidate"], "The proposed allocation has not changed")
        result["candidate"] = candidate
    else:
        policy = description(data.get("policy"), "new policy version", maximum=400)
        require(policy != state["policy"], "Use a new policy version")
        if replay and state.get("public_review", 0) < 2:
            clause = description(data.get("clause"), "new rule", minimum=5)
        else:
            from .oversight import public_text
            from . import rules_en, _rules_v10
            clause = public_text(state, rules_en.source(data), "new rule")
            if not replay:
                rules_en.check_preview(data,clause)
            if not replay or state.get("public_review",0)>=11:
                rules_en.reading(clause, protocol=state["public_review"] if replay else rules_en.CURRENT_PROTOCOL)
            elif state.get("public_review",0)==10:
                _rules_v10.reading(clause)
        result.update(policy=policy, clause=clause)
        if not replay or state.get("public_review", 0) >= 3 or "operation" in data:
            op, old = data.get("operation"), data.get("replaces")
            require(op in ("add","replace","retire"), "Select the policy operation")
            require((op == "add" and old is None) or
                    (op != "add" and type(old) is int and old > 0), "Select a current rule")
            before = None
            if old is not None:
                if replay:
                    before = description(data.get("old_clause"), "target clause", minimum=5, maximum=500)
                else:
                    before = next((r["clause"] for r in current if r["id"] == old), None)
                    require(before is not None, "Rule target changed. Refresh before proposing.", 409)
            result.update(operation=op, replaces=old, old_clause=before)
            if "repair_source" in data:
                source = data["repair_source"]
                require(source and source == latest_policy(state) and op in ("replace", "retire")
                        and repairable(before), "Only a registered successor can repair a compound duty", 409)
                result["repair_source"] = source
    return result


def decision_auditors(state):
    # Include reviews before registration and retain past assignments.
    return {state["authorisation"]["actor"]} | {
        r["actor"] for r in state["decision_log"]
        if r["event"] == "revision_reviewed" and r["kind"] == "decision"
    }


def staffing(db, state, proposer):
    """Evaluate the actual active pool inside the current transaction."""
    active = {row["name"] for row in db.execute(
        "SELECT name FROM users WHERE role='auditor' AND active=1")}
    return eligible_staff(active, state, proposer)


def eligible_staff(active, state, proposer):
    """Shared by live checks and replay of a ledger containing account events."""
    available = active - decision_auditors(state)
    pending = state.get("pending_revision", {})
    excluded = {proposer, state["effective"]["auditor"], state["authorisation"]["actor"]}
    candidates = active - excluded - set(state["assessment_actors"])
    needs_pair = any(v["candidate"] is not None for v in state["votes"].values())
    def enough(pool):
        return (not needs_pair or len(pool) >= 2) and all(
            pool - {a["actor"]} for a in state["pending_assessments"].values())
    approver = pending.get("approval", {}).get("actor")
    return {"assessors": sorted(available),
            "reviewers": sorted(a for a in candidates if enough(available - {a})),
            "ready": enough(available) and (not approver or approver in active),
            "pair_required": needs_pair}


STAFFING_ERROR = ("Independent coverage unavailable. Ask an administrator to add or "
                  "reactivate independent auditors, refresh and reassign the case.")


def current_link(state, reviewer):
    decision = state["effective"]
    chosen = decision["candidate"]
    if (decision.get("topic") and chosen and chosen not in state["baseline"] and
            state["votes"][reviewer]["candidate"] == chosen):
        return {"decision": decision["seq"], "topic": decision["topic"]}
    return None


def review(state, actor, data, *, strict=True):
    pending = state.get("pending_revision")
    seq = integer(data.get("proposal"), "Proposal", 1, 2**53-1)
    require(pending and seq == pending["seq"] and not pending.get("approval") and not pending.get("closure"),
            "Review the current pending proposal only", 409)
    require(actor not in (pending["actor"], state["effective"]["auditor"], state["authorisation"]["actor"]),
            "An auditor independent of the proposal and prior decision is required", 403)
    if strict and pending["kind"] == "decision":
        require(actor not in state["assessment_actors"],
                "An assessor cannot review a decision correction in the same case", 403)
    require(type(data.get("approve")) is bool, "An explicit review decision is required")
    return {"proposal": seq, "approve": data["approve"], "kind": pending["kind"],
            "candidate": pending.get("candidate"), **support(data)}


def account_active(db, name):
    row = db.execute("SELECT active FROM users WHERE name=?", (name,)).fetchone()
    return bool(row and row["active"])


def require_active_approver(db, name):
    require(account_active(db, name), "Approver inactive. Obtain a fresh approval or restore the account.", 409)


def can_close(state, actor):
    pending = state["pending_revision"]
    return actor not in {pending["actor"], pending.get("approval", {}).get("actor"),
                          pending.get("closure", {}).get("actor"), *decision_auditors(state)}


def closure_payload(state, actor, data, decide, *, replay=False):
    """End an abandoned proposal only. Never transfer its approval or change the allocation."""
    pending = state.get("pending_revision")
    seq = integer(data.get("proposal"), "Proposal", 1, 2**53-1)
    require(pending and pending["seq"] == seq, "No matching pending revision", 409)
    result = {"proposal": seq, "kind": pending["kind"], **support(data)}
    request = pending.get("closure")
    if not decide:
        require(not request, "Closure already requested", 409)
        require(actor != pending["actor"], "Use ordinary withdrawal for your own proposal", 403)
        approval = pending.get("approval", {}).get("seq")
        require(data.get("approval") == approval, "Approval changed. Refresh the case.", 409)
        history = pending.get("closure_history", [])
        if not replay or state.get("submission_checks") or "last_close" in data:
            last = history[-1]["decision"]["seq"] if history else None
            seen = data.get("last_close")
            require(seen == last and type(seen) is type(last),
                    "Closure history changed. Refresh and review the latest decision.", 409)
            require(all(row["request"]["reference"].strip().casefold() != result["reference"].casefold()
                        for row in history), "New closure evidence required after dismissal.", 409)
            result["last_close"] = last
        return {**result, "approval": approval}
    request_id = integer(data.get("request"), "Closure request", 1, 2**53-1)
    require(request and request["seq"] == request_id, "Closure request changed", 409)
    require(can_close(state, actor), "An independent auditor must decide closure", 403)
    require(type(data.get("close")) is bool, "Explicit closure disposition required")
    return {**result, "request": request_id, "close": data["close"]}


def withdrawal(state, actor, data):
    pending = state.get("pending_revision")
    seq = integer(data.get("proposal"), "Proposal", 1, 2**53-1)
    require(pending and seq == pending["seq"], "No matching pending revision", 409)
    require(actor == pending["actor"], "Only the proposer can withdraw this revision", 403)
    return {"proposal": seq, "kind": pending["kind"], **support(data)}


def registration(state, data, *, strict=True):
    pending = state.get("pending_revision")
    auth = integer(data.get("authorisation"), "Authority", 1, 2**53-1)
    require(pending and not pending.get("closure") and pending.get("approval") and pending["approval"]["seq"] == auth,
            "A current independent revision approval is required", 409)
    if strict:
        if pending["kind"] == "decision":
            require(pending["approval"]["actor"] not in state["assessment_actors"],
                    "Conflicting roles. Withdraw and reassign this correction.", 403)
        ref = description(data.get("reference"), "registration reference", maximum=400)
        require(all(r["reference"].strip().casefold() != ref.casefold()
                    for r in state["decision_log"] if r["event"] in ("released", "revision_registered")),
                "Use a new registration reference for this case", 409)
    return {"proposal": pending["seq"], "authorisation": auth, "kind": pending["kind"],
            "candidate": pending.get("candidate"),
            "reference": description(data.get("reference"), "registration reference", maximum=400)}


def apply_revision(state, event):
    kind, data, seq, actor = (event[k] for k in ("type", "payload", "seq", "actor"))
    item = {**data, "actor": actor, "seq": seq, "time": event["timestamp"]}
    if kind == "revision_proposed":
        state["pending_revision"] = item
        state["revisions"].append(item)
        return
    pending = state["pending_revision"]
    if kind == "revision_close_requested":
        pending["closure"] = item
        return
    if kind == "revision_close_decided":
        request = pending.pop("closure")
        pending.setdefault("closure_history", []).append({"request": request, "decision": item})
        if not data["close"]:
            return
    elif kind == "revision_withdrawn":
        pending["withdrawal"] = item
    elif kind == "revision_reviewed":
        if data["approve"]:
            pending["approval"] = item
            return
        pending["dismissal"] = item
    else:
        pending["registration"] = item
        if pending["kind"] == "decision":
            state["effective"] = {**item, "auditor": pending["approval"]["actor"],
                                  "topic": pending["topic"]}
    state["revision_head"] = seq
    del state["pending_revision"]


def validate_revision(state, event):
    kind, data, actor = event["type"], event["payload"], event["actor"]
    strict = state.get("separate_duties") or data.get("separate_duties")
    require(actor not in state["reviewers"], "A voter cannot revise this decision")
    if kind == "revision_proposed":
        expected = proposal(state, actor, data, replay=True)
    elif kind == "revision_reviewed":
        expected = review(state, actor, data, strict=strict)
    elif kind in ("revision_close_requested", "revision_close_decided"):
        expected = closure_payload(state, actor, data, kind == "revision_close_decided", replay=True)
    elif kind == "revision_withdrawn":
        expected = withdrawal(state, actor, data)
    else:
        expected = registration(state, data, strict=strict)
        for k in ("mandate","rule_id","rule_hash"):
            if k in data:
                expected[k]=data[k]
        if "active_required" in data:
            expected["active_required"] = True
        if "witness" in data:
            expected["witness"] = data["witness"]
    if "separate_duties" in data:
        expected["separate_duties"] = True
    require(data == expected, "Inconsistent revision event")


def policy_snapshot(version, standards, protocol):
    """Keep the version lineage, but do not reinstate a displaced clause."""
    if version is None:
        return {}
    snapshot = dict(version)
    rid = snapshot.pop("rule_id", None)
    if protocol >= 3 and rid is not None and not any(r["id"] == rid for r in standards):
        return {"policy_history": dict(snapshot, rule_id=rid)}
    return {"policy_revision": snapshot}


def policy_index(events):
    """Validate cross-case version lineage in chronological order on a full export."""
    used, retired, active = set(), {}, {}
    openings, proposals, successors = {}, {}, {}
    for e in events:
        kind, p, batch = e["type"], e["payload"], e["batch"]
        if kind == "batch_opened":
            scope = (p["domain"], p.get("data_class"))
            key = (*scope, p["policy"])
            require(key not in retired, "New batch uses a retired policy", 409)
            expected = policy_snapshot(active.get(key), p.get("standards", []), p.get("public_review", 0))
            require({k:p[k] for k in ("policy_revision","policy_history") if k in p} == expected,
                    "Policy snapshot differs from its approval")
            openings[batch] = key
            used.add(key)
        elif kind == "revision_proposed" and p["kind"] == "policy":
            proposals[e["seq"]] = e
        elif kind == "revision_registered" and p["kind"] == "policy":
            old = openings[batch]
            source = proposals[p["proposal"]]
            if "repair_source" in source["payload"]:
                label = source["payload"]["repair_source"]
                require(successors.get(batch) == label, "Invalid repair lineage", 409)
                old = (*old[:2], label)
            new = (*old[:2], source["payload"]["policy"])
            require(old not in retired and new not in used, "Policy version conflict", 409)
            used.add(new)
            retired[old] = new[2]
            successors[batch] = new[2]
            active[new] = {"previous": old[2], "clause": source["payload"]["clause"],
                           "registration": e["seq"], "source": e["hash"], "rule_id": p.get("rule_id")}
    # Resolve each retired label to the end of its own lineage.
    for key, label in retired.items():
        while (*key[:2], label) in retired:
            label = retired[(*key[:2], label)]
        retired[key] = label
    return used, retired, active


def policy_check(index, state, target, repair_source=None):
    used, retired, _ = index
    scope = (state["domain"], state["data_class"])
    source = state["policy"]
    if repair_source is not None:
        require(retired.get((*scope, source)) == repair_source == latest_policy(state),
                "Repair source is no longer current", 409)
        source = repair_source
    require((*scope, source) not in retired and (*scope, target) not in used,
            "The source policy has been retired or the new version already exists", 409)


def signals(store, db, state):
    """Count distinct currently supported departures. Never promote a rule automatically."""
    from .core import project
    groups = defaultdict(set)
    scope = ("domain", "data_class", "policy")
    for start in store.events(db, kinds=("batch_opened",)):
        if any(start["payload"].get(k) != state.get(k) for k in scope):
            continue
        case = project(store.events(db, start["batch"]))
        if case["phase"] != "released":
            continue
        effective = case["effective"]
        chosen, topic = effective["candidate"], effective.get("topic")
        if not topic or not chosen or chosen in case["baseline"]:
            continue
        if any(a["finding"] == "supported" and a.get("support_link") == current_link(case, name)
               and case["votes"][name]["candidate"] == chosen
               for name, a in case["assessments"].items()):
            groups[topic.casefold()].add(case["id"])
    return [{"topic": k, "count": len(v)} for k, v in sorted(groups.items()) if len(v) >= 2]


def revise(store, actor, batch_id, data, action):
    with store.tx(write=True) as db:
        roles = {"request_close": ("analyst",), "decide_close": ("auditor",),
                 "withdraw": ("analyst", "auditor"), "propose": ("analyst", "auditor"), "review": ("auditor",), "register": ("analyst",)}
        store.guard(db, actor, *roles[action])
        from .core import project
        events = store.events(db, batch_id)
        state = project(events)
        if action == "propose":
            from .oversight import scope
            current = scope(db, state) if data.get("kind") == "policy" else ()
            payload = proposal(state, actor, data, current=current)
            if payload["kind"] == "policy":
                index = policy_index(store.events(db, kinds=("batch_opened", "revision_proposed", "revision_registered")))
                policy_check(index, state, payload["policy"], payload.get("repair_source"))
            else:
                require(staffing(db, state, actor)["reviewers"], STAFFING_ERROR, 409)
            name = "revision_proposed"
        elif action in ("request_close", "decide_close"):
            deciding = action == "decide_close"
            payload = closure_payload(state, actor, data, deciding)
            if not deciding:
                require(not account_active(db, state["pending_revision"]["actor"]),
                        "An active proposer must withdraw their own proposal", 409)
            name = "revision_close_decided" if deciding else "revision_close_requested"
        elif action == "withdraw":
            payload = withdrawal(state, actor, data)
            name = "revision_withdrawn"
        elif action == "review":
            payload = review(state, actor, data)
            if payload["kind"] == "policy" and payload["approve"]:
                from .oversight import scope, reviewed_change
                reviewed_change(state["pending_revision"], scope(db, state))
            if payload["kind"] == "decision":
                pool = staffing(db, state, state["pending_revision"]["actor"])
                require(actor in pool["reviewers"], STAFFING_ERROR, 409)
            name = "revision_reviewed"
        else:
            payload = registration(state, data)
            require_active_approver(db, state["pending_revision"]["approval"]["actor"])
            payload["active_required"] = True
            if payload["kind"] == "decision":
                require(staffing(db, state, state["pending_revision"]["actor"])["ready"],
                        STAFFING_ERROR, 409)
            store.require_migration_resolved(db, state["domain"])
            if payload["kind"] == "policy":
                pending = state["pending_revision"]
                policy_check(store.policy_index(db), state, pending["policy"], pending.get("repair_source"))
            elif payload["candidate"] is not None:
                store.check_restrictions(db, state, [u for u, v in state["votes"].items() if v["candidate"]])
            from .oversight import ensure
            payload.update(ensure(db,state,data))
            payload.update(store.witness(db, events, payload.get("mandate",payload["authorisation"])))
            name = "revision_registered"
        if not state.get("separate_duties"):
            payload["separate_duties"] = True
        return store.append(db, actor, name, batch_id, payload)

def validate_staff(events):
    """Replay the roster at each action, preserving the historical registration rule."""
    from .core import project
    roles, enabled, auditors, prefixes = {}, set(), set(), defaultdict(list)
    allowed = {"revision_withdrawn": ("analyst", "auditor"), "revision_proposed": ("analyst", "auditor"),
               "revision_reviewed": ("auditor",), "revision_registered": ("analyst",),
               "revision_close_requested": ("analyst",), "revision_close_decided": ("auditor",)}
    for e in events:
        kind, data, actor = e["type"], e["payload"], e["actor"]
        if kind in ("user_created", "user_status"):
            name = data["username"]
            if kind == "user_created":
                roles[name] = data["role"]
            if kind == "user_created" or data["active"]:
                enabled.add(name)
                if roles.get(name) == "auditor":
                    auditors.add(name)
            else:
                enabled.discard(name)
                auditors.discard(name)
            continue
        if e.get("batch") is None:
            continue
        earlier = prefixes[e["batch"]]
        if kind in allowed or kind == "released":
            strict = earlier[0]["payload"].get("registration_checks") or data.get("active_required")
            if kind in allowed:
                require(roles.get(actor) in allowed[kind] and actor in enabled, "Invalid revision actor")
            if strict and kind in ("released", "revision_registered"):
                authority = next((v for v in reversed(earlier) if v["seq"] == data["authorisation"]), None)
                require(authority and authority["actor"] in auditors, "Inactive approver at registration")
            if kind == "revision_close_requested":
                require(project(earlier)["pending_revision"]["actor"] not in enabled,
                        "Closure requested while the proposer was active")
            if data.get("kind") == "decision" and kind in (
                    "revision_proposed", "revision_reviewed", "revision_registered") and (
                    earlier[0]["payload"].get("separate_duties") or data.get("separate_duties")):
                state = project(earlier)
                proposer = state.get("pending_revision", {}).get("actor", actor)
                pool = eligible_staff(auditors, state, proposer)
                if kind == "revision_proposed":
                    require(pool["reviewers"], STAFFING_ERROR)
                elif kind == "revision_reviewed":
                    require(actor in pool["reviewers"], STAFFING_ERROR)
                else:
                    require(pool["ready"], STAFFING_ERROR)
        earlier.append(e)

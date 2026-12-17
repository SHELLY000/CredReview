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


def proposal(state, actor, data):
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
        result.update(policy=policy, clause=description(data.get("clause"), "new rule", minimum=5))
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
    require(pending and seq == pending["seq"] and not pending.get("approval"),
            "Review the current pending proposal only", 409)
    require(actor not in (pending["actor"], state["effective"]["auditor"], state["authorisation"]["actor"]),
            "An auditor independent of the proposal and prior decision is required", 403)
    if strict and pending["kind"] == "decision":
        require(actor not in state["assessment_actors"],
                "An assessor cannot review a decision correction in the same case", 403)
    require(type(data.get("approve")) is bool, "An explicit review decision is required")
    return {"proposal": seq, "approve": data["approve"], "kind": pending["kind"],
            "candidate": pending.get("candidate"), **support(data)}


def withdrawal(state, actor, data):
    pending = state.get("pending_revision")
    seq = integer(data.get("proposal"), "Proposal", 1, 2**53-1)
    require(pending and seq == pending["seq"], "No matching pending revision", 409)
    require(actor == pending["actor"], "Only the proposer can withdraw this revision", 403)
    return {"proposal": seq, "kind": pending["kind"], **support(data)}


def registration(state, data, *, strict=True):
    pending = state.get("pending_revision")
    auth = integer(data.get("authorisation"), "Authority", 1, 2**53-1)
    require(pending and pending.get("approval") and pending["approval"]["seq"] == auth,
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
    if kind == "revision_withdrawn":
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
        expected = proposal(state, actor, data)
    elif kind == "revision_reviewed":
        expected = review(state, actor, data, strict=strict)
    elif kind == "revision_withdrawn":
        expected = withdrawal(state, actor, data)
    else:
        expected = registration(state, data, strict=strict)
        if "witness" in data:
            expected["witness"] = data["witness"]
    if "separate_duties" in data:
        expected["separate_duties"] = True
    require(data == expected, "Inconsistent revision event")


def policy_index(events):
    """Validate cross-case version lineage in chronological order on a full export."""
    used, retired, active = set(), {}, {}
    openings, proposals = {}, {}
    for e in events:
        kind, p, batch = e["type"], e["payload"], e["batch"]
        if kind == "batch_opened":
            scope = (p["domain"], p.get("data_class"))
            key = (*scope, p["policy"])
            require(key not in retired, "New batch uses a retired policy", 409)
            require(p.get("policy_revision") == active.get(key), "Policy snapshot differs from its approval")
            openings[batch] = key
            used.add(key)
        elif kind == "revision_proposed" and p["kind"] == "policy":
            proposals[e["seq"]] = e
        elif kind == "revision_registered" and p["kind"] == "policy":
            old = openings[batch]
            source = proposals[p["proposal"]]
            new = (*old[:2], source["payload"]["policy"])
            require(old not in retired and new not in used, "Policy version conflict", 409)
            used.add(new)
            retired[old] = new[2]
            active[new] = {"previous": old[2], "clause": source["payload"]["clause"],
                           "registration": e["seq"], "source": e["hash"]}
    # Resolve each retired label to the end of its own lineage.
    for key, label in retired.items():
        while (*key[:2], label) in retired:
            label = retired[(*key[:2], label)]
        retired[key] = label
    return used, retired, active


def policy_check(index, state, target):
    used, retired, _ = index
    scope = (state["domain"], state["data_class"])
    require((*scope, state["policy"]) not in retired and (*scope, target) not in used,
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
        roles = {"withdraw": ("analyst", "auditor"), "propose": ("analyst", "auditor"), "review": ("auditor",), "register": ("analyst",)}
        store.guard(db, actor, *roles[action])
        from .core import project
        events = store.events(db, batch_id)
        state = project(events)
        if action == "propose":
            payload = proposal(state, actor, data)
            if payload["kind"] == "policy":
                index = policy_index(store.events(db, kinds=("batch_opened", "revision_proposed", "revision_registered")))
                policy_check(index, state, payload["policy"])
            else:
                require(staffing(db, state, actor)["reviewers"], STAFFING_ERROR, 409)
            name = "revision_proposed"
        elif action == "withdraw":
            payload = withdrawal(state, actor, data)
            name = "revision_withdrawn"
        elif action == "review":
            payload = review(state, actor, data)
            if payload["kind"] == "decision":
                pool = staffing(db, state, state["pending_revision"]["actor"])
                require(actor in pool["reviewers"], STAFFING_ERROR, 409)
            name = "revision_reviewed"
        else:
            payload = registration(state, data)
            if payload["kind"] == "decision":
                require(staffing(db, state, state["pending_revision"]["actor"])["ready"],
                        STAFFING_ERROR, 409)
            store.require_migration_resolved(db, state["domain"])
            if payload["kind"] == "policy":
                policy_check(store.policy_index(db), state, state["pending_revision"]["policy"])
            elif payload["candidate"] is not None:
                store.check_restrictions(db, state, [u for u, v in state["votes"].items() if v["candidate"]])
            payload.update(store.witness(db, events, payload["authorisation"]))
            name = "revision_registered"
        if not state.get("separate_duties"):
            payload["separate_duties"] = True
        return store.append(db, actor, name, batch_id, payload)

# SPDX-License-Identifier: MIT
from credreview.research import DEMO_PASSWORD


def supervisors(store):
    for name in ("oversight1", "oversight2"):
        store.add_user("admin", name, "supervisor", DEMO_PASSWORD)


def draft(state):
    r = state["oversight"]
    clause = (state["pending_revision"]["clause"] if r["kind"] == "policy"
              else "Verify seasonal receipts for every shortlisted applicant.")
    policy = state.get("pending_revision", {})
    checks = {str(x["id"]): "The existing requirement still applies alongside this new check."
              for x in r["current"] if x["id"] != policy.get("replaces") and policy.get("operation") != "retire"}
    return dict(compatibility=checks, authority=r["authority"], clause=clause, limited=False,
                seen_opinion=r["seen_opinion"], responding_to=r["responding_to"],
                scope_ids=[x["id"] for x in r["current"]], operation=policy.get("operation", "add"), replaces=policy.get("replaces"),
                rationale="Use the same evidence standard across the shortlist.",
                checks={x["id"]: dict(reference="DOC-"+x["id"], finding="Source compared with buyer invoice", locator="Invoice row "+x["id"]) for x in state["candidates"]})


def assessment(store, notice):
    item = next(v for v in store.rule_board("admin") if v["id"] == notice)
    return {key: "Reviewed both terms and found no conflicting instruction." for key in item["compatibility"]}


def clear(store, batch="A", analyst="analyst"):
    state = store.batch(analyst, batch)
    r = state.get("oversight")
    if r and not r["ready"] and not state.get("pending_revision", {}).get("closure"):
        n = store.publish_rule(analyst, batch, draft(state))
        for actor in ("oversight1", "oversight2"):
            store.rule_opinion(actor, dict(compatibility=assessment(store,n["seq"]), notice=n["seq"], opinion="approve", comment="Uniform standard confirmed"))

def proof(store, batch="A", user="analyst"):
    return (store.batch(user, batch).get("oversight") or {}).get("proof", {})

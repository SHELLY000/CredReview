from credreview.research import DEMO_PASSWORD


def supervisors(store):
    for name in ("oversight1", "oversight2"):
        store.add_user("admin", name, "supervisor", DEMO_PASSWORD)


def draft(state):
    r = state["oversight"]
    clause = (state["pending_revision"]["clause"] if r["kind"] == "policy"
              else "Verify seasonal receipts for every shortlisted applicant.")
    return dict(authority=r["authority"], clause=clause,
                scope_ids=[x["id"] for x in r["current"]], operation="add",
                rationale="Use the same evidence standard across the shortlist.",
                checks={x["id"]: "Source compared / " + x["id"] for x in state["candidates"]})


def clear(store, batch="A", analyst="analyst"):
    state = store.batch(analyst, batch)
    r = state.get("oversight")
    if r and not r["ready"] and not state.get("pending_revision", {}).get("closure"):
        n = store.publish_rule(analyst, batch, draft(state))
        for actor in ("oversight1", "oversight2"):
            store.rule_opinion(actor, dict(notice=n["seq"], opinion="approve", comment="Uniform standard confirmed"))

def proof(store, batch="A", user="analyst"):
    return (store.batch(user, batch).get("oversight") or {}).get("proof", {})

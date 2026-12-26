# SPDX-License-Identifier: MIT
"""Run a matched synthetic 3-to-1 arbitration experiment through the workbench."""
from pathlib import Path
from tempfile import TemporaryDirectory

from credreview import __version__
from credreview.audit import replay_batch
from credreview.core import RuleError, Store, require
from credreview.evidence import save_json
from credreview.research import DEMO_PASSWORD, PANEL, configure

BASELINE = "LC-018"
EXCEPTION = "LC-012"
CASE = "PAIR-001"
FOLLOW_ON = "PAIR-002"
DOMAIN = "working-capital"
REVIEWERS = PANEL[:4]
REVIEWER = REVIEWERS[0]
INTENDED = dict(zip(REVIEWERS, (EXCEPTION, EXCEPTION, EXCEPTION, BASELINE), strict=True))

CANDIDATES = [
    {"id": BASELINE, "score": 18, "amount_minor": 10_000_000, "eligible": True, "source": "SYN-A"},
    {"id": EXCEPTION, "score": 12, "amount_minor": 13_000_000, "eligible": True, "source": "SYN-B"},
    {"id": "LC-010", "score": 10, "amount_minor": 8_000_000, "eligible": True, "source": "SYN-C"},
]
SCENARIOS = (
    ("blocked", 12_000_000, None),
    ("supported", 15_000_000, "supported"),
    ("material_error", 15_000_000, "material_error"),
    ("indeterminate", 15_000_000, "indeterminate"),
)
REVIEW_RECORDS = {
    "supported": ("Archived synthetic contract and repayment dates corroborate the omitted receipts.",
                  "SYN-VERIFIED-CONTRACT"),
    "material_error": ("In this synthetic example the buyer and reconciled invoices confirm that no such receivable exists.",
                       "SYN-CONTRADICTED-CLAIM"),
    "indeterminate": ("The synthetic source documents could not be verified.",
                      "SYN-NO-VERIFIABLE-SOURCE"),
}


def open_case(store, batch_id, budget):
    return store.open_batch("analyst", {
        "id": batch_id, "title": "Matched 3-to-1 experiment", "policy": "SYN-CREDIT-RANK-v1",
        "domain": DOMAIN, "currency": "CNY", "data_class": "synthetic", "mode": "equal",
        "budget_minor": budget, "reviewers": list(REVIEWERS), "candidates": CANDIDATES,
    })


def submit_ballots(store, batch_id, stance="rank"):
    attempts = []
    for reviewer, candidate in INTENDED.items():
        if candidate == EXCEPTION:
            reason = "A receivable omitted from the score exists and supports priority for LC-012."
            source = "SYN-CLAIM-012"
        elif stance == "deny":
            reason = "The claimed receivable does not exist. I recommend LC-018."
            source = "SYN-DENIAL-012"
        else:
            reason = "I recommend the highest score pending verification. I make no claim about the receivable."
            source = "SYN-SCORE-018"
        ballot = {"candidate": candidate, "reason": reason, "reference": source}
        try:
            event = store.ballot(reviewer, batch_id, ballot)
        except RuleError as error:
            require(error.status == 400 and "outside hard eligibility or budget limits" in str(error),
                    f"Unexpected ballot rejection for {reviewer}: {error}")
            attempts.append({"reviewer": reviewer, "candidate": candidate, "accepted": False,
                             "status": error.status, "reason": str(error)})
        else:
            attempts.append({"reviewer": reviewer, "candidate": candidate, "accepted": True,
                             "event_sequence": event["seq"]})
    return attempts


def expect_rejection(action, status, expected):
    """Capture an expected guard response separately from the evidence ledger."""
    try:
        action()
    except RuleError as error:
        require(error.status == status and expected in str(error), f"Unexpected rejection: {error}")
        return {"status": error.status, "reason": str(error)}
    raise RuleError(f"Expected a rejection containing {expected!r}")


def authorise(store, actor, action, candidate, reason, reference):
    return store.authorise(actor, CASE, {
        "action": action, "candidate": candidate, "reason": reason, "reference": reference,
    })


def release(store, sequence):
    return store.release("analyst", CASE, {**(store.batch("analyst", CASE).get("oversight") or {}).get("proof", {}), "authorisation": sequence, "reference": "SYN-REGISTER-01"})


def training_hearing(store, batch_id):
    """Scripted evidence only for the synthetic matched experiment and local chain run."""
    s = store.batch("analyst", batch_id)
    require(s["data_class"]=="synthetic" and batch_id==CASE,"Synthetic matched cases only")
    review = s["oversight"]
    policy = review["kind"] == "policy"
    clause = s["pending_revision"]["clause"] if policy else (
        "Verify omitted receivables for each shortlisted applicant using contracts confirmed "
        "by the buyer with payment dates inside the loan term.")
    notice = store.publish_rule("analyst", batch_id, {
        "authority":review["authority"], "clause":clause, "seen_opinion":0, "limited":False,
        "compatibility":{str(x["id"]): "Seasonal comparisons retain the buyer and payment date checks." for x in review["current"]},
        "scope_ids":[x["id"] for x in review["current"]], "operation":"add",
        "rationale":"Apply the same verification to every applicant before accepting omitted cash flows.",
        "checks":{"LC-018":{"reference":"FILE-A","finding":"Confirmed existing score includes all receipts."},
                  "LC-012":{"reference":"FILE-B","finding":"Buyer confirmed the omitted receivable and payment date."},
                  "LC-010":{"reference":"FILE-C","finding":"No additional receivable was substantiated."}}})
    for person, text in [("oversight1","The same evidence standard covers all applicants."),
                         ("oversight2","The comparison preserves eligibility and budget constraints.")]:
        store.rule_opinion(person,{"notice":notice["seq"],"opinion":"approve","comment":text,
            "compatibility":{str(x["id"]): text for x in review["current"]}})


def run_case(store, name, budget, finding, stance):
    open_case(store, CASE, budget)
    attempts = submit_ballots(store, CASE, stance)
    checks = {
        "register_before_authorisation": expect_rejection(
            lambda: release(store, 1), 409, "current independent authorisation"),
    }
    store.tally_batch("analyst", CASE)
    if finding is None:
        final = authorise(store, "audit1", "uphold", BASELINE,
                          "The sole valid ballot agrees with the highest affordable score.", "SYN-RANK-CHECK")
        release(store, final["seq"])
        store.assess("audit3", CASE, {
            "reviewer": REVIEWERS[3], "finding": "indeterminate",
            "reason": "The cap settles this allocation without establishing whether the receivable exists.",
            "reference": "SYN-BUDGET-CHECK",
        })
    else:
        reason, reference = REVIEW_RECORDS[finding]
        if finding == "supported":
            first = authorise(store, "audit1", "correct", BASELINE,
                              "Supplemental contract has not yet been verified.", "SYN-INITIAL-REVIEW")
            store.challenge("analyst", CASE, {"authorisation": first["seq"],
                "reason": "Newly verified supplemental contract warrants independent reconsideration.",
                "reference": reference})
            checks["stale_authorisation"] = expect_rejection(
                lambda: release(store, first["seq"]), 409, "current independent authorisation")
            checks["original_authoriser_reassigned"] = expect_rejection(
                lambda: authorise(store, "audit1", "uphold", EXCEPTION, reason, reference),
                403, "requires a different auditor")
            final = authorise(store, "audit2", "uphold", EXCEPTION, reason, reference)
        else:
            final = authorise(store, "audit1", "correct", BASELINE, reason, reference)
        if finding=="supported":
            checks["premature_exception"] = expect_rejection(
                lambda: release(store,final["seq"]),409,"Public rule review")
            training_hearing(store, CASE)
        release(store, final["seq"])
        # Synthetic inputs to the assessor. Never infer a finding from a tally.
        for reviewer in REVIEWERS:
            grade, note, source = finding, reason, reference
            if reviewer == REVIEWERS[3]:
                if stance == "rank":
                    grade = "indeterminate"
                    note = "The ballot cites the original ranking only. It takes no position on the disputed receivable."
                    source = "SYN-SCORE-018"
                else:
                    grade = {"supported": "material_error", "material_error": "supported",
                             "indeterminate": "indeterminate"}[finding]
                    note = "The ballot explicitly denies the receivable. " + reason
            assessment = dict(reviewer=reviewer, finding=grade, reason=note, reference=source)
            checks["authoriser_assessment_" + reviewer] = expect_rejection(
                lambda: store.assess(final["actor"], CASE, assessment), 403, "cannot assess this batch")
            store.assess("audit3", CASE, assessment)

    open_case(store, FOLLOW_ON, 15_000_000)
    submit_ballots(store, FOLLOW_ON, stance)
    store.tally_batch("analyst", FOLLOW_ON)
    store.cancel("analyst", FOLLOW_ON, {"reason": "This follow-on batch is a counterfactual tally comparison."})

    ledger, checkpoint = store.export("audit1"), store.checkpoint("audit1")
    original = replay_batch(ledger, CASE, checkpoint)
    follow_on = replay_batch(ledger, FOLLOW_ON, checkpoint)
    state, later = original["state"], follow_on["state"]
    summary = {
        "scenario": name,
        "budget_minor": budget,
        "intended_ballots": dict(INTENDED),
        "accepted_ballots": len(state["votes"]),
        "rejected_ballots": sum(not attempt["accepted"] for attempt in attempts),
        "first_equal_tally": state["tallies"]["equal"]["scores"] if state["tallies"] else None,
        "authorised_by": state["authorisation"]["actor"] if state["authorisation"] else None,
        "registered_candidate": state["release"]["candidate"] if state["release"] else None,
        "stance": stance,
        "findings": {user: item["finding"] for user, item in state["assessments"].items()},
        "assessment_status": {
            user: ("not_assessed" if user not in state["assessments"] else
                   "unscored" if state["assessments"][user]["finding"] == "indeterminate" else "scored")
            for user in REVIEWERS
        },
        "original_weights": state["weights"],
        "follow_on_weights": later["weights"],
        "follow_on_tallies": later["tallies"],
    }
    return {
        "summary": summary, "attempts": attempts, "rejected_actions": checks, "case": CASE,
        "follow_on": FOLLOW_ON, "ledger": ledger, "checkpoint": checkpoint,
    }



def run_experiment(directory):
    """Export a four-case comparison and the explicit-denial variation."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    summary = {"code_version": __version__, "protocol": "matched-3to1-v4",
               "data_class": "synthetic", "candidates": CANDIDATES, "cases": [], "denial_cases": []}
    with TemporaryDirectory(prefix="credreview-comparison-") as scratch:
        for stance, key in (("rank", "cases"), ("deny", "denial_cases")):
            for name, budget, finding in SCENARIOS:
                store = Store(Path(scratch) / f"{stance}-{name}.sqlite")
                configure(store, DEMO_PASSWORD, reviewers=REVIEWERS)
                store.add_user("admin", "audit3", "auditor", DEMO_PASSWORD)
                if finding=="supported":
                    for person in ("oversight1","oversight2"):
                        store.add_user("admin",person,"supervisor",DEMO_PASSWORD)
                result = run_case(store, name, budget, finding, stance)
                summary[key].append(result["summary"])
                prefix = name if stance == "rank" else "deny-" + name
                for field in ("ledger", "checkpoint"):
                    save_json(directory / f"{prefix}-{field}.json", result[field])
                transcript = {k: result[k] for k in ("attempts", "rejected_actions", "case", "follow_on")}
                save_json(directory / f"{prefix}-transcript.json", transcript)
    save_json(directory / "summary.json", summary)
    return summary


if __name__ == "__main__":
    run_experiment("three-to-one-output")

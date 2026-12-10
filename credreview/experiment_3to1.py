"""Run a matched synthetic 3-to-1 arbitration experiment through the workbench."""
from pathlib import Path
from tempfile import TemporaryDirectory

from . import __version__
from .audit import replay_batch
from .core import RuleError, Store, require
from .evidence import save_json
from .research import DEMO_PASSWORD, PANEL, configure

BASELINE = "LC-018"
EXCEPTION = "LC-012"
CASE = "PAIR-001"
FOLLOW_ON = "PAIR-002"
DOMAIN = "working-capital"
REVIEWERS = PANEL[:4]
INTENDED = dict(zip(REVIEWERS, (EXCEPTION, EXCEPTION, EXCEPTION, BASELINE), strict=True))
REVIEWER = REVIEWERS[0]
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
    "material_error": ("Independent synthetic records contradict the claimed receivable.",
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


def submit_ballots(store, batch_id):
    attempts = []
    for reviewer, candidate in INTENDED.items():
        ballot = {
            "candidate": candidate, "reason": "Pre-registered synthetic committee recommendation",
            "reference": "SYN-CLAIM-012" if candidate == EXCEPTION else "SYN-SCORE-018",
        }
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
    return store.release("analyst", CASE, {"authorisation": sequence, "reference": "SYN-REGISTER-01"})


def run_case(store, name, budget, finding):
    open_case(store, CASE, budget)
    attempts = submit_ballots(store, CASE)
    checks = {
        "register_before_authorisation": expect_rejection(
            lambda: release(store, 1), 409, "current independent authorisation"),
    }
    if finding is None:
        checks["tally_blocked"] = expect_rejection(
            lambda: store.tally_batch("analyst", CASE), 409, "Every reviewer must vote or recuse")
        store.cancel("analyst", CASE, {"reason": "Close the hard-cap test after recording rejected submissions."})
    else:
        store.tally_batch("analyst", CASE)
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
        release(store, final["seq"])
        assessment = {"reviewer": REVIEWER, "finding": finding, "reason": reason, "reference": reference}
        checks["authoriser_assessment"] = expect_rejection(
            lambda: store.assess(final["actor"], CASE, assessment), 403, "cannot assess this batch")
        store.assess("audit3", CASE, assessment)

    open_case(store, FOLLOW_ON, 15_000_000)
    submit_ballots(store, FOLLOW_ON)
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
        "assessed_reviewer": REVIEWER if finding is not None else None,
        "finding": state["assessments"][REVIEWER]["finding"] if finding is not None else None,
        "original_weights": state["weights"],
        "follow_on_weights": later["weights"],
        "follow_on_tallies": later["tallies"],
    }
    return {
        "summary": summary, "attempts": attempts, "rejected_actions": checks, "case": CASE,
        "follow_on": FOLLOW_ON, "ledger": ledger, "checkpoint": checkpoint,
    }


def run_experiment(directory):
    """Produce a stable summary and per-run evidence without opening a user database."""
    directory = Path(directory)
    with TemporaryDirectory(prefix="credreview-3to1-") as scratch:
        cases = []
        for name, budget, finding in SCENARIOS:
            store = Store(Path(scratch) / f"{name}.sqlite")
            configure(store, DEMO_PASSWORD, reviewers=REVIEWERS)
            store.add_user("admin", "audit3", "auditor", DEMO_PASSWORD)
            cases.append(run_case(store, name, budget, finding))

    summary = {
        "code_version": __version__,
        "protocol": "matched-3to1-v1",
        "data_class": "synthetic",
        "candidates": CANDIDATES,
        "cases": [result["summary"] for result in cases],
    }
    directory.mkdir(parents=True, exist_ok=True)
    for result in cases:
        name = result["summary"]["scenario"]
        for field in ("ledger", "checkpoint"):
            save_json(directory / f"{name}-{field}.json", result[field])
        save_json(directory / f"{name}-transcript.json",
                  {key: result[key] for key in ("attempts", "rejected_actions", "case", "follow_on")})
    save_json(directory / "summary.json", summary)
    return summary

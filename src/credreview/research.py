# SPDX-License-Identifier: MIT
"""Command-line training workspace and reproducible historical/synthetic runs."""
from __future__ import annotations

from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import os
import platform
from pathlib import Path
import random
import sqlite3
import tempfile

from . import __version__
from .core import Store, reliability, tally, verify_bundle
from .evidence import make_keys, save_json, sign_checkpoint, verify_signature

EXAMPLES = Path(__file__).parent / "examples"
# SEC-001: the shared demo password can be overridden per deployment, while the
# default stays intact for the acceptance scripts that import this constant.
DEMO_PASSWORD = os.environ.get("CREDREVIEW_DEMO_PASSWORD") or "CredReview-demo-2026"
PANEL = ("reviewer1", "reviewer2", "reviewer3", "reviewer4", "reviewer5")
CORE_ACCOUNTS = (("analyst", "analyst"), ("audit1", "auditor"), ("audit2", "auditor"))

# TRS-008: every random stream base lives here so the summary can publish them.
HISTORICAL_SEED = 20261206
BALLOT_SEED_BASE = 87100
REVIEW_SEED_BASE = 97100
EVAL_NOISE_SEED_BASE = 55100
TIE_BREAK_SEED_BASE = 65100
PER_SEED = 12


def configure(store, password, reviewers=PANEL):
    store.bootstrap("admin", password)
    for name, role in CORE_ACCOUNTS + tuple((member, "reviewer") for member in reviewers):
        store.add_user("admin", name, role, password)


def training_batch(batch_id, title):
    return {
        "id": batch_id, "title": title, "policy": "TRAINING-CREDIT-RANK-v1",
        "domain": "working-capital", "reviewers": list(PANEL[:3]), "mode": "equal",
        "currency": "CNY", "budget_minor": 12_000_000, "data_class": "synthetic",
        "candidates": [
            {"id": "LC-018", "score": 1800, "amount_minor": 10_000_000,
             "eligible": True, "source": "DEMO-CASHFLOW-018"},
            {"id": "LC-012", "score": 1200, "amount_minor": 9_000_000,
             "eligible": True, "source": "DEMO-CASHFLOW-012"},
            {"id": "LC-021", "score": 2100, "amount_minor": 15_000_000,
             "eligible": True, "source": "DEMO-CASHFLOW-021"},
        ],
    }


def setup_demo(store, seed):
    configure(store, DEMO_PASSWORD)
    store.add_user("admin", "audit3", "auditor", DEMO_PASSWORD)
    store.add_user("admin", "audit4", "auditor", DEMO_PASSWORD)
    for user in ("oversight1","oversight2"):
        store.add_user("admin",user,"supervisor",DEMO_PASSWORD)
    if seed:
        for batch_id, title in (
            ("TRAIN-001", "小微授信额度分配（演练）"),
            ("TRAIN-002", "季节性现金流复核（演练）"),
        ):
            store.open_batch("analyst", training_batch(batch_id, title))
    print("Training accounts: admin, analyst, audit1–audit4, reviewer1–reviewer5, oversight1–oversight2")
    print(f"Training-only password: {DEMO_PASSWORD}")
    print("!" * 72)
    print("演示口令仅限训练，正式影子使用必须改密。")
    print("The demo password is for training only; change it before any real shadow pilot.")
    print("!" * 72)


def historical_run(store, directory):
    source = EXAMPLES / "south_german_subset.csv"
    with source.open(encoding="utf-8", newline="") as file:
        rows = [{key: int(value) if key != "row_id" else value for key, value in row.items()}
                for row in csv.DictReader(file)]
    label_counts = Counter(row["original_label"] for row in rows)
    rng = random.Random(HISTORICAL_SEED)
    rng.shuffle(rows)
    picked = Counter()
    reference_cases = []
    for start in range(0, len(rows), 4):
        group = rows[start:start+4]
        options = []
        for row in group:
            score = 4000 + 350*row["account_status"] + 180*row["installment_band"] - 12*row["duration_months"]
            options.append({"id": row["row_id"], "score": score,
                            "amount_minor": row["transformed_amount"] * 100,
                            "eligible": True, "source": "UCI-522/" + row["row_id"]})
        options.sort(key=lambda c: (-c["score"], c["id"]))
        batch = f"SGC-B{start//4+1:03d}"
        event = store.open_batch("analyst", {
            "id": batch, "title": f"Historical replay {start//4+1}", "policy": "EXAMPLE-RANK-v1",
            "domain": "historical-consumer", "reviewers": list(PANEL[:3]), "mode": "equal",
            "currency": "DEM", "budget_minor": max(c["amount_minor"] for c in options),
            "data_class": "public-historical", "candidates": options,
        })
        baseline = event["payload"]["baseline"]
        target = baseline[0]
        alternative = next((c["id"] for c in options if c["id"] not in baseline), target)
        # Exercise the exception workflow with fictional votes independent of outcomes.
        for member, recommendation in zip(PANEL, (alternative, alternative, target)):
            store.ballot(member, batch, {"candidate": recommendation,
                "reason": "Synthetic committee input for historical-data replay",
                "reference": "REPLAY-INPUT/" + batch})
        decision = store.tally_batch("analyst", batch)
        proposed = decision["payload"]["proposed"]
        authority = store.authorise("audit1", batch, {
            "action": "uphold" if proposed == target else "correct", "candidate": target,
            "reason": "Demonstration protocol returns to the documented baseline",
            "reference": "REPLAY-PROTOCOL/v1",
        })
        store.release("analyst", batch, {"authorisation": authority["seq"], "reference": "SIMULATED/" + batch})
        selected_label = next(row["original_label"] for row in group if row["row_id"] == target)
        picked[selected_label] += 1
        reference_cases.append({
            "batch": batch, "applications": ";".join(c["id"] for c in options),
            "historical_labels": ";".join(str(next(row["original_label"] for row in group
                                                    if row["row_id"] == c["id"])) for c in options),
            "synthetic_committee_pick": proposed, "replay_final_pick": target,
            "independent_review_action": authority["payload"]["action"],
            "selected_original_label": selected_label,
        })
    bundle = store.export("audit1")
    head = verify_bundle(bundle)
    with tempfile.TemporaryDirectory() as scratch:
        private, public = Path(scratch) / "witness.pem", Path(scratch) / "verify.pem"
        make_keys(private, public)
        signed = sign_checkpoint(bundle, private, head)
        verify_bundle(bundle, verify_signature(signed, public))
    write_csv(directory / "historical_batches.csv", reference_cases)
    return {"source_rows": len(rows), "source_good": label_counts[1], "source_bad": label_counts[0],
            "batches": len(reference_cases),
            "ranking_exceptions_corrected": sum(r["independent_review_action"] == "correct" for r in reference_cases),
            "historical_labels_selected_good": picked[1], "historical_labels_selected_bad": picked[0],
            "events_verified": head["seq"], "signed_checkpoint_round_trip": True,
            "bundled_csv_sha256": hashlib.sha256(source.read_bytes()).hexdigest()}


SCENARIOS = {
    "stable_five": {"accuracy": (.93, .90, .89, .57, .54), "review": .60, "assessment": .80},
    "stable_four": {"accuracy": (.93, .90, .57, .54), "review": .60, "assessment": .80},
    "sparse_four": {"accuracy": (.93, .90, .57, .54), "review": .25, "assessment": .25},
    "shift_four": {"accuracy": (.93, .90, .57, .54), "review": .60, "assessment": .80},
    "imperfect_four": {"accuracy": (.93, .90, .57, .54), "review": .60, "assessment": .80,
                       "review_error": .15},
    # TRS-001: assessment-layer noise. Findings are flipped (supported <->
    # material_error) with probability eval_noise_p on an independent stream.
    "noisy_eval_p10": {"accuracy": (.93, .90, .57, .54), "review": .60, "assessment": .80,
                       "eval_noise_p": .10, "random_tie": True},
    "noisy_eval_p20": {"accuracy": (.93, .90, .57, .54), "review": .60, "assessment": .80,
                       "eval_noise_p": .20, "random_tie": True},
    # TRS-002: non-common-mode review error. Each reviewed arm draws its own
    # 15% error from a substream derived from REVIEW_SEED_BASE, so the paired
    # contrast is no longer forced to move in lockstep.
    "independent_review_error": {"accuracy": (.93, .90, .57, .54), "review": .60, "assessment": .80,
                                 "review_error_independent": .15, "random_tie": True},
}


def evaluation_finding(candidate, reference, noise_p=0.0, rng=None):
    """TRS-001: map a simulated ballot to an assessment finding.

    Without noise the finding is a deterministic read of the vote against the
    reference (legacy behaviour, no draw). With ``noise_p > 0`` the finding is
    confused symmetrically (supported <-> material_error) with probability
    ``noise_p`` using ``rng`` (one draw per call).
    """
    finding = "supported" if candidate == reference else "material_error"
    if noise_p and rng is not None and rng.random() < noise_p:
        finding = "material_error" if finding == "supported" else "supported"
    return finding


def _rate(numerator, denominator):
    return numerator / denominator if denominator else 0.0


def simulate(*, observer=None, scenarios=None, seeds=None):
    data = []
    decisions = []
    scenarios = SCENARIOS if scenarios is None else scenarios
    seeds = tuple(range(PER_SEED) if seeds is None else seeds)
    for scenario, parameters in scenarios.items():
        panel = PANEL[:len(parameters["accuracy"])]
        for seed in seeds:
            rng = random.Random(BALLOT_SEED_BASE + seed)
            review_rng = random.Random(REVIEW_SEED_BASE + seed)
            eval_rng = random.Random(EVAL_NOISE_SEED_BASE + seed)
            tie_rng = random.Random(TIE_BREAK_SEED_BASE + seed)
            noise_p = parameters.get("eval_noise_p", 0.0)
            indep_error = parameters.get("review_error_independent")
            # TRS-002: per-arm review-error substreams derived from the review base.
            indep_streams = {
                "fixed_review": random.Random(REVIEW_SEED_BASE + seed),
                "adaptive_review": random.Random(REVIEW_SEED_BASE + 1000 + seed),
                "random_tie": random.Random(REVIEW_SEED_BASE + 2000 + seed),
            }
            grades = {name: [] for name in panel}
            arm_names = ["fixed", "fixed_review", "adaptive_review"]
            if parameters.get("random_tie"):
                arm_names.append("random_tie")
            totals = {arm: Counter() for arm in arm_names}
            for index in range(360):
                reference = "B" if rng.random() < .35 else "A"
                independently_resolved = rng.random() < parameters["review"]
                observable = rng.random() < parameters["assessment"]
                flipped = "A" if reference == "B" else "B"
                if indep_error is not None:
                    wrong_by_arm = {}
                    if independently_resolved:
                        for arm_name, stream in indep_streams.items():
                            wrong_by_arm[arm_name] = stream.random() < indep_error
                else:
                    wrong_review = independently_resolved and review_rng.random() < parameters.get("review_error", 0)
                    review_choice = flipped if wrong_review else reference
                probabilities = parameters["accuracy"]
                if scenario == "shift_four" and index >= 180:
                    probabilities = (.50, .50, .89, .87)
                snapshot = {name: reliability(grades[name], "simulation", name) for name in panel}
                votes = {}
                for name, probability in zip(panel, probabilities, strict=True):
                    agrees = rng.random() < probability
                    votes[name] = {"candidate": reference if agrees else flipped}
                tallied = tally(votes)
                fixed = tallied["candidate"]
                adaptive = tally(votes, snapshot)["candidate"]
                if parameters.get("random_tie"):
                    # TRS-003: deterministic random tie-break among the tied leaders.
                    if fixed is not None:
                        tie_choice = fixed
                    else:
                        tie_choice = tie_rng.choice(tallied["leaders"]) if tallied["leaders"] else None

                def review(arm_name, choice):
                    # Simulated case evidence is identical across both review arms.
                    if not independently_resolved:
                        return choice
                    if indep_error is not None:
                        return flipped if wrong_by_arm[arm_name] else reference
                    return review_choice

                cases = {"fixed": (fixed, fixed), "fixed_review": (fixed, review("fixed_review", fixed)),
                         "adaptive_review": (adaptive, review("adaptive_review", adaptive))}
                if parameters.get("random_tie"):
                    cases["random_tie"] = (tie_choice, review("random_tie", tie_choice))
                if observer is not None:
                    observer.observe(scenario, seed, index, reference, votes, grades,
                                     snapshot, tallied, adaptive, independently_resolved,
                                     cases["fixed_review"][1], cases["adaptive_review"][1])
                if index >= 40:
                    for arm, (proposed, final) in cases.items():
                        # An available signal is not an intervention in the fixed arm.
                        performed = arm != "fixed" and independently_resolved
                        shared = int(wrong_review) if indep_error is None and independently_resolved else None
                        wrong_flag = int(final != reference) if performed else None
                        totals[arm].update({
                            "cases": 1, "right": int(final == reference),
                            "resolved": int(final is not None), "unresolved": int(final is None),
                            "ties_in_proposal": int(proposed is None),
                            "supported_exception_missed": int(reference == "B" and final == "A"),
                            "supported_exception_cases": int(reference == "B"),
                            "supported_exception_preserved": int(reference == "B" and final == "B"),
                            "unsupported_priority": int(reference == "A" and final == "B"),
                            "incorrect_priority_proposed": int(reference == "A" and proposed == "B"),
                            "incorrect_priority_corrected": int(reference == "A" and proposed == "B" and final == "A"),
                            "changed_by_review": int(proposed != final),
                            "verified_cases": int(observable),
                        })
                        decisions.append({"scenario": scenario, "seed": seed, "index": index, "arm": arm,
                                          "reference": reference, "proposed": proposed, "final": final,
                                          "independent_case_evidence": int(independently_resolved),
                                          "review_performed": int(performed),
                                          "shared_signal_wrong": shared,
                                          "independent_review_wrong": wrong_flag,
                                          "later_assessment_available": int(observable)})
                if observable:
                    for name, prior in grades.items():
                        prior.append({"batch": str(index), "type": "assessed", "payload": {
                            "domain": "simulation", "reviewer": name,
                            "finding": evaluation_finding(votes[name]["candidate"], reference,
                                                          noise_p, eval_rng),
                        }})
            for arm, counts in totals.items():
                data.append({"scenario": scenario, "seed": seed, "arm": arm, **counts})
    return data, decisions


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def pooled(rows):
    result = {}
    for row in rows:
        group = result.setdefault(row["scenario"], {}).setdefault(row["arm"], Counter())
        group.update({key: amount for key, amount in row.items() if key not in ("scenario", "seed", "arm")})
    for arms in result.values():
        for arm, counts in arms.items():
            finished = dict(counts)
            # TRS-003: decided-only accuracy and decided share (rates, not counts).
            finished["right_resolved"] = _rate(finished["right"], finished["resolved"])
            finished["resolved_rate"] = _rate(finished["resolved"], finished["cases"])
            arms[arm] = finished
    return result


def three_way_comparison(pooled_rows):
    """TRS-003: equal vs adaptive vs random_tie rate summary for new scenarios."""
    comparison = {}
    for scenario, arms in pooled_rows.items():
        if "random_tie" not in arms:
            continue

        def rates(arm):
            block = arms[arm]
            return {"right": _rate(block["right"], block["cases"]),
                    "right_resolved": block["right_resolved"],
                    "resolved_rate": block["resolved_rate"]}

        comparison[scenario] = {
            "equal": {**rates("fixed_review"), "arm": "fixed_review"},
            "adaptive": {**rates("adaptive_review"), "arm": "adaptive_review"},
            "random_tie": {**rates("random_tie"), "arm": "random_tie"},
        }
    return comparison


def paired_analysis(seed_rows, decisions):
    policies = ("fixed_review", "adaptive_review")
    by_seed = {(r["scenario"], r["seed"], r["arm"]): r for r in seed_rows}
    row_index = {(r["scenario"], r["seed"], r["index"], r["arm"]): r for r in decisions}
    result = {}
    for scenario in SCENARIOS:
        transitions = Counter()
        ranges = {}
        for metric in ("unresolved", "supported_exception_preserved", "supported_exception_missed",
                       "unsupported_priority"):
            changes = [by_seed[(scenario, seed, policies[1])][metric] -
                       by_seed[(scenario, seed, policies[0])][metric] for seed in range(PER_SEED)]
            ranges[metric] = {"min": min(changes), "max": max(changes), "by_seed": changes}
        # TRS-003: per-seed paired rate deltas (adaptive_review - fixed_review).
        rate_ranges = {}
        for metric in ("right_resolved", "resolved_rate"):
            changes = []
            for seed in range(PER_SEED):
                adaptive_row = by_seed[(scenario, seed, policies[1])]
                fixed_row = by_seed[(scenario, seed, policies[0])]
                if metric == "right_resolved":
                    left = _rate(adaptive_row["right"], adaptive_row["resolved"])
                    right = _rate(fixed_row["right"], fixed_row["resolved"])
                else:
                    left = _rate(adaptive_row["resolved"], adaptive_row["cases"])
                    right = _rate(fixed_row["resolved"], fixed_row["cases"])
                changes.append(left - right)
            rate_ranges[metric] = {"min": min(changes), "max": max(changes), "by_seed": changes}
        for (label, seed, index, arm), fixed in row_index.items():
            if label != scenario or arm != policies[0]:
                continue
            adaptive = row_index[(label, seed, index, policies[1])]
            if fixed["final"] != adaptive["final"]:
                transition = f"{fixed['reference']}:{fixed['final'] or 'unresolved'}->{adaptive['final'] or 'unresolved'}"
                transitions[transition] += 1
        result[scenario] = {"paired_transition_counts": dict(sorted(transitions.items())),
                            "per_seed_delta_ranges": ranges,
                            "per_seed_rate_delta_ranges": rate_ranges}
    return result


def run_experiments(directory):
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as scratch:
        store = Store(Path(scratch) / "historical.sqlite")
        configure(store, "temporary-replay-password-2026")
        historical = historical_run(store, directory)
    from .tie_study import TieStudy
    observer = TieStudy(TIE_BREAK_SEED_BASE)
    per_seed, per_decision = simulate(observer=observer)
    from .tie_study import SCENARIOS as TIE_SCENARIOS
    replica = TieStudy(TIE_BREAK_SEED_BASE)
    validation_seeds = range(PER_SEED, 2 * PER_SEED)
    simulate(observer=replica, scenarios={s: SCENARIOS[s] for s in TIE_SCENARIOS},
             seeds=validation_seeds)
    tie_summary, replication_summary = observer.export(directory, write_csv, replica)
    write_csv(directory / "simulation_by_seed.csv", per_seed)
    write_csv(directory / "simulation_decisions.csv", per_decision)
    paired = paired_analysis(per_seed, per_decision)
    save_json(directory / "paired_analysis.json", paired)
    pooled_rows = pooled(per_seed)
    summary = {"spec_version": __version__, "code_version": __version__,
               "seeds": {"historical": HISTORICAL_SEED, "ballot": BALLOT_SEED_BASE,
                         "review": REVIEW_SEED_BASE, "eval_noise": EVAL_NOISE_SEED_BASE,
                         "tie_break": TIE_BREAK_SEED_BASE, "per_seed": PER_SEED},
               "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "historical_execution": historical,
               "tie_study": tie_summary, "tie_replication": replication_summary,
               "replication_seeds": list(validation_seeds), "decision_schema": 2,
               "simulation": pooled_rows, "paired_analysis": paired,
               "three_way_comparison": three_way_comparison(pooled_rows),
               "environment": {"python": platform.python_version(), "sqlite": sqlite3.sqlite_version}}
    save_json(directory / "summary.json", summary)
    return summary

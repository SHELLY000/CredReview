# SPDX-License-Identifier: MIT
"""Paired, retrospective comparisons on a fixed set of unresolved decisions.

The observer receives pre-assessment snapshots only. It uses a private random
stream and cannot alter a live batch, the review decision or a member's grade.
"""
from collections import defaultdict
from decimal import Decimal, localcontext, ROUND_HALF_EVEN
from fractions import Fraction
from functools import lru_cache
import json
from pathlib import Path
import random

from .core import MERIT_POINTS, tally

SCENARIOS = ("stable_four", "sparse_four", "shift_four")
POLICIES = ("defer", "full", "last20", "last40", "last80", "decay40", "random")
SCALE = 10**6


@lru_cache(maxsize=1024)
def mass(age):
    """Millionths of an assessment. Round once before summing exact totals."""
    if age < 0:
        raise ValueError("Negative assessment age")
    with localcontext() as context:
        context.prec = 36
        context.rounding = ROUND_HALF_EVEN
        return int((SCALE * Decimal(2) ** (-Decimal(age) / 40)).to_integral_value())


def recency_weights(history):
    """Input consists of one scored observation per assessed synthetic round."""
    recent = [MERIT_POINTS[e["payload"]["finding"]] for e in reversed(history)]
    weights = {}
    for size in (20, 40, 80):
        scores = recent[:size]
        n = len(scores)
        weights[f"last{size}"] = 1 + Fraction(sum(scores) - 50 * n, 200 * (n + 8))
    weighted = total = 0
    for age, score in enumerate(recent):
        m = mass(age)
        total += m
        weighted += m * (score - 50)
    weights["decay40"] = 1 + Fraction(weighted, 200 * (total + 8 * SCALE))
    return weights


def summarize(records):
    """Report the common cohort and the original full-history subset separately."""
    groups = defaultdict(list)
    for row in records:
        if row["eligible"] != 1:
            continue
        for seed in ("all", row["seed"]):
            for phase in (["all"] if row["phase"] == "all" else ["all", row["phase"]]):
                groups[(row["scenario"], phase, seed, "equal_unresolved")].append(row)
                if row["full"]:
                    groups[(row["scenario"], phase, seed, "full_resolved")].append(row)
    result = []
    for (scenario, phase, seed, cohort), sample in groups.items():
        for policy in POLICIES:
            n = len(sample)
            correct = sum(r[policy] == r["reference"] for r in sample)
            resolved = sum(bool(r[policy]) for r in sample)
            result.append(dict(scenario=scenario, phase=phase, seed=seed, cohort=cohort,
                               policy=policy, n=n, correct=correct, wrong=resolved-correct,
                               unresolved=n-resolved, resolved=resolved,
                               accuracy_resolved=correct/resolved if resolved else None,
                               coverage=resolved/n))
    return result


class TieStudy:
    """Observe simulated rounds in order. Use all 40 warm-up rounds for history."""
    def __init__(self, tie_base):
        self.tie_base = tie_base
        self.rows = []
        self.streams = {}

    def observe(self, scenario, seed, index, reference, votes, grades, snapshot,
                equal, adaptive, evidence, equal_final, full_final):
        if scenario not in SCENARIOS:
            return
        key = (scenario, seed)
        if key not in self.streams:
            self.streams[key] = random.Random(self.tie_base + seed)
        leader = equal["candidate"]
        random_pick = leader if leader else self.streams[key].choice(equal["leaders"])
        if index < 40:
            return
        panel = tuple(votes)
        if len(panel) != 4 or any(votes[m]["candidate"] not in ("A", "B") for m in panel):
            raise ValueError("Sensitivity design requires four binary ballots")
        if (equal_final is None) != (leader is None and not evidence):
            raise ValueError("Unresolved status disagrees with the review protocol")
        if equal_final and equal_final != full_final:
            raise ValueError("Unexpected difference outside a tie")
        phase = ("pre" if index < 180 else "post") if scenario == "shift_four" else "all"
        row = dict(scenario=scenario, seed=seed, index=index, phase=phase, reference=reference,
                   ballots="".join(votes[m]["candidate"] for m in panel),
                   **{f"w{i}": snapshot[m]["effective"] for i, m in enumerate(panel, 1)},
                   evidence=int(evidence), equal_proposal=leader, full_proposal=adaptive,
                   eligible=int(equal_final is None), defer=equal_final, full=full_final,
                   random=reference if evidence else random_pick)
        # A strict 3:1 or 4:0 majority cannot flip. With evidence, all arms in
        # these three settings take the independent decision. Only open ties
        # need the counterfactual calculation.
        if equal_final is None:
            weights = {m: recency_weights(grades[m]) for m in panel}
            for policy in ("last20", "last40", "last80", "decay40"):
                row[policy] = tally(votes, {m: {"effective": weights[m][policy]}
                                             for m in panel})["candidate"]
        else:
            for policy in ("last20", "last40", "last80", "decay40"):
                row[policy] = equal_final
        self.rows.append(row)

    def export(self, directory, write_csv, replica):
        if not self.rows or not replica.rows:
            raise ValueError("Incomplete tie study")
        results = {}
        for label, obj, target in (("original", self, directory),
                                   ("replication", replica, directory / "replication")):
            target.mkdir(parents=True, exist_ok=True)
            cells = summarize(obj.rows)
            write_csv(target / "tie_cases.csv", obj.rows)
            write_csv(target / "tie_summary.csv", cells)
            results[label] = cells
        template = (Path(__file__).parent / "static" / "tie_study.html").read_text(encoding="utf8")
        payload = json.dumps(results, separators=(",", ":"), allow_nan=False).replace("<",r"\u003c")
        (directory / "tie_study.html").write_text(
            template.replace("/*TIE_RESULTS*/[]", payload), encoding="utf-8", newline="\n")
        return tuple([r for r in cells if r["seed"] == "all"] for cells in results.values())

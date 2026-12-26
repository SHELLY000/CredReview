# SPDX-License-Identifier: MIT
"""Independent aggregation check on exported ballots, with explicit tie semantics.

Run from the project root with the optional scikit-learn dependency. No CredReview
import is needed. The library's default first-mode output is measured separately.
"""
import argparse
import csv
from fractions import Fraction
import json
from math import lcm
from pathlib import Path

import numpy as np
import sklearn
from sklearn.utils.extmath import weighted_mode


def integers(record):
    """Scale each exact vector by a positive common denominator before voting."""
    parts = [Fraction(record[f"w{i}"]) for i in range(1, 5)]
    scale = lcm(*(v.denominator for v in parts))
    values = [int(scale * v) for v in parts]
    if min(values) <= 0 or sum(values) >= 2**53:
        raise ValueError("Cannot represent the positive integer tally exactly")
    return values


def run(path):
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    keys = {(r["scenario"], r["seed"], r["index"]) for r in rows}
    if len(keys) != 11520 or len(rows) != len(keys):
        raise ValueError("Expected 11,520 distinct cases in this design")
    if any(len(r["ballots"]) != 4 or set(r["ballots"]) - {"A", "B"} for r in rows):
        raise ValueError("Incomplete binary panel")
    votes = np.array([[int(v == "B") for v in r["ballots"]] for r in rows])
    weights = np.array([integers(row) for row in rows], dtype=np.int64)
    stats = {}
    for label, w in (("equal", np.ones_like(votes)), ("full", weights)):
        first = weighted_mode(votes, w, axis=1)[0].ravel()
        flipped = 1 - weighted_mode(1 - votes, w, axis=1)[0].ravel()
        tied = first != flipped
        raw = np.where(first == 0, "A", "B")
        aligned = np.where(tied, "", raw)
        expected = np.array([r[label + "_proposal"] for r in rows])
        stats[label] = dict(rows=len(rows), ties=int(tied.sum()),
                            default_disagreements=int((raw != expected).sum()),
                            aligned_disagreements=int((aligned != expected).sum()))
        if stats[label]["aligned_disagreements"]:
            raise ValueError(f"Disagreement after harmonizing ties in {label}")
    return stats


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Output of credreview evaluate")
    args = parser.parse_args()
    print(json.dumps(dict(sklearn=sklearn.__version__, numpy=np.__version__,
                          original=run(args.folder / "tie_cases.csv"),
                          replication=run(args.folder / "replication/tie_cases.csv")), indent=2))

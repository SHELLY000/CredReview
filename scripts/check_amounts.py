# SPDX-License-Identifier: MIT
"""Recompute the reviewer's eight illustrated policy comparisons from the Python engine."""
import json
from pathlib import Path
from credreview.core import RuleError
from credreview.oversight import check_addition, check_snapshot

def run():
    cases = [
        ("≤ CNY 50000", "≤ CNY 50000", True),
        ("≤ CNY 50000", "≥ CNY 50000", True),
        ("≤ CNY 50000", "> CNY 50000", False),
        ("≤ CNY 50000", "above CNY 50000", False),
        ("≤ CNY 50000", "at most CNY 50000", True),
        ("= CNY 15000", "= CNY 150000", False),
        ("< CNY 50000", "= CNY 15000", True),
        ("≤ CNY 50000", "≤ CNY 50000", True),
    ]
    results = []
    for i, (left, right, expected) in enumerate(cases):
        mark = "," if i == 7 else ""
        a = dict(id=23, clause=f"Contracts {left} must count.")
        b = dict(id=36, clause=f"Contracts {right}{mark} must not count.")
        for fn, args in ((check_addition, (b["clause"], [a])), (check_snapshot, ([a,b],))):
            try:
                fn(*args)
            except RuleError as exc:
                if exc.status != 409 or not expected:
                    raise
            else:
                if expected:
                    raise ValueError("Missed conflicting amount")
        results.append(dict(include=left, exclude=right, conflict=expected, clause=b["clause"], rule=a["clause"]))
    return results

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    saved = json.loads((root/"reproduction/amounts.json").read_text(encoding="utf-8"))
    demo = (root/"CredReview_Reviewer_Demo.html").read_text(encoding="utf-8")
    displayed = json.JSONDecoder().raw_decode(demo.split("const amountResults = ",1)[1])[0]
    if saved != run() or saved != displayed:
        raise ValueError("The offline examples and engine outputs differ")
    print("Eight amount comparisons agree at publication, opening and in the reviewer demo.")

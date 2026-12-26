# SPDX-License-Identifier: MIT
"""Independent integer implementation for the 24 synchronous synthetic panels.

No CredReview imports. Under common availability the weight denominators match.
Check each final choice, the one-round bridge to evaluate, and every aggregate.
"""
import csv
from collections import Counter, defaultdict
from pathlib import Path
import json
import sys

SETTINGS = ("stable_four", "shift_four")
LAGS = (1, 10, 40, 80, 120, 180)


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        yield from csv.DictReader(handle)


def majority(votes, weights):
    delta = sum(w if vote == "A" else -w for vote, w in zip(votes, weights, strict=True))
    return "A" if delta > 0 else "B" if delta < 0 else ""


def prefix_sums(rows):
    sums = [[0]*4]
    known = [0]
    for i, row in enumerate(rows):
        assert int(row["round"]) == i and row["case_id"] == f"C{i:03d}"
        assert row["reference"] in ("A","B") and row["independent_choice"] in ("", row["reference"])
        grades = []
        for j in range(1,5):
            vote, grade = row[f"vote_{j}"], row[f"finding_{j}"]
            assert vote in ("A","B")
            assert grade in ("", "supported" if vote == row["reference"] else "material_error")
            assert row[f"available_{j}"] == (str(i+1) if grade else "")
            if grade:
                grades.append(100 if grade == "supported" else 0)
        assert len(grades) in (0,4)
        if grades:
            sums.append([v+g for v,g in zip(sums[-1],grades,strict=True)])
        known.append(len(sums)-1)
    return sums, known


def check(root, evaluation):
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    design = json.loads((root/"design.json").read_text(encoding="utf8"))
    assert design["seeds"] == list(range(12,24)) and design["delays"] == list(LAGS)
    assert (design["input_rows"],design["case_lag_rows"],design["summary_rows"]) == (8640,46080,312)
    bridge = {(r["scenario"],int(r["seed"]),int(r["index"])):r
              for r in read(evaluation/"replication/tie_cases.csv") if r["scenario"] in SETTINGS}
    assert len(bridge) == 7680
    panels = {}
    for s in SETTINGS:
        for seed in range(12,24):
            rows = list(read(root/"panels"/f"{s}_{seed}.csv"))
            assert len(rows) == 360
            panels[s,seed] = (rows, *prefix_sums(rows))
    seen = set()
    totals = defaultdict(Counter)
    for line in read(root/"delay_cases.csv"):
        s, seed = line["scenario"], int(line["seed"])
        t, d = int(line["index"]), int(line["lag"])
        key = s,seed,t,d
        assert key not in seen and d in LAGS and 40<=t<360, key
        seen.add(key)
        rows, sums, known = panels[s,seed]
        row = rows[t]
        votes = "".join(row[f"vote_{i}"] for i in range(1,5))
        ref, review = row["reference"], row["independent_choice"]
        base = review or majority(votes,[1]*4)
        chosen = not base and (s=="stable_four" or t>=180)
        assert (line["reference"],line["defer"],line["selected"]) == (ref,base,str(int(chosen))),key
        if d==1:
            prev = bridge.pop((s,seed,t))
            assert votes == prev["ballots"] and prev["evidence"] == str(int(bool(review)))
            assert all(line[k]==prev[k] for k in ("reference","defer","full","last20")), key
        # Last accessible source index is t-d, including its grade if observed.
        n = known[max(0, t-d+1)]
        for policy, start in (("full",0),("last20",max(0,n-20))):
            weight_numerators = [200*(n-start+8) + b-a-50*(n-start)
                                 for b,a in zip(sums[n],sums[start], strict=True)]
            result = review or majority(votes,weight_numerators)
            assert line[policy] == result, (key, policy, result)
            if chosen:
                field = "correct" if result==ref else "wrong" if result else "unresolved"
                for group in (str(seed),"all"):
                    totals[s,d,group,policy][field]+=1
    assert len(seen)==46080 and not bridge
    assert len(totals)==312
    for row in read(root/"delay_summary.csv"):
        key = row["scenario"],int(row["lag"]),row["seed"],row["policy"]
        counts = totals.pop(key)
        for name in ("correct","wrong","unresolved"):
            assert int(row[name]) == counts[name], (key,name)
        n = counts.total()
        resolved = n-counts["unresolved"]
        assert int(row["n"]) == int(row["total"]) == n and row["unlabelled"]=="0"
        assert float(row["coverage"]) == resolved/n
        assert row["accuracy_resolved"] == (str(counts["correct"]/resolved) if resolved else "")
    assert not totals
    print("Verified 8640 input rounds, 46080 case-lag rows, 92160 policy choices, "
          "7680 one-round matches and 312 summary cells.")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python tests/check_delay.py DELAY_FOLDER EVALUATE_FOLDER")
    check(Path(sys.argv[1]), Path(sys.argv[2]))

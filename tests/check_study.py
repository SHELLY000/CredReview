# SPDX-License-Identifier: MIT
"""Recount the sensitivity summaries from the exported cases, without the engine."""
import csv
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys


def read(p):
    with p.open(encoding="utf-8-sig",newline="") as f:
        yield from csv.DictReader(f)


def check_ties(folder, seeds):
    rows = list(read(folder/"tie_cases.csv"))
    keys = {(r["scenario"], int(r["seed"]), int(r["index"])) for r in rows}
    assert len(keys)==len(rows)==11520
    assert keys=={(s,i,j) for s in ("stable_four","shift_four","sparse_four")
                  for i in seeds for j in range(40,360)}
    policies = ("defer","full","last20","last40","last80","decay40","random")
    expected = defaultdict(Counter)
    for row in rows:
        assert len(row["ballots"])==4 and set(row["ballots"]) <= {"A","B"}
        assert row["evidence"] in ("0","1") and row["reference"] in ("A","B")
        assert row["eligible"] in ("0","1")
        a = row["ballots"].count("A")
        assert row["equal_proposal"] == ("A" if a>2 else "B" if a<2 else "")
        assert row["defer"] == (row["reference"] if row["evidence"]=="1" else row["equal_proposal"])
        assert row["full"] == (row["reference"] if row["evidence"]=="1" else row["full_proposal"])
        is_tie = a==2
        eligible = is_tie and row["evidence"]=="0"
        assert eligible == (row["eligible"]=="1") == (row["defer"]=="")
        phase = ("pre" if int(row["index"]) < 180 else "post") if row["scenario"]=="shift_four" else "all"
        assert row["phase"]==phase
        if not eligible:
            assert len({row[k] for k in policies})==1
            continue
        assert row["random"] in ("A","B")
        for name in policies:
            verdict = row[name]
            assert verdict in ("A","B","")
            kind = "correct" if verdict==row["reference"] else "wrong" if verdict else "unresolved"
            for label in (["equal_unresolved","full_resolved"] if row["full"] else ["equal_unresolved"]):
                for period in {"all",phase}:
                    for seed in ("all",row["seed"]):
                        expected[row["scenario"],period,seed,label,name][kind]+=1

    results=list(read(folder/"tie_summary.csv"))
    for r in results:
        key=tuple(r[k] for k in ("scenario","phase","seed","cohort","policy"))
        counts=expected.pop(key)
        for field in ("correct","wrong","unresolved"):
            assert int(r[field])==counts[field],(key,field)
        n=counts.total()
        resolved=n-counts["unresolved"]
        assert int(r["n"])==n and int(r["resolved"])==resolved
        assert float(r["coverage"])==resolved/n
        assert r["accuracy_resolved"]==(str(counts["correct"]/resolved) if resolved else "")
    assert not expected
    print("Checked",len(rows),"matched cases and",len(results),"summary rows for seeds",seeds)
    return rows


def verify_decisions(records, groups, summary, lookup):
    """Reconstruct every count from case rows, with one row per design cell."""
    arms = ("fixed", "fixed_review", "adaptive_review")
    extended = {"noisy_eval_p10", "noisy_eval_p20", "independent_review_error"}
    scenarios = {"stable_five", "stable_four", "shift_four", "sparse_four", "imperfect_four"} | extended
    design = {(s, str(i), a) for s in scenarios for i in range(12)
              for a in (arms + ("random_tie",) if s in extended else arms)}
    counts = defaultdict(Counter)
    positions = defaultdict(set)
    common = {}
    latent = 0
    for r in records:
        s, seed, arm = group = r["scenario"], r["seed"], r["arm"]
        i = int(r["index"])
        assert group in design and 40 <= i < 360, ("out of design", group, i)
        assert i not in positions[group], ("duplicate observation", group, i)
        positions[group].add(i)
        ref, p, f = r["reference"], r["proposed"], r["final"]
        assert ref in ("A","B") and p in ("A","B","") and f in ("A","B","")
        signal, assessment = r["independent_case_evidence"], r["later_assessment_available"]
        assert signal in ("0","1") and assessment in ("0","1")
        performed = arm != "fixed" and signal == "1"
        assert r["review_performed"] == str(int(performed))
        assert r["independent_review_wrong"] == (str(int(f != ref)) if performed else "")
        assert f in ("A","B") if performed else f == p
        shared = r["shared_signal_wrong"]
        if signal == "1" and s != "independent_review_error":
            assert shared in ("0","1")
            assert s == "imperfect_four" or shared == "0"
            if performed:
                assert shared == r["independent_review_wrong"]
        else:
            assert shared == ""
        if s == "imperfect_four" and arm == "fixed" and shared == "1":
            latent += 1
        key = (s, seed, str(i))
        metadata = (ref, signal, assessment, shared)
        assert metadata == common.setdefault(key, metadata), key
        if arm in ("fixed","fixed_review"):
            assert p == common.setdefault((*key,"proposal"), p)
        if key in lookup:
            row = lookup[key]
            assert row["reference"] == ref and row["evidence"] == signal
            assert row["full_proposal" if arm == "adaptive_review" else "equal_proposal"] == p
            assert row[dict(fixed="equal_proposal", fixed_review="defer", adaptive_review="full")[arm]] == f
        counts[group].update(dict(cases=1, right=int(f==ref), resolved=int(bool(f)),
            unresolved=int(not f), ties_in_proposal=int(not p),
            supported_exception_missed=int((ref,f)==("B","A")),
            supported_exception_cases=int(ref=="B"),
            supported_exception_preserved=int((ref,f)==("B","B")),
            unsupported_priority=int((ref,f)==("A","B")),
            incorrect_priority_proposed=int((ref,p)==("A","B")),
            incorrect_priority_corrected=int((ref,p,f)==("A","B","A")),
            changed_by_review=int(p!=f), verified_cases=int(assessment)))
    assert set(counts)==design and all(len(x)==320 for x in positions.values())
    assert latent==349
    totals = defaultdict(Counter)
    for row in groups:
        key = row["scenario"], row["seed"], row["arm"]
        expected = counts.pop(key)
        assert set(row) == set(expected) | {"scenario","seed","arm"}
        assert all(int(row[k]) == n for k,n in expected.items()), key
        totals[key[0],key[2]].update(expected)
    assert not counts
    assert set(summary["simulation"])==scenarios
    for scenario, block in summary["simulation"].items():
        for arm, saved in block.items():
            expected = totals.pop((scenario,arm))
            expected["right_resolved"] = expected["right"]/expected["resolved"]
            expected["resolved_rate"] = expected["resolved"]/expected["cases"]
            assert dict(expected)==saved,(scenario,arm)
    assert not totals
    print("Checked 103680 unique strategy rows, 324 seed-arm groups, 27 pooled groups and",latent,"latent errors.")


def main(root):
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    original=check_ties(root, range(12))
    check_ties(root/"replication",range(12,24))
    lookup={(r["scenario"],r["seed"],r["index"]):r for r in original}
    summary=json.loads((root/"summary.json").read_text(encoding="utf8"))
    assert summary["decision_schema"]==2 and summary["replication_seeds"]==list(range(12,24))
    verify_decisions(read(root/"simulation_decisions.csv"),read(root/"simulation_by_seed.csv"),summary,lookup)
    print("Export schema and seed partition verified.")


if __name__=="__main__":
    main(Path(sys.argv[1]) if len(sys.argv)>1 else Path("reproduction"))

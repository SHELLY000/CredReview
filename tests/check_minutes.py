"""Check the bundled public audit using the standard library, without package imports."""
import csv
import json
import hashlib
from collections import Counter, defaultdict
from pathlib import Path
import sys


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def keyed(path):
    whole = read(path)
    obj = {r["motion_id"]: r for r in whole}
    assert len(obj) == len(whole), "duplicate motion"
    return obj


def check(audit, probes=None):
    tests = Path(__file__).resolve().parent
    src = tests.parent / "src" / "credreview" / "examples"
    fixed = keyed(tests/"fixtures"/"recorded_votes.csv")
    inputs = keyed(src/"motions.csv")
    decisions = keyed(audit/"decisions.csv")
    totals = json.loads((audit/"summary.json").read_text(encoding="utf-8"))
    assert totals["bundled"] and totals["schema"] == "motion-v1"
    for f in ("motions.csv", "ballots.csv"):
        assert totals["sha256"][f] == hashlib.sha256((src/f).read_bytes()).hexdigest()
    assert len(fixed) == 56 and fixed.keys() == inputs.keys() == decisions.keys()
    assert len({r["source_url"].split("#")[0] for r in inputs.values()}) == 27
    responses = defaultdict(dict)
    for r in read(src/"ballots.csv"):
        i, m = r["motion_id"], r["member"]
        assert i in inputs and m not in responses[i]
        responses[i][m] = r["state"]
    assert Counter(s for row in responses.values() for s in row.values()) == dict(Y=179,N=5,A=1,U=1)
    classified = Counter()
    checks = {}
    for i, r in inputs.items():
        ref, out = fixed[i], decisions[i]
        assert all(out[k] == v for k,v in r.items() if k not in ("yes", "no"))
        assert ref["outcome"] == r["reported"]
        pattern = ref["named_pattern"]
        assert responses[i] == {f"R{j}": s for j,s in enumerate(pattern, 1) if s != "-"}, i
        assert len(responses[i]) == int(r["listed"] or 0)
        assert all(out[k] == ref[k] for k in ("yes","no","abstain","unable")), i
        if r["basis"] == "named":
            assert [int(out[k]) for k in ("yes","no","abstain","unable")] == [pattern.count(k) for k in "YNAU"]
        if r["basis"] == "counts":
            assert not responses[i] and all(r[k] == ref[k] for k in ("yes","no"))
        if out["yes"] != "":
            y, n = int(ref["yes"]), int(ref["no"])
            assert y != n
            expected = "carried" if y > n else "failed"
            assert expected == out["reconstructed"] == ref["outcome"]
            assert out["split"] == str(int(min(y,n)>0))
            status = "match"
        else:
            assert out["reconstructed"] == out["split"] == ""
            status = "no_vote" if ref["outcome"] in ("withdrawn","no_second") else "no_counts"
        assert out["check"] == status
        classified[status] += 1
        checks[i] = status
    assert classified == dict(match=50, no_vote=2, no_counts=4)
    assert totals["counts"] == {k:classified[k] for k in ("match","mismatch","tie","no_valid_votes","no_counts","no_vote","missing_result")}
    assert totals["coverage"] == 50/56 and totals["agreement"] == 1
    assert totals["reported_carried"] == 53 and totals["constant_carried_matches"] == 49
    assert totals["votes"] == dict(yes=184,no=10,abstain=1,unable=1)
    assert totals["split"] == 5 and totals["repeated_keys"] == 5 and totals["flagged_keys"] == 2
    assert {i for i,r in decisions.items() if r["review"]} == {"X03-1","X05-4","X11-1","X13-1"}
    assert decisions["X03-1"]["review"] == "area_differs" and decisions["X11-1"]["review"] == "repeated_kind"
    assert {i for i,r in decisions.items() if r["reported_effect"] == "denial"} == {"UT03","SD01"}
    assert decisions["WI03"]["reconstructed"] == "failed"
    assert totals["by_body"]["UT"]["agreement"] is None
    page = (audit/"minutes.html").read_text(encoding="utf-8")
    payload = json.JSONDecoder().raw_decode(page.split("const dataset=",1)[1])[0]
    assert payload["summary"] == totals and len(payload["rows"]) == 56
    clean = lambda d: {k: "" if v is None else str(v) for k,v in d.items()}
    assert [clean(r) for r in payload["rows"]] == read(audit/"decisions.csv")
    print("56 motions, 27 documents, 186 individual responses. Matched 50, constant 49, uncounted 4, no vote 2.")
    if probes is not None:
        expected = {}
        for i, ref in fixed.items():
            if checks[i] == "match":
                expected["change_report", i, ""] = ("mismatch","reported","different")
            for m, state in responses[i].items():
                expected["drop_response",i,m] = ("rejected","","not_run")
                if state in "YN":
                    delta = int(ref["yes"]) - int(ref["no"]) + (2 if state=="N" else -2)
                    status = "match" if delta > 0 else "tie" if delta == 0 else "mismatch"
                    expected["reverse_vote",i,m] = (status, "state", "different")
        edits = read(probes/"mutations.csv")
        got = {(r["probe"],r["motion_id"],r["member"]):(r["result"],r["field"],r["comparison"]) for r in edits}
        summary = json.loads((probes/"probes.json").read_text(encoding="utf-8"))
        assert len(edits) == summary["runs"] == len(got) == 420
        assert got == expected
        for k in ("change_report", "drop_response", "reverse_vote"):
            items = [v for key,v in expected.items() if key[0]==k]
            assert summary[k] == {"n":len(items), "result":Counter(x[0] for x in items),
                                  "comparison":Counter(x[2] for x in items)}
        print("420 artificial edits checked. Reversed vote: 169 agreements, 15 ties, 184 coding differences.")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (2,3):
        sys.exit("Run without -O: python tests/check_minutes.py AUDIT_DIR [PROBE_DIR]")
    check(*map(Path, sys.argv[1:]))

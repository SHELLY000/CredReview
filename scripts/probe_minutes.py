"""Run one artificial change at a time on copies of the bundled public coding."""
import argparse
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from credreview.minutes import BUNDLED, compare_codings, parse, reconcile
from credreview.research import write_csv


def experiments():
    motions = (BUNDLED / "motions.csv").read_bytes()
    votes = (BUNDLED / "ballots.csv").read_bytes()
    clean = parse(motions, votes)
    baseline = reconcile(*clean)
    events = []

    def probe(kind, key, member, changed):
        row = next(r for r in reconcile(*changed) if r["motion_id"] == key)
        differences = compare_codings(changed, clean)
        if len(differences) != 1 or differences[0]["motion_id"] != key or differences[0]["member"] != member:
            raise RuntimeError((kind, key, member, differences))
        events.append(dict(probe=kind, motion_id=key, member=member, result=row["check"],
                           field=differences[0]["field"], comparison="different"))

    for row in baseline:
        if row["check"] == "match":
            key = row["motion_id"]
            records = clean[0].copy()
            new = "failed" if row["reported"] == "carried" else "carried"
            records[key] = dict(records[key], reported=new)
            probe("change_report", key, "", (records, clean[1]))

    lines = votes.splitlines(keepends=True)
    for i, line in enumerate(lines[1:], 1):
        key, member, state = line.decode("utf-8").strip().split(",")
        try:
            parse(motions, b"".join(lines[:i] + lines[i+1:]))
        except ValueError as err:
            if "individual row count differs" not in str(err):
                raise
            events.append(dict(probe="drop_response", motion_id=key, member=member, result="rejected",
                               field="", comparison="not_run"))
        else:
            raise RuntimeError("Lost a response without detecting it")
        if state in ("Y", "N"):
            alt = "Y" if state == "N" else "N"
            new_line = f"{key},{member},{alt}\n".encode()
            changed = parse(motions, b"".join(lines[:i] + [new_line] + lines[i+1:]))
            probe("reverse_vote", key, member, changed)
    return events


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="a new directory")
    output = parser.parse_args().out
    if output.exists():
        parser.error("choose a new directory")
    events = experiments()
    result = {"basis": "single artificial edits relative to the unchanged bundled coding",
              "runs": len(events)}
    for kind in ("change_report", "drop_response", "reverse_vote"):
        rows = [r for r in events if r["probe"] == kind]
        result[kind] = {"n": len(rows), "result": dict(Counter(r["result"] for r in rows)),
                        "comparison": dict(Counter(r["comparison"] for r in rows))}
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        p = Path(tmp) / "edits"
        p.mkdir()
        write_csv(p / "mutations.csv", events)
        (p / "probes.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8", newline="\n")
        p.rename(output)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

# SPDX-License-Identifier: MIT
"""Check the wheel and the packaged results, from the project root."""
from collections import Counter
import csv
import json
from pathlib import Path
import platform
from zipfile import ZipFile

from credreview import __version__
from credreview.core import verify_bundle
from credreview.oversight import preflight
from credreview.rules_en import VERBS


def main():
    if not __debug__:
        raise RuntimeError("Run without Python optimisation")
    print(platform.system(), platform.machine(), platform.python_version(), __version__)
    wheel = Path("dist") / f"credreview_workbench-{__version__}-py3-none-any.whl"
    assert wheel.is_file(), f"Missing versioned wheel: {wheel}"
    with ZipFile(wheel) as archive:
        names = {n for n in archive.namelist() if n.startswith("credreview/") and not n.endswith("/")}
        assert names and all(archive.read(n) == (Path("src") / n).read_bytes() for n in names)
        for path in Path("src/credreview").rglob("*.py"):
            assert path.relative_to("src").as_posix() in names
        print(len(names), "wheel files match source.")
    root = Path("reproduction")
    for name, field, yes, total in (("extra", "Match", "True", 74),
                                    ("amount_matrix", "Result", "pass", 625),
                                    ("english_controls", "Matches", "True", 26)):
        with (root / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        assert len(rows) == total and all(r[field] == yes for r in rows)
        print(name, total, Counter(r.get("Outcome", r["Expected"]) for r in rows))
        if name == "extra":
            assert len(set((r["Active"], r["Proposal"]) for r in rows)) == 72
            assert Counter(r["Outcome"] for r in rows) == {"stopped": 45, "registered": 29}
            new = Counter(r["Outcome"] for r in rows if r["ID"].startswith("U"))
            assert new == {"stopped": 10, "registered": 6}
            print("72 distinct pairs. New trials:", new)
    print("Controlled verbs:", len(VERBS.split("|")))
    for protocol, expected in ((10, (30, 11, 3)), (12, (3, 3, 3)), (13, (4, 4, 4))):
        counts = [0, 0, 0]
        for path in sorted((root / f"protocol{protocol}").glob("*.json")):
            bundle = json.loads(path.read_bytes())
            seq = verify_bundle(bundle)["seq"]
            scopes = preflight(bundle)["scopes"]
            if path.name == "repaired.json":
                assert seq == 52 and all(not s["revision_required"] for s in scopes)
                continue
            if protocol >= 12:
                assert seq == 46 and scopes[0]["split_required"] == [36]
            counts[0] += 1
            counts[1] += any(s["unresolved"] for s in scopes)
            counts[2] += any(s["split_required"] for s in scopes)
        assert tuple(counts) == expected
        print("Protocol", protocol, "exports, unresolved, split:", counts)
    ledger = json.loads((root / "gate/gate-ledger.json").read_bytes())
    checkpoint = json.loads((root / "gate/gate-run.json").read_bytes())["checkpoint"]
    assert verify_bundle(ledger, checkpoint)["seq"] == 34
    witnesses = [e["seq"] for e in ledger["events"] if "witness" in e["payload"]]
    assert witnesses == [21, 27, 34]
    print("Offline gate replay: 34 events. Witnesses:", witnesses)


if __name__ == "__main__":
    main()

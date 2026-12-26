# SPDX-License-Identifier: MIT
"""Create an offline, bilingual explorer for the six-lag synthetic design."""
import csv
import json
from pathlib import Path
import sys


def render(folder):
    design = json.loads((folder/"design.json").read_text(encoding="utf8"))
    with (folder/"delay_summary.csv").open(encoding="utf-8-sig",newline="") as f:
        rows = list(csv.DictReader(f))
    expected = {(s,str(d),str(seed),p) for s in ("stable_four","shift_four")
                for d in (1,10,40,80,120,180) for seed in ["all",*range(12,24)]
                for p in ("full","last20")}
    for r in rows:
        expected.remove(tuple(r[k] for k in ("scenario","lag","seed","policy")))
        for field in ("n","correct","wrong","unresolved"):
            r[field] = int(r[field])
        if min(r[k] for k in ("correct","wrong","unresolved")) < 0 or r["n"] != sum(
                r[k] for k in ("correct","wrong","unresolved")):
            raise ValueError("inconsistent summary")
    if expected or design["code_version"] != "0.6.2":
        raise ValueError("wrong release or incomplete analysis")
    template = Path(__file__).with_name("delay_template.html").read_text(encoding="utf8")
    payload = json.dumps(rows, separators=(",",":"), allow_nan=False).replace("<",r"\u003c")
    (folder/"delay.html").write_text(template.replace("/*RECORDS*/[]",payload),
                                      encoding="utf8",newline="\n")


if __name__=="__main__":
    if len(sys.argv)!=2:
        raise SystemExit("Usage: python scripts/render_delay.py DELAY_FOLDER")
    render(Path(sys.argv[1]))

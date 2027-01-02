"""Run CredReview 0.6.2 or 0.7.0 on frozen public transcriptions in a new directory."""
from pathlib import Path
from collections import Counter, defaultdict
import csv, sys, subprocess, tempfile
from importlib.metadata import version

here = Path(__file__).resolve().parent

def read(file):
    with file.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def check(ok, text):
    if not ok:
        raise ValueError(text)

def run(src, dest):
    subprocess.run([sys.executable, "-m", "credreview", "audit-minutes",
                    "--input", str(src), "--out", str(dest), "--fail-on-mismatch"],
                   check=True, stdout=subprocess.DEVNULL)
    return {r["motion_id"]:r for r in read(dest / "decisions.csv")}

def main(out):
    check(version("credreview-workbench") in {"0.6.2","0.7.0"}, "Install v0.6.2 or v0.7.0 first.")
    out.mkdir(parents=True, exist_ok=False)
    summary = []
    registry = read(here / "source_register.csv")
    original = {}
    for name, expected in (("ibank_minutes",(3,0,0,0)), ("ibank_resolutions",(3,3,3,3)),
                           ("boj",(21,21,21,16))):
        src = here / "inputs" / name
        motions = read(src / "motions.csv")
        votes = defaultdict(Counter)
        for b in read(src / "ballots.csv"):
            votes[b["motion_id"]][b["state"]] += 1
        ref = {(r["motion_id"],r["source_url"]):r for r in registry}
        # Withhold labels from the software, then open its outputs before scoring.
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            with (tmp / "motions.csv").open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(motions[0]))
                w.writeheader()
                w.writerows(dict(r,reported="") for r in motions)
            (tmp / "ballots.csv").write_bytes((src / "ballots.csv").read_bytes())
            masked = run(tmp, out / (name + "_masked"))
        full = run(src, out / name)
        original[name] = full
        check(set(masked) == set(full) == {r["motion_id"] for r in motions}, name)
        countable = matches = constant = 0
        for r in motions:
            k = r["motion_id"]
            reg = ref[k,r["source_url"]]
            y, n = votes[k]["Y"], votes[k]["N"]
            check(reg["disposition"] == r["reported"] and reg["locator"] == r["locator"], k)
            check(masked[k]["reported"] == "", "Unmasked label " + k)
            check(masked[k]["reconstructed"] == full[k]["reconstructed"], k)
            if r["basis"] == "unquantified":
                check(not votes[k] and not full[k]["reconstructed"] and
                      full[k]["check"] == masked[k]["check"] == "no_counts", k)
                continue
            check((y,n)==(int(reg["explicit_Y"]),int(reg["explicit_N"])) and y != n, k)
            check((y,n)==(int(full[k]["yes"]),int(full[k]["no"])), k)
            answer = "carried" if y > n else "failed"
            check(masked[k]["reconstructed"] == answer and masked[k]["check"] == "missing_result", k)
            countable += 1
            matches += answer == r["reported"]
            constant += r["reported"] == "carried"
        observed = (len(full), countable, matches, constant)
        check(observed == expected, name + str(observed))
        summary.append((name,*observed))
        print(name, observed)
    minutes, signed = original["ibank_minutes"], original["ibank_resolutions"]
    check(minutes.keys() == signed.keys(), "Paired IDs")
    for k,m in minutes.items():
        check(m["date"] == signed[k]["date"] and m["reported"] == signed[k]["reconstructed"], k)
    with (out / "results.csv").open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["input","blocks","countable","masked_recounts_matching_disposition","always_carried_matches_on_countable"])
        w.writerows(summary)

if __name__ == "__main__":
    if len(sys.argv)!=2:
        sys.exit("Usage: python reproduce.py NEW_OUTPUT_DIRECTORY")
    main(Path(sys.argv[1]).resolve())

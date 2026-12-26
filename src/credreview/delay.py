# SPDX-License-Identifier: MIT
"""Paired sensitivity experiment with deferred release of individual findings."""
from collections import defaultdict
import csv
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from . import __version__
from .panel import FIELDS, metrics, parse_csv, replay
from .research import SCENARIOS, simulate, write_csv

SETTINGS = ("stable_four", "shift_four")
DELAYS = (1, 10, 40, 80, 120, 180)
SEEDS = range(12, 24)


class Capture:
    """Take ballots before grading, then read the actual completed grade ledger."""
    def __init__(self):
        self.sessions = defaultdict(list)
        self.ledgers = {}

    def observe(self, scenario, seed, index, reference, votes, grades, snapshot,
                equal, adaptive, evidence, equal_final, full_final):
        key = (scenario, seed)
        self.sessions[key].append((f"C{index:03d}", index, reference,
                                   equal_final if evidence else "",
                                   *(vote["candidate"] for vote in votes.values())))
        self.ledgers[key] = grades

    def write(self, key, path):
        findings = [{int(e["batch"]): e["payload"]["finding"] for e in history}
                    for history in self.ledgers[key].values()]
        with path.open("w", encoding="utf8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(FIELDS)
            for row in self.sessions[key]:
                index = row[1]
                grades = [d.get(index, "") for d in findings]
                writer.writerow([*row, *grades, *(index+1 if g else "" for g in grades)])


def delayed(case, lag):
    return replace(case, assessments=tuple(
        (case.index + lag, item[1]) if item else None for item in case.assessments))


def experiment(output):
    out = Path(output)
    if out.exists():
        raise ValueError("choose a new output directory for the delay study")
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        folder = Path(tmp)/"study"
        panels = folder/"panels"
        panels.mkdir(parents=True)
        source = Capture()
        simulate(observer=source, scenarios={s: SCENARIOS[s] for s in SETTINGS}, seeds=SEEDS)
        decisions = []
        results = []
        for scenario in SETTINGS:
            first = 180 if scenario == "shift_four" else 40
            series = {}
            for seed in SEEDS:
                path = panels / f"{scenario}_{seed}.csv"
                source.write((scenario, seed), path)
                series[seed] = parse_csv(path.read_bytes())
            for lag in DELAYS:
                pooled = []
                for seed, history in series.items():
                    records = replay(delayed(case, lag) for case in history)
                    ties = []
                    for r in records:
                        if r["round"] < 40:
                            continue
                        selected = int(r["eligible"] and r["round"] >= first)
                        decisions.append(dict(scenario=scenario, seed=seed, lag=lag,
                                              index=r["round"], selected=selected,
                                              reference=r["reference"], defer=r["defer"],
                                              full=r["full"], last20=r["last20"]))
                        if selected:
                            ties.append(r)
                    pooled.extend(ties)
                    for policy in ("full", "last20"):
                        results.append(dict(scenario=scenario, lag=lag, seed=seed,
                                            **metrics(ties, policy)))
                for policy in ("full", "last20"):
                    results.append(dict(scenario=scenario, lag=lag, seed="all",
                                        **metrics(pooled, policy)))
        write_csv(folder/"delay_cases.csv", decisions)
        write_csv(folder/"delay_summary.csv", results)
        description = dict(code_version=__version__, schema="four-panel-v1", labels="synthetic",
                           delays=DELAYS, scenarios=SETTINGS, seeds=list(SEEDS), input_rows=8640,
                           case_lag_rows=len(decisions), summary_rows=len(results))
        (folder/"design.json").write_text(json.dumps(description, indent=2)+"\n", encoding="utf8", newline="\n")
        folder.rename(out)
    return description

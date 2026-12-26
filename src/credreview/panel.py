# SPDX-License-Identifier: MIT
"""Retrospective replay of one four-member panel with delayed findings.

A reference is an optional evaluation label. Only adjudications and released
findings may affect a choice. No user accounts, live state or event writes.
"""
from __future__ import annotations
from collections import deque
import csv
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from heapq import heappush, heappop
from io import StringIO
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from . import __version__
from .core import MERIT_POINTS, tally

SLOTS = range(1, 5)
FIELDS = ("case_id", "round", "reference", "independent_choice",
          *(f"vote_{i}" for i in SLOTS), *(f"finding_{i}" for i in SLOTS),
          *(f"available_{i}" for i in SLOTS))
POLICIES = ("defer", "full", "last20")
OPTIONS = ("A", "B")


@dataclass(frozen=True)
class Observation:
    case_id: str
    index: int
    reference: str
    review: str
    ballots: str
    # An assessment may be missing independently for any reviewer.
    assessments: tuple[tuple[int, str] | None, ...]


def _round(text, name):
    if not re.fullmatch(r"0|[1-9][0-9]{0,8}", text):
        raise ValueError(f"{name} must be a decimal integer from 0 to 999999999")
    return int(text)


def _parse(values):
    if len(values) != len(FIELDS):
        raise ValueError(f"expected {len(FIELDS)} fields")
    case, index, reference, review, *rest = values
    if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,63}", case):
        raise ValueError("invalid case_id")
    index = _round(index, "round")
    if any(x not in (*OPTIONS, "") for x in (reference, review)):
        raise ValueError("reference and independent_choice must be A, B or empty")
    if any(x not in OPTIONS for x in rest[:4]):
        raise ValueError("each vote must be A or B")
    findings = []
    for i, (finding, time) in enumerate(zip(rest[4:8], rest[8:], strict=True), 1):
        if not finding and not time:
            findings.append(None)
            continue
        if finding not in MERIT_POINTS:
            raise ValueError(f"unknown or missing finding_{i}")
        available = _round(time, f"available_{i}")
        if available <= index:
            raise ValueError(f"available_{i} must be later than the case round")
        findings.append((available, finding))
    return Observation(case, index, reference, review, "".join(rest[:4]), tuple(findings))


def parse_csv(data: bytes):
    reader = csv.reader(StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    seen = set()
    cases = []
    try:
        if tuple(next(reader, [])) != FIELDS:
            raise ValueError("unexpected header, see the panel CSV template")
        for values in reader:
            case = _parse(values)
            if case.case_id in seen:
                raise ValueError("duplicate case_id")
            if cases and cases[-1].index >= case.index:
                raise ValueError("round values must increase strictly")
            cases.append(case)
            seen.add(case.case_id)
    except (csv.Error, ValueError) as exc:
        raise ValueError(f"panel CSV line {reader.line_num}: {exc}") from exc
    if not cases:
        raise ValueError("empty panel")
    return cases


def estimate(total, n):
    return 1 + Fraction(total - 50 * n, 200 * (n + 8))


def replay(cases):
    """Use a priority queue. Simultaneous releases use ascending source round."""
    queue = []
    count = [0] * 4
    totals = [0] * 4
    windows = [deque(maxlen=20) for _ in SLOTS]
    for case in cases:
        while queue and queue[0][0] <= case.index:
            _, _, slot, score = heappop(queue)
            totals[slot] += score
            count[slot] += 1
            windows[slot].append(score)
        votes = {i: {"candidate": x} for i, x in enumerate(case.ballots)}
        equal = tally(votes)["candidate"] or ""
        result = dict(case_id=case.case_id, round=case.index, ballots=case.ballots,
                      independent_choice=case.review, equal_proposal=equal,
                      eligible=int(not case.review and not equal), defer=case.review or equal)
        for i, n in enumerate(count):
            result[f"known_{i+1}"] = n
        for name in ("full", "last20"):
            weights = {}
            for i, recent in enumerate(windows):
                args = (totals[i], count[i]) if name == "full" else (sum(recent), len(recent))
                weight = estimate(*args)
                result[f"{name}_w{i+1}"] = str(weight)
                weights[i] = {"effective": weight}
            result[name] = case.review or tally(votes, weights)["candidate"] or ""
        # Labels are copied only after candidate selection. Current assessments
        # cannot enter any preceding calculation, even on an evidence override.
        result["reference"] = case.reference
        for i, item in enumerate(case.assessments):
            if item is not None:
                available, finding = item
                heappush(queue, (available, case.index, i, MERIT_POINTS[finding]))
        yield result


def metrics(rows, policy):
    labelled = [r for r in rows if r["reference"]]
    n = len(labelled)
    correct = sum(r[policy] == r["reference"] for r in labelled)
    resolved = sum(bool(r[policy]) for r in labelled)
    return dict(policy=policy, total=len(rows), n=n, unlabelled=len(rows)-n,
                correct=correct, wrong=resolved-correct, unresolved=n-resolved,
                coverage=resolved/n if n else None,
                accuracy_resolved=correct/resolved if resolved else None)


def replay_file(source, output, first_round=0):
    """Publish complete results to a new directory only after validation."""
    from .research import write_csv
    raw = Path(source).read_bytes()
    cases = parse_csv(raw)
    if not 0 <= first_round <= cases[-1].index:
        raise ValueError("first-round must be between zero and the last round")
    out = Path(output)
    if out.exists():
        raise ValueError("choose a new output directory to preserve earlier results")
    records = list(replay(cases))
    for r in records:
        r["in_period"] = int(r["round"] >= first_round)
    sample = [r for r in records if r["in_period"]]
    ties = [r for r in sample if r["eligible"]]
    result = dict(code_version=__version__, schema="four-panel-v1",
                  input_sha256=sha256(raw).hexdigest(), rows=len(records),
                  first_round=first_round, in_period=len(sample), open_ties=len(ties),
                  all_cases=[metrics(sample, k) for k in POLICIES],
                  open_cases=[metrics(ties, k) for k in POLICIES])
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as work:
        folder = Path(work) / "results"
        folder.mkdir()
        write_csv(folder/"decisions.csv", records)
        (folder/"summary.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n",
                                            encoding="utf-8", newline="\n")
        folder.rename(out)
    return result

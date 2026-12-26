# SPDX-License-Identifier: MIT
"""Refresh the standalone reviewer demo with newly generated experiment evidence."""
import argparse
import json
from pathlib import Path

import sys
from tempfile import TemporaryDirectory, NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "src"))

from credreview.audit import replay_batch
from credreview.core import RuleError, canonical, sha
from credreview.experiment_3to1 import CASE, FOLLOW_ON, run_experiment

MARKER = "const fixture = "


def compare(label, actual, expected):
    """Name the differing field rather than allowing a partly refreshed page."""
    if isinstance(expected, dict) and isinstance(actual, dict):
        for k in sorted(expected.keys() | actual.keys()):
            if k not in actual or k not in expected:
                raise ValueError(f"{label}.{k}: missing or unexpected field")
            compare(f"{label}.{k}", actual[k], expected[k])
    elif isinstance(expected, list) and isinstance(actual, list) and len(expected) == len(actual):
        for i, item in enumerate(expected):
            compare(f"{label}[{i}]", actual[i], item)
    elif canonical(actual) != canonical(expected):
        raise ValueError(f"{label}: does not match the matched experiment")


def read(folder, name):
    return json.loads((folder / (name + ".json")).read_text(encoding="utf-8"))


def validated_fixture(output):
    # A second local execution supplies the fixed scenarios independently of filenames.
    # Only the business fields must match. Each execution has its own
    # deployment, nonces, scope tokens and timestamps.
    with TemporaryDirectory(prefix="credreview-reference-") as tmp:
        reference = Path(tmp)
        expected = run_experiment(reference)
        summary = read(output, "summary")
        compare("summary", summary, expected)
        data = {k: summary[k] for k in ("code_version", "protocol", "candidates")}
        data["traces"] = {"rank": {}, "deny": {}}
        for result in summary["cases"] + summary["denial_cases"]:
            name, stance = result["scenario"], result["stance"]
            prefix = name if stance == "rank" else "deny-" + name
            transcript = read(output, prefix + "-transcript")
            compare(prefix + ".transcript", transcript, read(reference, prefix + "-transcript"))
            ledger = read(output, prefix + "-ledger")
            checkpoint = read(output, prefix + "-checkpoint")
            try:
                original = replay_batch(ledger, CASE, checkpoint)
                compare(prefix + ".checkpoint", checkpoint, original["validated_log_head"])
                first = original["state"]
                second = replay_batch(ledger, FOLLOW_ON, checkpoint)["state"]
            except (RuleError, ValueError, KeyError, RuntimeError, TypeError) as exc:
                raise ValueError(f"{prefix}.ledger: {exc}") from exc
            compare(prefix + ".registered_candidate", first["effective"]["candidate"], result["registered_candidate"])
            compare(prefix + ".findings", {k: v["finding"] for k, v in first["assessments"].items()}, result["findings"])
            compare(prefix + ".follow_on_weights", second["weights"], result["follow_on_weights"])
            compare(prefix + ".follow_on_tallies", second["tallies"], result["follow_on_tallies"])
            def actions(bundle):
                return [dict(actor=e["actor"], batch=e["batch"], type=e["type"],
                             payload={k: v for k, v in e["payload"].items() if k not in ("scope_token","draft_hash","rule_hash")})
                        for e in bundle["events"]]
            compare(prefix + ".events", actions(ledger), actions(read(reference, prefix + "-ledger")))
            info = {"summary": result, **transcript, "checkpoint": checkpoint}
            data["traces"][stance][name] = {**info, "ledger": ledger, "case_digest": sha([stance, name, info])}
        return data


def render(page, output):
    data = validated_fixture(output)
    text = page.read_text(encoding="utf-8")
    before, marker, after = text.partition(MARKER)
    if not marker:
        raise ValueError("The reviewer demo fixture is missing")
    _, length = json.JSONDecoder().raw_decode(after)
    payload = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    source = (Path(__file__).resolve().parents[1] / "src/credreview/experiment_3to1.py").read_text(encoding="utf-8")
    _, separator, tail = after[length:].partition("const extensionSource=")
    if not separator:
        raise ValueError("Missing experiment script")
    _, end = json.JSONDecoder().raw_decode(tail)
    content = before + marker + payload + ";\n" + separator + json.dumps(source).replace("<", "\\u003c") + tail[end:]
    with NamedTemporaryFile(dir=page.parent, delete=False) as temp:
        staged = Path(temp.name)
    try:
        staged.write_text(content, encoding="utf-8", newline="\n")
        staged.chmod(page.stat().st_mode & 0o777)
        staged.replace(page)
    finally:
        staged.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Directory produced by experiment-3to1")
    parser.add_argument("--page", type=Path, default=Path(__file__).resolve().parents[1] / "CredReview_Reviewer_Demo.html")
    args = parser.parse_args()
    render(args.page, args.output)

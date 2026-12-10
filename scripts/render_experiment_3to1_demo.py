"""Refresh the standalone reviewer demo with newly generated experiment evidence."""
import argparse
import json
from pathlib import Path

MARKER = "const fixture = "


def render(page, output):
    summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    cases = {}
    for result in summary["cases"]:
        name = result["scenario"]
        transcript = json.loads((output / f"{name}-transcript.json").read_text(encoding="utf-8"))
        cases[name] = {"summary": result, **transcript}
        for field in ("ledger", "checkpoint"):
            cases[name][field] = json.loads((output / f"{name}-{field}.json").read_text(encoding="utf-8"))
    data = {key: summary[key] for key in ("code_version", "protocol", "candidates")}
    data["cases"] = cases
    text = page.read_text(encoding="utf-8")
    before, marker, after = text.partition(MARKER)
    if not marker:
        raise ValueError("The reviewer demo fixture is missing")
    _, length = json.JSONDecoder().raw_decode(after)
    payload = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    page.write_text(before + marker + payload + after[length:], encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Directory produced by experiment-3to1")
    parser.add_argument("--page", type=Path, default=Path(__file__).resolve().parents[1] / "CredReview_Reviewer_Demo.html")
    args = parser.parse_args()
    render(args.page, args.output)

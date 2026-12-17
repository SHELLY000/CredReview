"""Refresh the standalone reviewer demo with newly generated experiment evidence."""
import argparse
import json
from pathlib import Path

MARKER = "const fixture = "


def render(page, output):
    summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    data = {key: summary[key] for key in ("code_version", "protocol", "candidates")}
    data["traces"] = {"rank": {}, "deny": {}}
    for key in ("cases", "denial_cases"):
        for result in summary[key]:
            name, stance = result["scenario"], result["stance"]
            prefix = name if stance == "rank" else "deny-" + name
            def load(field):
                return json.loads((output / f"{prefix}-{field}.json").read_text(encoding="utf-8"))
            data["traces"][stance][name] = {"summary": result, **load("transcript"),
                                            "ledger": load("ledger"), "checkpoint": load("checkpoint")}
    text = page.read_text(encoding="utf-8")
    before, marker, after = text.partition(MARKER)
    if not marker:
        raise ValueError("The reviewer demo fixture is missing")
    _, length = json.JSONDecoder().raw_decode(after)
    payload = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    source = (Path(__file__).resolve().parents[1] / "credreview/experiment_3to1.py").read_text(encoding="utf-8")
    _, separator, tail = after[length:].partition("const extensionSource=")
    if not separator:
        raise ValueError("Missing experiment script")
    _, end = json.JSONDecoder().raw_decode(tail)
    content = before + marker + payload + ";\n" + separator + json.dumps(source).replace("<", "\\u003c") + tail[end:]
    page.write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Directory produced by experiment-3to1")
    parser.add_argument("--page", type=Path, default=Path(__file__).resolve().parents[1] / "CredReview_Reviewer_Demo.html")
    args = parser.parse_args()
    render(args.page, args.output)

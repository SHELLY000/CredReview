# SPDX-License-Identifier: MIT
"""Embed an isolated local chain run in the offline bilingual demo."""
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
path = root / "CredReview_Reviewer_Demo.html"
folder = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "reproduction/gate"
before, marker, after = path.read_text(encoding="utf8").partition("const gateTrace = ")
if not marker:
    raise ValueError("Missing gate fixture")
length = json.JSONDecoder().raw_decode(after)[1]
data = {k: json.loads((folder / f"gate-{name}.json").read_text(encoding="utf8"))
        for k, name in (("ledger", "ledger"), ("report", "run"))}
payload = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
destination = Path(sys.argv[2]) if len(sys.argv) > 2 else path
page = before + marker + payload + after[length:]
if len(sys.argv) > 2:
    entry = "// Standalone gate replay entry point."
    if page.count(entry) != 1:
        raise ValueError("Missing or ambiguous gate replay entry point")
    page = page.replace(entry, "switchTab(true);")
destination.write_text(page, encoding="utf8", newline="\n")

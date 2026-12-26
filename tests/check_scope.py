# SPDX-License-Identifier: MIT
"""Compare all nine offline combinations with independent outcomes and the live parser."""
import json
from pathlib import Path
from itertools import product
from credreview.rules_en import compose,conflict
root=Path(__file__).resolve().parents[1]
data={}
active="Receipts (domestic) must count."
for scope,action in product(("domestic","foreign","all"),("exclude","include","retain")):
    clause=compose(dict(subject="receipts",scope=scope,action=action))
    blocked=conflict(active,clause)
    assert blocked == (action=="exclude" and scope!="foreign")
    data[scope+"-"+action]=dict(clause=clause,blocked=blocked)
page=(root/"CredReview_Reviewer_Demo.html").read_text(encoding="utf8")
embedded=json.JSONDecoder().raw_decode(page.split("const scopeGrid = ",1)[1])[0]
assert data==embedded==json.loads((root/"reproduction/scope_demo.json").read_text(encoding="utf8"))
print("All nine combinations agree.")

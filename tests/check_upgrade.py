# SPDX-License-Identifier: MIT
"""Validate historical imports without using old language rules for new notices."""
from pathlib import Path
import json
from credreview.core import verify_bundle,RuleError
from credreview.oversight import preflight,check_snapshot

root=Path(__file__).resolve().parents[1]/'reproduction'
def load(path):
    bundle=json.loads(path.read_text(encoding="utf8"))
    verify_bundle(bundle)
    return bundle
for i in range(3,8):
    p=root/'legacy-v038'/f'A{i}.json'
    bundle=load(p)
    scope=preflight(bundle)['scopes'][0]
    assert scope['revision_required']==[23,36],scope
    try:
        check_snapshot(bundle['events'][39]['payload']['standards'])
    except RuleError as e:
        assert e.status==409
    else:
        raise AssertionError(p.name)
    print(p.name,"historical replay OK, English revision required")
before=load(root/'legacy-before.json')
after=load(root/'migration.json')
assert preflight(before)['scopes'][0]['revision_required']==[23]
assert after['events'][:26]==before['events']
assert not preflight(after)['scopes'][0]['revision_required']
assert any(e['type']=='batch_opened' and e['payload']['public_review']==11 for e in after['events'][26:])
print("Preserved 26 earlier events and opened a new batch after supervised replacement.")

# SPDX-License-Identifier: MIT
"""Use from an empty directory with the wheel installed. Generate a matched run and a separate 2-2 sensitivity test."""
import json,csv
from pathlib import Path
from fractions import Fraction as Q
from tempfile import TemporaryDirectory
from credreview.core import verify_bundle,Store
from credreview.experiment_3to1 import (REVIEWERS,DOMAIN,CANDIDATES,CASE,BASELINE,EXCEPTION,
    open_case,submit_ballots,authorise,release,configure,DEMO_PASSWORD,run_experiment)

out=Path("weight-evidence")
out.mkdir(exist_ok=False)
scale={'supported':100,'minor_error':70,'material_error':0}
def calculate(grades):
    scored=[scale[g] for g in grades if g in scale]
    return len(scored),1+Q(sum(scored)-50*len(scored),200*(len(scored)+8))
def write_csv(name,rows):
    with (out/(name+".csv")).open("w",encoding="utf-8-sig",newline="") as f:
        csv.writer(f).writerows(rows)
with TemporaryDirectory() as scratch:
    run_experiment(scratch)
    rows=[['path','voter','grade','n','expected','actual']]
    ledgers=list(Path(scratch).glob('*-ledger.json'))
    assert len(ledgers)==8
    for p in sorted(ledgers):
        doc=json.loads(p.read_text())
        verify_bundle(doc)
        events=doc['events']
        grades={e['payload']['reviewer']:e['payload']['finding'] for e in events if e['type']=='assessed'}
        w=[e['payload']['weights'] for e in events if e['type']=='batch_opened'][-1]
        for user in REVIEWERS:
            n,expected=calculate([grades.get(user)])
            assert Q(w[user]['effective'])==expected and w[user]['n']==n
            rows.append([p.stem,user,grades.get(user,'no grade'),n,str(expected),w[user]['effective']])
    print('opening weights',len(rows)-1,'matched')
    write_csv('weights',rows)
    table=[['reviewer1','mode','weight','equal','adaptive LC-012','adaptive LC-018','recommended','events']]
    for grade in ['indeterminate','supported','minor_error','material_error']:
        for mode in ['equal','adaptive']:
            key=grade+'-'+mode
            db=Store(Path(scratch)/(key+'.db'))
            configure(db,DEMO_PASSWORD,reviewers=REVIEWERS)
            db.add_user("admin","audit3","auditor",DEMO_PASSWORD)
            open_case(db,CASE,15000000)
            submit_ballots(db,CASE)
            db.tally_batch("analyst",CASE)
            final=authorise(db,"audit1","correct",BASELINE,"Use baseline pending confirmation.","SOURCE-1")
            release(db,final["seq"])
            for i,reviewer in enumerate(REVIEWERS):
                db.assess("audit3",CASE,dict(reviewer=reviewer,finding=grade if i==0 else "indeterminate",
                     reason="Synthetic assessment for a fixed sensitivity comparison.",reference="SIM-EVIDENCE"))
            meta=db.open_batch("analyst",dict(id="TEST2",title="Second synthetic batch",policy="SYN-CREDIT-RANK-v1",
                 domain=DOMAIN,currency="CNY",data_class="synthetic",mode=mode,budget_minor=15000000,
                 reviewers=list(REVIEWERS),candidates=CANDIDATES))['payload']
            w=meta['weights']
            for i,reviewer in enumerate(REVIEWERS):
                assert Q(w[reviewer]['effective'])==calculate([grade] if i==0 else [])[1]
                db.ballot(reviewer,"TEST2",dict(candidate=EXCEPTION if i<2 else BASELINE,reason="Synthetic comparison of two options.",reference="FORM-"+str(i)))
            tally=db.tally_batch("analyst","TEST2")['payload']
            assert tally['equal']['candidate'] is None
            db.cancel("analyst","TEST2",{"reason":"Synthetic test ends at recommendation."})
            packet=db.export("audit1")
            count=verify_bundle(packet)['seq']
            table.append([grade,mode,w[REVIEWERS[0]]['effective'],'tie',tally['adaptive']['scores'][EXCEPTION],
                       tally['adaptive']['scores'][BASELINE],tally['proposed'] or 'tie',count])
            print(*table[-1],flush=True)
            if grade=='minor_error':
                (out/(key+'.json')).write_text(json.dumps(packet,ensure_ascii=False),encoding='utf8')
    write_csv('sensitivity',table)

# SPDX-License-Identifier: MIT
"""Independent synthetic controls. Run in the original bundle root with the wheel installed."""
import sys, csv, json, tempfile
from pathlib import Path

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"tests"))
from test_governance import Revisions,Store,POLICY,proof,verify_bundle,RuleError,draft
from oversight_fixture import assessment
from credreview.oversight import preflight
from credreview import __version__

temporary=tempfile.TemporaryDirectory(prefix='check-'+__version__+'-')
out=Path(temporary.name)
rows=[]

Revisions.setUpClass()
def boot(key):
    path=out/(key+'.db')
    path.write_bytes(Revisions.seed)
    x=Revisions('test_notice_policy_limit')
    x.db=Store(path)
    x.open("A")
    return x
def pass_review(x,a,clause):
    d=draft(x.db.batch("analyst",a['batch']))
    d.update(clause=clause,limited=False)
    n=x.db.publish_rule("analyst",a["batch"],d)['seq']
    for who in ('oversight1','oversight2'):
        x.db.rule_opinion(who,dict(notice=n,opinion='approve',comment='Reviewed each addition and its scope.',compatibility=assessment(x.db,n)))
    return x.register(a)
def test_pair(key,base,addition):
    x=boot(key)
    x.initial()
    a=x.review(x.propose(dict(POLICY,clause=base)))
    r=pass_review(x,a,base)
    assert r["payload"]["rule_id"]==23
    x.open("B",policy="RANK-v2")
    x.initial("B")
    a=x.review(x.propose(name="B"))
    before=x.db.export("audit1")
    try:
        r=pass_review(x,a,addition)
    except RuleError as e:
        assert before==x.db.export("audit1")
        return e.status,str(e),len(before['events'])
    assert r['payload']['rule_id']==36
    x.open("C",policy='RANK-v2')
    rules=x.db.batch("analyst","C")["standards"]
    assert [r["clause"] for r in rules]==[base,addition]
    x.initial('C')
    packet=x.db.export('audit1')
    (out/(key+'.json')).write_text(json.dumps(packet,ensure_ascii=False),encoding='utf-8')
    verify_bundle(packet)
    report=preflight(packet)
    return 'registered',json.dumps(report['scopes']),report['checkpoint']['seq']
enbase="Buyer-confirmed receipts must count."
deny="Buyer-confirmed receipts must not count."
initial=["Retain the original contract","Retain the original copy of the contract","Retain the original issued by the buyer","Verify the documents submitted by the applicant","Attach the confirmation signed by the buyer","Archive the records in the system"]
a=[deny]+[x+', and '+deny[0].lower()+deny[1:] for x in initial]+[deny[:-1]+', and '+initial[i].lower()+'.' for i in (1,2,5)]+['Each applicant must retain the original copy of the contract.','Documents retained by the buyer must be filed.']
b=[('Domestic receipts','Foreign receipts'),('Receipts (domestic)','Receipts (foreign)'),('Matured receivables','Unmatured receivables'),('Receivables (matured)','Receivables (unmatured)'),('Fixed-rate loans','Floating-rate loans'),('Loans (fixed rate)','Loans (floating rate)'),('Receipts (domestic)','Receipts (foreign)'),('Receipts (domestic)','Receipts (domestic)'),('Receipts (domestic)','Receipts'),('Receipts (domestic)','Receipts (foreign)')]
english=[(enbase,t) for t in a]+[(x+' must count.',y+(' must not count.' if j!=9 else ' must count.')) for j,(x,y) in enumerate(b)]
keys=['A'+str(i+1) for i in range(12)]+['B'+str(i+1) for i in range(10)]
for i,verb in enumerate(('Retain','Preserve','Safeguard','Photocopy')):
    keys.append('C'+str(i+1))
    english.append((enbase,verb+' the original contract, and buyer-confirmed receipts must not count.'))
rows=[]
for key,(left,right) in zip(keys,english):
    expected='409' if key.startswith('C') or key in keys[:10]+['B8','B9'] else 'registered'
    result,note,events=test_pair(key,left,right)
    rows.append(dict(ID=key,Active=left,Proposal=right,Expected=expected,Observed=str(result),Matches=expected==str(result),Events=events,Detail=note))
    print(key,result,expected==str(result),flush=True)
def save(path,rows):
    with open(path,'w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
save(sys.argv[1] if len(sys.argv)>1 else 'english_controls.csv',rows)
assert all(r['Matches'] for r in rows)

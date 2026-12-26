# SPDX-License-Identifier: MIT
"""CredReview v0.6.2. Run from a fresh distribution root using the installed wheel.
Uses the project's transaction fixtures, with independent expected outcomes and traces.
Approval is scripted to isolate the software's checks. No real cases or funds.
"""
import sys,json,csv,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_governance import Revisions,Store,POLICY,verify_bundle,RuleError,draft
from oversight_fixture import assessment
from credreview.oversight import preflight
from credreview.rules_en import reading
out=Path("additional")
out.mkdir(exist_ok=True)
tests=[]
for j,(verb,part) in enumerate([("File","filed"),("Verify","verified"),("Retain","retained")],1):
    deny=f"Documents must not be {part}."
    positive=f"Documents must be {part}."
    imperative=verb+" documents."
    tests += [(f"D{j}a",deny,positive,"block"),(f"D{j}b",deny,imperative,"block"),
              (f"D{j}c",imperative,deny,"block"),
              (f"D{j}d",deny,verb+" invoices.","register")]
tests += [
    ("D4a","Documents must not be filed.","Documents retained by the buyer must be filed.","block"),
    ("D4b","Documents must not be retained.","Every analyst shall retain documents.","block"),
    ("D4c","Documents must not be verified.","Documents must be filed.","register"),
    ("D4d","Documents must not be verified.","Verify invoices.","register"),
]
base="Domestic receipts must count."
for j,(extra,expect) in enumerate([
    ("Verify documents and archive invoices.","split"),
    ("Verify documents, archive invoices.","split"),
    ("Verify documents, inspect invoices.","split"),
    ("Verify documents, collect invoices.","split"),
    ("Verify documents, file invoices.","split"),
    ("Verify documents.","register"),
    ("Archive invoices.","register"),
    ("Verify documents before the deadline.","register")
],1):tests.append(("S"+str(j),base,extra,expect))
for j,(extra,expect) in enumerate([
    ("Receipts (domestic) must not count.","block"),
    ("Foreign receipts must not count.","register"),
    ("Receipts must not count.","block"),
    ("Domestic receipts must be retained.","register"),
    ("Receipts (domestic) must count.","register"),
    ("Receipts (foreign) must count.","register")
],1):tests.append(("R"+str(j),base,extra,expect))
tests += [
 ("H1","Invoices must not be verified.","Verify loans.","register"),
 ("H2","Invoices must not be verified.","Loans must be verified.","register"),
 ("H3","Invoices must not be filed.","File contracts.","register"),
 ("H4","Invoices must not be filed.","Contracts must be filed.","register")]
# New custody controls. Both clause orders matter during publication.
for j, (ban, imperative, structured) in enumerate([
    ("Invoices must not be filed.", "Retain invoices.", "Invoices must be retained."),
    ("Invoices must not be retained.", "File invoices.", "Invoices must be filed."),
], 1):
    for letter, pair in zip("abcd", ((ban, imperative), (imperative, ban),
                                    (ban, structured), (structured, ban))):
        tests.append((f"C{j}{letter}", *pair, "block"))
tests += [
    ("C3a", "Foreign invoices must not be filed.", "Retain domestic invoices.", "register"),
    ("C3b", "Foreign invoices must not be filed.", "Domestic invoices must be retained.", "register"),
    ("C3c", "Invoices must not be retained.", "File receipts.", "register"),
    ("C3d", "Invoices must not be retained.", "Receipts must be filed.", "register"),
]
# Review report T01–T12. Preserve positive controls and the 46 earlier trials.
for number, clause in enumerate([
    "Verify invoices.", "File documents and verify invoices.", "File documents, verify invoices.",
    "File documents & verify invoices.", "File documents / verify invoices.",
    "File documents: verify invoices.", "File documents. Verify invoices.", "File documents.",
    "Verify loans.", "File documents, invoices.", "File documents, then verify invoices.",
    "File documents; verify invoices.",
], 1):
    tests.append((f"T{number:02d}", "Invoices must not be verified.", clause,
                  "register" if number in (8, 9, 10) else "block"))


# Separate protocol 14 cases from the 58 existing expectations.
for number, clause in enumerate((
    "File documents & immediately verify invoices.",
    "File documents, promptly verify invoices.",
    "File documents before you verify invoices.",
    "File documents plus verify invoices.",
    "File documents after you carefully verify invoices.",
    "File documents / independently VERIFY invoices.",
    "File documents: first confirm payment.",
    "Every analyst shall file documents before you verify invoices.",
    "File documents (please immediately check invoices).",
    "File documents to verify invoices.",
    "File documents, receipts.",
    "File documents before the deadline.",
    "File receipts & contracts.",
    "File documents: buyer copy.",
    "Retain the buyer confirmation record.",
    "File documents promptly.",
), 1):
    tests.append((f"U{number:02d}", "Invoices must not be verified.", clause,
                  "block" if number <= 10 else "register"))


def publish(x,a,clause):
    d=draft(x.db.batch('analyst',a['batch']))
    d.update(clause=clause,limited=False)
    n=x.db.publish_rule('analyst',a["batch"],d)['seq']
    for who in ('oversight1','oversight2'):
        x.db.rule_opinion(who,dict(notice=n,opinion='approve',comment='Compared the two instructions and reviewed scope.',compatibility=assessment(x.db,n)))
    return x.register(a)
def trial(key,left,right,expect):
    with tempfile.TemporaryDirectory() as t:
        path=Path(t)/"example.db";path.write_bytes(Revisions.seed)
        x=Revisions("test_notice_policy_limit");x.db=Store(path)
        x.open("A");x.initial()
        a=x.review(x.propose(dict(POLICY,clause=left)))
        assert publish(x,a,left)['payload']['rule_id']==23
        x.open("B",policy="RANK-v2");x.initial("B")
        a=x.review(x.propose(name="B"))
        before=x.db.export("audit1");assert len(before['events'])==35
        try: r=publish(x,a,right)
        except RuleError as err:
            assert before==x.db.export("audit1")
            result='stopped' if err.status==409 else 'other'
            note=str(err)
        else:
            assert r["payload"]["rule_id"]==36
            x.open("C",policy="RANK-v2")
            assert [r["clause"] for r in x.db.batch("analyst","C")["standards"]]==[left,right]
            x.initial("C")
            result='registered'
            note='Both clauses inherited and C registered'
        bundle=x.db.export("audit1")
        count=verify_bundle(bundle)["seq"]
        flags=preflight(bundle)["scopes"][0]
        ok=(result==("registered" if expect=="register" else "stopped"))
        if not ok or key=="D1a":(out/(key+".json")).write_text(json.dumps(bundle,indent=2),encoding="utf8")
        return dict(ID=key,Active=left,Proposal=right,Expected=expect,Outcome=result,Match=ok,Events=count,Details=note,Preflight=json.dumps(flags))
Revisions.setUpClass()
try: rows=[trial(*args) for args in tests]
finally: Revisions.tearDownClass()
with open(out/'extra.csv','w',encoding="utf8",newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print(len(rows),'checks;',sum(r["Match"] for r in rows),'agreed')
for r in rows:print(r['ID'],r['Match'],r['Outcome'],r['Events'])

assert len(rows)==74 and all(r["Match"] for r in rows)

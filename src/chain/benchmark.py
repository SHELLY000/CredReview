# SPDX-License-Identifier: MIT
"""Matched approval-record microbenchmark. See docs/controls.md for the estimand."""
import csv
from copy import deepcopy
import json
import sqlite3
from statistics import median
from time import perf_counter_ns

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from credreview.core import canonical, sha, RuleError
from credreview.evidence import save_json
from credreview.gate import instructions
from controls import ROLES


def plans_from(ledger):
    events = {e['seq']:e for e in ledger['events']}
    first, = [e for e in events.values() if e['type']=='batch_opened']
    plans = []
    for e in events.values():
        p = e['payload']
        if e['type'] in ('released','revision_registered'):
            plan = instructions(first,events[p.get('mandate',p['authorisation'])])
            assert plan['digest'] == p['witness']['digest']
            plans.append(plan)
    assert len(plans) == 3
    return plans


def namespace(plans,trial,n,i):
    # Same approvals, fresh contract mapping slot for each synthetic copy.
    key = sha(['copy',trial,n,i,plans[0]['key']])
    return [{k:(v.replace(p['key'],key) if isinstance(v,str) else v)
             for k,v in p.items()} for p in plans]


def record(plan):
    return {k:plan[k] for k in ('key','opening','seq','choice','digest')}


def seal(row, previous):
    return sha(['CredReview-control-log-v1',previous,row])


def check_local(rows, keys=None, tip=None):
    last = 0
    previous = '0'*64
    if not rows:
        return False
    for entry in rows:
        row = entry['record']
        if (row['seq'] <= last or row['key'] != rows[0]['record']['key']
                or row['opening'] != rows[0]['record']['opening']):
            return False
        last = row['seq']
        previous = seal(row,previous)
        if keys is not None:
            for role, public in keys.items():
                try:
                    public.verify(bytes.fromhex(entry['signatures'][role]),
                                  f'CredReview-log-v1/{role}/{previous}'.encode())
                except (InvalidSignature,KeyError,ValueError):
                    return False
    return tip is None or tip == previous


def local(path, batches, wallets, signed):
    keys = ({r:Ed25519PublicKey.from_public_bytes(bytes.fromhex(k))
             for r,k in wallets.keys.items()} if signed else None)
    db = sqlite3.connect(path)
    db.execute('CREATE TABLE log (id INTEGER PRIMARY KEY, case_id TEXT, entry BLOB)')
    db.execute('CREATE INDEX by_case ON log(case_id,id)')
    db.commit()
    total = 0
    start = perf_counter_ns()
    for plans in batches:
        previous = '0'*64
        for p in plans:
            row = record(p)
            entry = {'record':row}
            if signed:
                previous = seal(row,previous)
                entry['signatures'] = {r:wallets.request(a,{'log':previous})
                                       for r,a in zip(ROLES,wallets.actors)}
            encoded = canonical(entry)
            total += len(encoded)
            with db:
                db.execute('INSERT INTO log(case_id,entry) VALUES (?,?)',(p['key'],encoded))
        rows = [json.loads(x[0]) for x in db.execute(
            'SELECT entry FROM log WHERE case_id=? ORDER BY id',(plans[0]['key'],))]
        assert check_local(rows,keys,previous if signed else None)
    elapsed = perf_counter_ns()-start
    db.close()
    return dict(ms=elapsed/1e6,receipt_bytes=total,gas=0,transactions=0),rows,keys,previous


def reconcile(rows,gate):
    expected = [(e['record']['seq'],e['record']['digest'],e['witness']['confirmed_at']) for e in rows]
    gate.reconcile({rows[0]['record']['key']:expected})


def chain(batches,gate,wallets):
    gas = count = total = 0
    rpc = gate.call

    def commit(i,data):
        nonlocal gas,count
        tx = wallets.send(wallets.actors[i],data)
        receipt = rpc('eth_getTransactionReceipt',[tx])
        assert receipt['status']=='0x1'
        gas += int(receipt['gasUsed'],16)
        count += 1

    start = perf_counter_ns()
    for plans in batches:
        commit(0,plans[0]['lock'])
        entries = []
        for p in plans:
            for i,method in enumerate(('propose','attest','confirm')):
                commit(i,p[method])
            rpc('evm_mine',[])
            entry = dict(record=record(p),witness=gate.verify(p))
            entries.append(entry)
            total += len(canonical(entry))
        for entry in entries:
            gate.verify(entry['record'],entry['witness'])
        reconcile(entries,gate)
    elapsed = perf_counter_ns()-start
    return dict(ms=elapsed/1e6,receipt_bytes=total,gas=gas,transactions=count),entries


def check_chain(rows,gate,full):
    if not check_local(rows):
        return False
    try:
        for entry in rows:
            gate.verify(entry['record'],entry['witness'])
        # Historical validity alone does not establish that this is the latest revision.
        gate.verify(rows[-1]['record'])
        if full:
            reconcile(rows,gate)
    except RuleError:
        return False
    return True


def variants(rows):
    changed = deepcopy(rows)
    changed[1]['record']['digest'] = sha(['test','different evidence'])
    return [rows, changed, rows[:1]+rows[2:], rows[:-1], rows[:1]+rows[:1]+rows[1:]]


def study(tmp,out,ledger,gate,wallets):
    original = plans_from(ledger)
    results = []
    controls = None
    modes = ['sqlite','signed','evm']
    for n in (1,4,12):
        for trial in range(3):
            batches = [namespace(original,trial,n,i) for i in range(n)]
            for mode in modes[trial:]+modes[:trial]:
                if mode=='evm':
                    metric, evm = chain(batches,gate,wallets)
                else:
                    metric, rows, keys, tip = local(tmp/f'{mode}-{n}-{trial}.db',
                                                    batches,wallets,mode=='signed')
                    if mode=='signed':
                        signed, pinned, head = rows, keys, tip
                    else:
                        plain = rows
                results.append(dict(cases=n,approvals=3*n,trial=trial+1,mode=mode,**metric))
            assert [r['record'] for r in evm] == [r['record'] for r in signed] == [r['record'] for r in plain]
            current = dict(sqlite=[check_local(r) for r in variants(plain)],
                           signed_only=[check_local(r,pinned) for r in variants(signed)],
                           signed_with_head=[check_local(r,pinned,head) for r in variants(signed)],
                           evm_receipts_and_latest=[check_chain(r,gate,False) for r in variants(evm)],
                           evm=[check_chain(r,gate,True) for r in variants(evm)])
            print(current,flush=True) if trial==0 and n==1 else None
            assert current['evm_receipts_and_latest']==[True,False,True,False,False]
            assert current['sqlite']==[True,True,True,True,False]
            assert current['signed_only']==[True,False,False,True,False]
            assert current['signed_with_head']==current['evm']==[True,False,False,False,False]
            assert controls is None or current==controls
            controls=current
            if trial==0 and n==1:
                save_json(out/'comparison.json',dict(sqlite=plain,signed=signed,head=head,evm=evm))
        print(n,'case(s):', {mode:round(median(r['ms'] for r in results
             if r['cases']==n and r['mode']==mode),2) for mode in modes},flush=True)
    with (out/'trials.csv').open('w',newline='',encoding='utf8') as f:
        writer=csv.DictWriter(f,fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    save_json(out/'checks.json',dict(variants=['original','changed digest','missing middle',
              'missing last','duplicate'],accepted=controls,matched_sets=9))

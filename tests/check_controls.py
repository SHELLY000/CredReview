# SPDX-License-Identifier: MIT
"""Check archived trial data and signed receipts without a node."""
import csv
import json
import sys
from pathlib import Path
from statistics import median
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from credreview.core import verify_bundle, canonical
from credreview.gate import instructions

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"/"chain"))
from benchmark import check_local, variants, plans_from, namespace, record


def check(folder):
    def load(file):
        return json.loads((folder/file).read_bytes())
    r=load("gate-run.json")
    ledger=load("gate-ledger.json")
    assert verify_bundle(ledger,r["checkpoint"])["seq"]==34
    assert ledger["events"][13]["payload"]["gate"]==r["pin"]
    actors=r["pin"]["participants"]
    tx=r["transactions"]
    assert len(set(actors))==3 and len(tx)==23 and sum(t["accepted"] for t in tx)==10
    plans=plans_from(ledger)
    expected=[(actors[0],plans[0]["lock"])]
    for p in plans:
        expected.extend(zip(actors,[p[k] for k in ("propose","attest","confirm")]))
    assert [(t["sender"],t["data"]) for t in tx if t["accepted"]]==expected
    assert [t["height"] for t in tx if t["accepted"] and t["sender"]==actors[2]]==[
        e["payload"]["witness"]["confirmed_at"] for e in ledger["events"] if "witness" in e["payload"]]
    assert all(t["gas"]>0 for t in tx)
    print("Offline replay: 34 events, 3 approvals, 10 successful calls, 13 reverts.")
    c=load("comparison.json")
    keys={r:Ed25519PublicKey.from_public_bytes(bytes.fromhex(k)) for r,k in r["log_public_keys"].items()}
    assert set(keys)=={"submit","review","confirm"} and len(set(r["log_public_keys"].values()))==3
    checks=load("checks.json")
    a=checks["accepted"]
    assert checks["matched_sets"]==9
    for mode in ("sqlite","signed","evm"):
        assert [e["record"] for e in c[mode]]==[record(p) for p in namespace(plans,0,1,0)]
    assert [check_local(x) for x in variants(c["sqlite"])]==a["sqlite"]==[True,True,True,True,False]
    assert [check_local(x,keys) for x in variants(c["signed"])]==a["signed_only"]==[True,False,False,True,False]
    assert [check_local(x,keys,c["head"]) for x in variants(c["signed"])]==a["signed_with_head"]==a["evm"]==[True,False,False,False,False]
    assert a["evm_receipts_and_latest"]==[True,False,True,False,False]
    with (folder/"trials.csv").open(encoding="utf8") as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==27
    for n in (1,4,12):
        for mode in ("sqlite","signed","evm"):
            block=[x for x in rows if int(x["cases"])==n and x["mode"]==mode]
            assert sorted(int(x["trial"]) for x in block)==[1,2,3]
            for x in block:
                assert int(x["approvals"])==n*3 and float(x["ms"])>0
                assert int(x["transactions"])==(10*n if mode=="evm" else 0)
                assert (int(x["gas"])>0)==(mode=="evm")
                if n==1 and x["trial"]=="1":
                    assert sum(len(canonical(v)) for v in c[mode])==int(x["receipt_bytes"])
            print(n,mode,*(round(median(float(x[k]) for x in block),3)
                          for k in ("ms","receipt_bytes","gas")))
    print("Synthetic signatures rechecked. Live EVM checks require a fresh deployment.")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled.")
    check(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"reproduction"/"controls")

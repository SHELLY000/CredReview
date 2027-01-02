# SPDX-License-Identifier: MIT
"""Exercise a newly deployed local contract, including negative paths."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
from urllib.parse import urlsplit

from credreview import __version__
from credreview.audit import replay_batch, verify_case_packet
from credreview.core import Store, sha, verify_bundle
from credreview.evidence import save_json
from credreview.experiment_3to1 import (open_case, submit_ballots, BASELINE, EXCEPTION, CASE,
                                         authorise, release, expect_rejection, training_hearing, REVIEWERS)
from credreview.gate import Gate, verify_witnesses
from credreview.research import configure, DEMO_PASSWORD


def exercise(folder, config, wallets=None):
    gate = Gate(config)
    rpc = gate.call
    endpoint = urlsplit(config["rpc"])
    if (endpoint.scheme != "http" or endpoint.hostname != "127.0.0.1" or not endpoint.port
            or config["chain"] != 31337 or rpc("eth_chainId", []) != "0x7a69"
            or not rpc("web3_clientVersion", []).startswith("Ganache/")):
        raise ValueError("This exercise only accepts a disposable loopback Ganache instance")
    if not __debug__:
        raise ValueError("Run with Python assertions enabled")
    if wallets:
        a, checker, b = gate.pin["participants"]
        stranger, = rpc("eth_accounts", [])
    else:
        a, b, stranger = rpc("eth_accounts", [])
    missing = "three EVM approvals" if wallets else "both EVM approvals"
    txs, checks = [], []
    db = Store(folder / "local.sqlite3", gate)
    configure(db, DEMO_PASSWORD)
    db.add_user("admin", "audit3", "auditor", DEMO_PASSWORD)
    db.add_user("admin", "audit4", "auditor", DEMO_PASSWORD)
    for name in ("oversight1","oversight2"):
        db.add_user("admin",name,"supervisor",DEMO_PASSWORD)
    open_case(db, CASE, 15_000_000)

    def state():
        return db.batch("analyst", CASE)

    def send(actor, data, name, success=True, mine=True):
        if wallets and actor != stranger:
            tx = wallets.send(actor, data)
        else:
            tx = rpc("eth_sendTransaction", [{"to": config["contract"], "from": actor,
                                          "data": data, "gas": "0x480000"}])
        result = rpc("eth_getTransactionReceipt", [tx])
        assert (result["status"] == "0x1") == success, name
        txs.append({"action": name, "accepted": success, "hash": tx, "height": int(result["blockNumber"], 16)})
        if wallets:
            txs[-1].update(sender=actor, gas=int(result["gasUsed"],16), data=data)
        if mine:
            rpc("evm_mine", [])

    def denied(action, message):
        expect_rejection(action, 409, message)
        checks.append(message)

    plan = state()["gate_plan"]
    rpc("evm_mine", [])
    denied(lambda: db.ballot(REVIEWERS[0], CASE, {"candidate": BASELINE, "reason": "Early attempt"}),
           "Lock the correct shortlist")
    send(a, plan["lock"], "lock")
    send(a, plan["lock"], "duplicate lock", False)
    submit_ballots(db, CASE)
    db.tally_batch("analyst", CASE)
    initial = authorise(db, "audit1", "correct", BASELINE, "Original file lacks a contract.", "ORIGINAL")
    first = state()["gate_plan"]
    register = lambda: release(db, initial["seq"])
    denied(register, missing)
    send(stranger, first["propose"], "untrusted proposer", False)
    send(a, first["propose"].replace(first["choice"], "f"*64), "ineligible choice", False)
    send(a, first["propose"], "propose original")
    if wallets:
        assert wallets.request(a, {"data": first["confirm"]}) is False
        checks.append("Submitter refused final-confirmation selector")
        send(b, first["confirm"], "confirmation before review", False)
        send(stranger, first["attest"], "untrusted reviewer", False)
        send(checker, first["attest"].replace(first["digest"], "e"*64), "wrong review digest", False)
        send(checker, first["attest"], "review original")
        send(checker, first["attest"], "duplicate review", False)
    else:
        send(a, first["confirm"], "self-confirmation", False)
    send(b, first["confirm"].replace(first["digest"], "e"*64), "wrong evidence", False)
    denied(register, missing)
    send(b, first["confirm"], "confirm original", mine=False)
    denied(register, missing)
    rpc("evm_mine", [])
    register()
    if wallets:
        send(b, first["confirm"], "duplicate confirmation", False)
    topic = "seasonal receipts"
    proposal = db.propose_revision("analyst", CASE, {
        "kind": "decision", "candidate": EXCEPTION, "base": state()["revision_head"], "topic": topic,
        "reason": "The signed seasonal contract was absent from the original score.",
        "reference": "SUPPLEMENT-7", "file_sha256": sha("synthetic contract 7")})
    audit = db.review_revision("audit2", CASE, {"approve": True, "proposal": proposal["seq"],
        "reason": "Verified with the buyer and reconciled receipt dates.", "reference": "AUDIT-7"})
    apply = lambda: db.register_revision("analyst", CASE, {**state()["oversight"]["proof"], "authorisation": audit["seq"], "reference": "AMEND-1"})
    denied(apply, "Public rule review")
    assert "propose" not in state()["gate_plan"] and state()["effective"]["candidate"] == BASELINE
    training_hearing(db,CASE)
    denied(apply, missing)
    new = state()["gate_plan"]
    send(a, new["propose"], "propose correction")
    if wallets:
        send(b, new["confirm"], "previous review cannot carry over", False)
        send(checker, first["attest"], "stale review", False)
        send(checker, new["attest"], "review correction")
    send(b, first["confirm"], "stale confirmation", False)
    send(b, new["confirm"], "confirm correction")
    apply()
    send(a, first["propose"], "replayed original", False)
    db.assess("audit3", CASE, {"reviewer": REVIEWERS[0], "finding": "supported",
                             "reason": "Independent contract check.", "reference": "AUDIT-9"})
    policy = db.propose_revision("analyst", CASE, {
        "kind": "policy", "operation":"add", "policy": "SYN-CREDIT-RANK-v2", "base": state()["revision_head"],
        "clause": "Compare verified seasonal receipts for every shortlisted applicant.",
        "topic": topic, "reason": "Apply the evidence check consistently.", "reference": "POLICY-7"})
    reviewed = db.review_revision("audit3", CASE, {"approve": True, "proposal": policy["seq"],
        "reason": "Verified the policy applies to future cases.", "reference": "REVIEW-7"})
    training_hearing(db,CASE)
    nxt = state()["gate_plan"]
    send(a, nxt["propose"], "propose policy")
    if wallets:
        send(checker, nxt["attest"], "review policy")
    send(b, nxt["confirm"], "confirm policy")
    db.register_revision("analyst", CASE, {**state()["oversight"]["proof"], "authorisation": reviewed["seq"], "reference": "RULES-2"})
    denied(lambda: open_case(db, "FUTURE", 15_000_000), "Retired policy")
    ledger, packet = db.export("audit1"), db.export_case("audit1", CASE)
    verified = verify_bundle(ledger)
    projected = replay_batch(ledger, CASE)["state"]
    assert projected["release"]["candidate"] == BASELINE and projected["effective"]["candidate"] == EXCEPTION
    assert verify_witnesses(ledger["events"], gate) == 3
    assert verify_witnesses(verify_case_packet(packet)["events"], gate) == 3
    return {"environment": "Disposable local Ganache, synthetic data only", "version": __version__,
            "pin": gate.pin, "transactions": txs, "application_blocks": checks, "checkpoint": verified,
            "original": projected["release"]["candidate"], "effective": projected["effective"]["candidate"],
            "scores": projected["tallies"]["equal"]["scores"], "case_history": projected["decision_log"],
            "historical_approvals_rechecked": 3}, ledger


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("config")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        report, ledger = exercise(Path(tmp), json.loads(args.config))
        if args.out:
            args.out.mkdir(exist_ok=True, parents=True)
            save_json(args.out / "gate-run.json", report)
            save_json(args.out / "gate-ledger.json", ledger)
        print(json.dumps(report, indent=2))

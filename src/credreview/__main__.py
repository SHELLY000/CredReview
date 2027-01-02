# SPDX-License-Identifier: MIT
from __future__ import annotations

import argparse
from getpass import getpass
import json
from pathlib import Path
import sqlite3
import sys

from .audit import replay_batch, verify_case_packet
from .core import RuleError, Store, require, verify_bundle
from .evidence import (anchor_digest, make_keys, public_key_fingerprint, read_json, rpc_client,
                       save_json, sign_checkpoint, sign_head, verify_evm, verify_signature)


def cli():
    # Windows consoles fall back to a legacy codepage (cp1252 and similar) when
    # output is captured, and the Chinese training notices then raise
    # UnicodeEncodeError before demo/serve finish printing. Pin the streams to
    # UTF-8 so the training workspace can start on any console codepage.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass  # already replaced by a capture buffer without reconfigure()
    parser = argparse.ArgumentParser(prog="credreview")
    parser.add_argument("--db", default="credreview.sqlite3", help="SQLite database path")
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="Initialize a blank operational workspace")
    init.add_argument("--admin", default="admin")
    demo = sub.add_parser("demo", help="Initialize an isolated, fictional training workspace")
    demo.add_argument("--seed", action="store_true", help="Also open two fictional cases")
    serve = sub.add_parser("serve", help="Start the authenticated loopback web server")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--cookie-secure", choices=("auto", "always", "never"), default="auto",
                       help="Secure cookie attribute policy: always, never, or auto "
                            "(Secure whenever the service is not bound to loopback)")
    serve.add_argument("--https-cookie", action="store_true",
                       help="Deprecated alias for --cookie-secure=always")
    serve.add_argument("--trusted-host", action="append", default=[])
    key = sub.add_parser("keygen", help="Create an independent auditor's Ed25519 key pair")
    key.add_argument("private")
    key.add_argument("public")
    sign = sub.add_parser("sign", help="Verify evidence and sign a checkpoint offline")
    sign.add_argument("bundle")
    sign.add_argument("private")
    sign.add_argument("out")
    sign.add_argument("--prior")
    verify = sub.add_parser("verify", help="Verify a complete evidence bundle offline")
    verify.add_argument("bundle")
    verify.add_argument("--signed")
    verify.add_argument("--public")
    verify.add_argument("--checkpoint")
    verify.add_argument("--pin", help="Pinned SHA-256 SPKI fingerprint of the witness public key")
    verify.add_argument("--allow-prefix", action="store_true",
                        help="Accept an internally consistent result without an external checkpoint")
    replay = sub.add_parser("replay", help="Reconstruct a batch from its verified event history")
    replay.add_argument("bundle")
    replay.add_argument("batch")
    replay.add_argument("--out")
    check_case = sub.add_parser("verify-case", help="Verify scoped evidence and report its witness coverage")
    check_case.add_argument("packet")
    check_case.add_argument("--out")
    witness = sub.add_parser("witness-head", help="Sign a checkpoint independently obtained from the auditor")
    witness.add_argument("checkpoint")
    witness.add_argument("private")
    witness.add_argument("out")
    for checker in (replay, check_case):
        checker.add_argument("--signed")
        checker.add_argument("--public")
        checker.add_argument("--checkpoint")
        checker.add_argument("--pin")
        checker.add_argument("--allow-prefix", action="store_true",
                            help="Accept an internally consistent result without an external checkpoint")
    anchor = sub.add_parser("anchor-digest", help="Calculate EVM calldata for an independently signed anchor")
    anchor.add_argument("signed")
    anchor.add_argument("public")
    evm = sub.add_parser("verify-evm", help="Verify a mined checkpoint transaction using a trusted RPC")
    evm.add_argument("signed")
    evm.add_argument("public")
    evm.add_argument("tx")
    evm.add_argument("--rpc", required=True)
    evm.add_argument("--chain", required=True, type=int)
    evm.add_argument("--sender", required=True)
    evm.add_argument("--confirmations", type=int, default=12)
    research = sub.add_parser("evaluate", help="Run the included replay experiments")
    research.add_argument("--out", default="reproduction-output")
    matched = sub.add_parser("experiment-3to1", help="Replay a synthetic matched 3-to-1 governance experiment")
    matched.add_argument("--out", default="three-to-one-output")
    serve.add_argument("--gate", help="Require the EVM gate described in this local configuration file")
    check_gate = sub.add_parser("verify-gate", help="Check historical gate approvals against an EVM RPC")
    check_gate.add_argument("bundle")
    check_gate.add_argument("--reconcile", action="store_true",
                             help="Match all confirmed events for supplied case keys at safe depth")
    check_gate.add_argument("--gate", required=True)
    inspect = sub.add_parser("preflight", help="Check active clauses before opening new batches")
    inspect.add_argument("bundle", help="Full ledger export (read only)")
    panel = sub.add_parser("replay-panel", help="Replay one de-identified four-person research panel")
    panel.add_argument("csv", help="UTF-8 CSV, four-panel-v1")
    panel.add_argument("--out", default="panel-output", help="new output directory")
    panel.add_argument("--first-round", type=int, default=0, help="first round included in metrics")
    delays = sub.add_parser("delay-study", help="Replay the matched synthetic feedback delays")
    delays.add_argument("--out", default="lag-output", help="new output directory")
    minutes = sub.add_parser("audit-minutes", help="Reconcile coded motions, votes and public dispositions")
    minutes.add_argument("--input", type=Path, help="directory with motions.csv and ballots.csv (bundled by default)")
    minutes.add_argument("--compare", type=Path, help="optional second transcription directory for field and ballot checks")
    minutes.add_argument("--out", type=Path, default=Path("audit-output"), help="new result directory")
    minutes.add_argument("--fail-on-mismatch", action="store_true", help="return nonzero on a conflicting tally or coding difference")
    args = parser.parse_args()
    try:
        run(args)
    except (RuleError, OSError, ValueError, sqlite3.Error, KeyError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


def reference_checkpoint(args):
    require(bool(args.signed) == bool(args.public) and not (args.signed and args.checkpoint),
            "Specify both --signed and --public, or a single --checkpoint")
    require(not getattr(args, "pin", None) or args.signed, "--pin requires --signed and --public")
    if args.signed:
        return verify_signature(read_json(args.signed), args.public, getattr(args, "pin", None))
    return read_json(args.checkpoint) if args.checkpoint else None


def run(args):
    if args.command == "audit-minutes":
        from .minutes import audit
        result = audit(args.input, args.out, args.compare)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        if args.fail_on_mismatch and result["counts"]["mismatch"]:
            raise ValueError("motion outcome mismatch, see decisions.csv")
        if args.fail_on_mismatch and result.get("comparison", {}).get("differences"):
            raise ValueError("coding differences, see differences.csv")
    elif args.command == "replay-panel":
        from .panel import replay_file
        print(json.dumps(replay_file(args.csv, args.out, args.first_round), indent=2))
    elif args.command == "delay-study":
        from .delay import experiment
        print(json.dumps(experiment(args.out), indent=2))
    elif args.command == "preflight":
        from .oversight import preflight
        report = preflight(read_json(args.bundle))
        print(json.dumps(report, ensure_ascii=False, indent=2))
        require(not any(row["conflicts"] for row in report["scopes"]),
                "Conflicting rules. Review the listed pairs before opening a new batch.")
        require(not any(row["split_required"] for row in report["scopes"]),
                "Split the listed entries by policy revision before opening a new batch.")
        require(not any(row["revision_required"] for row in report["scopes"]),
                "Replace or retire the listed legacy rules under English review before opening new batches.")
        require(not any(row["unresolved"] for row in report["scopes"]),
                "Review unresolved pairs. Restate the obligation or revise policy before opening a batch.")
    elif args.command == "init":
        password = getpass("New administrator password (12–240 characters): ")
        require(password == getpass("Repeat password: "), "Passwords differ")
        Store(args.db).bootstrap(args.admin, password)
        print("Initialized. Start the local web service with credreview serve.")
    elif args.command == "demo":
        from .research import setup_demo
        setup_demo(Store(args.db), args.seed)
    elif args.command == "verify-gate":
        from .gate import Gate, verify_witnesses
        evidence = read_json(args.bundle)
        if evidence.get("format") == "credreview-case-evidence-v1":
            events = verify_case_packet(evidence)["events"]
        else:
            verify_bundle(evidence)
            events = evidence["events"]
        count = verify_witnesses(events, Gate(read_json(args.gate)), reconcile=args.reconcile)
        print(json.dumps({"evm_registrations_checked": count, "case_confirmations_reconciled": args.reconcile, "latest_ledger_head_proven": False}))
    elif args.command == "serve":
        from .gate import Gate
        gate = Gate(read_json(args.gate)) if args.gate else None
        require(Path(args.db).is_file(), "Initialize this database with credreview init or credreview demo")
        import uvicorn
        from .web import create_app
        # SEC2-002: the Secure cookie attribute is a deployment-level decision
        # taken from the startup options and the bind address, never from the
        # request Host header (a reverse proxy can forward an arbitrary Host).
        bind_host = "127.0.0.1"
        mode = "always" if args.https_cookie else args.cookie_secure
        secure_cookie = (mode == "always" or
                         (mode == "auto" and bind_host not in ("127.0.0.1", "::1", "localhost")))
        print(f"CredReview at http://{bind_host}:{args.port}")
        print("!" * 72)
        print("演示口令仅限训练，正式影子使用必须改密。")
        print("The demo password is for training only; change it before any real shadow pilot.")
        print("!" * 72)
        uvicorn.run(create_app(args.db, secure_cookie, ["localhost", "127.0.0.1", *args.trusted_host], gate=gate),
                    host=bind_host, port=args.port, proxy_headers=False, server_header=False)
    elif args.command == "keygen":
        make_keys(args.private, args.public)
    elif args.command == "sign":
        bundle = read_json(args.bundle)
        expected = read_json(args.prior) if args.prior else None
        require(not Path(args.out).exists(), "Refusing to overwrite an existing checkpoint")
        save_json(args.out, sign_checkpoint(bundle, args.private, expected))
    elif args.command == "verify":
        point = reference_checkpoint(args)
        require(point is not None or args.allow_prefix,
                "No external checkpoint was supplied, so a truncated ledger cannot be ruled out. "
                "Provide --signed with --public (or --checkpoint), or pass --allow-prefix to accept "
                "an internally consistent prefix-only result.")
        result = verify_bundle(read_json(args.bundle), point)
        result["verification"] = ("independent_signature_and_prefix" if args.signed else
                                  "supplied_checkpoint_prefix" if point else "internal_chain_only")
        if args.public:
            result["public_key_spki_sha256"] = public_key_fingerprint(args.public)
        print(json.dumps(result, indent=2))
    elif args.command in ("replay", "verify-case"):
        point = reference_checkpoint(args)
        # 漏网2: mirror the verify guard — a truncated ledger cannot be ruled
        # out without an external checkpoint, so refuse unless explicitly allowed.
        require(point is not None or args.allow_prefix,
                "No external checkpoint was supplied, so a truncated ledger cannot be ruled out. "
                "Provide --signed with --public (or --checkpoint), or pass --allow-prefix to accept "
                "an internally consistent prefix-only result.")
        if args.command == "replay":
            output = replay_batch(read_json(args.bundle), args.batch, point)
        else:
            output = verify_case_packet(read_json(args.packet), point)
        output["verification"] = ("independent_signature_and_prefix" if args.signed else
                                  "supplied_checkpoint_prefix" if point else "internal_chain_only")
        if args.out:
            save_json(args.out, output)
        else:
            print(json.dumps(output, indent=2, ensure_ascii=False))
    elif args.command == "witness-head":
        require(not Path(args.out).exists(), "Refusing to overwrite an existing checkpoint")
        save_json(args.out, sign_head(read_json(args.checkpoint), args.private))
    elif args.command == "anchor-digest":
        print(anchor_digest(verify_signature(read_json(args.signed), args.public)))
    elif args.command == "verify-evm":
        point = verify_signature(read_json(args.signed), args.public)
        result = verify_evm(point, args.tx, args.chain, args.sender, args.confirmations, rpc_client(args.rpc))
        print(json.dumps(result, indent=2))
    elif args.command == "experiment-3to1":
        from .experiment_3to1 import run_experiment
        print(json.dumps(run_experiment(Path(args.out)), indent=2))
    elif args.command == "evaluate":
        from .research import run_experiments
        result = run_experiments(Path(args.out))
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    sys.exit(cli())

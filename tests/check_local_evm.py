# SPDX-License-Identifier: MIT
"""Optional integration check against a disposable local Ganache process.

Run: python tests/check_local_evm.py PATH_TO_GANACHE --out reproduction/evm_local.json
"""
from pathlib import Path
import argparse
import socket
import subprocess
import tempfile
import time

from credreview.core import Store, verify_bundle
from credreview.evidence import (anchor_digest, make_keys, rpc_client, save_json,
                                 sign_checkpoint, verify_evm, verify_signature)
from credreview.research import DEMO_PASSWORD, configure


def check(binary):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    process = subprocess.Popen([binary, "--wallet.deterministic", "true", "--chain.chainId", "31337",
                                "--server.port", str(port), "--logging.quiet", "true"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        call = rpc_client(f"http://127.0.0.1:{port}")
        for attempt in range(60):
            try:
                accounts = call("eth_accounts", [])
                break
            except OSError:
                if process.poll() is not None or attempt == 59:
                    raise
                time.sleep(.2)
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch)
            db = Store(base / "test.sqlite3")
            configure(db, DEMO_PASSWORD)
            bundle = db.export("audit1")
            private, public = base / "private.pem", base / "public.pem"
            make_keys(private, public)
            signed = sign_checkpoint(bundle, private)
            checkpoint = verify_signature(signed, public)
            verify_bundle(bundle, checkpoint)
            sender = accounts[0]
            tx = call("eth_sendTransaction", [{"from":sender, "to":sender, "value":"0x0",
                                               "data":anchor_digest(checkpoint), "gas":"0x10000"}])
            call("evm_mine", [])
            result = verify_evm(checkpoint, tx, 31337, sender, 2, call)
            return {"environment":"disposable local Ganache chain", "node":call("web3_clientVersion", []),
                    "checkpoint_events":checkpoint["seq"], "verification":result}
    finally:
        process.terminate()
        process.wait(timeout=10)


if __name__ == "__main__":
    import json
    parser = argparse.ArgumentParser()
    parser.add_argument("binary")
    parser.add_argument("--out")
    args = parser.parse_args()
    result = check(str(Path(args.binary).resolve()))
    if args.out:
        save_json(args.out, result)
    print(json.dumps(result, indent=2))

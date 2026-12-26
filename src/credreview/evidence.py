# SPDX-License-Identifier: MIT
"""Independent checkpoint signing and optional EVM transaction verification."""
from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from .core import RuleError, canonical, integer, require, sha, verify_bundle


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def save_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def make_keys(private_file, public_file):
    private_file, public_file = Path(private_file), Path(public_file)
    require(private_file.resolve() != public_file.resolve(), "Use two distinct filenames")
    require(not private_file.exists() and not public_file.exists(), "Refusing to replace existing keys")
    key = Ed25519PrivateKey.generate()
    private_bytes = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                      serialization.NoEncryption())
    public_bytes = key.public_key().public_bytes(serialization.Encoding.PEM,
                                                 serialization.PublicFormat.SubjectPublicKeyInfo)
    with _private_file(private_file) as handle:
        handle.write(private_bytes)
    with public_file.open("xb") as handle:
        handle.write(public_bytes)


def _private_file(path):
    import os
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    return os.fdopen(fd, "wb")


def check_point(checkpoint):
    require(isinstance(checkpoint, dict) and set(checkpoint) == {"format", "deployment", "seq", "head"} and
            checkpoint["format"] == "credreview-checkpoint-v1", "Invalid checkpoint format")
    require(isinstance(checkpoint["deployment"], str) and re.fullmatch(r"[0-9a-f]{32}", checkpoint["deployment"]),
            "Invalid checkpoint deployment")
    integer(checkpoint["seq"], "Checkpoint sequence", 0, 2**53-1)
    require(isinstance(checkpoint["head"], str) and re.fullmatch(r"[0-9a-f]{64}", checkpoint["head"]),
            "Invalid checkpoint digest")
    return checkpoint


def sign_checkpoint(bundle, private_file, expected=None):
    if expected is not None:
        check_point(expected)
    return sign_head(verify_bundle(bundle, expected), private_file)


def sign_head(checkpoint, private_file):
    check_point(checkpoint)
    key = serialization.load_pem_private_key(Path(private_file).read_bytes(), password=None)
    require(isinstance(key, Ed25519PrivateKey), "Expected an Ed25519 private key")
    signature = key.sign(canonical(checkpoint))
    return {"checkpoint": checkpoint, "signature": base64.b64encode(signature).decode("ascii")}


def spki_fingerprint(public_key):
    """SHA-256 of the DER SubjectPublicKeyInfo encoding (out-of-band identity)."""
    der = public_key.public_bytes(serialization.Encoding.DER,
                                  serialization.PublicFormat.SubjectPublicKeyInfo)
    return hashlib.sha256(der).hexdigest()


def public_key_fingerprint(public_file):
    public_key = serialization.load_pem_public_key(Path(public_file).read_bytes())
    require(isinstance(public_key, Ed25519PublicKey), "Expected an Ed25519 public key")
    return spki_fingerprint(public_key)


def verify_signature(checkpoint, public_file, pin=None):
    require(isinstance(checkpoint, dict) and set(checkpoint) == {"checkpoint", "signature"},
            "Invalid signed checkpoint format")
    signed = check_point(checkpoint["checkpoint"])
    public_key = serialization.load_pem_public_key(Path(public_file).read_bytes())
    require(isinstance(public_key, Ed25519PublicKey), "Expected an Ed25519 public key")
    fingerprint = spki_fingerprint(public_key)
    if pin is not None:
        expected = re.sub(r"[^0-9a-fA-F]", "", str(pin)).lower()
        require(len(expected) == 64 and expected == fingerprint,
                "Public key SPKI fingerprint does not match --pin")
    try:
        signature = base64.b64decode(checkpoint["signature"], validate=True)
        public_key.verify(signature, canonical(signed))
    except (InvalidSignature, TypeError, ValueError) as error:
        raise RuleError("Independent Ed25519 signature did not verify") from error
    return signed


def anchor_digest(checkpoint):
    return "0x" + sha({"domain": "credreview-evm-anchor-v1", "checkpoint": check_point(checkpoint)})


def hex_uint(value):
    require(isinstance(value, str) and re.fullmatch(r"0x[0-9a-f]+", value.lower()), "Invalid RPC quantity")
    return int(value, 16)


def rpc_client(url):
    parsed = urlsplit(url)
    require((parsed.scheme == "https" or
             parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}) and
            bool(parsed.hostname), "Use HTTPS or an explicitly local HTTP RPC")
    def call(method, params):
        request = Request(url, data=canonical({"jsonrpc": "2.0", "id": 1,
                                               "method": method, "params": params}),
                          headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=20) as response:
            data = json.loads(response.read(2_000_000))
        require(isinstance(data, dict) and data.get("id") == 1 and
                "result" in data and "error" not in data, "RPC response did not contain a usable result")
        return data["result"]
    return call


def verify_evm(checkpoint, tx_hash, expected_chain, trusted_sender, minimum, call):
    """Verify an external signer’s mined self-transaction with the digest as calldata."""
    require(isinstance(tx_hash, str) and re.fullmatch(r"0x[0-9a-fA-F]{64}", tx_hash), "Invalid transaction hash")
    require(isinstance(trusted_sender, str) and re.fullmatch(r"0x[0-9a-fA-F]{40}", trusted_sender),
            "A trusted EVM signer address is required")
    sender, tx_hash = trusted_sender.lower(), tx_hash.lower()
    integer(minimum, "Minimum confirmations", 1, 100000)
    observed_chain = hex_uint(call("eth_chainId", []))
    require(expected_chain == observed_chain, "RPC chain ID differs from the expected chain")
    tx = call("eth_getTransactionByHash", [tx_hash])
    receipt = call("eth_getTransactionReceipt", [tx_hash])
    require(isinstance(tx, dict) and isinstance(receipt, dict), "Transaction is missing or pending")
    require(str(tx.get("hash", "")).lower() == tx_hash and
            str(receipt.get("transactionHash", "")).lower() == tx_hash, "RPC supplied another transaction")
    block_hash = str(receipt.get("blockHash", "")).lower()
    require(bool(re.fullmatch(r"0x[0-9a-f]{64}", block_hash)) and
            str(tx.get("blockHash", "")).lower() == block_hash and
            tx.get("blockNumber") == receipt.get("blockNumber"), "Transaction and receipt disagree")
    require(str(tx.get("from", "")).lower() == sender and
            str(tx.get("to", "")).lower() == sender and hex_uint(tx.get("value")) == 0,
            "Expected a zero-value self-transaction from the trusted signer")
    require(str(tx.get("input", "")).lower() == anchor_digest(checkpoint), "Anchor calldata differs")
    require(hex_uint(receipt.get("status")) == 1, "Transaction failed")
    block_number = hex_uint(receipt.get("blockNumber"))
    block = call("eth_getBlockByNumber", [receipt["blockNumber"], False])
    # RPCs may return transaction hashes (full=false) or full transaction
    # objects (full=true or implementation variation). Accept both forms.
    def tx_id(item):
        return str(item.get("hash", item) if isinstance(item, dict) else item).lower()
    require(isinstance(block, dict) and str(block.get("hash", "")).lower() == block_hash and
            isinstance(block.get("transactions"), list) and tx_hash in
            [tx_id(item) for item in block["transactions"]], "Anchor is not in the current canonical block")
    confirmations = hex_uint(call("eth_blockNumber", [])) - block_number + 1
    require(confirmations >= minimum, "Anchor has too few confirmations")
    return {"chain": observed_chain, "hash": tx_hash, "block": block_number,
            "confirmations": confirmations, "sender": sender, "digest": anchor_digest(checkpoint)}

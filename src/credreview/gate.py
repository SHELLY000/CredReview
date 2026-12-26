# SPDX-License-Identifier: MIT
"""Read-only EVM client. A wallet holds the keys and submits the two approvals."""
from __future__ import annotations

import hashlib
import re
from .core import RuleError, admissible, integer, require, sha
from .evidence import hex_uint, rpc_client


def word(n):
    return f"{n:064x}"


def pin(config):
    """Freeze the trust root, never the RPC endpoint (it may contain credentials)."""
    require(isinstance(config, dict), "Invalid EVM configuration")
    result = {"chain": integer(config.get("chain"), "Chain", 1, 2**53-1),
              "depth": integer(config.get("depth"), "Confirmation depth", 1, 100000)}
    for field in ("contract", "runtime_sha256"):
        pattern = r"0x[0-9a-f]{40}" if field == "contract" else r"[0-9a-f]{64}"
        value = config.get(field)
        require(isinstance(value, str) and re.fullmatch(pattern, value.lower()), "Invalid EVM " + field)
        result[field] = value.lower()
    return result


def instructions(opened, authority=None):
    """Derive ABI calls from persisted data. Send no case identifiers or reasons."""
    b = opened["payload"]
    secret = b["scope_token"]
    key = sha(["credreview-evm-case-v1", opened["deployment"], secret])
    opening = opened["hash"]

    def option(candidate):
        return sha(["credreview-evm-choice-v1", secret, candidate])

    options = [option(r["id"]) for r in b["candidates"] if admissible(b, r["id"])]
    options += [option(None), option({"policy": True})]
    packed = "".join(options)
    out = {"key": key, "opening": hashlib.sha256(bytes.fromhex(opening + packed)).hexdigest(),
           "lock": "0x325ebc11" + key + opening + word(96) + word(len(options)) + packed}
    if authority:
        revision = word(authority["seq"])
        digest = authority["hash"]
        choice = option({"policy": True} if authority["payload"].get("kind") == "policy"
                        else authority["payload"]["candidate"])
        out.update(seq=authority["seq"], choice=choice, digest=digest,
                   propose="0xc22c9af8" + key + revision + choice + digest,
                   confirm="0xaca936c9" + key + revision + digest)
    return out


def check_proof(plan, proof):
    require(isinstance(proof, dict) and set(proof) == {"digest", "block", "block_hash", "confirmed_at"}
            and proof["digest"] == plan["digest"] and isinstance(proof["block_hash"], str)
            and re.fullmatch(r"0x[0-9a-f]{64}", proof["block_hash"]), "Missing or mismatched EVM evidence")
    integer(proof["block"], "Witness block", 1, 2**53-1)
    integer(proof["confirmed_at"], "Confirmation block", 1, proof["block"])


class Gate:
    def __init__(self, config):
        self.pin = pin(config)
        require(isinstance(config.get("rpc"), str), "EVM RPC address required")
        self.call = rpc_client(config["rpc"])

    def verify(self, plan, historical=None):
        try:
            return self._verify(plan, historical)
        except RuleError:
            raise
        except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError) as error:
            raise RuleError("EVM witness unavailable or malformed. No registration made.", 503) from error

    def _verify(self, plan, historical):
        require(hex_uint(self.call("eth_chainId", [])) == self.pin["chain"], "Unexpected EVM chain", 409)
        tip = hex_uint(self.call("eth_blockNumber", []))
        safe = tip - self.pin["depth"] + 1
        height = historical["block"] if historical else safe
        require(0 < height <= safe, "Not enough EVM confirmations", 409)
        target = self.pin["contract"]

        def block_hash():
            block = self.call("eth_getBlockByNumber", [hex(height), False])
            require(block and hex_uint(block["number"]) == height, "Missing EVM block", 409)
            return block["hash"].lower()

        marker = block_hash()
        for tag in ([hex(height)] if historical else [hex(height), "latest"]):
            code = self.call("eth_getCode", [target, tag])
            require(isinstance(code, str) and code.startswith("0x") and len(code) > 2 and
                    hashlib.sha256(bytes.fromhex(code[2:])).hexdigest() == self.pin["runtime_sha256"],
                    "ReviewGate bytecode mismatch", 409)
            value = self.call("eth_call", [{"to": target, "data": "0x75b03455" + plan["key"]}, tag])
            require(isinstance(value, str) and re.fullmatch(r"0x[0-9a-fA-F]{320}", value),
                    "Invalid ReviewGate state", 409)
            words = [value[i:i+64].lower() for i in range(2, len(value), 64)]
            require(words[0] == plan["opening"], "Lock the correct shortlist on chain first", 409)
            if "digest" in plan:
                require(words[1:4] == [word(plan["seq"]), plan["choice"], plan["digest"]] and
                        0 < int(words[4], 16) <= height, "Current decision needs both EVM approvals", 409)
        require(marker == block_hash(), "Witness block changed. Retry.", 409)
        if "digest" not in plan:
            return
        proof = {"block": height, "block_hash": marker, "confirmed_at": int(words[4], 16),
                 "digest": plan["digest"]}
        check_proof(plan, proof)
        require(historical is None or proof == historical, "Historical EVM proof differs", 409)
        return proof


def verify_witnesses(events, gate):
    """Verify all registrations from an already validated full or scoped export."""
    opened, records, count = {}, {}, 0
    for e in events:
        records[e["seq"]] = e
        if e["type"] == "batch_opened":
            opened[e["batch"]] = e
        if e["type"] in ("released", "revision_registered"):
            start = opened[e["batch"]]
            require(start["payload"].get("gate") == gate.pin, "Registration outside the pinned gate")
            plan = instructions(start, records[e["payload"].get("mandate",e["payload"]["authorisation"])])
            gate.verify(plan, e["payload"]["witness"])
            count += 1
    require(count, "No EVM registrations to check")
    return count

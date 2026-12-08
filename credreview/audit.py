"""Scoped evidence and historical recalculation without exposing other ballots."""
from __future__ import annotations

import re

from .core import (EVENT_FIELDS, GENESIS, HISTORY_EVENTS, OPAQUE_HEADER, SCOPED_METHOD,
                   WEIGHT_FORMULA, event_digest, identifier, integer, project, reliability,
                   reliability_legacy, require, scope_mark, sha, tally, validate_transitions,
                   verify_bundle)

CASE_FORMAT = "credreview-case-evidence-v1"


def is_digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def build_case_packet(events, batch_id):
    """Reveal one batch and opaque headers for the remainder of the version-2 chain."""
    selected = [event for event in events if event["batch"] == batch_id]
    start = selected[0]
    token = start["payload"].get("scope_token")
    require(start["v"] == 2 and is_digest(token),
            "Legacy cases require the full-ledger export path", 409)
    prefix = [event for event in events if event["v"] == 1]
    end = events[-1]
    items = []
    for event in events[len(prefix):]:
        header = {key: event[key] for key in OPAQUE_HEADER}
        if event["batch"] == batch_id:
            items.append({**header, "event": event})
        else:
            items.append(header)
    return {
        "format": CASE_FORMAT, "deployment": start["deployment"], "batch": batch_id,
        "scope_token": token, "legacy_prefix": {
            "seq": len(prefix), "head": prefix[-1]["hash"] if prefix else GENESIS,
        },
        "entries": items,
        "checkpoint": {"format": "credreview-checkpoint-v1", "deployment": end["deployment"],
                       "seq": end["seq"], "head": end["hash"]},
    }


def verify_case_packet(packet, trusted_checkpoint=None):
    require(isinstance(packet, dict) and packet.get("format") == CASE_FORMAT, "Unknown case evidence format")
    batch = identifier(packet.get("batch"), "batch ID")
    token, deployment = packet.get("scope_token"), packet.get("deployment")
    require(is_digest(token) and isinstance(deployment, str) and
            re.fullmatch(r"[0-9a-f]{32}", deployment), "Malformed case identity")
    prefix, entries = packet.get("legacy_prefix"), packet.get("entries")
    require(isinstance(prefix, dict) and is_digest(prefix.get("head")) and
            isinstance(entries, list) and entries, "Malformed case evidence path")
    seq = integer(prefix.get("seq"), "Legacy prefix", 0, 2**53-1)
    previous = prefix["head"]
    require(seq > 0 or previous == GENESIS, "Invalid genesis")
    revealed = []
    checkpoint_matched = False
    if trusted_checkpoint is not None:
        require(isinstance(trusted_checkpoint, dict) and
                trusted_checkpoint.get("format") == "credreview-checkpoint-v1" and
                trusted_checkpoint.get("deployment") == deployment and
                is_digest(trusted_checkpoint.get("head")), "Checkpoint belongs to another deployment")
        integer(trusted_checkpoint.get("seq"), "Trusted checkpoint", seq+1, seq+len(entries))
    for item in entries:
        seq += 1
        require(isinstance(item, dict) and set(item) in (set(OPAQUE_HEADER), set(OPAQUE_HEADER) | {"event"}),
                f"Malformed case evidence header {seq}")
        header = {key: item[key] for key in OPAQUE_HEADER}
        require(item["v"] == 2 and item["seq"] == seq and item["deployment"] == deployment and
                item["prev"] == previous and is_digest(item["scope"]) and is_digest(item["commitment"]),
                f"Broken case evidence path at {seq}")
        digest = sha(header)
        if trusted_checkpoint is not None and seq == trusted_checkpoint["seq"]:
            require(digest == trusted_checkpoint["head"], "Case evidence does not match the trusted checkpoint")
            checkpoint_matched = True
        if item["scope"] == scope_mark(token, seq):
            event = item.get("event")
            require(isinstance(event, dict) and set(event) == EVENT_FIELDS | {"scope", "commitment", "hash"}
                    and event["batch"] == batch and all(event[key] == header[key] for key in OPAQUE_HEADER)
                    and event["hash"] == digest and event_digest(event) == digest,
                    f"Missing or invalid case event {seq}")
            revealed.append(event)
        else:
            require("event" not in item, f"Unexpected foreign event {seq}")
        previous = digest
    point = {"format": "credreview-checkpoint-v1", "deployment": deployment, "seq": seq, "head": previous}
    require(packet.get("checkpoint") == point, "Case checkpoint differs from the computed head")
    require(not trusted_checkpoint or checkpoint_matched, "Trusted checkpoint is outside the evidence path")
    state = project(revealed)
    validate_transitions(revealed)
    require(state.get("scope_token") == token and state["phase"] in ("released", "cancelled"),
            "Packet does not disclose a closed scoped case")
    return {"checkpoint": point, "events": revealed, "state": state,
            "trusted_through": trusted_checkpoint["seq"] if trusted_checkpoint else None,
            "all_disclosed_events_witnessed": bool(trusted_checkpoint and
                                                    revealed[-1]["seq"] <= trusted_checkpoint["seq"])}


def replay_batch(bundle, batch_id, checkpoint=None):
    """Verify complete evidence and independently recalculate new-method snapshots."""
    head = verify_bundle(bundle, checkpoint)
    events = [event for event in bundle["events"] if event["batch"] == batch_id]
    state = project(events)
    opened = events[0]
    recalculated = state["method"] == SCOPED_METHOD
    if recalculated:
        history = [event for event in bundle["events"][:opened["seq"]-1]
                   if event["type"] in HISTORY_EVENTS]
        weights = {name: reliability(history, state["domain"], name, state["data_class"])
                   for name in state["reviewers"]}
        recorded = state["weights"]
        if state.get("weight_formula") == WEIGHT_FORMULA:
            # Snapshots written under a declared formula version compare strictly.
            require(recorded == weights,
                    "Recorded weights differ from the reconstructed opening snapshot")
        else:
            # COR2-001: snapshots without a formula marker predate the current
            # semantics and may follow either the present rule or the pre-COR-003
            # rule (indeterminate findings excluded from n and the numerator).
            legacy = {name: reliability_legacy(history, state["domain"], name, state["data_class"])
                      for name in state["reviewers"]}
            require(recorded == weights or recorded == legacy,
                    "Recorded weights differ from the reconstructed opening snapshot")
    actual = state["tallies"]
    if actual:
        require(actual["equal"] == tally(state["votes"]) and
                actual["adaptive"] == tally(state["votes"], state["weights"]),
                "Stored and reconstructed tally differ")
        require(actual["proposed"] == actual[state["mode"]]["candidate"],
                "Recommendation differs from its frozen aggregation rule")
    validate_transitions(events)
    return {"validated_log_head": head, "state": state, "batch_events": events,
            "opening_weights_recalculated": recalculated, "tallies_recalculated": bool(actual),
            "trusted_through": checkpoint["seq"] if checkpoint else None}

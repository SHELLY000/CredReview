# SPDX-License-Identifier: MIT
"""Payment observations are reports about a registration, never assessment points."""
from datetime import date, datetime, timedelta, timezone
import os
from secrets import token_hex

from .core import PAYMENT_CODES, description, identifier, integer, require


ZONES = {"UTC": timezone.utc, "UTC+08:00": timezone(timedelta(hours=8))}


def configured_zone():
    """Pin the deployment setting at opening. A form cannot change it."""
    zone = os.environ.get("CREDREVIEW_OBSERVATION_ZONE", "UTC+08:00")
    require(zone in ZONES, "CREDREVIEW_OBSERVATION_ZONE must be UTC or UTC+08:00")
    return zone


def batch_zone(opening):
    if opening.get("public_review", 0) < 13:
        return "UTC"
    zone = opening.get("observation_zone")
    require(isinstance(zone, str) and zone in ZONES, "Invalid batch observation zone")
    return zone


def day_at(instant, zone):
    return instant.astimezone(ZONES[zone]).date()


def key(item):
    return (item.get("decision"), item["candidate"], item["observed_on"],
            item["reference"].strip().casefold())


def apply_observation(rows, event):
    """Derive current, corroborating and historical rows without editing any event."""
    item = {**event["payload"], "actor": event["actor"], "seq": event["seq"]}
    item["current"] = "corroborates" not in item
    if item["current"]:
        for row in rows:
            if (row["current"] or row.get("unresolved")) and key(row) == key(item):
                if "supersedes" in item:
                    row.update(current=False, replaced_by=item["seq"])
                else:
                    # Legacy duplicates cannot safely be resolved by event order.
                    row["unresolved"] = item["unresolved"] = True
                    row["current"] = item["current"] = False
    rows.append(item)


def prepare(state, actor, data, today, *, zone="UTC"):
    """Return (new payload, None) or (None, original sequence) under the write lock."""
    status = data.get("status")
    require(isinstance(status, str) and status in PAYMENT_CODES, "Unknown outcome")
    day = description(data.get("observed_on"), "date", minimum=10, maximum=10)
    try:
        parsed = date.fromisoformat(day)
    except ValueError:
        parsed = None
    require(parsed is not None and str(parsed) == day, "Invalid outcome date. Use YYYY-MM-DD.")
    require(parsed <= today, f"Invalid outcome date. Latest allowed date is {today} "
            f"({zone}).")
    require(type(data.get("decision")) is int and isinstance(data.get("candidate"), str),
            "Decision changed or missing. Refresh and check the applicant.", 409)
    ref = description(data.get("reference"), "outcome reference", maximum=400)
    request = identifier(data["request_id"], "request ID") if "request_id" in data else token_hex(16)
    payload = dict(request_id=request, candidate=data["candidate"], decision=data["decision"],
                   status=status, observed_on=day, reference=ref)
    target = data.get("supersedes")
    if target is not None:
        payload["supersedes"] = integer(target, "Observation", 1, 2**53-1)
        payload["reason"] = description(data.get("reason"), "correction reason", minimum=5)
    rows = state["outcomes"]
    for row in rows:
        if row["actor"] == actor and row.get("request_id") == request:
            original = {k: row[k] for k in ("candidate", "decision", "observed_on", "reference",
                                             "status", "request_id", "supersedes", "reason") if k in row}
            require(payload == original, "Request ID already used for a different observation.", 409)
            return None, row["seq"]

    current = state.get("effective", {})
    require(state["phase"] == "released" and current.get("candidate") is not None,
            "Observations require a released candidate", 409)
    require(payload["decision"] == current["seq"] and payload["candidate"] == current["candidate"],
            "Decision changed or missing. Refresh and check the applicant before resubmitting.", 409)
    matches = [r for r in rows if (r["current"] or r.get("unresolved")) and key(r) == key(payload)]
    require(len(matches) <= 1, "Legacy observation conflict. Reconcile the source documents.", 409)
    active = matches[0] if matches else None
    if target is not None:
        require(active and target == active["seq"], "Observation changed. Refresh and review the entry.", 409)
        require(active["status"] != status, "Observation status is unchanged.", 409)
    elif active:
        require(active["status"] == status,
                "Conflicting observation. Correct the current entry or identify a distinct source.", 409)
        for row in rows:
            if row["actor"] == actor and (row is active or row.get("corroborates") == active["seq"]):
                return None, row["seq"]
        payload["corroborates"] = active["seq"]
    return payload, None


def validate_observation(state, event, opening):
    data = event["payload"]
    require("request_id" in data, "Missing observation request ID")
    stamp = datetime.fromisoformat(event["timestamp"])
    # Archived batches used the date component of the recorded UTC timestamp.
    limit = (day_at(stamp, batch_zone(opening)) if opening.get("public_review", 0) >= 13
             else stamp.date())
    expected, prior = prepare(state, event["actor"], data, limit, zone=batch_zone(opening))
    require(prior is None and data == expected, "Duplicate or inconsistent observation event")

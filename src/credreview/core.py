# SPDX-License-Identifier: MIT
"""Transactional operations and deterministic projections for CredReview."""
from __future__ import annotations

import base64
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
import sqlite3
import time
import unicodedata
import uuid

ROLES = {"supervisor", "admin", "analyst", "reviewer", "auditor"}
GENESIS = "0" * 64
EVENT_FIELDS = {
    "v", "seq", "deployment", "timestamp", "nonce", "actor",
    "type", "batch", "payload", "prev",
}
IDENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,47}\Z")
MAX_MONEY = 10**14
MAX_CANDIDATES = 200
MAX_REVIEWERS = 15
PAYMENT_CODES = {"performing", "late", "default", "unknown"}
DATA_CLASSES = ("internal-pseudonymous", "public-historical", "synthetic")
SCOPED_METHOD = "slot-1-v2"
WEIGHT_FORMULA = "merit-v3"
ZERO_SCORED_WEIGHT_FORMULA = "merit-v2"
LEGACY_WEIGHT_FORMULA = "merit-v1"
OPAQUE_HEADER = ("v", "seq", "deployment", "prev", "scope", "commitment")
INTEGRITY_EVENTS = ("integrity_proposed", "integrity_confirmed",
                    "integrity_restore_proposed", "integrity_restored")
HISTORY_EVENTS = ("batch_opened", "assessed", "integrity_confirmed", "integrity_restored")
MERIT_POINTS = {"supported": 100, "minor_error": 70, "material_error": 0}
REVISION_TYPES = ("revision_proposed", "revision_reviewed", "revision_registered",
                  "revision_withdrawn", "revision_close_requested", "revision_close_decided")
SESSION_SECONDS = 8 * 3600


class RuleError(ValueError):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def require(condition, message, status=400):
    if not condition:
        raise RuleError(message, status)


def identifier(value, label="ID"):
    require(isinstance(value, str) and IDENT.fullmatch(value), f"Invalid {label}")
    return value


def description(value, label="reason", minimum=1, maximum=2000):
    require(isinstance(value, str) and minimum <= len(value.strip()) <= maximum,
            f"{label} must contain {minimum}–{maximum} characters")
    cleaned = value.strip()
    # A run of zero-width or format characters is not a substantive reason.
    require(any(not unicodedata.category(ch).startswith("C") for ch in cleaned),
            f"{label} must contain visible characters")
    return cleaned


def integer(value, label, minimum, maximum):
    require(type(value) is int and minimum <= value <= maximum,
            f"{label} must be an integer in [{minimum}, {maximum}]")
    return value


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def sha(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def scope_mark(token, sequence):
    return sha(["credreview-case-scope-v1", token, sequence])


def event_body(event):
    return {key: event[key] for key in EVENT_FIELDS if key not in {"v", "seq", "deployment", "prev"}}


def event_digest(event):
    if event["v"] == 1:
        return sha({key: event[key] for key in EVENT_FIELDS})
    require(event["commitment"] == sha(event_body(event)), f"Digest mismatch at event {event['seq']}")
    return sha({key: event[key] for key in OPAQUE_HEADER})


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def hash_password(password, salt=None):
    require(isinstance(password, str) and 12 <= len(password) <= 240,
            "Password must contain 12–240 characters")
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1)
    return base64.b64encode(salt + digest).decode("ascii")


def password_matches(password, encoded):
    if not isinstance(password, str) or not 12 <= len(password) <= 240:
        return False
    try:
        salt = base64.b64decode(encoded, validate=True)[:16]
        return hmac.compare_digest(hash_password(password, salt), encoded)
    except (ValueError, TypeError):
        return False


def token_key(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def normalize_candidates(rows):
    require(isinstance(rows, list) and 2 <= len(rows) <= MAX_CANDIDATES,
            "A batch requires 2–200 candidate rows")
    normalized = []
    for row in rows:
        require(isinstance(row, dict), "Candidate must be an object")
        candidate = {
            "id": identifier(row.get("id"), "candidate ID"),
            "score": integer(row.get("score"), "Score", 0, 10000),
            "amount_minor": integer(row.get("amount_minor"), "Amount", 1, MAX_MONEY),
            "eligible": row.get("eligible"),
            "source": description(row.get("source"), "source reference", maximum=400),
        }
        require(type(candidate["eligible"]) is bool, "Eligibility must be true or false")
        normalized.append(candidate)
    require(len({row["id"] for row in normalized}) == len(normalized),
            "Candidate IDs must be unique")
    return sorted(normalized, key=lambda row: (-row["score"], row["id"]))


def admissible(batch, candidate):
    return any(row["id"] == candidate and row["eligible"] and
               row["amount_minor"] <= batch["budget_minor"]
               for row in batch["candidates"])


def tally(votes, weights=None):
    counts = Counter()
    for user, vote in votes.items():
        if vote["candidate"] is not None:
            counts[vote["candidate"]] += (
                Fraction(1) if weights is None else Fraction(weights[user]["effective"])
            )
    scores = {key: str(Fraction(value)) for key, value in sorted(counts.items())}
    best = max(counts.values(), default=0)
    leaders = sorted(key for key, value in counts.items() if value == best)
    return {"candidate": leaders[0] if len(leaders) == 1 else None,
            "leaders": leaders, "scores": scores}


TALLY_RULE = "all-responses-valid-votes-v1"


def response_names(state):
    names = set(state["votes"])
    if state.get("tally_rule") == TALLY_RULE:
        names.update(attempt["actor"] for attempt in state["rejected_attempts"])
    return names


def decision_tally(state):
    """Seal all responses, counting only each member's latest accepted ballot."""
    require(response_names(state) == set(state["reviewers"]),
            "Every reviewer must vote or recuse or have a recorded hard-limit rejection", 409)
    flat = tally(state["votes"])
    adaptive = tally(state["votes"], state["weights"])
    mode = state["mode"]
    selected = adaptive if mode == "adaptive" else flat
    result = {"equal": flat, "adaptive": adaptive, "mode": mode, "proposed": selected["candidate"]}
    if state.get("tally_rule") != TALLY_RULE:
        require(sum(v["candidate"] is not None for v in state["votes"].values()) >= 2, "Legacy batch requires two votes", 409)
    elif not flat["scores"]:
        # The score ranking can guide review without creating any votes.
        eligible = [c for c in state["candidates"] if c["eligible"] and c["amount_minor"] <= state["budget_minor"]]
        require(eligible, "No eligible baseline")
        best = max(c["score"] for c in eligible)
        leaders = [c["id"] for c in eligible if c["score"] == best]
        require(state["baseline"] == leaders, "Inconsistent baseline ranking")
        result["basis"] = "baseline"
        result["proposed"] = leaders[0] if len(leaders) == 1 else None
    return result


def pending_legacy_restrictions(events):
    """Project pre-scope restrictions still requiring a migration decision."""
    proposals = {}
    pending = {}
    for event in events:
        payload = event["payload"]
        match event["type"]:
            case "integrity_proposed":
                proposals[event["seq"]] = event
            case "integrity_confirmed":
                if payload.get("data_class") is None:
                    # COR2-002: an orphan confirmation must surface as a clear
                    # rule violation, never as a bare KeyError.
                    original = proposals.get(payload.get("proposal"))
                    require(original is not None,
                            "Integrity confirmation references a missing proposal")
                    pending[payload["proposal"]] = original
                elif payload.get("legacy_proposal") is not None:
                    pending.pop(payload["legacy_proposal"], None)
            case "integrity_restored":
                pending.pop(payload.get("proposal"), None)
    return pending


def reliability(events, domain, user, data_class=None, *, formula=WEIGHT_FORMULA):
    """Latest decisive finding per ballot, plus a separate integrity restriction."""
    require(formula in (WEIGHT_FORMULA, ZERO_SCORED_WEIGHT_FORMULA, LEGACY_WEIGHT_FORMULA),
            "Unknown opening weight formula")
    points = {}
    open_restrictions = {}
    batch_classes = {}
    for event in events:
        payload = event["payload"]
        if event["type"] == "batch_opened":
            batch_classes[event["batch"]] = payload.get("data_class")
            continue
        event_class = payload.get("data_class", batch_classes.get(event["batch"]))
        if data_class is not None and event_class != data_class:
            continue
        if payload.get("domain") != domain or payload.get("reviewer") != user:
            continue
        if event["type"] == "assessed":
            finding = payload["finding"]
            if finding in MERIT_POINTS:
                points[event["batch"]] = MERIT_POINTS[finding]
            elif formula == ZERO_SCORED_WEIGHT_FORMULA:
                points[event["batch"]] = MERIT_POINTS["material_error"]
            elif formula == WEIGHT_FORMULA:
                # A confirmed indeterminate revision supersedes any earlier grade.
                points.pop(event["batch"], None)
        elif event["type"] == "integrity_confirmed":
            open_restrictions[payload["proposal"]] = True
        elif event["type"] == "integrity_restored":
            open_restrictions.pop(payload["proposal"], None)
    grades = list(points.values())
    n = len(grades)
    weight = Fraction(1) + Fraction(sum(grades) - 50*n, 200*(n+8))
    restricted = bool(open_restrictions)
    return {"n": n, "mean": str(Fraction(sum(grades), n)) if n else None, "weight": str(weight),
            "effective": str(min(weight, Fraction(3, 4)) if restricted else weight),
            "restricted": restricted}


def reliability_legacy(events, domain, user, data_class=None):
    """Reconstruct the original weight rule, which skipped uncertainty events."""
    return reliability(events, domain, user, data_class, formula=LEGACY_WEIGHT_FORMULA)


def project(events):
    require(bool(events) and events[0]["type"] == "batch_opened", "Batch not found", 404)
    state = {**events[0]["payload"], "id": events[0]["batch"], "opened_at": events[0]["timestamp"],
             "phase": "voting", "votes": {}, "votes_history": {}, "tallies": None,
             "authorisation": None, "release": None, "assessments": {}, "pending_assessments": {}, "outcomes": []}
    state.update(revisions=[], rejected_attempts=[], decision_log=[], assessment_actors=[])
    for event in events[1:]:
        event_type, data, actor = event["type"], event["payload"], event["actor"]
        if event_type in ("authorised", "challenge", "released") + REVISION_TYPES:
            state["decision_log"].append({"event": event_type, "seq": event["seq"],
                                          "actor": actor, "time": event["timestamp"], **data})
        if event_type in ("assessment_proposed", "assessment_dismissed", "assessed"):
            if actor not in state["assessment_actors"]:
                state["assessment_actors"].append(actor)
        if event_type == "ballot_rejected":
            state["rejected_attempts"].append({"actor": actor, "seq": event["seq"], **data})
        elif event_type == "ballot":
            vote = {**data, "seq": event["seq"], "time": event["timestamp"]}
            state["votes"][actor] = vote
            state["votes_history"].setdefault(actor, []).append(vote)
        elif event_type == "cancelled":
            state["phase"] = "cancelled"
            state["cancellation"] = {"actor": actor, **data}
        elif event_type == "tallied":
            state["phase"] = "review"
            state["tallies"] = data
        elif event_type == "authorised":
            state["phase"] = "authorised"
            state["authorisation"] = {"actor": actor, "seq": event["seq"], **data}
            # 漏-001: a fresh authorisation retires the earlier challenge in the
            # projection only; the challenge event itself stays in the ledger.
            state.pop("challenge", None)
        elif event_type == "challenge":
            state["phase"] = "review"
            state["challenge"] = {"previous": state["authorisation"], "actor": actor, **data}
            state["authorisation"] = None
        elif event_type == "released":
            state["phase"] = "released"
            state["release"] = {"actor": actor, **data}
            state["revision_head"] = event["seq"]
            state["effective"] = {**state["release"], "seq": event["seq"],
                                  "auditor": state["authorisation"]["actor"],
                                  "topic": state["authorisation"].get("topic")}
        elif event_type in REVISION_TYPES:
            from .governance import apply_revision
            apply_revision(state, event)
        elif event_type in ("rule_published","rule_opinion"):
            from .oversight import project_notice
            project_notice(state,event)
        elif event_type == "assessment_proposed":
            state["pending_assessments"][data["reviewer"]] = {
                **data, "actor": actor, "seq": event["seq"],
            }
        elif event_type == "assessment_dismissed":
            state["pending_assessments"].pop(data["reviewer"], None)
        elif event_type == "assessed":
            state["pending_assessments"].pop(data["reviewer"], None)
            state["assessments"][data["reviewer"]] = {
                **data, "actor": actor, "seq": event["seq"],
            }
        elif event_type == "outcome":
            from .observations import apply_observation
            apply_observation(state["outcomes"], event)
    return state


class Store:
    def __init__(self, path, gate=None):
        self.gate = gate
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.tx(write=True) as db:
            statements = (
                "CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
                """CREATE TABLE IF NOT EXISTS users (
                    name TEXT PRIMARY KEY, role TEXT NOT NULL, password TEXT NOT NULL,
                    active INTEGER NOT NULL DEFAULT 1
                )""",
                """CREATE TABLE IF NOT EXISTS sessions (
                    token TEXT PRIMARY KEY, name TEXT NOT NULL REFERENCES users(name),
                    csrf TEXT NOT NULL, expires INTEGER NOT NULL
                )""",
                """CREATE TABLE IF NOT EXISTS events (
                    seq INTEGER PRIMARY KEY, batch TEXT, kind TEXT NOT NULL,
                    document TEXT NOT NULL, digest TEXT NOT NULL
                )""",
                "CREATE INDEX IF NOT EXISTS events_batch ON events(batch, seq)",
                """CREATE TRIGGER IF NOT EXISTS lock_event_update BEFORE UPDATE ON events
                   BEGIN SELECT RAISE(ABORT, 'append-only event'); END""",
                """CREATE TRIGGER IF NOT EXISTS lock_event_delete BEFORE DELETE ON events
                   BEGIN SELECT RAISE(ABORT, 'append-only event'); END""",
            )
            for statement in statements:
                db.execute(statement)
            db.execute("INSERT OR IGNORE INTO meta VALUES ('deployment', ?)", (uuid.uuid4().hex,))
            saved = db.execute("SELECT value FROM meta WHERE key='gate'").fetchone()
            if saved:
                require(gate and gate.pin == json.loads(saved[0]), "This workspace requires its pinned EVM gate")
            elif gate:
                require(not db.execute("SELECT 1 FROM events WHERE kind='batch_opened'").fetchone(),
                        "Bind the gate before the first batch in a new workspace")
                db.execute("INSERT INTO meta VALUES ('gate', ?)", (canonical(gate.pin).decode(),))
        try:
            self.path.chmod(0o600)
        except OSError:
            pass

    @contextmanager
    def tx(self, write=False):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def installation(db):
        return db.execute("SELECT value FROM meta WHERE key='deployment'").fetchone()[0]

    def append(self, db, actor, event_type, batch, payload):
        tail = db.execute("SELECT seq, digest FROM events ORDER BY seq DESC LIMIT 1").fetchone()
        seq, prev = (tail["seq"] + 1, tail["digest"]) if tail else (1, GENESIS)
        doc = {"v": 2, "seq": seq, "deployment": self.installation(db), "timestamp": now(),
               "nonce": secrets.token_hex(16), "actor": actor, "type": event_type,
               "batch": batch, "payload": payload, "prev": prev}
        token = payload.get("scope_token") if event_type == "batch_opened" else None
        if batch is not None and event_type != "batch_opened":
            original = db.execute(
                "SELECT document FROM events WHERE batch=? AND kind='batch_opened'", (batch,)
            ).fetchone()
            token = json.loads(original[0])["payload"].get("scope_token") if original else None
        doc["scope"] = scope_mark(token, seq) if token else secrets.token_hex(32)
        doc["commitment"] = sha(event_body(doc))
        digest = event_digest(doc)
        db.execute("INSERT INTO events VALUES (?, ?, ?, ?, ?)",
                   (seq, batch, event_type, canonical(doc).decode("utf-8"), digest))
        return {**doc, "hash": digest}

    @staticmethod
    def events(db, batch=None, kinds=()):
        if batch is None and not kinds:
            rows = db.execute("SELECT document, digest FROM events ORDER BY seq")
        elif batch is not None:
            rows = db.execute("SELECT document, digest FROM events WHERE batch=? ORDER BY seq", (batch,))
        else:
            marks = ",".join("?" for _ in kinds)
            rows = db.execute(f"SELECT document, digest FROM events WHERE kind IN ({marks}) ORDER BY seq", kinds)
        return [{**json.loads(row["document"]), "hash": row["digest"]} for row in rows]

    def bootstrap(self, name, password):
        name = identifier(name, "username")
        digest = hash_password(password)
        with self.tx(write=True) as db:
            require(not db.execute("SELECT 1 FROM users").fetchone(), "Already initialized", 409)
            db.execute("INSERT INTO users (name, role, password) VALUES (?, 'admin', ?)", (name, digest))
            self.append(db, name, "user_created", None, {"username": name, "role": "admin"})

    def add_user(self, actor, name, role, password):
        name = identifier(name, "username")
        require(isinstance(role, str) and role in ROLES, "Unknown role")
        digest = hash_password(password)
        with self.tx(write=True) as db:
            self.guard(db, actor, "admin")
            require(not db.execute("SELECT 1 FROM users WHERE name=?", (name,)).fetchone(),
                    "Username already exists", 409)
            db.execute("INSERT INTO users (name, role, password) VALUES (?, ?, ?)", (name, role, digest))
            self.append(db, actor, "user_created", None, {"username": name, "role": role})

    def reset_password(self, actor, name, password):
        digest = hash_password(password)
        with self.tx(write=True) as db:
            self.guard(db, actor, "admin")
            require(db.execute("UPDATE users SET password=? WHERE name=?", (digest, name)).rowcount == 1,
                    "Unknown account", 404)
            db.execute("DELETE FROM sessions WHERE name=?", (name,))
            self.append(db, actor, "password_reset", None, {"username": name})

    def set_active(self, actor, name, active):
        with self.tx(write=True) as db:
            # COR2-006: the role guard runs first so a non-administrator never
            # sees the 400-level self-change message instead of a 403.
            self.guard(db, actor, "admin")
            require(type(active) is bool, "Account status must be true or false")
            require(name != actor, "Cannot change your own account status")
            require(db.execute("UPDATE users SET active=? WHERE name=?", (active, name)).rowcount == 1,
                    "Unknown account", 404)
            if not active:
                db.execute("DELETE FROM sessions WHERE name=?", (name,))
            self.append(db, actor, "user_status", None, {"username": name, "active": active})

    def users(self, actor, role=None):
        with self.tx() as db:
            self.guard(db, actor, "admin", "analyst", "auditor")
            if role is None:
                rows = db.execute("SELECT name, role, active FROM users ORDER BY name")
            else:
                rows = db.execute("SELECT name, role, active FROM users WHERE role=? ORDER BY name", (role,))
            return [dict(row) for row in rows]

    @staticmethod
    def guard(db, name, *allowed):
        row = db.execute("SELECT name, role, active FROM users WHERE name=?", (name,)).fetchone()
        require(row and row["active"] and row["role"] in allowed, "Action is unavailable for this account", 403)
        return dict(row)

    def session(self, name, password):
        with self.tx() as db:
            user = db.execute("SELECT * FROM users WHERE name=?", (name,)).fetchone()
        fallback = base64.b64encode(bytes(80)).decode("ascii")
        valid = password_matches(password, user["password"] if user else fallback)
        require(valid and user and user["active"], "Invalid username or password", 401)
        token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        expires = int(time.time()) + SESSION_SECONDS
        with self.tx(write=True) as db:
            current = self.guard(db, name, user["role"])
            same = db.execute("SELECT password FROM users WHERE name=?", (name,)).fetchone()[0]
            require(hmac.compare_digest(same, user["password"]), "Credentials changed. Sign in again.", 401)
            db.execute("DELETE FROM sessions WHERE expires < ?", (int(time.time()),))
            db.execute("INSERT INTO sessions VALUES (?, ?, ?, ?)", (token_key(token), name, csrf, expires))
        return token, {"name": name, "role": current["role"], "csrf": csrf}

    def authenticate(self, token):
        require(isinstance(token, str) and re.fullmatch(r"[A-Za-z0-9_-]{43}", token),
                "Sign in required", 401)
        with self.tx() as db:
            row = db.execute(
                """SELECT u.name, u.role, s.csrf FROM users u JOIN sessions s ON u.name=s.name
                   WHERE s.token=? AND s.expires >= ? AND u.active=1""",
                (token_key(token), int(time.time())),
            ).fetchone()
        require(row is not None, "Sign in required", 401)
        return dict(row)

    def logout(self, token):
        with self.tx(write=True) as db:
            db.execute("DELETE FROM sessions WHERE token=?", (token_key(token),))

    @staticmethod
    def history(db):
        return Store.events(db, kinds=HISTORY_EVENTS)

    def check_gate(self, db):
        saved = db.execute("SELECT value FROM meta WHERE key='gate'").fetchone()
        require((self.gate.pin if self.gate else None) == (json.loads(saved[0]) if saved else None),
                "Gate configuration changed. Restart the application.", 409)

    def witness(self, db, events, seq):
        from .gate import instructions
        self.check_gate(db)
        if not self.gate:
            return {}
        require(events[0]["payload"].get("gate") == self.gate.pin, "Missing gate binding", 409)
        authority = next(e for e in events if e["seq"] == seq)
        plan = instructions(events[0], authority)
        return {"witness": self.gate.verify(plan)}

    @staticmethod
    def policy_index(db):
        from .governance import policy_index
        if not db.execute("SELECT 1 FROM events WHERE kind='revision_proposed' LIMIT 1").fetchone():
            return set(), {}, {}
        return policy_index(Store.events(db, kinds=("batch_opened", "revision_proposed", "revision_registered")))

    def propose_revision(self, actor, batch_id, data):
        from .governance import revise
        return revise(self, actor, batch_id, data, "propose")

    def withdraw_revision(self, actor, batch_id, data):
        from .governance import revise
        return revise(self, actor, batch_id, data, "withdraw")

    def request_revision_close(self, actor, batch_id, data):
        from .governance import revise
        return revise(self, actor, batch_id, data, "request_close")

    def decide_revision_close(self, actor, batch_id, data):
        from .governance import revise
        return revise(self, actor, batch_id, data, "decide_close")

    def review_revision(self, actor, batch_id, data):
        from .governance import revise
        return revise(self, actor, batch_id, data, "review")

    def register_revision(self, actor, batch_id, data):
        from .governance import revise
        return revise(self, actor, batch_id, data, "register")

    def publish_rule(self, actor, batch_id, data):
        from .oversight import submit
        return submit(self, actor, batch_id, data, "rule_published")

    def rule_opinion(self, actor, data):
        from .oversight import submit
        return submit(self, actor, None, data, "rule_opinion")

    def rule_board(self, actor):
        from .oversight import board
        return board(self, actor)

    def open_batch(self, actor, data):
        batch_id = identifier(data.get("id"), "batch ID")
        label = description(data.get("title"), "title", maximum=120)
        policy = description(data.get("policy"), "policy reference", maximum=400)
        domain = identifier(data.get("domain"), "decision domain")
        data_class = data.get("data_class")
        require(data_class in DATA_CLASSES, "Invalid data class")
        budget = integer(data.get("budget_minor"), "Budget", 1, MAX_MONEY)
        reviewers = data.get("reviewers")
        require(isinstance(reviewers, list) and 2 <= len(reviewers) <= MAX_REVIEWERS,
                "Assign 2–15 reviewer accounts")
        reviewers = sorted(identifier(name, "reviewer account") for name in reviewers)
        require(len(set(reviewers)) == len(reviewers), "Reviewer accounts must be distinct")
        rows = normalize_candidates(data.get("candidates"))
        affordable = [row for row in rows if row["eligible"] and row["amount_minor"] <= budget]
        require(len(affordable) >= 2, "Need at least two individually eligible and affordable candidates")
        first_score = affordable[0]["score"]
        baseline = [row["id"] for row in affordable if row["score"] == first_score]
        mode = data.get("mode", "equal")
        require(mode in ("equal", "adaptive"), "Decision mode must be equal or adaptive")
        require(mode == "equal" or data_class != "internal-pseudonymous",
                "Adaptive operation is available only for research data. Internal cases use shadow weights.")
        currency = data.get("currency", "CNY")
        require(isinstance(currency, str) and re.fullmatch(r"[A-Z]{3}", currency),
                "Currency must be a three-letter code")
        with self.tx(write=True) as db:
            self.guard(db, actor, "analyst")
            require(not self.events(db, batch_id), "Batch ID already exists", 409)
            for user in reviewers:
                self.guard(db, user, "reviewer")
            # The legacy-migration pause is domain-wide: it applies to every data
            # class in the affected domain until the auditor pair resolves it.
            self.require_migration_resolved(db, domain)
            history = self.history(db)
            weights = {user: reliability(history, domain, user, data_class) for user in reviewers}
            if data_class == "internal-pseudonymous":
                require(not any(weight["restricted"] for weight in weights.values()),
                        "An assigned reviewer has a current formal restriction in this domain", 409)
            self.check_gate(db)
            _, retired, active = self.policy_index(db)
            key = (domain, data_class, policy)
            require(key not in retired, "Retired policy. Use " + retired.get(key, ""), 409)
            from .oversight import rules, check_snapshot
            from .rules_en import CURRENT_PROTOCOL
            from .observations import configured_zone
            from .governance import policy_snapshot
            standards = rules(self.events(db,kinds=("batch_opened","rule_published","released","revision_registered")),
                              domain,data_class) if db.execute("SELECT 1 FROM events WHERE kind='rule_published' LIMIT 1").fetchone() else []
            check_snapshot(standards)
            event = self.append(db, actor, "batch_opened", batch_id, {
                "public_review":CURRENT_PROTOCOL, "standards":standards,
                "observation_zone": configured_zone(),
                **({"gate": self.gate.pin} if self.gate else {}),
                **policy_snapshot(active.get(key), standards, 4),
                "title": label, "policy": policy, "domain": domain, "reviewers": reviewers,
                "mode": mode, "currency": currency, "candidates": rows, "baseline": baseline,
                "budget_minor": budget, "data_class": data_class, "weights": weights,
                "weight_formula": WEIGHT_FORMULA, "tally_rule": TALLY_RULE,
                "submission_checks": 1, "registration_checks": True, "separate_duties": True, "method": SCOPED_METHOD, "scope_token": secrets.token_hex(32),
            })
        return event

    def batch(self, actor, batch_id):
        with self.tx() as db:
            user = self.guard(db, actor, "analyst", "auditor", "reviewer")
            events = self.events(db, batch_id)
            state = project(events)
            if user["role"] != "reviewer":
                from .governance import account_active, can_close
                if state["phase"] == "authorised":
                    state["approver_active"] = account_active(db, state["authorisation"]["actor"])
                if state["phase"] == "released":
                    from .oversight import scope
                    from .observations import batch_zone, day_at
                    zone = batch_zone(state)
                    state["observation_zone"] = zone
                    state["observation_limit"] = day_at(datetime.now(timezone.utc), zone).isoformat()
                    state["current_rules"] = scope(db, state)
                    from .governance import signals, staffing
                    pending = state.get("pending_revision")
                    if pending:
                        state["proposer_active"] = account_active(db, pending["actor"])
                        if pending.get("approval"):
                            state["approver_active"] = account_active(db, pending["approval"]["actor"])
                        if pending.get("closure"):
                            state["can_decide_close"] = user["role"] == "auditor" and can_close(state, actor)
                    proposer = state.get("pending_revision", {}).get("actor", actor)
                    state["staffing"] = staffing(db, state, proposer)
                    state["policy_signals"] = signals(self, db, state)
                    key = (state["domain"], state.get("data_class"), state["policy"])
                    state["retired_by"] = self.policy_index(db)[1].get(key)
                    if state["retired_by"]:
                        from .governance import latest_policy, repairable
                        if latest_policy(state) == state["retired_by"]:
                            state["repair_ids"] = [r["id"] for r in state["current_rules"]
                                                   if repairable(r["clause"])]
                from .oversight import describe
                state["oversight"] = describe(state,db)
                if state.get("gate"):
                    from .gate import instructions
                    auth = state.get("pending_revision", {}).get("approval")
                    if state["phase"] == "authorised":
                        auth = state["authorisation"]
                    authority = next((e for e in events if auth and e["seq"] == auth["seq"]), None)
                    if state.get("approver_active") is False or state.get("pending_revision", {}).get("closure"):
                        authority = None
                    if authority and state["oversight"]:
                        from .oversight import active
                        authority = next((e for e in events if e["seq"]==active(state)["opinions"][-1]["seq"]),None) if state["oversight"]["ready"] else None
                    state["gate_plan"] = instructions(events[0], authority)
                state["migration_pending"] = self.migration_counts(db).get(state["domain"], 0)
            return self.view(state, user)

    @staticmethod
    def view(state, user):
        state = {key: value for key, value in state.items() if key != "scope_token"}
        state.pop("assessment_actors", None)
        if user["role"] != "auditor":
            state.pop("pending_assessments", None)
        if user["role"] == "reviewer":
            for key in ("notices", "pending_revision", "revisions", "decision_log", "rejected_attempts"):
                state.pop(key, None)
            name = user["name"]
            require(name in state["reviewers"], "Batch not found", 404)
            state = {**state, "votes": {name: state["votes"][name]} if name in state["votes"] else {},
                     "votes_history": {name: state["votes_history"].get(name, [])},
                     "assessments": {name: state["assessments"][name]} if name in state["assessments"] else {}}
            if state["phase"] == "voting":
                state["weights"] = {name: state["weights"][name]}
        elif state["phase"] == "voting":
            count = len(response_names(state))
            state.pop("rejected_attempts", None)
            state = {**state, "response_count": count, "votes": {}, "votes_history": {}}
        return state

    def batches(self, actor):
        with self.tx() as db:
            user = self.guard(db, actor, "analyst", "auditor", "reviewer")
            ids = db.execute("SELECT batch FROM events WHERE kind='batch_opened' ORDER BY seq DESC")
            result = []
            for row in ids:
                state = project(self.events(db, row["batch"]))
                if user["role"] == "reviewer" and actor not in state["reviewers"]:
                    continue
                result.append({key: state[key] for key in
                               ("id", "title", "phase", "domain", "data_class", "opened_at", "budget_minor", "currency")})
            return result

    def check_restrictions(self, db, state, participating):
        if state["data_class"] != "internal-pseudonymous":
            return
        history = self.history(db)
        category = state["data_class"]
        require(not any(reliability(history, state["domain"], name, category)["restricted"]
                        for name in participating),
                "A reviewer has a formal restriction. Record a recusal or reopen the batch.", 409)

    def ballot(self, actor, batch_id, data):
        candidate = data.get("candidate")
        require("candidate" in data, "Candidate or explicit recusal required")
        reason = description(data.get("reason"), "reason", minimum=5)
        with self.tx(write=True) as db:
            self.guard(db, actor, "reviewer")
            state = project(self.events(db, batch_id))
            require(actor in state["reviewers"], "Reviewer is not assigned", 403)
            require(state["phase"] == "voting", "Voting has closed", 409)
            self.check_gate(db)
            if self.gate:
                from .gate import instructions
                self.gate.verify(instructions(self.events(db, batch_id)[0]))
            if candidate is not None:
                if not admissible(state, candidate):
                    require(any(c["id"] == candidate for c in state["candidates"]), "Unknown candidate")
                    from .governance import attachment
                    reference = data.get("reference", "")
                    require(isinstance(reference, str) and len(reference) <= 400, "Invalid evidence reference")
                    self.append(db, actor, "ballot_rejected", batch_id, {
                        "candidate": candidate, "reason": reason, "code": "hard_limit",
                        "reference": reference.strip(), **attachment(data)})
                    # Preserve the attempt even though the caller receives a rejection.
                    db.commit()
                    raise RuleError("Candidate is outside hard eligibility or budget limits")
                self.check_restrictions(db, state, [actor])
            previous = state["votes"].get(actor)
            actual = previous["seq"] if previous else None
            require(data.get("supersedes") == actual, "Ballot changed. Refresh and retry.", 409)
            if previous:
                require(candidate != previous["candidate"] or reason != previous["reason"],
                        "This ballot has already been recorded", 409)
            exception = candidate is not None and candidate not in state["baseline"]
            reference = data.get("reference", "")
            require(isinstance(reference, str) and len(reference) <= 400, "Invalid evidence reference")
            require(not exception or bool(reference.strip()), "An exception requires an evidence reference")
            from .governance import attachment
            return self.append(db, actor, "ballot", batch_id, {
                **attachment(data),
                "candidate": candidate, "reason": reason, "reference": reference.strip(),
                "exception": exception, "supersedes": actual,
            })

    def cancel(self, actor, batch_id, data):
        reason = description(data.get("reason"), "cancellation reason", minimum=5)
        with self.tx(write=True) as db:
            self.guard(db, actor, "analyst", "auditor")
            state = project(self.events(db, batch_id))
            require(state["phase"] in ("voting", "review", "authorised"),
                    "Only an unissued batch can be cancelled", 409)
            return self.append(db, actor, "cancelled", batch_id, {"reason": reason})

    def tally_batch(self, actor, batch_id):
        with self.tx(write=True) as db:
            self.guard(db, actor, "analyst")
            state = project(self.events(db, batch_id))
            require(state["phase"] == "voting", "Voting has already closed", 409)
            result = decision_tally(state)
            voting = [name for name, vote in state["votes"].items() if vote["candidate"] is not None]
            self.check_restrictions(db, state, voting)
            return self.append(db, actor, "tallied", batch_id, result)

    def authorise(self, actor, batch_id, data):
        action = data.get("action")
        require(action in ("uphold", "correct", "withhold"), "Unknown review disposition")
        reason = description(data.get("reason"), "independent review reason", minimum=5)
        evidence = description(data.get("reference"), "independent evidence reference", maximum=400)
        candidate = data.get("candidate")
        with self.tx(write=True) as db:
            self.guard(db, actor, "auditor")
            state = project(self.events(db, batch_id))
            require(state["phase"] == "review", "Batch is not awaiting independent review", 409)
            if state.get("challenge"):
                require(state["challenge"]["previous"]["actor"] != actor,
                        "A challenged authorisation requires a different auditor", 403)
                require(state["challenge"]["actor"] != actor,
                        "A challenge must be decided by a third auditor", 403)
            if action == "withhold":
                require(candidate is None, "Withholding must have no candidate")
            else:
                require(admissible(state, candidate), "Candidate is outside hard eligibility or budget limits")
                proposed = state["tallies"]["proposed"]
                if action == "uphold":
                    require(candidate == proposed, "Uphold must match the committee recommendation")
                else:
                    require(candidate != proposed, "Correction must change the committee recommendation")
            from .governance import attachment
            return self.append(db, actor, "authorised", batch_id, {
                **attachment(data),
                **({"topic": description(data["topic"], "topic", maximum=120)} if data.get("topic") else {}),
                **({"reconsidered":True} if state.get("challenge") and
                    state["challenge"]["previous"]["candidate"] != candidate else {}),
                "action": action, "candidate": candidate, "reason": reason, "reference": evidence,
            })

    def challenge(self, actor, batch_id, data):
        with self.tx(write=True) as db:
            self.guard(db, actor, "analyst", "auditor")
            state = project(self.events(db, batch_id))
            require(state["phase"] == "authorised", "Only an unreleased authorisation can be challenged", 409)
            require(data.get("authorisation") == state["authorisation"]["seq"],
                    "Authorisation changed. Refresh and retry.", 409)
            from .governance import attachment
            return self.append(db, actor, "challenge", batch_id, {
                **attachment(data),
                "authorisation": state["authorisation"]["seq"],
                "reason": description(data.get("reason"), "challenge reason", minimum=5),
                "reference": description(data.get("reference"), "evidence reference", maximum=400),
            })

    def release(self, actor, batch_id, data):
        with self.tx(write=True) as db:
            self.guard(db, actor, "analyst")
            state = project(self.events(db, batch_id))
            require(state["phase"] == "authorised", "A current independent authorisation is required", 409)
            # Domain-wide migration pause also gates registration (SEC-002).
            self.require_migration_resolved(db, state["domain"])
            authority = state["authorisation"]
            from .governance import require_active_approver
            require_active_approver(db, authority["actor"])
            if authority["candidate"] is not None:
                voting = [name for name, vote in state["votes"].items() if vote["candidate"] is not None]
                self.check_restrictions(db, state, voting)
            require(data.get("authorisation") == authority["seq"],
                    "Authorisation changed. Refresh and retry.", 409)
            from .oversight import ensure, coverage
            approval=ensure(db,state,data)
            return self.append(db, actor, "released", batch_id, {
                **approval, **(coverage(state,data) if authority["candidate"] else {}),
                **self.witness(db, self.events(db, batch_id), approval.get("mandate",authority["seq"])),
                "active_required": True,
                "authorisation": authority["seq"], "candidate": authority["candidate"],
                "reference": description(data.get("reference"), "register reference", maximum=400),
            })

    def assess(self, actor, batch_id, data):
        user = identifier(data.get("reviewer"), "reviewer account")
        action = data.get("action", "record")
        require(action in ("record", "confirm", "dismiss"), "Unknown assessment action")
        reason = description(data.get("reason"), "finding reason", minimum=5)
        source = description(data.get("reference"), "independent evidence reference", maximum=400)
        with self.tx(write=True) as db:
            self.guard(db, actor, "auditor")
            state = project(self.events(db, batch_id))
            require(state["phase"] == "released", "Complete the allocation record before assessing it", 409)
            require(user in state["votes"] and state["votes"][user]["candidate"] is not None,
                    "Only substantive votes can be assessed")
            from .governance import decision_auditors, current_link
            require(actor not in decision_auditors(state),
                    "An authorising auditor or decision reviewer cannot assess this batch", 403)
            prior = state["assessments"].get(user)
            actual = prior["seq"] if prior else None
            require(data.get("supersedes") == actual, "Finding changed. Refresh and retry.", 409)
            pending = state["pending_assessments"].get(user)
            common = {"reviewer": user, "domain": state["domain"], "data_class": state["data_class"],
                      "reason": reason, "reference": source, "supersedes": actual,
                      "ballot": state["votes"][user]["seq"]}
            if not state.get("separate_duties"):
                common["separate_duties"] = True
            if action in ("confirm", "dismiss"):
                require(pending and data.get("proposal") == pending["seq"],
                        "Current revision proposal required", 409)
                require(pending["actor"] != actor, "A second assessor must decide the revision", 403)
                if action == "confirm" and "support_link" in pending:
                    require(pending["support_link"] == current_link(state, user),
                            "Decision changed. Dismiss and submit a fresh finding.", 409)
                    common["support_link"] = pending["support_link"]
                kind = "assessed" if action == "confirm" else "assessment_dismissed"
                return self.append(db, actor, kind, batch_id, {
                    **common, "finding": pending["finding"], "proposal": pending["seq"],
                })
            finding = data.get("finding")
            require(finding in (*MERIT_POINTS, "indeterminate"), "Unknown evidence finding")
            require(not pending, "Resolve the pending revision first", 409)
            if "supports_decision" in data:
                link = current_link(state, user)
                require(finding == "supported" and link and type(data["supports_decision"]) is int
                        and data["supports_decision"] == link["decision"],
                        "Select a supporting ballot and the current decision reference", 409)
                common["support_link"] = link
            if prior:
                require(prior["actor"] != actor, "A different assessor must propose the revision", 403)
                return self.append(db, actor, "assessment_proposed", batch_id, {
                    **common, "finding": finding, "decision_at_proposal": state["effective"]["seq"]})
            return self.append(db, actor, "assessed", batch_id, {**common, "finding": finding})

    def outcome(self, actor, batch_id, data):
        from .observations import prepare, batch_zone, day_at
        with self.tx(write=True) as db:
            self.guard(db, actor, "analyst", "auditor")
            events = self.events(db, batch_id)
            state = project(events)
            zone = batch_zone(state)
            limit = day_at(datetime.now(timezone.utc), zone)
            payload, previous = prepare(state, actor, data, limit, zone=zone)
            if previous is not None:
                return next(event for event in events if event["seq"] == previous)
            return self.append(db, actor, "outcome", batch_id, payload)

    def integrity(self, actor, data):
        action = data.get("action")
        require(action in ("propose", "reclassify", "confirm", "propose_restore", "restore"),
                "Unknown integrity action")
        evidence = description(data.get("reference"), "formal case reference", maximum=400)
        reason = description(data.get("reason"), "finding reason", minimum=5)
        with self.tx(write=True) as db:
            self.guard(db, actor, "auditor")
            history = self.events(db, kinds=INTEGRITY_EVENTS)
            payload = {"reference": evidence, "reason": reason}
            if action == "propose":
                reviewer = identifier(data.get("reviewer"), "reviewer account")
                require(db.execute("SELECT 1 FROM users WHERE name=? AND role='reviewer'",
                                   (reviewer,)).fetchone(), "Unknown reviewer", 404)
                category = data.get("data_class")
                require(category in DATA_CLASSES, "Choose a data environment for the integrity action")
                payload.update(reviewer=reviewer, domain=identifier(data.get("domain"), "domain"),
                               data_class=category)
                kind = "integrity_proposed"
            elif action == "reclassify":
                legacy = integer(data.get("legacy_proposal"), "Legacy proposal sequence", 1, 2**53-1)
                original = pending_legacy_restrictions(history).get(legacy)
                require(original is not None, "Legacy restriction is no longer pending", 409)
                category = data.get("data_class")
                require(category in DATA_CLASSES, "Choose a data environment for the legacy restriction")
                previous = original["payload"]
                payload.update(reviewer=previous["reviewer"], domain=previous["domain"],
                               data_class=category, legacy_proposal=legacy)
                kind = "integrity_proposed"
            else:
                proposal = integer(data.get("proposal"), "proposal sequence", 1, 2**53-1)
                original = next((e for e in history if e["seq"] == proposal and
                                 e["type"] == "integrity_proposed"), None)
                require(original is not None, "Integrity proposal not found", 404)
                category = original["payload"].get("data_class")
                if category is None:
                    require(action in ("propose_restore", "restore"),
                            "Re-enter the legacy restriction in an explicit data environment", 409)
                linked = {event["type"]: event for event in history if event["payload"].get("proposal") == proposal}
                if action == "confirm":
                    require("integrity_confirmed" not in linked, "Proposal already confirmed", 409)
                    require(original["actor"] != actor, "A second auditor must confirm", 403)
                    legacy = original["payload"].get("legacy_proposal")
                    if legacy is not None:
                        require(legacy in pending_legacy_restrictions(history),
                                "Legacy restriction is no longer pending", 409)
                        payload["legacy_proposal"] = legacy
                    kind = "integrity_confirmed"
                elif action == "propose_restore":
                    require("integrity_confirmed" in linked and "integrity_restore_proposed" not in linked,
                            "Only an active confirmed finding can be proposed for restoration", 409)
                    kind = "integrity_restore_proposed"
                else:
                    request = linked.get("integrity_restore_proposed")
                    require(request and "integrity_restored" not in linked, "No pending restoration proposal", 409)
                    require(request["actor"] != actor, "A second auditor must confirm restoration", 403)
                    kind = "integrity_restored"
                payload.update(proposal=proposal, reviewer=original["payload"]["reviewer"],
                               domain=original["payload"]["domain"], data_class=category)
            return self.append(db, actor, kind, None, payload)

    def integrity_history(self, actor):
        with self.tx() as db:
            self.guard(db, actor, "auditor")
            return self.events(db, kinds=INTEGRITY_EVENTS)

    @staticmethod
    def migration_counts(db):
        pending = pending_legacy_restrictions(Store.events(db, kinds=INTEGRITY_EVENTS))
        return dict(Counter(event["payload"]["domain"] for event in pending.values()))

    def require_migration_resolved(self, db, domain):
        require(not self.migration_counts(db).get(domain),
                f"Legacy restriction migration pending in {domain}. Ask an auditor to classify and confirm.", 409)

    def migration_status(self, actor):
        with self.tx() as db:
            user = self.guard(db, actor, "analyst", "auditor")
            pending = pending_legacy_restrictions(self.events(db, kinds=INTEGRITY_EVENTS))
            status = {"domains": dict(Counter(event["payload"]["domain"] for event in pending.values()))}
            if user["role"] == "auditor":
                status["restrictions"] = [
                    {"seq": seq, **{key: item["payload"][key] for key in ("reviewer", "domain", "reference")}}
                    for seq, item in pending.items()
                ]
            return status

    def checkpoint(self, actor):
        with self.tx() as db:
            self.guard(db, actor, "auditor")
            tail = db.execute("SELECT seq, digest FROM events ORDER BY seq DESC LIMIT 1").fetchone()
            return {"format": "credreview-checkpoint-v1", "deployment": self.installation(db),
                    "seq": tail["seq"] if tail else 0, "head": tail["digest"] if tail else GENESIS}

    def export_case(self, actor, batch_id):
        from .audit import build_case_packet
        with self.tx() as db:
            self.guard(db, actor, "auditor")
            events = self.events(db, batch_id)
            state = project(events)
            require(state["phase"] in ("released", "cancelled"), "Only closed cases can be exported", 409)
            return build_case_packet(self.events(db), batch_id)

    def export(self, actor):
        with self.tx() as db:
            self.guard(db, actor, "auditor")
            events = self.events(db)
            unsealed = set()
            for event in events:
                if event["type"] == "batch_opened":
                    unsealed.add(event["batch"])
                elif event["type"] in ("tallied", "cancelled"):
                    unsealed.discard(event["batch"])
            require(not unsealed, "Seal or cancel open voting batches before exporting the full ledger", 409)
            return {"format": "credreview-evidence-v1", "deployment": self.installation(db),
                    "events": events}


def validate_transitions(events):
    """Reject hash-consistent chains that violate the batch state machine.

    Legal sequences follow the write-path gates: opened → voting → tallied →
    review → authorised → released, with challenge/cancel branches; a release
    must reference exactly the one current authorisation. The quorum counts
    each reviewer's latest substantive ballot, assessment revisions must pass
    through a second assessor's proposal, and every authorisation must match
    the disposition the write path would have accepted. The integrity/migration
    chain (batch-less events) is checked for reference existence and dual
    control as well (COR2-002/003/004).
    """
    chains = {}
    integrity = []
    for event in events:
        if event.get("batch") is not None:
            chains.setdefault(event["batch"], []).append(event)
        elif event.get("type") in INTEGRITY_EVENTS:
            integrity.append(event)
    for batch, chain in chains.items():
        _validate_chain(batch, chain)
    _validate_integrity_chain(integrity)
    # A scoped packet contains no user roster. Full exports also prove the
    # status of each approver at the instant of registration.
    if any(e["type"] == "user_created" for e in events):
        from .governance import validate_staff
        validate_staff(events)
        from .oversight import validate_staff as validate_supervision
        validate_supervision(events)


def _validate_integrity_chain(events):
    """State machine for integrity/migration events: propose → confirm →
    propose_restore → restored, with a second auditor at every confirmation
    and a hard reference to an existing proposal everywhere."""
    proposals, confirmed, restore_proposed, restored = {}, set(), {}, set()
    for event in events:
        kind, data, seq = event["type"], event["payload"], event["seq"]
        where = f"Invalid integrity chain: {kind} at event {seq}"
        proposal = data.get("proposal")
        if kind == "integrity_proposed":
            legacy = data.get("legacy_proposal")
            if legacy is not None:
                require(legacy in proposals, where + " classifies a missing legacy proposal")
            proposals[seq] = event
        elif kind == "integrity_confirmed":
            target = proposals.get(proposal)
            require(target is not None, where + " references a missing proposal")
            require(proposal not in confirmed, where + " duplicates a confirmation")
            require(event["actor"] != target["actor"], where + " comes from the proposing auditor")
            confirmed.add(proposal)
        elif kind == "integrity_restore_proposed":
            require(proposals.get(proposal) is not None, where + " references a missing proposal")
            require(proposal in confirmed, where + " precedes its confirmation")
            require(proposal not in restore_proposed, where + " duplicates a restoration proposal")
            restore_proposed[proposal] = event
        elif kind == "integrity_restored":
            require(proposals.get(proposal) is not None, where + " references a missing proposal")
            request = restore_proposed.get(proposal)
            require(request is not None, where + " has no pending restoration proposal")
            require(event["actor"] != request["actor"], where + " comes from the proposing auditor")
            require(proposal not in restored, where + " duplicates a restoration")
            restored.add(proposal)


def _validate_chain(batch, chain):
    require(chain and chain[0]["type"] == "batch_opened",
            f"Invalid event chain for {batch}: it must open with batch_opened")
    reviewers = chain[0]["payload"].get("reviewers")
    require(isinstance(reviewers, list) and reviewers,
            f"Invalid event chain for {batch}: batch_opened has no reviewer panel")
    panel = set(reviewers)
    phase, voters = "voting", set()
    latest_ballot = {}
    assessments, revisions = {}, {}
    tallied_payload = None
    authorisation = challenge = None
    released_candidate = "unset"
    effective_seq = None
    observation_rows = []
    opening = chain[0]["payload"]
    from .observations import batch_zone
    batch_zone(opening)  # Validate the pinned calendar even before the first observation.
    require(opening.get("tally_rule") in (None, TALLY_RULE),
            f"Invalid event chain for {batch}: unsupported tally rule")
    gate = opening.get("gate")
    if gate is not None:
        from .gate import pin
        require(pin(gate) == gate, "Invalid gate binding")
    authorisers = set()
    for position, event in enumerate(chain[1:], 1):
        kind, data, seq = event["type"], event["payload"], event["seq"]
        where = f"Invalid event chain for {batch}: {kind} at event {seq}"
        if kind in ("rule_published","rule_opinion"):
            from .oversight import make
            require(make(project(chain[:position]),event["actor"],kind,data,replay=True)==data,where+" invalid rule event")
            continue
        if kind in ("released", "revision_registered"):
            if opening.get("public_review") or "mandate" in data or any(e["type"]=="rule_published" for e in chain[:position]):
                from .oversight import seal, coverage
                prior=project(chain[:position])
                proof=seal(prior,event["timestamp"])
                require(proof=={k:data[k] for k in ("mandate","rule_id","rule_hash") if k in data},where+" invalid mandate")
                if kind=="released" and data.get("candidate"):
                    coverage(prior,data,replay=True)
            if gate:
                from .gate import check_proof, instructions
                source = next((e for e in chain[:position] if e["seq"] == data.get("mandate",data.get("authorisation"))), None)
                require(source and source["type"] in ("authorised", "revision_reviewed","rule_opinion"), where)
                check_proof(instructions(chain[0], source), data.get("witness"))
            else:
                require("witness" not in data, where + " has an unexpected witness")
        if kind in REVISION_TYPES:
            from .governance import validate_revision
            require(phase == "released", where + " precedes registration")
            validate_revision(project(chain[:position]), event)
            if kind == "revision_registered" and data["kind"] == "decision":
                effective_seq = seq
                released_candidate = data["candidate"]
                authorisers.add(next(e["actor"] for e in chain[:position] if e["seq"] == data["authorisation"]))
        elif kind == "ballot_rejected":
            require(phase == "voting" and event["actor"] in panel and data.get("code") == "hard_limit"
                    and any(c["id"] == data.get("candidate") for c in opening["candidates"])
                    and not admissible(opening, data["candidate"]), where + " is not a hard-limit rejection")
        elif kind == "ballot":
            if "candidates" in opening and data.get("candidate") is not None:
                require(admissible(opening, data["candidate"]), where + " violates the hard limits")
            require(phase == "voting", where + " is out of order")
            require(event["actor"] in panel, where + " comes from an unassigned reviewer")
            voters.add(event["actor"])
            # COR2-003①: the quorum counts each reviewer's latest ballot only.
            latest_ballot[event["actor"]] = data.get("candidate") is not None
        elif kind == "tallied":
            require(phase == "voting", where + " is out of order")
            if opening.get("tally_rule") == TALLY_RULE:
                state = project(chain[:position])
                require(response_names(state) == panel, where + " closes voting before all responses")
                require(data == decision_tally(state), where + " carries an incorrect tally or baseline")
            else:
                require(voters == panel and sum(latest_ballot.values()) >= 2,
                        where + " closes voting before the panel completed it")
            tallied_payload = data
            phase = "review"
        elif kind == "authorised":
            require(phase == "review", where + " is out of order")
            if opening.get("public_review"):
                reconsidered = bool(challenge and challenge["candidate"] != data.get("candidate"))
                require(data.get("reconsidered", False) is reconsidered, where + " invalid review history")
            if challenge is not None:
                require(event["actor"] not in (challenge["actor"], challenge["previous"]),
                        where + " was issued by a party to the challenge")
                challenge = None
            action, candidate = data.get("action"), data.get("candidate")
            require(action in ("uphold", "correct", "withhold"),
                    where + " carries an unknown review disposition")
            # COR2-004: the disposition must match the tallied recommendation
            # exactly as the write path requires.
            proposed = tallied_payload.get("proposed")
            if action == "withhold":
                require(candidate is None, where + " must withhold without a candidate")
            elif action == "uphold":
                require(candidate is not None and candidate == proposed,
                        where + " must uphold the committee recommendation")
            else:
                require(candidate is not None and candidate != proposed,
                        where + " must correct the committee recommendation")
            if candidate is not None and "candidates" in opening:
                require(admissible(opening, candidate), where + " violates the hard limits")
            authorisation = event
            phase = "authorised"
        elif kind == "challenge":
            require(phase == "authorised" and authorisation is not None, where + " is out of order")
            require(data.get("authorisation") == authorisation["seq"],
                    where + " references another authorisation")
            challenge = {"actor": event["actor"], "previous": authorisation["actor"],
                         "candidate": authorisation["payload"].get("candidate")}
            authorisation = None
            phase = "review"
        elif kind == "released":
            require(phase == "authorised" and authorisation is not None, where + " is out of order")
            require(data.get("authorisation") == authorisation["seq"] and
                    data.get("candidate") == authorisation["payload"].get("candidate"),
                    where + " does not match the current authorisation")
            authorisers.add(authorisation["actor"])
            effective_seq = seq
            released_candidate = data.get("candidate")
            phase = "released"
        elif kind == "cancelled":
            require(phase in ("voting", "review", "authorised"), where + " is out of order")
            phase = "cancelled"
        elif kind in ("assessment_proposed", "assessed", "assessment_dismissed"):
            require(phase == "released", where + " is out of order")
            if opening.get("separate_duties") or data.get("separate_duties"):
                from .governance import decision_auditors, current_link
                before = project(chain[:position])
                require(event["actor"] not in decision_auditors(before), where + " role conflict")
                name = data.get("reviewer")
                require(name in before["votes"] and before["votes"][name]["candidate"] is not None, where)
                pending = before["pending_assessments"].get(name)
                require(data.get("supersedes") == before["assessments"].get(name, {}).get("seq"), where)
                if pending and kind in ("assessed", "assessment_dismissed"):
                    require(data["finding"] == pending["finding"], where + " finding changed")
                    if kind == "assessed":
                        require(data.get("support_link") == pending.get("support_link"), where)
                if "support_link" in data:
                    require(kind != "assessment_dismissed" and data["finding"] == "supported"
                            and data["support_link"] and data["support_link"] == current_link(before, name),
                            where + " invalid support link")
            elif "method" in opening:
                require(event["actor"] not in authorisers, where + " was assessed by an authoriser")
            user = data.get("reviewer")
            require(user in panel and latest_ballot.get(user),
                    where + " names a reviewer without a substantive ballot")
            if kind == "assessment_proposed":
                if opening.get("registration_checks") or "decision_at_proposal" in data:
                    require(type(data.get("decision_at_proposal")) is int and
                            data["decision_at_proposal"] == effective_seq, where + " stale assessment context")
                # A revision needs an existing finding, no other pending
                # revision, and a proposer different from the assessed auditor.
                prior = assessments.get(user)
                require(prior is not None, where + " revises a missing assessment")
                require(user not in revisions, where + " duplicates a pending proposal")
                require(event["actor"] != prior["actor"],
                        where + " comes from the assessor being revised")
                revisions[user] = {"actor": event["actor"], "seq": seq}
            elif kind == "assessed":
                proposal = revisions.get(user)
                if proposal is None:
                    # COR2-003②: a direct second finding must go through a
                    # second assessor's proposal first.
                    require(user not in assessments,
                            where + " re-assesses without a revision proposal")
                else:
                    require(data.get("proposal") == proposal["seq"],
                            where + " references another proposal")
                    require(event["actor"] != proposal["actor"],
                            where + " was confirmed by its proposer")
                    revisions.pop(user, None)
                assessments[user] = {"actor": event["actor"]}
            else:
                # COR2-003③④: dismissal needs a pending proposal and the same
                # dual control as confirmation.
                proposal = revisions.get(user)
                require(proposal is not None, where + " has no pending proposal")
                require(data.get("proposal") == proposal["seq"],
                        where + " references another proposal")
                require(event["actor"] != proposal["actor"],
                        where + " was dismissed by its proposer")
                revisions.pop(user, None)
        elif kind == "outcome":
            if opening.get("registration_checks") or "decision" in data:
                require(type(data.get("decision")) is int and data["decision"] == effective_seq,
                        where + " observation refers to a different registration")
            require(phase == "released" and released_candidate is not None and
                    data.get("candidate") == released_candidate, where + " is out of order")
            from .observations import apply_observation, validate_observation
            if opening.get("submission_checks") or "request_id" in data:
                validate_observation({"phase": phase, "outcomes": observation_rows,
                                      "effective": {"candidate": released_candidate, "seq": effective_seq}}, event, opening)
            apply_observation(observation_rows, event)
        else:
            raise RuleError(where + " is not a batch event")


def verify_bundle(bundle, checkpoint=None):
    require(isinstance(bundle, dict) and bundle.get("format") == "credreview-evidence-v1",
            "Unknown evidence format")
    deployment, events = bundle.get("deployment"), bundle.get("events")
    require(isinstance(deployment, str) and re.fullmatch(r"[0-9a-f]{32}", deployment),
            "Invalid deployment ID")
    require(isinstance(events, list), "Invalid event array")
    previous = GENESIS
    scoped = False
    for index, event in enumerate(events, 1):
        require(isinstance(event, dict) and event.get("v") in (1, 2), f"Malformed event {index}")
        version = event["v"]
        require(not scoped or version == 2, f"Legacy event follows scoped events at {index}")
        scoped = scoped or version == 2
        expected = EVENT_FIELDS | ({"scope", "commitment"} if version == 2 else set())
        require(set(event) == expected | {"hash"}, f"Malformed event {index}")
        require(event["seq"] == index and event["deployment"] == deployment and event["prev"] == previous,
                f"Broken sequence or link at event {index}")
        require(event["hash"] == event_digest(event), f"Digest mismatch at event {index}")
        previous = event["hash"]
    result = {"format": "credreview-checkpoint-v1", "deployment": deployment,
              "seq": len(events), "head": previous}
    if checkpoint is not None:
        require(isinstance(checkpoint, dict) and checkpoint.get("format") == result["format"] and
                checkpoint.get("deployment") == deployment, "Checkpoint belongs to another deployment")
        seq = integer(checkpoint.get("seq"), "Checkpoint sequence", 0, len(events))
        head = events[seq-1]["hash"] if seq else GENESIS
        require(checkpoint.get("head") == head, "Checkpoint does not match the recorded prefix")
    validate_transitions(events)
    if any(e["type"] == "revision_registered" or "policy_revision" in e["payload"] for e in events):
        from .governance import policy_index
        policy_index(events)
    return result

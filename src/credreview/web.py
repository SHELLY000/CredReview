# SPDX-License-Identifier: MIT
"""Authenticated web application for the local and controlled pilot workflow."""
from __future__ import annotations

from collections import defaultdict, deque
from contextlib import asynccontextmanager
import hmac
import json
import os
from pathlib import Path
import threading
import time

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import __version__
from .core import RuleError, SESSION_SECONDS, Store, require

STATIC = Path(__file__).parent / "static"
COOKIE = "credreview_session"
MAX_BODY = 192_000
BATCH_ACTIONS = {
    "publish-rule": "publish_rule", "ballot": "ballot", "tally": "tally_batch", "authorise": "authorise",
    "challenge": "challenge", "release": "release", "assess": "assess",
    "propose-revision": "propose_revision", "review-revision": "review_revision",
    "register-revision": "register_revision", "withdraw-revision": "withdraw_revision",
    "request-revision-close": "request_revision_close", "decide-revision-close": "decide_revision_close",
    "outcome": "outcome", "cancel": "cancel",
}


class LoginRate:
    """Per-IP attempt bucket plus a per-account failure bucket."""

    def __init__(self):
        self.entries, self.accounts, self.lock = defaultdict(deque), defaultdict(deque), threading.Lock()

    @staticmethod
    def _trim(queue):
        cutoff = time.monotonic() - 60
        while queue and queue[0] < cutoff:
            queue.popleft()

    def _sweep(self, table):
        for key in list(table):
            queue = table[key]
            self._trim(queue)
            if not queue:
                del table[key]

    def attempt(self, address):
        with self.lock:
            self._sweep(self.entries)
            queue = self.entries[address]
            require(len(queue) < 30, "Sign-in limit reached. Retry in one minute.", 429)
            queue.append(time.monotonic())

    def check(self, username):
        with self.lock:
            self._sweep(self.accounts)
            require(len(self.accounts[username]) < 10,
                    "Account sign-in limit reached. Retry in one minute.", 429)

    def failed(self, username):
        with self.lock:
            self._trim(self.accounts[username])
            self.accounts[username].append(time.monotonic())

    def passed(self, username):
        with self.lock:
            self.accounts.pop(username, None)


def create_app(db_path=None, secure_cookie=False, allowed_hosts=None, gate=None):
    database = Path(db_path or os.environ.get("CREDREVIEW_DB", "credreview.sqlite3"))

    @asynccontextmanager
    async def lifespan(app):
        app.state.store = Store(database, gate=gate)
        yield

    app = FastAPI(title="CredReview", version=__version__, lifespan=lifespan, docs_url=None,
                  redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts or ["localhost", "127.0.0.1"])
    login_rate = LoginRate()

    @app.middleware("http")
    async def headers(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        )
        return response

    @app.exception_handler(RuleError)
    async def errors(_request, error):
        return JSONResponse({"error": str(error)}, status_code=error.status)

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/assets/{filename}")
    def asset(filename: str):
        require(filename in ("app.js", "style.css"), "File not found", 404)
        return FileResponse(STATIC / filename)

    @app.get("/api/health")
    def health():
        return {"ok": True, "version": __version__}

    async def body(request):
        require(request.headers.get("content-type", "").split(";")[0] == "application/json",
                "Use application/json", 415)
        raw = bytearray()
        async for chunk in request.stream():
            require(len(raw) + len(chunk) <= MAX_BODY, "Request body is too large", 413)
            raw.extend(chunk)
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeError) as error:
            raise RuleError("Invalid JSON") from error
        require(isinstance(data, dict), "Expected a JSON object")
        return data

    def store(request):
        return request.app.state.store

    def cookie_secure():
        # SEC2-002: deployment-level decision only. The request Host header is
        # untrusted (a reverse proxy can forward an arbitrary value), so the
        # Secure attribute is never derived from it; --cookie-secure/--https-cookie
        # and the bind address decide at startup.
        return bool(secure_cookie)

    def current(request, change=False):
        user = store(request).authenticate(request.cookies.get(COOKIE))
        if change:
            supplied = request.headers.get("X-CredReview-CSRF", "")
            require(supplied.isascii() and hmac.compare_digest(user["csrf"], supplied),
                    "Invalid request token. Sign in again.", 403)
        return user

    @app.post("/api/login")
    async def login(request: Request):
        data = await body(request)
        login_rate.attempt(request.client.host if request.client else "local")
        username = data.get("username")
        named = isinstance(username, str) and len(username) <= 48
        if named:
            login_rate.check(username)
        require(named, "Invalid username or password", 401)
        from starlette.concurrency import run_in_threadpool
        try:
            token, user = await run_in_threadpool(store(request).session, username, data.get("password"))
        except RuleError:
            login_rate.failed(username)
            raise
        login_rate.passed(username)
        response = JSONResponse(user)
        response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, httponly=True,
                            secure=cookie_secure(), samesite="strict", path="/")
        return response

    @app.post("/api/logout")
    def logout(request: Request):
        current(request, True)
        store(request).logout(request.cookies[COOKIE])
        response = JSONResponse({"ok": True})
        response.delete_cookie(COOKIE, path="/", secure=cookie_secure(),
                               httponly=True, samesite="strict")
        return response

    @app.get("/api/me")
    def me(request: Request):
        return current(request)

    @app.get("/api/users")
    def users(request: Request):
        actor = current(request)
        return store(request).users(actor["name"], None if actor["role"] == "admin" else "reviewer")

    @app.post("/api/users/{operation}")
    async def change_user(request: Request, operation: str):
        actor = current(request, True)["name"]
        data = await body(request)
        name = data.get("username")
        require(isinstance(name, str), "Username is required")
        db = store(request)
        from starlette.concurrency import run_in_threadpool
        if operation == "create":
            await run_in_threadpool(db.add_user, actor, name, data.get("role"), data.get("password"))
        elif operation == "password":
            await run_in_threadpool(db.reset_password, actor, name, data.get("password"))
        elif operation == "status":
            await run_in_threadpool(db.set_active, actor, name, data.get("active"))
        else:
            raise RuleError("Unknown user operation", 404)
        return {"ok": True}

    @app.get("/api/batches")
    def batches(request: Request):
        return store(request).batches(current(request)["name"])

    @app.post("/api/batches")
    async def open_batch(request: Request):
        user = current(request, True)
        data = await body(request)
        from starlette.concurrency import run_in_threadpool
        event = await run_in_threadpool(store(request).open_batch, user["name"], data)
        # SEC-007: the scope token stays inside the ledger; never hand it to the operator.
        payload = {key: value for key, value in event["payload"].items() if key != "scope_token"}
        return {**event, "payload": payload}

    @app.get("/api/batches/{batch_id}")
    def batch(request: Request, batch_id: str):
        return store(request).batch(current(request)["name"], batch_id)

    @app.post("/api/batches/{batch_id}/{action}")
    async def batch_action(request: Request, batch_id: str, action: str):
        actor = current(request, True)["name"]
        require(action in BATCH_ACTIONS, "Unknown batch action", 404)
        data = await body(request)
        db = store(request)
        from starlette.concurrency import run_in_threadpool
        if action == "tally":
            return await run_in_threadpool(db.tally_batch, actor, batch_id)
        return await run_in_threadpool(getattr(db, BATCH_ACTIONS[action]), actor, batch_id, data)

    @app.post("/api/rules/preview")
    async def preview_rule(request: Request):
        # No store mutation or draft storage. Publication always reads the clause again.
        from .rules_en import reading, source, preview_digest
        actor = current(request, True)
        require(actor["role"] in ("analyst","auditor"), "Analyst or auditor required", 403)
        clause = source(await body(request))
        require(isinstance(clause, str) and 1 <= len(clause.strip()) <= 500,
                "Provide a clause of at most 500 characters")
        clause = clause.strip()
        return dict(reading(clause),clause=clause,
                    clause_digest=preview_digest(clause))

    @app.get("/api/rules")
    def rule_board(request: Request):
        return store(request).rule_board(current(request)["name"])

    @app.post("/api/rules")
    async def rule_opinion(request: Request):
        from starlette.concurrency import run_in_threadpool
        name=current(request,True)["name"]
        result = await run_in_threadpool(store(request).rule_opinion, name, await body(request))
        return {"seq":result["seq"]}

    @app.get("/api/migration")
    def migration_status(request: Request):
        return store(request).migration_status(current(request)["name"])

    @app.get("/api/integrity")
    def integrity_history(request: Request):
        return store(request).integrity_history(current(request)["name"])

    @app.post("/api/integrity")
    async def integrity_action(request: Request):
        actor = current(request, True)["name"]
        data = await body(request)
        from starlette.concurrency import run_in_threadpool
        return await run_in_threadpool(store(request).integrity, actor, data)

    @app.get("/api/audit/cases/{batch_id}")
    def audit_case(request: Request, batch_id: str):
        return store(request).export_case(current(request)["name"], batch_id)

    @app.get("/api/audit/{kind}")
    def audit(request: Request, kind: str):
        actor = current(request)["name"]
        db = store(request)
        if kind == "checkpoint":
            return db.checkpoint(actor)
        if kind == "bundle":
            return db.export(actor)
        raise RuleError("Unknown audit export", 404)

    return app

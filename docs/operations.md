# Pilot operations

## Roles and boundary

Use separate named accounts for the analyst, each panel member, and each independent auditor. A reviewer sees their own ballot until voting is sealed. The analyst sees response counts. The full audit export is held while any ballot remains open. An auditor may export an independently verifiable scoped packet for a closed case stored with the scoped event format without closing other votes. The application prevents access to unassigned batches for reviewers. In internal batches, a confirmed domain restriction prevents substantive participation and blocks registration of an affected allocation until the case is resolved. Auditor and analyst accounts are workspace-wide. Keep one database per organisational unit that needs separate visibility. The service operator and backups have database-level access.

The workbench separates proposals and confirmation for assessment revisions, integrity restrictions and classification of legacy restrictions. A correction after registration or a new policy clause requires a proposal, an independent auditor and an analyst registration. See [governance and EVM checks](governance.md). First assessments and password resets are not dual-confirmed in the application. An operational password reset must follow the organisation's offline two-person procedure, and every reset leaves a trace: the append-only ledger records a `password_reset` event naming the administrator who performed the reset, the target account and the time.

Start in shadow mode with a selected, authorised, pseudonymous historical or prospective workflow. Store the underlying credit report and formal investigation file in the organisation's controlled archive. Use the application to record a stable source ID, externally supplied comparable score, policy version, budget and each decision's supporting evidence. The software has no direct money transfer or banking-system permissions.

## Controlled team access

The supplied server binds only to loopback. For a team pilot, the institution can place a managed HTTPS reverse proxy on the same host and forward to `127.0.0.1:8765`. Restrict network ingress and trusted host values to the specific internal hostname. Use `credreview --db pilot.sqlite3 serve --cookie-secure=always --trusted-host pilot.example.internal` behind that proxy (`--https-cookie` remains as a deprecated alias for `--cookie-secure=always`). The Secure cookie attribute is a deployment-level decision taken from the startup options and the bind address — `--cookie-secure=auto` (the default) marks cookies Secure whenever the service is not bound to loopback — and it is never derived from the request Host header, which a reverse proxy can forward arbitrarily. Leave the default training database and shared password on an isolated machine; the demo password is for training only and must be changed for any real shadow pilot. Rate limiting in the reference application is per observed IP and per account name. A proxy typically appears as one IP. Deploy an institution-managed rate limit and identity controls as required by the pilot owner. Use OS-level least privilege and encrypted backups. Restrict evidentiary exports to authorised investigators, including when exporting to an offline witness.

For backup, use the SQLite backup interface rather than copying a busy database. For example, from a controlled terminal:

```bash
python -c "import sqlite3; s=sqlite3.connect('file:pilot.sqlite3?mode=ro', uri=True); d=sqlite3.connect('pilot-backup.sqlite3'); s.backup(d); d.close(); s.close()"
```

Keep a recent checkpoint with a separate custodian and periodically restore the backup in an isolated environment. Access to the host or SQLite file can bypass application controls. Treat the externally witnessed checkpoint as an integrity signal for the covered prefix. The reference implementation is a single-workspace application. Enterprise identity federation, bank-wide tenancy, and independent production assurance remain outside this release.

## HTTP interface

The browser uses JSON at `/api`. Login takes `username` and `password`. Protected changes require the HttpOnly session cookie and the `X-CredReview-CSRF` token returned by `/api/me` or login. The application uses blind ballots until tally, a scoped reviewer role, and current authorisation IDs to reject stale registration attempts.

| Endpoint | Purpose | Roles (server-side guard) |
| --- | --- | --- |
| GET /api/health | Process and version check | Unauthenticated |
| POST /api/login, POST /api/logout, GET /api/me | Session management | login: unauthenticated; logout/me: any signed-in account |
| GET /api/users | Role-scoped user listing | admin (all accounts); analyst and auditor (reviewer list only) |
| POST /api/users/{create,password,status} | User administration | admin |
| GET /api/batches | Browse candidate batches | analyst, auditor, reviewer (reviewer sees assigned batches only) |
| POST /api/batches | Freeze new candidate inputs | analyst |
| GET /api/batches/{id} | Role-scoped case review | analyst, auditor, reviewer (reviewer sees assigned batches only) |
| POST /api/batches/{id}/ballot | Vote or recuse with prior sequence for correction | reviewer |
| POST /api/batches/{id}/tally | Freeze equal/adaptive tally | analyst |
| POST /api/batches/{id}/authorise | Independent review disposition | auditor |
| POST /api/batches/{id}/challenge | Challenge an unreleased authorisation | analyst, auditor |
| POST /api/batches/{id}/release | Registration of the approved recommendation | analyst |
| POST /api/batches/{id}/propose-revision | Propose a decision correction or prospective policy version | analyst, auditor |
| POST /api/batches/{id}/review-revision | Approve or dismiss a pending proposal | independent auditor |
| POST /api/batches/{id}/register-revision | Record a current approved change, checking EVM state if enabled | analyst |
| POST /api/batches/{id}/withdraw-revision | Withdraw a pending change with reasons | proposer |
| POST /api/batches/{id}/cancel | Cancel an unissued batch | analyst, auditor |
| POST /api/batches/{id}/assess | Record or revise an evidence-based finding | auditor |
| POST /api/batches/{id}/outcome | Record a distinct outcome observation | analyst, auditor |
| GET /api/migration | Migration state of pending legacy restrictions | analyst, auditor (auditor also sees the pending list) |
| GET /api/integrity, POST /api/integrity | Formal dual-account restriction and restoration | auditor |
| GET /api/audit/cases/{id} | Export a selected closed case and its opaque verification path | auditor |
| GET /api/audit/{bundle,checkpoint} | Authorised evidence or portable prefix reference | auditor |

Server-side state transitions run in SQLite transactions. Attribution to an authenticated user is an application record. A bank can map it to its separately managed approvals and identity policy. A batch's recorded external register number records a handoff. Determine the institution's appeal window before that handoff. For a case already issued, use the institution's remediation process and retain the original audit trail.

## Shadow-pilot report fields

Record number of cases and exception types, share with usable evidence, adjudication disagreements, time to reproduce and close an exception, count of supported exceptions retained, count of unsupported allocations corrected before handoff, and any access or verification failure. Report the case selection process, operating period and unknown decisions. A randomised or otherwise identified evaluation is needed before attributing a reduction in losses or misconduct to the software.


## Migrate an existing database

Back up the database before opening it with the current release. A confirmed legacy restriction without a data class blocks opening and registration in the affected institutional domain until it is linked to a classified restriction with independent confirmation, or its removal is independently confirmed through the ordinary restoration workflow. The original case remains in the ledger. Classification inherits its reviewer and domain, and records the chosen data class plus supporting archive reference. Each confirmation is checked against the current migration state inside the write transaction. Existing unlinked 0.1.1 restrictions are evaluated separately and require a documented reconciliation where applicable.

## Windows acceptance

The workflow in `.github/workflows/ci.yml` is configured for Windows and Linux. Its Windows job installs the wheel through the packaged launcher, uses Chromium to import and exercise the sample CSV, exports evidence, then backs up and reads the restored database. This workflow is supplied for execution on a Windows runner. The local acceptance of this release took place in Linux.

For migration acceptance with the previous 0.1.0 release, run `tests/create_legacy_fixture.py DATABASE` with the 0.1.0 Python package on the import path. Start the current server against the resulting synthetic database. Run `python tests/check_migration_browser.py BASE_URL DATABASE CHROMIUM_PATH` with the current package installed and Playwright available. The acceptance exercise uses only disposable training data.

## Revision payloads

Use the registered case's `revision_head` as `base` when proposing. Send `topic`, `reason`, `reference` and either `kind=decision` with `candidate` (null for withholding), or `kind=policy` with a fresh `policy` label and `clause`. Review requires `proposal` set to the proposal sequence, a boolean `approve`, a reason and an evidence reference. Withdrawal uses that proposal sequence with a reason and reference. Registration takes `authorisation` set to the current approved review event sequence and a new `reference`. Case responses preserve `release` and expose `effective` separately. External consumers must read `effective` to see the current decision. The initial record is never overwritten.

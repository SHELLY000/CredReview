# CredReview v0.3.11 — Independent inspection report (round 6)

Date: 2026-12-20. Scope: a fresh, independent review of the complete v0.3.11
package. No conclusion from earlier rounds was reused. Source, CLI, gate,
evidence chain, web routes, conditions, observations, rules engine, audit,
research, tests, manuscript, live documents, start-up scripts, browser evidence
and the installed wheel were all revisited.

## Executive summary

The functional core is stable. The full suite passes **160/160** (Windows
Python 3.13, local `.deps`), and both browser acceptance orders pass with no
uncaught page errors. Rule-conflict probes, including the custody axis, behave
as designed. No new functional defect was found in voting, weighting, evidence
chain, gate verification or input validation.

Four *version-consistency* defects remain. They are user-visible or affect
distributable artefacts, but none changes a decision outcome. One is a
release-blocking presentation defect (F55); two are P2 documentation defects
(F56, F57); one is a P3 workspace-hygiene item (F58).

## Findings

### F55 — P1 (release-blocking): the workbench UI still brands itself v0.3.9

- Evidence: `credreview/static/app.js:132`
  `root.innerHTML = '<header><div class="bar"><div class="brand">CredReview v0.3.9 <em>授信审批复核</em></div> ...'`
- The same string is shipped inside `dist/credreview_workbench-0.3.11-py3-none-any.whl`
  (`credreview/static/app.js` in the wheel), so every user who starts the
  workbench sees "v0.3.9" while `/api/health` and the package metadata report
  v0.3.11. This is a direct contradiction in the running product.
- Root cause: the earlier version sweep updated source metadata, documents,
  scripts and the manuscript, but did not cover the front-end brand string or
  rebuild the wheel from the corrected source.
- Fix: change the brand string to v0.3.11 (or derive it from `/api/health`,
  which already returns `__version__`); rebuild the wheel; verify the string
  inside the wheel. `build/lib/credreview/static/app.js` is a stale build
  artefact and should be regenerated or removed from the delivery view.
- Acceptance: UI brand, `/api/health`, wheel METADATA and `__version__` all read
  v0.3.11; no `v0.3.9` remains in any live interface file.

### F56 — P2: the standalone reviewer demo still presents v0.3.9

- Evidence: `CredReview_Reviewer_Demo.html:172` brand text
  `CredReview v0.3.9`, and line 427 bilingual descriptive text
  "This simulation uses CredReview v0.3.9" / "本演示使用 CredReview v0.3.9".
- This HTML is a primary deliverable: it is referenced by README (lines 9, 31,
  77), the manuscript (Data availability) and the user manual (lines 70, 78).
- Must be preserved: the embedded fixture's `code_version: "0.3.9"` and
  `protocol: "matched-3to1-v4"` match `reproduction/experiment_3to1.json`
  exactly. They are historical provenance of the recorded run and MUST NOT be
  changed — altering them would break reproducibility.
- Fix: update only the three human-facing version strings (brand + two
  language variants of the description), leaving the fixture untouched.
- Acceptance: displayed version reads v0.3.11; fixture `code_version` remains
  0.3.9 and still matches the archived reproduction file.

### F57 — P2: manuscript Data availability cites the old wheel filename

- Evidence: manuscript paragraph 57 (v0.3.11 file) reads
  `dist/credreview_workbench-0.3.9-py3-none-any.whl and CredReview_Reviewer_Demo.html ...`.
- The narrative version references were corrected to v0.3.11 in an earlier
  round, but this concrete artefact filename was missed; the actual delivered
  file is `dist/credreview_workbench-0.3.11-py3-none-any.whl`.
- Fix: replace the filename with the v0.3.11 wheel; keep the
  "permanent version-specific link to be inserted after archiving" placeholder
  as is (DOI/link must not be pre-filled).
- Acceptance: no `0.3.9` in the manuscript body; the cited wheel exists.

### F58 — P3: acceptance-run temporary files left in the workspace

- Evidence: `browser-demo.sqlite3` and three `browser-demo.sqlite3.pre-*`
  backups, plus `tests/check_browser.py.bak-f51`, all created during the
  round-6 browser verification.
- These are transient test artefacts, not part of the deliverable. They inflate
  the package and can confuse a reviewer about which database is live.
- Fix: remove from the delivery view (retain `browser-run/round6-*`, which is
  the archived evidence). No source or test change required.
- Acceptance: no `browser-demo.sqlite3*` or `*.bak-*` at the package root/tests.

## Explicitly preserved (do not change)

- `docs/TESTING-v0.3.9.md`, `docs/TESTING-v0.3.10.md` — historical validation
  records.
- `reproduction/*.json` and the demo fixture `code_version: 0.3.9` — provenance
  of historical runs.
- `chain/package-lock.json` entries `0.3.9` — third-party dependency
  `@jridgewell/trace-mapping`, unrelated to the project version.
- `.v039_backup/`, `.v0310_backup/`, `.v0311_backup/`, `.v0311_full_backup/`
  — rollback snapshots.

## Verification performed

- Full suite: 160/160 passed (`PYTHONPATH=".deps;." python -m unittest discover -s tests`).
- Browser acceptance: normal and `--alternate-order` runs both passed; 77 events and
  four publications per run; no uncaught page errors.
- Rule conflict probes: custody axis (`must not be filed` vs `Keep documents`)
  correctly returns `unknown`; unrelated evidence checks stay `compatible`.
- Version consistency scan across all live files, wheel metadata, egg-info,
  manuscript XML and the demo HTML fixture.

## Recommendation

Execute F55 + F56 + F57 together as the v0.3.12 version-consistency release;
handle F58 as a workspace tidy-up in the same round. Rebuild the wheel after
F55. No algorithmic change is needed, so the 160-test suite and both browser
orders should be re-run only as release confirmation, not as defect repair.

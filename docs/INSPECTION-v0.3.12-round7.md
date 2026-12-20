# CredReview v0.3.12 — Independent inspection report (round 7)

Date: 2026-12-20. Scope: a fresh, independent review of the complete v0.3.12
package. No conclusion from earlier rounds was reused. This round focused on
angles not previously examined in depth: integrity of the files rewritten in
round 6, the research and experiment engines, the evidence-chain replay
validator, governance independence rules, the front-end CSV/amount parser,
reproducibility of archived results, and the CLI command surface.

## Executive summary

**No new defect was found.** The package is internally consistent and the
round-6 rewrites did not damage file integrity. All functional checks passed:
160/160 unit tests, offline verification of all eight ledger traces embedded in
the standalone demo, and a byte-for-byte reproduction of the archived
3-to-1 experiment summary.

Four items are recorded below as observations, not defects. None requires a
code change; two are documentation clarifications that the owner may elect to
make, and two are explicit non-changes that must be preserved.

## Findings

### O1 — Informational: no defect in the round-6 rewrites

- `CredReview_SoftwareX_Manuscript_v0.3.12.docx`: zip integrity OK, 23 parts,
  part set identical to the pre-edit backup, `document.xml` present.
- `CredReview_Reviewer_Demo.html`: well formed (single matched `<script>` pair,
  closing `</html>`), fixture parses as JSON, embedded Python extension source
  parses as Python and is **byte-identical** to `credreview/experiment_3to1.py`.
- The demo's brand, bilingual description and fixture `code_version` are in the
  intended state (v0.3.12 display, 0.3.9 provenance).
- No action required.

### O2 — Informational: archived results reproduce exactly

- `python -m credreview experiment-3to1` was rerun into a temporary directory.
  `protocol`, `data_class`, `candidates`, four `cases` and four `denial_cases`
  matched `reproduction/experiment_3to1.json` with **0 field differences**.
  Only `code_version` differs (0.3.12 for the fresh run, 0.3.9 in the archive),
  which is correct provenance behaviour.
- All eight ledger traces embedded in the demo (`rank` × 4 scenarios,
  `deny` × 4 scenarios) passed `verify_bundle()` and `replay_batch()` against
  the current v0.3.12 code.
- No action required.

### O3 — Optional clarification: "eight traces" wording

- The demo description says "reproduce the eight traces" / "复现八组记录".
  The fixture stores them as `traces.rank` (4 scenarios) and `traces.deny`
  (4 scenarios), i.e. 2 × 4 = 8. The wording is accurate; the nesting simply
  is not explicit in the text.
- Optional: state "eight traces (rank and denial × four scenarios)" if a
  reader could otherwise expect eight top-level entries. No functional need.

### O4 — Preserved by design (do not change)

- Demo fixture `code_version: 0.3.9`, `reproduction/*.json`
  `code_version/spec_version: 0.3.9`, historical validation records
  `TESTING-v0.3.9/0.3.10/0.3.11.md`, old wheels in `dist/`, and third-party
  dependency versions in `chain/package-lock.json` are provenance records.
  Changing them would break reproducibility.

## Verification performed

- Full suite: **160/160 passed** (Windows Python 3.13, local `.deps`).
- Integrity: docx zip test and part-set diff; HTML script-tag balance, JSON
  fixture parse, embedded Python `ast.parse` and source equality.
- Reproducibility: full 3-to-1 experiment re-run and field-by-field diff;
  offline verification and replay of all eight embedded ledgers.
- Engines reviewed line by line: `research.py` (simulation/pooling/paired
  analysis), `experiment_3to1.py`, `core.py` `_validate_chain`/`verify_bundle`,
  `governance.py` (proposal, independence, staffing), `observations.py`,
  `conditions.py`, `rules_en.py`, `audit.py`, `gate.py`, `evidence.py`,
  `web.py`, `__main__.py`, and front-end `app.js` (CSV parser, amount parser,
  form/action mapping).
- CLI surface: `keygen` + SPKI fingerprint computed; `preflight` produced the
  expected structured conflict report on a historical fixture (exit 1 is the
  documented "issues found" signal). Earlier failed CLI probes were caused by
  passing the wrong file types or incomplete test stubs, not by defects.
- API surface: all documented endpoints map to actual routes; the two UI-only
  form names (`changeDecision`, `changePolicy`) correctly map to the
  `propose-revision` action.
- Wheel: 32 entries, no tests/backup directories, METADATA and packaged
  `__version__`/brand string all v0.3.12.
- Document version consistency: all live documents v0.3.12; old-version hits
  limited to backup directories, third-party changelogs and historical records.

## Recommendation

No next-round code change is warranted. v0.3.12 is recommended as the release
candidate. If the owner wants the O3 wording clarified, that is a one-line
documentation edit in the standalone demo and does not require a version bump
or wheel rebuild.

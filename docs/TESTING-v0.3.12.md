# CredReview v0.3.12 validation record

v0.3.12 is a version-consistency release. It changes no decision algorithm.
The independent inspection that motivated it is archived in
`INSPECTION-v0.3.11-round6.md`.

| Check | Observed result | Evidence under reproduction/ or browser-run/ |
| --- | --- | --- |
| Source suite | 160 tests passed on Windows Python 3.13 with local `.deps`. | Run `python -m unittest discover -s tests` |
| Syntax | `py_compile` on all `credreview/*.py` and `chain/*.py`; `node --check` on `app.js`. | Command output |
| Installed wheel | `credreview_workbench-0.3.12-py3-none-any.whl` METADATA `Version: 0.3.12`; packaged `__version__ = "0.3.12"`; packaged brand string `CredReview v0.3.12` with no `v0.3.9` remnant. | `dist/` |
| F55 interface version | Workbench brand rendered as `CredReview v0.3.12` in the live browser screenshot; `/api/health` returned `{"ok":true,"version":"0.3.12"}`. | `browser-run/round7-v0312-*/workbench.png` |
| F56 standalone demo | The three human-facing version strings read v0.3.12; the embedded fixture still records `code_version: 0.3.9` and `protocol: matched-3to1-v4`, matching `reproduction/experiment_3to1.json`. | `CredReview_Reviewer_Demo.html` |
| F57 manuscript | Data availability cites `dist/credreview_workbench-0.3.12-py3-none-any.whl`; no `0.3.9`/`0.3.10`/`0.3.11` in the manuscript body. | `CredReview_SoftwareX_Manuscript_v0.3.12.docx` |
| Live workbench, normal order | Chrome 160 with Playwright 1.66. 77 events, four publications; both stale submissions returned HTTP 409; no uncaught page errors. | `browser-run/round7-v0312-1797745107/` |
| Live workbench, alternate order | Same checks with the over-budget score reduced. 77 events, four publications; evidence attribution retained; no uncaught page errors. | `browser-run/round7-v0312-alt-1797745281/` |

## Changes

F55: the workbench brand string in `credreview/static/app.js` was updated from
v0.3.9 to v0.3.12 and the wheel was rebuilt, so the running interface, the
package version and the health endpoint now agree.

F56: the standalone reviewer demo's brand and bilingual description were
updated to v0.3.12. The recorded fixture was deliberately left at code_version
0.3.9 because it is the provenance of the archived experiment.

F57: the manuscript's Data availability section now cites the v0.3.12 wheel.

F58: acceptance-run temporary databases and the test-script backup were
removed from the delivery view; the browser evidence archives were retained.

## Preserved by design

Historical validation records (`TESTING-v0.3.9.md`, `TESTING-v0.3.10.md`,
`TESTING-v0.3.11.md`), archived reproduction JSON, the demo fixture's
`code_version`, and third-party dependency versions in `chain/package-lock.json`
were not changed.

## Scope note

No algorithm changed in this release, so the 160-test suite and both browser
orders are release confirmation rather than defect repair. macOS, hosted CI,
real institutional deployments and a public blockchain remain outside this
run. The contract exercise used a local development chain.

# CredReview v0.6.2 verification

Local verification on 26 December 2026 used Linux x86-64 and CPython 3.12.16. [Run logs](../reproduction/validation/v0.6.2/) use shortened paths. For simulations and public records the logs retain command and check output, with generated JSON reported separately under reproduction/. Prior versions of the test record are historical.

## What changed

With an active prohibition on verifying invoices, protocol 13 accepted “File documents & immediately verify invoices.” Protocol 14 asks for separate instructions. Publication and preview use the same check. The parser recognises 29 verbs and can misread words used as nouns. Unfamiliar wording requires human judgement. Passing these constructed trials does not measure accuracy on unrestricted English.

| Check | Observed result |
|---|---|
| Source and wheel | The same 233 tests passed twice. One run imported src and the other imported a wheel installed into a separate target outside the project. Both used the host dependencies. All 35 wheel files under credreview/ matched the source. |
| Rule trials | [74 of 74](../reproduction/extra.csv) matched the specified outcome across 72 distinct ordered pairs. 45 stopped before a notice was written and 29 completed scripted review and follow-on registration. Of the 16 U-series cases, ten stopped and six completed. |
| Preview and submission | U01–U04 returned HTTP 409 in preview. Direct publication also failed without changing the log. The unit suite checks 11 forms of intervening text against each of 29 verbs. |
| Historical replay | 30 protocol 10 exports replayed, including 11 unresolved pairs and three split instructions. All three protocol 12 and four protocol 13 examples replayed 46 events each. Preflight flagged rule 36 in all seven. |
| Migration | In a separate v0.6.1 database, opening a batch was blocked until a supervised replacement was registered. The first 39 events were preserved. Batch C opened at event 46 and registered at event 52. The [mixed ledger](../reproduction/protocol13/repaired.json) and U01–U04 are separate synthetic runs. |
| Rule boundaries | 625 monetary comparisons gave 395 conflicts and 230 compatible pairs. Additional checks covered 841 cent pairs, 100 scope pairs, 18 invalid specifications and 26 English controls. |
| Calendar and voting | Both observation calendars were tested at five times including New Year midnight. The voting matrix covered 625 patterns. |
| Public records | 50 of 56 motions were comparable and all 50 matched. The constant affirmative baseline matched 49. All 420 controlled edits were checked. QtWebEngine ran 90 filter combinations across both languages on the local minutes report. |
| Research | Two runs matched the saved 3–1 and simulation summaries. The checks covered 103,680 strategy records and 23,040 four-member cases. With ties aligned, scikit-learn 1.8.0 agreed on 46,080 tallies. Both Node DOM paths passed 260 report selections each. |
| Delay | 92,160 policy choices, 312 summary cells and 7,680 one-round matches verified. |
| Archived blockchain example | Offline verification covered 34 events, including witnesses at 21, 27 and 34. The transactions belong to v0.3.13. No RPC request or new deployment was needed for this replay. |

The workflow is configured for Windows and Ubuntu with Python 3.11 and 3.12. No remote CI, native Windows launcher test, full Chromium session or new blockchain deployment is claimed here. The FastAPI test client emitted a deprecation warning for httpx. The tested versions remain pinned in requirements-tested.txt.

## Reproduce from the project root

After installation, run the three commands at the start of [the minutes guide](minutes.md). You can run the contents of tests/check_minutes_ui.js in the browser console on the bundled, unmodified minutes.html. It checks the rendered rows, source links, enabled state of the export control, language and search. It does not click through or verify the file downloaded by the browser.

Use Node.js for the JavaScript checks. For the optional tally comparison install scikit-learn 1.8.0 and NumPy 2.3.5, then run `python scripts/compare_sklearn.py fresh` after evaluation. Start in a clean virtual environment, with Python 3.11 or newer. Run without Python optimisation so assertions remain active. Use a new output directory.

```bash
python -m pip install -c requirements-tested.txt ".[test]"
python -m pip check
python -m unittest discover -s tests -v
credreview evaluate --out fresh
python tests/compare_summary.py fresh/summary.json reproduction/summary.json
python tests/check_study.py fresh
node tests/check_report.cjs fresh/tie_study.html
node tests/check_report.cjs fresh/tie_study.html --fallback
credreview replay-panel src/credreview/examples/panel.csv --first-round 2 --out panel-output
credreview delay-study --out lag-output
python tests/check_delay.py lag-output fresh
python scripts/render_delay.py lag-output
node tests/check_delay.cjs lag-output/delay.html
credreview experiment-3to1 --out three
python tests/compare_summary.py three/summary.json reproduction/experiment_3to1.json
python tests/check_controlled_pairs.py
python tests/check_upgrade.py
python tests/check_boundaries.py
python tests/check_vote_matrix.py
python tests/check_amount_matrix.py > fresh/amount_matrix.csv
python tests/check_english.py fresh/english_controls.csv
python tests/check_scope.py
python scripts/check_amounts.py
```

For fresh wheel verification, use a second virtual environment, install the wheel plus httpx with the same constraints and run unittest discovery outside the source tree, pointing -s to the full tests path. Run `python /path/to/tests/check_weights.py` from a fresh, empty working directory. Tests use the repository fixtures. Both the source and wheel are required for a full distribution check.


To exercise the archive checks directly, run the following commands from the distribution root after installation.

```bash
credreview preflight reproduction/protocol13/U01.json
credreview preflight reproduction/protocol13/repaired.json
python tests/check_release.py
python scripts/verify_distribution.py
```

The first preflight lists rule 36 for repair and deliberately returns a nonzero status. Run the remaining commands individually. The second should show no remaining split. The [governance guide](governance.md) describes how to repair a rule when there is no open batch under its successor policy.

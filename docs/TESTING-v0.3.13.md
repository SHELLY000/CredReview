# CredReview v0.3.13 validation record

20 December 2026 · Local release candidate · Synthetic review cases and historical replay

## What the checks establish

| Question | Result | Evidence in reproduction/ |
| --- | --- | --- |
| Can the current implementation read old decisions? | 30 of 30 v0.3.9 bundles replayed. A separate 77-event v0.3.12 browser export also verified. | protocol10/, history-v0.3.12.json |
| Which old rules need attention? | Preflight cleared 19 exports, flagged eight unresolved pairs and identified three further exports needing a split. These last three also appear in the unresolved list. | protocol10/archive.csv |
| Can an operator continue after an upgrade? | Each trial retained its entire 46-event history. D1d continued immediately to event 53. D1b and S2 stopped without writing, then reached event 59 after a supervised replacement. | transition-D1d.json, transition-D1b.json, transition-S2.json |
| Do equivalent duties on different objects get the same treatment? | All 30 original paired checks and four further object controls agreed with expected outcomes. 18 stopped without an extra entry, 16 registered and were inherited. D2d and D4d repeat one input pair. | extra.csv |
| Are controlled rule and boundary checks stable? | 26 English proposals, 625 amount pairs, 841 cent-boundary pairs, 100 scope pairs and 18 malformed specifications gave the expected results. | english_controls.csv, amount_matrix.csv, cents.csv, scopes.csv |
| Can a failed build be corrected? | Chromium rejected 10.123, cleared the field, restored and checked the old text on request, then accepted manual entry after a second failure. Stale replies and registrations returned HTTP 409. | browser_acceptance.json, browser-evidence.json |
| Does applicant order affect the evidence? | Two display orders, each with 77 events, retained REF-002 for LC-012. Each backup reopened with original LC-018, revised LC-012 and successor DEMO-RULE-v2. | browser-alternate.json, browser-evidence.json |
| Does the offline demonstration reproduce the cases? | A through D, two fourth-reviewer positions and two languages yielded 16 views. The 390-pixel layout, notice exercise, inconsistent evidence warning and recorded chain replay were checked. | scope_demo.json, amounts.json, gate/ |
| Are experimental results reproducible? | Both independent reruns passed the existing summary comparator including version fields. The historical run verified 1,759 events in 250 batches. The four-member voting grid had 369 pending and 256 registered outcomes. | summary.json, experiment_3to1.json, historical_batches.csv |
| Does the optional contract exercise run? | A disposable Ganache chain completed the 34-event example and three registrations. A separate local EVM test also passed. | gate/gate-run.json, gate/gate-ledger.json, evm_local.json |
| Does the package run outside the source tree? | The source and wheel each passed the same 164 unit tests. The wheel run used cp1252 standard streams. | test_results.txt |

These are selected regression cases. Counts overlap and cannot be added to estimate an accuracy rate. Versions sharing protocol 10 cannot be distinguished by that number alone. Historical verification and present-day approval to reuse a rule are separate checks. All browser data are synthetic. The archived protocol 10 fixtures are independent of the three fresh database upgrade trials.

## Reproduce from the project root

Use a fresh Python environment. The first install includes test dependencies. To test the wheel separately, install the file in dist/ with httpx in a second environment, change to a directory outside this repository and point unittest discovery at the absolute tests directory.

```bash
python -m pip install ".[test]"
python -m unittest discover -s tests -v
python tests/check_upgrade.py
python tests/check_controlled_pairs.py
python tests/check_boundaries.py
python tests/check_english.py english.csv
python tests/check_vote_matrix.py
python tests/check_scope.py
python scripts/check_amounts.py
python tests/check_amount_matrix.py > amount-grid.csv
credreview evaluate --out reproduction-output
python tests/compare_summary.py reproduction-output/summary.json reproduction/summary.json
credreview experiment-3to1 --out three-to-one-output
python tests/compare_summary.py three-to-one-output/summary.json reproduction/experiment_3to1.json
```

The comparison script excludes environment and generation time. It retains all version fields. The earlier v0.3.9 summaries are separate in history-v0.3.9. The new tests write additional/extra.csv and grids/*.csv in the current directory. Use a UTF-8 output stream for the amount grid.

For the browser test, create a new training database and start the service in one terminal. Use the training credentials only on an isolated local machine.

```bash
credreview --db smoke.sqlite3 demo --seed
credreview --db smoke.sqlite3 serve
```

In a second terminal, run the browser and verify the internal event sequence.

```bash
python -m pip install playwright
python -m playwright install chromium
python tests/check_browser.py --out browser-run
credreview verify browser-run/browser-evidence.json --allow-prefix
```

For the second order, stop the service, use a new database filename in both server commands, and run the browser script with `--alternate-order --out browser-run-2`. The prefix check cannot establish completeness against an independent witness. See the evidence guide for witnessed verification and the governance guide for the local chain.

## Environment and limits

Linux, Python 3.12.16, SQLite 3.55.0 and Chromium 141. Ganache used its JavaScript fallback. Native Windows, macOS, Python 3.11 and hosted Actions remain unverified for this build. The Windows smoke script now seeds both training cases before invoking the launcher. The browser check on Linux exercised the same seed path. No public chain, real credit allocation, field performance, or effect on reviewer integrity was tested. No release tag or version DOI was created.

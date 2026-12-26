# Validation of CredReview 0.6.0

21 December 2026. Linux x86-64, CPython 3.12.16, SQLite 3.55.0. The source installation and the bundled wheel used separate virtual environments with the same six constraints in `requirements-tested.txt`. Local wheels supplied the dependencies offline. Setuptools 84.2.1 built the wheel. The declared minimum build version was not separately tested. Installation from a public index was not tested.

| Check | Observed result |
|---|---|
| Unit and integration suite | Same 222 tests passed in each environment. The wheel ran outside the source directory. A Starlette deprecation warning concerns the test client. |
| Distribution | All 35 entries under credreview/ in the wheel match the package tree byte for byte. Both pip checks passed. |
| Public motions | Recount of all 56 motions against their coding and all 420 controlled edits by a separate Python implementation. See [provenance](public-records.md) and [replay instructions](minutes.md). The checks share the same source records. |
| Browser workflow | Headless QtWebEngine 5.15.2, Chromium 83 engine on Linux. The v0.5.0 batch form failed during initialisation. The new version completed a training case and passed 90 combinations of public report filters in two languages plus search and reset. |
| Rule publication and opening | 46 tests, 45 distinct ordered input pairs. 26 stopped and 20 registered and carried forward. Of 12 protocol 12 tests, eight stopped and four proceeded. A separate set of 26 English proposals produced 16 stops and 10 registrations. |
| Historical ledgers | All 30 protocol 10 exports replayed. Eleven had unresolved pairs and three of these also required splitting. The extra protocol 11 fixture preserves 46 events and flags rules 23 and 36 at current preflight. |
| Thresholds | 625 operator/amount pairs, including 395 conflicts. All 841 cent pairs and 100 scope pairs agreed with expected results. Eighteen invalid specifications rejected. |
| Votes | 625 patterns, 369 pending and 256 registered after authorisation, including 54 positive ties. Thirty-two opening weights and eight additional sensitivity runs checked. |
| Research | Original 103,680 strategy rows retain their choices and historical and pooled totals. The tie analysis recount covers 23,040 scored case records and 1,820 summary rows including seed, phase, cohort and pooled views. The 349 shared potential errors on the fixed arm of imperfect_four have blank actual-error fields. |
| Delayed feedback | Six lags on 24 panels. An independent integer recount checked 92,160 policy choices and 312 aggregate cells. At lag one, 7,680 scored rounds matched the original replication. |
| Negative controls | Replacing one strategy row by a duplicate and inserting a nested metadata key both caused rejection. Missing vs null and true vs 1 are distinguished. |
| Second implementation | scikit-learn 1.8.0 with NumPy 2.3.5. Among 46,080 proposal comparisons, 5,854 default differences reflected ties. Zero differences remained after returning ties as unresolved. No workflow functions were benchmarked by that library. |
| Local service | HTTP health, static assets, login and seeded-case preflight succeeded. Unseeded case preflight correctly failed. Node checked 260 tie-report selections plus 312 bilingual delay-report selections and 52 CSV exports with a minimal DOM stub. |

## Reproduce from the project root

After installation, run the three commands at the start of [the minutes guide](minutes.md). You can run the contents of tests/check_minutes_ui.js in the browser console on the bundled, unmodified minutes.html. It checks the rendered rows, source links, enabled state of the export control, language and search. It does not click through or verify the file downloaded by the browser.

Start in a clean virtual environment, with Python 3.11 or newer. Run without Python optimisation so assertions remain active. Use a new output directory.

```bash
python -m pip install -c requirements-tested.txt ".[test]"
python -m pip check
python -m unittest discover -s tests -v
credreview evaluate --out fresh
python tests/compare_summary.py fresh/summary.json reproduction/summary.json
python tests/check_study.py fresh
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

The paired solver check and plot are optional. Install the extra dependencies separately. The following settings were used for the scikit-learn comparison.

```bash
python -m pip install scikit-learn==1.8.0 numpy==2.3.5 matplotlib
python scripts/compare_sklearn.py fresh
python scripts/plot_memory.py fresh fresh
python scripts/plot_delay.py lag-output fresh
```

Check the original browser workflow only with disposable training data. Install Playwright and Chromium, create a fresh database with `credreview --db acceptance.db demo --seed` and serve it with `credreview --db acceptance.db serve`. From another terminal, run `python tests/check_browser.py --preflight-only` and then `python tests/check_browser.py --out browser-run`. The first command checks the two case states without requiring Chromium. The second changes the training database. Use another fresh database when changing applicant order.

## What was not rerun

The previous browser and Ganache recordings remain regression inputs. For this release, an additional headless QtWebEngine run on the loopback server exercised the new-batch form on a disposable database. The engine logged headless graphics and device warnings but completed the DOM checks. This did not run the full Playwright suite, a new Ganache deployment, a fresh UCI download, native Windows or macOS, a remote workflow or an institutional pilot.

To repeat the new case, seed a fresh training database. As analyst, create B-CHECK with policy POLICY-01, budget 120000, synthetic classification, reviewers 1–3 and eligible ID/score/amount_minor/source rows LC-018/1800/10000000/TEST-018, LC-012/1200/9000000/TEST-012 and LC-021/2100/15000000/TEST-021. Log out between roles. Reviewer1 chooses LC-012 and reviewer2 and reviewer3 choose LC-018, each with REF-PUBLIC-TEST and a reason. The analyst tallies LC-018. Audit1 upholds it with a reason and AUDIT-CHECK-001. The analyst registers LC-018 with REGISTER-TEST-001. The recorded trace is in reproduction/validation/qt-workflow.log. Use only the training credentials supplied in the manual.

Detailed logs are in `reproduction/validation/`. The historical data attribution is in `src/credreview/examples/DATA_LICENSE.md`. For the coded government records see [the source register](public-records.md).

Test the report controls without a browser using `node tests/check_report.cjs reproduction/tie_study.html`. Append --fallback to exercise the older DOM path on the same 260 selections. This tests the selection and rendering logic only. To verify the distribution against its original manifest, run `python scripts/verify_distribution.py` in the pristine extracted root. Outputs generated after extraction are not included in that manifest.

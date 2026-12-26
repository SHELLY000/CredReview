# CredReview v0.6.1 verification

26 December 2026 · Local tests on Linux x86-64 with CPython 3.12.16. The source package and bundled wheel were installed separately in two virtual environments sharing the host dependency set. No public release or remote CI result is implied. See [the run logs](../reproduction/validation/v0.6.1/). Earlier captures in the parent folder belong to v0.6.0.

| Check | Observed result |
|---|---|
| Unit and integration | 228 tests passed in each installation. The two runs exercise the same suite. All 35 packaged entries under credreview/ match the source files. |
| English rule publication | 58/58 expected outcomes, including 12 new controls. 35 stopped before writing and 23 proceeded to a follow-on batch. See the first 58 rows of [the expanded input matrix](../reproduction/extra.csv). |
| Preview | T04, T05 and T06 returned HTTP 409. The “documents, invoices” list returned HTTP 200. Supervised review is still required for admissible proposals. |
| Transition | Three protocol 12 exports replayed at 46 events. Rule 36 required a split. A separate 39-event database created with v0.6.0 blocked reuse. Four invalid repairs left the log unchanged. The dual-approved replacement preserved all 39 events and enabled registration in batch C at event 52. |
| Observation dates | Tested Beijing 00:01, 07:59, 08:00, 15:30 and New Year midnight under both UTC+08:00 and UTC. Today and yesterday were accepted under the pinned calendar. Tomorrow was rejected without a write. The event stream replayed after changing the process setting. |
| Interface | A loopback service and headless QtWebEngine checked the displayed zone and date limit in two registered training batches. A future entry triggered browser range overflow. Both batches accepted the displayed final day. |
| Public records | All 50 comparable results out of 56 matched the coded records. The constant affirmative baseline matched 49. All 420 controlled edits were checked. |
| Voting and replay | 625 voting patterns. Matched 3–1 results and research summaries reproduced. The study checked 103,680 strategy rows and 23,040 scored tie cases. |
| Delayed feedback | 92,160 policy choices and 312 summary cells checked. A supplementary asynchronous replay matched 8,000 weights and 2,000 choices. |
| Threshold controls | 625 amount comparisons, 841 cent pairs, 100 scope pairs and 18 invalid specifications. A further 26 English controls matched expectations. |

The comparison in T04 is explicit. The slash and colon in T05 and T06 can have multiple meanings. The policy asks the writer to clarify or split them before publication. The parser recognises a finite list of English verbs. It cannot resolve arbitrary prose. The calendar is a fixed offset and does not implement daylight saving or holiday rules.

## Before release

Back up the database. Run preflight on a full export and review outstanding policy repairs. Republish pending older notices. Run the bundled CI matrix on Windows and Ubuntu with Python 3.11 and 3.12, including the Windows launcher and browser workflow. Native Windows, Python 3.11, remote CI, a fresh EVM deployment and a full Playwright run were outside this local check. Earlier comparison and chain recordings retain their original scope.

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


To exercise the archive checks directly, run the following commands from the distribution root after installation.

```bash
credreview preflight reproduction/protocol12/T04.json
credreview preflight reproduction/protocol12/repaired.json
python scripts/verify_distribution.py
```

The first preflight lists rule 36 for repair. The second should show no remaining split. The [governance guide](governance.md) describes how to repair a rule when there is no open batch under its successor policy.

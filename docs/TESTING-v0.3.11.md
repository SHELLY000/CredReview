# CredReview v0.3.11 validation record

Tests used Linux, Python 3.12, SQLite and Chromium. Formal rule inputs, test descriptions, findings and expected outcomes are in English. Interface checks also exercise translated labels. Historical imports retain their original text. The v0.3.8 language comparison is a separate historical investigation. This release replaces the language-specific test modules with English tests, so unit counts across versions are not comparable.

| Check | Observed result | Evidence under reproduction/ |
| --- | --- | --- |
| Source and installed wheel | 160 tests passed per run (148 prior tests plus 10 new v0.3.11 regression guards). Wheel run forced cp1252 output encoding. | test_results.txt |
| F46 and F47 | 26 expected results, including four leading verbs. 16 rejections, 10 registrations followed by a new batch. | english_controls.csv |
| CNY bounds | 625 pairs, 395 conflicts and 230 compatible. Publication and opening agreed with independent probes. | amount_matrix.csv |
| Scope and amount demonstrations | Nine scope combinations and eight CNY examples agreed with the engine. | scope_demo.json and amounts.json |
| F48 | All 32 matched reviewer weights checked. Eight additional two-to-two scenarios cover four findings under two modes. | weight-evidence/ |
| Ballot matrix | 625 patterns, 369 pending and 256 registered. | Run check_vote_matrix.py |
| Live workbench | 73 events per run. Two applicant orders retained correct evidence attribution. Both stale submissions returned HTTP 409. The builder preview was checked before the separate procedural notice submission. | browser_acceptance.json |
| Upgrade | Five v0.3.8 counterexamples replayed. Both out-of-grammar clauses were flagged for revision in each. A separate replacement preserved the first 26 events and allowed a new batch. | legacy-v038/, legacy-before.json and migration.json |
| Local chain | Seven accepted and seven rejected attempts. Reuse of a stale approval failed. | gate/ and evm_local.json |
| Native Windows browser re-run | Chrome 160 with Playwright 1.66. Both applicant orders passed on fresh demo databases: 77 events and four publications per run, no uncaught page errors. The acceptance script now submits the generated clause with its preview digest and closes the seeded training batches before a full-ledger export. | browser-run/round6-final-*/ and browser-run/round6-alt-*/ |


## v0.3.11 changes

F49: rule comparison is now three-valued. An imperative duty that restates a forbidden allocation (for example `File documents.` against `Documents must not be filed.`) is reported as *not automatically determined* and requires an independent compatibility finding before registration. Unrelated evidence checks stay compatible.

F50: a comma before a second evidence verb is rejected as a second duty. Plain noun lists such as `documents, invoices` remain single instructions.

F51: browser publications bind the clause to its preview digest. A failed generation clears the draft and disables publication until a fresh preview succeeds, or the analyst explicitly acknowledges keeping the existing text.

Regression guards: `tests/test_v0310_regression.py` (10 tests). The 158-test suite passed on Windows Python 3.13 with locally installed dependencies.


## v0.3.11 additional changes

F52: custody duties share one comparison axis. A clause forbidding filing is no longer
reported as compatible with an imperative to keep, retain, preserve, record, safeguard or
photocopy the same documents; such pairs are recorded as not automatically determined.
The 12 independently designed evidence-duty probes all behave as expected.

F53: EVM anchor verification accepts both transaction-hash and transaction-object
representations of the canonical block.

F54: free-text reasons reject runs of invisible format characters.

Regression guards: `tests/test_v0310_regression.py` now contains 12 tests. The 160-test
suite passed on Windows Python 3.13 with locally installed dependencies.

## Reproduce the formal checks

Create a fresh virtual environment and install the bundled wheel and the test extra. Run from the software directory. Output directories must be new. Default discovery from that directory tests the source. For the installed package run discovery from the distribution root as shown below.

```sh
python -m pip install "dist/credreview_workbench-0.3.11-py3-none-any.whl[test]"
python -m unittest discover -s tests -v
python tests/check_english.py verified.csv
python tests/check_upgrade.py
python tests/check_vote_matrix.py
python tests/check_amount_matrix.py > checked-amounts.csv
python scripts/check_amounts.py
python tests/check_scope.py
python tests/check_weights.py
python -m credreview experiment-3to1 --out matched-run
python tests/compare_summary.py matched-run/summary.json reproduction/experiment_3to1.json
python -m credreview evaluate --out evaluation-run
python tests/compare_summary.py evaluation-run/summary.json reproduction/summary.json
cd ..
python -m unittest discover -s software/tests -v
python manuscript/check_results.py
```

Run scripts with assertions enabled. Compare CSV rows with the archived files. Use the matched experiment summary comparator because independent runs have distinct deployment identifiers. For live browser checks use a fresh demo database for each run, install Playwright and Chromium and run `python tests/check_browser.py --out web-run` from software while the demo server is running. Repeat with `--alternate-order` on a separate database. The workbench retains its existing localised navigation. The standalone demonstration has a separate language switch.

## Interpretation

The English cases are targeted regression tests. B2 and B7 share the same English rendering. The four additional leading verbs probe compound instructions. A blocked compound is a request to split the rule. An unchanged ledger is verified before a rejection counts. The 26 cases do not estimate accuracy on unrestricted English. Procedures and supporting evidence require human judgement.

A first minor error scores 70 against the 50-point prior. In the synthetic two-to-two test this moves reviewer 1 to 91/90 and favours LC-012 in adaptive mode. Equal voting stays tied. This observation does not change the hard eligibility checks or prove that reviewer integrity improved.

The console test on Linux does not establish native Windows support. The 160-test suite and the browser acceptance run were subsequently repeated on Windows Python 3.13 with Chrome 160. macOS, hosted CI, real institutional deployments and a public blockchain remain outside this run. The contract exercise used a local development chain.

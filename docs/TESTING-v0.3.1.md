# CredReview v0.3.1 | Local validation

The cumulative upload was compared with SHELLY000/CredReview main at `b2ec91511011feea6f4186219ebfedf069cdc0d3` and the v0.3.0 workbench. The source and installed wheel were tested on Linux with Python 3.12. The installed test process used cp1252 console encoding. Native Windows, hosted CI and a production banking environment remain untested for this revision.

| Check | Observation |
| --- | --- |
| Regression suite | All 111 tests passed. The installed run is in `reproduction/test_results.txt`. |
| Publication | Missing comparison rows and a clause containing a named applicant ID were rejected. A supervisor could read the notice without access to the private case. |
| Approval | Direct registration before review, a single consent, duplicate consent, auditor consent and an inactive supervisor blocked completion. A rejection stopped the draft. |
| Objection | A member objected after both consents. The existing registration remained effective. A missing response and a stale notice were rejected. Two fresh consents were required for a revised notice. |
| Adoption | Registration committed the accepted notice. A later batch in the same scope inherited it under another policy label. A different domain and a previously opened batch were unchanged. Missing comparison records blocked allocation. |
| Replay | Changed notice references and missing inherited rules failed full transition checks. Forty earlier matched ledgers from v0.2.0 through v0.3.0 and eight current ledgers passed replay. The v0.2.3 and v0.3.1 local contract bundles passed their respective checkpoint checks. |
| Workbench | Chromium 141 exercised four cases. A member objected after two approvals. The analyst responded and republished. The second draft received two fresh approvals. The browser run also covered zero and one valid vote, a post-registration correction, and policy revision. The resulting 73-event log, a case packet and a database backup were checked. |
| Standalone demo | All four cases and both fourth-voter positions ran in English and Chinese. The offline page identified an altered ballot and a deliberately crossed ledger/checkpoint pair. The desktop and 390-pixel viewports had no horizontal overflow in the tested paths. |
| Vote matrix | All 625 response vectors matched the expected tally. There were 369 incomplete and 256 complete batches. |
| Reproduction | The installed runs matched the supplied matched-case and evaluation summaries after excluding environment and generation time. |
| Local Ganache | The 34-event ledger includes three registrations. Seven of 14 transactions were deliberately rejected. Both the full export and the scoped packet passed three live registration checks. A separate local checkpoint anchor was tested. |

The local chain used disposable test accounts. The setup does not demonstrate independent custody by different people. A Node listener-count warning appeared during the local harness run. All three registration proofs were verified. The browser replay checks the packaged log offline. It does not query a live network.

## Focused regression results

| Control | Observed outcome |
| --- | --- |
| Registration | A live second tab displayed notice 24. After notice 28 received two approvals, the tab submitted the old proof and received HTTP 409. Refreshing and registering the current notice succeeded. Both registration endpoints rejected missing or mismatched proof fields without appending an event. |
| Refiling | Exact and whitespace-only resubmissions required a response and could not be labelled unrelated. Amended and unrelated drafts required two matching supervisory dispositions. |
| Clause length | A 500-character policy reached registration. Clauses of 501, 2000 and 2001 characters were rejected before review. |
| Rule scope | Identical private findings, placeholder-only checks and a numeric clause with no boundary explanation were rejected. Semantic adequacy still needs human review. |
| Rule changes | Replacement and retirement affected only new snapshots. A competing change in the same scope invalidated a pending form. A test clock checked that an objection during a configured 60-minute wait suspended the draft even after the deadline. |

## Inspect the new controls

In `tests/test_governance.py`, run the tests containing `test_notice` or `test_oversight` to inspect the blocked and accepted paths. In `tests/check_browser.py`, inspect the first case for the sequence of objection, response and fresh approvals. See `docs/user-manual.md` to reproduce it interactively.

## Repeat the checks

Run the following commands from the project root after installing the package in a clean virtual environment.

```sh
python -m pip install ".[test]"
python -m unittest discover -s tests -v
python tests/check_vote_matrix.py
python -m credreview evaluate --out reproduction-output
python tests/compare_summary.py reproduction-output/summary.json reproduction/summary.json
python -m credreview experiment-3to1 --out three-to-one-output
python tests/compare_summary.py three-to-one-output/summary.json reproduction/experiment_3to1.json
npm --prefix chain ci --ignore-scripts --no-audit --no-fund
node chain/demo.cjs --out gate-output
```


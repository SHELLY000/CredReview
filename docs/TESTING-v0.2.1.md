# CredReview v0.2.1 | Local validation

This revision builds on the v0.2.0 Valid Votes workbench. The cumulative upload package was compared with SHELLY000/CredReview main at `3223d4cc98a79691676e919b1f3a255b261da20a`. These results describe a Linux test environment and synthetic or public data.

| Check | Observation |
| --- | --- |
| Python 3.12 unit and regression suite | All 74 passed, including 11 new regression tests for assignments, evidence and revision control. Repeated using the installed wheel with cp1252 output encoding on Linux. |
| Vote matrix | All 625 response vectors matched the expected tally. 369 incomplete batches were held. All 256 complete batches rejected premature registration and passed full and scoped checks after independent review. Of these, 16 had zero votes, 64 had one, 96 had two, 64 had three and 16 had four. |
| Earlier records | Eight v0.2.0 matched ledgers and one local contract ledger passed replay. An isolated copy of the earlier training database accepted a correction after a new auditor was added. Its earlier checkpoint still verified. |
| Historical replay and paired simulations | The summary matches the prior build after excluding version labels, environment and run time. |
| Matched 3–1 experiment | Two sets of four cases. Case A registers LC-018 after independent review of one valid vote. The other three submissions are recorded as rejections. |
| Chromium 141 | Four browser cases including the zero-vote and sole-vote paths, post-registration correction, future policy revision, local file digest, case and bundle downloads passed. No uncaught page errors. |
| Offline demo | Each case passed its bundled checkpoint check and detected an altered vote. The English and Chinese correction replay verified 26 events and three linked approval digests. |
| Solidity 0.8.30 and Ganache 7.9.2 | 14 post-deployment transactions, seven accepted and seven deliberately reverted. Both full and scoped paths rechecked the three approved records against historical chain state. |

See `reproduction/gate/` for one recorded synthetic run. Its disposable chain is gone. A new run creates its own addresses and transaction hashes. The two signers are simulated locally. This exercise gives no evidence of bank deployment or independently controlled infrastructure.

The separately installed wheel also passed the contract exercise with cp1252 console output. Native Windows execution remains to be checked by CI.

## Issue verification

| ID | Acceptance check |
| --- | --- |
| F01 | A voter assessor cannot review the same decision correction. The reverse order also fails, including the interval between approval and registration. Pending and dismissed assessment proposals count as participation. |
| F02 | Three active auditors are insufficient for a first correction with substantive votes. Reassignment restores the two-person assessment path. Recheck availability before approval and registration, including a second correction. Confirming an indeterminate replacement restores the example weight to 1. |
| F03 | The current allocation in the replay comes from the recorded registration. Altering the summary alone causes verification to fail. |
| F04 | Explicit links to the current decision and topic are required for the review prompt. Unrelated and superseded evidence does not count. |
| F05 | A retired first version points to version 3 after two successive changes. The immediate predecessor remains available for audit. |
| F06 | An existing reference, including a case or whitespace variant, is rejected for another registration within the case. |
| F07 | Chromium showed no assessment form with zero valid votes and exactly one voter with a single valid ballot. |

A signed checkpoint passed verification for the full and scoped evidence. Removing the final event failed verification. A checkpoint must be retained independently to detect a missing suffix. Ganache used its JavaScript fallback. The test client emitted a dependency deprecation warning. Neither warning interrupted the checks.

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

The existing GitHub workflow runs the Python matrix on Ubuntu and Windows with Python 3.11 and 3.12. The Windows jobs launch the wheel and run browser checks. The live Ganache exercise above is separate. Check the remote results after uploading. No remote CI status is claimed for this build.

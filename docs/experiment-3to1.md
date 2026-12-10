# Matched 3-to-1 governance experiment

Run with the installed package:

```bash
credreview experiment-3to1 --out three-to-one-output
python tests/compare_summary.py three-to-one-output/summary.json reproduction/experiment_3to1.json
python scripts/render_experiment_3to1_demo.py three-to-one-output
```

The command runs four separate synthetic workspaces. Each has one slot, four
equal-weight reviewers and the same intended ballots. Three select LC-012
(score 12, request CNY 130,000). One selects LC-018 (score 18, request
CNY 100,000). LC-010 (score 10, request CNY 80,000) keeps two eligible and
affordable candidates available in the low-budget case.

| Scenario | Budget | Actual first-case result | Assessment for reviewer 1 | Next adaptive weight |
| --- | ---: | --- | --- | ---: |
| Hard limit | CNY 120,000 | Three submissions rejected, one accepted, no valid tally or registration | No recorded assessment | 1 |
| Verified exception | CNY 150,000 | 3–1. Initial restoration challenged on new verified evidence, different auditor upholds LC-012, and analyst registers it | Supported, 100 | 37/36 |
| Contradicted claim | CNY 150,000 | 3–1. Independent auditor corrects the recommendation to LC-018 before registration | Material error, 0 | 35/36 |
| Indeterminate evidence | CNY 150,000 | 3–1 stays on record. Auditor restores LC-018 because the evidence cannot be verified in this fixture | Indeterminate, excluded from scoring | 1 |

All four follow-on batches use CNY 150,000 and replay the same ballots. The
opening weight of reviewer 1 is 1 in each first case. In cases with a final
assessment, auditor 3 records it after registration and differs from the final
authoriser. The other reviewers have no assessment in this fixture. The
follow-on equal tally remains 3–1. The adaptive totals for LC-012 are 3,
109/36, 107/36 and 3 respectively. This lets a reader separate a change
in weight from a change in the recommended applicant.

The hard-limit case has no assessment because the ballot was rejected. The
indeterminate case records a valid ballot and an independent finding. That
finding remains in the ledger and contributes neither a score nor a scored case.
New evidence can support a later assessment revision through independent
confirmation.

Each scenario has a complete ledger, a locally generated checkpoint, and
a separate transcript of submission outcomes and workflow guard responses.
Rejected submissions are experiment observations outside the ledger. The
supported case also checks rejection of a stale authorisation and of renewed
authorisation by the original auditor. The checks apply to controlled synthetic
materials. The software records the evidence reference. The experiment scripts
supply the substantive assessment. The comparison does not measure misconduct,
fraud detection, real-lender effects or external witness custody.

For offline verification and opening-time weight reconstruction:

```bash
credreview verify three-to-one-output/supported-ledger.json --checkpoint three-to-one-output/supported-checkpoint.json
credreview replay three-to-one-output/supported-ledger.json PAIR-002 --checkpoint three-to-one-output/supported-checkpoint.json
```

The case summary is deterministic across repetitions. New ledgers have new
timestamps, nonces and checkpoints. The standalone bilingual demo uses these
engine-generated traces and performs digest verification in the browser.

# Matched 3-to-1 governance experiment

Run with the installed package:

```bash
credreview experiment-3to1 --out three-to-one-output
python tests/compare_summary.py three-to-one-output/summary.json reproduction/experiment_3to1.json
python scripts/render_experiment_3to1_demo.py three-to-one-output
```

The command runs two sets of four independent synthetic workspaces. Each has one slot, four
equal-weight reviewers and the same intended ballots. Three select LC-012
(score 12, request CNY 130,000). One selects LC-018 (score 18, request
CNY 100,000). LC-010 (score 10, request CNY 80,000) keeps two eligible and
affordable candidates available in the low-budget case.

| Scenario | Budget | Actual first-case result | Assessment for each of reviewers 1–3 | Next adaptive weight |
| --- | ---: | --- | --- | ---: |
| Hard limit | CNY 120,000 | Three attempts rejected. The sole vote supports LC-018, confirmed and registered after review | No recorded assessment | 1 |
| Verified exception | CNY 150,000 | 3–1. Initial restoration challenged on new verified evidence, a different auditor verifies the omitted receipt, the analyst compares all three applicants, two supervisors approve the published clause and the analyst registers LC-012 with the clause | Supported, 100 | 37/36 |
| Contradicted claim | CNY 150,000 | 3–1. Independent auditor corrects the recommendation to LC-018 before registration | Material error, 0 | 35/36 |
| Indeterminate evidence | CNY 150,000 | 3–1 stays on record. Auditor restores LC-018 because the evidence cannot be verified in this fixture | Indeterminate, excluded from scoring | 1 |

All four follow-on batches use CNY 150,000 and replay the same ballots. The adaptive totals for LC-012 are 3, 37/12, 35/12 and 3.
Reviewers 1–3 make the same claim and receive individual findings after registration in B–D.
Reviewer 4 cites the ranking alone by default. The separate deny- files test an explicit denial, with follow-on weights of 1, 35/36, 37/36 and 1.
In A the cap resolves eligibility and reviewer 4 receives an indeterminate finding for the claim.
In D all findings are indeterminate. Indeterminate findings add no scored sample.

Each scenario has a complete ledger, a locally generated checkpoint, and
a separate transcript of submission outcomes and workflow guard responses.
Each hard-limit rejection has a separate `ballot_rejected` event and a transcript entry. These events carry no vote or assessment. The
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

See [the local contract exercise](governance.md) for a separate post-registration correction with the same intended vote. It does not alter the four comparison arms.

## Rebuilding the reviewer page

The renderer executes the fixed protocol again in temporary storage, checks the complete eight-case summary and each transcript, and independently replays both batches in every input ledger. It compares the full checkpoint, registration, findings, opening weights, votes and follow-on tally. A mismatch leaves the destination intact. The error identifies the first conflicting field. The reference execution adds processing time.

The bundled page checks a case digest over the stance, scenario, summary, transcript and checkpoint, and compares the displayed assessment fields to ledger events. The digest helps detect mixed files. The page and its embedded checkpoints share one distribution channel. Keep a separate trusted checkpoint for independent audit.

## Export format in v0.3.13

The protocol label is `matched-3to1-v4`. Each case has an `assessment_status` map with four entries. The `findings` map contains only voters who were assessed. This replaces the single-person `assessed_reviewer` and `finding` fields. For a specific person, read `case["assessment_status"][person]` and `case["findings"].get(person)`.

| Status | Meaning | Contributes to the scored sample |
| --- | --- | --- |
| `not_assessed` | No individual finding, as for the three rejected attempts in A | No |
| `unscored` | An indeterminate finding, as for reviewer 4 in A | No |
| `scored` | A substantive evidence finding, including a material error worth zero points | Yes |

The allocation rule, simulated claims and weight formula remain unchanged. Inspect the case ledger to distinguish rejection, recusal and other reasons for no assessment.

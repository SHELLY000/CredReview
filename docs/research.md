# Reproduction protocol

## Historical workload

`credreview evaluate --out reproduction-output` uses the CC BY 4.0 extract of UCI South German Credit. The extract is byte-hashed in the result. Four rows per artificial batch are shuffled with seed 20261206. The workload passes the records through the same transactional engine as the browser. The training score is `4000 + 350 × account_status + 180 × installment_band − 12 × duration_months`. It is a deterministic example of a supplied rank, untrained and uncalibrated. Amounts are transformations in the published dataset and become integer illustrative minor units. Simulated committee votes choose a non-baseline candidate. The demonstration audit protocol restores the baseline. Its 250 corrections are configured outcomes for exercising the code path, with no statistical interpretation as corrections of original bank approvals. Source labels were withheld until after the generated approval. All historical rows were issued loans and the source sampled adverse outcomes disproportionately.

## Policy comparison

The synthetic experiment uses 12 common random seeds, 360 rounds per seed, and a 40-round history burn-in. A and B both pass hard eligibility. A is baseline; B is supported by hidden simulated evidence in 35% of cases. Every drawn vote is generated from a simulated member's stated correctness probability. Review availability is 60% (stable and shift designs) or 25% (sparse design). A separate historical assessment label is observed with probabilities 80% and 25%. Label history updates after the vote, equally for all policy arms, to isolate weighting effects. The supplied eligibility and history simulator are kept independent of the historical loans.

The study compares fixed equal voting, equal voting with independent review, and adaptive voting with the same independent review rules. Under both review arms, an independently resolved synthetic case goes to the reference. Each tied or unsupported outcome without independent resolution is carried forward as its provisional decision or unresolved if tied. A tied final decision is counted as unresolved. The stable four- and five-person designs test the influence of tied voting. An additional four-member sensitivity setting uses a separate random stream to reverse the shared independent review disposition on 15% of cases with decisive evidence. The ballot and assessment streams are identical to the stable four-member setting. The shift design changes reviewer correctness rates halfway through and retains full history. Results are descriptive. In the stable and shift regimes, independent reviews are idealised when they resolve a case. The simulator's inputs are not estimates of actual bank committees.

Adaptive panel weights are heuristic shrinkage scores, not calibrated probabilities. The latest decisive finding per ballot contributes `supported` = 100, `minor_error` = 70 or `material_error` = 0. A current `indeterminate` finding stays in the ledger and contributes neither points nor an assessed observation. A subsequent supported revision may enter the weight after independent confirmation. Historical opening snapshots are replayed using their recorded formula. The weight is 1 + (sum − 50n) / (200(n+8)) and is capped at 3/4 while a confirmed integrity restriction is open. Two limitations follow. An abstention ballot casts no substantive choice and cannot be assessed, so it never enters the assessment history. A member with few assessed cases keeps a weight near 1, a conservative approximation for thin evidence rather than a precise reliability estimate.

**Majority bound.** Unrestricted weights lie strictly between 3/4 and 5/4. With four valid binary ballots only a tied vote can change. With five voters and no restriction, let three reviewers have all scores 0 and two all scores 100. For equal history size n, the 3–2 weighted margin is 1 − 5n/[4(n+8)]. It is positive below 32, zero at 32 and negative above 32. This threshold is conditional on the common sample size and the extreme grades. For unequal counts, three histories of 25 low scores and two of 60 high scores already reverse the result. The stable five-voter simulation produced no difference.

The imperfect-review sensitivity setting (M02, `imperfect_four`) reverses the shared independent review disposition on 15% of independently resolved cases from a separate random stream. That reversal is a common-mode error: whenever the independent review takes effect, both reviewed arms are sent to the same `review_choice`, so an error moves them together and cannot separate the arms. The paired statistics of `imperfect_four` are therefore structurally the same as those of `stable_four` — in the published outputs their paired transition counts and per-seed count-delta ranges coincide exactly, while only the marginal arm totals differ. This does not show that the comparison is robust to review errors ("robust to review errors"); it only shows that an error shared by both arms cancels in the paired contrast.

### Assessment-layer noise (TRS-001, `noisy_eval_p10`, `noisy_eval_p20`)

The original simulator read the committee evaluation signal straight off the hidden reference (`finding = supported` iff the vote matched), which made the assessment layer a restatement of the truth (circular). The new scenarios keep the ballots unchanged but confuse the recorded finding symmetrically: with probability p the finding is flipped `supported` ↔ `material_error`, using an independent random stream (`eval_noise` base 55100 + seed, one draw per assessed ballot). p = 0.10 and p = 0.20; the confusion is binary and symmetric, and `minor_error` / `indeterminate` are not used in these scenarios. Only the adaptive arm consumes the assessment history, so the equal arms are bit-identical to `stable_four` by construction, and the `random_tie` arms are bit-identical between the p = 0.10 and p = 0.20 settings. The p = 0.10/0.20 settings do not remove the circularity of the *source* of the label — the simulated finding is still derived from the hidden reference — they only add misclassification on top of it; a fully endogenous assessment model is out of scope for this simulator.

### Non-common-mode review error (TRS-002, `independent_review_error`)

M02's shared `review_choice` is a common-mode error and cannot separate the two reviewed arms. The new setting draws a 15% review error *independently per arm* (equal + review, adaptive + review, `random_tie`), each arm with its own substream derived from the review base (`97100 + seed`, `97100 + 1000 + seed`, `97100 + 2000 + seed`). The paired contrast is therefore no longer forced to move in lockstep: the published transition table now contains arm-disagreement transitions on resolved cases (`A:A->B`, `A:B->A`, `B:A->B`, `B:B->A`) in addition to the tie-resolution transitions. This setting, unlike M02, is sensitive to review error in the paired statistics.

### Random tie-break control and quality metrics (TRS-003)

The two noisy-evaluation scenarios and independent_review_error include a `random_tie` arm: equal weighting, but a tied tally is broken by a deterministic seeded choice among the tied leaders (tie-break stream base 65100 + seed), then the same review rules. Because a tie is always broken, this arm never leaves a proposal unresolved (`resolved_rate` = 1). It is the control for the known bias that `right` scores an unresolved final as non-correct and therefore structurally favours arms that resolve or break ties more often. Two derived metrics are added everywhere (per-arm in `summary.json`, paired rate deltas in `paired_analysis.json`):

- `right_resolved` — accuracy restricted to decided (non-unresolved) cases, `right / resolved`;
- `resolved_rate` — share of decided cases, `resolved / cases`.

`right` itself is unchanged (unresolved counts as non-correct) so that the historical numbers remain comparable. The three-way comparison of equal (`fixed_review`), adaptive (`adaptive_review`) and `random_tie` is published under `summary.json` → `three_way_comparison`.

### New scenario results (descriptive, 12 seeds × 320 scored cases per arm)

Pooled rates from `summary.json` (equal = equal voting + review, adaptive = adaptive voting + review, random_tie = equal + seeded tie-break + review):

| scenario | arm | right | right_resolved | resolved_rate |
|---|---|---|---|---|
| stable_four (no noise, reference) | equal | 0.896 | 0.986 | 0.909 |
| | adaptive | 0.972 | 0.973 | 0.999 |
| noisy_eval_p10 | equal | 0.896 | 0.986 | 0.909 |
| | adaptive | 0.971 | 0.972 | 0.999 |
| | random_tie | 0.940 | 0.940 | 1.000 |
| noisy_eval_p20 | equal | 0.896 | 0.986 | 0.909 |
| | adaptive | 0.972 | 0.973 | 0.998 |
| | random_tie | 0.940 | 0.940 | 1.000 |
| independent_review_error | equal | 0.805 | 0.886 | 0.909 |
| | adaptive | 0.881 | 0.881 | 0.999 |
| | random_tie | 0.852 | 0.852 | 1.000 |

A larger fraction of all correct outcomes can coexist with lower accuracy among decisions. The metric `right` counts correct assignments only. The CSV records each count and the summary reports the corresponding rates. Independent errors in the review arms created 589 different dispositions on cases decided by both arms. Their contrast combines the effect of voting and variation in review.

## Decision export, schema 2

Each main record is identified by (scenario, seed, index, arm). The 27 scenario/arm combinations produce 103,680 rows for 30,720 scored scenario/seed/index keys. Compare arms within each key. The fixed arm never uses independent case evidence.

- `independent_case_evidence` indicates availability of a case signal shared by arms.
- `review_performed` is 1 only when the arm actually applies that signal.
- `shared_signal_wrong` is 0 or 1 for a common signal draw and blank when absent or when review errors are generated separately. In imperfect_four, 349 wrong draws were available to the fixed arm but never used.
- `independent_review_wrong` is blank when no review occurred. Otherwise it indicates whether the applied disposition differed from the synthetic reference. A review that confirms a proposal is still a performed review.

## Matched tie study

The original 12 seeds triggered a separate comparison after inspection of drift results. A [second design](replication.md) uses seeds 12–23 with the same data-generating process. The three included scenarios use ideal independent evidence when available. No policy uses the current round's assessment. The original arms and their random streams stay unchanged. The observer draws random tie choices from its own generator at base 65100 plus seed on every proposal tie, including warm-up rounds and cases resolved by review.

Each `tie_cases.csv` contains 11,520 scored rounds across stable, sparse and changing four-voter settings. The seed sets are stored separately in the evaluation directory and its replication subdirectory. The corresponding `tie_summary.csv` includes per-seed and pooled rows. The switch at index 180 changes voter accuracy from (0.93, 0.90, 0.57, 0.54) to (0.50, 0.50, 0.89, 0.87). The pre period covers 40–179 and post covers 180–359. The all period already includes both. Never add pooled results and their components.

**Cohorts.** Start with all equal-vote-plus-review unresolved cases. The narrower full_resolved subset also requires a decision under full history. In the initial post-switch sample the latter includes 257 of 261 eligible cases. It yields 63 correct under full history and 127 correct under random selection. Across all 261 the random arm gives 129 correct. Use a common denominator when comparing approaches that can defer.

**Policies.** Defer leaves the case open. Full uses the workbench formula. Last 20, 40 and 80 keep the most recent scored prior observations, or all available observations if fewer. Decay assigns mass 2^(−age/40), rounded to the nearest millionth with ties to even. Age is in prior assessments and the latest prior score has age zero. In the usual formula replace n by the sum of masses and the score total by the mass-weighted sum. The prior remains eight observations at 50 points. The original voting modes are unchanged. These alternatives operate in the simulator only.

**Outcomes.** The offline report shows correct, wrong and unresolved counts, accuracy among resolved cases and an optional loss equal to errors plus a user-chosen cost times unresolved cases. This is a hypothetical cost scale. It assumes equal cost for both kinds of error. No bank cost data were used. The second post-switch sample gives 184/255 correct with the 20-assessment window and 65/255 with full history, with 14 and 4 deferrals respectively. Stable performance moves the other way. Compare seeds as units, since history connects successive rounds. No significance testing or claims of an optimal policy are made.

**External tally check.** The optional script compares scikit-learn weighted_mode with equal and full-history proposals, before review. Each quartet of positive rational weights is converted to integers using its common denominator. The adapter encodes A and B both ways. When the selected label depends on this coding, the binary scores tie. This comparison checks counting, not the historical weight computation or supervisory workflow.

## Browser acceptance and offline evidence

With Playwright and a compatible Chromium available, initialise a **new** training database using `credreview --db training.sqlite3 demo --seed`, start the app, and run `python tests/check_browser.py --out reproduction-output/browser`. If Chromium was installed outside Playwright, supply `--chromium PATH`. The check enters the example CSV, uses separate browser contexts for each role, preserves a ballot revision, exercises a challenge, registers both supported and unsupported exception dispositions, and downloads the audit bundle. It uses synthetic application IDs and a training password. The checked-in demo evidence and witness public key allow offline verification without running the website.

`paired_analysis.json` shows exactly which decisions switched between the two independently reviewed arms and provides per-seed minima, maxima and paired counts for the four decision metrics plus paired rate deltas (`right_resolved`, `resolved_rate`). A missed exception is a reference-B case decided for A. An unresolved reference-B case contributes only to the unresolved category. `summary.json` publishes the random-stream bases (`seeds`: historical 20261206, ballot 87100, review 97100, eval_noise 55100, tie_break 65100, per_seed 12), the code version and a UTC `generated_at` stamp; the timestamp and the `environment` block are the only fields that may legitimately differ between two runs of the same code.

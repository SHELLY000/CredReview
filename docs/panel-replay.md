# Replaying a four-member panel

Use this offline research interface when the dates of case decisions and reviewer assessments differ. It replays one stable ordering of four reviewers with two candidates per case. It does not import identities, revise a ledger or issue approvals. Use only authorised, de-identified records. Opaque case IDs, ballots and times can remain sensitive. Keep source and output files local.

## First run

From an unpacked, installed project, choose a fresh output directory.

~~~bash
credreview replay-panel src/credreview/examples/panel.csv --first-round 2 --out panel-output
~~~

The six fictional cases include a wrong independent choice, a missing evaluation label and delayed assessments. C2 uses assessments for slots 1 and 3 from C0, so full history chooses A. C3 records B as the reference but the independent choice A overrides the majority. C4 has no reference. The report contains all six rows, four in the measurement period, three open ties and two labelled open ties. Replace the path with your own table to reuse the method. A wheel-only installation can locate the example with the command below.

~~~bash
python -c "from credreview.panel import __file__; from pathlib import Path; print(Path(__file__).parent/'examples'/'panel.csv')"
~~~

## Schema four-panel-v1

Use the exact 16-column header in the template, comma delimiters, UTF-8 with or without a BOM and no blank rows. Use one case per row. Do not place applicant names, account numbers, free text, spreadsheet expressions or source documents in these fields.

| Fields | Meaning and constraints |
|---|---|
| case_id | Unique, starts with an ASCII letter, up to 64 letters, digits, underscores or hyphens. |
| round | Strictly increasing integer from 0 to 999999999, no leading zero. Gaps are allowed. Choose one time unit for the file. |
| reference | A, B or empty. Used only for evaluation. A is the baseline option and B the alternative. |
| independent_choice | A or B if available at decision time. Overrides all policies even if incorrect. Empty means no adjudication. Do not encode a later outcome here. |
| vote_1 to vote_4 | Four valid binary votes in fixed reviewer positions. Each is A or B. |
| finding_1 to finding_4 | supported (100), minor_error (70), material_error (0) or empty. One final observation per reviewer and case. |
| available_1 to available_4 | First round when the corresponding finding is known at the opening of a case. Strictly later than the source round. Both fields in a pair must be populated or both empty. Use the same integer syntax as round. |

Sort by decision time before export. If several cases share a timestamp, encode a defensible ordering with the same cut-off for all simultaneous cases. If that is impossible the model is unsuitable. Do not merge panels across reviewer, domain or assessment-policy changes. Recusals, rejected ballots, revised findings and integrity caps require the original workbench. An unscored assessment has both fields blank. With late revisions one must reconstruct the historical information set separately.

## Timing and outputs

A finding released at round r is eligible before voting at r. Multiple arrivals are ordered by release round and then ascending source round. Each reviewer has an independent queue history. The recent window retains the last 20 known scored findings, even if they originated in earlier cases. No future row, current assessment or reference label enters the tally. Earlier rounds initialise history when --first-round is used. It is a round number, inclusive, for summary counts only.

The equal rule defers ties. For both weighted policies, with n known grades summing to Q, weight = 1 + (Q − 50n) / [200(n + 8)]. The full rule uses all prior releases and last20 uses at most 20. All computations use exact fractions. Equal weighted totals remain open.

* decisions.csv contains per-case ballots, review, equal proposal, known counts, exact weights, final choices, reference and period flag. A blank final choice means open. The eligible indicator marks a tie without independent choice, regardless of the reference.
* summary.json records the input file digest, version and counts for all cases and the common open subset. For each policy, total includes unlabelled cases. n counts labelled cases. Correct, wrong and unresolved sum to n. Coverage uses n, conditional accuracy uses resolved labelled cases. A zero denominator yields JSON null.
* Malformed input aborts before any results are written. An existing output directory is rejected. A file digest identifies the input bytes and does not certify their origin.

## Reproducing the delay experiment

~~~bash
credreview evaluate --out fresh
credreview delay-study --out lag-output
python tests/check_delay.py lag-output fresh
credreview replay-panel lag-output/panels/shift_four_12.csv --first-round 180 --out example-12
python scripts/render_delay.py lag-output
~~~

The archived CSVs contain the one-round release times. To reproduce any other tested lag in one CSV, set each populated available_i to its own source round plus 10, 40, 80, 120 or 180. Keep empty cells empty. Compare open_cases with the corresponding delay_summary.csv row. For stable_four use --first-round 40. For shift_four use 180. Replaying all 24 panels at the six lags is automated by delay-study.

The experiment holds the original warm-up, votes, references, independent choices, assessment availability and findings fixed within each synthetic panel. A lag d makes a finding from round t available at the start of t+d. Assessments beyond the horizon remain unseen. Independent choices are immediate. The fixed cohorts are the 380 stable and 255 post-switch equal-vote ties without independent evidence in seeds 12–23. Long lags also reduce initial history and coverage. They do not isolate drift alone. The six settings are an exploratory sensitivity analysis of existing data, not six replications.

delay_cases.csv retains 320 scored rounds per seed per setting and lag, including the pre-change period. Filter selected=1 for the manuscript cohorts. The separate checker reconstructs scores by integer prefix sums, an equivalent method only for these synthetic simultaneous-release panels. It checks the one-round comparison against evaluate and all counts and rates. The external CSV reader also accepts asynchronous feedback. No external lender panel is included.

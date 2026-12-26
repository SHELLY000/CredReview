# Recount recorded motions and compare two transcriptions

Use this offline module for a retrospective audit. It never writes to a live ledger. The 56 public motions are a worked example. See [the coding register](public-records.md) for coverage, item locators and limitations. None of these records supplies training labels for the weighting experiments.

## Run the example

Install the package as described in the [README](../README.md). In the project root, choose fresh output names.

```bash
credreview audit-minutes --out audit-output --fail-on-mismatch
python scripts/probe_minutes.py --out probe-output
python tests/check_minutes.py audit-output probe-output
```

Open `audit-output/minutes.html` locally. Choose EXIM and “Split votes” to see the five 3–1 outcomes. Select all bodies before searching for SD01. All nine responses support a denial. For WI03, a failed policy motion, five votes oppose the motion. Inspect UT03 to see how the report retains a stated denial when votes cannot be counted. Search AP089416XX to compare two different country fields. Open source links only when you want to leave the local report. CSV export follows the active filter. The four totals always describe the entire primary input.

## Import a new log

Each directory must have **both** files, with the exact headers and field order in [motions.csv](../src/credreview/examples/motions.csv) and [ballots.csv](../src/credreview/examples/ballots.csv). Use comma-delimited UTF-8. A byte-order mark is accepted. Leave unavailable fields empty. For records without individual responses the second file may be header-only. Use authorised, de-identified data. Keep source documents and any mapping between people and codes under separate access controls.

| Field | Rule |
|---|---|
| motion_id | Unique motion identifier. Keep a substitute, a notice and a decision distinct. |
| body, date, locator | Body code, YYYY-MM-DD, item or page code. The same body, date, source URL without its fragment and locator cannot occur twice. |
| kind | approve, deny, conditional, notice, transaction, policy, minutes, appointment, debt_action or other. Encode the question put to the meeting before reading the tally. |
| basis, reported | For named, counts and unquantified use carried, failed or blank. For none use withdrawn or no_second. |
| listed | Only for named. The number of explicit responses (including A and U), checked against the second file. It is not a quorum or a membership roll. |
| yes, no | Required only for counts. Enter two nonnegative integers. Enter a zero only if supported. Every number has at most six digits and no leading zeros. |
| record_key, area | Optional reference and normalised geographic label. Choose one convention and document it. |
| source_url | Optional HTTPS reference, at most 512 characters. Use public locators without identifying query parameters. The program does not fetch or verify them. |
| member, state | One response per motion and local member code. Y for yes, N for no, A for abstention, U for unable to vote. Do not infer absence from a missing name. |

IDs, member codes, body, locator, area and reference use 1–64 ASCII letters, digits, dots, underscores or hyphens and start with a letter or digit. Values are case sensitive.

Only Y and N enter the unweighted majority of recorded votes. Named votes use the workbench's tally function and aggregate counts use direct integer comparison. The recorded disposition does not enter that calculation. The program first separates no vote and no counts, then no valid votes, a tie, and a missing disposition. Only the remaining cases can match or disagree. Coverage divides comparable by all motions. Agreement divides matches by comparable motions and is null at a zero denominator. The constant comparison calls every comparable motion carried. “Reported effect” describes the recorded wording even if a tally conflicts. An outcome does not establish legal quorum, actual transfer, compliance, credit risk or individual accuracy.

Within each body, an exact nonempty reference links motions for inspection. The software flags differences among known areas or any repeated action category in a linked group. It never merges the records. Reference reuse and legitimate repeat action can produce flags. Variations in reference spelling can hide links.

## Double entry and error handling

Have two people encode a fixed source set separately, using identical motion and member identifiers. Retain both copies. For example, if the two directories are entry-a and entry-b, run

```bash
credreview audit-minutes --input entry-a --compare entry-b --out checked --fail-on-mismatch
```

Both directories must validate. The report always tallies the primary copy. The optional `differences.csv` compares all fields and member states by exact keys. An absent motion counts once, a changed identifier as a removal and an addition. Missing members appear as blank values on one side. The report lists affected IDs and records both sets of file hashes. Matching bytes do not demonstrate independent data collection. Shared errors remain invisible. Resolve differences against the meeting record and document the ruling outside the tool.

An invalid input or existing target returns 1 without publishing a new report. Default mode returns 0 after publication even if results differ. Strict mode also returns 1 **after writing the report** on a conflicting majority or a difference between codings. It permits ties, missing totals, links to review and no votes. Examine coverage and unresolved rows even after a zero exit. The standard files are `decisions.csv`, `summary.json` and `minutes.html`. Restrict access to the outputs as carefully as to the inputs.

## Sensitivity of the comparison

The supplied probe script introduces one artificial change per run, starting afresh every time. Each of 50 reported-result reversals produced a tally conflict. Dropping any one of 186 response rows while holding the listed count fixed rejected that input. A Y/N reversal left 169 of 184 results in agreement and produced 15 ties. All 184 differences were located against the unchanged first copy. This is a controlled fault test. It provides no estimate of the error rate in public records. The checker recomputes the expected results using only standard Python and the bundled transcription, including a frozen fixture derived from the same records.

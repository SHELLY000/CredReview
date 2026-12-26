# How to read the evidence

The v0.6.1 results are in [validation/v0.6.1/](validation/v0.6.1/). Logs in the parent validation directory are retained from v0.6.0. The protocol12 directory contains three archived examples and a mixed-protocol repair. No real borrower data is included. See [the current test record](../docs/TESTING-v0.6.1.md).

The minutes/ directory covers 56 public motions across 27 documents with 50 comparable results. Follow ../docs/public-records.md to inspect the transcription. The probes/ directory contains 420 artificial edits against that coding. Neither file is a record of live underwriting. The validation/ directory includes test logs and a filtered browser trace of a separate synthetic workflow.

The delay/ directory contains 24 complete synthetic panels, six matched lags, 46,080 case-lag records and 312 summary rows. The stand-alone delay.html reads embedded aggregates. See ../docs/panel-replay.md. The example-panel/ directory holds the output of the six-case tutorial with first-round 2. These are research replays outside the operational ledger.

For the current run, use summary.json, simulation_decisions.csv, simulation_by_seed.csv, paired_analysis.json, historical_batches.csv, experiment_3to1.json, tie_cases.csv, tie_summary.csv, replication/, tie_study.html, sklearn_comparison.json and validation/. The control grids in cents.csv, scopes.csv, amount_matrix.csv, extra.csv and english_controls.csv and the results under weight-evidence/ were regenerated. The test scripts explain the conditions that produced them. Counts in the main and supplementary tables overlap and should never be added as if they were independent observations.

Historical verification inputs include browser-demo/, browser-evidence.json, browser-alternate.json, browser_acceptance.json, evm_local.json, gate/, history-v*, legacy-*, migration.json, protocol9/, protocol10/ and transition-*. The synthetic custody-v11.json example was generated with the predecessor wheel for the upgrade test. Keep these inputs unchanged. The inherited browser acceptance and chain records are examples of earlier runs. Current replay checks cover record consistency only.

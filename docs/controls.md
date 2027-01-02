# CredReview v0.7.0 | Who approved which revision?

A committee initially gives LC-018 priority. A seasonal contract then supports LC-012. A later amendment changes the rule for future cases. An auditor who sees only the first and last records can verify both and still miss the correction.

## Reproduce

In the project root, activate a fresh virtual environment (CPython 3.11 or later). For offline checks use the first two commands. The last four also require Node.js with npm (tested with Node 24) and a new output directory.

```sh
python -m pip install dist/credreview_workbench-0.7.0-py3-none-any.whl
python tests/check_controls.py
npm --prefix src/chain ci --omit=optional --ignore-scripts --no-audit --no-fund
node src/chain/controls.cjs --study --out control-output
python tests/check_controls.py control-output
python scripts/render_controls.py control-output
```

Open `control-output/report.html`. The [archived report](../reproduction/controls/report.html) displays the same comparisons for the recorded run. The two-wallet regression is `node src/chain/demo.cjs --out gate-output`. The Windows launcher opens the three-role case without the longer benchmark. If necessary set PYTHON to the interpreter with the wheel installed. Node may report that Ganache is using its JS fallback.

## Role separation

| Stage | Allowed action | Evidence |
|---|---|---|
| Committee and analyst | Apply eligibility checks and prepare reasons | Off-chain records |
| Authorising staff and rule supervisors | Assess the case and approve any rule through existing procedures | Authorisation or mandate digest |
| Submitter | Lock the opening and eligible options, then propose a higher revision | Case commitment, revision, choice and digest |
| Reviewer | Attest to that revision and digest once | Attested event |
| Supervisor | Confirm only after review | Confirmed event |
| Auditor | Reconstruct the decision, validate the gate and compare event histories | Read-only access |

The three immutable addresses must be distinct and nonzero. Proposing a newer revision invalidates both earlier stages of assent. Wallets do not change the votes or update reviewer weights. The contract cannot decide whether a receivable exists. The two off-chain supervisory opinions are separate from the three wallet operations.

The demonstration creates a wallet and an Ed25519 log key in each of three separate child processes. Each child signs only the relevant call types for a fixed local target. The only unlocked Ganache account funds the wallets, deploys the contract and submits negative tests. A common coordinator supplies the test inputs. All processes run on one host. There is no independent human authorisation in this test, protection from a compromised host, or evidence of multi-institutional custody. Never use actual files, production keys or funds in this demonstration.

## Configure a new research workspace

1. Run `node src/chain/controls.cjs --compile` for the ABI and bytecode. Use a private test network and deploy SegregatedGate with submitter, reviewer and supervisor addresses in that order. Compare participants() with an independently agreed list. Check the compiled contract, network and runtime hash independently. No administrative key rotation is provided.
2. Use the [gate configuration](governance.md#connect-a-separate-operator-managed-evm-workspace) with a **new** database. Add `"participants": ["<submitter>", "<reviewer>", "<supervisor>"]` with actual 20-byte addresses in this order. Do not omit this field for SegregatedGate. The earlier two-address ReviewGate configuration has no participants field. The workbench checks deployed bytecode, roles and the review block in three-role mode. A saved workspace cannot switch bindings.
3. Launch with `credreview --db guarded.sqlite3 serve --gate gate.json` after initialisation. Owners check the evidence and the calldata using their own wallets. Use zero-value calls. The submitter locks the case before voting. After off-chain authorisation, propose, attest and confirm the same revision in order. Check confirmation depth before registration.
4. Use `credreview verify-gate evidence.json --gate gate.json --reconcile` on a full or scoped packet. A trusted RPC must provide historical state and complete logs from deployment. The client requests logs from block zero up to the depth-safe block for each supplied key. A provider with log-range limits may reject the request. Check failures require review. A confirmed but unregistered decision, or an older export, may also explain a discrepancy. No automatic repair is performed.

A successful check covers supplied case keys only. It cannot identify an omitted case whose key was never supplied. Keep an independent list of expected cases and signed checkpoints. Neither chain state nor signatures establish factual truth, identity beyond a key, or absence of collusion.

## Recorded comparisons

The end-to-end fixture uses Store, one deployment, three approvals, 34 events and three historical rechecks from each of a full and a scoped export. Of 23 post-deployment case transactions, 10 succeeded and 13 reverted. Four invalid constructor tests and the local refusal to sign a different role's method are separate. Deployment used 692,012 gas in this run. See [calls](../reproduction/controls/gate-run.json) and [ledger](../reproduction/controls/gate-ledger.json).

The microbenchmark reuses the three approval records under new synthetic keys. It changes the receipt lists, **not** the full workbench ledger. For each size the three modes rotate order across three trials. Five checks run on the last copy of each of nine matched sets. Duplicate means the first receipt occurs twice. A pass below means the check detected the edit. All original lists were accepted.

| Check | Changed digest | Missing middle | Missing last | Duplicate |
|---|---|---|---|---|
| SQLite with increasing revisions | Miss | Miss | Miss | Pass |
| Three signatures per linked entry | Pass | Pass | Miss | Pass |
| As above, with a separately retained head | Pass | Pass | Pass | Pass |
| Historical receipts and latest state | Pass | Miss | Pass | Pass |
| As above, plus confirmation reconciliation | Pass | Pass | Pass | Pass |

The signed control retains its expected final digest in test memory outside the database. No custodian service was benchmarked. The EVM control reads the local node. These checks compare different trust assumptions, not competing consensus protocols. Ethereum-compatible calls use a local Ganache node, Solidity 0.8.30 (Paris target), ethers 6.16.0 and two-block depth. No transaction fees were paid on a public network.

| Copies | Approvals | SQLite ms | Signed ms | EVM ms | EVM gas | Receipt bytes, plain / signed / EVM |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 3 | 0.28 | 8.53 | 696.03 | 661,300 | 969 / 2,277 / 1,566 |
| 4 | 12 | 0.88 | 55.85 | 2,809.62 | 2,645,200 | 3,876 / 9,108 / 6,288 |
| 12 | 36 | 3.19 | 189.43 | 10,642.70 | 7,935,480 | 11,628 / 27,324 / 18,864 |

Medians across three trials. Timing includes writing and reading receipts, verification and, where relevant, signature requests, RPC, mining and reconciliation. Each SQLite entry commits separately. Chain timing includes one lock and three calls per revision, with a depth block per revision. Setup, deployment, test mutations and human review are excluded. Receipt sizes measure canonical JSON before storage, excluding database pages, the separately retained head, keys, shared contract, chain storage and node overhead. These are descriptive local timings. Host load, address bytes, gas and timing can vary.

[Raw trials](../reproduction/controls/trials.csv) · [Verification outcomes](../reproduction/controls/checks.json) · [Matched example](../reproduction/controls/comparison.json). Offline tests verify the archived ledger, signatures, call sequence and derived summaries. Only a fresh node run checks live state and executes the edits again.

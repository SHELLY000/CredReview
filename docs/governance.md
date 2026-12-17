# CredReview v0.2.1 | Corrections and two-party EVM approval

## Independence and replay

The original final authoriser and all decision correction reviewers, including those who dismissed a correction, are excluded from voter assessment. This exclusion starts at review. Assessment participation also excludes the actor from later decision reviews, even if the grade was replaced. A correction of the allocation is distinct from a prospective policy amendment.

The workbench checks active accounts before a decision proposal, review and registration. With substantive ballots it reserves at least two eligible assessors to keep a second signature available. Before registration, an inactive approver must return or the proposer can withdraw and resubmit. Account availability may change after registration. The administrator must supply enough independent staff. The service checks accounts, and cannot verify that separate accounts belong to separate people.

New batches pin the rule in their opening event. Existing ledgers retain their original replay rules for archived events. New workflow actions on older batches carry a separate marker. The full ledger can replay roster changes. A scoped proof omits account events and checks case-level separation only. Each new registration reference must be unique within the case, ignoring surrounding whitespace and letter case. The current policy suggestion follows all successors within the same domain and data class.

## What changes in a case

The first record is permanent in the application history. An authorised correction may change the current allocation. An analyst or auditor may describe any new circumstance in free text. No list of permitted reasons is required. The initial rule, panel, scores, votes, and reasons remain available. Eligibility and the approved budget still limit the candidate set. If those inputs were wrong, document the error, withhold or cancel as appropriate, and create a corrected batch. The workbench does not move money or undo a bank transaction.

| Action | Controls | Effect |
| --- | --- | --- |
| Challenge before registration | New reasons, evidence reference, different auditor | Invalidates the old authority. A new decision is required. |
| Propose a correction after registration | Analyst or auditor, current sequence, topic, reason, evidence reference | The effective decision stays unchanged. |
| Review a proposal | A different auditor from the proposer, original authoriser and current decision authoriser | Dismissal closes the proposal. Approval permits registration. |
| Register an approved correction | Analyst, current approval sequence, fresh reference, EVM checks in protected mode | A new decision becomes effective. The first registration remains in the export. |
| Withdraw a pending proposal | Its proposer supplies the reason and reference | Preserves the proposal and any prior approval. Subsequent registration with that approval fails. |
| Revise a policy | Same proposal, review and registration steps, plus new version and clause | Retires the named version for future batches in that domain and data class. Existing snapshots stay fixed. |

The workbench enforces version succession and copies the revised clause to new batches using the successor version. Staff supply the scores and apply the clause. No software infers an executable scoring model from prose. Independent policy families can coexist. A version label alone cannot establish that an operator chose the right policy family.

**Review signals.** The analyst and auditor see a suggestion when two or more distinct registered batches share a policy version, domain, data class and topic (trimmed and case-folded). Each must have a current non-baseline selection and an explicitly linked assessment for a voter who chose it. For API requests include the current integer registration sequence as `supports_decision` with a supported finding. The service derives the topic from that registration. The second assessor confirms the same link. A later decision cannot inherit it. The threshold of two is a prompt for human review. It never activates a rule, awards points or proves fairness. Reviewers are assessed individually. An indeterminate finding adds no score or denominator. An attempted vote on a listed, ineligible or over-budget candidate is logged separately from counted votes. No attempt record alone affects weight.

**Evidence.** Keep the underlying records in an approved repository. The optional file picker computes SHA-256 in the browser for a file of up to 64 MiB on localhost or HTTPS. Only the digest is sent with a vote, challenge, authorisation, revision proposal or revision review. Staff should independently hash the retained file and compare it. Matching bytes do not establish that a contract was authentic, complete, or known at the time of voting.

## Run the synthetic contract experiment

Use Python 3.11 or newer, Node.js with npm and an isolated project environment. Windows users can double-click `Run_Blockchain_Demo_Windows.cmd`. The first run downloads dependencies. The script opens a bilingual replay of the newly generated data. The ordinary training launcher uses the local ledger without a blockchain.

The following commands run from the source root after activating a virtual environment. Use a new output folder to retain previous runs.

```sh
python -m pip install ".[test]"
npm --prefix chain ci --ignore-scripts --no-fund --no-audit
node chain/demo.cjs --out gate-output
python scripts/render_gate.py gate-output gate-output/Replay.html
python -m credreview verify gate-output/gate-ledger.json --allow-prefix
```

The process compiles ReviewGate.sol with solc 0.8.30 for the Paris EVM, starts disposable Ganache 7.9.2 on a random loopback port, deploys a fresh contract and uses three temporary accounts. One local process controls the test accounts. No external wallet, tokens or real application records are needed. The test calls the real Store methods, reads mined contract state and rechecks historical approvals from a full export and a single case. The node stops after the checks. A fresh run produces new addresses and digests.

The original 3–1 recommendation favours LC-012. The initial registration selects LC-018 because the contract is missing. The later contract is checked by another auditor. The first confirmation cannot be reused. A new confirmation allows LC-012, followed by a separate prospective policy revision. See `gate-run.json` for transaction hashes and `gate-ledger.json` for the ledger. Seven negative transactions must revert. The HTML displays recorded data and locally checks event hashes and links to approval digests. It cannot independently query a stopped blockchain. The command with `--allow-prefix` accepts internal consistency only.

## Connect a separate operator-managed EVM workspace

1. Compile with `node chain/compile.cjs` after the npm installation. Deploy the returned creation bytecode and ABI with two distinct, independently controlled addresses as constructor arguments. Check both public getters and the deployed bytecode through an independently trusted node. The Python application has no private keys or transaction broadcasting endpoint.
2. Create a private configuration file with the fields below. Substitute your own trusted RPC URL, numeric chain ID, confirmation depth, contract address and SHA-256 of the **deployed runtime bytecode bytes**. Immutable constructor addresses affect that hash. For a checked hex string returned by `eth_getCode`, use `hashlib.sha256(bytes.fromhex(code[2:])).hexdigest()` in Python. The example values are placeholders.

```json
{
  "rpc": "https://your-node.example",
  "chain": 31337,
  "contract": "0x0000000000000000000000000000000000000000",
  "runtime_sha256": "0000000000000000000000000000000000000000000000000000000000000000",
  "depth": 2
}
```

3. Run `credreview --db guarded.sqlite3 init --admin admin` then `credreview --db guarded.sqlite3 serve --gate gate.json`. Bind before opening the first case. A workspace with an existing batch cannot be retroactively protected. The database retains chain ID, depth, contract address and runtime digest. Omitting or changing these settings prevents startup. Keep backups and do not use an ephemeral chain for a persistent workspace.
4. A custodian checks the frozen data and submits the displayed lock calldata in a zero-value transaction to the configured contract. Wait for the required depth before voting. At authorisation, the custodian submits the proposal calldata. The supervisor independently checks the source evidence, current sequence, selection and digest, then sends the confirmation calldata from a separate wallet. Transactions may incur network fees. Repeat the latter two transactions for each approved correction or policy revision. The analyst can then register it.
5. Keep the bundle, independent signed checkpoints and institution-controlled chain history. Use `credreview verify-gate evidence.json --gate gate.json` for a full or scoped packet with access to historical state. Also verify the latest external checkpoint using the separate witness commands in `docs/evidence.md`. Rechecking approvals does not prove that the export includes the latest tail.

### What the contract checks

The lock contains an opaque case identifier and a commitment to the opening event and application-derived option tokens. These include affordable eligible choices, withholding and a policy-update option. Tokens are derived from a random case secret. The contract enforces the locked set, sender separation, strictly increasing revision numbers and matching confirmation digests. The workbench checks chain ID, pinned runtime, opening commitment, sequence, option, authority event hash and confirmation at a sufficiently deep block and again at the observed tip. A registration stores block identity and the covered authority digest. If a check fails the registration is not written. The gate covers the log prefix through the authority. Later registration references and assessments require a later checkpoint for independent coverage.

A contract sees opaque tokens, sequence numbers, activity, option counts, wallet addresses and timing. It cannot evaluate a credit report or verify off-chain facts. A commitment to a secret does not provide unconditional privacy. Use synthetic records for public demonstrations. Compromised custodians, colluding reviewers, a dishonest RPC or an external bank system that ignores the gate remain risks. The supplied deployment is for research and controlled shadow use. It has not undergone an independent production security audit.

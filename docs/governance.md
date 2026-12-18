# CredReview v0.3.1 | Corrections and two-party EVM approval

## Publication and review in v0.3.1

### What changes for a reviewer

- The registration form binds the notice number, its digest and the last consent to the draft on screen. If someone replaces that draft, an old tab gets HTTP 409. Reload and read the revised terms before trying again. Routine registrations without a notice still use the original authorisation.
- A withdrawal leaves the objection on file. The next notice of that kind in the same case links the earlier discussion and requires a public response. For a refiled dispute, both supervisors must give reasons and agree on whether it was addressed or is unrelated. Identical text for the same recipient, including spacing changes, cannot be labelled unrelated.
- A policy clause must contain 5 to 500 characters. Give a distinct finding and private source reference for each applicant. If a clause contains a decimal digit, explain the treatment just above and below the threshold in the public comparison field. This prompt also applies to dates and version numbers. Do not disclose names or individual records.
- Compare the proposal with the current list of rules. Choose **add** for a compatible clause. Choose **replace** and its target for a superseding clause. A policy revision may **retire** a selected clause without adding a replacement. A concurrent change to the list requires fresh publication and consent. Already opened batches retain their original snapshots.
- The board displays the posting time and the earliest registration time. The training default is zero minutes. Administrators can set `CREDREVIEW_NOTICE_MINUTES` from 0 to 525600 before starting the server. The interval is fixed at publication. Members may object throughout the wait and until registration. Refresh when the interval ends. There is no early override.

The public board is internal. A posting timestamp does not show that a member saw a notice. Institutions must arrange delivery, document acknowledgements and audit source evidence separately. No text check can establish impartiality or detect every contradiction.

### How a new rule takes effect

A verified document can trigger reconsideration even when nobody anticipated it at voting time. To give a particular applicant priority on that basis, the analyst must publish a general clause internally and document how the same test applies to every applicant in the batch. Two distinct supervisor accounts must approve the same draft. An objection by any signed-in member before registration or a supervisor's rejection stops that draft. A response and fresh review are required.

Registration adopts the clause and the decision in one transaction. Future batches in the same decision domain and data class inherit the clause even if the policy label changes. Previously opened batches keep their snapshots. A rule cannot make an ineligible or over-budget application selectable.

### Scope and responsibility

The initial path requires publication for a non-null selection outside the eligible baseline or a changed selection after a challenge. The post-registration path requires it for a replacement recipient and for a proposed policy version. Withholding has no recipient. A routine selection within the baseline can proceed with the normal independent authorisation. A submitted document that fails verification does not by itself become a rule.

The board shows the domain, data class, clause, rationale, number of comparisons, opinions, responses and status. An auditor can trace named actors in the full evidence export. The dedicated supervisor role has no private case view. Every member with an active account can object before adoption. The application blocks registration on a recorded objection, with a configurable minimum exposure period and no automatic notification. Provide adequate notice time, named accounts, role separation, privacy review and an independent complaints process. A new proposal after withdrawal requires a fresh approval and review. Intent, hidden affiliations and semantic equivalence across proposals cannot be inferred from the ledger.

### Interface and evidence

Before upgrading, back up the database and close open tabs. Finish or withdraw a pending legacy policy exceeding 500 characters before resubmitting. For older open notices without a current-rule snapshot, republish the draft and obtain new consents. Archived registrations keep their original replay rules. Use the full evidence bundle to check changes across batches.

- Take `previous` from the case's `oversight.previous` even after a withdrawal. Supply a response if present. The private comparison map needs distinct entries with at least five letters or digits after normalisation. The `boundary` field for numeric clauses needs at least ten letters or digits. Adopted rule IDs in `oversight.current` must be sent in order as `scope_ids`. Set `operation` to `add`, `replace` or `retire`. For the last two, supply `replaces` as an integer. A policy retirement publishes the reviewed retirement text.
- For approval on a refiled thread, supply `disposition` as `addressed` or `unrelated` plus a reason in `comment`. If reviewers disagree, object and republish. Review the whole linked thread. The application treats a case and decision kind conservatively and leaves semantic equivalence to people.
- Send the fields in `oversight.proof` unchanged at the top level of a release or revision registration request. Preserve the values displayed when the operator loaded the form. Do not refresh them silently or retry a conflict automatically. Server time determines the deadline. The digest commits to the publication interval. The ledger records posting and opinion times, without claiming confirmed delivery.


- Use `POST /api/batches/{id}/publish-rule` as analyst with the approved sequence in `authority`, `clause`, `rationale` and a private `checks` map keyed by every candidate ID. Republishing under the same authority requires the previous notice sequence in `previous` and a public `response`. A policy draft must match the independently reviewed clause exactly.
- Read `GET /api/rules`. Submit `notice`, `opinion` and `comment` to `POST /api/rules`. Any active account may submit `object`. Only independent supervisors may submit `approve` or `reject`. Two active approvals of the current draft are required at registration. After rejection or objection, a new notice starts at zero.
- Governed registrations contain `rule_id`, `rule_hash` and `mandate`. The latter identifies the second recorded consent. In protected mode both wallets confirm its digest, which commits through the log to the draft and the underlying approval. The EVM checks options and wallet confirmations. The workbench enforces supervision off chain.
- A new batch records its `standards` at opening. Its allocation requires `standards_checked`, a mapping from every applicant ID to the operator's comparison or reference covering all inherited clauses. Active addenda carry across labels in the scope. Review incompatible clauses before proceeding. Existing cases retain their history. Scoring and the substance of the checks remain human responsibilities.
- A full bundle supports account-status and cross-batch checks. A scoped packet omits the institutional roster and other case contents. It can show the recorded snapshot and approvals in that case. For independent verification use a separately trusted checkpoint. Earlier evidence retains its original protocol. Back up the database before upgrade and create two supervisor accounts for existing installations.

## Payment and closure requests in v0.2.3

For `POST /api/batches/{id}/outcome` keep the same `request_id` on network retries. IDs are scoped to the actor and batch. Use a UUID or another identifier of up to 48 characters. The browser generates one per submitted draft. Older callers can omit it and receive a server-generated ID. Retrying an accepted request returns its recorded event. Changing the contents of an existing ID returns 409.

An observation is identified by batch, decision, applicant, date and trimmed case-insensitive reference. Repeating a current conclusion under the same account reuses its event. A different reporter adds a source linked by `corroborates`. To correct a status, pass the integer `supersedes` of the current observation and a reason of at least five characters. The server rejects conflicting, stale or unrelated changes. Distinct voucher lines must carry distinct references. Prior observations keep their original dates and identifiers. The projected `current` flag is per observation, so filter on the effective registration as well when reporting current exposure. Historical duplicates marked `unresolved` require separate source reconciliation. No older ledger entries are overwritten.

A first `request-revision-close` accepts a null or absent `last_close`. After a dismissal, refresh and use the integer sequence of the latest decision in `pending_revision.closure_history` as `last_close`. Use a new handover evidence reference. Both checks occur in the write transaction. Reusing any prior reference for that proposal or sending an outdated sequence returns 409. Evidence authenticity still requires independent review.

## Upgrade from earlier workspaces

Back up the database while the workbench is stopped. Start the updated service, reload the client and check the version. The old ledger remains unchanged. Older events are verified under their recorded rules. Upgrading cannot repair an earlier observation assigned to the wrong applicant. Reconcile older payment references with source documents before reuse. Do not run old clients against an upgraded workspace.

### API changes

For `POST /api/batches/{id}/outcome`, submit `candidate` and integer `decision` from the displayed `effective.candidate` and `effective.seq` with the existing status, date and reference. The server checks both under the same write transaction. Missing, stale and withheld targets fail with 409. A policy-only update does not change this decision sequence. The application accepts no automatic retry against a new applicant.

For an inactive proposer, an active analyst submits `request-revision-close` with the proposal sequence, the pending approval sequence (or null), reason and reference. A distinct active auditor uses `decide-revision-close` with the proposal sequence, closure request sequence in `request`, explicit boolean `close`, reason and reference. An auditor who handled a decision in the case or approved the pending proposal cannot decide closure. No review or registration of the proposal can occur during a pending closure request. A restored original proposer may withdraw. A confirmed closure changes neither the last registered applicant nor the policy. All earlier events remain verifiable. No prior approval may register a new proposal, including in guarded mode. The closure itself is a local administrative event, not an on-chain allocation.

The account of the actual approving auditor must be active at the time of initial, correction or policy registration. Re-enabling an account restores eligibility for a still-current approval. Completed registrations are unaffected by subsequent deactivation. Full exports check historical account status. A case proof cannot establish account status because the roster is omitted.

## Independence and replay

An earlier authoriser superseded before registration can still assess ballots, subject to the other role checks. The original final authoriser and all decision correction reviewers, including those who dismissed a correction, are excluded from voter assessment. This exclusion starts at review. Assessment participation also excludes the actor from later decision reviews, even if the grade was replaced. A correction of the allocation is distinct from a prospective policy amendment.

The workbench checks active accounts before a decision proposal, review and registration. With substantive ballots it reserves at least two eligible assessors to keep a second signature available. Before registration, an inactive approver must return or the proposer can withdraw and resubmit. Account availability may change after registration. The administrator must supply enough independent staff. The service checks accounts, and cannot verify that separate accounts belong to separate people.

New batches pin the rule in their opening event. Existing ledgers retain their original replay rules for archived events. New workflow actions on older batches carry a separate marker. The full ledger can replay roster changes. A scoped proof omits account events and checks case-level separation only. Each new registration reference must be unique within the case, ignoring surrounding whitespace and letter case. The current policy suggestion follows all successors within the same domain and data class.

## What changes in a case

The first record is permanent in the application history. An authorised correction may change the current allocation. An analyst or auditor may describe any new circumstance in free text. No list of permitted reasons is required. The initial rule, panel, scores, votes, and reasons remain available. Eligibility and the approved budget still limit the candidate set. If those inputs were wrong, document the error, withhold or cancel as appropriate, and create a corrected batch. The workbench does not move money or undo a bank transaction.

| Action | Controls | Effect |
| --- | --- | --- |
| Challenge before registration | New reasons, evidence reference, different auditor | Invalidates the old authority. A new decision is required. |
| Propose a correction after registration | Analyst or auditor, current sequence, topic, reason, evidence reference | The effective decision stays unchanged. |
| Review a proposal | A different auditor from the proposer, original authoriser and current decision authoriser | Dismissal closes the proposal. Approval of a new recipient or policy leads to publication. |
| Register an approved correction | Publication and two supervisory consents for a replacement recipient, analyst, current approval sequence, fresh reference, EVM checks in protected mode | A new decision becomes effective. The first registration remains in the export. |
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

The original 3–1 recommendation favours LC-012. The initial registration selects LC-018 because the contract is missing. The later contract is checked by another auditor. After public review within the installation, both supervisors approve the addendum. The first confirmation cannot be reused. A new confirmation allows LC-012, followed by a separate prospective policy revision. See `gate-run.json` for transaction hashes and `gate-ledger.json` for the ledger. Seven negative transactions must revert. The HTML displays recorded data and locally checks event hashes and links to approval digests. It cannot independently query a stopped blockchain. The command with `--allow-prefix` accepts internal consistency only.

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
4. A custodian checks the frozen data and submits the displayed lock calldata in a zero-value transaction to the configured contract. Wait for the required depth before voting. After authorisation and any required supervisory approvals, the custodian submits the proposal calldata. The supervisor independently checks the source evidence, current sequence, selection and digest, then sends the confirmation calldata from a separate wallet. Transactions may incur network fees. Repeat the latter two transactions for each approved correction or policy revision. The analyst can then register it.
5. Keep the bundle, independent signed checkpoints and institution-controlled chain history. Use `credreview verify-gate evidence.json --gate gate.json` for a full or scoped packet with access to historical state. Also verify the latest external checkpoint using the separate witness commands in `docs/evidence.md`. Rechecking approvals does not prove that the export includes the latest tail.

### What the contract checks

The lock contains an opaque case identifier and a commitment to the opening event and application-derived option tokens. These include affordable eligible choices, withholding and a policy-update option. Tokens are derived from a random case secret. The contract enforces the locked set, sender separation, strictly increasing revision numbers and matching confirmation digests. The workbench checks chain ID, pinned runtime, opening commitment, sequence, option, authority event hash and confirmation at a sufficiently deep block and again at the observed tip. A registration stores block identity and the covered authority digest. If a check fails the registration is not written. The gate covers the log prefix through the authority. Later registration references and assessments require a later checkpoint for independent coverage.

A contract sees opaque tokens, sequence numbers, activity, option counts, wallet addresses and timing. It cannot evaluate a credit report or verify off-chain facts. A commitment to a secret does not provide unconditional privacy. Use synthetic records for public demonstrations. Compromised custodians, colluding reviewers, a dishonest RPC or an external bank system that ignores the gate remain risks. The supplied deployment is for research and controlled shadow use. It has not undergone an independent production security audit.

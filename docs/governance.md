# CredReview v0.7.0 | Corrections and EVM approval

For three-role operation and confirmation reconciliation, use [the updated guide](controls.md). The two-wallet configuration below remains supported.

## English rules in v0.6.2

Use one duty per clause. Protocol 14 checks the full object phrase for a second verb in the controlled vocabulary, even after an adverb or in a subordinate clause. “File documents & immediately verify invoices.” and “File documents before you verify invoices.” both require clarification. Submit “File documents.” separately. If an active rule prohibits verification, an analyst must resolve that prohibition through policy review before asking staff to verify invoices. “File documents, invoices.” is a list of objects and remains admissible.

This conservative test can flag a noun that also names an action. Rephrase ambiguous wording. The reader allows selected final nouns, such as “record” in “Retain the buyer confirmation record.” It cannot judge unrestricted paraphrases, synonyms or intent. Supervisors review the substantive meaning.

Archived protocol 13 notices retain their original reading. Run `credreview preflight reproduction/protocol13/U01.json` to see rule 36 flagged before reuse. This example intentionally exits with a nonzero status. The corrected example is `reproduction/protocol13/repaired.json`.

### Observation calendar

New batches use the fixed UTC+08:00 offset by default. For a UTC deployment set `CREDREVIEW_OBSERVATION_ZONE=UTC` before seeding or opening new batches. Only `UTC` and `UTC+08:00` are supported. Invalid settings prevent opening. The workbench displays the latest accepted observation date. Refresh a form left open across midnight. The API checks the date independently. At 00:01 on 26 December in Beijing a new default batch accepts 26 December, whereas a UTC batch accepts dates through 25 December. The opening event records the zone, so changes to the deployment setting cannot alter an existing batch. Protocols 12 and earlier retain UTC. All event timestamps remain UTC.

### Filing and retention

Protocol 12 introduced the following comparison, retained in protocols 13 and 14. CredReview treats filing and retaining the same material as potentially overlapping duties. If invoices must not be filed, both “Retain invoices.” and “Invoices must be retained.” pause publication for clarification. A clearly different object or a disjoint scope still passes this comparison. Clarify the boundary or request a reviewed policy replacement. Replay respects recorded protocol 11 outcomes. Run `credreview preflight reproduction/custody-v11.json` to see the two legacy rules that need attention before reuse.

### Try a scope change

Finish Case B in the offline demo and open **Rule review**. The active rule counts domestic receipts. Set the action to **Exclude**. Domestic or all receipts conflict with the active rule. Foreign receipts can go to review because the two scopes are disjoint. Switch the interface language and observe that both the generated English clause and the decision stay the same. These nine recorded combinations illustrate the Python checks. The offline page never registers a decision.

### Create a rule in the workbench

1. Open an authorised exception as the analyst. For a change to future policy, open a registered case and propose a new policy version.
2. Open **Build an English rule**. Choose a subject, a scope and an action. For a threshold, choose a comparison and enter a decimal amount in CNY. Leave both blank for an unrestricted amount.
3. Click **Use this rule**. This copies the generated English sentence into the editable clause. After changing any selection, click the button again. The clause field is the text submitted for review. Read it before submitting.
4. Explain the rationale publicly. For each retained rule, explain why the instructions can coexist. Privately record a reference and finding for every applicant. Add distinct source locations for repeated findings. A threshold also requires a boundary comparison and a separate sample from each approving supervisor.
5. Publish the notice. Two distinct eligible supervisors must approve that same version. A subsequent objection pauses adoption. Answer the objection, republish and obtain both approvals again. After the notice period, register the decision with its current approval record.

| Field | Supported values |
| --- | --- |
| Subject | receipts, receivables, loans, contracts, invoices, payments, documents |
| Scope | all, domestic, foreign, matured, unmatured, fixed rate, floating rate, buyer-confirmed, unconfirmed, supplier-confirmed |
| Action | include, exclude, verify, retain, file |
| Operator | <, <=, =, >=, > or no comparison |
| Amount | CNY decimal string with up to 12 integral digits and two decimal places |

**Example.** Choose contracts, all, include, <= and 50000. The resulting clause reads “Contracts at most CNY 50000.00 must count.” A proposal excluding amounts above 50000 can be reviewed. Excluding amounts at or above 50000 conflicts at the boundary.

Controlled English also permits a single procedural instruction such as “Verify buyer confirmation before the contract deadline.” This text requires human review. Submit a separate rule for each duty. The system does not translate, verify evidence or determine the meaning of arbitrary prose. English templates constrain the rule. Applicant findings and other private records may retain their original wording.

### Check a manual edit

A prohibition on verifying invoices can coexist with “Verify loans.” Both “Verify invoices.” and an ambiguous instruction about the same duty stop for clarification. Use the English fields to make the object or scope explicit. If the intended change reverses an existing rule, use supervised policy replacement.

Changing a builder option disables submission. Generate the clause again or edit the text directly. For example, entering 10.123 as a CNY threshold fails because amounts use at most two decimal places. A failed build clears the field. Type a valid English clause or use the restore checkbox on the publication form. Wait for the new preview, read the exact clause and submit. Restoring a clause also triggers a new check. An intervening objection or policy change still requires review.

### Upgrade safely

Back up the database. Export a full bundle and run `credreview preflight FILE.json`. Review any `unresolved`, `revision_required`, `conflicts` or `split_required` entries. Unsupported active clauses prevent a new batch in that scope. In a registered case, propose an English replacement or retirement referencing the active rule ID. Obtain independent review, publish, secure both approvals and register. Repeat for remaining IDs and preflight a fresh export. Earlier entries stay intact. Republish pending older notices under protocol 14. If an older policy proposal cannot be expressed as approved, withdraw it and submit a new proposal.

A successful replay means the recorded sequence passed its historical checks. The upgrade preflight applies the current standard separately. A pair may appear in more than one category. An unresolved pair can stop a new batch even when `revision_required` is empty. To try both paths on synthetic exports, run the following commands from the project root. The second command should report rules 23 and 36 and exit with a nonzero status.

```bash
credreview preflight reproduction/protocol10/D1d.json
credreview preflight reproduction/protocol10/D1b.json
credreview preflight reproduction/transition-D1b.json
```

### Interpret a weight

An indeterminate assessment adds no observation. A first supported assessment gives 37/36. A first material error gives 35/36. A first minor error gives 91/90 because its 70 points exceed the prior mean of 50. In a synthetic two-to-two vote, even that small increase can change the adaptive recommendation. The score records assessed performance under these choices and cannot establish integrity.

## Protocol 14 for API clients

An authenticated analyst can send the following JSON to `POST /api/rules/preview` with the session and CSRF token. Preview never writes a record. The same `rule` object can replace the clause field on a policy proposal or notice. All approval, case, comparison and evidence fields remain mandatory as applicable.

```json
{"rule":{"subject":"contracts","scope":"all","action":"include","operator":"<=","amount":"50000"}}
```

The server generates the English clause and a reading with subject, scope, action, direction, amount and operator. If a client also submits a clause, the strings must match exactly. The notice stores the text and derived reading. The same controlled English text can also be submitted directly. Publication rechecks the active set. Opposite actions on the same subject and overlapping scopes conflict when their amount intervals share at least one payable cent. Qualifiers on different axes can overlap. A procedural note leaves substantive comparison to the supervisors.

New notices carry `review_protocol=14`. New batches store `public_review=14`. The opening records `observation_zone`. For released batches the analyst and auditor views include `observation_limit` as an ISO date. Historical replay selects the recorded protocol. Versions 0.3.9 through 0.3.12 used the same protocol identifier. The frozen version 10 reader uses the original grammar, so a replay cannot determine which intermediate build originally admitted a clause. Preflight evaluates the active set under the current grammar.

When using the preview service, pass the returned `clause_digest` unchanged with the exact clause. An empty or stale digest returns HTTP 409. Non-interactive clients may omit this preview field. The server still validates the submitted rule and its current context. The digest is a check for stale form text, not an authorisation credential. A fresh registration cannot use an old approval. Case corrections can add a rule. Replacement and retirement require a reviewed policy proposal.

- For publication and each approval submit a public `compatibility` object. Its string keys are all current notice IDs except the target being replaced. Retirement adds no text and needs no such comparison. Each value must explain how the clauses work together in at least ten letters or digits (500 characters maximum). An approving supervisor cannot simply copy the analyst's reason. Example with one retained rule: `{"compatibility":{"28":"Both requirements apply to the same buyer confirmation."}}`. No extra fields are required on a simple objection.
- A member may object with `opinion="object"` and `request_limit=true`. The supervisor menu exposes this choice. Check `oversight.require_limit` on the revised form. The objection is public. The requirement follows the disputed thread on republication.
- A private `locator` (2–160 characters) may accompany the reference and finding. For repeated wording, supply distinct reference and locator pairs with meaningful locations. Neither credential nor document truth is established by these checks.

- A policy proposal carries `operation` with one of `add`, `replace` or `retire`, and `replaces` with null for addition or the current integer notice ID otherwise. The server obtains the old clause from the active rules in the same scope and freezes it with the proposal. Approval refers to this immutable proposal. If the target is no longer active, submit another proposal. An individual decision can publish only `add`.
- Publish using the displayed `authority`, `previous`, `seen_opinion` (zero if none) and `responding_to` (blocking opinion ID or null) from `oversight`. Provide a public `response` for a previous notice. The server checks the latest opinion under the write lock. A new blocking comment suspends the round. On HTTP 409 read the refreshed discussion before resubmitting. Do not retry silently. Private drafts survive this conflict only in the current browser view.
- Send `scope_ids` as the ordered IDs from `oversight.current`. For a policy, the submitted operation, target and clause must match the reviewed proposal. A subsequent change in the active list requires fresh publication. Registers must still present the three fields in `oversight.proof`.
- Submit boolean `limited` with every notice. Provide `boundary` if true or if the text contains a recognised numeric expression. Each approving supervisor then supplies `sample`, an independent explanation of how nearby cases compare. Each explanation needs at least ten letters or digits. The detector covers decimal digits, common Chinese numerals and selected English number words. It may flag nonbinding dates or miss indirect thresholds.
- Both `checks` and `standards_checked` map every applicant ID to an object such as `{"reference":"INV-A","finding":"Buyer confirmed payment before maturity."}`. References must contain at least three letters or digits. Each finding needs five letters or ideographs after numeric and punctuation removal. Identical pairs and common numbered placeholders are refused. Store source files separately. The public board provides only the count and public review data.
- The frozen `standards` list governs new batches. Where a recorded version points to a displaced clause or retirement, `policy_history` preserves the source wording without making it effective. Cross-batch verification requires the full export.

- For approval on a refiled thread, supply `disposition` as `addressed` or `unrelated` plus a reason in `comment`. If reviewers disagree, object and republish. Review the whole linked thread. The application treats a case and decision kind conservatively and leaves semantic equivalence to people.
- Send the fields in `oversight.proof` unchanged at the top level of a release or revision registration request. Preserve the values displayed when the operator loaded the form. Do not refresh them silently or retry a conflict automatically. Server time determines the deadline. The digest commits to the publication interval. The ledger records posting and opinion times, without claiming confirmed delivery.


- Use `POST /api/batches/{id}/publish-rule` as analyst with the approved sequence in `authority`, `clause`, `rationale` and a private `checks` map keyed by every candidate ID. Republishing under the same authority requires the previous notice sequence in `previous` and a public `response`. A policy draft must match the independently reviewed clause exactly.
- Read `GET /api/rules`. Submit `notice`, `opinion` and `comment` to `POST /api/rules`. Any active account may submit `object`. Only independent supervisors may submit `approve` or `reject`. Two active approvals of the current draft are required at registration. After rejection or objection, a new notice starts at zero.
- Governed registrations contain `rule_id`, `rule_hash` and `mandate`. The latter identifies the second recorded consent. In protected mode both wallets confirm its digest, which commits through the log to the draft and the underlying approval. The EVM checks options and wallet confirmations. The workbench enforces supervision off chain.
- A new batch records its `standards` at opening. Its allocation requires `standards_checked`, a mapping from every applicant ID to both the evidence reference and the finding covering all inherited clauses. Active addenda carry across labels in the scope. Review incompatible clauses before proceeding. Existing cases retain their history. Scoring and the substance of the checks remain human responsibilities.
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
npm --prefix src/chain ci --ignore-scripts --no-fund --no-audit
node src/chain/demo.cjs --out gate-output
python scripts/render_gate.py gate-output gate-output/Replay.html
python -m credreview verify gate-output/gate-ledger.json --allow-prefix
```

The process compiles ReviewGate.sol with solc 0.8.30 for the Paris EVM, starts disposable Ganache 7.9.2 on a random loopback port, deploys a fresh contract and uses three temporary accounts. One local process controls the test accounts. No external wallet, tokens or real application records are needed. The test calls the real Store methods, reads mined contract state and rechecks historical approvals from a full export and a single case. The node stops after the checks. A fresh run produces new addresses and digests.

The original 3–1 recommendation favours LC-012. The initial registration selects LC-018 because the contract is missing. The later contract is checked by another auditor. After public review within the installation, both supervisors approve the addendum. The first confirmation cannot be reused. A new confirmation allows LC-012, followed by a separate prospective policy revision. See `gate-run.json` for transaction hashes and `gate-ledger.json` for the ledger. Seven negative transactions must revert. The HTML displays recorded data and locally checks event hashes and links to approval digests. It cannot independently query a stopped blockchain. The command with `--allow-prefix` accepts internal consistency only.

## Connect a separate operator-managed EVM workspace

1. Compile with `node src/chain/compile.cjs` after the npm installation. Deploy the returned creation bytecode and ABI with two distinct, independently controlled addresses as constructor arguments. Check both public getters and the deployed bytecode through an independently trusted node. The Python application has no private keys or transaction broadcasting endpoint.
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

### Repairing a successor before its first batch

A newly registered policy can contain a legacy compound duty even when no batch has opened under that version. In the case that registered this successor, the analyst can choose **replace** or **retire** for the flagged duty. The case view exposes eligible IDs in `repair_ids`. The repair proposal carries `repair_source` equal to the current successor label and a fresh target policy label. Reuse of a retired source for an ordinary addition remains blocked. A new approval from an independent auditor, publication and two supervisor approvals are required. The replacement is checked against the remaining active rules. A stale successor requires a fresh proposal. The original batch retains its original policy.

For the 39-event prefix in `reproduction/protocol12/repaired.json`, clause 36 prevents a new opening. Events 40–45 replace the compound duty by a single filing duty through review. Event 46 opens the next batch with policy RANK-v4, whose predecessor is RANK-v3. Event 52 records the decision.

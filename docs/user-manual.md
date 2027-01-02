# CredReview User Manual

**CredReview v0.7.0**

CredReview is a self-hosted workbench for reviewing exceptions to a credit ranking supplied by your organisation. An analyst freezes the shortlist and policy, committee members vote independently, and an auditor reviews the recommendation before the analyst registers a decision. Each batch allocates one priority slot. The workbench records the decision and its evidence references. Loan disbursement and custody of the underlying documents stay with the organisation.

| If you want to… | Start here |
| --- | --- |
| See how a 3–1 vote can produce different outcomes | [Open the standalone demo](#1-open-the-standalone-demo) |
| Practise as an analyst, reviewer or auditor | [Install the workbench](#2-install-the-workbench) and [run a training case](#3-run-a-training-case) |
| Set up a separate workspace for an internal shadow review | [Prepare a shadow review](#4-prepare-a-shadow-review) |
| Re-run the experiment or verify exported records | [Reproduce and verify](#5-reproduce-and-verify) |

## Recount votes in public minutes

Start with the [bilingual report](../reproduction/minutes/minutes.html). Follow the [motion audit guide](minutes.md) to enter a new set or compare two transcriptions. The [source register](public-records.md) gives all 27 document links. The new audit is isolated from the account database, panel studies and organisational rules.

## Research mode

To study how delayed assessments affect past decisions, use the [panel CSV guide](panel-replay.md). The command reads no account database. Trying a policy in a retrospective file cannot change a registered decision.

## English rules retained from v0.6.2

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

## Other review controls

**Record a payment observation.** Check the applicant and registration number above the form. A change to the effective registration invalidates open forms, even if the same applicant later returns. If the request is rejected, refresh the case and check the original payment document. Do not reassign a past observation to the new applicant. The current form records observations only for the current registration.

**Decide on a proposed assessment change.** Compare the two records in the evidence table. Check the reason, evidence reference, ballot and registration. Select confirm or dismiss, enter your independent reason and evidence reference, and submit. Changing the proposal clears the disposition and your draft comments. If a linked registration has changed, dismiss the stale proposal and request a new one.

**Handle a departure.** When an approver becomes inactive before registration, the workbench pauses registration. For an initial decision, raise a challenge to seek a new authorisation. For a proposed revision, the active proposer can withdraw it. If that proposer is inactive, a replacement analyst opens the pending case and requests closure with a reason and handover reference. An independent auditor examines the request and explicitly confirms or declines it. Confirmation ends the proposal and retires the approval. The last registered allocation or policy remains in force. Resubmit any necessary change as a new proposal. Declining closure leaves the old proposal pending. Registration still requires an active approver.

**Read the results.** The experiment summary has a status for each of the four reviewers. A rejected attempt is not assessed. An inconclusive assessment is recorded but unscored. Only a scored finding changes the evidence sample for the next batch.

## Assignment and evidence

**Check who can take the case.** The assignment panel lists eligible decision reviewers and assessors. An earlier authoriser superseded before registration can still assess ballots, subject to the other role checks. The original final authoriser and anyone who reviewed a decision correction cannot assess voters in this case. Anyone who recorded, proposed, confirmed or dismissed an assessment cannot review a decision correction. This includes pending proposals. A policy for future cases is reviewed separately.

**Practise a handoff.** Have `audit1` authorise the initial allocation. The analyst registers it, proposes a correction and asks `audit2` to review. Register the approved correction with a new reference. Have `audit3` assess a voter and `audit4` propose a change. Another eligible assessor, such as `audit3`, confirms or dismisses it. An account cannot confirm its own proposal. Only a confirmed change replaces the prior grade. If the panel has too few people, use the switch-account button to sign out. An administrator can add an independent auditor or reactivate an eligible account. Refresh and reopen the case. Do not share credentials or use multiple logins for one person in operational work.

**Upgrade existing workspaces.** Back up the database first. A fresh training database supplies four auditor accounts. Existing installations keep their accounts and original evidence. Additional independent people may be needed for successive changes. No valid votes means no voter assessment. A sole valid vote leaves one eligible voter.

**Link evidence to a reason.** If a voter backed the current off-ranking selection, select the supported finding. Tick the optional box only when the evidence supports the displayed reason and registration number. Unlinked grades still affect weights under the usual rules. They never contribute to a policy review signal. If a linked proposal has gone stale, dismiss it and submit fresh evidence.

## Working with corrections

For the three-role configuration, [see the control experiment](controls.md). Select the correct network and check the frozen contract and role addresses before using any wallet. The integrated training demo uses only synthetic records and a disposable network.

**Try the recorded blockchain case.** Open `CredReview_Reviewer_Demo.html`, select **Blockchain replay** and follow the six steps. A seasonal contract arrives after the analyst has registered LC-018. The rule is published and approved by two supervisors. The old digest fails when reused. Confirmation of the new digest allows registration of LC-012 together with the addendum. A later policy refinement undergoes its own review. Select **Verify recorded ledger** for an offline hash check. On Windows, `Run_Blockchain_Demo_Windows.cmd` compiles and deploys the contract on a fresh local test chain, checks the decisions, and opens the new replay. It needs Node.js with npm and Python 3.11 or later.

**Correct an existing registration.** In a completed case, the analyst or an auditor can open the correction panel. Select the alternative, write a free-text topic, explain the new circumstance and give a supporting reference. The file picker can compute a local SHA-256 digest. A different auditor, independent of the previous decision and proposer, reviews the evidence. Before registering a new recipient, complete the publication and supervision steps above. The decision history shows the first and current records. A dismissed or withdrawn proposal stays in the history.

**Change future rules.** In the same panel choose the future rule option. Select the operation and any required target. Supply the new version, written clause, topic and supporting evidence. After independent review, publication of the exact approved clause, supervisory approval and registration, use the new version for subsequent batches. Old cases retain their snapshots. This changes the policy reference and clause, leaving scoring inputs under operator control. Independent assessment of each voter remains a separate action. See `docs/governance.md` for the version scope, review signals and contract setup.

## Compare tied decisions offline

Open `reproduction/tie_study.html`. This English/Chinese report uses synthetic results. Select the sample and scenario, then the same cohort and seed for all seven policies. Start with the replication after the switch. Choose “All unresolved ties” to compare all 255 cases, including deferrals. The second filter retains only cases resolved by full-history weighting and can bias comparisons. Move the waiting-cost slider to see an illustrative trade-off, or export the current rows as CSV. No data are submitted. The report has no effect on workbench voting.

## 1. Open the standalone demo

1. Open `CredReview_Reviewer_Demo.html` in a current desktop browser. The demo runs offline and requires no Python installation or account. Select **English** or **Chinese** in the upper-right corner.
2. Choose **Case A**, **B**, **C** or **D**. Each begins with the same voting intentions. Three reviewers want to choose LC-012, whose score is 12 and whose request is CNY 130,000. One reviewer prefers the baseline, LC-018, whose score is 18 and whose request is CNY 100,000.
3. Choose **Play step by step** and **Submit ballots** to see which submissions count. In an eligible case, select **Seal and tally**, then **See the review result**. Follow the remaining buttons to record the authorisation and assessment.
4. Select **Compare the tallies** to see each reviewer's weight before and after the case. At the bottom of the page, select **Verify ledger** to check the original record. Select **Test a changed ballot** to see how the verifier detects a change to a copy.

The demo replays synthetic records generated by the CredReview engine. The browser checks those records against the checkpoint bundled with the page.

| Case | What happens | Next weight of each of reviewers 1–3 |
| --- | --- | ---: |
| **A. Budget limit** | The CNY 120,000 limit makes LC-012 ineligible for this allocation. The three submissions for LC-012 are rejected. Reviewer 4’s sole valid vote matches the highest eligible score. The auditor checks the ranking and LC-018 is registered. | 1.000 |
| **B. Verified exception** | The four ballots count under the CNY 150,000 limit. After an initial decision in favour of LC-018, the analyst provides verified contract and repayment information. A different auditor verifies the contract. All three applicants are checked before two supervisors approve the common rule. The analyst registers LC-012 and the rule together. | 1.028 |
| **C. Contradicted claim** | The 3–1 tally is recorded. Independent records contradict the claimed receivable. The auditor authorises LC-018, and an independent assessment records a material error for each of reviewers 1–3. | 0.972 |
| **D. Unverified claim** | The 3–1 tally is recorded. The auditor cannot verify the claim and authorises LC-018 under the experiment rules. The assessment remains on record as indeterminate and is excluded from scoring. | 1.000 |

Each accepted ballot is reviewed individually. In A, the first three attempts stay on file without a grade. The fourth ballot is inconclusive about the receivable. In B–D, reviewer 4 can defer to the score without taking a position on the receivable (weight 1), or explicitly deny it (weights 35/36, 37/36 and 1 respectively). The script supplies these findings. Each scenario starts with fresh weights.

## 2. Install the workbench

Use **Python 3.11 or later** and the complete v0.7.0 project folder, including `dist/`.

### Windows

1. Extract the project to a writable local folder. Double-click `Start_Training_Windows.cmd`. The launcher uses the bundled v0.7.0 wheel and creates the seeded training database on first use. Installing missing Python dependencies may require an internet connection.
2. Leave the terminal open and browse to <http://127.0.0.1:8765>.
3. Sign in with one of the training accounts below. The launcher keeps progress in `training.sqlite3`.

### macOS or Linux

In a terminal, open the project folder and run the following commands. Run the seeding command once against a fresh training database.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install dist/credreview_workbench-0.7.0-py3-none-any.whl
credreview --db training.sqlite3 demo --seed
credreview --db training.sqlite3 serve
```

Open <http://127.0.0.1:8765> once the server starts. On later visits, activate the same environment and run the last command again. Windows PowerShell can use the same `credreview` commands after activating `.venv\Scripts\Activate.ps1`.

### Training accounts

The default shared training password is **`CredReview-demo-2026`**. Use these accounts only with the fictional training database. Sign out before switching roles, or use separate browser profiles.

| Role | Training accounts | Responsibilities |
| --- | --- | --- |
| Administrator | `admin` | Create named accounts and manage access. |
| Analyst | `analyst` | Freeze a shortlist, seal the ballots and register the current independent decision. |
| Reviewer | `reviewer1` through `reviewer5` | Cast or revise a ballot before sealing, give an evidence reference for an exception, or recuse. |
| Supervisor | `oversight1`, `oversight2` | Review a general rule and approve, reject or object on the internal board. |
| Auditor | `audit1`, `audit2`, `audit3`, `audit4` | Authorise, correct or withhold a recommendation. Make independent assessments and export evidence. |

## 3. Run a training case

Open `TRAIN-001` in the workbench. The seeded exercise uses three assigned reviewers, a **2–1** vote and different amounts from the four standalone demo cases. The workbench interface uses Chinese labels. The steps below describe the controls in English.

1. **Submit the ballots.** Sign in as `reviewer1` and select LC-012. Enter a reason and a fictional evidence reference such as `TRAIN-EVIDENCE-012`. Repeat as `reviewer2`. Sign in as `reviewer3` and select the baseline, LC-018. LC-021 has the highest score in this training batch and exceeds the budget.
2. **Seal and tally.** Sign in as `analyst` and seal the ballots. Each assigned member must cast a ballot, recuse or have a recorded hard-limit rejection. Count the latest accepted vote once per member. One valid vote can recommend an applicant. With zero votes, send the eligible ranking for independent review. A tied top score requires an explicit selection or withholding. All registrations require independent authorisation. The workbench shows both the equal and adaptive totals. The equal tally recommends LC-012 in this exercise.
3. **Review independently.** Sign in as `audit1`. Choose to uphold, correct or withhold the recommendation. To practise a correction, select LC-018 and record the reason and an evidence reference. If new evidence arrives before registration, submit a challenge from the analyst or auditor account. The challenge invalidates the current authorisation. A different auditor must issue the replacement.
4. **Register the decision.** If publication is required, complete the notice and supervision exercise above first. Sign back in as `analyst`, check the current authorisation and register the decision with an external reference such as `TRAIN-REGISTER-001`. The reference links the decision to the organisation's register in a real shadow review.
5. **Record the assessment.** Sign in as `audit2` if `audit1` issued the final authorisation. Record a finding against a named reviewer using a reason and evidence reference. The final authorising auditor cannot assess that case. To practise a revision, sign in as `audit3` and propose a change to the finding. A different eligible assessor can then confirm or dismiss the revision. The original finding remains in effect until confirmation.

The original batch keeps its opening weights. CredReview uses the latest confirmed findings when opening a new batch in the same decision domain and data class. Supported, minor-error and material-error findings contribute 100, 70 and 0 points respectively. An indeterminate finding stays in the audit trail and contributes neither points nor a scored case. Formal integrity restrictions follow a separate process and require independent confirmation.

## 4. Prepare a shadow review

Use a separate database and separate named accounts for an authorised, pseudonymous shadow review. Initialise the database, set the administrator password when prompted, and start the local service.

```sh
credreview --db pilot.sqlite3 init --admin admin
credreview --db pilot.sqlite3 serve
```

As the analyst, create a batch with a policy reference, decision domain, data class, currency, budget and at least two assigned reviewers. Supply at least two eligible candidates whose requests fit the budget. Use `src/credreview/examples/applicants.csv` as the import template.

```csv
id,score,amount_minor,eligible,source
LC-018,1800,10000000,true,DEMO-CASHFLOW-018
LC-012,1200,9000000,true,DEMO-CASHFLOW-012
```

Use a stable pseudonymous ID and an externally supplied, comparable score. Enter the amount in the currency's smallest unit. For CNY, `10000000` represents CNY 100,000. Use `true` or `false` for eligibility and a controlled source reference in the last column. Keep the underlying documents in your authorised archive.

Internal batches use **equal voting** for the recommendation and show the adaptive tally alongside it for comparison. Research batches can select adaptive voting as the provisional rule. The local service binds to loopback. A shared institutional pilot requires an organisation-managed access setup. See `docs/operations.md` in the v0.7.0 project for proxy configuration and backup procedures.

## 5. Reproduce and verify

### Reproduce the four demo cases

Run the experiment from a terminal where CredReview is installed. Each case produces a ledger, a checkpoint and a transcript of submission attempts and workflow checks. The file `summary.json` records the case outcomes and next-batch weights.

```sh
credreview experiment-3to1 --out three-to-one-output
cd three-to-one-output
credreview verify supported-ledger.json --checkpoint supported-checkpoint.json
credreview replay supported-ledger.json PAIR-002 --checkpoint supported-checkpoint.json
```

In the replay, `PAIR-002` is the follow-on batch. Reviewer 1's opening weight should be `37/36`, approximately 1.028. To reproduce the historical workload and the larger synthetic comparison, run `credreview evaluate --out reproduction-output` from the project directory. Compare its summary with `reproduction/summary.json`.

### Export and check a workbench case

| Export | Use it when you need to… |
| --- | --- |
| **Full evidence bundle** | Reconstruct a batch, its opening weights and both tallies. The bundle includes named activity and reasons. Share it with authorised recipients. |
| **Checkpoint** | Record the reference sequence and digest. An independent custodian can retain or sign this reference. |
| **Closed-case proof** | Disclose a single registered or cancelled case while keeping other case details out of the export. Other events appear as opaque verification headers. Full-bundle replay is required to recalculate weights using other cases' history. |

If the full export is blocked, check for any batch still open for voting. The seeded workspace starts with **TRAIN-001 and TRAIN-002**. Handle the remaining open batch through its normal workflow, or use the closed-case proof to share one completed case while the other remains open.

With the bundle and a checkpoint from the same workspace, use the commands below. For a closed-case proof, use the checkpoint from the same deployment at or after the case's last disclosed event.

```sh
credreview verify credreview-bundle.json --checkpoint credreview-checkpoint.json
credreview replay credreview-bundle.json TRAIN-001 --checkpoint credreview-checkpoint.json
credreview verify-case credreview-case-TRAIN-001.json --checkpoint credreview-checkpoint.json
```

For an operational audit, obtain the checkpoint independently or use a signed checkpoint and a trusted public key. Consult `docs/evidence.md` for the signing and custody procedure. When exploring synthetic data without an independently retained reference, `--allow-prefix` explicitly accepts an internal chain check. That result cannot establish whether later events were omitted. A matching digest checks the record against the reference. The underlying evidence and decision reasoning still require review.

## 6. Troubleshoot

| What you see | What to check |
| --- | --- |
| The Windows launcher closes or reports startup failure | Confirm Python 3.11 or later is installed, the files were fully extracted, and the v0.7.0 wheel is in `dist/`. Check the terminal error and network access for installing any missing dependencies. |
| The browser cannot connect | Keep the server terminal open and use the address it prints. If port 8765 is occupied, stop the earlier CredReview instance or add `--port 8766` to the manual `serve` command and open that port. |
| A reviewer cannot vote or an analyst cannot seal | Confirm the reviewer is assigned, the batch is open for voting, and the candidate passes eligibility and budget checks. To seal, check every assigned reviewer has responded. Batches opened under the earlier two-vote rule retain it. |
| The analyst cannot register | Check that a current independent authorisation exists. After a challenge, a different auditor must issue the replacement. Check the batch for any reported integrity or migration restriction. |
| Verification reports that a checkpoint is missing or does not match | Use the correct reference from the same deployment. Match the signed checkpoint with its trusted public key. The standalone demo includes its own training checkpoint. |

Project files and issue tracker are available in the [CredReview repository](https://github.com/SHELLY000/CredReview).

### If no batch can open under the new policy

Open the registered case that created the current policy. The repair form lists compound duties that were previously accepted and now need splitting. Replace or retire the flagged rule under a fresh version. Submit supporting evidence and obtain independent review and both supervisor approvals. Check the new export with `credreview preflight` before opening the next batch. Any further action requires its own review. See the [worked repair](governance.md#repairing-a-successor-before-its-first-batch).

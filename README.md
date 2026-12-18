# CredReview v0.3.1

[![Zenodo DOI](https://zenodo.org/badge/github/1488484696.svg)](https://doi.org/10.5281/zenodo.25039897)

CredReview is an authenticated, self-hosted workbench for reviewing credit-ranking exceptions. Risk and audit teams can freeze a shortlist and its policy reference, collect independent votes, authorize or correct a recommendation, and export evidence for later replay. Researchers can run paired comparisons of fixed and evidence-updated panel weights. The workbench makes one priority allocation per batch and registers an approved recommendation in its own log.

## Changes in v0.3.1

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

**Try it.** Open the bilingual HTML file and choose Case B for the pre-registration path or Blockchain replay for a correction after registration. For a live objection, see the training exercise in the [manual](docs/user-manual.md). Administrators upgrading a database must create two independent supervisor accounts for this workflow. New demo databases include both.

## Changes in v0.2.3

- Repeating a payment submission returns its original receipt. Independent reports of the same finding appear as corroboration. A conflicting finding requires an explicit correction linked to the previous entry.
- The demo builder replays eight cases before replacing the page. The offline verifier checks the selected case, evidence, summary and checkpoint together.
- A declined closure request invalidates older handover forms. The next request must identify the latest decision and supply a new evidence reference.

## Controls introduced in v0.2.2

- A payment observation names the applicant and effective registration shown on the form. Stale submissions return HTTP 409 without writing a record. Refresh and verify the applicant before resubmitting.
- A second assessor can compare the original finding and the proposed replacement, including both evidence references, before explicitly choosing a disposition.
- When a proposer leaves, a replacement analyst can ask an independent auditor to close the pending proposal. Closing it retires its unused approval. A new proposal requires fresh review.
- Initial registrations, decision corrections and future policy changes all require an active approver at registration. The check does not revoke completed registrations.
- The experiment now exports four individual scoring statuses. Consumers should read `assessment_status` and `findings`. See the [experiment format](docs/experiment-3to1.md).

Back up old databases. Reload open browser tabs and update API clients before sharing the upgraded service. The [migration guide](docs/governance.md) covers new fields, accepted histories and limitations.

## Voting and review controls

Decision review and reviewer assessment are separated in either order. A decision correction must leave two active, independent assessors when any vote counts. New training databases include four auditors. For an existing database, an administrator can add eligible people in Account management. No new accounts are automatically added on upgrade.

The assessment form appears only for eligible ballots. Review signals use explicit support for a specific registration and topic. A correction needs a fresh registration reference. Retired policies point to the current successor.

See the [user manual](docs/user-manual.md), [governance controls](docs/governance.md) and [validation record](docs/TESTING-v0.3.1.md).

## Counting valid votes

Each assigned member must cast a ballot, recuse or have a recorded hard-limit rejection. Count the latest accepted vote once per member. One valid vote can recommend an applicant. With zero votes, send the eligible ranking for independent review. A tied top score requires an explicit selection or withholding. All registrations require independent authorisation. A rejected attempt carries zero votes. A reviewer can retry before sealing. The opening record stores the rule for replay.

## Correction after registration

Open `CredReview_Reviewer_Demo.html` and select **Blockchain replay**. An initially unverified contract becomes available after registration. The first decision stays visible as a different auditor checks the new facts, supervisors approve a general rule, a stale confirmation fails and a fresh confirmation authorises the correction. A separate review introduces a versioned clause for future cases. Only individual evidence assessments update reviewer weights.

- **Local workbench** runs without a chain. It records corrections, proposal withdrawals and rejections, optional evidence file hashes, and policy history.
- **Guarded workbench** uses `serve --gate gate.json` on a separate workspace. It checks two independent wallet addresses through a Solidity contract before registration. The host never receives wallet keys.
- **Local blockchain experiment** runs on a disposable Ganache node. Double-click `Run_Blockchain_Demo_Windows.cmd` or run the commands in [the EVM guide](docs/governance.md). Python and Node.js with npm are required for this experiment. The offline replay requires only a browser.

This research build has no new release DOI. The archive badge above refers to the published release history. The configuration cannot retrospectively add on-chain assurance to older records.

## Start

Python 3.11 or newer is required. From the unpacked project directory:

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install ".[test]"
credreview --db training.sqlite3 demo --seed
credreview --db training.sqlite3 serve
```

Open <http://127.0.0.1:8765>. The training accounts are `admin`, `analyst`, `reviewer1` through `reviewer5`, `audit1` through `audit4`, `oversight1` and `oversight2`. Their common training-only password is `CredReview-demo-2026`. Windows users can also launch `Start_Training_Windows.cmd`.

For an operational shadow workspace use a separate database and set your own password.

```bash
credreview --db pilot.sqlite3 init --admin admin
credreview --db pilot.sqlite3 serve
```

The administrator creates separate named accounts. Open a batch as an analyst, import `credreview/examples/applicants.csv` or an approved pseudonymous shortlist, and assign two or more reviewers. Reviewers sign in separately. The CLI is loopback-only. A controlled multi-user pilot can use a managed internal HTTPS reverse proxy, trusted host configuration and secure cookies as described in [the guide](docs/operations.md). Connect the approved record to the bank's system using its external register reference.

## Users and flow

| Role | Tasks |
| --- | --- |
| Administrator | Creates accounts, resets passwords, and manages account status |
| Supervisor | Reviews general clauses on the internal notice board and approves or rejects each draft independently |
| Analyst | Freezes the batch, seals the ballots, and registers the current independent decision |
| Reviewer | Selects an eligible candidate, provides exception evidence, revises a ballot, or recuses |
| Auditor | Upholds, corrects or withholds a recommendation, assesses a ballot, and exports evidence |

A reconsideration before registration invalidates the authorisation. A different auditor must issue the replacement. A formal integrity restriction and its later restoration each require a second auditor. Assessment and integrity history are separated by operational, public-historical or synthetic data class as well as decision domain. The final authorising auditor cannot assess the same case. A different assessor proposes revisions, and another eligible assessor confirms or dismisses them. Use three distinct auditor accounts to exercise the final authorisation and the full assessment revision path. CredReview records evidence references rather than storing application files. The operational data mode uses equal voting with a shadow adaptive tally. The simulation data modes can make the adaptive tally the provisional recommendation. In internal batches, a confirmed domain restriction prevents substantive participation and blocks registration of an affected allocation until the case is resolved.

## Verify and reproduce

Open the [standalone reviewer demo](CredReview_Reviewer_Demo.html) locally, or run `credreview experiment-3to1 --out three-to-one-output`. The [matched protocol](docs/experiment-3to1.md) compares hard-cap rejection, independent review of a supported exception, and follow-on assessment weights.

```bash
python -m unittest discover -s tests -v
credreview evaluate --out reproduction-output
credreview verify credreview-bundle.json --allow-prefix
credreview replay credreview-bundle.json TRAIN-001 --allow-prefix --out batch-replay.json
```

Authorised auditors can export a complete bundle, a minimal checkpoint, or a closed-case proof that discloses only the selected case and opaque chain headers. Complete-bundle replay recalculates opening weights and both tallies for newly opened cases. Closed-case proof verification checks an independently retained checkpoint when supplied. Without an external checkpoint, `verify`, `replay` and `verify-case` cannot rule out a truncated ledger and exit non-zero; pass `--allow-prefix` to explicitly accept an internally consistent result, or supply `--signed … --public …` (optionally pinned with `--pin`). Independent reviewers use `keygen`, `sign` (with `--prior …` when extending a witnessed chain) and `verify --signed … --public …` as explained in [evidence and checkpoints](docs/evidence.md). The optional EVM command verifies a checkpoint against a mined zero-value transaction submitted by an independent wallet. Publication needs separate authorisation and an operator-managed wallet.

- [English user manual](docs/user-manual.md)
- [Operations and endpoint guide](docs/operations.md)
- [Evidence and checkpoint guide](docs/evidence.md)
- [Research protocol](docs/research.md)
- [Bundled data provenance and licence](credreview/examples/DATA_LICENSE.md)
- [Reproduction outputs](reproduction/summary.json)

## Cite CredReview

For v0.3.1 cite the exact source revision you used. The earlier v0.1.1 archive covers the original experiments only. [CredReview v0.1.1 on Zenodo](https://doi.org/10.5281/zenodo.25039898)

The archive corresponds to the published GitHub tag. [`v.0.1.1` on GitHub](https://github.com/SHELLY000/CredReview/tree/v.0.1.1)

The repository badge follows the latest archived release. [Citation metadata](CITATION.cff)

## Upgrade an existing installation

Back up the workspace before upgrading. Do not open a database with an older client after recording new event types. For an existing manual installation, use a fresh virtual environment or reinstall that wheel with `python -m pip install --force-reinstall dist/credreview_workbench-0.3.1-py3-none-any.whl`.

When upgrading a database with active unclassified restrictions from 0.1.0, the relevant institutional domain pauses opening and registration. Assessments carrying a source label enter the weights of same-class batches; unlabelled 0.1.0 assessments do not feed new-batch weights (they remain auditable in the unfiltered ledger view). See [migration and Windows acceptance](docs/operations.md#migrate-an-existing-database).

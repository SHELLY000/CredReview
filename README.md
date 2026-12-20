# CredReview v0.3.13

**Version DOI (v0.3.13)** · https://doi.org/10.5281/zenodo.25442754

[![Zenodo DOI for the latest release](https://zenodo.org/badge/github/1488484696.svg)](https://doi.org/10.5281/zenodo.25039897)

CredReview is an authenticated, self-hosted workbench for reviewing credit-ranking exceptions. Risk and audit teams can freeze a shortlist and its policy reference, collect independent votes, authorize or correct a recommendation, and export evidence for later replay. Researchers can run paired comparisons of fixed and evidence-updated panel weights. The workbench makes one priority allocation per batch and registers an approved recommendation in its own log.

## Review a decision

Open `CredReview_Reviewer_Demo.html` locally. Select English or Chinese. Start with the same 3-to-1 voting intentions in Cases A to D. Compare eligibility, the registered applicant and each reviewer’s next weight. In Case B open **Rule review** and switch from domestic to foreign receipts.

## What changed in v0.3.13

CredReview v0.3.13 separates historical verification from the rules for new decisions. It retains the v0.3.12 reviewer assessment and voting model. See the [GitHub release notes](https://github.com/SHELLY000/CredReview/releases/tag/v0.3.13).

Protocol 11 compares the objects of evidence duties. A ban on verifying invoices can coexist with a duty to verify loans. A duty to verify those invoices still stops for clarification. Manual edits and restored text require a fresh preview. The workbench checks the current draft again on submission.

New rules use controlled English. Analysts can select the subject, scope, action and an optional CNY bound. The server records an English clause and its interpretation. A single procedural evidence duty remains subject to human judgement. The [English manual](docs/user-manual.md) describes the fields and the [API guide](docs/governance.md) gives a payload.

Use `credreview preflight FILE.json` on a full export before upgrading. Earlier records replay in their original form. Review `unresolved`, `revision_required`, `split_required` and `conflicts` together. Resolve flagged clauses by supervised replacement or retirement before opening a new batch in that scope. Republish old pending notices. Back up first.

## Voting and review controls

Decision review and reviewer assessment are separated in either order. A decision correction must leave two active, independent assessors when any vote counts. New training databases include four auditors. For an existing database, an administrator can add eligible people in Account management. No new accounts are automatically added on upgrade.

The assessment form appears only for eligible ballots. Review signals use explicit support for a specific registration and topic. A correction needs a fresh registration reference. Retired policies point to the current successor.

See the [user manual](docs/user-manual.md), [governance controls](docs/governance.md) and [validation record](docs/TESTING-v0.3.13.md).

## Counting valid votes

Each assigned member must cast a ballot, recuse or have a recorded hard-limit rejection. Count the latest accepted vote once per member. One valid vote can recommend an applicant. With zero votes, send the eligible ranking for independent review. A tied top score requires an explicit selection or withholding. All registrations require independent authorisation. A rejected attempt carries zero votes. A reviewer can retry before sealing. The opening record stores the rule for replay.

## Correction after registration

Open `CredReview_Reviewer_Demo.html` and select **Blockchain replay**. An initially unverified contract becomes available after registration. The first decision stays visible as a different auditor checks the new facts, supervisors approve a general rule, a stale confirmation fails and a fresh confirmation authorises the correction. A separate review introduces a versioned clause for future cases. Only individual evidence assessments update reviewer weights.

- **Local workbench** runs without a chain. It records corrections, proposal withdrawals and rejections, optional evidence file hashes, and policy history.
- **Guarded workbench** uses `serve --gate gate.json` on a separate workspace. It checks two independent wallet addresses through a Solidity contract before registration. The host never receives wallet keys.
- **Local blockchain experiment** runs on a disposable Ganache node. Double-click `Run_Blockchain_Demo_Windows.cmd` or run the commands in [the EVM guide](docs/governance.md). Python and Node.js with npm are required for this experiment. The offline replay requires only a browser.

The configuration cannot retrospectively add on-chain assurance to older records.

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

If you used this version, cite the archived software as follows.

> Zhou, L. (2026). CredReview (Version 0.3.13) [Computer software]. Zenodo. https://doi.org/10.5281/zenodo.25442754

- **Version DOI for v0.3.13** · https://doi.org/10.5281/zenodo.25442754
- **GitHub release, 20 December 2026** · https://github.com/SHELLY000/CredReview/releases/tag/v0.3.13
- **Concept DOI for all versions** · https://doi.org/10.5281/zenodo.25039897

The badge at the top follows the latest archived release. Use the version DOI above to identify the exact software used in your experiments. Machine-readable citation metadata is available in [CITATION.cff](CITATION.cff).

## Upgrade an existing installation

Back up the workspace before upgrading. Do not open a database with an older client after recording new event types. For an existing manual installation, use a fresh virtual environment or reinstall that wheel with `python -m pip install --force-reinstall dist/credreview_workbench-0.3.13-py3-none-any.whl`.

When upgrading a database with active unclassified restrictions from 0.1.0, the relevant institutional domain pauses opening and registration. Assessments carrying a source label enter the weights of same-class batches; unlabelled 0.1.0 assessments do not feed new-batch weights (they remain auditable in the unfiltered ledger view). See [migration and Windows acceptance](docs/operations.md#migrate-an-existing-database).

# CredReview v0.7.0

[![DOI for CredReview v0.7.0](https://zenodo.org/badge/DOI/10.5281/zenodo.25891669.svg)](https://doi.org/10.5281/zenodo.25891669)

**Released 2 January 2027** · [GitHub release](https://github.com/SHELLY000/CredReview/releases/tag/v0.7.0) · [Zenodo archive](https://zenodo.org/records/25891669)

[Approval experiment](docs/controls.md) · [Bilingual offline comparison](reproduction/controls/report.html) · [Release notes](docs/SoftwareX_Release_Notes.md) · [Citation](#cite-credreview)

CredReview is an authenticated, self-hosted workbench for reviewing credit-ranking exceptions. Risk and audit teams can freeze a shortlist and its policy reference, collect independent votes, authorize or correct a recommendation, and export evidence for later replay. Researchers can run paired comparisons of fixed and evidence-updated panel weights. The workbench makes one priority allocation per batch and registers an approved recommendation in its own log.

## New in v0.7.0

A corrected approval must receive a fresh review. In three-role mode the submitter proposes a digest, the reviewer attests to that revision and the supervisor confirms it. The auditor can compare the entire sequence of confirmations for a supplied case against contract events. This detects a missing intermediate approval even when the remaining receipts and the newest decision agree. Local operation and the earlier two-wallet gate remain available.

Open `reproduction/controls/report.html` locally to compare five verification settings on identical approval records. To reproduce the synthetic experiment, use a new virtual environment in the repository root with Python 3.11+ and Node.js 24:

```sh
python -m pip install dist/credreview_workbench-0.7.0-py3-none-any.whl
npm --prefix src/chain ci --omit=optional --ignore-scripts --no-audit --no-fund
node src/chain/controls.cjs --study --out control-output
python tests/check_controls.py control-output
```

The study uses throwaway keys on one host. The archived results cover synthetic approvals, not institutional custody or lending outcomes. The active EVM implementation is in `src/chain/`. The root `chain/` directory retains the earlier exercise.

## Review a decision

Open `CredReview_Reviewer_Demo.html` locally. Select English or Chinese. Start with the same 3-to-1 voting intentions in Cases A to D. Compare eligibility, the registered applicant and each reviewer’s next weight. In Case B open **Rule review** and switch from domestic to foreign receipts.

## What changed in v0.6.2

Protocol 14 checks for a second controlled action throughout the object phrase. For example, “File documents & immediately verify invoices.” and “File documents before you verify invoices.” require separate instructions. “File documents, invoices.” remains one instruction. A supervisor must still check the meaning of unfamiliar wording.

Back up the database and run `credreview preflight FULL_EXPORT.json` before opening a new batch. Historical records replay under their recorded protocols. If a rule requires a split, use a supervised replacement or retirement and obtain fresh approvals. See the [verification record](docs/TESTING-v0.6.2.md).

## Retained from v0.6.1

- Protocol 13 stops compound English evidence duties at preview and publication. One example is `File documents & verify invoices.` Split the actions and review each against the active rules. A list such as `File documents, invoices.` remains valid.
- New batches use UTC+08:00 for payment observation dates by default. Set `CREDREVIEW_OBSERVATION_ZONE=UTC` before opening a batch to keep UTC. The workbench displays the batch zone and last permitted date. Event timestamps stay in UTC.
- Back up existing databases and run `credreview preflight FULL_EXPORT.json`. Protocol 12 and older batches retain their UTC dates. Republish pending notices and obtain fresh approvals. Test an older synthetic ledger with `credreview preflight reproduction/protocol12/T04.json`.

## Added in v0.6.0

Open [the public-minutes audit](reproduction/minutes/minutes.html) in a browser. Inspect the four bodies, dissent, abstentions and matters that cannot be recounted. The comparison uses public records. It does not assess loan quality or infer individual reliability.

After installation, use a new directory. The first command uses bundled public facts. The second shows the two-file interface for your own coded records.

```bash
credreview audit-minutes --out audit-output
credreview audit-minutes --input src/credreview/examples --out audit-from-files
python scripts/probe_minutes.py --out probe-output
python tests/check_minutes.py audit-output probe-output
```

Use --compare to locate differences between two coded copies, including a changed vote that leaves the outcome intact. The CLI compares reported motion outcomes with a majority of recorded yes/no votes when numbers exist. It keeps an affirmative vote on a motion to deny separate from approval of financing. [Data contract and limitations](docs/minutes.md) · [Sources and coding](docs/public-records.md). No account, database, chain, browser extension or network request is required for this audit. Consent, quorum and disbursement cannot be inferred.

## Added in v0.5.0

- Replay a de-identified CSV with four fixed reviewer positions, separate feedback arrival times, optional labels and an independent choice. See the [field guide](docs/panel-replay.md) and [fictional example](src/credreview/examples/panel.csv).
- Open the [offline delay comparison](reproduction/delay/delay.html). It uses the same synthetic panels across six feedback lags and exposes the number of errors and deferrals.
- Independent checks now reconstruct every seed and strategy total, detect duplicate cases and compare nested summary fields. The release uses [src/credreview](src/credreview) and [LICENSE.txt](LICENSE.txt).

After installing the package as described below, start with fresh output directories.

```bash
credreview replay-panel src/credreview/examples/panel.csv --first-round 2 --out panel-output
credreview evaluate --out fresh
credreview delay-study --out lag-output
python tests/check_delay.py lag-output fresh
python scripts/render_delay.py lag-output
```

## Retained from v0.4.0

- Protocol 12 applies the same overlap test to structured and imperative filing and retention duties. Historical decisions keep their recorded rules. Try `credreview preflight reproduction/custody-v11.json` for a 46-event legacy example.
- The new [interactive tie study](reproduction/tie_study.html) runs offline in English and Chinese. It compares full history, three rolling windows, decay, random resolution and deferral on matched synthetic cases. Two disjoint seed sets are included. Open the downloaded HTML in your browser. Institutional recommendations remain equal-weighted.
- Decision export schema 2 separates available evidence, actual review and latent shared errors. See [research methods](docs/research.md) and the [replication plan](docs/replication.md).
- An optional [scikit-learn cross-check](scripts/compare_sklearn.py) tests tally agreement using exported ballots. The [verification guide](docs/TESTING-v0.6.2.md) lists commands, test coverage and platform limits.

New rules use controlled English. Analysts can select the subject, scope, action and an optional CNY bound. The server records an English clause and its interpretation. A single procedural evidence duty remains subject to human judgement. The [English manual](docs/user-manual.md) describes the fields and the [API guide](docs/governance.md) gives a payload.

Use `credreview preflight FILE.json` on a full export before upgrading. Earlier records replay in their original form. Review `unresolved`, `revision_required`, `split_required` and `conflicts` together. Resolve flagged clauses by supervised replacement or retirement before opening a new batch in that scope. Republish old pending notices. Back up first.

## Voting and review controls

Decision review and reviewer assessment are separated in either order. A decision correction must leave two active, independent assessors when any vote counts. New training databases include four auditors. For an existing database, an administrator can add eligible people in Account management. No new accounts are automatically added on upgrade.

The assessment form appears only for eligible ballots. Review signals use explicit support for a specific registration and topic. A correction needs a fresh registration reference. Retired policies point to the current successor.

See the [user manual](docs/user-manual.md), [governance controls](docs/governance.md) and [validation record](docs/TESTING-v0.6.2.md).

## Counting valid votes

Each assigned member must cast a ballot, recuse or have a recorded hard-limit rejection. Count the latest accepted vote once per member. One valid vote can recommend an applicant. With zero votes, send the eligible ranking for independent review. A tied top score requires an explicit selection or withholding. All registrations require independent authorisation. A rejected attempt carries zero votes. A reviewer can retry before sealing. The opening record stores the rule for replay.

## Correction after registration

Open `CredReview_Reviewer_Demo.html` and select **Blockchain replay**. An initially unverified contract becomes available after registration. The first decision stays visible as a different auditor checks the new facts, supervisors approve a general rule, a stale confirmation fails and a fresh confirmation authorises the correction. A separate review introduces a versioned clause for future cases. Only individual evidence assessments update reviewer weights.

- **Local workbench** runs without a chain. It records corrections, proposal withdrawals and rejections, optional evidence file hashes, and policy history.
- **Guarded workbench** uses `serve --gate gate.json` on a separate workspace. It checks two independent wallet addresses through a Solidity contract before registration. The host never receives wallet keys.
- **Local blockchain experiment** runs on a disposable Ganache node. Double-click `Run_Blockchain_Demo_Windows.cmd` or run the [three-role experiment](docs/controls.md). Python and Node.js with npm are required for this experiment. The offline replay requires only a browser.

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

The administrator creates separate named accounts. Open a batch as an analyst, import `src/credreview/examples/applicants.csv` or an approved pseudonymous shortlist, and assign two or more reviewers. Reviewers sign in separately. The CLI is loopback-only. A controlled multi-user pilot can use a managed internal HTTPS reverse proxy, trusted host configuration and secure cookies as described in [the guide](docs/operations.md). Connect the approved record to the bank's system using its external register reference.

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
- [Bundled data provenance and licence](src/credreview/examples/DATA_LICENSE.md)
- [Reproduction outputs](reproduction/summary.json)

## Cite CredReview

If you used **CredReview v0.7.0**, please cite the archived version.

> Zhou, L. (2027). *CredReview* (Version 0.7.0) [Computer software]. Zenodo. https://doi.org/10.5281/zenodo.25891669

- [Source code for v0.7.0](https://github.com/SHELLY000/CredReview/tree/v0.7.0) · [Release commit `4cad372`](https://github.com/SHELLY000/CredReview/commit/4cad372565f95aefbd0dd5cb8b10d72e4a21ca76)
- [Machine-readable citation](CITATION.cff)
- [All versions on Zenodo](https://doi.org/10.5281/zenodo.25039897)

For work based on the earlier **v0.6.2** release, use its own [archived version](https://doi.org/10.5281/zenodo.25677489).

## Upgrade an existing installation

Back up the workspace before upgrading. Extract the release into a clean directory. An older top-level `credreview/` directory can take precedence over the installed package. Do not open a database with an older client after recording new event types. For an existing manual installation, use a fresh virtual environment or reinstall that wheel with `python -m pip install --force-reinstall dist/credreview_workbench-0.7.0-py3-none-any.whl`.

When upgrading a database with active unclassified restrictions from 0.1.0, the relevant institutional domain pauses opening and registration. Assessments carrying a source label enter the weights of same-class batches; unlabelled 0.1.0 assessments do not feed new-batch weights (they remain auditable in the unfiltered ledger view). See [migration and Windows acceptance](docs/operations.md#migrate-an-existing-database).

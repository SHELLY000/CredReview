# CredReview v0.1.1

[![Zenodo DOI](https://zenodo.org/badge/github/1488484696.svg)](https://doi.org/10.5281/zenodo.25039897)

CredReview is an authenticated, self-hosted workbench for reviewing credit-ranking exceptions. Risk and audit teams can freeze a shortlist and its policy reference, collect independent votes, authorize or correct a recommendation, and export evidence for later replay. Researchers can run paired comparisons of fixed and evidence-updated panel weights. The workbench makes one priority allocation per batch and registers an approved recommendation in its own log.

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

Open <http://127.0.0.1:8765>. The training accounts are `admin`, `analyst`, `reviewer1` through `reviewer5`, `audit1`, `audit2` and `audit3`. Their common training-only password is `CredReview-demo-2026`. Windows users can also launch `Start_Training_Windows.cmd`.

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

CredReview v0.1.1 is an MIT-licensed release for research and controlled internal shadow use. Use the version DOI to cite the archived software and reproduce results from this release. [CredReview v0.1.1 on Zenodo](https://doi.org/10.5281/zenodo.25039898)

The archive corresponds to the published GitHub tag. [`v.0.1.1` on GitHub](https://github.com/SHELLY000/CredReview/tree/v.0.1.1)

The repository badge follows the latest archived release. [Citation metadata](CITATION.cff)

## Upgrade an existing installation

Use the wheel supplied with the public release when upgrading from an earlier development build that used the same version number. For an existing manual installation, use a fresh virtual environment or reinstall that wheel with `python -m pip install --force-reinstall dist/credreview_workbench-0.1.1-py3-none-any.whl`.

When upgrading a database with active unclassified restrictions from 0.1.0, the relevant institutional domain pauses opening and registration. Assessments carrying a source label enter the weights of same-class batches; unlabelled 0.1.0 assessments do not feed new-batch weights (they remain auditable in the unfiltered ledger view). See [migration and Windows acceptance](docs/operations.md#migrate-an-existing-database).

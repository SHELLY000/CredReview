# Historical SoftwareX release notes

These notes pertain to earlier work. See [v0.3.1 governance](governance.md) and [local validation](TESTING-v0.3.1.md) for the current build.

The manuscript follows the March 2026 V6 Original Software Publication Word template. Its title, abstract, one code metadata table and five main sections are populated. The software includes MIT licensing, an English README, a Chinese quick start, the package definition, a dependency snapshot, test commands and supporting data. Figures and acceptance outputs are included in the release.

The release is a private delivery of the versioned materials. The public GitHub repository (`https://github.com/SHELLY000/CredReview`) and the corresponding author (Li Zhou, ORCID 0000-0002-4024-2552, 20200122@wbu.edu.cn) are recorded in `CITATION.cff`. During submission preparation, supply an immutable release link (a Zenodo DOI is still to be minted) and a dedicated support email, and confirm contributor details, funding and competing interests. The manuscript records no claimed adoption by a bank and does not report a field estimate of anti-corruption impact.

A prospective evaluation could add a documented bank shadow run under its existing sign-off process. The synthetic evaluation deliberately retains adverse and inconclusive cases alongside positive results. Treat the research parameters as versioned inputs.

## Audit response in the earlier v0.1.1 development build

- S01 scopes assessed history and formal restrictions by source, domain and decision-maker, and preserves legacy records for replay.
- S02 recalculates opening weights from events strictly before opening and checks both ballot tallies.
- S03 separates final authorisation from assessment and requires independent disposition of disputed revisions.
- S04 exports closed cases while other votes remain open, with an independently witnessed prefix and opaque headers.
- S05 uses a bundled wheel on Windows. The launcher still needs acceptance on a clean Windows machine. Chromium, SQLite, packaging, CLI, and local Ganache were run in the Linux environment for this release.
- M01 adds paired transitions, explicit unresolved and missed cases, and metric ranges by seed.
- M02 adds imperfect independent review without using field outcomes as assumed ground truth.

The release retains case-level evidence in the full ledger. It does not publish source or paper outside the private delivery. The GitHub repository (`https://github.com/SHELLY000/CredReview`) and author/corresponding-author details (Li Zhou, ORCID 0000-0002-4024-2552, 20200122@wbu.edu.cn) are written in `CITATION.cff`. A permanent version URL (Zenodo DOI), support email, competing interest and funding declarations still require author confirmation.


## v0.1.2 response to the second-version inspection

- Active legacy restrictions with no data class pause institutional opening and registration until they are explicitly classified and confirmed or formally restored.
- Two auditors record migration classifications against the original restriction record. Classified institutional restrictions continue to block the affected reviewer.
- The training workspace includes three auditor accounts. The browser test checks dismissal and confirmation of assessment revisions.
- Windows CI is configured to exercise the packaged launcher and same browser workflow, with a backup and restore check. This release has Linux execution evidence.
- The manuscript distinguishes test-key verification in the historical replay from independently held evidence in a prospective pilot.

## Research remediation after the credibility review (same release train, code 0.1.2)

Only additive changes; `core.py` and the product logic are untouched, and every previously published scenario number is preserved field by field (`reproduction/_backup_pre_noise/` holds the pre-change artifacts).

- TRS-001 removes the circular committee-evaluation signal in the simulator: findings can now be confused symmetrically (`supported` ↔ `material_error`) with probability p on an independent stream (base 55100 + seed). Scenarios `noisy_eval_p10` and `noisy_eval_p20` exercise p = 0.10/0.20.
- TRS-002 adds `independent_review_error`, where the 15% review error is drawn per arm from substreams of 97100 + seed instead of a shared common-mode flip, so the paired contrast can actually separate the two reviewed arms (M02 could not).
- TRS-003 adds a seeded `random_tie` control arm (tie-break stream base 65100 + seed) and the derived metrics `right_resolved` (decided-only accuracy) and `resolved_rate`, with a three-way equal/adaptive/random_tie comparison in `summary.json`. Results are reported as they stand: adaptive leads on `right`, equal leads on `right_resolved`, and the previously implied robustness to review error is not supported under non-common-mode errors.
- TRS-008 publishes the full seed map, code version and a generation timestamp in `summary.json`; `tests/compare_summary.py` skips the volatile fields (`environment`, `generated_at`).
- The documentation now states the structural property that weights confined to (3/4, 5/4) let the weighted tally only break ties on the three- and four-member panels used here (with the precise five-member bound spelled out), and replaces the "later version" placeholders with the completed scenarios and their actual results.

# CredReview v0.3.13

## Changes since v0.3.12

- Recorded protocol 10 events replay using a frozen reader. Protocol 11 checks active rules before opening a new batch. Old approvals cannot stand in for fresh approval of a revised notice.
- A direct evidence instruction now distinguishes known objects and disjoint scopes. Ambiguous overlap still stops publication. A supervisor cannot waive a contradiction through an approval.
- Generated, restored and manually edited clauses use the latest preview. Delayed responses cannot replace a more recent edit.
- Both CI baselines were regenerated for this build. The older summary files remain in `reproduction/history-v0.3.9/`. The Windows smoke script now creates both training cases with `demo --seed`.
- The updated manuscript and the bilingual demonstration use the same objection and registration events. The ranking, audit separation and weighting formula are unchanged.

## Decision review

Analysts can generate a controlled English rule from a subject, scope, action and optional CNY comparison. The service records the English text and the fields used for review. It checks overlapping scopes and opposite instructions at publication and batch opening. A compatible rule still needs review by two supervisors. Replacing or retiring an existing rule requires a separate policy revision.

## Demonstration and research

Case B adds nine scope and action combinations. English and Chinese labels display the same underlying rule and decision. The English manuscript, manual and formal tests document the supported inputs. Tests exercise 26 publication proposals, 625 amount pairs and separate reviewer-weight scenarios. The implementation retains the original assessment formula. The manual explains why a first minor error can increase weight.

## Compatibility

Use a full export and run `credreview preflight FILE.json`. Unsupported active rules require supervised replacement or retirement. Outstanding older notices must be published and approved again. Historical imports retain their original text. A changed approval cannot be reused for registration.

## Release status

Local validation is documented in TESTING-v0.3.13.md. This candidate has no release-specific DOI. The archival reference for v0.1.1 applies only to that earlier version. The new paper and software should be archived together after the final checks.

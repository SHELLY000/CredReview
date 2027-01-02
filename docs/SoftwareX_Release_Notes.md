# CredReview v0.7.0

- Added a Solidity gate with distinct submitter, reviewer and supervisor addresses. Each new proposal resets review and confirmation. Both earlier gate mode and local operation remain available.
- Added a read-only check for missing confirmations in supplied cases. Use `credreview verify-gate ... --reconcile` with a trusted RPC serving historical state and logs.
- Added matched SQLite, signed-log and local Ganache experiments, a bilingual offline report, an independent receipt checker and a dedicated CI job. See [instructions and scope](controls.md).
- Preserved protocol 14, the weight formula and the reference panels. The upgrade does not add assurances to an old workspace. Start a new workspace for a new gate.

Install the wheel with `python -m pip install dist/credreview_workbench-0.7.0-py3-none-any.whl`.

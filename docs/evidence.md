# Evidence, witness and EVM receipts

CredReview produces a versioned JSON evidence export. Each event includes the deployment ID, sequence, UTC time, authenticated actor, event payload, random nonce and previous digest. Python's documented canonicalization is used within this release: UTF-8 JSON, sorted keys, no insignificant whitespace, non-ASCII retained, no non-finite numbers. The original event format used a digest over the entire record. Version-2 events commit to the body separately and then hash an envelope that contains sequence, deployment, predecessor, a scoped tag and the body commitment. The scoped tag is derived from the case token and event sequence. An unrelated record can disclose the envelope without disclosing its body, actor, event type, date, batch identifier or token. The envelope still exposes sequence numbers and the deployment identifier. A cryptographic digest detects differences from a trusted reference. Event integrity, source correctness and correctness of the business judgement are distinct.

## Witness outside the application host

Download a full bundle as an auditor and move it through the institution's authorised channel to an independent verifier. On that verifier's machine:

```bash
credreview verify credreview-bundle.json --allow-prefix
credreview keygen witness-private.pem witness-public.pem
credreview sign credreview-bundle.json witness-private.pem signed-checkpoint.json [--prior earlier-signed-checkpoint.json]
credreview verify credreview-bundle.json --signed signed-checkpoint.json --public witness-public.pem
credreview replay credreview-bundle.json TRAIN-001 --signed signed-checkpoint.json --public witness-public.pem --out batch-replay.json
```

Retain the private key separately. The simple PEM is unencrypted and is intended for a secure independent workstation. Deliver the public key identity and signed checkpoint through a trusted channel. `sign --prior earlier-signed-checkpoint.json` signs an extended chain: it verifies the new bundle against the earlier signed checkpoint first, then signs the new head. `verify` prints the witness public key's SPKI SHA-256 fingerprint; compare it with the key custodian over a separate, out-of-band channel (telephone, signed memo, internal directory) before trusting the key, and pass `--pin <fingerprint>` so verification fails immediately if a substituted key is presented. Without an external checkpoint the result is only internally consistent: `verify`, `replay` and `verify-case` then exit non-zero unless `--allow-prefix` explicitly accepts a prefix-only result, so a truncated ledger is never mistaken for the current head. Results produced without an external witness are labelled `internal_chain_only` in their output. For a later checkpoint, verify the new bundle against the earlier signed checkpoint (`sign --prior` performs that check), then sign the extended chain. The standalone unsigned `--checkpoint` reference is useful only if it comes via a trusted channel. Verification checks consistency of the signed prefix then walks the remainder. Align the latest signed period with audit needs. The tail after the latest external checkpoint depends on the host.

## Verify an individual closed case during ongoing voting

The auditor downloads the target case from its page and obtains a checkpoint through the auditor custody channel. A custodian can sign a separately obtained checkpoint using `witness-head`; this attests to the retained head. Full-data `sign` additionally verifies the entire available ledger before signing.

```bash
credreview witness-head credreview-checkpoint.json witness-private.pem signed-checkpoint.json
credreview verify-case credreview-case-LIVE-TEST-2.json --signed signed-checkpoint.json --public witness-public.pem
credreview replay credreview-bundle.json LIVE-TEST-2 --signed signed-checkpoint.json --public witness-public.pem
```

Use a checkpoint from the same deployment at or after the case's last disclosed event. When only an older prefix is witnessed, the result reports the exact covered sequence and whether every disclosed event is covered. An unsigned checkpoint should only be used if obtained independently over a trusted channel. The packet's own head only supports self-consistency. A scoped packet cannot independently recompute opening weights because other cases' grades remain hidden. Use full-bundle replay for this purpose. The legacy prefix is represented by its tip commitment when verifying a newly opened case in an upgraded database. A case opened under 0.1.0 requires the full export instead. Specify a witness within the disclosed version-2 path for scoped verification.

## EVM registration gate

The v0.3.13 [two-party gate](governance.md) checks contract state before voting and registration in a separately configured workspace. Its archived evidence can be checked with `verify-gate` against an RPC retaining historical state. Regular bundle verification validates the recorded links only. The earlier checkpoint transaction procedure below remains available separately.

## Optional EVM witness

`credreview anchor-digest signed-checkpoint.json witness-public.pem` prints a domain-separated 32-byte digest suitable as the transaction's calldata. An organisation can submit a zero-value transaction to its own chosen wallet address using that wallet's trusted signing interface and the printed calldata. The sender and recipient must both be that same previously trusted external signer; never package keys or send case files. Whether a network is independent depends on its custody and consensus arrangements. The app exports the digest and the CLI verifies a mined receipt. The operator authorises and pays any network fee separately.

```bash
credreview verify-evm signed-checkpoint.json witness-public.pem TRANSACTION_HASH \
  --rpc HTTPS_RPC_URL --chain EXPECTED_CHAIN_ID --sender TRUSTED_ADDRESS --confirmations 12
```

The verifier checks the expected chain, transaction and receipt identities, trusted sender, zero value, matching calldata, successful status, canonical block membership and minimum depth. Verification depends on the configured RPC's view. Compare receipts with an independently trusted source when needed. The release tests these checks against deterministic responses and a transaction mined on a disposable local Ganache 7.9.2 chain. The local receipt demonstrates interface and digest behaviour. The chain is a development fixture. Attach an independently hosted network receipt to a future pilot if one is authorised.

Optional reproduction from the source checkout: install Ganache 7.9.2 separately, then run `PYTHONPATH=. python tests/check_local_evm.py /path/to/ganache --out reproduction-output/evm_local.json` after creating the output directory.

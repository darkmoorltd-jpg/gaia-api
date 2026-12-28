# UAIA Gate 3.5.8 — Four-Layer Release Manifest

## Contract

The release manifest keeps four identities separate:

1. **Model** — accepted only when the existing model provenance verifier confirms a server-local artifact byte digest and configuration version.
2. **Knowledge** — SHA-256 of the exact active knowledge snapshot bytes supplied by the inference runtime.
3. **Inference** — SHA-256 of canonical JSON for the effective runtime configuration supplied by the inference runtime.
4. **Evidence** — SHA-256 of the actual evidence bytes supplied by a trusted server-side caller. An evidence UUID or storage path is not a content digest.

The composite `pipeline_release_fingerprint` is emitted only when every component is verified. It is explicitly labeled `four-layer-pipeline-release-v1` and must never be presented as a model-weight fingerprint.

## Critical integration boundary

This gate adds a deterministic manifest builder and tests. It does **not** claim the current CropID/WeedID inference handlers already provide all four exact runtime inputs. In particular, the active L4 knowledge loader and evidence-byte retrieval path must be wired to pass the exact bytes used by inference before a production manifest can become verified. Missing inputs produce a partial manifest and no composite fingerprint.

The existing signed inference receipt binds the complete canonical result payload. Once the manifest is attached to that result before receipt issuance, the receipt's result digest cryptographically binds the manifest too. The trusted ingestion path must preserve that manifest without accepting client-created verification flags.

## Acceptance

- Deterministic canonical hashing.
- Model layer delegates to the existing byte-verifying model provenance contract.
- Knowledge, effective configuration and evidence are hashed from bytes/objects passed by runtime, not asserted digests.
- Any missing layer withholds the composite fingerprint.
- Changing any verified layer changes the pipeline fingerprint.
- Unit tests cover verified, partial, tampered-input-by-change, and unverifiable-model cases.

## Not yet production accepted

No claim is made that exact L4 runtime snapshot bytes or server-side evidence bytes are currently wired into all specialist handlers. Therefore this commit establishes the contract, not end-to-end production attestation. Authenticated E2E and runtime integration remain required.

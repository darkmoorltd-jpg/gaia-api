# UAIA Gate 3.5.10 — Full Four-Layer Runtime Binding

## Scope

Gate 3.5.10 binds four independent identities into CropID and WeedID inference results before the Ed25519 receipt is issued:

1. **Model identity** — verified model artifact bytes and the model's configuration version. A provider/model label or environment digest alone is not sufficient.
2. **Knowledge identity** — the exact per-inference knowledge snapshot bytes supplied to the specialist reasoning or mapping path.
3. **Inference identity** — a canonical SHA-256 over effective provider/model settings, runtime thresholds, preprocessing/transport settings, and relevant prompt/configuration context.
4. **Evidence identity** — SHA-256 over the actual uploaded image bytes held by the API, not an evidence ID, path, filename, or client-provided digest.

The four component records are composed into a deterministic `pipeline_release_fingerprint` only when every component is verified. This composite identifies a pipeline execution release, not model weights.

## CropID binding

The `/identify-crop` route now creates a manifest for every response branch:

- The API fetches the owner-scoped private evidence object from the ledger, then requires byte-for-byte equality with the inference upload before analysis. The evidence digest is calculated from those bound bytes.
- Knowledge digest uses the exact canonical serialized resolver/fallback trace collected from `gaia_resolve_taxon` and `kb_crops`.
- Inference configuration records the PlantNet model identifier, endpoint, organ selection, candidate limit, top-ranked-only crop mapping policy and 0.65 auto-mapping threshold, plus original-byte image transport.
- Model identity uses the existing artifact-byte verification. Hosted PlantNet weights remain unverifiable unless the provider supplies an immutable artifact attestation or the exact artifact bytes are available to the API.

## WeedID binding

The `/weed/diagnose` route binds:

- The API fetches the owner-scoped private evidence object and requires byte-for-byte equality with the inference upload before analysis. The evidence digest is calculated from those bound bytes.
- Exact bounded UTF-8 RAG prompt context sent to reasoning, not an unbounded database result or repository manifest.
- PlantNet candidate configuration and DeepSeek model, temperature, output limit, JSON response mode, plus SHA-256 digests of the exact system and fully rendered user prompt strings passed to the reasoning call.
- Composite model provenance for the PlantNet + DeepSeek pipeline.

The knowledge component is marked unverifiable when the RAG retrieval failed. A successful empty RAG result is still hashable, but it does not imply that the knowledge base is complete or scientifically correct.

## Signed receipt and trusted ingestion

The complete manifest is added to the specialist response before receipt issuance. The Ed25519 receipt therefore binds the manifest as part of the canonical inference result. Trusted ingestion:

- Requires the manifest specialist ID to match the signed receipt specialist.
- Validates the exact four-component set and allowed component states.
- Recomputes the composite fingerprint from canonical manifest bytes.
- Recomputes the model fingerprint from provider, model ID, artifact digest and config version when the model layer is marked verified.
- Downgrades missing, malformed or inconsistent manifests to an explicitly unverifiable record.
- Persists the accepted manifest under `gaia_specialist_observations.provider_metadata.release_manifest`.

No database schema change is required because the existing trusted ingestion RPC persists provider metadata.

## Interpretation and limitations

- `verified` on a component means the specified bytes/configuration were captured and hashed according to the route's contract. It does not establish scientific correctness.
- A `partial` manifest is expected while hosted provider model weights lack immutable artifact-byte attestation.
- Do not use a partial pipeline manifest as a strict longitudinal model-version key.
- The composite pipeline fingerprint is distinct from the model-weight fingerprint and the API build SHA.
- CropID and WeedID are covered. Other specialist domains are not implicitly covered by this gate.
- The current receipt remains short-lived. This gate does not implement key IDs, overlapping public-key rotation, or an authenticated end-to-end mobile-device acceptance test.

## Validation

Unit coverage verifies deterministic manifests, component changes, missing layers, empty-but-successful knowledge snapshots, composite digest tampering, model identity requirements, and trusted-ingestion persistence/downgrade behavior.

## Evidence-to-ledger binding

For case-bound CropID and WeedID requests, the API no longer treats a matching evidence UUID as sufficient. It resolves the evidence row by evidence ID, case ID and authenticated owner, requires the private `gaia-field-evidence` bucket, downloads the server-side object with the service role, and compares the exact stored bytes with the inference upload. A mismatch or missing private object fails closed with HTTP 409; no receipt is issued. This prevents an inference over an arbitrary upload from being attributed to a different field-evidence record.

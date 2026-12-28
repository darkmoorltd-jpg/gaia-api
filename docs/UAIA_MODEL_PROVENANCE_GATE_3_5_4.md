# UAIA Gate 3.5.4 — Immutable Model Provenance and Cross-Version Integrity

**Status:** API provenance contract, mobile persistence, database constraints and strict trend gating implemented on `main`. Production model artifact digests are not configured or independently verified; current specialist inferences therefore remain `unverifiable` and are excluded from strict longitudinal trends.

## Why this gate exists

The previous gate grouped observations by strings such as `identify-crop-api`, `weed-diagnose-api`, `L4+L5·maize` and `soil_11class`. These are route aliases or model labels, not immutable model builds. A silent provider weight/configuration change could have been mixed into one longitudinal trend.

## Provenance contract

Inference endpoints now return `model_provenance`:

- `schema_version`
- `status`: `verified` or `unverifiable`
- `provider` and `model_id`
- `api_build_sha`: Render's documented `RENDER_GIT_COMMIT` when available (application revision only)
- `artifact_sha256`: operator-supplied 64-character SHA-256 for an immutable model/release manifest
- `config_version`: explicit inference configuration version
- `fingerprint`: `sha256:<digest>`, generated as SHA-256 over the UTF-8 canonical line sequence: provider, model ID, artifact digest and config version, separated by LF characters
- `fingerprint_algorithm`
- `limitations`

A fingerprint is emitted only when the API hashes a server-local artifact file, confirms that its bytes match the declared SHA-256, and has a non-empty configuration version. A digest supplied only as an environment variable is an operator assertion, not verification. The API build SHA is never substituted for a model artifact digest.

## Endpoints covered

- `POST /identify-crop`: PlantNet botanical model identity.
- `POST /weed/diagnose`: composite WeedID pipeline identity.
- `POST /diagnose`: GAIA L4/L5 composite identity used by PestID and SoilID adapters.

Crop identification success, medium, low and no-result outcomes now carry the same provenance envelope. The WeedID and general diagnosis responses also include it.

## Configuration

The API recognizes the following operator-managed pairs:

- `GAIA_MODEL_ARTIFACT_SHA256_PLANTNET` + `GAIA_MODEL_ARTIFACT_PATH_PLANTNET` + `GAIA_MODEL_CONFIG_VERSION_PLANTNET`
- `GAIA_MODEL_ARTIFACT_SHA256_GAIA_COMPOSITE` + `GAIA_MODEL_ARTIFACT_PATH_GAIA_COMPOSITE` + `GAIA_MODEL_CONFIG_VERSION_GAIA_COMPOSITE`
- `GAIA_MODEL_ARTIFACT_SHA256_WEED_COMPOSITE` + `GAIA_MODEL_ARTIFACT_PATH_WEED_COMPOSITE` + `GAIA_MODEL_CONFIG_VERSION_WEED_COMPOSITE`

Do not populate artifact digests with invented values, endpoint aliases, provider model names, API commit SHAs, or hashes of arbitrary source files. The corresponding PATH variable must point to the exact server-local artifact bytes used by inference; the API hashes that file at inference time and compares it with the declared digest. If the provider hosts weights remotely and does not expose verifiable bytes or immutable attestation, do not configure a local path or claim verified model weights. A release-manifest fingerprint is a separate pipeline identity and must not be mislabeled as a model-weight digest.

## Mobile and database behavior

- Mobile adapters parse and validate the provenance envelope.
- `specialist_version` now stores only a verified `sha256:<64 hex>` fingerprint; unverified provider output is stored as NULL.
- `model_provenance` JSONB stores the structured envelope with each immutable observation.
- Database checks require a matching fingerprint, artifact digest, provider, model ID and config version for verified rows. A pgcrypto digest constraint independently recomputes the fingerprint from the canonical fields. Unverifiable rows must have a NULL `specialist_version`.
- Existing legacy rows retain `model_provenance = {}` and their old aliases for audit/history; they are not admitted to strict trends.
- Append-only observation semantics continue to prevent later provenance edits.
- The database write-guard now permits only CropID/crop and WeedID/weed observation pairs. PestID and SoilID cannot be persisted from the field-video workflow until dedicated verified endpoints are available.

## Cross-version comparison

Gate 3.5.3 comparison logic now requires all of:
- `specialist_version` matches `^sha256:[0-9a-f]{64}$`
- `model_provenance.status = verified`
- `model_provenance.fingerprint = specialist_version`

Legacy aliases, absent provenance, unverifiable model builds and mismatched fingerprints are excluded and counted as missing model provenance. Cross-version results are never silently merged.

## Critical trust boundary still outstanding

This gate establishes deterministic fingerprints and database consistency checks; it does **not yet provide cryptographic server attestation of the provenance envelope**. The observation insert still originates from the mobile client under the existing owner-scoped RLS policy. A modified client could fabricate a syntactically valid provenance object and fingerprint. The database checks shape and internal consistency, not that the API actually issued it.

Before treating model provenance as tamper-proof or using it for regulatory/scientific audit, add a server-mediated inference receipt and ingestion path: the API must sign a short-lived receipt, the ingestion service must verify it, and only that trusted service should be allowed to write verified provenance. Direct client inserts must not be able to claim `status=verified`. This is a required follow-on acceptance gate, not a cosmetic enhancement.

## Validation

- API unit tests cover missing/malformed digest abstention, deterministic fingerprint generation, model ID separation and Render build SHA reporting.
- Mobile longitudinal tests cover fingerprint-only grouping, separation of different fingerprints, and rejection of legacy/unverifiable aliases.
- Database migration applied to the live Supabase project and constraints inspected.
- CI and production inference validation must still be checked after deployment.
- No model artifact digest has been supplied; therefore no real production observation should currently qualify for strict same-build trend comparison.

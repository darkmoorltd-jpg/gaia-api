# UAIA Gate 3.5.11 — Fail-Closed Evidence and Receipt Acceptance

## Objective

Close the remaining case-bound inference bypasses discovered during Gate 3.5.10 production review. A case-bound CropID or WeedID inference must use the exact private evidence object owned by the authenticated user and must produce a trusted signed receipt. A partial binding must never silently degrade to an ordinary unbound inference.

## Controls implemented

### 1. Case/evidence pair is mandatory

CropID and WeedID now reject requests that supply only `case_id` or only `evidence_id`. Both identifiers must be supplied together. Requests without either identifier remain ordinary unbound scans and do not issue a UAIA field-evidence receipt.

### 2. Private object path is owner/case/evidence-bound

The API resolves the evidence ledger row using all three identifiers:

- evidence ID
- field case ID
- authenticated owner user ID

It then requires the private `gaia-field-evidence` bucket and checks that the object path follows the mobile uploader's exact layout:

`{user_id}/{case_id}/{evidence_id}.{jpg|png|webp}`

An object path that does not match those identifiers is rejected before download or inference.

### 3. Actual object bytes and ledger digest

The API downloads the private object server-side and requires byte-for-byte equality with the uploaded inference image. If the ledger row contains `sha256_hex`, the API independently computes SHA-256 over the downloaded bytes and verifies that recorded digest too. A missing, malformed or inconsistent recorded digest is rejected.

The API's release manifest hashes the server-verified evidence bytes. The mobile-provided digest is not treated as proof.

### 4. Receipt signing is fail-closed

For case-bound requests, a missing or invalid signing configuration no longer returns a successful inference with an `inference_receipt_status=unavailable` marker. CropID and WeedID return HTTP 503 instead. No case-bound inference is represented as accepted without its signed receipt.

### 5. CropID evidence bytes corrected

All CropID response branches, including no-candidate and lower-confidence branches, now pass the same server-bound evidence bytes into the release manifest. The no-plant branch can no longer hash the original request bytes while bypassing the verified evidence reference.

## Tests

The UAIA workflow now covers:

- exact owner-scoped private object match
- upload/object byte mismatch rejection
- owner mismatch rejection
- owner/case/evidence path mismatch rejection
- ledger SHA-256 mismatch rejection
- partial case/evidence pair rejection
- deterministic four-layer manifest and trusted ingestion validation

## Acceptance boundary

This gate is code- and CI-validated. It does not replace a real authenticated mobile-to-API-to-Supabase end-to-end test. No production farmer token or private key is used in CI. A successful authenticated device test remains a separate acceptance requirement.

The controls apply to CropID and WeedID only. They do not imply that other GAIA specialists are already integrated with the UAIA evidence ledger.

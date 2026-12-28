# UAIA Gate 3.5.5 — Signed Inference Receipts and Trusted Ingestion

CropID and WeedID now return short-lived Ed25519 receipts binding authenticated Supabase subject, field case, evidence UUID, specialist ID, issue/expiry times, unique receipt ID and SHA-256 of canonical inference response JSON.

The trusted `POST /uaia/observations/ingest` endpoint verifies the Supabase JWT, Ed25519 signature, expiry, caller binding and exact response digest. It independently checks that the case is active and owned by the caller and that the evidence row belongs to that case. It derives domain, specialist, predictions, status and provenance from the signed response and writes using the Supabase service role. A service-role-only receipt ledger rejects replay. A database trigger blocks authenticated clients from asserting verified provenance directly.

## Required Render secret
Set `GAIA_UAIA_RECEIPT_PRIVATE_KEY` to an Ed25519 private key in PEM or URL-safe base64 of exactly 32 raw bytes. Keep it server-side. Never put it in Git or Expo config. Existing SUPABASE_SERVICE_KEY and JWT verification configuration are also required.

## Limits / acceptance still outstanding
No production signing key is generated or configured by this code change. API deployment and secret provisioning are required. A receipt proves the API issued this response; it does not prove that a hosted third-party model's claimed artifact digest is genuine. Receipt consumption and observation insertion execute in one SECURITY INVOKER database RPC transaction; duplicate receipt IDs fail atomically and a failed observation write rolls back receipt consumption. Full Render, authenticated app, replay and cross-user tests remain outstanding.

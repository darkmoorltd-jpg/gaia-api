# BioID Phase 3H — Encrypted Temporal Observation Ledger

## Scope
The ordered live-frame endpoint now stores server-derived temporal signals only as AES-256-GCM ciphertext in `bioid_private.live_frame_receipts`. Raw image bytes remain in-memory only and are discarded after processing. The database never receives plaintext yaw or blink values.

## Required backend secret
Set `BIOID_OBSERVATION_ENCRYPTION_KEY` on the API service to a URL-safe base64 encoding of exactly 32 random bytes. Generate a key in a trusted secret manager or with:

```bash
python -c "import secrets,base64; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
```

Store it only in Render's secret environment. Do not commit it, place it in a mobile app, or send it in chat. Losing the key makes existing observations undecryptable. Rotating it requires a versioned keyring and migration strategy; do not rotate ad hoc.

## Stored fields
- Existing sequence number, frame digest and database receipt timestamp.
- AES-GCM ciphertext containing yaw radians, eye-blink blendshape score, face count and pinned model ID.
- Model ID column for provenance.

AES-GCM uses a fresh 96-bit nonce per observation and fixed versioned associated data. The encryption key is backend-only. The endpoint fails closed when the key is missing or invalid.

## What this does not establish
This ledger is not PAD, camera attestation, replay-proof capture, verified challenge completion, face matching or identity verification. MediaPipe-derived yaw/blink thresholds and axis conventions still require labelled device and demographic validation. The current work does not decrypt observations, aggregate a challenge, or mark a session completed. The legacy batch `/capture` route remains separate and does not use this encrypted temporal ledger.

## Retention
Rows are session-scoped and cascade with session deletion, but a scheduled purge for expired/abandoned sessions is not yet installed. Do not enable production biometric enrollment until a tested TTL purge and deletion workflow are active. The response's retention marker is a policy requirement, not proof a purge job exists.

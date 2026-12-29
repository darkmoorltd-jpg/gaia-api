# UAIA Gate 3.5.12 — Ed25519 Key Rotation and KID Verification

## Objective

Add an explicit key identifier to new signed inference receipts and allow a bounded, operator-controlled verifier key ring so the signing key can rotate without invalidating still-live receipts signed by the previous key.

## Receipt format

The existing compact two-part format remains unchanged: base64url(canonical JSON claims) + "." + base64url(Ed25519 signature over the encoded claims body).

New receipts use schema version 2 and include a signed `kid` claim. The key ID is part of the signed canonical claims; changing it invalidates the signature. Receipt lifetime remains at most 300 seconds, with the existing 30-second future-issued clock-skew allowance.

Version 1 receipts (the pre-Gate-3.5.12 format) have no key ID. They can be verified using `GAIA_UAIA_RECEIPT_LEGACY_PUBLIC_KEY`. If that variable is absent, verification falls back to the currently configured active private key's public half, preserving same-key deployments. After changing the active private key, configure the previous public key explicitly if outstanding v1 receipts must remain valid. Do not retain the legacy key indefinitely.

## Environment configuration

Existing:
- `GAIA_UAIA_RECEIPT_PRIVATE_KEY`: active Ed25519 private key (raw 32-byte base64url or PEM). Keep this secret in Render; never put it in Git, mobile code, logs, or support tickets.

New:
- `GAIA_UAIA_RECEIPT_ACTIVE_KID`: active key identifier. Defaults to `legacy-v1` for a no-disruption first rollout. Use a unique immutable value per key, such as a date/version label.
- `GAIA_UAIA_RECEIPT_PUBLIC_KEYS_JSON`: JSON object mapping accepted KIDs to Ed25519 public keys, each encoded as raw 32-byte base64url or PEM. Public keys only. The active private key's derived public key is added automatically under the active KID. If the ring already contains that KID, the configured public key must match the active private key.
- `GAIA_UAIA_RECEIPT_LEGACY_PUBLIC_KEY`: optional public key used only for v1 receipts without KID.

The public-key ring must be valid JSON, a non-empty object when supplied, and contain valid Ed25519 public keys. Unknown KIDs and mismatched signatures are rejected. The API does not silently accept an unknown key or fall back to another KID.

## Planned rotation procedure

1. Generate a new Ed25519 key pair in the approved secret-management environment. Never transmit the private key through chat or commit it.
2. Export only the new public key in raw 32-byte base64url or PEM form.
3. Before switching signers, deploy verifier configuration containing the previous key's public key and the new key's public key. Keep the current active private key and KID unchanged for this preparation step.
4. Confirm the deployed API reports a valid keyring and the expected verifier key count. Health output exposes only safe metadata: active KID, key count and readiness; it never returns key material.
5. Update the active private key and active KID to the new pair. Keep the previous public key in the verifier ring for at least the maximum receipt TTL (300 seconds), clock-skew allowance (30 seconds), and deployment propagation/restart margin. Use a longer operational overlap if instances may be delayed or traffic can reach old deployments.
6. Verify new receipts carry the new KID and old receipts verify during overlap. Then remove the previous public key after the overlap has elapsed and all old signer instances have been drained.
7. For compromise, remove the compromised public key immediately. This intentionally revokes all receipts signed by it, including unexpired receipts.

Do not rotate by replacing only the private key while omitting the previous public key from the ring: that causes outstanding v2 receipts to fail verification. Do not reuse a KID for different key material.

## Backward compatibility and limitations

- The new verifier accepts v2 receipts only when their KID exists in the configured ring.
- V1 receipts have no KID and therefore use only the explicit legacy public key or the active key's public half. A key rotation must configure the legacy public key during the remaining v1 receipt lifetime if those receipts are to survive.
- The legacy key must be removed after the short receipt validity window; no indefinite v1 fallback is intended.
- The health readiness object reports configuration validity, active KID and verifier-key count, not cryptographic proof of a production rotation or live receipt acceptance.
- No production key is included in CI. Tests use ephemeral Ed25519 keys.
- This gate does not establish Render deployment, authenticated mobile-to-API end-to-end acceptance, Supabase ingestion acceptance, or a completed production key rotation. Those remain separate checks.

## Test coverage

The receipt unit tests cover:
- v2 issuance with a signed KID;
- successful verification with the active key;
- old-key verification during a two-key overlap;
- new-key issuance during overlap;
- unknown KID rejection;
- wrong key material under a known KID;
- malformed keyring and active-KID conflict rejection;
- v1 legacy verification with explicit legacy public key;
- v1 rejection after rotation when the legacy key is not configured;
- result tampering, signature tampering, wrong user and expiry;
- safe readiness metadata without private-key disclosure.

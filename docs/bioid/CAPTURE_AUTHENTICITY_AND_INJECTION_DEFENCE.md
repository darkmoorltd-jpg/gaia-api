# BioID Phase 3L — Capture Authenticity and Injection Defence

Status: Server-side contracts and continuity checks implemented. Platform attestation providers are NOT configured; trusted capture is NOT verified.

## Threat model
Treat these as distinct:
1. Presentation attacks in front of a physical camera (print, screen, mask): PAD.
2. Digital injection (virtual camera, modified app, prerecorded frame upload): platform integrity and capture-pipeline controls.
3. Network replay/reordering: nonce/session binding, ordered sequence, expiry and duplicate detection.
4. A genuine but compromised device: attestation risk verdicts and policy, not a guarantee of benign behavior.

## Implemented
- `app/services/bioid_capture_integrity.py` defines a strict server-side attestation claim contract.
- Attestation decisions bind provider, app identity, platform, authenticated user, session, server challenge nonce and freshness.
- Client-provided booleans and unverified JSON are never accepted as proof.
- Frame receipt continuity checks enforce contiguous sequence numbers, unique SHA-256 digests, timezone-aware server timestamps, bounded gaps and bounded duration.
- Continuity is deliberately labelled `continuity_checked_not_attested`; it never sets trusted_capture=true.

## Not implemented / disabled
- Android Google Play Integrity token decoding and verdict validation.
- Apple App Attest key registration, assertion signature validation and counter tracking.
- Hardware-backed key binding or device attestation.
- Trusted camera capture or protection from rooted/jailbroken devices, virtual cameras, modified clients or OS-level injection.
- Any claim that a submitted frame originated from a physical camera.

The provider verifier currently raises `AttestationUnavailable`. Do not replace it with decoding a client JWT or trusting a client boolean.

## Provider implementation gates
### Android
Server must validate the Play Integrity token through Google's supported server-side flow, verify package name, certificate digest, request hash bound to the BioID nonce/session, timestamp freshness, app/device integrity verdicts and replay semantics. Store only the minimum required verdict metadata. Do not accept a token merely because it decodes.

### iOS
Register and validate App Attest keys server-side; verify attestation object and assertions, app identity, challenge binding, authenticator data and monotonic counter. Handle key rotation, reinstall and unsupported devices explicitly. A DeviceCheck bit alone is not equivalent to App Attest.

Both platforms need a documented policy for unsupported devices and a non-biometric alternative. Provider verification should run server-side with secrets held only in backend secret storage.

## Security semantics
- `attestation_verified` means the provider cryptographically verified the platform assertion and all expected bindings matched. It is not a guarantee that camera frames are genuine.
- `continuity_checked_not_attested` means only that server receipt order/timing/digests passed.
- Neither result means PAD passed, a live person was present, or the user is the document holder.
- Keep `liveness_verified=false` and `identity_verified=false` until independent PAD, temporal and face-match gates are complete.

## Required next tests
- Provider conformance vectors and invalid signature tests.
- Nonce, user, session, package/bundle and timestamp substitution tests.
- Replay of a valid provider token/assertion and counter rollback.
- Rooted/jailbroken, emulator, virtual camera and modified-client threat testing.
- Low-cost Android device matrix and iOS supported-version matrix.
- Independent security review and rollback control.

# BioID Phase 3M — Android Play Integrity Server Verification

Status: Backend verifier and session-binding database path implemented. It is not operational until Google Cloud credentials, Play Console linkage, package identity and production signing-certificate digest are configured and the Android client requests Standard Integrity tokens.

## Flow
1. Authenticated client creates a BioID liveness session.
2. Client calls the Android attestation challenge endpoint with the session nonce.
3. Backend validates owner, nonce hash, issued status and expiry against the private database.
4. Backend returns a stable Base64URL SHA-256 requestHash bound to user ID, session ID and nonce hash.
5. Android app prepares a StandardIntegrityTokenProvider and requests a token using exactly that requestHash.
6. Client submits the opaque token to the backend.
7. Backend exchanges a service-account JWT for a Google OAuth access token, calls Google's decodeIntegrityToken endpoint, and validates the decrypted payload.
8. Backend checks package name, request hash, timestamp freshness, PLAY_RECOGNIZED, signing-certificate allowlist, MEETS_DEVICE_INTEGRITY, LICENSED verdict (configurable but strict by default), and rejects static testing verdicts.
9. Backend stores only token digest and minimal verdict metadata. The opaque token is never stored.
10. Database enforces one successful Android attestation per BioID session and unique token digest.

## Required Render environment
- `BIOID_GOOGLE_SERVICE_ACCOUNT_JSON`: service account JSON for a Google Cloud project linked to the app, with only the required Play Integrity API permission.
- `BIOID_ANDROID_PACKAGE_NAME`: exact Play-distributed Android package.
- `BIOID_ANDROID_CERT_SHA256`: comma-separated Base64URL SHA-256 signing certificate digests from the Play app signing configuration.
- `BIOID_ANDROID_REQUIRE_LICENSED=true`: strict licensing policy.

Keep service-account credentials server-side. Never put them in Expo public config, source code, app bundle, or chat. Configure API access and Play Console linkage in Google Cloud/Play Console before testing.

## Important semantics
A successful result means Google verified the app/device integrity signals and the backend matched this session's requestHash. It does not prove that camera frames came from a physical camera, defeat a compromised OS, prove PAD, or establish the user's civil identity. It must not set `liveness_verified` or `identity_verified`.

## Current limitations
- No React Native Android Standard Integrity client integration in this API repository.
- No live Google credential/token exchange has been performed.
- No Render secret configuration has been performed.
- App package/certificate allowlist are intentionally environment-configured; do not assume the remembered Expo package ID is the final Play signing identity.
- Unsupported Android devices must receive an alternative verification path, not automatic rejection from GAIA services.

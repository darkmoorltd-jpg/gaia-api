# BioID Phase 3E — Ordered live-frame intake

## Delivered
- New authenticated route: `POST /bioid/liveness-sessions/{session_id}/frames`.
- Requires the signed-in user's Supabase JWT, session nonce, and next sequential frame number (0–59).
- Accepts one bounded JPEG/PNG/WEBP frame per request; validates basic image quality and exactly one detected face.
- Computes a SHA-256 digest in memory and sends only the digest and metadata to a restricted Supabase RPC.
- The database serializes concurrent submissions by locking the user's liveness session, requires the next contiguous sequence number, rejects duplicate frame digests, and records the server receipt timestamp.
- Raw image bytes are not written to Supabase or disk and the upload is closed in a `finally` block.
- The route response explicitly keeps PAD, temporal challenge, liveness and identity verification false.

## Security boundary — do not overstate
This is an ordered frame-receipt ledger, not trusted camera attestation. A malicious client can still submit a prerecorded sequence one frame at a time. Server receipt timestamps establish when the API received each request, not when a camera captured the image. The endpoint does not infer landmarks, prove motion, detect screen replay, stop virtual-camera injection, or perform PAD.

The earlier multi-frame batch route remains available for compatibility; clients should use the ordered route for future stream integration, but neither route may mark a session as live.

## API contract
- Header: `Authorization: Bearer <Supabase access token>`
- Header: `X-BioID-Nonce: <session nonce>`
- Multipart fields: `sequence_no` (integer, starts at 0), `frame` (one image)
- Maximum frame count: 60 per session; session expiry remains authoritative.
- Expected sequence must be contiguous. Retries of an already accepted frame are rejected; the client must not silently skip sequence numbers.

## Next gates
1. Integrate a mobile capture loop that submits frames in order and handles network retry without changing sequence numbers.
2. Enforce minimum/maximum inter-frame intervals using server receipt times, with careful tolerance for mobile network jitter.
3. Integrate a pinned server-side landmark model and derive observations only from server-processed frames.
4. Add separately evaluated PAD and media-injection controls.
5. Only then connect the temporal evaluator to the session state machine.

No liveness or identity verification is activated by this phase.

# BioID Phase 3J — Server-Side Temporal Challenge Completion

## API
`POST /bioid/liveness-sessions/{session_id}/complete`

Requires the authenticated Supabase user and the session nonce in `X-BioID-Nonce`. The server retrieves only that user's active session observations through a service-role-only RPC.

## Evaluation
- Reads observations in server-assigned sequence order.
- Decrypts AES-256-GCM ciphertext using the backend-only observation key.
- Uses database receipt timestamps, not client-provided timestamps.
- Requires the pinned MediaPipe model identifier and matching provenance inside the encrypted payload.
- Rejects sequence gaps, invalid payloads, face counts other than one, malformed ciphertext, and unsupported model identifiers.
- Runs the temporal evaluator against the challenge sequence originally issued by the server.

## Atomic finalization
The finalization RPC locks the session row, checks ownership and nonce hash, rejects expired or non-issued sessions, verifies the observation-set digest has not changed since retrieval, and verifies a passing action list exactly equals the issued challenge sequence. It then marks the session completed or failed and deletes all associated frame receipts and encrypted observations in the same database transaction.

If a frame arrives between retrieval and finalization, the observation-set digest changes and finalization fails closed. The session can be retried while still valid; expiry cleanup remains the fallback.

## Exact meaning of a pass
A pass means only that the server-derived MediaPipe landmark signals matched the challenge sequence under preliminary engineering thresholds. It does not establish:
- presentation-attack resistance (PAD),
- that the frames came directly from a physical camera,
- resistance to virtual-camera or injected-stream attacks,
- face-to-document matching,
- uniqueness or legal identity.

The response therefore keeps `liveness_verified`, `pad_evaluation_completed`, and `identity_verified` false.

## Known calibration limitation
MediaPipe facial transformation matrix yaw sign/axis conventions and eye-blink blendshape thresholds have not been validated against labelled capture data across devices, lighting conditions, age groups, skin tones, eyewear, or accessibility needs. This feature is an engineering prototype and must not be used as a sole access, benefit, or identity decision.

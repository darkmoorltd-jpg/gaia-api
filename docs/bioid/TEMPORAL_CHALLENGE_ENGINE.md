# BioID Phase 3D — Temporal challenge engine boundary

## What was added
- `app/services/bioid_temporal.py` evaluates ordered, server-produced face-landmark observations against an issued challenge sequence.
- It requires one face, valid model signal ranges, strictly increasing timestamps, bounded frame gaps and session duration, and two consecutive observations for each requested action.
- `tests/test_bioid_temporal.py` covers positive ordered signals and fail-closed cases.
- The capture endpoint now closes every uploaded frame in a `finally` block, including when validation fails partway through a batch.

## Critical integration boundary
This evaluator is a deterministic rules layer, not a landmark model. It does not decode video, infer yaw/blink values, detect presentation attacks, authenticate a camera stream, or recognize a person. It must only receive observations generated server-side by a pinned and evaluated landmark pipeline. Never accept yaw, blink scores, timestamps, or verified-action flags from the mobile client as trusted evidence.

The current `POST /bioid/liveness-sessions/{session_id}/capture` endpoint still accepts discrete still images uploaded together. That input does not establish continuous capture timing and is not connected to this evaluator. Therefore the endpoint must continue returning:
- `pad_evaluation_completed: false`
- `challenge_actions_verified: false`
- `liveness_verified: false`
- `identity_verified: false`

## Candidate landmark runtime
MediaPipe Face Landmarker is a candidate landmark extractor because its official documentation describes 478 3D facial landmarks, 52 blendshape coefficients, and video/live-stream modes. Those outputs can support pose/blink signal extraction, but they do not constitute PAD or prove liveness. Before integration, pin the package version, model artifact SHA-256, model card and license; benchmark Nigerian device, lighting, skin-tone and accessibility conditions; and evaluate temporal spoof and injection threats separately.

## Required next engineering gates
1. Add a short-lived video or trusted live-frame transport. Client timestamps are untrusted; bind every frame to a server-issued session nonce and enforce capture continuity.
2. Run landmark inference server-side or use a separately attested trusted capture design. Reject client-supplied model scores.
3. Derive neutral pose, yaw and blink signals from model outputs with calibrated thresholds and uncertainty handling.
4. Add a separately evaluated PAD model and media-injection/replay controls. Temporal action matching alone is not PAD.
5. Only after all checks pass, atomically transition the session to completed and emit a narrowly scoped verification result. Otherwise remain pending, fail, or require human review.

## References
- Google AI Edge Face Landmarker documentation: https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker
- ISO/IEC 30107-3:2023 PAD testing and reporting: https://www.iso.org/standard/79520.html

No liveness or identity verification is activated by this phase.

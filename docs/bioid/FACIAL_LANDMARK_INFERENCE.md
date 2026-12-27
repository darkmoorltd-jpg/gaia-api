# BioID Phase 3F — Server-side facial landmark inference

## Runtime and model pins
- Python package: `mediapipe==0.10.35` (MediaPipe Tasks Python API).
- Model: MediaPipe Face Landmarker float16, version 1.
- Model SHA-256: `64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff`.
- Model is fetched from Google's versioned MediaPipe model bucket during Docker build and checksum-verified before the image can build.
- Model asset path: `/opt/darkmoorai/models/face_landmarker.task`.

## Implemented
- `app/services/bioid_landmarks.py` initializes one process-local FaceLandmarker detector.
- Every ordered-frame request runs server-side landmark inference after basic image validation and before the database receipt RPC.
- The adapter requires exactly one face, a facial transformation matrix and both eye-blink blendshape values.
- It derives a head-pose yaw estimate and mean eye-blink score from model outputs.
- The route discards these per-frame signals immediately. It returns only that landmark extraction ran; it does not expose scores to the client or persist them.
- Missing model, checksum mismatch, initialization failure or inference failure fail closed.

## Boundaries
Landmarks and blendshapes are geometry/expression estimates, not biometric identity templates. They do not establish that a person is physically present. A prerecorded sequence, manipulated frames or virtual-camera injection can still produce plausible outputs. This phase is not PAD, camera attestation, temporal challenge verification, face matching, or identity verification.

The existing temporal evaluator is not connected to this endpoint. Its thresholds and blink logic remain uncalibrated. No liveness flag may be changed to true.

## Deployment gates
1. Confirm Render Docker build succeeds with the pinned wheel and model artifact.
2. Run a controlled real-image smoke test across device cameras, lighting, skin tones, glasses and head poses.
3. Measure failure-to-acquire, false rejection, latency and resource use.
4. Validate transformation-matrix axis/sign conventions against labelled pose data before calibrating challenge thresholds.
5. Implement short-lived, server-owned temporal aggregation and independently evaluated PAD before any liveness state transition.

## Licensing and provenance
The model bundle's upstream model cards state Apache 2.0. Preserve required notices and review the complete model bundle licensing before redistribution. The Python package's PyPI metadata identifies Apache 2.0, but the published wheel currently has no PyPI provenance attestation. Pinning a version and model checksum reduces drift; it does not constitute a software supply-chain audit.

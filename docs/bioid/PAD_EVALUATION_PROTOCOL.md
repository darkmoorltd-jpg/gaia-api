# DarkmoorAI BioID — PAD Evaluation and Release Gate

Status: Engineering specification; not a certification or claim of production liveness verification.
Owner: DarkmoorAI BioID
Applies to: presentation-attack detection (PAD) before any liveness or identity decision is enabled.

## 1. Non-negotiable decision semantics

The current BioID capture gate detects a face and checks basic image quality. It is not PAD.
A liveness challenge session only issues randomized instructions and records session metadata. It does not prove that a live person performed them.

Until every release gate in this document passes:
- `liveness_verified` MUST remain false.
- `identity_verified` MUST remain false.
- No caller may convert a client-supplied action label, timestamp, confidence score, or video into a successful verification.
- Uncertain, unsupported, malformed, or unavailable PAD results MUST fail closed to `review_required` or `verification_unavailable`, never pass.

PAD is not face recognition. PAD does not establish that the person is the document holder. Face-to-document matching is a separate later subsystem.

## 2. Threat model

The evaluation must separately test:
1. Printed photo attacks, including glossy/matte paper and cut-out photographs.
2. Display replay attacks: phones, tablets, and monitors; varied brightness, refresh rates, and viewing angles.
3. Recorded video replay, including clips that contain the requested blink/head movement.
4. Presentation artifacts such as warped photos, paper masks, partial masks, and 3D masks where dataset/licensing permits.
5. Camera and sensor variation, low-cost Android front cameras, compression, low light, glare, motion blur, and network-induced frame loss.
6. Digital injection threats: virtual cameras, modified clients, prerecorded frame uploads, and manipulated streams. These are not fully solved by a conventional image-based PAD classifier and require a separately assessed trusted-capture/attestation design.

Do not claim protection against deepfakes, camera injection, or 3D masks unless those exact attack classes have been tested.

## 3. Candidate model policy

CASO-PAD is a candidate for controlled evaluation, not an approved production dependency. Its 2026 paper reports strong results on named benchmarks, but benchmark performance is not a guarantee for Nigerian devices, field lighting, or unseen attack instruments. It is a single-frame RGB PAD model; it cannot by itself validate temporal challenge completion.

MiniFASNet is not approved as a production gate. A public independent evaluation reports severe attack-acceptance weaknesses on CelebA-Spoof. Do not rely on model popularity, stars, or a vendor's headline accuracy.

Before importing any model:
- Verify the exact repository, paper, checkpoint provenance, model architecture, license, redistribution rights, and preprocessing.
- Pin an immutable source commit and checkpoint SHA-256.
- Review dependency and model supply-chain risks.
- Run inference in a resource-limited worker; do not load untrusted model files dynamically.
- Record model ID, version, threshold, preprocessing version, and evaluation report for every decision.

## 4. Required datasets and split discipline

Use legally accessible, documented datasets with subject-disjoint train/development/test splits. Candidate benchmark families include OULU-NPU, Replay-Attack, CASIA-FASD, MSU-MFSD, CelebA-Spoof, SiW-M, and PADISI-Face, subject to their respective terms and modality suitability.

Minimum evaluation design:
- Intra-dataset protocols using the dataset's official split.
- Cross-dataset evaluation: train on one source domain and test on unseen datasets without retuning the test threshold.
- Leave-one-device/camera-out testing where metadata permits.
- Attack-instrument holdout: test on printers/displays not present in training.
- A locally collected Nigerian pilot set with explicit informed consent, subject-disjoint splits, low-cost Android models, varied skin tones and age groups, and documented lighting/capture conditions. Do not scrape faces or repurpose farmer enrollment images as training data.

Never mix frames from the same person or video across train and test. Report dataset limitations and licensing.

## 5. Mandatory metrics

Report at minimum:
- APCER per presentation-attack instrument species, plus the worst-case APCER.
- BPCER for bona fide users.
- ACER, with its calculation and operating threshold stated.
- ROC/DET curves and confidence intervals.
- Results by device, lighting, demographic subgroup where lawfully and ethically collected, and attack class.
- Failure-to-acquire and failure-to-process rates.
- End-to-end latency, memory, CPU/GPU use, and battery/network cost on representative Android devices.

Do not report accuracy alone. Do not choose the threshold on the final test set. Define the maximum tolerable APCER/BPCER and confidence-bound criteria before evaluation with security and legal owners; do not invent a universal threshold.

## 6. Temporal challenge protocol requirements

A future capture-completion endpoint must:
- Bind every capture to an authenticated user, one unexpired session, one server-generated nonce, and one challenge sequence.
- Enforce strict sequence ordering and a short server-side expiry.
- Reject duplicate frames, malformed media, excessive duration/size/frame count, and unsupported codecs.
- Use server-observed receipt times; client timestamps are advisory only.
- Never accept client assertions such as `blink_detected=true` or `head_turn_passed=true` as evidence.
- Run PAD on multiple sampled frames and temporal consistency checks in a trusted server-side pipeline.
- Detect obvious replay/duplicate content and record only minimal derived metadata.
- Enforce attempt limits atomically in the database and rate-limit session issuance and submissions.
- Keep raw frames/video ephemeral; do not persist them by default. Any exception requires an approved retention purpose, explicit notice, access controls, encryption, and deletion policy.
- Return `pending`, `review_required`, or `failed` until the server-side PAD and challenge verifier both complete.

A nonce prevents simple reuse of an old server session only when it is cryptographically bound to the capture pipeline. A nonce displayed to a camera can itself be recorded; it is not a substitute for PAD or trusted capture.

## 7. Release gates

A PAD release is blocked unless all are true:
- [ ] Model, weights, license, provenance, and hashes reviewed.
- [ ] Reproducible training/evaluation scripts and immutable dataset split manifests exist.
- [ ] Cross-dataset and unseen-device results reported.
- [ ] APCER/BPCER/ACER and confidence intervals meet pre-registered criteria.
- [ ] Nigerian low-cost-device pilot completed with documented subgroup analysis and human review.
- [ ] Replay, print, screen, mask, and digital injection limitations explicitly documented.
- [ ] API rate limits, atomic attempt accounting, audit events, monitoring, and incident response implemented.
- [ ] Consent notice, DPIA, retention/deletion process, alternative verification path, and legal review completed.
- [ ] Independent security review completed.
- [ ] Rollback switch exists and defaults to verification disabled.

## 8. Standards and references

- ISO/IEC 30107-3:2023 — Information technology — Biometric presentation attack detection — Part 3: Testing and reporting.
- OULU-NPU database and official protocols: https://sites.google.com/site/oulunpudatabase/welcome
- CASO-PAD paper and implementation: https://www.nature.com/articles/s41598-026-67944-6 and https://github.com/Shujaat123/CASO-PAD
- Foundation Models for Face PAD benchmark: https://paper.pages.idiap.ch/foundationpad/
- MiniFASNet independent evaluation (use as a cautionary evaluation, not as a production recommendation): https://github.com/doranteseduardo/MiniFASNet

## 9. Current implementation truth

As of this specification:
- Face presence and image-quality checks exist.
- Liveness session issuance, owner-scoped status retrieval, and cancellation exist.
- No temporal video/frame completion endpoint exists.
- No PAD model is integrated.
- No face recognition or face-to-document matching exists.
- No encrypted biometric template enrollment exists.
- No production liveness or identity verification is available.

This section must be updated only when code, tests, deployment, and independent evidence support the change.

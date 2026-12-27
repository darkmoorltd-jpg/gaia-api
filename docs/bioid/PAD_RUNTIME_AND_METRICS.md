# BioID Phase 3K — PAD Runtime Contract and Evaluation Harness

Status: Implemented engineering scaffolding. No production PAD model is installed or approved.

## Runtime contract
`app/services/bioid_pad.py` defines a typed PAD inference result, provenance validation, an allowlist-gated decision function, and an intentionally disabled production entry point.

The decision vocabulary is deliberately narrow:
- `attack_detected`
- `bona_fide_candidate`
- `verification_unavailable`

A bona-fide candidate is not a verified person, not liveness proof, not camera authenticity, and not identity verification. Unapproved model IDs are never accepted. The production entry point raises `PadUnavailable` until a model is approved and actually integrated.

## Metrics
The evaluation harness calculates:
- APCER: attack presentations incorrectly accepted as bona fide / all attack presentations.
- BPCER: bona-fide presentations incorrectly rejected as attacks / all bona-fide presentations.
- ACER: (APCER + BPCER) / 2.

The threshold must be pre-registered on a development set and frozen before final held-out testing. The helper does not itself create valid datasets, subject-disjoint splits, confidence intervals, or certify a model.

## Model admission gate
A candidate cannot be allowlisted merely because a paper reports good benchmark scores. Before model integration, the review must record:
- immutable repository commit and checkpoint SHA-256;
- model architecture, preprocessing and runtime versions;
- license, model card, training data and redistribution rights;
- subject-disjoint official splits and dataset terms;
- cross-dataset and leave-one-device-out results;
- APCER/BPCER/ACER with confidence intervals and per-attack reporting;
- performance on Nigerian low-cost Android devices and field lighting;
- resource limits, latency, failure-to-acquire and failure-to-process;
- independent security review and rollback plan.

## Threat separation
Single-frame PAD does not prove a live camera source. Video replay can contain a valid head turn and blink. Virtual-camera or modified-client injection is a separate threat and needs platform/device attestation and server-side capture binding; a client-provided camera flag is not evidence.

## Current API truth
No PAD inference is wired into the live BioID frame endpoint. No liveness or identity status may be enabled by this scaffolding. Existing API responses must continue to report PAD, liveness and identity verification as false.

# MZ-12.1 — Organ-Aware Capture and Provisional Diagnostic Workflow

Date: 2026-12-31  
Status: Implemented in source; deployment and mobile build verification pending.

## Delivered

### Organ-specific capture vocabulary
The mobile app now exposes explicit views for:
- Ear: husk intact, husk opened, kernel close-up, ear base, ear tip.
- Tassel: full tassel and abnormality close-up.
- Leaf: upper surface, underside, whole-plant context.
- Stalk: external lower stalk and longitudinal split.
- Root: crown and washed root system.

Each view includes capture instructions. Changing the selected view clears the prior image so an image cannot silently retain the wrong view tag.

### View-aware quality gate
The mobile quality-check request now includes `view_tag`. The API selects per-view minimum short-edge resolution and sharpness requirements, and returns the selected organ, requirements, metrics, issues, and limitations. The /diagnose endpoint independently re-runs this gate before scan-credit deduction; client-side checks are not trusted.

The quality gate measures image properties only. It does not use computer vision to verify that the selected organ is actually in frame. Current numeric thresholds are engineering heuristics and must be calibrated against a representative, expert-labelled field image set before production release.

### Provisional differential presentation
The existing L4 candidate pack continues to reserve coverage for crop-specific disease cards plus universal nutrient-deficiency and abiotic-stress cards. The mobile provisional result now renders candidate supporting and contradicting traits where present, evidence status, quarantine state, laboratory confirmation instructions, and source references when the legacy card actually contains them.

The interface explicitly reports when a legacy card has no source-level citation. It does not fabricate source links or promote unreviewed records.

### Follow-up capture
The API now returns recommended follow-up views based on the submitted organ. The mobile screen can move directly into the next recommended capture. The UI explicitly tells the farmer that these follow-up images are not yet jointly interpreted by the API.

## Safety invariants

- The L4 diagnostic release gate remains closed by default.
- No provisional candidate is labelled as a confirmed diagnosis.
- L4 retrieval scores are not diagnostic probabilities.
- No MZ-11.2 draft claim packets were imported into the database.
- No expert-reviewed or validated evidence state was created.
- No Supabase or production knowledge-base writes were performed.
- Laboratory confirmation remains necessary where the candidate record requires it or visual evidence cannot discriminate the causal agent/toxin.

## Known gaps — not complete MZ-12

1. **True multi-image case ingestion is not implemented yet.** The current API still receives and evaluates one image per /diagnose request. The mobile flow supports selecting/capturing the next requested view, but it does not yet submit a synchronized image bundle or perform cross-view reasoning.
2. **Organ detection is not implemented.** View tags are user-selected metadata, not verified visual detections.
3. **Source traceability is conditional.** The UI can show source references carried by a card, but the legacy production cards have incomplete provenance. Draft claim-packet sources remain outside the operational database pending independent review and secure governance workflow.
4. **L5 disease/nutrient/abiotic joint reasoning remains blocked by the evidence release gate.** The L4 candidate pack surfaces all three categories provisionally; it does not authorize a definitive differential.
5. **Image-quality thresholds are not empirically calibrated.** Benchmark against real device images across lighting, crop stages, organs, camera quality and field conditions.
6. **End-to-end device/API verification is pending.** GitHub Actions and Render deployment checks must complete; a physical-device test matrix is still required.

## Required next increments

- MZ-12.2: case-bound multi-image upload, immutable evidence IDs, per-image view metadata, and server-side cross-view aggregation.
- MZ-12.3: evidence extraction with explicit support/contradiction mapping to claim IDs and source registry entries.
- MZ-12.4: calibrated quality model and organ/view verification, with abstention and retake thresholds measured on a held-out dataset.
- MZ-12.5: disease vs nutrient vs abiotic differential evaluation using expert-labelled cases and per-class metrics.
- MZ-12.6: mobile-to-API integration tests, offline retry, duplicate prevention, image provenance, and release-gate regression tests.
- Definitive diagnosis remains disabled until independent scientific review, benchmark approval, and production release authorization are complete.

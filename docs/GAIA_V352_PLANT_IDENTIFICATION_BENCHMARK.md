# GAIA V3.5.2 — Plant Identification Benchmarking

## Objective
Measure the plant-identification stage against independent, reviewed reference labels. This milestone evaluates recorded Pl@ntNet-style ranked taxon outputs. It does not download or self-host models and does not treat DeepSeek Vision descriptions as taxonomy ground truth.

## Scope
- Plant/species identification.
- Crop identification.
- Potential weed species identification, with explicit field/crop context.
- Ranked candidate quality (top-1 and top-k), coverage and abstention.

Out of scope: disease diagnosis, pest detection, pixel localisation, crop-condition scoring and exhaustive scene-understanding claims.

## Critical semantic distinction
A species is not inherently a weed. Weed status depends on context, including the crop/production system, field location and management objective. Evaluate taxon identification separately from the contextual weed/not-weed decision. Do not report weed identification accuracy unless contextual reference labels exist.

## Benchmark record
Each record contains case ID, split (train/validation/test), task, independent reference taxon(s), ranked provider predictions with scientific name and provider score, ground-truth reference ID and review status, and weed context when relevant.

Use a locked, group-safe test split. Group by source, farm, plant/individual and capture session to prevent leakage. Keep repeated photos and video frames from one plant/session in one split. Never tune prompts or thresholds on the locked test set.

## Metrics
- Top-1 exact scientific-name accuracy.
- Top-k exact scientific-name accuracy (default k=5).
- Coverage (fraction with at least one candidate).
- Abstention count.
- Selective top-1 accuracy among non-abstained cases.
- Per-task metrics and case denominators.

This evaluator does not infer synonyms or taxonomic hierarchy. Resolve synonyms against a documented authoritative taxonomy before scoring and place accepted names in reference labels. Provider confidence is retained as a score but is not interpreted as calibrated probability.

## Data and provenance
Store exact asset SHA-256, provider/model/version, request timestamp, prompt/configuration fingerprint, provider response, dataset/source ID, reviewer record and software release in the surrounding benchmark run manifest. Keep images private and do not commit images, credentials, signed URLs or provider secrets to Git.

Provider outputs may be recorded for scoring, but never become reference labels. Ground truth must be independently expert-adjudicated or taxonomy-verified.

## Implementation
- app/services/plant_identification_benchmark.py validates records and computes metrics without calling providers.
- tests/test_plant_identification_benchmark.py tests metrics, abstention, split isolation and fail-closed validation.

The evaluator is not evidence of accuracy until real, independently labelled cases and provider outputs have been evaluated. No live provider calls or real benchmark measurements are included.

## Exit criteria
1. Benchmark record format implemented and tested.
2. Locked test set independently labelled and group-safe.
3. Actual provider outputs captured with reproducible provenance.
4. Top-1/top-k, coverage, abstention and subgroup results reported with denominators and confidence intervals.
5. Crop identification and contextual weed classification reported separately.

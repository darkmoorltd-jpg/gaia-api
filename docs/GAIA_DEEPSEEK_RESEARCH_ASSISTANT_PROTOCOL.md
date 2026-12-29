# GAIA DeepSeek-Assisted Research and Annotation Protocol

**Status:** Research workflow specification. Not evidence that datasets or models have been discovered, licensed, downloaded, labelled, or admitted.

## Objective

Use DeepSeek to reduce research and annotation labour while keeping all scientific, licensing, dataset-acceptance and model-admission decisions independent of the AI provider.

## Permitted assistance

DeepSeek may:
- Discover candidate public datasets and detector model releases.
- Extract candidate publisher, repository, release/version, class, format and license metadata.
- Produce a source-linked comparison of candidates and identify missing evidence.
- Suggest preliminary boxes and class labels on supplied images.
- Flag ambiguous, occluded, low-quality or out-of-scope examples for human review.
- Summarise benchmark reports after the evaluator has produced them.

Every claim must retain its source URL and retrieval timestamp. Candidate discovery is a lead, not verification. A model card, README, search result or AI summary is not proof of commercial-use rights. The actual license text and relevant restrictions must be reviewed.

## Prohibited authority

DeepSeek must not:
- Mark any annotation expert-verified or ground truth.
- accept a dataset, waive missing provenance, or resolve licensing ambiguity;
- admit a detector, certify artifact integrity, or report benchmark performance without evaluator output;
- invent source URLs, release versions, license terms, hashes, class mappings or results;
- infer a disease diagnosis from a lesion-like box or infer pest status from an insect box.

## Dataset discovery record

For each candidate record:
- stable candidate ID, canonical source URL and discovery timestamp;
- publisher/owner, dataset name and exact release/version;
- declared license and direct license-evidence URL;
- original task, class taxonomy, annotation format and available labels;
- image count and class counts only when source-supported;
- geography, crop, capture device, date/season and collection protocol when documented;
- known limitations, exclusions, consent/privacy constraints and redistribution conditions;
- status: discovered, under review or rejected.

Do not mark a candidate accepted until an independent reviewer has inspected source provenance, license, actual data, class suitability, annotation quality, split integrity and representativeness. Expert review must be recorded separately from AI discovery.

## Model discovery record

For each candidate record:
- model publisher, canonical repository/release URL, model ID and exact version;
- model card, task, class map, architecture and supported input/output contract;
- direct license evidence and commercial-use/redistribution review;
- exact downloadable artifact URL and file format;
- after download, compute SHA-256 from the exact bytes in GAIA-controlled storage;
- record file size, download timestamp, source and artifact digest;
- inspect model supply-chain provenance and verify that the artifact matches the claimed release.

A hash recorded by a website or AI is not enough. GAIA must recompute SHA-256 over the downloaded bytes. The existing model admission contract must then validate the actual artifact and manifest. Runtime execution and benchmark performance remain separate gates.

## Preliminary annotation workflow

1. Freeze the source image and compute its SHA-256.
2. Ask DeepSeek for class proposals and normalized bounding boxes using the current GAIA annotation handbook.
3. Store output as `gaia.ai-preannotation.v1` with provider/model provenance, source image digest and review status `pending_expert_review`.
4. An annotator reviews every proposal against the original-resolution image; add missed objects and remove false proposals.
5. A second annotator independently labels the agreed quality-control subset.
6. A qualified expert adjudicates disagreements and signs off the final label record.
7. Only the independent adjudication workflow may promote a label to `expert_verified`. Preserve original AI proposals and human edits for audit.

AI proposals must not be used as ground truth for evaluating the same model family without independent review. Keep hard negatives and ambiguous/unobservable cases with explicit labels rather than silently dropping them.

## Benchmark independence

- Dataset admission and model admission remain separate from the research assistant.
- Final test data must be held out by farm/session/collector and, where feasible, geography and season.
- Do not let DeepSeek tune model selection or thresholds against the final test set.
- Run each candidate through the same pinned inference adapter and evaluator.
- Record evaluator revision, dataset manifest digest, model artifact digest, adapter version and hardware.
- Report per-class metrics, subgroup counts, confidence intervals, calibration and target-device runtime before selecting a detector.

## Current implementation boundary

`app/services/research_candidate_intake.py` validates candidate metadata and AI pre-annotation envelopes. It deliberately returns `not_accepted` and `not_admitted`. It does not call DeepSeek, crawl sources, download artifacts, recompute hashes, inspect license text, verify annotations or establish scientific correctness. Those operations require separate controlled workers and human review.

## Release rule

No candidate becomes a GAIA benchmark input merely because DeepSeek found it. Dataset acceptance requires independent dataset review. Model admission requires exact artifact bytes, recomputed SHA-256, license review, manifest validation and runtime verification. Detector selection requires an independent benchmark report.

# GAIA V3.5.1 — Vision Capability Specification and Benchmark Contract

## Purpose
Define a reproducible contract for evaluating GAIA's hosted-provider agricultural vision pipeline. This gate does not acquire, train, download or self-host detector weights. It defines what must be measured before capability claims are admitted.

## Pipeline under evaluation
1. Plant identification provider (Pl@ntNet integration): candidate plant taxa and ranking for crop, plant and potential weed identification.
2. Vision interpretation provider (DeepSeek Vision integration): frame-level visible observations, plant structures, symptom-like patterns, visible organisms, visible damage and context.
3. GAIA Intelligence Router and Brain: task routing, approved agricultural knowledge retrieval, comparison of explanations and response synthesis.
4. GAIA verification: evidence traceability, contradiction checks, uncertainty, abstention and requests for additional views.

Provider names are internal engineering provenance. Farmer-facing UI remains GAIA/DarkmoorAI branded.

## Capability boundaries
- Plant taxonomy identification is not proof that a plant is a crop or weed. Weed status is contextual: species, field/crop context, location and management intent matter.
- A vision description is not proof of complete scene understanding or exhaustive detection.
- Visible symptoms support hypotheses; they do not alone establish pathogen identity, cause, severity or treatment.
- RGB imagery cannot establish laboratory soil chemistry, internal tissue condition, nutrient concentration or contaminants.
- Provider confidence/ranking is not automatically a calibrated probability of correctness.
- Textual image-region labels are not pixel-accurate localisation. Pixel boxes/masks require independently validated spatial evidence; do not infer them from prose.
- Similar descriptions across frames do not establish identity tracking, lesion progression or field prevalence.
- Provider output must never be ground truth for evaluating that same provider or downstream GAIA output.

## Benchmark task taxonomy

| Task | Primary question | Ground truth |
|---|---|---|
| plant_identification | Which plant taxon is depicted? | Expert-verified taxonomy |
| crop_identification | Which crop taxon is depicted? | Expert-verified crop label |
| weed_identification | Is this plant a weed in the stated field context, and which taxon? | Expert label plus crop/field context |
| visual_observation | Which visible structures/features are present? | Human-adjudicated observations |
| visible_pest_identification | Is a visible organism a pest, and which taxon? | Expert entomology label |
| visible_pest_damage_interpretation | What damage pattern is visible and what hypotheses fit? | Expert-adjudicated visible damage and bounded hypotheses |
| disease_hypothesis_interpretation | Which disease hypotheses fit the evidence? | Expert diagnosis where available; otherwise symptom-pattern labels |
| video_frame_consistency | Are descriptions consistent across frames? | Frame-level adjudicated observations; not identity tracking |
| agricultural_knowledge_grounding | Are claims supported by approved sources? | Curated source/claim evidence records |

Do not score symptom-pattern recognition as confirmed disease diagnosis. Do not score a weed label without contextual ground truth.

## Case contract
Each case includes stable case ID and modality; private asset ID and SHA-256 of exact image/frame bytes; task-specific expected outcomes; ground-truth status, reviewer count and durable review-record reference; available crop, growth-stage, geography, device and lighting context; and provenance plus group-safe split identifiers in the benchmark manifest.

Supported review statuses: expert_adjudicated, reference_taxonomy_verified, multi_expert_consensus. Consensus requires at least two reviewers. The validator checks metadata shape only; it does not authenticate reviewers or qualifications. Preserve reviewer identity/role, timestamp, disagreement and adjudication history in the review system.

Assets must be access-controlled. Never put private image bytes or signed URLs in Git. Use asset IDs and hashes.

## Provider-run contract
Every run records provider role, provider/model/version identifiers, prompt SHA-256, non-secret inference settings, latency, outcome (success, abstained, provider_error, invalid_output, timeout), structured output or explicit absence, case ID, exact asset hash, run timestamp, software release and request/response provenance in a durable run manifest.

Never store API keys, bearer tokens or signed private URLs in benchmark artifacts. Record provider/model identity exactly as returned or documented; if unavailable, mark it unverifiable rather than inventing a version.

## Evaluation metrics
- Identification: top-1/top-k accuracy, taxonomic hierarchical accuracy, abstention/coverage, confusion matrix, per-crop/species and context subgroup metrics.
- Visual observations: precision/recall/F1 for adjudicated attributes, attribute agreement, unsupported-claim rate, omission rate and critical hallucination rate.
- Interpretation: expert-rated hypothesis sensitivity/precision, differential coverage, unsupported diagnosis rate, harmful recommendation rate and abstention quality. Separate confirmed disease cases from symptom-only cases.
- Grounding: claim-to-source traceability, source validity, claim entailment/adjudicator agreement, unsupported-claim rate and stale-source rate.
- Video: frame-level observation agreement and consistency. Tracking/progression/prevalence are separate capabilities requiring their own ground truth.
- Operations: median/p95 latency, timeout/error rate, retry rate, cost per case where measurable, payload limits and provider availability.

Report per-task/per-class results, denominators, ambiguous cases, confidence intervals, subgroup gaps and false positives/negatives. Use group-safe splits by farm, plant, recording session or source to prevent leakage. Keep a locked test set out of prompt tuning.

## Confidence and abstention
Keep separate provider score/rank, GAIA calibrated confidence, evidence sufficiency and diagnostic certainty. Before calibration against held-out adjudicated data, do not display a provider score as probability. Abstain or request additional views when quality, ambiguity, conflicting evidence or out-of-distribution inputs exceed the validated operating envelope.

## Benchmark governance
- Expert adjudicators must be independent of the provider output being evaluated.
- Provider output may support pre-annotation only; reviewers must be able to reject it and must not treat it as ground truth.
- Preserve licence, consent, provenance, geography, season, crop, growth stage and capture conditions.
- Prevent leakage from near-duplicates, repeated frames, same plant or same farm across splits.
- Publish limitations and subgroup failures; do not hide weak classes behind aggregate scores.
- Version prompts, provider configurations, knowledge snapshots and GAIA release identity.

## Implementation in V3.5.1
Added app/services/vision_benchmark_contract.py for standard-library validation of case metadata and provider-run provenance, plus tests/test_vision_benchmark_contract.py. The validator does not call providers, establish scientific truth, authenticate reviewers, execute a benchmark or admit a capability. It is a contract gate only.

## Exit criteria
1. Task taxonomy and capability boundaries are documented.
2. Case and provider-run contracts are versioned.
3. Tests reject malformed metadata and circular ground truth.
4. Records can bind exact assets and provider configurations.
5. No unsupported accuracy or production-readiness claim is made.

**Status:** contract and metadata validation implemented; real benchmark dataset, adjudicated cases, provider-run corpus and performance results remain outstanding.

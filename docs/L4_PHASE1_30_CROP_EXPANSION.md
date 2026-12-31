# GAIA L4 Phase 1 — Existing 30 Crops

## Goal
Deepen the current 30 crop knowledge collections and validate retrieval quality before onboarding additional crops. L4 remains an independent knowledge-retrieval layer. It is not a diagnostic agent and does not replace the GAIA specialist router.

A 99% confidence display is not an accuracy guarantee. GAIA must calibrate confidence against independently adjudicated cases and abstain/request more evidence when evidence is insufficient.

## Current scope
The Phase 1 crop set is the 30 crop keys already represented in `scripts/l4_manifests.json`. Do not add new crop keys in this phase.

## Knowledge domains required for each crop
1. Taxonomy, identity, cultivar/variety and host range.
2. Infectious diseases: fungal, oomycete, bacterial, viral, phytoplasma and other documented pathogens.
3. Insect and arthropod pests, vectors and lifecycle stages.
4. Nematodes and other soil-associated pests.
5. Nutrient deficiencies, toxicities and nutrient interactions.
6. Abiotic stress: drought, heat, cold, flooding, salinity, compaction, chemical injury and weather damage.
7. Physiological and developmental disorders.
8. Crop phenology, growth stages and organ-specific symptoms.
9. Soil/root-zone interactions.
10. Lookalikes, mixed infections and differential diagnosis.
11. Integrated management, prevention and resistance stewardship.
12. Post-harvest and storage disorders where relevant to the crop.

Coverage is evidence-led. A category may be marked not documented or not applicable only with an explicit review note; it must not be silently treated as absent.

## Knowledge-card contract
Keep the existing stable `card_id`, `crop_key`, `category`, `common_name`, `causal_agent`, `eppo_code`, `growth_stages`, `required_views` and `discriminators` fields for backwards compatibility.

Use the additive `knowledge` JSON object for structured detail:
- `identity`: accepted_name, synonyms, taxonomy, causal_agent, host_range.
- `symptoms`: by plant organ, growth stage and severity; onset/progression; visual traits.
- `differential`: candidate lookalikes, supporting evidence, contradicting evidence, distinguishing tests.
- `epidemiology`: lifecycle, transmission, vectors, favourable conditions and seasonality.
- `geography`: documented distribution, region codes, climate context and source-backed prevalence.
- `management`: prevention, cultural, biological and chemical controls, IPM, resistance stewardship, safety/label caveats.
- `diagnostics`: field observations, sampling protocol, lab confirmation and known limitations.
- `quality`: evidence status, reviewer, review date, known gaps and content version.

Every factual claim that materially influences diagnosis or treatment must have a traceable source in `kb_card_sources`. Never fabricate citations, prevalence, resistance, chemical rates or lab thresholds.

## Embedding compatibility finding\nThe live legacy database column was found to be `vector(768)`, while the configured Cohere `embed-multilingual-v3.0` embedder returns 1024 dimensions. The Phase 1 staging bootstrap/migration aligns the empty staging vector column to `vector(1024)`. Production has not been altered. Never write vectors until the target schema dimension and model output dimension are confirmed to match.\n\n## Evidence status lifecycle
- `unreviewed`: imported or legacy content not yet checked.
- `draft`: being curated; not eligible to independently justify a definitive diagnosis.
- `sourced`: material claims have traceable sources.
- `expert_reviewed`: reviewed by a qualified crop-health expert.
- `validated`: passed the defined evidence and benchmark acceptance criteria.
- `deprecated`: superseded or found unreliable; excluded from normal retrieval.

Legacy records default to `unreviewed`. Do not bulk-upgrade their status.

## Retrieval acceptance
Evaluate retrieval separately from end-to-end diagnosis:
- Recall@k and MRR for relevant-card retrieval.
- Precision@k and nDCG@k for ranking.
- Crop-wise and category-wise macro metrics.
- Region and growth-stage slices where evidence exists.
- Lookalike and insufficient-evidence challenge sets.
- Holdout data separated by source, farm/site and time to reduce leakage.

No claim of 99% diagnostic accuracy is permitted from retrieval metrics alone. Confidence calibration and end-to-end diagnostic accuracy require a separately adjudicated, representative holdout dataset.

## Phase 1 sequence
1. Inventory and audit all current cards and edges.
2. Establish the 30-crop × knowledge-domain coverage matrix.
3. Curate and source missing/weak cards.
4. Add explicit differential and graph relationships.
5. Populate embeddings using one declared model/version and matching dimensions.
6. Implement hybrid retrieval (metadata + lexical + vector + graph) with evidence-aware ranking.
7. Build expert-adjudicated validation and holdout benchmarks.
8. Release only after acceptance thresholds are met and regression tests pass.

## Safety and deployment
- Migration is additive and does not delete DiseaseID-independent L4 knowledge.
- Do not run destructive seed scripts against production.
- Validate schema and ingestion on staging first.
- Promote reviewed, versioned data through a repeatable migration/import process.

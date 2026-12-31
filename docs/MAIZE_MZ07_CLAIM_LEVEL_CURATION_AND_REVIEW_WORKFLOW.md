# MZ-07 — Claim-Level Curation Package and Independent Review Workflow

**Repository:** `darkmoorltd-jpg/gaia-api`  
**Branch:** `main`  
**Date:** 2026-12-31  
**Status:** Workflow and starter ledger specification; no external expert reviews have been performed.  
**Production impact:** None. This is a documentation-only change.

## 1. Objective

MZ-07 converts the MZ-03–MZ-06 research trail into a repeatable, auditable process for curating individual scientific claims. It does not promote claims into production knowledge. The unit of review is the **claim**, not the source, paper, bibliography, or disease card.

Artifacts created in this phase:
- `docs/MAIZE_MZ07_CLAIM_LEVEL_CURATION_AND_REVIEW_WORKFLOW.md`
- `data/maize/mz07_claim_ledger.csv`
- `schemas/maize_claim_evidence.schema.json`

## 2. Non-negotiable rules

1. Every claim has a stable `claim_id`; claim IDs are never recycled.
2. Every claim must link to one or more source IDs and the exact page, section, table, figure, or supplementary item.
3. A source's existence or abstract does not prove claims that require full-text methods/results.
4. Store the source's exact short supporting excerpt only after the passage is directly inspected. Never fabricate a quotation, page number, table number, DOI, or reviewer decision.
5. Keep study geography, collection dates, host/variety, growth stage, sampling frame, denominator, diagnostic method and limitations attached to the claim.
6. Distinguish field occurrence, experimental result, prevalence, relative abundance, vector competence, symptom association, causal diagnosis and management efficacy.
7. Conflicting numeric results remain on hold; do not average, choose the convenient value, or silently overwrite one source.
8. Expert review must be independent of the author/curator for the claim being reviewed. Conflicts of interest must be declared.
9. `expert_reviewed` is not synonymous with `validated`. Operational validation requires a separate protocol and intended-use evaluation.
10. A missing record is not evidence of absence. Historical occurrence is not current prevalence. Retrieval score is not diagnostic probability.
11. Production remains unchanged until a separately approved promotion phase and release gates are completed.

## 3. Claim lifecycle

`discovered → source_located → passage_verified → curator_adjudicated → expert_review_pending → expert_reviewed`

Alternative terminal/holding states:
- `hold_full_text`
- `hold_conflict`
- `hold_taxonomy`
- `rejected_unsupported`
- `deprecated`

A claim may enter `expert_reviewed` only when a named, qualified, independent reviewer records a decision, scope, rationale, date and conflict declaration. A claim may enter `validated` only through a separate validation process appropriate to its intended use.

## 4. Source-to-claim workflow

### Step A — Source identity
Record persistent identifier (DOI/ISBN/accession), authors, title, publisher, publication date/version, source type, URL, access date and retrieval status. Preserve the version of record where available.

### Step B — Passage verification
For each claim, record:
- exact page/section/table/figure/supplement;
- short exact excerpt, subject to copyright limits;
- whether the full text, abstract, indexed snippet or secondary summary was inspected;
- any OCR/extraction uncertainty;
- source-specific limitations.

If only an abstract was inspected, mark the claim as abstract-level and restrict it to statements explicitly present in that abstract.

### Step C — Normalize the claim
Write one atomic statement that can be independently accepted or rejected. Split compound statements. Example: separate “species collected at site X” from “species is prevalent in region Y”, and separate “virus detected in grass” from “grass isolate transmitted to maize”.

### Step D — Evidence classification
Choose one:
- `field_observation`
- `field_survey`
- `controlled_experiment`
- `diagnostic_validation`
- `taxonomic_reference`
- `systematic_review`
- `narrative_review`
- `extension_guidance`
- `regulatory_standard`
- `expert_opinion`

Record the unit of analysis and denominator. Do not describe specimen relative abundance as farm prevalence.

### Step E — Curator adjudication
Curator decisions:
- `accept_scoped`
- `accept_descriptive_only`
- `restrict`
- `hold_full_text`
- `hold_conflict`
- `hold_taxonomy`
- `reject_unsupported`

Every decision requires a rationale and a precise statement of what the claim does NOT establish.

### Step F — Independent expert adjudication
Assign the claim to a reviewer whose expertise matches the domain. The reviewer must not be the sole author/curator of that claim. Reviewer decision:
- `accept`
- `accept_with_restriction`
- `revise`
- `reject`
- `unresolved`

Capture reviewer credentials, institutional role, declared conflicts, claim version/hash, rationale, date and any dissenting reviewer view.

### Step G — Operational validation
For diagnostic claims, independently test the intended behavior on representative cases. For fertilizer recommendations, evaluate soil/field inputs, agronomic constraints, economics and local applicability. A documentary review alone cannot validate model performance or a management recommendation.

## 5. Reviewer assignment matrix

| Claim family | Primary reviewer | Secondary reviewer / required evidence |
|---|---|---|
| Virus taxonomy, MSV isolates, grass hosts | Plant virologist | Current ICTV taxonomy; isolate-specific transmission studies |
| `Cicadulina` identity and vector competence | Agricultural entomologist | Plant virologist; species-specific transmission protocol |
| Stem-borer species and phenology | Maize entomologist | Taxonomic identification/method audit |
| Nutrient omission, DRIS, fertilizer response | Soil fertility scientist | Agronomist; original tables and current local soil context |
| Downy mildew identity and historical status | Plant pathologist | Nigerian plant-health authority; primary surveillance |
| Image-based diagnosis | Plant pathologist / diagnostic scientist | Independent field/lab-confirmed dataset |
| Laboratory confirmation protocols | Accredited plant diagnostic laboratory | Organism-specific sampling and assay validation |

## 6. Conflict and numerical discrepancy handling

MZ-06 identified a discrepancy between MZ-05's extracted 2022 study N-rate values and the publisher abstract's currently surfaced values. Create separate claim records for each representation, link both to the same source version where appropriate, and set both to `hold_conflict` pending final-version table and supplement reconciliation. Do not publish the disputed numerical rates.

The 2026 Nigerian site-specific versus blanket fertilizer study is a source lead only until the complete version of record, methods, tables and supplementary material have been inspected. No quantitative conclusion should be added from its abstract alone.

## 7. Evidence packet minimum contents

A reviewer packet must contain:
- immutable claim ID and claim version;
- atomic normalized claim;
- exact source metadata and passage location;
- source access level and excerpt;
- geography/time/population/method/denominator;
- curator disposition and rationale;
- contradictory evidence and limitations;
- specific review questions;
- reviewer declaration and decision form;
- change history and content hash.

Do not include farmer PII or sensitive farm identifiers in the scientific evidence packet. Any field evidence must be consented, minimized and de-identified.

## 8. Promotion gate (not part of MZ-07)

A separate MZ-08 proposal must define schema implementation, migration, staging-only import, RLS/service-role controls, audit trail, rollback and tests. No CSV/JSON evidence package should be bulk-loaded into production directly.

Required before promotion:
- claim-level sources and exact passage locations;
- taxonomy review where applicable;
- independent expert decision;
- intended-use validation;
- versioned knowledge card and content hash;
- differential and abstention behavior;
- reproducible staging evaluation;
- approval and rollback record.

## 9. MZ-07 completion status

**Completed:** claim schema specification, starter claim ledger, lifecycle, reviewer matrix, conflict handling and promotion controls.

**Not completed:** retrieval of all missing full texts, exact passage capture for every claim, independent expert decisions, diagnostic validation, production schema deployment or knowledge-card promotion.

**Next:** MZ-08 — implement a staging-only claim provenance and adjudication data model, with append-only review history, role separation and tests. Production remains untouched.
# MZ-06 — Scientific Resolution and Independent Expert Review Dossier

**Repository:** `darkmoorltd-jpg/gaia-api`  
**Branch:** `main`  
**Crop:** Maize — `Zea mays`  
**Review date:** 2026-12-31  
**Status:** Desk-based scientific resolution and expert-review preparation. Independent human expert sign-off has NOT been obtained.  
**Production impact:** None. No production database, knowledge cards, graph edges, embeddings, or application code changed.

## 1. Purpose and integrity boundary

MZ-06 follows the MZ-05 documentary adjudication. It consolidates what can safely be concluded, records unresolved scientific questions, and defines the independent review required before claims become operational GAIA knowledge.

**This document is not a substitute for independent expert review.** No named pathologist, virologist, entomologist, agronomist, soil scientist, accredited laboratory or Nigerian plant-health authority has reviewed or approved these conclusions for GAIA. No reviewer identity is invented. No record is promoted to `expert_reviewed` or `validated`.

## 2. New evidence update discovered during MZ-06

### 2.1 2026 Nigerian maize fertilizer recommendation study

Aliyu et al., “Revisiting agroecological zone-based fertilizer recommendations for maize in Nigeria: evidence from field-level nutrient response trials,” published online 19 June 2026, *Archives of Agronomy and Soil Science*, DOI: 10.1080/03650340.2026.2675059.

- [Publisher full text](https://www.tandfonline.com/doi/full/10.1080/03650340.2026.2675059)
- [Publisher abstract](https://www.tandfonline.com/doi/abs/10.1080/03650340.2026.2675059)

The publisher record states that the study compares site-specific fertilizer recommendation (SSR) with blanket regional recommendations (BRR) across five major maize-producing zones in Nigeria. It reports receipt on 3 November 2025, acceptance on 12 May 2026, and online publication on 19 June 2026.

**Disposition:** add as a high-priority source for a new full-text review. The search result and publisher abstract are not enough to adjudicate detailed effect sizes, methods, economic outcomes, or recommendations. Do not replace MZ05-S01 rates or derive new fertilizer prescriptions from the abstract.

### 2.2 2025 stem-borer research

The full article record for Adeleye & Sosan (2025) is available at [Springer](https://link.springer.com/article/10.1007/s42452-025-07436-w). MZ-05's scoped findings remain limited to the Ile-Ife research farm and its study design. The paper does not establish a national species ranking or current distribution across Nigeria.

### 2.3 2022 nutrient response study

The publisher's article page and abstract confirm that the 2015–2017 nutrient omission and fertilizer response datasets were analysed for management zones MZ1–MZ3, with no trial fields in MZ4. [IOP full text](https://iopscience.iop.org/article/10.1088/1748-9326/ac5bb1)

**Numerical reconciliation required:** MZ-05's extracted conclusion table and the currently surfaced publisher abstract do not report identical MZ1/MZ2 average N rates (MZ-05 recorded 89 and 119 kg/ha; the publisher abstract currently surfaces 83 and 121 kg/ha). This discrepancy must be resolved against the final version of record, tables, supplementary material and any correction before numerical rates are used. Until then, **suppress the numeric zone-specific N rates from GAIA**. The broad finding of spatially varying nutrient response remains supported.

## 3. Scientific disposition matrix

| Topic | Safe conclusion at current evidence level | Prohibited inference | Required independent reviewer |
|---|---|---|---|
| MSV isolates and grass hosts | Nigerian historical research found biologically variable MSV isolates across maize, cereals and grasses; some grass isolates may be epidemiologically relevant | Every grass streak infection is maize-infective; current national prevalence or distribution | Plant virologist |
| `Cicadulina` vectors | Historical Nigerian studies report species-specific vector ecology and seasonal observations | All species are equally competent; 1990s patterns are a current national forecast calendar | Agricultural entomologist + plant virologist |
| Stem borers | Studies document different species assemblages in Niger State and at Ile-Ife under distinct sampling designs | One national abundance ranking or a single species list assumed present at every farm | Maize entomologist |
| Nutrient response | Nigerian field trials support site/management-zone variation and the need for contextual nutrient management | Photo-only nutrient diagnosis or universal fertilizer rates | Soil fertility scientist + agronomist |
| Maize downy mildew | Historical occurrence in southern Nigeria is documented in the reviewed synthesis | Current presence, current absence, eradication, or re-emergence without recent surveillance | Plant pathologist + Nigerian plant-health authority |
| Visual diagnosis | Visible symptoms can generate hypotheses and guide additional inspection | Definitive pathogen identity from nonspecific leaf symptoms alone | Plant pathologist + diagnostic scientist |
| Lab confirmation | Test choice must match organism, sample, disease stage and differential | Treating a generic `lab_confirm` string as a validated protocol | Accredited plant diagnostic laboratory |

## 4. Required scientific resolutions before knowledge-card authoring

### R1 — MSV taxonomy and isolate ecology
- Retrieve and review the full Mesfin et al. (1992) article, tables and figures.
- Map historical virus nomenclature to current ICTV taxonomy without erasing isolate/source metadata.
- Distinguish virus detection in a grass from demonstrated transmission to maize.
- Record each vector species and isolate combination only where the experiment supports it.
- Obtain current Nigerian surveillance or clearly label the evidence historical.

### R2 — Vector competence
- Retrieve full text of the 1999 `Cicadulina` article and cited primary experiments.
- Extract species-level identification method, vector acquisition/inoculation protocol, transmission denominator and host cultivar.
- Require evidence per vector species; do not generalize competence across a genus.
- Treat historical seasonal patterns as hypotheses for contemporary local scouting, not forecast thresholds.

### R3 — Stem-borer taxonomy and geographic distribution
- Reconcile the 2024 Niger State article's numerical tables and percentages against the original PDF.
- Verify species identifications and sampling units in both the Niger State and Ile-Ife studies.
- Preserve study-level observations as separate geo-temporal records.
- Distinguish relative abundance among recovered specimens from prevalence among farms/plants and from economic injury.
- Check current accepted names and synonyms against authoritative taxonomic sources.

### R4 — Nutrient recommendation evidence
- Resolve the conflicting MZ1/MZ2 N-rate values between MZ-05 extraction and publisher abstract for the 2022 paper.
- Obtain and review the full text, tables and supplementary material for the June 2026 study.
- Compare SSR and BRR trial design, nutrient rates, soil tests, yield response, economic return and transferability.
- Keep diagnostic inference separate from fertilizer prescription.
- Require soil sampling, crop/field context and current local recommendations before any field-specific rate is returned.

### R5 — Downy mildew historical status
- Retrieve the complete IITA 2019 chapter and cited Nigerian primary reports.
- Identify the original organism, historical taxonomic uncertainty, sampling frame, surveillance methods and dates.
- Locate official Nigerian plant-health reports after 2015, if available.
- Until current evidence is found, store current status as `unknown`, not `present`, `absent` or `eradicated`.

### R6 — Image diagnosis and laboratory boundary
- Assemble expert-labelled image sets with verified organism identity, crop variety, location, date, organ and growth stage.
- Include lookalikes, mixed infections, nutrient/abiotic mimics, low-quality images and healthy controls.
- Determine which conditions can be screened visually and which require microscopy, culture, immunoassay, PCR/qPCR, toxin testing or field sampling.
- Calibrate confidence only on independent, representative, adjudicated cases. Abstain when the evidence or image quality is inadequate.

## 5. Independent reviewer protocol

Reviewers must be independent of the content author for the claims they adjudicate. Each reviewer must declare relevant institutional affiliation, domain expertise, conflicts of interest and the precise scope reviewed.

| Reviewer role | Minimum review scope | Required output |
|---|---|---|
| Plant virologist | MSV taxonomy, isolate variation, grass hosts, transmission evidence | Claim-by-claim decisions, nomenclature map, unresolved questions |
| Agricultural entomologist | `Cicadulina` vector competence and stem-borer species/phenology | Species-level taxonomy, method critique, geographic limits |
| Maize plant pathologist | Downy mildew history, fungal/oomycete differential, visual diagnosis | Disease identity, symptom/differential review, lab-confirmation boundary |
| Soil fertility scientist | Nutrient omission/DRIS studies, 2022/2026 rate reconciliation | Numerical verification, transferability and recommendation constraints |
| Agronomist | Crop stage, variety, production system and management context | Contextual applicability and field decision rules |
| Accredited diagnostic laboratory representative | Sampling and diagnostic protocols | Validated sample handling and organism-specific assay requirements |

### Required review record

For each claim:
- claim identifier and exact source passage/table/figure;
- reviewer name, credentials, institutional role and declared conflicts;
- decision: accept, accept with restriction, revise, reject, or unresolved;
- written rationale and any contradictory evidence;
- geographic and temporal scope;
- review date and content version/hash.

No reviewer may approve an entire source bibliography as a blanket substitute for claim-level decisions.

## 6. Promotion gates

A claim may be considered for `expert_reviewed` only after a qualified independent reviewer records a claim-level decision. A claim may be considered `validated` only after its intended operational use has passed an appropriate validation protocol.

| Gate | Requirement | Current status |
|---|---|---|
| Source identity | Persistent source identifier and version | Partial; some full texts still outstanding |
| Claim support | Exact page/table/figure support | Partial |
| Scientific taxonomy | Current accepted name and synonym map | Open |
| Geographic scope | Study location, dates and sampling frame retained | Partial |
| Independent expert review | Named independent reviewer and recorded decision | Not started |
| Diagnostic validation | Representative adjudicated field/image/lab cases | Not started |
| Retrieval evaluation | Independent holdout with difficult negatives and subgroup metrics | Not started |
| Operational release | Versioned staging promotion, monitoring and rollback | Not started |

## 7. Explicit no-go decisions

Until the above gates are passed:
- Do not create production maize knowledge cards from the MZ-03/MZ-05 candidate list.
- Do not mark any claim `expert_reviewed` or `validated`.
- Do not advertise 99% disease-identification confidence.
- Do not prescribe fertilizer rates from a photo or from a study-zone average alone.
- Do not claim current Nigerian presence/absence for historically documented diseases without current surveillance.
- Do not treat a retrieval score as a diagnosis probability.
- Do not treat an abstract, search snippet, or source bibliography as full-text verification.

## 8. MZ-06 exit status

**Completed:** consolidated scientific disposition matrix, identified a numerical inconsistency in the 2022 nutrient-rate extraction, added the 2026 Nigerian fertilizer study to the verification queue, defined six scientific resolution workstreams, and specified independent reviewer requirements.

**Outstanding:** full-text extraction for remaining sources, source-table reconciliation, current surveillance evidence, and independent human expert adjudication.

**Production:** untouched.

**Next phase:** MZ-07 — claim-level curation package and independent-review workflow design. This phase should create a reviewable evidence packet and structured adjudication records, not silently promote knowledge into production.

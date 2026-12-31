# MZ-11 — Maize L4 Knowledge Graph Expansion

Date: 2026-12-31  
Branch: main  
Status: Initial expansion package committed; full scientific curation and benchmark remain open.  
Production/staging database impact: NONE. No cards, edges, embeddings or evaluation cases were written.

## Executive disposition

MZ-11 establishes an evidence-governed expansion package. The 18 MZ-10.1 frozen records remain unreviewed legacy entries: 13 fungal, 3 bacterial and 2 viral/syndrome records. At freeze, all had zero linked sources. The package must not represent them as 18 independently verified or image-validated diagnoses.

## 1. Five P0 corrections

1. Northern Corn Leaf Blight: EPPO preferred name Exserohilum turcicum, code SETOTU; legacy EXERO is inconsistent. Preserve old value in audit history.
2. Southern Corn Leaf Blight: normalize preferred name to Bipolaris maydis, retain Cochliobolus heterostrophus as synonym; EPPO code COCHHE.
3. Maize Lethal Necrosis: model as a synergistic viral disease complex. IITA's 2019 chapter describes MCMV plus SCMV in the East African context. Do not hard-code MCMV+WCMV PCR as a universal panel; partner-virus and assay scope must be regional and current.
4. Diplodia Ear Rot: separate Stenocarpella maydis (EPPO DIPDMA) from Stenocarpella macrospora (EPPO DIPDMC). Diplodia macrospora is a synonym of S. macrospora, not S. maydis. Existing card's lab-confirmation field is mismatched. Field appearance alone must not establish species.
5. Bacterial Stalk Rot: retain the legacy organism pending isolate-specific resolution. Do not blanket replace Erwinia chrysanthemi with Dickeya zeae without isolate/source evidence and bacterial pathologist review.

## 2. All-18 record disposition

The immutable full-row snapshot and hashes remain at data/maize/mz10_1_legacy_disease_cards_snapshot_2026-12-31.json.

| Record | Disposition |
|---|---|
| Anthracnose Stalk Rot | Agent and stalk symptom claims need primary sources and regional scope. |
| Bacterial Stalk Rot | P0 isolate/taxonomy hold. |
| Charcoal Rot | Identity, stress association and field differentiators need source extraction. |
| Common Rust | Taxonomy, differential and regional claims need source links. |
| Common Smut | Reconcile nomenclature; verify organ/stage claims. |
| Aspergillus Ear Rot | Separate fungal infection from aflatoxin occurrence and toxin assay. |
| Diplodia Ear Rot | P0 species/lab mismatch hold. |
| Fusarium Ear Rot | Resolve species scope and separate mycotoxin claims. |
| Gibberella Ear Rot | Reconcile Fusarium/Gibberella nomenclature and species boundaries. |
| Gray Leaf Spot | Taxon reference available; symptom and geographic claims still need adjudication. |
| Goss's Wilt | Do not infer African occurrence from North American references. |
| Head Smut | Reconcile legacy taxon nomenclature. |
| Maize Lethal Necrosis | P0 syndrome/coinfection model; partner and assay scope regionalized. |
| Maize Streak Virus | Broad SSA context supported; local incidence/current outbreak needs current evidence. |
| Northern Corn Leaf Blight | P0 EPPO identifier correction candidate. |
| Southern Corn Leaf Blight | P0 preferred-name/synonym correction candidate. |
| Southern Rust | Taxon and African/Nigerian distribution need claim-level support. |
| Stewart's Wilt | Do not infer Africa-first relevance; occurrence evidence required. |

This is a curation work disposition, not a claim that all records are sourced or ready for diagnosis.

## 3. Africa-first disease discovery

IITA's maize overview identifies downy mildew, rust, leaf blight, stalk/ear rots, leaf spot, MLN and MSV among maize disease groups in sub-Saharan Africa. It also identifies drought, heat, low soil fertility and soil acidity as major abiotic constraints. This broad regional overview does not establish current occurrence in every country or Nigerian state.

Discovery candidates:
- Maize downy mildew: Peronosclerospora spp. complex to resolve. Historical Nigerian reports exist in the earlier MZ dossiers; current Nigerian status remains unknown pending current surveillance.
- Stenocarpella macrospora-associated maize disease: taxon and maize host are listed by EPPO; Africa/Nigeria occurrence is not established by that taxonomic source.
- Yellow leaf blight / Didymella maydis: taxonomy discovery lead only; no Africa occurrence or diagnostic claim is promoted.

No candidate is inserted into the live knowledge graph by this commit.

## 4. Proposed differential graph

Machine-readable proposals are in data/maize/mz11_graph_expansion_proposal.json. All edges are marked proposed_unreviewed and have not been inserted into kb_edges.

Priority clusters:
- NCLB ↔ SCLB ↔ Gray Leaf Spot ↔ other leaf blights.
- Common Rust ↔ Southern Rust.
- MSV ↔ nutrient chlorosis ↔ herbicide injury ↔ drought/heat stress.
- MLN ↔ MSV ↔ other viral/mixed syndromes.
- Fusarium ↔ Gibberella ↔ Aspergillus ↔ Stenocarpella ear rots.
- Charcoal Rot ↔ Anthracnose Stalk Rot ↔ other stalk rots.
- Bacterial stalk rot ↔ fungal stalk rots.

Every accepted edge must carry source locator, geographic/time scope, endpoint card versions and reviewer decision. Visual resemblance alone is insufficient.

## 5. Separate nutrient and abiotic categories

Nutrient deficiencies are not infectious diseases. Candidate maize records: N, P, K, S, Zn, Mg, Fe and Ca. Each needs maize-specific growth-stage symptoms, soil pH/context, calibrated soil/tissue interpretation and local expert review. A photograph alone must not generate fertilizer rates.

Abiotic candidates: drought/heat, waterlogging/flooding, soil acidity, salinity, compaction/poor aeration and herbicide phytotoxicity. These remain candidate record families, not validated cards. Avoid universal numeric thresholds without local method-specific validation.

## 6. Image benchmark

No expert-confirmed image set was available in the inspected repository/database context. MZ-11 therefore defines a benchmark specification, not fabricated evaluation examples.

Each case requires immutable image SHA-256, consent/provenance, date and geolocation scope, crop/variety/stage/organ/view, image-quality checks, field/soil/weather/management context, reference diagnosis, confirmation method, lab report where relevant, independent adjudicator identities, conflict declarations and split assignment.

High-impact cases require two independent qualified adjudicators and documented disagreement resolution. Group splits by farm/site/season/variety; near-duplicate images from the same plant must not cross train/validation/holdout. Model-generated labels are never ground truth.

## 7. Retrieval and abstention gates

L4 retrieval scores are heuristic relevance scores, never diagnostic probabilities.

Before enabling disease claims:
1. Every relied-upon claim has a versioned source and exact locator.
2. Taxonomy and regional scope are independently reviewed.
3. Differential edges are evidence-backed.
4. Image benchmark contains expert-adjudicated, leakage-resistant cases.
5. Retrieval metrics include recall@k, differential coverage, unsupported-candidate rate and evidence traceability.
6. Diagnostic metrics include per-class sensitivity/specificity, precision, calibration, abstention coverage and subgroup performance.
7. Out-of-scope, poor-quality, conflicting-view, unseen-disease, mixed-infection and insufficient-evidence cases must trigger abstention.
8. Thresholds and minimum sample sizes are pre-registered by an independent evaluation owner.
9. No 99% accuracy claim without statistically defensible external validation.

Immediate behavior: when candidates are unreviewed/draft, return them only as unverified leads and abstain from a definitive disease label. If disease cannot be separated from nutrient/abiotic mimic, request more evidence or lab testing. If unsupported, say "cannot identify confidently".

## 8. Implementation status

| Workstream | Status |
|---|---|
| MZ-10.1 baseline preservation | Complete |
| Five P0 issues | Three nomenclature/syndrome points supported by references; two require isolate/diagnostic review |
| All-18 source-to-claim curation | Incomplete |
| African discovery | Initial candidates registered; no unsupported promotion |
| Differential graph | Proposal only; no DB edges |
| Nutrient/abiotic taxonomy | Separate candidates specified; no DB cards |
| Expert-confirmed images | None available; protocol specified |
| L4 release gate | Code metadata gate added; downstream consumer must enforce it |
| Automated tests | Authored; not yet executed |
| Staging/production DB | No writes |
| Production diagnosis enablement | Prohibited pending release gates |

## 9. Sources consulted

- IITA maize overview: https://iita.org/maize/ — broad SSA disease/abiotic discovery only.
- EPPO Exserohilum turcicum: https://gd.eppo.int/taxon/SETOTU — preferred name/code.
- EPPO Bipolaris maydis: https://gd.eppo.int/taxon/COCHHE — preferred name/synonym/code.
- EPPO Stenocarpella maydis: https://gd.eppo.int/taxon/DIPDMA — taxon and host.
- EPPO Stenocarpella macrospora: https://gd.eppo.int/taxon/DIPDMC — distinct taxon and host.
- IITA 2019 African crop viruses chapter: https://biblio.iita.org/documents/S19InbkLeggVirusesNothomNodev.pdf-a4b8f6e6b08541c3f56f0b7c9b1e2e0a.pdf — MSV/MLN context, not current local surveillance.
- FAO tropical nutrient deficiency guide: https://www.fao.org/fileadmin/templates/nr/kagera/Documents/LADA_manuals/part2_h.pdf — general symptom discovery, not local thresholds.

## Final disposition

MZ-11 is an engineering/evidence-governance foundation, not completed scientific curation or validated diagnosis. Do not seed the proposal into staging or production until each card/edge has claim-level provenance, independent review and controlled migration. The legacy snapshot remains immutable.

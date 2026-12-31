# MZ-11.2 — Maize Scientific Curation and Versioned Draft Claim Packets

Date: 2026-12-31  
Branch: main  
Bundle version: 1.0.0-draft  
Baseline: MZ-10.1 immutable 18-record snapshot  
Status: Desk-curated draft claims; independent review and image validation pending.  
Database impact: NONE. No Supabase rows, knowledge cards, graph edges, embeddings, or evaluation cases were changed.

## Executive result

MZ-11.2 completes a first claim-packet pass for all 18 frozen maize disease records. It adds a machine-readable versioned bundle with 33 source records and explicit per-card source scope, taxonomic disposition, limitations, and review status.

This is not permission to enable definitive disease diagnoses. Every packet is marked draft/unreviewed. No record is expert_reviewed or validated. Several cards remain quarantined or restricted to a regional-context-only role.

Files:
- `data/maize/mz11_2_claim_packet_bundle_v1.0.0-draft.json`
- `docs/MAIZE_MZ11_2_SCIENTIFIC_CURATION_AND_CLAIM_PACKETS.md`

## 1. Taxonomy and diagnostic contradictions resolved at desk-review level

### 1.1 Head smut

- Preferred name: *Sporisorium reilianum*; EPPO code SPHTRE.
- Legacy *Sphacelotheca reiliana* is retained as a synonym, not as a competing causal species name.
- The diagnostic distinction from common smut is systemic inflorescence sori and vascular strands, rather than the discrete gall structures typical of *Ustilago maydis* common smut.
- Required capture must include the affected ear and/or tassel. The legacy `stalk_split`-only capture requirement is inadequate.

### 1.2 Goss's wilt

- Preferred name in EPPO record: *Clavibacter nebraskensis*; EPPO code CORBNE.
- Legacy *Clavibacter michiganensis* subsp. *nebraskensis* is preserved as a synonym.
- Water-soaked leaf lesions, dark freckles and shiny bacterial exudate support suspicion; they do not replace laboratory confirmation.
- The source set reviewed here is predominantly North American. The packet does not assert Nigerian occurrence or Nigerian prevalence.

### 1.3 Stewart's wilt — important correction to MZ-11.1

- Preferred name: *Pantoea stewartii* subsp. *stewartii*; EPPO code ERWIST.
- *Erwinia stewartii* is a historical synonym.
- The EPPO datasheet distribution record dated 2022-02-24 lists Benin and Togo in Africa. Therefore the earlier blanket geographic hold in MZ-11.1 is refined: African occurrence is recorded in those countries in the cited EPPO record; Nigerian occurrence is not established by that record.
- Symptoms can overlap with Goss's wilt, NCLB and other bacterial leaf blights. EPPO PM 7/60 (2) describes laboratory detection/identification methods; a phone image alone is not species confirmation.

### 1.4 Fusarium vs Gibberella ear rot

- *Fusarium graminearum* is the preferred name; *Gibberella zeae* is a listed synonym/sexual-morph name, not a separate causal species to model as an independent pathogen in this card.
- *Fusarium verticillioides* is a distinct species and must remain separate from *F. graminearum*.
- Fusarium ear rot is a multi-species syndrome. Do not make the card's *F. verticillioides* the universal cause of every Fusarium ear rot.
- Red/pink tip-originating mold is a useful Gibberella/F. graminearum suspicion feature; scattered-kernel white/pink growth can support a Fusarium differential. Neither appearance proves species identity.
- Mycotoxin risk is a separate laboratory endpoint. Do not infer fumonisin, DON or zearalenone concentration from the image.

### 1.5 Diplodia / Stenocarpella ear rot

- *Stenocarpella maydis* (EPPO DIPDMA) and *Stenocarpella macrospora* (EPPO DIPDMC) are distinct taxa.
- *Diplodia macrospora* is a synonym associated with *S. macrospora*, not *S. maydis*.
- The frozen card names *S. maydis* as causal agent but uses “Diplodia macrospora” as lab confirmation. This contradiction remains a P0 quarantine. Do not guess which organism the author intended. A plant diagnostic laboratory must specify the target assay and expert must approve the correction.

### 1.6 Other retained high-risk corrections

- NCLB: *Exserohilum turcicum*, EPPO SETOTU; preserve legacy EXERO only in migration history.
- SCLB: *Bipolaris maydis*, EPPO COCHHE; preserve *Cochliobolus heterostrophus* as synonym.
- Bacterial stalk rot: keep the legacy *Erwinia chrysanthemi* string quarantined. A generic historical label cannot be converted to *Dickeya zeae* without isolate-level evidence. Other bacterial taxa can cause maize stalk rot.
- Aspergillus ear rot: *Aspergillus flavus* identification and aflatoxin quantification are separate outcomes. An aflatoxin ELISA does not identify the fungus.
- MLN: model as a mixed viral syndrome involving MCMV plus a compatible cereal-infecting potyvirus. Partner virus and validated test panel are region-dependent; do not hard-code one universal pair.

## 2. Remaining card curation — evidence and diagnostic limits

| Card | Draft claim packet | Curation disposition | Critical diagnostic rule |
|---|---|---|---|
| Anthracnose stalk rot | MZ11.2-ANTH-001 | Agent and stalk phenotype supported by extension references; regional validation pending | Remove “reddish interior” as a hard exclusion; inspect split stalk and do not infer species from colour alone. |
| Bacterial stalk rot | MZ11.2-BSR-001 | Quarantined | No species assignment until isolate-level laboratory identification. |
| Charcoal rot | MZ11.2-CHR-001 | Draft claim added | Black microsclerotia in lower stalk/pith support differential; drought/heat association alone is not diagnosis. |
| Common rust | MZ11.2-CR-001 | Draft claim added | Both leaf surfaces and spore morphology matter; colour alone is insufficient. |
| Common smut | MZ11.2-CS-001 | Draft claim added | Discrete galls distinguish common smut from head-smut sori; capture the gall and organ. |
| Aspergillus ear rot | MZ11.2-ASG-001 | Draft claim added | Separate fungal confirmation from aflatoxin testing. |
| Diplodia ear rot | MZ11.2-DIP-001 | P0 quarantine | Species and lab-confirmation mismatch unresolved; no species-level image diagnosis. |
| Fusarium ear rot | MZ11.2-FUS-001 | Draft claim added | Multi-species syndrome; no species or toxin claim from visual appearance. |
| Gibberella ear rot | MZ11.2-GIB-001 | Draft taxonomy correction | Normalize to *F. graminearum*; retain *G. zeae* synonym; keep distinct from *F. verticillioides*. |
| Gray leaf spot | MZ11.2-GLS-001 | Draft claim added | Mature rectangular vein-bounded lesions are more informative; early lesions overlap; remove rigid universal lesion-size threshold. |
| Goss's wilt | MZ11.2-GOSS-001 | Geographic hold / lab confirmation | Freckles and bacterial exudate are suspicion features; lab confirmation required. |
| Head smut | MZ11.2-HS-001 | Draft taxonomy correction | Preferred *S. reilianum*; capture ear/tassel and distinguish sori from common-smut galls. |
| MLN | MZ11.2-MLN-001 | Draft syndrome correction | Regionally configure partner virus panel; no universal MCMV+WCMV or MCMV+SCMV rule. |
| MSV | MZ11.2-MSV-001 | African context only | Do not diagnose streak chlorosis without differential to nutrient deficiency, herbicide injury and other viruses. |
| NCLB | MZ11.2-NCLB-001 | Draft taxonomy/symptom correction | Preferred *E. turcicum*, SETOTU; cigar-shaped lesions are a clue, not pathogen proof. |
| SCLB | MZ11.2-SCLB-001 | Draft taxonomy/symptom correction | Preferred *B. maydis*, COCHHE; preserve synonym; overlap requires abstention or lab work. |
| Southern rust | MZ11.2-SR-001 | Draft claim; source gap remains | Need a stronger species-specific diagnostic source before card promotion; do not rely on pustule colour alone. |
| Stewart's wilt | MZ11.2-STEW-001 | African occurrence recorded in Benin/Togo; Nigeria unverified | Preferred *P. stewartii* subsp. *stewartii*, ERWIST; apply EPPO lab protocol; do not infer Nigerian occurrence. |

## 3. Image capture schema defects to fix before mobile diagnosis

The immutable legacy rows contain incorrect or incomplete capture requirements. The bundle does not mutate those rows. The mobile capture workflow should be updated before these records are used to produce disease-specific results:

- Ear-rot cards currently request `upper_blade`. Replace with `ear_husk_intact`, `ear_husk_opened`, `ear_kernel_closeup`, and, where relevant, `ear_base` / `ear_tip`.
- Head smut requires `ear_or_tassel_full` and `sorus_closeup`; `stalk_split` alone is not sufficient.
- Common smut requires `gall_full` and `gall_closeup`.
- Goss's wilt, Stewart's wilt, NCLB, SCLB and GLS need `upper_blade`, `underside_shade`, and a contextual whole-plant image where feasible.
- Charcoal and anthracnose stalk rots require `lower_stalk_external` and `stalk_split`; a field context image helps interpret lodging and crop stage.
- Bacterial stalk rot must capture tissue and sample metadata for lab chain-of-custody; photo evidence cannot resolve bacterial species.

Capture metadata should include crop/variety, growth stage, affected organ, view label, image quality, timestamp, approximate location with consent, recent weather/irrigation, and whether a laboratory sample was collected.

## 4. Draft claim-packet data contract

The JSON bundle stores, per card:
- stable card ID and immutable MZ-10.1 row SHA-256;
- packet version and per-claim ID;
- bounded claim wording;
- source IDs resolving to the bundle's source registry;
- taxonomic disposition and migration caution;
- geographic/time scope and evidence limitations;
- explicit draft/quarantine status.

All source references in the JSON bundle were checked to resolve to the source registry. Source IDs point to source metadata with canonical URL and locator. The packets intentionally do not contain a confidence percentage or model-generated expert verdict.

## 5. What this does — and does not — authorize in GAIA

This batch makes the scientific evidence base more structured. It does not make the current GAIA app safe to issue definitive maize disease diagnoses yet.

The next engineering phase must connect the app to a controlled diagnostic workflow:
1. Accept a crop and organ-specific multi-view capture, not a single arbitrary photo.
2. Run image-quality and crop/organ checks before retrieval.
3. Retrieve only claims whose review status and jurisdictional scope permit use.
4. Compare disease, nutrient deficiency and abiotic-stress hypotheses as separate classes.
5. Return evidence-backed differential candidates, missing evidence, source traceability and a clear abstention state.
6. Require lab confirmation for bacterial species, mycotoxins, ambiguous ear rots and other cases where symptoms overlap.
7. Enforce the release gate in the API response consumer; a metadata field that the app ignores is not a safety control.
8. Do not enable a definitive label until independent reviewers approve claims and a leakage-resistant expert-adjudicated image benchmark passes pre-registered metrics.

Recommended initial app behavior: **provisional triage only**. It can say “possible gray leaf spot” with visible supporting observations and competing explanations, but it must not claim “confirmed” or imply validated accuracy. For unreviewed cards, the app should clearly label results as unverified candidates or abstain.

## 6. Work not completed

- No independent plant pathologist, bacteriologist, virologist or diagnostic laboratory has signed off these packets.
- No image assets were added or labeled as expert-confirmed.
- No disease cards or graph edges were seeded into staging or production.
- No embeddings or retrieval evaluation runs were generated.
- No changes were made to Supabase.
- The app's end-to-end enforcement of the L4 release gate has not been verified.
- No production diagnosis capability is authorized by MZ-11.2.

## 7. Next engineering milestone — MZ-12 diagnostic app integration

MZ-12 should implement a safe, end-to-end provisional diagnostic path in GAIA mobile and the API:
- organ-aware capture and image-quality gate;
- versioned claim bundle ingestion into isolated staging through the evidence-governance service;
- source-grounded retrieval with strict evidence-status filters;
- disease vs nutrient vs abiotic differential routing;
- explicit abstention and lab-referral behavior;
- evidence/source display and audit trace;
- API and mobile tests proving unreviewed/unsupported claims cannot become definitive diagnoses.

Production enablement remains blocked until staging security, independent scientific review, benchmark data and consumer-side enforcement are verified.

## Final status

MZ-11.2 has produced 18 versioned draft claim packets backed by 33 source records and has resolved several taxonomy/diagnostic contradictions at desk-review level. It has not produced expert-validated knowledge or an approved diagnosis engine. Keep all cards in draft/unreviewed state until independent adjudication.

# MZ-11.1 — Maize Claim-Level Curation, Batch 1

Date: 2026-12-31  
Branch: main  
Status: Source-backed desk curation tranche; independent review pending.  
Database impact: NONE. No claims, sources, card edits, edges, or benchmark cases were written to Supabase.

## 1. Scope and integrity

This batch uses the immutable MZ-10.1 snapshot as the baseline. The 18 card rows remain unreviewed legacy records with zero linked sources. This document does not promote any card to `expert_reviewed` or `validated`. The source set is primarily extension/diagnostic guidance and taxonomic reference material; it is useful for claim extraction and contradiction detection, but is not a substitute for African/Nigerian field validation or independent specialist sign-off.

The evidence unit is a narrow claim, not an entire card. A source supporting the causal organism does not automatically support symptom specificity, regional prevalence, treatment, image classification, or diagnostic certainty.

## 2. Claim-level extraction — batch 1

| Claim ID | Target card(s) | Extracted claim | Source and locator | Scope / limitation | Disposition |
|---|---|---|---|---|---|
| MZ11.1-CL-001 | maize:anthracnose_stalk | Anthracnose stalk rot is associated with *Colletotrichum graminicola*; late-season stalk symptoms can include dark/shiny rind lesions, internal pith discoloration/shredding and lodging. | Cornell CALS, “Anthracnose Stalk Rot”, Symptoms and Disease Facts: https://cals.cornell.edu/field-crops/corn/diseases-of-corn/anthracnose-stalk-rot ; Manitoba Agriculture, “Corn Diseases and Disorders”, Anthracnose Stalk Rot: https://www.gov.mb.ca/agriculture/crops/crop-management/grain-corn/print,corn-diseases-and-disorders.html | North American extension sources. Symptom expression is variable; external rind and internal pith symptoms do not always correspond. Existing card’s “reddish interior” as an exclusion is unsafe because reddish-brown lesions may occur. | Supported as a limited biological/phenotypic claim; rewrite exclusions; regional review pending. |
| MZ11.1-CL-002 | maize:common_rust; maize:southern_rust | Common rust is caused by *Puccinia sorghi*; southern rust by *P. polysora*. Common rust pustules occur on both leaf surfaces; southern rust commonly has denser orange/reddish pustules concentrated on upper surfaces. | Pacific Pests, Pathogens & Weeds, Fact Sheet 225 “Maize common rust” and Fact Sheet 042 “Maize American corn rust”: https://apps.lucidcentral.org/ppp_v9/text/web_full/entities/maize_common_rust_225.htm ; https://apps.lucidcentral.org/ppp_v9/text/web_full/entities/maize_american_corn_rust_042.htm ; NC State Extension, “Corn Rusts: Common and Southern Rust”: https://content.ces.ncsu.edu/corn-rusts-common-and-southern-rust | Sources include African/Pacific distribution context but do not establish current Nigerian state incidence. Morphology overlaps; simultaneous occurrence is possible and microscopy/molecular confirmation may be required. | Supported with caution. Do not make surface/color alone a definitive classifier. |
| MZ11.1-CL-003 | maize:common_smut | *Ustilago maydis* causes gall formation on above-ground maize tissues; galls begin pale/white/silvery and develop dark powdery spores. | UMN Extension, “Common smut on corn”, Symptoms and Causal pathogen: https://extension.umn.edu/agriculture/crop-production/corn/common-smut-on-corn ; UC IPM, “Common Smut of Corn”, Symptoms and Signs: https://ipm.ucanr.edu/agriculture/corn/common-smut-boil-smut/ | Strong visual syndrome description, but not a basis to confuse common smut with head smut or to infer regional prevalence. | Supported as a limited claim; add explicit common-smut vs head-smut differential. |
| MZ11.1-CL-004 | maize:ear_rot_aspergillus | *Aspergillus flavus* ear rot can produce green/yellow to olive-green mold, often near ear tips; visible ear rot does not establish aflatoxin concentration and grain requires toxin testing. | UMN Extension, “Corn ear rots and mycotoxins”, Aspergillus ear rot and aflatoxin testing: https://extension.umn.edu/agriculture/crop-production/corn/corn-ear-rots-and-mycotoxins ; University of Kentucky IPM, “Aspergillus Ear Rot in Corn”: https://ipm.mgcafe.uky.edu/content/aspergillus-ear-rot-corn | US extension sources. Toxin levels depend on sample and analytical method; visible mold is not a quantitative aflatoxin assay. | Supported. Critical correction: existing `lab_confirm: Aflatoxin ELISA` conflates pathogen identification with toxin measurement. Keep fungal identification and grain toxin testing as separate result types. |
| MZ11.1-CL-005 | maize:ear_rot_fusarium; maize:ear_rot_gibberella; maize:ear_rot_diplodia | Ear-mold patterns can differ: Gibberella often begins at the ear tip with red/pink mold; Fusarium can affect scattered kernels with white/pink growth and starbursting; *Stenocarpella maydis* can produce white mold beginning near the ear base. | Ontario Ministry of Agriculture, “Identifying corn moulds”, sections Gibberella, Fusarium and Diplodia: https://www.ontario.ca/page/identifying-corn-moulds | Regional extension guide; species complexes and local isolates may vary. Visual traits overlap and are not species-level proof. The existing Diplodia card has a known agent/lab-confirmation mismatch. | Useful differential hypotheses only. Species-level claims require lab protocol review; retain P0 hold for Diplodia. |
| MZ11.1-CL-006 | maize:mln | MLN is a synergistic viral disease complex involving MCMV plus a compatible cereal-infecting potyvirus; IITA's African chapter describes MCMV + SCMV in East African context. | IITA, 2019 African crop viruses chapter, maize lethal necrosis discussion: https://biblio.iita.org/documents/S19InbkLeggVirusesNothomNodev.pdf-a4b8f6e6b08541c3f56f0b7c9b1e2e0a.pdf | The partner virus is region/context dependent. A fixed MCMV + WCMV PCR panel is not justified as universal. Current country/state status requires current surveillance. | Supported at syndrome level. Remove universal fixed-partner assay claim; diagnostic panel must be regionally specified and validated. |
| MZ11.1-CL-007 | maize:msv | Maize streak virus is an important African maize virus; symptoms and vector biology require separation from nutrient chlorosis and other streaking disorders. | IITA, 2019 African crop viruses chapter: https://biblio.iita.org/documents/S19InbkLeggVirusesNothomNodev.pdf-a4b8f6e6b08541c3f56f0b7c9b1e2e0a.pdf | Supports broad SSA context, not current prevalence or outbreak in a named Nigerian state. The current card's visual description needs specialist and field-image adjudication. | Supported only as broad regional context; image diagnosis remains unvalidated. |
| MZ11.1-CL-008 | maize:nclb | *Exserohilum turcicum* is the preferred pathogen name associated with EPPO code SETOTU. | EPPO Global Database, taxon SETOTU: https://gd.eppo.int/taxon/SETOTU | Taxonomic identifier claim only; does not validate the card's symptoms or local distribution. | Taxonomy correction supported: replace legacy EPPO code EXERO with SETOTU through an audited migration. |
| MZ11.1-CL-009 | maize:sclb | *Bipolaris maydis* is the preferred name; *Cochliobolus heterostrophus* is a synonym; EPPO code COCHHE. | EPPO Global Database, taxon COCHHE: https://gd.eppo.int/taxon/COCHHE | Taxonomic identifier claim only; does not validate the card's visual thresholds or distribution. | Taxonomy correction supported: normalize preferred name/code and preserve synonym in the alias field/history. |
| MZ11.1-CL-010 | maize:bacterial_stalk_rot | *Dickeya zeae* is a current EPPO taxon and *Erwinia chrysanthemi pv. zeae* is listed as a scientific name; some diagnostic references use legacy combinations and other bacterial agents can cause stalk rot. | EPPO Global Database, taxon ERWIZE: https://gd.eppo.int/taxon/ERWIZE ; Pacific Northwest Plant Disease Management Handbook, “Corn—Bacterial Stalk Rot”: https://pnwhandbooks.org/plantdisease/host-disease/corn-zea-mays-bacterial-stalk-rot ; APS, “Diseases of Corn”: https://www.apsnet.org/edcenter/resources/commonnames/Pages/Corn.aspx | Sources expose nomenclatural complexity and historical treatment, not proof that every legacy isolate is *D. zeae*. The APS list also records other bacterial stalk-rot taxa. | HOLD. Do not mass-replace the card agent. Require isolate-specific sequence/diagnostic evidence and bacterial pathologist review. |

## 3. All-18 disposition register

| Card ID | Batch status | Main unresolved issue |
|---|---|---|
| maize:anthracnose_stalk | Claim extracted; review pending | Existing exclusion traits overstate specificity; North American source scope. |
| maize:bacterial_stalk_rot | Quarantined for taxonomy review | Species/strain identity cannot be inferred from legacy label. |
| maize:charcoal_rot | Not yet curated | Need maize-specific primary/diagnostic source and African context. |
| maize:common_rust | Claim extracted; review pending | Do not rely on color or one leaf surface alone. |
| maize:common_smut | Claim extracted; review pending | Distinguish common smut from head smut; required views currently incomplete. |
| maize:ear_rot_aspergillus | Claim extracted; review pending | Separate pathogen diagnosis from aflatoxin measurement; ear views missing. |
| maize:ear_rot_diplodia | P0 quarantine | Species/lab mismatch; ear views missing; field appearance not species confirmation. |
| maize:ear_rot_fusarium | Differential claim extracted; review pending | Need species scope and mycotoxin claims independently sourced. |
| maize:ear_rot_gibberella | Differential claim extracted; review pending | Reconcile Fusarium/Gibberella naming and species boundaries. |
| maize:gls | Not yet curated | Need more than one source and regional validation; current lesion-size threshold unsupported. |
| maize:goss_wilt | Geographic hold | Current source base is North American; do not imply African occurrence. |
| maize:head_smut | Not yet curated | Legacy taxon name and diagnostic separation from common smut need review. |
| maize:mln | Claim extracted; review pending | Existing fixed MCMV + WCMV assay statement is not universal. |
| maize:msv | Broad SSA context only | Current Nigerian incidence and image-specific discriminators unresolved. |
| maize:nclb | Taxonomy claim extracted; review pending | EPPO code correction supported; symptoms and African distribution still need review. |
| maize:sclb | Taxonomy claim extracted; review pending | Preferred name/code correction supported; symptoms and African distribution still need review. |
| maize:southern_rust | Claim extracted; review pending | Distinguish from common rust; no photo-only species certainty. |
| maize:stewarts_wilt | Geographic hold | *Pantoea stewartii* nomenclature can be specified; do not infer African occurrence from North American sources. |

## 4. Immediate schema and data-quality defects

1. All ear-rot cards currently request `upper_blade`; this is the wrong required capture view for an ear/kernel disease. Introduce a dedicated `ear_husk_opened` / `ear_kernel_closeup` capture view and update the capture schema before these cards are eligible for visual evaluation.
2. The Aspergillus card uses an aflatoxin assay as its pathogen confirmation method. Split pathogen identification from mycotoxin quantification.
3. The Diplodia card names *Stenocarpella maydis* as the causal agent but lists “Diplodia macrospora” as lab confirmation. These refer to different taxonomic entities; quarantine until diagnostic protocol is resolved.
4. The MLN card's fixed MCMV + WCMV PCR statement is not a universal assay definition. Make the partner-virus panel jurisdiction/region and current surveillance configurable.
5. The common-rust and southern-rust cards encode oversimplified surface/color exclusions. Allow overlap and route ambiguous cases to microscopy/molecular testing or abstention.
6. The common-smut and head-smut cards need explicit mutual differential rules and organ-specific capture requirements.

These are identified defects/proposals, not database changes.

## 5. Evidence governance rules for the next tranche

- Source identity, version/date, source type, canonical URL, and exact passage/table/figure locator are mandatory.
- Every claim has a bounded wording, claim type, evidence class, geography, time scope, limitations and contradiction list.
- An extension source can support a narrow symptom or taxonomy claim but cannot independently support Nigerian prevalence or local management rates.
- No disease card is promoted by this document. Reviewers must be independent, qualified, conflict-declared, and bound to a content hash.
- No model-generated labels count as expert ground truth.
- No database seeding until source/claim records pass governance review and RLS/API authorization is verified.

## 6. Next batch

MZ-11.2 should complete the remaining eight disease cards (charcoal rot, gray leaf spot, Goss's wilt, head smut, NCLB symptoms, SCLB symptoms, Stewart's wilt, and any unresolved Fusarium/Gibberella taxonomy), then create versioned draft claim packets for all 18 records. MZ-11.3 should handle review-ready graph edges and staging-only seed plans. Expert-confirmed image evaluation remains blocked until consented, provenance-complete image assets and independent adjudicators exist.

## Final status

This is a source-backed desk curation tranche, not expert validation, not an image benchmark, and not production-ready disease knowledge. No Supabase rows were changed.

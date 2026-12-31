# MZ-01 — Maize Scientific Inventory & Taxonomy Audit

**Repository:** `darkmoorltd-jpg/gaia-api`  
**Audit type:** First-pass inventory and taxonomy triage  
**Audit date:** 2026-12-31  
**Production data:** Read-only inspection; no production records modified  
**Status:** Inventory reconciled; taxonomy findings identified; expert review and source-linked record corrections remain open.

## 1. Executive finding

The current maize collection contains **29 records across 8 categories**. It is a useful starter index, not a comprehensive maize intelligence collection and not yet a scientifically validated diagnostic knowledge base.

The most important findings are:

1. The 29 maize manifest entries reconcile with the 29 maize records inspected in production.
2. There are **zero graph edges** originating from maize cards in the production knowledge graph.
3. The production schema has no `kb_card_sources` or `kb_retrieval_eval_cases` tables, so claim-level source provenance and adjudicated evaluation cases are not currently represented in production.
4. The current maize records have no crop-specific entries for nutrient deficiency, abiotic stress, or physiological/developmental disorders. Universal nutrient/abiotic cards may exist, but they are not maize-specific and do not establish maize coverage.
5. Several taxonomy identifiers, accepted names, diagnostic tests, and geographic assumptions need correction or qualification before any record can be promoted.
6. The inventory is particularly thin for African insect pests, vectors, and virus ecology.

**No card in this inventory should be treated as expert-reviewed or validated solely because it exists in the database.**

## 2. Current inventory

| Category | Records |
|---|---:|
| Fungal | 13 |
| Viral | 2 |
| Bacterial | 3 |
| Insect pest | 6 |
| Parasitic weed | 1 |
| Storage pest | 2 |
| Nematode | 1 |
| Mycotoxin | 1 |
| **Total** | **29** |

### Existing records

| Record ID | Current label | Current causal-agent field | Initial audit disposition |
|---|---|---|---|
| nclb | Northern Corn Leaf Blight | *Exserohilum turcicum* | EPPO code mismatch; verify diagnostic and regional coverage |
| sclb | Southern Corn Leaf Blight | *Cochliobolus heterostrophus* | Synonym/preferred-name normalization and EPPO code mismatch |
| gls | Gray Leaf Spot | *Cercospora zeae-maydis* | Confirm current species concept, synonyms, and regional pathogen complex |
| common_rust | Common Rust | *Puccinia sorghi* | Taxonomy and EPPO identifier require source verification |
| southern_rust | Southern Rust | *Puccinia polysora* | Taxonomy and EPPO identifier require source verification |
| msv | Maize Streak Virus | null | Causal-agent field is incomplete; add virus taxonomy and vector ecology |
| mln | Maize Lethal Necrosis | null | Disease syndrome incorrectly represented as a single-agent record; pathogen combination needs correction |
| ear_rot_fusarium | Fusarium Ear Rot | *Fusarium verticillioides* | Plausible agent; distinguish pathogen-specific syndromes and mycotoxin risks |
| ear_rot_aspergillus | Aspergillus Ear Rot | *Aspergillus flavus* | Distinguish fungal disease from aflatoxin contamination and toxin testing |
| ear_rot_gibberella | Gibberella Ear Rot | *Fusarium graminearum* | Add accepted-name/synonym mapping and mycotoxin-specific evidence |
| ear_rot_diplodia | Diplodia Ear Rot | *Stenocarpella maydis* | Current agent name is appropriate; lab-confirmation field is inconsistent |
| charcoal_rot | Charcoal Rot | *Macrophomina phaseolina* | Verify accepted name, epidemiology, and regional relevance |
| common_smut | Common Smut | *Ustilago maydis* | Verify taxonomy and diagnostic protocol |
| head_smut | Head Smut | *Sphacelotheca reiliana* | Review accepted-name/synonym mapping; likely nomenclature update required |
| anthracnose_stalk | Anthracnose Stalk Rot | *Colletotrichum graminicola* | Verify taxonomy and distinguish stalk rot from foliar anthracnose |
| goss_wilt | Goss's Wilt | *Clavibacter michiganensis* subsp. *nebraskensis* | Review current species/subspecies nomenclature and geographic relevance |
| stewarts_wilt | Stewart's Wilt | *Pantoea stewartii* | Specify subspecies and vector; do not treat generic *Pantoea* identification as sufficient |
| bacterial_stalk_rot | Bacterial Stalk Rot | *Erwinia chrysanthemi* | Broad/legacy name; review *Dickeya zeae* and historical synonyms |
| faw | Fall Armyworm | *Spodoptera frugiperda* | Important African pest; quarantine flag and regulatory status must be jurisdiction-specific |
| stalk_borer | Stem Borer | *Busseola fusca* | Label too generic; record species explicitly and add other African stem borers |
| chilo_borer | Spotted Stem Borer | *Chilo partellus* | Confirm geographic scope; add regional stem-borer differential |
| corn_rootworm | Corn Rootworm | *Diabrotica* spp. | Primarily broad genus-level record; do not imply US corn-rootworm complex is present in Nigeria |
| corn_earworm | Corn Earworm | *Helicoverpa zea* | Strong geographic mismatch risk for an Africa-first collection; review African *Helicoverpa* species |
| aphids | Aphids | null | Not taxonomically resolvable as one pest record; split by species and vector role |
| striga | Striga (Witchweed) | *Striga hermonthica* | Important African parasitic weed; expand attachment, host, seedbank, and management evidence |
| storage_weevils | Maize Weevils | *Sitophilus zeamais* | Add lifecycle, storage ecology, sampling, and species differentiation |
| lgb | Larger Grain Borer | *Prostephanus truncatus* | Add lifecycle, damage, storage ecology, and locally applicable control evidence |
| nematodes_lesion | Lesion Nematode | *Pratylenchus* spp. | Genus-level record; species and diagnostic sampling unresolved |
| aflatoxin_storage | Aflatoxin Contamination | *Aspergillus flavus* | Separate organism, fungal infection, toxin occurrence, sampling, and regulatory-limit concepts |

## 3. Confirmed taxonomy and nomenclature findings

### 3.1 Northern corn leaf blight — EPPO identifier mismatch

The manifest currently assigns EPPO code `EXERO` to *Exserohilum turcicum*. EPPO's current Global Database entry identifies the preferred name as *Exserohilum turcicum* and the EPPO code as **SETOTU**. The manifest identifier is therefore not consistent with the consulted EPPO record.

Source: https://gd.eppo.int/taxon/SETOTU

**Action:** replace the code only after recording the source snapshot and checking the production record's intended identifier semantics.

### 3.2 Southern corn leaf blight — preferred name and code mismatch

The manifest currently uses *Cochliobolus heterostrophus* with code `BIPOHE`. EPPO lists *Bipolaris maydis* as the preferred name, with *Cochliobolus heterostrophus* among its other scientific names, and gives code **COCHHE**.

Source: https://gd.eppo.int/taxon/COCHHE

**Action:** preserve the historical name as a synonym; use an explicit accepted/preferred-name field and verified identifier. Do not discard legacy names because they remain common in scientific literature.

### 3.3 Diplodia ear rot — laboratory confirmation mismatch

The current card identifies *Stenocarpella maydis* as the causal agent but gives `Diplodia macrospora` as its laboratory confirmation string. These are not interchangeable names for the same organism. EPPO lists *Stenocarpella maydis* as the preferred name and *Diplodia maydis* among its synonyms.

Sources:
- https://gd.eppo.int/taxon/DIPDMA
- https://pmc.ncbi.nlm.nih.gov/articles/PMC9685344/

**Action:** treat the current lab-confirmation field as defective. A diagnostic protocol must specify the target organism, sample type, validated assay or identification method, controls, and limitations. Do not infer the test from an obsolete disease label.

### 3.4 Maize lethal necrosis — incorrect pathogen representation

The current manifest leaves the causal agent blank and gives `MCMV + WCMV PCR` as a confirmation string. CIMMYT describes MLN as the synergistic interaction of maize chlorotic mottle virus (MCMV) with a cereal potyvirus; examples include sugarcane mosaic virus (SCMV), maize dwarf mosaic virus (MDMV), wheat streak mosaic virus (WSMV), and Johnson grass mosaic virus. In eastern Africa, SCMV is the major potyvirus associated with MLN.

Sources:
- https://mln.cimmyt.org/mln-overview/
- https://mln.cimmyt.org/wp-content/uploads/sites/39/2021/10/MLN-Disease-Management_Technical-Manual-CIMMYT.pdf

**Action:** represent MLN as a disease syndrome/coinfection rule linked to separate virus taxon records. The test must detect the relevant virus combination for the case and region; a fixed MCMV+WCMV string is not an adequate universal protocol.

### 3.5 Bacterial stalk rot — legacy taxonomic name

The current record uses *Erwinia chrysanthemi* and EPPO code `ERWICR`. EPPO's entry for *Dickeya zeae* lists *Erwinia chrysanthemi* pv. *zeae* as another scientific name and identifies *Dickeya zeae* as the preferred name in that record.

Source: https://gd.eppo.int/taxon/ERWIZE

**Action:** do not globally replace the broad *Erwinia chrysanthemi* label without confirming the organism in the source record. Normalize the maize-associated taxon to *Dickeya zeae* only where the underlying evidence supports that identification; retain historical synonyms and document uncertainty.

## 4. African coverage gaps

The existing list is not sufficiently Africa-centered. IITA's African maize health chapter documents a wider set of maize pathogens and insect taxa, including *Busseola fusca*, *Eldana saccharina*, *Sesamia calamistis*, *Chilo partellus*, *Mussidia nigrivenella*, and additional fungal and oomycete pathogens.

Source: https://biblio.iita.org/documents/S19InbkBandyopadhayIdentifyingNothomNodev.pdf

The current inventory should be expanded through evidence-led discovery, including at minimum:

- Stem/ear borers: *Sesamia calamistis*, *Eldana saccharina*, *Mussidia nigrivenella*, and other locally documented species.
- Virus/vector systems: maize streak virus and *Cicadulina* leafhopper vectors; MLN-associated MCMV/potyvirus combinations and their documented vectors.
- Downy mildews and other regionally documented oomycete diseases.
- Additional foliar, stalk, ear, seedling, and root diseases documented in African maize systems.
- Storage pests and post-harvest fungal/mycotoxin risks relevant to Nigerian storage systems.
- Plant-parasitic nematodes beyond a single genus-level lesion-nematode entry.

This is a **discovery queue**, not a declaration that every listed organism is present in every Nigerian agroecological zone. Distribution must be sourced at country/region level.

## 5. Structural and data-quality findings

| Check | Finding | Consequence |
|---|---|---|
| Manifest ↔ production records | 29 manifest rows; 29 production maize cards | Inventory IDs reconcile |
| Duplicate manifest IDs | None detected | No duplicate IDs in current maize manifest |
| Maize graph edges | 0 edges from maize cards | No explicit differential/co-occurrence graph for maize |
| Missing causal-agent field | 3 rows: MSV, MLN, aphids | Incomplete identity representation |
| Missing EPPO code | 24 rows | Not automatically an error; identifiers must be appropriate to the taxon and not forced onto non-taxonomic concepts |
| Positive/negative discriminator arrays | Present on all 29 current records | Presence does not establish scientific validity |
| Lab-confirmation string | Present on all 29 records | Strings are not validated diagnostic protocols |
| Crop-specific nutrient/abiotic records | None in the maize-specific inventory | Major coverage gap |
| Crop-specific physiological-disorder records | None | Major coverage gap |
| Crop identity/variety records | None in this disease/pest manifest | Separate crop identity and cultivar collection required |
| Claim-level provenance in production | `kb_card_sources` table absent | No production claim-to-source traceability structure |
| Evaluation cases in production | `kb_retrieval_eval_cases` table absent | No production adjudicated benchmark collection |

A non-null `lab_confirm` string is not proof that the test is valid. Likewise, a positive and negative symptom list can be syntactically complete but scientifically weak or misleading.

## 6. High-priority corrections before any content promotion

| Priority | Record / area | Required action | Promotion gate |
|---|---|---|---|
| P0 | NCLB | Correct EPPO identifier and add synonym mapping | EPPO source recorded; expert review |
| P0 | SCLB | Normalize preferred name, synonym, and code | Taxonomy source recorded; expert review |
| P0 | MLN | Model as a multi-virus syndrome; correct virus combination and regional test logic | CIMMYT/peer-reviewed sources; plant virology review |
| P0 | Diplodia ear rot | Correct mismatch between causal agent and lab-confirmation text | Validated diagnostic protocol |
| P0 | Bacterial stalk rot | Resolve *Dickeya*/*Erwinia* naming and organism specificity | Source-backed identification |
| P0 | Aflatoxin | Remove unsupported universal numeric threshold from diagnostic logic; separate toxin assay from visual disease signs | Applicable Nigerian/regional standard and validated sampling method |
| P1 | MSV | Add virus taxonomy and vector ecology | African virology source and expert review |
| P1 | Aphids | Split generic record into species-specific records and distinguish vector from direct feeding damage | Taxonomic and vector evidence |
| P1 | Stem borers | Add African species missing from starter list | IITA and country-level evidence |
| P1 | Corn earworm | Review *Helicoverpa zea* versus African *Helicoverpa* species | Geographic and taxonomic evidence |
| P1 | Rootworms/nematodes | Replace broad groups with species-aware records where evidence allows | Diagnostic sampling and regional occurrence |
| P1 | Nutrient/abiotic/physiological | Build maize-specific coverage and differentials | Soil, tissue, phenology and extension sources |
| P1 | Differential graph | Add source-backed confusable, mimics, and co-occurrence edges | Expert-reviewed edge rationale |

## 7. Reference foundation

The following references are discovery and verification starting points, not blanket support for every statement in every card:

1. CIMMYT, *Maize Diseases: A Guide for Field Identification*, 4th edition (2004). The catalogue describes a field guide covering more than 50 fungal, bacterial, viral, and mollicute diseases. https://knowledgecenter.cimmyt.org/cgi-bin/koha/opac-detail.pl?biblionumber=45276
2. IITA, *Identifying and managing plant health risks for key African crops: maize*. https://biblio.iita.org/documents/S19InbkBandyopadhayIdentifyingNothomNodev.pdf
3. CIMMYT MLN disease portal. https://mln.cimmyt.org/mln-overview/
4. EPPO Global Database — *Exserohilum turcicum*. https://gd.eppo.int/taxon/SETOTU
5. EPPO Global Database — *Bipolaris maydis*. https://gd.eppo.int/taxon/COCHHE
6. EPPO Global Database — *Dickeya zeae*. https://gd.eppo.int/taxon/ERWIZE
7. EPPO Global Database — *Stenocarpella maydis*. https://gd.eppo.int/taxon/DIPDMA
8. EFSA, *Pest categorisation of Stenocarpella maydis* (2022). https://pmc.ncbi.nlm.nih.gov/articles/PMC9685344/

## 8. MZ-01 disposition

**Inventory reconciliation: complete for the current 29-record maize manifest.**  
**First-pass taxonomy triage: complete for the high-risk mismatches documented above.**  
**Full scientific taxonomy audit: still open.**  
**Source-linked curation: not yet complete.**  
**Expert verification: not yet performed.**  
**Production changes: none.**

### Next action: MZ-02 — Maize coverage matrix

Build the matrix across:

- 12 knowledge domains;
- plant organs and phenological stages;
- causal-agent/taxon families;
- Nigeria's agroecological zones and wider African evidence;
- current records, missing records, and unresolved evidence;
- required source types and expert reviewers.

Do not seed new records until this matrix identifies a documented gap and the proposed record has a source plan. Do not change any legacy evidence status to `sourced`, `expert_reviewed`, or `validated` based only on this inventory audit.

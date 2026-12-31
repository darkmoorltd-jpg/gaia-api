# MZ-02 — Maize Knowledge Coverage Matrix

**Repository:** `darkmoorltd-jpg/gaia-api`  
**Crop key:** `maize`  
**Scientific name:** `Zea mays`  
**Phase:** L4 Phase 1 — Anchor crop 1 of 8  
**Status:** Coverage framework and gap register created; scientific coverage not yet established where evidence has not been collected.  
**Dependency:** MZ-01 inventory and taxonomy audit.

## 1. Purpose and decision rule

MZ-02 defines what GAIA must know about maize, where that knowledge applies, which current records partially cover it, and what evidence is required before new or corrected knowledge is admitted.

This is a **coverage matrix, not a claim that the listed conditions occur in every geography**. A blank or missing record means "coverage not established", not "condition absent".

No new disease cards are created by this document. No legacy card is promoted from `unreviewed`. No production data is modified.

## 2. Coverage status vocabulary

Use exactly these statuses in the maize curation tracker:

| Status | Meaning | Permitted use |
|---|---|---|
| `not_started` | No structured inventory or source review has been completed | Default for unassessed scope |
| `in_progress` | Inventory/source discovery is underway; material gaps remain | Work queue only |
| `sourced` | Claims have claim-level traceable sources and have passed basic editorial checks | Eligible for expert review, not production truth |
| `expert_reviewed` | A qualified reviewer has reviewed the specified claims and recorded scope, decision and date | Eligible for benchmark validation |
| `validated` | Content passed defined validation and is linked to test evidence and approval | Eligible for controlled release |
| `not_applicable_with_rationale` | Domain is genuinely not applicable to a defined scope, with a written reason and reviewer | Never use to hide an unresearched gap |

**Current overall status:** `in_progress` for inventory design; most scientific subdomains remain `not_started` or `in_progress`. Existing records are legacy inventory entries and must not inherit a higher status.

## 3. Twelve-domain coverage matrix

| ID | Knowledge domain | Required coverage units | Existing maize inventory contribution | Known gap / risk | Required evidence and reviewer | Initial priority |
|---|---|---|---|---|---|---|
| MZ-D01 | Crop identity, taxonomy, varieties and host range | *Zea mays* taxonomy; subspecies/groups where relevant; landraces, open-pollinated varieties, hybrids; seed and plant identity; host range of pests/pathogens | No dedicated crop identity or variety records | No canonical cultivar/variety model; no provenance for variety resistance claims | Taxonomic authorities, national variety catalogues, breeder/seed descriptors, peer-reviewed agronomy; maize breeder/agronomist | P1 |
| MZ-D02 | Infectious disease syndromes | Seed/seedling, root, crown, stalk, leaf, tassel, silk, ear, kernel and storage disease syndromes | 13 fungal, 3 bacterial, 2 viral records | Missing disease families; taxonomy errors; organ/view mismatch; no differential graph | CIMMYT, IITA, APS, national plant protection and diagnostic sources, peer-reviewed pathology; maize pathologist | P0 |
| MZ-D03 | Pathogen taxonomy and biology | Fungi, oomycetes, bacteria, viruses, phytoplasmas/mollicutes and other documented causal agents; accepted names, synonyms, strains/pathotypes where relevant | Partial pathogen names embedded in disease cards | MLN is a multi-virus syndrome; MSV/MLN agents incomplete; historical synonyms; no pathogen registry | EPPO, ICTV for viruses, MycoBank/Index Fungorum where applicable, NCBI taxonomy as supporting index, primary research; plant taxonomist/pathologist/virologist | P0 |
| MZ-D04 | Insect and arthropod pests and vectors | Species-level pest identity; egg/larva/nymph/adult; feeding injury; vector-host-pathogen links; natural enemies; seasonal ecology | 6 insect pest records plus 2 storage pests | Aphids are over-generalized; African stem-borer set incomplete; vector ecology weak; *Helicoverpa zea* geographic transfer risk | IITA, CABI, national agricultural research/extension, peer-reviewed entomology; maize entomologist | P0 |
| MZ-D05 | Nematodes and root-associated pests | Species or defensible species complex; life cycle; root symptoms; sampling depth/timing; extraction and identification | One genus-level *Pratylenchus* record | Single broad record; no regional species evidence; limited root differential | Nematology references, IITA/CGIAR, university diagnostic protocols and regional surveys; nematologist | P1 |
| MZ-D06 | Nutrient deficiencies, toxicities and interactions | N, P, K, S, Zn, Fe, Mg, Ca and other relevant nutrients; toxicities; antagonisms; soil pH and tissue context; growth-stage symptoms | No maize-specific records identified | Universal cards do not establish maize-specific symptom thresholds or differential logic | Soil fertility trials, calibrated soil/tissue methods, extension guides and peer-reviewed research; soil scientist/agronomist | P0 |
| MZ-D07 | Abiotic stress | Drought, heat, cold, waterlogging/flooding, salinity, compaction, wind, hail, light, pollutants and herbicide/chemical injury | No maize-specific records identified | No maize-specific stress records; abiotic symptoms can mimic infectious disease | Crop physiology trials, meteorological/agronomic studies, herbicide injury references, extension sources; crop physiologist/agronomist | P0 |
| MZ-D08 | Physiological and developmental disorders | Poor emergence, uneven stands, nutrient-related developmental effects, barrenness, poor pollination, silk/synchrony problems, kernel abortion, poor kernel set, lodging and maturation disorders | No dedicated records identified | Yield-limiting disorders may be misclassified as disease | Crop physiology and reproductive biology research, field trials, extension references; maize physiologist | P1 |
| MZ-D09 | Phenology, organs and susceptibility windows | Standard growth-stage ontology; emergence through vegetative stages, tasseling/silking, grain fill, maturity and storage; organ-specific vulnerability | Legacy stages: VE_V3, V4_V8, VT_R1, R2_R5, R6_STORAGE | Stage labels are coarse and inconsistent; missing explicit reproductive substages and stage definitions | Standard maize staging references (e.g. V/R staging), agronomy textbooks and trials; maize agronomist | P0 |
| MZ-D10 | Differential diagnosis and mixed conditions | Lookalike pairs/groups, positive and negative discriminators, symptom progression, mixed infections, pest-pathogen interactions, confidence limits | Discriminator strings exist; zero maize-origin graph edges | Existing traits are not validated; no explicit graph; missing abiotic/nutrient mimics | Comparative pathology/entomology/physiology studies and expert adjudication; multidisciplinary panel | P0 |
| MZ-D11 | Field scouting, sampling and laboratory confirmation | Sampling unit, number/position of plants, organ, stage, preservation, transport, microscopy/culture/ELISA/PCR/qPCR/toxin assays, test sensitivity/specificity and limitations | 29 lab-confirmation strings | Strings are not protocols; incorrect/mismatched targets; no sample chain or assay validation | Accredited diagnostic lab SOPs, validated assay papers, national reference labs; diagnostic laboratory scientist/pathologist | P0 |
| MZ-D12 | Prevention, management and stewardship | Resistant varieties; rotation; sanitation; planting date; seed health; biological/cultural control; registered chemical options; IPM; resistance stewardship; harvest/storage | Minimal or absent structured management content in maize manifest | No claim-level efficacy evidence; no jurisdiction/label model; unsafe risk of generic pesticide advice | IITA/CIMMYT/FAO/national extension, field trials, current Nigerian registrations/labels and resistance-management guidance; agronomist/IPM specialist | P0 |

Priorities indicate sequencing for the evidence program, not biological severity or prevalence.

## 4. Plant organ and lifecycle coverage matrix

Every condition record must identify the affected organ(s), the observable evidence, the stage window, and the sampling method. Do not force every condition into a leaf-image workflow.

| Organ / system | Required scope | Existing inventory signal | Gap to close |
|---|---|---|---|
| Seed / grain used for planting | Seed rot, seed-borne pathogens, viability, seedling emergence and seed health | No dedicated seed-health records | Seed testing, seed lot context, seedling disease differentials |
| Seedling / whorl | Damping-off, seedling blights, dead-heart symptoms, early virus/vector injury, herbicide injury | FAW and stem-borer records; limited early-stage disease | Add seedling disease and abiotic lookalikes; stage-specific scouting |
| Leaf blade / sheath | Foliar fungal/bacterial/viral symptoms, nutrient patterns, spray injury, drought/heat | NCLB, SCLB, GLS, rusts, MSV, MLN, Goss's/Stewart's wilt | Add downy mildews and other regionally sourced conditions; nutrient and abiotic mimics |
| Whorl / growing point | Whorl feeding, frass, dead heart, growing-point injury, emerging leaf distortion | FAW and stem-borer records | Species-specific pest signatures and non-insect differentials |
| Roots / rhizosphere | Root rots, nematodes, root pruning, waterlogging, compaction, nutrient constraints | Rootworm and lesion nematode records; Striga attachment | Root disease inventory, root sampling protocols, species-aware nematode coverage |
| Crown / lower stalk | Stalk rots, lodging, vascular discoloration, borer tunnels, waterlogging injury | Anthracnose, charcoal, bacterial stalk rot, stem borers | Add source-backed stalk disease differential and dissection protocol |
| Upper stalk / nodes / internodes | Stalk rots, insect tunneling, mechanical damage, lodging | Partial stalk rot and borer records | Separate causal agents and symptom patterns; record lodging context |
| Tassel / anthers | Tassel diseases, malformed tassels, flowering disruption | Head smut record partly relevant | Add reproductive-development differentials and pathogen evidence |
| Silk / ear entry | Ear-feeding pests, silk infection, pollination and fertilization failure | Corn earworm record | African ear-feeding pest inventory; silk timing and pollination differential |
| Ear / cob / husk | Ear rots, insect damage, cob disease, kernel infection, husk coverage | Four ear-rot records | Add pathogen distinctions, husk/ear symptom capture, sampling protocol |
| Kernel / grain | Mycotoxins, grain discoloration, kernel rots, insect damage, physical damage | Aflatoxin, ear rots | Separate visual infection from toxin presence; representative sampling and toxin assay |
| Post-harvest / storage | Moisture, temperature, storage fungi, insects, grain heating, damage and toxin risk | Maize weevil, larger grain borer, aflatoxin | Add storage condition metadata, safe sampling, storage ecology and regional management |

## 5. Phenology coverage matrix

Use a canonical stage ontology with source-defined stage semantics. Existing labels are retained as legacy aliases until mapped and reviewed.

| Stage group | Required stage coverage | Key diagnostic/management questions |
|---|---|---|
| Establishment | Planting, germination, VE and early seedling | Is emergence failure due to seed, soil, pathogen, moisture, temperature, depth or chemical injury? |
| Early vegetative | V1–V3 | Seedling disease, early virus/vector injury, whorl feeding, nutrient establishment |
| Mid vegetative | V4–V6 | Foliar disease onset, stem-borer injury, root development, nutrient demand |
| Late vegetative | V7–Vn, pre-tassel | Canopy disease progression, stalk integrity, drought/heat, nutrient status |
| Reproductive transition | VT, R1 | Tassel, silk emergence, pollination, vector activity, disease timing |
| Early grain fill | R2–R3 | Kernel development, ear rots, insect feeding, stress-related abortion |
| Mid/late grain fill | R4–R5 | Kernel fill, stalk integrity, ear disease, mycotoxin risk |
| Physiological maturity | R6 | Harvest readiness, kernel moisture, disease and storage risk |
| Post-harvest | Drying, transport, storage | Storage insects, fungal growth, mycotoxins, moisture/temperature management |

Do not assume a symptom can only occur in one stage. Each record must distinguish observed occurrence from experimentally established susceptibility windows.

## 6. Nigeria and African geographic evidence matrix

Geography must be attached to claims, not inferred from a country label or from a model's general knowledge.

### 6.1 Geographic strata to investigate

The initial evidence collection should stratify Nigeria by agroecological context, then add wider African comparator regions where relevant. The following are **research strata**, not assertions of exact administrative boundaries or pest distribution:

| Research stratum | Evidence questions |
|---|---|
| Sudan savanna / drier northern production systems | Which maize diseases, insect pests, Striga species, drought/heat stresses, and storage risks are documented? What is seasonal and what is site-specific? |
| Northern Guinea savanna | What is documented for stem borers, FAW, MSV/vector systems, Striga, foliar diseases, soil fertility and moisture stress? |
| Southern Guinea savanna / transition systems | How do rainfall, planting windows, disease pressure, pest complexes and storage practices vary? |
| Derived savanna / forest–savanna transition | Which foliar/stalk/ear diseases, insect pests, soil constraints and mixed cropping systems are evidenced? |
| Humid forest / rainforest production systems | What is documented for ear rots, foliar diseases, high humidity, storage fungi, stem/ear borers and nutrient/soil constraints? |
| Jos Plateau / highland and other cooler highland systems | Which temperature-linked disease/pest patterns and crop phenology effects are actually documented? |
| Wider West and Central Africa | Which taxa and management claims are transferable, and which depend on country, altitude, season or production system? |
| East and Southern Africa | Use as comparator evidence for MLN, maize streak, downy mildews and other regionally documented conditions; do not transfer occurrence to Nigeria without local evidence. |

For every geographic claim, record at least:
- Country, first-level administrative area where supported, coordinates or survey area where published, and agroecological descriptor.
- Observation date/season and study period.
- Production system, cultivar/hybrid if known, crop stage and sampling method.
- Whether the source establishes presence, absence, prevalence, incidence, severity, outbreak, or experimental susceptibility.
- Source design and limitations (survey, diagnostic submission, field trial, controlled inoculation, extension report).
- Whether the evidence supports Nigeria-wide, state-level, zone-level or only site-level conclusions.

### 6.2 Geographic evidence status

| Geographic scope | Current status | Required work |
|---|---|---|
| Nigeria national | `in_progress` | Assemble authoritative national and peer-reviewed inventory; do not extrapolate from single sites |
| Nigeria agroecological strata | `not_started` | Build zone-by-condition matrix with dated local evidence |
| State/site level | `not_started` | Capture exact survey locations and dates from source papers/reports |
| West/Central Africa | `in_progress` | Extract IITA/CGIAR and national research evidence; annotate transfer limits |
| East Africa | `in_progress` for MLN comparator research only | Use for syndrome/vector/pathogen understanding; no automatic Nigeria distribution inference |
| Southern Africa | `not_started` | Source condition-specific comparator evidence where relevant |
| Global | `in_progress` | Use global references for taxonomy and biology; retain geographic caveats |

## 7. Record-level coverage contract

Every proposed knowledge card or knowledge graph edge must include:

1. Stable record ID and record type (organism, disease/syndrome, pest, disorder, nutrient condition, test, management intervention, growth stage, variety).
2. Accepted scientific name and taxonomic authority where the record is biological; synonyms and historical names kept separately.
3. Claim-level source mapping: source identifier, exact supported claim, page/section/table/figure, publication date, access date, and persistent identifier/URL/DOI.
4. Geographic scope and transferability limitations.
5. Host/variety and crop-stage scope where known.
6. Affected organs and symptom descriptors with observed versus experimentally induced evidence distinguished.
7. Positive and negative discriminators, including known overlaps and mixed-condition risks.
8. Sampling and test method, target, specimen, assay limitations and confirmation threshold only when source-supported.
9. Management claim, evidence type, jurisdiction, registration/label dependency, resistance stewardship and safety constraints.
10. Evidence status, reviewer role, review timestamp, content version and content hash.
11. Uncertainty, conflicting evidence, missing data and explicit abstention/referral conditions.

**Source quality is claim-specific.** A source may support taxonomy but not prevalence; symptoms but not management efficacy; or laboratory detection but not field sensitivity. Store those claims separately.

## 8. Differential diagnosis and graph coverage plan

MZ-01 found zero graph edges originating from maize records. Build a source-backed graph only after pairwise evidence is collected.

Required relationship types:
- `confusable_with`: similar symptom appearance but distinct cause.
- `mimics_deficiency`: condition that can resemble a nutrient deficiency.
- `mimics_abiotic_stress`: condition that can resemble abiotic injury.
- `co_occurs_with`: documented co-infection or co-occurrence; include context and source.
- `caused_by`: disease/syndrome to causal agent; allow multiple agents where appropriate.
- `vectored_by`: pathogen to vector, with vector competence evidence.
- `affects_organ`: condition to organ.
- `susceptible_at_stage`: condition to stage, with evidence type.
- `confirmed_by`: condition to diagnostic assay, with specimen and assay limitations.
- `managed_by`: condition to intervention, with jurisdiction and evidence.

Every edge needs its own rationale and source references. Do not create an edge merely because two cards share a symptom word.

Initial differential clusters to investigate (not pre-validated):
- NCLB vs GLS vs SCLB vs other leaf blights/leaf spots.
- Common rust vs southern rust vs other pustule-producing conditions.
- MSV vs nutrient streaking, herbicide injury and other viral syndromes.
- MLN vs other virus complexes, severe foliar disease and abiotic stress.
- Bacterial wilt/stalk rot vs fungal stalk rots and abiotic lodging.
- FAW vs African stem/ear borers and other whorl-feeding larvae.
- Striga injury vs nutrient deficiency, drought and poor soil fertility.
- Root nematode injury vs root disease, compaction and waterlogging.
- Ear rots vs insect damage, storage molds and non-infectious kernel discoloration.
- Aflatoxin contamination vs visible mold: toxin presence cannot be established by visual appearance alone.

## 9. MZ-02 evidence collection backlog

| Work item | Output | Acceptance condition | Status |
|---|---|---|---|
| MZ-02.1 | Canonical maize organ and stage vocabulary | Every stage and organ has definition, synonym mapping and source | `in_progress` |
| MZ-02.2 | 12-domain condition inventory | Each domain has named condition families and documented gaps | `in_progress` |
| MZ-02.3 | African pest/pathogen discovery register | Candidate taxa have accepted name, source, geography and evidence type | `not_started` |
| MZ-02.4 | Nigeria geographic evidence register | Every occurrence claim has location, time, source design and limits | `not_started` |
| MZ-02.5 | Nutrient/abiotic/physiological gap register | Maize-specific conditions and their differentials identified | `not_started` |
| MZ-02.6 | Sampling and lab method register | Every test links target, specimen, method, controls, limits and source | `not_started` |
| MZ-02.7 | Differential-pair backlog | Candidate pairs have evidence plan and reviewer assignment | `in_progress` |
| MZ-02.8 | Expert-review roster and scope | Named qualified reviewers, competence domain, independence and decisions recorded | `not_started` |
| MZ-02.9 | Coverage acceptance report | Domain × organ × stage × geography gaps quantified with caveats | `not_started` |

## 10. MZ-02 exit criteria

MZ-02 is complete only when:

- Each of the 12 domains has an explicit condition inventory or a justified not-applicable rationale.
- Each record is mapped to organ(s), stage(s), geographic evidence and relevant variety/host scope.
- Nigerian and African occurrence claims are separated from global biological references.
- Major African pest/pathogen candidate lists have been checked against authoritative sources.
- Nutrient, abiotic and physiological disorder inventories include differential and sampling requirements.
- Every known legacy defect from MZ-01 has an assigned correction task and source requirement.
- Differential clusters are prioritized and have an expert-review plan.
- All gaps are visible; none are silently treated as absent.
- No content is promoted without source and review gates.

## 11. Safety and diagnostic abstention requirements

GAIA must be allowed to return `insufficient_evidence` or `needs_field_or_lab_confirmation`.

At minimum, abstain or request more evidence when:
- Image quality or view coverage is inadequate.
- The affected organ or growth stage is unknown and changes the differential.
- Several conditions share the visible symptom and no discriminating evidence is present.
- A pathogen is suspected but only nonspecific symptoms are visible.
- A mixed infection or pest-pathogen interaction is plausible.
- Laboratory confirmation is required for the decision or claim.
- The proposed treatment depends on local registration, label, resistance status or a threshold not verified for that jurisdiction.
- The model's candidate ranking is based on incomplete or unreviewed knowledge.

A retrieval score is not a calibrated probability. Do not show "99% confidence" unless independently adjudicated, representative, geographically stratified holdout testing demonstrates calibration and class-wise performance for the relevant deployment population.

## 12. MZ-02 disposition

**Coverage framework:** created.  
**Current 29-record inventory mapped at domain level:** yes, as partial contributions only.  
**Scientific completeness:** not established.  
**Nigeria agroecological occurrence matrix:** not yet populated with sourced condition-level records.  
**Expert review:** not yet performed.  
**New knowledge cards or graph edges:** none created by this document.  
**Production database changes:** none.

### Next execution step — MZ-03: source-backed discovery register

Populate the candidate-condition register from authoritative sources, beginning with African maize evidence and then using global references for taxonomy and biology. Each candidate must be traceable to exact source claims before it becomes a GAIA knowledge record.

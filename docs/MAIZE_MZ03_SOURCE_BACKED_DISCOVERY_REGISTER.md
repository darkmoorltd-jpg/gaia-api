# MZ-03 — Maize Source-Backed Discovery Register (Initial Release)

**Repository:** `darkmoorltd-jpg/gaia-api`  
**Crop:** Maize — `Zea mays`  
**Phase:** L4 Phase 1 / Anchor crop 1  
**Status:** Initial source-backed discovery; not a completed global inventory or validated knowledge base.  
**Source review date:** 2026-12-31  
**Production impact:** None. No database records, embeddings, graph edges, or application code were changed.

## 1. Purpose and rules

MZ-03 begins the evidence collection required by MZ-02. It identifies candidate conditions, organisms, vectors and agronomic constraints supported by published or institutional sources, and records the limits of those sources.

This register is a **discovery backlog**, not a list of conditions currently present in every Nigerian state. A source documenting a pest or pathogen in Africa, or even in Nigeria decades ago, does not establish current prevalence, current distribution, or present-day outbreak status.

### Evidence labels used here

- **Documented in Nigeria:** a cited source explicitly reports Nigerian observation, survey or research. Date and location limitations remain attached.
- **Documented in Africa (outside Nigeria or regional):** evidence supports an African occurrence or research history, but not Nigerian presence.
- **Biological/taxonomic reference:** supports identity or biology, not necessarily local occurrence.
- **Candidate — verify locally:** credible discovery lead requiring additional country/site evidence.
- **Historical report — current status unknown:** source documents past occurrence; do not infer current presence or absence.

No candidate in this document is promoted to `sourced`, `expert_reviewed` or `validated` in the production knowledge base. The register records sources and the claims they appear to support so curators can perform claim-level review.

## 2. High-value source register

| Source ID | Reference | Source type / date | Claims it can support | Limitations |
|---|---|---|---|---|
| SRC-MZ-001 | Bandyopadhyay et al., “Identifying and managing plant health risks for key African crops: maize”, Burleigh Dodds Science Publishing, 2019. DOI: 10.19103/AS.2018.0043.08. [Chapter PDF](https://biblio.iita.org/documents/S19InbkBandyopadhayIdentifyingNothomNodev.pdf-1fde33c8ecd7cc5f02e36a37054b3915.pdf) | Institutional/scientific synthesis drawing on IITA and national programme research | African maize pathogen and pest discovery; Cameroon multi-zone diagnostic survey; West/Central African borer ecology; Nigerian downy mildew historical episode; post-harvest and mycotoxin context | Synthesis is not a current surveillance database. Survey examples are largely historical and geographically specific. |
| SRC-MZ-002 | CIMMYT, “MLN Overview”. [Web page](https://mln.cimmyt.org/mln-overview/) | Institutional disease reference | MLN syndrome is typically synergistic co-infection of MCMV and a cereal Potyvirus; examples include SCMV/MDMV; broad vector groups | Does not establish MLN occurrence in Nigeria. Specific virus pair varies by region. |
| SRC-MZ-003 | CIMMYT, “Understanding and preventing seed transmission of MLN in Africa”. [Web page](https://mln.cimmyt.org/understanding-and-preventing-seed-transmission-of-maize-lethal-necrosis-mln-in-africa/) | Institutional project/research summary | East African MLN co-infection; SCMV as major potyvirus in East Africa; movement via vectors and seed contamination | Explicitly notes uncertainty in seed transmission epidemiology; East African findings must not be generalized to Nigeria. |
| SRC-MZ-004 | EPPO Global Database, *Exserohilum turcicum*, code SETOTU. [Taxon record](https://gd.eppo.int/taxon/SETOTU) | Taxonomic/plant health database | Preferred name, authority, synonyms and EPPO code | EPPO is a nomenclatural/plant-health reference, not a Nigerian occurrence survey. |
| SRC-MZ-005 | EPPO Global Database, *Stenocarpella maydis*, code DIPDMA. [Datasheet](https://gd.eppo.int/taxon/DIPDMA/datasheet) | Taxonomic/plant health datasheet | Preferred name, synonyms, host and lifecycle information | Does not validate the legacy GAIA laboratory-confirmation string or local distribution. |
| SRC-MZ-006 | EFSA Panel on Plant Health, 2022, “Pest categorisation of Stenocarpella maydis”, DOI: 10.2903/j.efsa.2022.7626. [Open article](https://pmc.ncbi.nlm.nih.gov/articles/PMC9685344/) | Peer-reviewed risk assessment | Taxonomic identity and disease syndromes associated with *S. maydis*; global distribution assessment | EU pest categorisation; not a Nigeria-specific epidemiological study. |
| SRC-MZ-007 | Mesfin et al., 1992, “Studies of Maize Streak Virus Isolates from Grass and Cereal Hosts in Nigeria”, Plant Disease 76:789–795, DOI: 10.1094/PD-76-0789. [APS record](https://www.apsnet.org/publications/PlantDisease/BackIssues/Documents/1992Abstracts/PD_76_789.htm) | Peer-reviewed Nigerian virology study | MSV isolates from Nigerian maize, cereals and grasses; symptom/transmission/host-range variation; *Cicadulina storeyi* transmission in the study | Historical isolate collection; vector and isolate findings must not be treated as a current national species inventory. |
| SRC-MZ-008 | “Biology of Cicadulina leafhoppers and epidemiology of maize streak virus disease in West Africa”, 1999. [Article record](https://www.tandfonline.com/doi/abs/10.1080/02571862.1999.10634845) | Peer-reviewed regional epidemiology | Nigerian Cicadulina biology, seasonal population patterns, *C. mbila* as predominant vector in the reported work, grass reservoir caveats | Historical research; species ecology and current distributions require re-survey. |
| SRC-MZ-009 | Aliyu et al., 2021, “Understanding nutrient imbalances in maize ... in the Maize belt of Nigeria”, Scientific Reports 11:16018. [Article](https://www.nature.com/articles/s41598-021-95172-7) | Peer-reviewed Nigerian nutrient omission/DRIS study | Nutrient imbalance and yield response in study environments; ear-leaf analysis; N/P omission effects and interactions involving K, Mg, Ca, Cu, S and Zn | Does not provide universal visual deficiency signatures or one fertilizer prescription for all Nigeria. |
| SRC-MZ-010 | Aliyu et al., 2022, “Maize nutrient yield response and requirement in the maize belt of Nigeria”, Environmental Research Letters 17 064025, DOI: 10.1088/1748-9326/ac5bb1. [Article](https://iopscience.iop.org/article/10.1088/1748-9326/ac5bb1) | Peer-reviewed Nigerian multi-trial nutrient response research | Site/management-zone variation and the need for site-specific nutrient recommendations | Trial response and nutrient rates cannot be converted directly into image diagnosis or generalized fertilizer advice. |
| SRC-MZ-011 | Nigeria National Farmers' Help Line / NAERLS, maize variety agronomic pages. [Portal](https://nfhl.naerls.gov.ng/) | National extension information | Variety-linked agronomic and deficiency symptom descriptions; local extension leads | Must capture exact variety page/version and verify recommendations against trials and current extension guidance. |
| SRC-MZ-012 | USAID, “Insect Pests of Maize: A guide for field identification”. [PDF](https://pdf.usaid.gov/pdf_docs/PNAAX152.pdf) | Field identification guide | MSV leafhopper vector and field symptom descriptions | Older guide; taxonomic names, current distribution and control guidance require updating. |
| SRC-MZ-013 | IITA, “Integrated Management of Maize Pests”, historical project material. [PDF](https://biblio.iita.org/documents/U99SerIitaIntegratedNothomNodev.pdf-bb564301babaa14d956c6a2980bf5a42.pdf) | Institutional historical research | West/Central African stem/ear borer discovery leads | Historical; not a current prevalence or distribution source. |
| SRC-MZ-014 | IITA, “Screening and breeding maize for resistance to Sesamia calamistis and Eldana saccharina”. [PDF](https://biblio.iita.org/documents/S89ProcBosquereprezNothomNodev.PDF-cf6ceefc31526f06c52c1efdaea95766.pdf) | Institutional research proceedings | African stem borer candidate species and host/plant-stage damage context | Older proceedings; use as discovery lead and retrieve cited primary studies before detailed claims. |

## 3. Candidate condition and organism register

The table below is deliberately conservative. “Candidate” means the record deserves a structured investigation; it does not mean it is currently present in a given Nigerian location.

| Candidate ID | Candidate / accepted name to verify | Type | Evidence and geography | Current GAIA coverage | Required follow-up |
|---|---|---|---|---|---|
| MZ-C-001 | Northern corn leaf blight — *Exserohilum turcicum* | Fungal disease | SRC-MZ-001 lists it among IITA maize pathogens; SRC-MZ-004 establishes EPPO preferred name and code SETOTU | Existing `nclb`; EPPO code in legacy manifest is mismatched | Correct code only through reviewed migration; source organ/stage/diagnostic claims separately; find Nigerian zone-specific surveys |
| MZ-C-002 | Southern corn leaf blight — *Bipolaris maydis* (legacy synonym *Cochliobolus heterostrophus*) | Fungal disease | SRC-MZ-001 lists *B. maydis* in IITA maize research; NCBI taxonomy record supports current name/synonym relationship: [NCBI Taxonomy](https://www.ncbi.nlm.nih.gov/Taxonomy/Browser/wwwtax.cgi?id=5016) | Existing `sclb` uses legacy name/code | Taxonomy review; confirm EPPO code and source-supported regional distribution; do not overwrite without reviewer |
| MZ-C-003 | Gray leaf spot — *Cercospora zeae-maydis* (species complex/taxonomic scope to verify) | Fungal disease | SRC-MZ-001 lists it; reports a historical Cameroon Western Highlands epidemic in the 1990s | Existing `gls` | Clarify pathogen taxonomy/species complex and obtain Nigerian occurrence evidence |
| MZ-C-004 | Common rust — *Puccinia sorghi* | Fungal disease | SRC-MZ-001 lists it; historical Cameroon surveys reported yield associations | Existing `common_rust` | Accepted-name/code audit; Nigerian regional survey and rust differential sources |
| MZ-C-005 | Southern rust — *Puccinia polysora* | Fungal disease | Candidate in current GAIA manifest; not sufficiently supported by the sources assembled in this release | Existing `southern_rust` | Obtain authoritative taxonomy, African/Nigerian occurrence and diagnostic evidence before promotion |
| MZ-C-006 | Physoderma brown spot — *Physoderma maydis* | Fungal-like/oomycete-related disease; taxonomy classification to verify | SRC-MZ-001 lists *P. maydis* among pathogens considered in IITA maize health work and discusses survey associations in Cameroon | No dedicated record found in 29-card maize manifest | Verify current taxonomy, symptoms, disease biology, and Nigerian occurrence; classify correctly rather than assuming fungal category |
| MZ-C-007 | Maize downy mildew — *Peronosclerospora sorghi*; historical maize-specific phenotype tentatively named *P. zeae* in source | Oomycete disease | SRC-MZ-001 pp. 178–182 describes southern Nigerian historical episode: localized Ondo/Osun in 1980s, spread to seven southern/central states by 1995, and source reports it could no longer be found in affected states by 2015 | No dedicated maize downy mildew record in current 29-card list | Critical: record as **historical report — current status unknown**. Recheck current Nigerian surveillance and resolve historical taxonomic uncertainty. Never imply current endemic presence from this chapter alone. |
| MZ-C-008 | *Rhizoctonia solani* maize sheath/root disease syndromes | Fungal disease complex | SRC-MZ-001 lists *R. solani* and discusses Rhizoctonia sheath blight in Cameroon surveys | No dedicated maize card found | Determine disease syndrome, anastomosis group/pathotype relevance, organ symptoms and Nigerian records |
| MZ-C-009 | *Stenocarpella macrospora* | Fungal disease | SRC-MZ-001 lists it and reports historical Cameroon maize disease survey findings | Existing `ear_rot_diplodia` is *S. maydis*, not *S. macrospora* | Keep species distinct; establish symptom and taxonomic separation; do not merge into Diplodia ear rot |
| MZ-C-010 | Fusarium ear/stalk disease complex — including *Fusarium verticillioides* | Fungal disease / mycotoxin association | SRC-MZ-001 lists *F. verticillioides* and interactions with maize pests | Existing `ear_rot_fusarium` | Separate disease syndrome, organism detection, fumonisin risk and toxin assay claims |
| MZ-C-011 | Aspergillus ear/grain infection — *Aspergillus flavus* and other *Aspergillus* spp. | Fungal disease / mycotoxin association | SRC-MZ-001 lists *A. flavus* and other *Aspergillus* spp. and covers mycotoxin context | Existing `ear_rot_aspergillus`, `aflatoxin_storage` | Separate visible fungal symptoms, pathogen identity, aflatoxin concentration, sampling and food/feed standards |
| MZ-C-012 | *Stenocarpella maydis* (Diplodia/white ear rot and stalk rot syndromes) | Fungal disease | SRC-MZ-005 and SRC-MZ-006 support accepted name, synonyms, host and biology | Existing `ear_rot_diplodia`; legacy lab confirmation string is inconsistent | Correct taxonomy and assay target only after diagnostic lab review; distinguish from *S. macrospora* |
| MZ-C-013 | Maize streak virus (MSV) | Viral disease | SRC-MZ-007 documents Nigerian isolates and biological variation; SRC-MZ-008 documents Nigerian vector ecology | Existing `msv` has null causal agent | Add virus taxon and vector relationship as separately sourced records; include isolate/strain variability; verify current regional status |
| MZ-C-014 | Maize lethal necrosis (MLN) syndrome — MCMV + cereal Potyvirus | Viral disease syndrome | SRC-MZ-002/003 support co-infection mechanism and East African context | Existing `mln` has null causal agent and lab string naming MCMV + WCMV | Model as syndrome with multiple causal-agent links. Do not hardcode SCMV as universal partner; do not infer Nigerian presence absent national surveillance |
| MZ-C-015 | Fall armyworm — *Spodoptera frugiperda* | Insect pest | SRC-MZ-001 identifies it as an invasive African maize pest and points to separate chapter coverage | Existing `faw` | Link to authoritative diagnostic/lifecycle sources and Nigeria-specific monitoring; add larval stage and whorl/ear injury differentials |
| MZ-C-016 | African maize stalk borer — *Busseola fusca* | Insect pest | SRC-MZ-001 identifies it in IITA research and describes region/altitude variation in African surveys; SRC-MZ-014 supports African pest relevance | Existing `stalk_borer` | Species-specific record; distinguish West African savanna/forest patterns from East/Southern African cooler/highland patterns |
| MZ-C-017 | Pink stalk borer — *Sesamia calamistis* | Insect pest | SRC-MZ-001/013/014 support West and Central African research and crop damage context | No dedicated species card; current `stalk_borer` may not represent it | Create distinct candidate after source extraction; capture region, crop stage, larval signs and differential with *B. fusca* |
| MZ-C-018 | African sugarcane borer — *Eldana saccharina* | Insect pest | SRC-MZ-001/013/014 list it as an African maize pest; regional significance varies | No dedicated species card; current generic borer records incomplete | Add distinct species record with maize-host evidence and geographic scope; avoid inferring sugarcane-pest status equals maize prevalence |
| MZ-C-019 | Spotted stem borer — *Chilo partellus* | Insect pest | SRC-MZ-001 and SRC-MZ-014 describe African distribution differences; older source identifies introduction into East Africa | Existing `chilo_borer` | Keep geography explicit; do not treat East African introduction history as proof of Nigeria presence |
| MZ-C-020 | Cob/ear borer — *Mussidia nigrivenella* | Insect pest | SRC-MZ-001/013 describe it as an African maize ear pest | No dedicated record found | Add candidate with ear-stage biology and regional records; distinguish from other ear borers |
| MZ-C-021 | False codling moth — *Cryptophlebia leucotreta* | Insect pest | SRC-MZ-001 lists it among maize insect pests and describes attack at/after tasseling in cited context | No dedicated record found | Verify maize-host importance, local distribution and correct current accepted taxon name |
| MZ-C-022 | Maize leafhopper vector complex — *Cicadulina* spp., including *C. mbila*, *C. triangula*, *C. storeyi* in specific studies | Virus vector | SRC-MZ-007/008 document Nigerian MSV transmission research; SRC-MZ-012 describes leafhopper vector role | Existing `aphids` record is not a vector substitute; no Cicadulina-specific card | Split species and vector competence evidence; avoid treating all Cicadulina species as equally competent |
| MZ-C-023 | Larger grain borer — *Prostephanus truncatus* | Storage pest | SRC-MZ-001 lists it among post-harvest pests | Existing `lgb` | Add storage ecology, identification, sampling and management sources; separate field and storage occurrence |
| MZ-C-024 | Maize weevil — *Sitophilus zeamais* | Storage pest | SRC-MZ-001 lists it; post-harvest pest context | Existing `storage_weevils` | Record species-specific identification and grain/storage context; distinguish from other Sitophilus spp. |
| MZ-C-025 | Nutrient imbalance / deficiency syndromes | Nutritional disorder | SRC-MZ-009 and SRC-MZ-010 provide Nigerian maize belt trial evidence; SRC-MZ-011 offers variety-specific extension symptoms | No maize-specific nutrient cards in legacy maize manifest | Build nutrient records from tissue/soil evidence and stage/organ patterns; visuals alone cannot establish nutrient diagnosis |
| MZ-C-026 | N/P/K/S/Zn/Mg/Ca/Cu/Mn/B nutrition interactions | Nutritional disorder | SRC-MZ-009/010 and the Northern Nigerian savanna thesis source [CND thesis chapter](https://lirias.kuleuven.be/retrieve/ac3fe5eb-de85-4762-9977-aa7d9b51f556) document nutrient response/imbalance research | No maize-specific nutrient cards | Model interactions and management-zone differences; don't convert research rates into universal recommendations |
| MZ-C-027 | *Striga hermonthica* parasitism | Parasitic weed | Current GAIA manifest contains `striga`; SRC-MZ-001 identifies Striga as a major part of IITA maize research | Existing `striga` | Source host attachment, emergence timing, underground damage, regional occurrence and nutrient/drought differential |
| MZ-C-028 | Plant-parasitic nematodes | Nematode | Current manifest has genus-level *Pratylenchus* record; MZ-02 identifies broader nematode gap | Existing `nematodes_lesion` only | Discover species and complexes from Nigerian diagnostic surveys; do not populate generic nematode cards without taxonomic and sampling support |

## 4. Key findings that change the coverage plan

### 4.1 Downy mildew is a historical Nigerian case, not an assumed current diagnosis

The 2019 IITA-authored chapter documents a serious southern Nigerian maize downy mildew episode, describes spread to seven states by 1995, and states that by 2015 the disease could no longer be found in the affected states. It also describes uncertainty around the identity of a maize-specific phenotype, tentatively named *Peronosclerospora zeae*.

**GAIA action:** retain this as a historical surveillance and taxonomy research lead. Do not label maize downy mildew as currently present in Nigeria without newer surveillance or diagnostic evidence.

### 4.2 MLN must be represented as a multi-agent syndrome

CIMMYT describes MLN as a synergistic infection involving MCMV plus a cereal Potyvirus. SCMV is described as the major potyvirus in East Africa, not a universal partner in all places.

**GAIA action:** create separate virus entities and a syndrome entity with evidence-backed `caused_by` links. Keep geographic and temporal scope on each relationship. Nigeria-specific presence requires independent evidence.

### 4.3 MSV needs pathogen–vector–host ecology, not a single leaf symptom card

Nigerian research documents variation among MSV isolates from maize and grasses, and variation in transmission to maize. Historical West African work identifies *Cicadulina* species and seasonal vector ecology, while cautioning that not every streak virus found in grasses is readily transmissible to maize.

**GAIA action:** represent virus isolates/strain concepts, vector species and host plants separately. Avoid generic “aphids transmit MSV” assumptions.

### 4.4 African stem borers need species-level records

IITA sources identify *Busseola fusca*, *Sesamia calamistis*, *Eldana saccharina*, *Chilo partellus* and *Mussidia nigrivenella* as important African maize pest discovery leads. Their importance varies by region, elevation, cropping system and season.

**GAIA action:** split the current generic borer concepts into species-level records only after exact source claims and current taxonomy are reviewed. Do not infer Nigerian presence from a regional Africa-wide mention.

### 4.5 Nigerian nutrient diagnosis is not a simple photo-classification task

Peer-reviewed Nigerian trials show nutrient imbalance and response vary across management zones and depend on soil and crop context. Ear-leaf tissue analysis and soil measurements are central to the cited work.

**GAIA action:** use images to identify visible symptom patterns and request context, but do not claim definitive N/P/K or micronutrient diagnosis from leaf colour alone. For consequential fertilizer decisions, ask for soil/tissue analysis or qualify the result.

## 5. Taxonomy and nomenclature correction queue

| Legacy item | Issue | Safe disposition |
|---|---|---|
| `nclb` | Legacy EPPO code `EXERO` conflicts with EPPO record for *Exserohilum turcicum* (`SETOTU`) | Correction candidate; requires reviewer approval |
| `sclb` | Legacy causal name *Cochliobolus heterostrophus* is a synonym in modern taxonomy sources; current name *Bipolaris maydis* | Preserve legacy synonym; add accepted-name mapping after taxonomic review |
| `ear_rot_diplodia` | Current agent *Stenocarpella maydis* is distinct from *S. macrospora*; legacy lab-confirmation text reportedly names *Diplodia macrospora* | Do not conflate species; lab-confirmation protocol requires diagnostic lab review |
| `mln` | Syndrome has multiple virus agents; legacy lab string is too narrowly specified | Replace model with syndrome + agent entities only after source and reviewer sign-off |
| `msv` | Causal agent missing in legacy field | Link to virus taxon record with current ICTV/taxonomy evidence |
| `aphids` | Generic plural record lacks species identity and vector role | Split into species-level pest/vector records with crop and virus-specific competence evidence |
| `stalk_borer` | Generic record risks collapsing multiple African species | Retain legacy alias; add distinct species records with geography |
| `southern_rust` | Current candidate has not yet been sourced in this release | Do not promote until authoritative taxonomy and regional evidence are collected |

Taxonomic sources should be selected by organism group (e.g. ICTV for virus taxonomy; specialist fungal nomenclature sources for fungi; authoritative insect taxonomic catalogues for arthropods). EPPO codes are identifiers, not substitutes for taxonomic authority.

## 6. Nigeria geography: what can and cannot be claimed from this release

| Geographic claim | Evidence in this release | Safe conclusion |
|---|---|---|
| Nigeria MSV occurrence | Nigerian isolate study and historical vector ecology | MSV has been scientifically documented in Nigeria in the cited historical research; current state-by-state status is not established here |
| Nigeria maize downy mildew | IITA chapter documents historical southern/central Nigerian epidemic and later disappearance from affected states by 2015 | Historical occurrence is documented; current status requires newer surveillance |
| Nigeria maize nutrient constraints | Peer-reviewed trials in the Nigerian maize belt and northern savanna research | Nutrient imbalance is documented in study populations; no universal nutrient diagnosis or fertilizer rate follows |
| African stem borer species | IITA regional synthesis and research proceedings | Strong discovery leads for African maize pest ecology; each species' Nigerian distribution still needs direct evidence |
| Nigeria MLN | East African CIMMYT material only in this release | No Nigerian occurrence claim can be made from these sources |
| Nigeria NCLB/SCLB/GLS/rusts | African research synthesis supports some regional work, but current Nigerian state-level evidence is not collated here | Candidate diseases require Nigerian survey/diagnostic source extraction |

## 7. Required next evidence collection

| Work item | Required output | Acceptance condition | Status |
|---|---|---|---|
| MZ-03.1 | Full extraction of IITA maize chapter | Every candidate claim has page number, geography, date, source type and caveat | `in_progress` |
| MZ-03.2 | Nigerian plant disease survey register | State/site, crop stage, season/year, diagnostic method and organism identification captured | `not_started` |
| MZ-03.3 | African pest taxonomy and distribution register | Species-level accepted name, synonyms, country evidence and regional ecology | `in_progress` |
| MZ-03.4 | Nigerian MSV/vector source pack | Virus taxonomy, isolate variability, vector competence, host range and seasonal ecology reviewed | `in_progress` |
| MZ-03.5 | MLN evidence and surveillance review | Nigeria presence/absence claims checked against national plant protection and diagnostic sources | `not_started` |
| MZ-03.6 | Nutrient/abiotic research extraction | Trial sites, soils, management zones, varieties, tissue/soil methods and limitations captured | `in_progress` |
| MZ-03.7 | Fungal/oomycete taxonomy audit | Accepted names, synonyms, EPPO/other authority identifiers and species complexes resolved | `in_progress` |
| MZ-03.8 | Expert review assignments | Pathologist, virologist, entomologist, nematologist, soil scientist and diagnostic lab reviewer identified | `not_started` |

## 8. MZ-03 exit criteria

This initial register is not the exit state. MZ-03 is complete only when:
- Source extraction includes exact page/section/figure and claim mapping for all candidate records.
- Candidate organisms have accepted names and synonyms verified with group-appropriate taxonomic authorities.
- Nigeria occurrence claims are supported by Nigerian evidence, with date and location.
- Historical reports are distinguished from current surveillance.
- Regional African findings are not silently generalized to Nigeria.
- Each condition has organ, stage, diagnostic, differential and sampling evidence or explicit gaps.
- Management claims are independently sourced and jurisdiction checked.
- A qualified reviewer signs off before records are promoted.

## 9. Disposition

**Initial source-backed candidate register:** created.  
**Current 29 legacy maize records:** not modified.  
**New GAIA knowledge cards:** none created.  
**Graph edges:** none created.  
**Production schema/data:** untouched.  
**Scientific completeness:** not established.  
**Expert validation:** pending.

### Next step — MZ-04: Nigerian and African evidence extraction

MZ-04 should extract the full IITA maize chapter and primary studies into a normalized source/claim table, then add newer Nigerian surveillance and diagnostic evidence. Prioritize MSV/vector ecology, African stem borers, foliar disease taxonomy, downy mildew historical status, and site-specific nutrient constraints.

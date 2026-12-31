# MZ-04 — Nigerian and African Maize Evidence Extraction (Initial Claim Register)

**Repository:** `darkmoorltd-jpg/gaia-api`  
**Crop:** Maize — `Zea mays`  
**Phase:** L4 Phase 1 / Anchor crop 1  
**Status:** Initial extraction of directly inspectable source claims; further primary-study and expert review required.  
**Review date:** 2026-12-31  
**Production impact:** None. This is a research artifact only. No knowledge cards, graph edges, embeddings, schema, or application code were changed.

## 1. Purpose and extraction standard

MZ-04 converts the MZ-03 discovery leads into a claim-level evidence register. Each claim records:
- The exact source and publication date.
- The study geography and time window, where stated.
- The sampled population/design or evidence type.
- What the source supports.
- What it does **not** support.
- The safe GAIA interpretation and required next action.

A source mention is not automatically an occurrence record. A field survey is not automatically representative of a state or country. A sample of symptomatic plants cannot be used as a population prevalence denominator. A historical report cannot establish current distribution. Experimental infestation does not establish natural field prevalence.

### Evidence grades used in this document

| Grade | Meaning | Permitted use |
|---|---|---|
| E1 — Direct Nigerian field evidence | Field survey or field study in a named Nigerian site/time | Location- and time-bounded occurrence or field ecology claim |
| E2 — Nigerian experimental evidence | Trial, inoculation, nutrient omission, or artificial infestation in Nigeria | Experimental response only; do not infer natural prevalence |
| E3 — Nigerian historical evidence | Older Nigerian field or laboratory report | Historical occurrence and research lead; current status unknown |
| E4 — African regional evidence | Field research or synthesis from another African country/region | African discovery lead; not Nigerian occurrence |
| E5 — Taxonomic/reference evidence | Taxonomic database or biology reference | Identity, nomenclature or general biology; not local occurrence |
| E6 — Secondary synthesis | Review/chapter summarizing earlier primary work | Context and source discovery; trace important claims to primary studies |

Grades are not quality scores and do not replace peer review. The evidence type, geography, date, sampling design and diagnostic method remain mandatory fields.

## 2. Source register

| Source ID | Full reference | Geography / period | Design / evidence type | Source link |
|---|---|---|---|---|
| SRC-MZ04-001 | Bandyopadhyay, R., Cardwell, K.F., Ortega-Beltran, A., Schulthess, F., Meikle, W.G., Setamou, M. & Cotty, P.J. (2019). “Identifying and managing plant health risks for key African crops: maize.” In *Critical Issues in Plant Health: 50 Years of Research in African Agriculture*, Chapter 7, pp. 173–212. DOI 10.19103/AS.2018.0043.08. | African synthesis; includes historical Nigeria and Cameroon research | Review / institutional research synthesis | https://biblio.iita.org/documents/S19InbkBandyopadhayIdentifyingNothomNodev.pdf-1fde33c8ecd7cc5f02e36a37054b3915.pdf |
| SRC-MZ04-002 | Oyibo-Usman, K.A., Olayemi, I.K. & Adeniyi, K.A. (2024). “Spatial and agronomic stage distribution dynamics of maize stem borers (Lepidoptera) in the Agricultural development Zone B of Niger State, Nigeria.” *Dutse Journal of Pure and Applied Sciences*, 10(1a). DOI 10.4314/dujopas.v10i1a.30. | Beji, Chanchaga, Paiko and Shanu, Niger State; publication 27 Apr 2024; sampling period details need full-text extraction | Field sampling at vegetative, reproductive and harvest stages; taxonomic-key identification | https://www.ajol.info/index.php/dujopas/article/view/269442 |
| SRC-MZ04-003 | Adeleye, A.O. & Sosan, M.B. (2025). “Population dynamics and species diversity of lepidopterous stem borers in a rainforest agroecology of Nigeria.” *Discover Applied Sciences*, 7, 1150. Published 7 Oct 2025. DOI 10.1007/s42452-025-07436-w. | Obafemi Awolowo University Teaching and Research Farm, Ile-Ife, Nigeria; four planting seasons in 2021–2022 | Field evaluation, 40 open-pollinated varieties, three replications, biweekly larval sampling, larvae from dissected stems; morphological identification | https://link.springer.com/article/10.1007/s42452-025-07436-w |
| SRC-MZ04-004 | “Distribution and species composition of lepidopterous maize borers in southern Nigeria.” N.A. Bosque-Pérez & J.H. Mareck. *Bulletin of Entomological Research*. | Six southern Nigerian locations; second planting seasons Aug–Nov 1985 and 1986 | Field distribution/species composition study | https://www.cambridge.org/core/journals/bulletin-of-entomological-research/article/abs/distribution-and-species-composition-of-lepidopterous-maize-borers-in-southern-nigeria/80D2800582D4FE55D7653807642627A2 |
| SRC-MZ04-005 | Usua, E.J. (1968). “The Biology and Ecology of Busseola fusca and Sesamia Species in South-Western Nigeria. I. Distribution and Population Studies.” *Journal of Economic Entomology*, 61(3), 830–833. DOI 10.1093/jee/61.3.830. | South-western Nigeria; survey Nov–Dec 1964, with population observations around Ibadan | Historical field distribution and population study | https://academic.oup.com/jee/article-abstract/61/3/830/2209120 |
| SRC-MZ04-006 | “Molecular identification of viruses infecting maize (Zea mays L.) in Ekiti State, south-western Nigeria.” *Nigerian Journal of Biotechnology*. | 16 LGAs in Ekiti State; survey period and exact publication metadata require full paper | Randomly selected farmer fields; visual symptom observations, serology and PCR; abstract says 4 fields/LGA and 50 plants/field | https://www.ajol.info/index.php/njb/article/view/189243 |
| SRC-MZ04-007 | Osim, S.E., Ekpiken, E.E. & Eyong, O.I. (2022). “Survey and Serological Identification of Viruses Infecting Maize Production in Cross River State, Nigeria.” *Asian Journal of Research in Botany*, 5(2), 168–175. | 18 locations in 9 LGAs, Cross River State; Apr–Jun 2022 | 102 symptomatic samples; ACP-ELISA | https://journalajrib.com/index.php/AJRIB/article/view/128 |
| SRC-MZ04-008 | Aliyu, K.T. et al. (2021). “Understanding nutrient imbalances in maize (Zea mays L.) using the diagnosis and recommendation integrated system (DRIS) approach in the Maize belt of Nigeria.” *Scientific Reports*, 11, 16018. Published 6 Aug 2021. | Nigerian maize belt; experimental nutrient omission research | Nutrient omission experiment; maize ear-leaf tissue analysis; DRIS | https://www.nature.com/articles/s41598-021-95172-7 |
| SRC-MZ04-009 | Aliyu, K.T. et al. (2022). “Maize nutrient yield response and requirement in the maize belt of Nigeria.” *Environmental Research Letters*, 17, 064025. Published 26 May 2022. DOI 10.1088/1748-9326/ac5bb1. | Maize belt; data from trials conducted 2015–2017; MZ1–MZ3 | Nutrient omission trials (N=293) and fertilizer response trials (N=705) | https://iopscience.iop.org/article/10.1088/1748-9326/ac5bb1 |
| SRC-MZ04-010 | Shehu, B.M. et al. (2023). “Compositional nutrient diagnosis and associated yield predictions in maize: A case study in the northern Guinea savanna of Nigeria.” *Soil Science Society of America Journal*, 87(1), 63–81. First published 17 Aug 2022. DOI 10.1002/saj2.20472. | Northern Guinea savanna, Nigeria; two years of nutrient omission trials (2015–2016) | Compositional nutrient diagnosis on 1,781 experimental observations; ear-leaf nutrient concentrations | https://acsess.onlinelibrary.wiley.com/doi/10.1002/saj2.20472 |
| SRC-MZ04-011 | Mesfin et al. (1992). “Studies of Maize Streak Virus Isolates from Grass and Cereal Hosts in Nigeria.” *Plant Disease*, 76, 789–795. DOI 10.1094/PD-76-0789. | Nigeria; historical isolate collection | Virus isolate/host and transmission research | https://www.apsnet.org/publications/PlantDisease/BackIssues/Documents/1992Abstracts/PD_76_789.htm |
| SRC-MZ04-012 | “Biology and Ecology of Busseola fusca and Sesamia Species in South-Western Nigeria. I. Distribution and Population Studies.” Usua (1968), as above; full article abstract and bibliographic record. | Historical south-west Nigeria | Historical field evidence; not a current distribution map | https://academic.oup.com/jee/article-abstract/61/3/830/2209120 |

## 3. Normalized claim register

### 3.1 IITA maize health chapter — direct extraction

The IITA chapter is a secondary synthesis. The claims below retain the geography and dates explicitly described in the chapter; the Cameroon results are not Nigerian evidence.

| Claim ID | Source locator | Extracted claim | Geography / time | Evidence grade | GAIA interpretation / limitation |
|---|---|---|---|---|---|
| MZ04-CL-001 | SRC-MZ04-001, §3, printed pp. 176–177 | Diagnostic surveys in Ghana, Cameroon and Uganda were organized with IITA and national agricultural research system specialists; the detailed example described is Cameroon. | Multi-country programme 1993–1997; detailed survey Cameroon | E6 | Supports the value of multidisciplinary, agroecological-zone field surveys. Do not attribute the detailed 164-field results to Nigeria. |
| MZ04-CL-002 | SRC-MZ04-001, §3, printed p. 177 | Cameroon roadside maize surveys were conducted in 1993, 1995, 1996 and 1997; field conditions, insects, diseases, growth and yield were assessed in 164 fields. | Cameroon; 164 fields; 1993–1997 | E4/E6 | Use as a survey-design precedent, not Nigerian prevalence data. |
| MZ04-CL-003 | SRC-MZ04-001, §3, printed p. 177 | The Cameroon analysis reports associations among soil fertility, foliar symptoms, *Bipolaris maydis*, *Physoderma maydis*, *Busseola fusca*, *Eldana saccharina*, *Puccinia sorghi*, MSV and yield. | Cameroon; survey seasons 1993–1997 | E4/E6 | Association is not causation. Do not infer Nigerian pathogen distribution or causal yield effects from this regional survey. |
| MZ04-CL-004 | SRC-MZ04-001, §4, printed pp. 179–180 | A maize-specific downy mildew phenotype was reported in two fields in Ondo State around 1975; chapter discusses its distinction from the more typical sorghum/maize *P. sorghi* pathotype. | Ondo State, Nigeria; around 1975 | E3/E6 | Historical occurrence. Taxonomic identity and strain concept require examination of the primary papers; do not create a confident species-level diagnosis from the chapter alone. |
| MZ04-CL-005 | SRC-MZ04-001, §4, printed p. 180 | The disease was reported localized in inland valleys of Ondo and Osun, then spreading by 1990; by 1995 the chapter reports occurrence in seven south/central states and systemic infection exceeding 90% at several sites. | Ondo, Osun and seven south/central states; 1975–1995 | E3/E6 | Historical epidemic description. “Seven states” and site incidence need primary-source reconciliation and state names/map extraction before structured ingestion. |
| MZ04-CL-006 | SRC-MZ04-001, §4, printed p. 182 | The chapter reports that the epidemic was no more by 2000 and that the disease could no longer be found in affected states by 2015. | Affected Nigerian states; by 2000 and 2015 | E3/E6 | This is a historical status statement from a 2019 synthesis, not proof of national absence after 2015. Requires current surveillance before any present-day claim. |
| MZ04-CL-007 | SRC-MZ04-001, §5, printed pp. 182–183 | Cameroon intercropping studies reported reduced *B. fusca* eggs and larvae under particular maize/companion crop arrangements; Benin work reported reduced *S. calamistis* eggs and immatures with cassava intercropping. | Cameroon 2002–2003; Benin two seasons | E4/E6 | Management research from Cameroon/Benin. No automatic Nigerian recommendation; crop variety, planting pattern, pest complex and economics must be checked locally. |
| MZ04-CL-008 | SRC-MZ04-001, §5, printed p. 183 | The chapter notes that companion crops did not reduce *E. saccharina*, *Mussidia nigrivenella* or *Cryptophlebia leucotreta* in the cited experiments. | Cameroon/Benin studies summarized | E4/E6 | Prevents overgeneralizing intercropping as a universal stem/ear borer control. Validate locally before advice. |
| MZ04-CL-009 | SRC-MZ04-001, §6, printed p. 186 | *Fusarium verticillioides* can infect multiple maize plant parts and is associated with seed decay, root rot, stalk rot, ear rot and fumonisin production. | General biology; chapter cites broader literature | E5/E6 | A single organism can be linked to multiple syndromes. Visible ear symptoms cannot quantify fumonisin; toxin analysis is a separate evidence pathway. |
| MZ04-CL-010 | SRC-MZ04-001, §6, printed p. 186 | The chapter summarizes an IITA Ibadan experiment over two growing seasons examining maize genotypes, *Aspergillus flavus*, *F. verticillioides* and insect ear infestation. | Ibadan, Nigeria; two growing seasons | E2/E6 | Experimental evidence. Extract the original Cardwell et al. (2000) paper before using genotype or interaction effects as a GAIA claim. |

### 3.2 Nigerian stem borer field evidence

| Claim ID | Source locator | Extracted claim | Geography / time | Evidence grade | GAIA interpretation / limitation |
|---|---|---|---|---|---|
| MZ04-CL-011 | SRC-MZ04-002, abstract | Three species were reported from four sampled Niger State sites: *Busseola fusca* (1,639; 68.24%), *Chilo partellus* (160; 6.66%) and *Eldana saccharina* (603; 25.10%). | Beji, Chanchaga, Paiko, Shanu; Niger State; 2024 publication | E1 | Direct site-level evidence. These proportions describe the collected borers in the study, not the proportion of farms or plants infested across Niger State. Need methods/results for exact sampling dates and effort. |
| MZ04-CL-012 | SRC-MZ04-002, abstract | *B. fusca* and *E. saccharina* were recovered across all reported sites and sampled crop stages; *C. partellus* was rare and found only at Beji. | Four sites in Agricultural Development Zone B, Niger State | E1 | Valid for the sampled sites and study design only. Do not map to all of Niger State or Nigeria. |
| MZ04-CL-013 | SRC-MZ04-002, abstract | Collected borer infestation differed by maize growth stage, increasing from vegetative to reproductive to harvest stages. | Study sites in Niger State | E1 | Stage association in this study. Need exact stage definitions, sampling effort and statistical outputs from full text before creating stage-risk rules. |
| MZ04-CL-014 | SRC-MZ04-003, abstract and §3.1 | Five stem borer species were identified from maize stems: *B. fusca*, *Sesamia calamistis*, *E. saccharina*, *C. partellus* and *Coniesta ignefusalis*. | OAU Teaching & Research Farm, Ile-Ife; four planting seasons, 2021–2022 | E1 | Direct Nigerian field evidence from one research farm, not a national distribution study. Species identification described as morphological. |
| MZ04-CL-015 | SRC-MZ04-003, abstract and results | *S. calamistis* was the most abundant overall during the study period, with *B. fusca* becoming predominant at harvest. | Ile-Ife; 2021–2022 | E1 | Supports stage/season-specific sampling hypotheses. Do not generalize the dominance ranking beyond this farm, varieties and seasons. |
| MZ04-CL-016 | SRC-MZ04-003, results | The article reports seasonal relative-abundance values for *S. calamistis*, *E. saccharina*, *B. fusca*, *C. partellus* and *C. ignefusalis*. | Ile-Ife; early and late seasons 2021–2022 | E1 | Preserve original denominators and table metadata when extracting numerical values; do not mix larval counts with farm prevalence. |
| MZ04-CL-017 | SRC-MZ04-004, abstract | *S. calamistis* and *E. saccharina* were the most abundant stem borers at six southern Nigerian locations sampled in the second planting seasons of 1985 and 1986. | Six southern Nigerian locations; Aug–Nov 1985 and 1986 | E3 | Historical regional evidence. Useful for long-term comparison only if site names and sampling protocols can be recovered. |
| MZ04-CL-018 | SRC-MZ04-005, abstract | A 1964 survey reported *B. fusca*, *S. calamistis* and *S. penniseti* in south-west Nigeria; *B. fusca* was more abundant in humid lowland rainforest zones, while *S. calamistis* was more prevalent in dry savanna zones in the studied region. | South-west Nigeria; Nov–Dec 1964 | E3 | Historical ecological observation. Do not reuse as a present-day spatial distribution layer. Taxonomic names and landscape classifications require current review. |

### 3.3 Nigerian virus evidence

| Claim ID | Source locator | Extracted claim | Geography / time | Evidence grade | GAIA interpretation / limitation |
|---|---|---|---|---|---|
| MZ04-CL-019 | SRC-MZ04-006, abstract | A survey of farmer maize fields in 16 Ekiti LGAs used visual observation, serology and PCR; the abstract reports detection of MSV and negative MCMV tests. | Ekiti State, south-west Nigeria; survey publication record | E1 | Supports MSV detection in sampled Ekiti fields. Exact survey date, sample denominator, assay targets/controls and diagnostic sensitivity must be checked in full text. |
| MZ04-CL-020 | SRC-MZ04-007, abstract | 102 symptomatic samples from 18 locations in nine Cross River LGAs were tested by ACP-ELISA; 62 samples reacted to MSV antiserum, while MCMV and MDMV antisera were negative. | Cross River State; Apr–Jun 2022 | E1 | 62/102 is positivity among preselected symptomatic samples, not field prevalence or state incidence. Assay cross-reactivity and confirmatory molecular testing should be reviewed. |
| MZ04-CL-021 | SRC-MZ04-011, bibliographic abstract | Nigerian MSV isolates from grass and cereal hosts were studied for biological variation and transmission. | Nigeria; 1992 publication | E3 | Supports historical Nigerian isolate diversity research. Retrieve the full article for exact host, isolate, vector and transmission claims before structured ingestion. |

### 3.4 Nigerian nutrient evidence

| Claim ID | Source locator | Extracted claim | Geography / time | Evidence grade | GAIA interpretation / limitation |
|---|---|---|---|---|---|
| MZ04-CL-022 | SRC-MZ04-008, abstract | Nutrient omission experiments used maize ear-leaf nutrient analysis and DRIS; omission of N or P was associated with highly imbalanced indices and significantly lower grain yield in the studied trials. | Nigerian maize belt; 2021 publication | E2 | Supports tissue-analysis-based nutrient assessment in the study population. Not a visual symptom classifier and not a blanket fertilizer prescription. |
| MZ04-CL-023 | SRC-MZ04-008, abstract | The study reports interactions involving K, Mg, Ca and Cu, and recommends balanced nutrition tailored to soil conditions. | Nigerian maize belt | E2 | Nutrient interactions make single-element visual diagnosis unsafe. Need trial site, soil and tissue protocol before recommendations. |
| MZ04-CL-024 | SRC-MZ04-009, abstract | The 2022 study analyzed nutrient omission trials (N=293) and fertilizer response trials (N=705) conducted 2015–2017 across management zones MZ1–MZ3. | Nigerian maize belt | E2 | Stronger scale than a single-site experiment, but still bounded by sampled management zones, trial years and treatments. |
| MZ04-CL-025 | SRC-MZ04-010, abstract/results | A dataset of 1,781 observations from two years of nutrient omission trials in the northern Guinea savanna was analyzed; 35% of experimental plots were classified as low-yield due to nutrient imbalance. | Northern Guinea savanna; 2015–2016 experiments | E2 | 35% is a proportion of experimental plots under the study classification, not a national farm prevalence estimate. |
| MZ04-CL-026 | SRC-MZ04-010, abstract | In the study, N and P were the most yield-limiting nutrients; reported deficiency frequency order included N, P, S, Ca, Cu and B. | Northern Guinea savanna trial population | E2 | Useful for hypothesis prioritization and tissue/soil diagnostics, not for inferring an individual plant's deficiency from a photograph. |

## 4. What this evidence changes in GAIA's knowledge model

### 4.1 Stem borers: split species and retain sampling context

Nigerian field studies support at least the following maize stem-borer entities:
- *Busseola fusca*
- *Sesamia calamistis*
- *Eldana saccharina*
- *Chilo partellus*
- *Coniesta ignefusalis*

A single generic `stalk_borer` card is inadequate for species-specific identification, phenology, geography or management. However, do not create five production cards from this document alone. First obtain full-text methods, accepted taxonomic names, diagnostic characters and independent reviewer sign-off.

**Minimum entity fields:** accepted name, authority, synonyms, taxonomic source, host evidence, country/site, observation date, crop stage, sampled organ, life stage, identification method, specimen voucher or molecular accession where available, and source.

### 4.2 MSV: separate virus detection from disease incidence

Ekiti and Cross River sources provide Nigerian MSV evidence. The Cross River study selected symptomatic samples, so its reported positive fraction is not a population prevalence estimate. The Ekiti study's abstract describes field sampling, serology and PCR, but exact denominators and dates must be checked in the full paper.

GAIA should distinguish:
- symptom observation,
- field-level suspected MSV,
- serological detection,
- PCR-confirmed detection,
- incidence among all sampled plants,
- positivity among symptomatic samples,
- vector observation,
- strain/isolate identity.

Do not infer MLN from chlorosis/streaking alone. The Cross River abstract's negative MCMV/MDMV tests are bounded to the tested samples, assays and period; they do not establish absence of those viruses across the state.

### 4.3 Downy mildew: preserve historical Nigerian occurrence with explicit status

The IITA chapter reports historical southern Nigerian maize downy mildew, including an Ondo report around 1975 and later spread, followed by disappearance from affected states by 2015. This is an important example of why knowledge needs temporal status.

GAIA should represent:
- historical occurrence interval,
- source-reported locations,
- uncertainty in pathogen/pathotype identity,
- last source-reported observation,
- surveillance status after that date.

It must not output “currently present” or “eradicated nationally” from this chapter alone.

### 4.4 Nutrient intelligence: tissue and soil evidence are essential

The Nigerian nutrient papers use ear-leaf analysis and nutrient omission trials. They support nutrient imbalance as a real, spatially variable production constraint; they do not support reliable single-photo identification of a specific deficiency or universal fertilizer rates.

A safe GAIA response may identify a visual pattern as *consistent with* one or more nutrient/stress hypotheses, request crop stage and field context, and recommend soil/tissue testing for consequential decisions. Confidence must be limited by the evidence available.

## 5. Geographic and temporal scope ledger

| Condition / organism | Nigerian evidence in this extraction | Temporal status | Safe geographic statement |
|---|---|---|---|
| Stem borers: *B. fusca*, *E. saccharina*, *C. partellus* | Niger State field study | 2024 publication; sampling dates to verify | Detected at four named Niger State sites in the study |
| Stem borers: *B. fusca*, *S. calamistis*, *E. saccharina*, *C. partellus*, *C. ignefusalis* | Ile-Ife field study | 2021–2022 | Detected at OAU Teaching & Research Farm during four planting seasons |
| Stem borers: *S. calamistis*, *E. saccharina* | Southern Nigeria multi-location study | 1985–1986 | Historical detections at six sampled southern locations |
| Stem borers: *B. fusca*, *S. calamistis*, *S. penniseti* | South-west Nigeria survey | 1964 | Historical south-west Nigerian distribution observations |
| MSV | Ekiti State field survey and Cross River symptomatic-sample survey; historical Nigerian isolate study | Dates differ; Cross River Apr–Jun 2022 | MSV detection documented in sampled Ekiti and Cross River material; not a national prevalence estimate |
| Maize downy mildew | Historical Ondo and south/central Nigerian episode in IITA synthesis | c.1975–2015 | Historical occurrence; current status unknown |
| Nutrient imbalance | Nigerian maize belt and northern Guinea savanna experimental trials | Trials 2015–2017; papers 2021–2023 | Experimental evidence from defined trial populations; not national farmer prevalence |

## 6. Source quality and caveats

1. **Abstract-only sources:** For the Niger State borer study, Ekiti virus study and Cross River virus study, this extraction is based primarily on accessible abstracts. Do not treat the extraction as a complete methods/results review. Obtain the full texts and capture tables, sample dates, diagnostic protocols and limitations.
2. **Taxonomy:** Species names in older papers may have changed. Verify against current specialist taxonomic authorities before assigning canonical identifiers.
3. **Sampling denominator:** Keep number of plants, number of fields, number of specimens and number of positive assays as separate quantities. Never convert one to another.
4. **Diagnostic method:** Morphological identification, serology and PCR are not interchangeable. Record target, assay, controls, validation and whether confirmation was independent.
5. **Geographic scope:** One research farm or four sites cannot represent a whole state. A state-level map requires spatially distributed sampling and known survey design.
6. **Temporal scope:** Historical observations are not current status. Maintain observation date and last-confirmed date separately.
7. **Causality:** Observational associations between pests, pathogens, soil conditions and yield do not establish causation.
8. **Management:** Trial results and regional integrated pest management findings cannot be copied into a universal recommendation without local agronomic, regulatory and economic validation.

## 7. Data schema proposal for the next curation layer

Do not overload a knowledge card with all provenance and epidemiological data. Normalize source claims separately.

### `kb_sources`
- `source_id` (stable internal ID)
- `citation` (full bibliographic reference)
- `doi`, `url`, `publisher`
- `publication_date`, `study_start_date`, `study_end_date`
- `source_type` (primary_field_study, experiment, diagnostic_report, review, taxonomy_database)
- `full_text_status` (available, abstract_only, inaccessible, not_checked)
- `review_status`

### `kb_source_claims`
- `claim_id`
- `source_id`
- `verbatim_excerpt` (short, rights-compliant)
- `paraphrased_claim`
- `page_or_section`, `table_or_figure`
- `claim_type` (occurrence, abundance, incidence, prevalence, symptom, taxonomy, biology, yield_effect, management, nutrient_response)
- `evidence_grade`
- `reviewer_status`
- `limitations`

### `kb_observations`
- `observation_id`, `claim_id`
- `country`, `admin1`, `admin2`, `site_name`, `coordinates`
- `observation_start`, `observation_end`, `season`
- `agroecological_zone` (only if defined by source or independently mapped)
- `sampling_unit`, `sample_size`, `sampling_frame`, `sampling_method`
- `crop_stage`, `plant_organ`, `organism_life_stage`
- `diagnostic_method`, `assay_target`, `assay_result`
- `numerator`, `denominator`, `metric_definition`
- `representativeness_note`

### `kb_taxa` and `kb_taxon_names`
Maintain accepted taxon, authority, synonyms, rank, taxonomic reference and validity dates separately from disease syndrome names. This is essential for MLN, fungal species complexes and historical organism names.

## 8. Immediate curation backlog

| Work item | Output | Acceptance test | Status |
|---|---|---|---|
| MZ-04.1 | Obtain and review full text of SRC-MZ04-002 | Exact sample dates, sampling frame, methods, stage definitions and tables captured | `in_progress` |
| MZ-04.2 | Extract SRC-MZ04-003 full methods/results | Site, seasons, varieties, sampling frequency, identification method and all table denominators captured | `in_progress` |
| MZ-04.3 | Extract full Ekiti and Cross River virus papers | Survey dates, all sample denominators, assay protocols/controls and confirmatory tests captured | `not_started` |
| MZ-04.4 | Retrieve primary studies cited in IITA chapter | Claims for Cameroon and Nigerian downy mildew traced to original field/diagnostic papers | `not_started` |
| MZ-04.5 | Retrieve full MSV isolate study | Host, isolate, vector, transmission and molecular/taxonomic evidence extracted | `not_started` |
| MZ-04.6 | Extract nutrient trial site metadata and methods | Management-zone definitions, sites, soil properties, tissue sampling and model validation captured | `in_progress` |
| MZ-04.7 | Taxonomy review | All taxa checked against current group-specific authority and synonyms recorded | `not_started` |
| MZ-04.8 | Expert adjudication | Nigerian pathologist, virologist, entomologist and soil scientist review relevant claim sets | `not_started` |

## 9. MZ-04 exit criteria

MZ-04 is not complete until:
- Abstract-only evidence is replaced or explicitly retained as abstract-only with no unsupported detail.
- Primary papers are retrieved for consequential claims in the IITA synthesis.
- Each numerical value has an unambiguous numerator, denominator, sampling unit and geography.
- Each occurrence record includes observation period and diagnostic method.
- Historical reports are not treated as current surveillance.
- Taxonomy and disease syndrome names are reviewed independently.
- Claim-level source provenance is persisted and reviewable.
- Qualified experts approve any claims promoted into production knowledge.

## 10. Disposition

**Initial claim register:** created.  
**Direct Nigerian field evidence added to research register:** stem borers, MSV and nutrient trial evidence.  
**African synthesis:** separated from Nigerian occurrence evidence.  
**Production cards / graph edges:** none created.  
**Production database:** untouched.  
**Full-text extraction:** incomplete for several papers.  
**Expert review:** pending.  
**Scientific completeness:** not established.

### Next step — MZ-05: Full-text verification and source-to-claim adjudication

MZ-05 should close the abstract-only gaps, retrieve primary studies cited by the IITA chapter, verify taxonomic names and study methods, and prepare a curator-approved claim set. Only then should GAIA knowledge cards and graph relationships be drafted.

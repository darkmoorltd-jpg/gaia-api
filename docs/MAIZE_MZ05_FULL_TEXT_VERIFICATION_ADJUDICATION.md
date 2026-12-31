# MZ-05 — Maize Full-Text Verification and Source-to-Claim Adjudication

**Repository:** `darkmoorltd-jpg/gaia-api`  
**Branch:** `main`  
**Crop:** Maize — `Zea mays`  
**Review date:** 2026-12-31  
**Status:** Desk-based source verification completed for the sources below; independent expert adjudication remains outstanding.  
**Production impact:** None. No knowledge cards, graph edges, embeddings, or production database rows were created or changed.

## 1. Purpose and adjudication rules

MZ-05 tests whether the sources identified in MZ-03/MZ-04 actually support the specific claims proposed for GAIA. A citation appearing in a bibliography is not sufficient. Each claim is classified by what the inspected source text supports, its geographic/time scope, and what it does not support.

This is a documentary evidence review, not a formal scientific peer review by an independently appointed maize pathologist, entomologist, virologist, or soil scientist. No claim is marked `expert_reviewed` or `validated`.

### Disposition vocabulary

- **Accept — scoped:** the inspected text supports the claim, provided the stated location, period, population and method are retained.
- **Accept — descriptive only:** supports a descriptive biological or taxonomic statement, not prevalence, diagnosis or intervention.
- **Restrict:** source supports a narrower claim than the earlier register implied.
- **Hold — full text unavailable:** abstract or bibliographic metadata alone is insufficient for the proposed detailed claim.
- **Reject — unsupported/inaccurate:** inspected source does not support the claim or it conflicts with the source.
- **Not adjudicated:** requires a domain expert or another primary source.

## 2. Source verification register

| Source ID | Source | Access/inspection status | Verified scope | Disposition |
|---|---|---|---|---|
| MZ05-S01 | Aliyu et al. (2022), “Maize nutrient yield response and requirement in the maize belt of Nigeria”, *Environmental Research Letters* 17, 064025. DOI: 10.1088/1748-9326/ac5bb1. [Full-text PDF](https://cgspace.cgiar.org/server/api/core/bitstreams/b38afbba-c1a1-4c7d-ae9b-35259f8edd47/content) | Full PDF text inspected, including abstract, methods, results and conclusions | On-farm nutrient omission and fertilizer response trials in eight northern Nigerian states; data from 2015–2017; management zones MZ1–MZ3 analysed | Accept — scoped |
| MZ05-S02 | Aliyu et al. (2021), “Understanding nutrient imbalances in maize … using DRIS in the Maize belt of Nigeria”, *Scientific Reports* 11:16018. DOI: 10.1038/s41598-021-95172-7. [Open article](https://www.nature.com/articles/s41598-021-95172-7) / [PMC record](https://pmc.ncbi.nlm.nih.gov/articles/PMC8346623/) | Article and abstract/method/results text surfaced in indexed full-text search; browser page itself was blocked by an access challenge during this review. Not every table/supplement independently checked | 2017 rainy-season nutrient omission work in northern Nigeria; SAMMAZ 15; soil and ear-leaf sampling; DRIS analysis | Restrict — key claims supported, exhaustive full-text/table audit incomplete |
| MZ05-S03 | Mesfin et al. (1992), “Studies of Maize Streak Virus Isolates from Grass and Cereal Hosts in Nigeria”, *Plant Disease* 76:789–795. DOI: 10.1094/PD-76-0789. [APS article record/abstract](https://www.apsnet.org/publications/PlantDisease/BackIssues/Documents/1992Abstracts/PD_76_789.htm) | APS abstract inspected; publisher full article not obtained in this review | Study compared 24 isolates from maize, other cereals and 18 grass species; transmission, host range, symptoms and serology; *Cicadulina storeyi* used in transmission experiments | Accept — descriptive abstract-level only; detailed methods/results held |
| MZ05-S04 | Bosque-Pérez & Buddenhagen (1999), “Biology of Cicadulina leafhoppers and epidemiology of maize streak virus disease in West Africa”, *South African Journal of Plant and Soil* 16(1):50–55. DOI: 10.1080/02571862.1999.10634845. [Article and abstract](https://www.tandfonline.com/doi/abs/10.1080/02571862.1999.10634845) / [PDF](https://www.tandfonline.com/doi/pdf/10.1080/02571862.1999.10634845) | Abstract inspected; PDF landing/PDF text surfaced, but complete page-by-page extraction and figure/table review not completed | Research conducted in Nigeria; seasonal Cicadulina population patterns, *C. mbila* described as predominant in reported work, grass reservoirs and MSV epidemiology | Restrict — abstract supports these summary claims; quantitative and protocol-level claims held |
| MZ05-S05 | Oyibo-Usman et al. (2024), “Spatial and agronomic stage distribution dynamics of maize stem borers … Niger State”, *Dutse Journal of Pure and Applied Sciences* 10(1a):301–310. DOI: 10.4314/dujopas.v10i1a.30. [Journal article](https://www.ajol.info/index.php/dujopas/article/view/269442) / [PDF copy](https://pdfs.semanticscholar.org/72e4/cf8f1cbcc3ba9f1d6d91be9bb9d5ffedb0e1.pdf) | Abstract and indexed article/PDF content inspected; detailed tables surfaced | Agricultural Development Zone B, Niger State; Beji, Chanchaga, Paiko and Shanu; destructive sampling across vegetative, reproductive and harvest stages | Accept — scoped; methods/statistical table inconsistencies require expert/data review |
| MZ05-S06 | Adeleye & Sosan (2025), “Population dynamics and species diversity of lepidopterous stem borers in a rainforest agroecology of Nigeria”, *Discover Applied Sciences* 7:1150. DOI: 10.1007/s42452-025-07436-w. [Full open-access article](https://link.springer.com/article/10.1007/s42452-025-07436-w) | Full article text inspected: abstract, methods, results, discussion, conclusion and data statement | Single research farm at Obafemi Awolowo University, Ile-Ife; four planting seasons in 2021–2022; 40 open-pollinated varieties; larvae recovered and reared for adult identification | Accept — scoped; external validity limited to study site/design |

## 3. Claim-level adjudication

### 3.1 Nigerian maize nutrient response — MZ05-S01 (2022)

**Verified from the full text**

1. The work analysed nutrient omission trials (`N=293`) and fertilizer response trial data (`N=705`) collected during 2015–2017. The fertilizer response data were screened from 935 farms to 705 fields. The omission trial dataset and response trial dataset are different experimental components; do not add their sample counts and call the result a unique farmer/field count without checking overlap.
2. Trials were established across Kano, Kaduna, Katsina, Bauchi, Nasarawa, Niger, Taraba and Plateau states.
3. The analysed sites fell in management zones MZ1–MZ3. No trial fields fell in MZ4, so the authors did not compute nutrient response for MZ4.
4. The study reports positive N and P response across the analysed management zones, while positive K response was observed only in MZ1.
5. The authors report average N:P:K requirements by zone in the conclusion: MZ1 89:34:15, MZ2 119:38:20 and MZ3 138:45:21 kg ha⁻¹. These are study-derived estimates, not universal prescriptions.
6. The authors explicitly describe spatial variability and within-zone variability, and argue for site-specific nutrient management.

**GAIA claim disposition**

- Accept: “Nutrient response and estimated N/P/K requirements differed among the study’s northern Nigerian management zones.”
- Accept: “The trial evidence included farms in eight named states during 2015–2017.”
- Reject: “These rates are the correct fertilizer prescription for every farm in Kaduna/Nigeria.”
- Reject: “A leaf photograph can determine the required N/P/K application rate.”
- Restrict: Any recommendation derived from these results must first identify the study’s zone methodology, crop/variety and management context, then obtain current soil/field inputs and locally applicable guidance.

**Critical limitation:** the article’s management zones are soil-fertility spatial strata, not administrative zones and not a replacement for a current field soil test. The paper itself reports that MZ4 had no trial fields. A model must not extrapolate MZ1–MZ3 response estimates to MZ4 as if directly measured.

### 3.2 Nigerian maize nutrient imbalance — MZ05-S02 (2021)

**Verified from accessible article text**

1. The study used nutrient omission experiments in the 2017 rainy season in the maize belt of northern Nigeria.
2. Maize ear leaves were analysed for nutrient concentrations and DRIS indices were used to assess nutrient balance.
3. The study reports that omission of N or P produced highly imbalanced DRIS indices and significantly lower grain yield.
4. The paper reports nutrient interactions and cautions that balanced nutrition is complex; its abstract recommends varying rates of N, P, K, Mg, S and Zn depending on soil conditions.
5. The study used SAMMAZ 15, and soil samples were collected before trial establishment using a composite sampling approach.

**GAIA claim disposition**

- Accept — scoped: the study supports that N/P omission affected nutrient balance and yield under its experimental conditions.
- Reject: interpreting its DRIS findings as validated visual leaf symptom signatures.
- Reject: inferring a single nutrient deficiency solely from yellowing, striping, chlorosis or necrosis in a photograph.
- Hold: exact table-derived nutrient sufficiency ranges and detailed numerical claims pending full table/supplement audit.

**Important limitation:** this study is an experimental nutrient omission/DRIS study, not a validation study of phone-image nutrient diagnosis.

### 3.3 Maize streak virus isolates in Nigeria — MZ05-S03 (1992)

**Verified from the APS abstract**

1. The authors studied MSV isolates originating from maize, other cereals and 18 grass species in Nigeria.
2. Twenty-four isolates were characterized using symptoms, transmission, host range and serological tests.
3. All isolates were transmissible to susceptible sweet corn cv. Golden Bantam using *Cicadulina storeyi* in the reported experiment, but only some were transmissible to susceptible maize cv. Pool 16.
4. The abstract reports differences among isolates in symptom severity, time to symptom appearance, transmission percentage to maize and host range.
5. The authors identify *Axonopus compressus*, *Brachiaria lata* and *Setaria barbata* as likely weeds involved in perpetuating an epidemiologically competent maize strain, while warning that streak found in many grasses was not readily transmissible to susceptible field maize.

**GAIA claim disposition**

- Accept — descriptive: MSV isolates from Nigerian maize/cereal/grass hosts were biologically variable in the experiments.
- Accept — descriptive: *C. storeyi* was used as a vector in transmission experiments.
- Restrict: the three grass species are candidate reservoirs in the study’s epidemiological interpretation, not proof that every infected grass population transmits maize-infective MSV.
- Reject: “all grass streak is a source of maize infection.”
- Hold: detailed isolate counts by host, locations, collection dates, transmission percentages and assay conditions until full paper is obtained.

### 3.4 *Cicadulina* ecology and MSV epidemiology — MZ05-S04 (1999)

**Verified from the abstract**

1. The article reports that studies were conducted in Nigeria on *Cicadulina* biology, indigenous grasses as virus/vector reservoirs, and MSV incidence/severity in relation to maize varietal susceptibility/resistance.
2. The abstract reports seasonal population peaks: before rains end in the savanna and after the rains in the forest zone.
3. *Cicadulina mbila* is described as the predominant vector species in the reported work; four other species were less common.
4. The abstract says off-season survival occurred in riverine areas and hydromorphic-soil locations where dry-season maize was grown.
5. The article emphasizes that MSV epidemics depend on weather permitting vector survival/build-up and on maize-competent strains being present in grass hosts.

**GAIA claim disposition**

- Accept — abstract-level: the reported seasonal pattern and vector observations.
- Restrict: do not turn historical 1990s ecology into a current nationwide vector calendar.
- Reject: treating all *Cicadulina* species as equally competent vectors.
- Hold: species counts, site-level observations, exact seasonal curves and varietal resistance results pending full PDF extraction.

### 3.5 Stem borers in Niger State — MZ05-S05 (2024)

**Verified from inspected article text**

1. The study sampled farms in Beji, Chanchaga, Paiko and Shanu in Agricultural Development Zone B of Niger State.
2. It reports three species: *Busseola fusca*, *Chilo partellus* and *Eldana saccharina*.
3. The abstract reports 2,402 specimens overall: *B. fusca* 1,639 (68.24%), *C. partellus* 160 (6.66%) and *E. saccharina* 603 (25.10%).
4. The authors report *C. partellus* only at Beji in the sampled sites, while *B. fusca* and *E. saccharina* occurred more broadly in the sampled locations/stages.
5. The paper reports increasing infestation counts across vegetative, reproductive and harvest sampling stages.

**Quality flags**

- The article describes destructive sampling and taxonomic-key identification, but the retrieved text contains table/percentage presentation inconsistencies that require checking against the original PDF before using exact stage/site counts.
- The paper’s own conclusion recommends further studies in other agroecological zones of Niger State. It cannot establish nationwide Nigerian distribution or prevalence.
- Relative abundance in this sample is not the prevalence of infested farms or plants.

**GAIA claim disposition**

- Accept — scoped: these three species were collected from the named study locations.
- Reject: “68.24% of Nigerian maize farms are infested with *B. fusca*.”
- Reject: extrapolating the relative abundance proportions to all Niger State or Nigeria.
- Hold: stage-specific abundance and site-by-stage numerical claims pending source-table reconciliation.

### 3.6 Stem borers at Ile-Ife — MZ05-S06 (2025)

**Verified from full open-access article**

1. The study was conducted at Obafemi Awolowo University Teaching and Research Farm, Ile-Ife (7°28'N, 4°33'E, 224 m altitude).
2. It covered four planting seasons: early and late seasons in 2021 and 2022.
3. It used 40 open-pollinated varieties (20 early and 20 extra-early) in randomized complete block designs with three replications.
4. Larvae were sampled biweekly from three weeks after emergence to maturity. Selected damaged plants were destructively sampled; stems were split/dissected, immature insects were reared to adults, and identification used published keys.
5. Five species were recorded: *Busseola fusca*, *Sesamia calamistis*, *Eldana saccharina*, *Chilo partellus* and *Coniesta ignefusalis*.
6. *S. calamistis* was the most abundant species overall in the reported sampling, while *B. fusca* became predominant at harvest.
7. The article reports seasonal and weather correlations, but those associations are observational within one research farm and four seasons.

**GAIA claim disposition**

- Accept — scoped: the five named species were recovered from maize at the Ile-Ife research farm under the study design.
- Accept — scoped: *S. calamistis* was the most abundant overall in that study’s recovered sample.
- Reject: treating its relative abundance as a national Nigerian ranking.
- Restrict: weather correlations are local observational associations, not causal weather thresholds or validated forecasting rules.
- Hold: management thresholds and economic injury levels are not established by this study.

**Cross-study comparison:** the 2024 Niger State study reported three species in its four sampled communities; the 2025 Ile-Ife study reported five species at a single research farm. This is not a contradiction. Different geography, years, sampling designs, maize varieties and species identification methods can yield different assemblages. GAIA must retain each observation’s location, period and method.

## 4. IITA 2019 maize chapter — downy mildew claim remains restricted

Source: Bandyopadhyay et al. (2019), “Identifying and managing plant health risks for key African crops: maize”, DOI 10.19103/AS.2018.0043.08. [IITA-hosted chapter PDF](https://biblio.iita.org/documents/S19InbkBandyopadhayIdentifyingNothomNodev.pdf-1fde33c8ecd7cc5f02e36a37054b3915.pdf).

The chapter’s indexed full-text passages support the following historical sequence:

- A maize-specific downy mildew episode was reported in two fields in Ondo State around 1975.
- The source describes the disease as localized in inland valleys of Ondo and Osun during the 1980s.
- It reports spread to seven south/central Nigerian states by 1995, with systemic infection above 90% at several sites.
- The source discusses the southern Nigerian phenotype as tentatively named *Peronosclerospora zeae* and explicitly describes uncertainty around its origin/identity.
- The chapter’s indexed passage describes the pathogen as potentially introduced rather than necessarily endemic.

**What is not yet verified:** a complete page-by-page audit of the later eradication-programme narrative, including the exact final survey date, methods, sampling frame, and whether “not found” represented exhaustive surveillance. The earlier MZ-03/MZ-04 statement that the disease could no longer be found by 2015 must therefore remain **provisional** until the complete chapter passage and underlying primary sources are checked.

**Disposition:** historical Nigerian report accepted; current presence/absence not adjudicated. Do not encode current absence, eradication success, or current prevalence from this source alone.

## 5. Corrections to the MZ-03/MZ-04 evidence register

1. **Do not call every MZ-04 source fully extracted.** MZ05-S01 and MZ05-S06 received full-text review. MZ05-S02 received partial indexed full-text review. MZ05-S03 and MZ05-S04 are abstract-level for the claims recorded here. MZ05-S05 has article/PDF text inspection but requires table reconciliation.
2. **Nutrient evidence is stronger than image diagnosis evidence.** The two Aliyu studies support soil/tissue-based nutrient assessment and site-specific management; neither validates a photo-only nutrient diagnosis model.
3. **Stem-borer species are geographically scoped.** The Niger State and Ile-Ife studies should be separate occurrence records. Do not merge into a national abundance estimate.
4. **MSV host/reservoir claims need careful wording.** A grass carrying a streak virus is not automatically a reservoir of a maize-infective MSV isolate.
5. **Vector competence is species- and isolate-dependent.** Do not infer competence for every *Cicadulina* species from one transmission experiment.
6. **Historical downy mildew is not current surveillance.** Keep current Nigerian status unknown pending recent surveillance and primary-source verification.

## 6. Proposed source-to-claim record contract

Before any of these claims are promoted into GAIA cards, each claim record should preserve:

- `claim_id`, `source_id`, source version and persistent identifier;
- verbatim supporting passage or a short exact extract stored with copyright-aware limits;
- page, section, table, figure or supplementary file;
- normalized paraphrase and claim type (taxonomy, occurrence, symptom, method, prevalence, ecology, management, nutrient response);
- geography at the most precise supported level, study dates and publication date;
- host/cultivar, growth stage, organ and production system where reported;
- sampling frame, sample size, comparator/control and diagnostic identification method;
- evidence class (field observation, controlled experiment, survey, review, taxonomic database, expert opinion);
- limitations, contradictory findings and transferability;
- independent reviewer, discipline, decision, rationale and review timestamp;
- content version/hash and lifecycle status.

**Do not store a source-level “approved” flag and automatically approve every claim cited from it.** Each consequential claim needs its own adjudication.

## 7. Expert review required before promotion

| Claim family | Required reviewer | Questions to resolve |
|---|---|---|
| MSV taxonomy, isolates and host reservoirs | Plant virologist | Are historical taxon names/current species concepts mapped correctly? Are the reservoir claims isolate-specific? |
| *Cicadulina* vector biology | Agricultural entomologist + plant virologist | Which species are competent vectors, under which experimental conditions and locations? |
| Stem-borer species and phenology | Maize entomologist | Are identifications and sampling methods adequate? Are local occurrence records current and independently reproducible? |
| Nutrient response/DRIS | Soil fertility scientist/agronomist | Are the trial estimates interpreted correctly? What local measurements are required before recommending rates? |
| Downy mildew historical status | Plant pathologist + Nigerian plant-health authority | What primary surveillance supports the reported decline/eradication, and what is current status? |

## 8. MZ-05 exit status

| Work item | Status |
|---|---|
| Full-text verification of 2022 Nigerian nutrient response paper | Complete |
| Full-text verification of 2025 Ile-Ife stem-borer paper | Complete |
| 2021 DRIS paper | Partial text verification; complete table/supplement audit outstanding |
| 1992 MSV paper | Abstract verified; full article outstanding |
| 1999 *Cicadulina* paper | Abstract verified; full PDF extraction outstanding |
| 2024 Niger State stem-borer paper | Article/PDF text inspected; table reconciliation outstanding |
| IITA 2019 downy mildew narrative | Relevant indexed passages inspected; full historical programme audit outstanding |
| Independent expert adjudication | Not started |
| Knowledge-card creation or promotion | Not authorized/performed |
| Production database changes | None |

**MZ-05 is complete as a first-pass documentary adjudication register, not as final scientific sign-off.** The next defensible step is to obtain the missing full texts and supplementary data, reconcile source tables, then commission discipline-specific expert review. Only after that should GAIA convert accepted claims into versioned knowledge records.

# MZ-10 — Maize Scientific Knowledge Curation and Expert Review

**Repository:** `darkmoorltd-jpg/gaia-api`  
**Branch:** `main`  
**Crop:** Maize — *Zea mays*  
**Date:** 2026-12-31  
**Status:** Initial curation package and expert-review execution protocol. Desk curation only; independent human expert review has not yet occurred.  
**Production impact:** None. No production or staging knowledge cards, claims, sources, graph edges, embeddings, or review decisions were created or promoted.

## 1. Executive disposition

MZ-10 turns the MZ-01–MZ-09 findings into a controlled curation package for the **18 existing maize disease records**. It does not increase the disease count by relabelling pests, weeds, vectors, or mycotoxins as diseases.

The 18-record set is:
- 13 fungal disease records;
- 3 bacterial disease records;
- 2 viral disease/syndrome records.

**Important:** these are legacy inventory entries, not 18 independently verified diseases. The package below separates what can be normalized now from what remains a discovery lead, a disputed taxon, or an expert-review hold.

### MZ-10 outcomes

1. Created a record-by-record disposition for all 18 legacy disease entries.
2. Identified a narrow set of taxonomy statements that can be curated from authoritative taxonomic references without implying Nigerian occurrence.
3. Defined claim families and minimum evidence requirements for every record.
4. Prioritized the five highest-risk corrections: NCLB identifier, SCLB name/synonym, MLN syndrome representation, *Stenocarpella* species/lab mismatch, and bacterial stalk-rot identity.
5. Defined discipline-specific independent review assignments and a reviewer decision rubric compatible with the MZ-09 governance service.
6. Preserved the hard boundary between desk curation, independent expert review, diagnostic validation, and production promotion.

No claim has been marked `expert_reviewed` or `validated`. No reviewer has been represented as having approved this package.

## 2. Curation status vocabulary

Use the following lifecycle states consistently:

| State | Meaning | Operational permission |
|---|---|---|
| `discovered` | Candidate claim or record identified | Research backlog only |
| `pending` | Claim drafted but source/adjudication incomplete | Not eligible for diagnostic retrieval |
| `sourced` | Exact claim has claim-level source passage and scope metadata | Eligible for expert review, not automatic production |
| `expert_reviewed` | Independent qualified reviewer accepted the specific claim/version | Eligible for validation design |
| `validated` | Claim or diagnostic behavior passed its defined validation protocol | Eligible for release review |
| `deprecated` | Superseded, contradicted, or unsafe record retained for audit | Excluded from active retrieval |

A source being authoritative does not make every claim attached to it `sourced`. A taxonomic database can support nomenclature, not Nigerian prevalence, field symptoms, assay performance, or management efficacy.

## 3. Record-by-record disease curation ledger

The disposition applies to the **legacy card as a whole**. Individual claims within a card may later receive different states.

| Legacy ID | Legacy disease label | Legacy agent / syndrome | MZ-10 disposition | Mandatory work before promotion |
|---|---|---|---|---|
| `nclb` | Northern corn leaf blight | *Exserohilum turcicum* | **Taxonomy correction candidate.** EPPO currently lists preferred name *E. turcicum*, code `SETOTU`; legacy `EXERO` is inconsistent with that record. This supports nomenclature only. | Correct identifier through versioned migration after source snapshot; source symptom/organ/stage claims independently; obtain Nigerian/African occurrence evidence and pathologist review. |
| `sclb` | Southern corn leaf blight | *Cochliobolus heterostrophus* | **Name normalization candidate.** NCBI Taxonomy lists *Bipolaris maydis* as current name and *Cochliobolus heterostrophus* as a synonym. Preserve the legacy synonym; do not discard it. | Reconcile nomenclature and EPPO identifier against authoritative taxonomic sources; verify disease-specific claims and regional occurrence; pathologist review. |
| `gls` | Gray leaf spot | *Cercospora zeae-maydis* | **Taxon-specific review required.** EPPO has a record for *C. zeae-maydis*, but the card must not imply this alone resolves species-complex questions or Nigerian distribution. | Confirm current species concept/complex; source lesion morphology, lower-to-upper canopy progression, stage and differential claims separately; Nigerian field evidence; pathologist review. |
| `common_rust` | Common rust | *Puccinia sorghi* | **Unresolved source package.** Legacy agent is plausible but this MZ-10 pass has not adjudicated the card's complete taxonomy, symptoms, distribution, or diagnostics. | Obtain current taxonomic reference, African/Nigerian occurrence evidence, rust differential and microscopy/molecular protocol; pathologist review. |
| `southern_rust` | Southern rust | *Puccinia polysora* | **Unresolved source package.** Do not infer local occurrence from a global disease reference. | Obtain taxonomic reference, Nigeria/Africa occurrence evidence, differential from common rust and other foliar lesions, validated diagnostic methods; pathologist review. |
| `ear_rot_fusarium` | Fusarium ear rot | *Fusarium verticillioides* | **Split claim families.** Visible ear disease, organism identity, fumonisin occurrence, toxin concentration, and food/feed risk are different claims. | Curate species complex/taxonomy; distinguish field symptoms from species confirmation and fumonisin assay; source sampling and toxin-testing methods; mycotoxin specialist review. |
| `ear_rot_aspergillus` | Aspergillus ear rot | *Aspergillus flavus* | **Split disease from toxin.** Infection/colonization and aflatoxin contamination are related but not equivalent; visual appearance cannot quantify toxin. | Source organism identification, ear/grain sampling, validated aflatoxin method and matrix-specific interpretation separately; plant pathologist plus mycotoxin/food-safety review. |
| `ear_rot_gibberella` | Gibberella ear rot | *Fusarium graminearum* | **Taxonomy and toxin claims held.** Preserve anamorph/teleomorph and current species-complex context where sources require it. | Resolve accepted nomenclature; distinguish visible ear rot, species confirmation, DON/other toxin claims and regional occurrence; pathologist/mycotoxin review. |
| `ear_rot_diplodia` | Diplodia ear rot | *Stenocarpella maydis* | **P0 internal inconsistency.** Legacy card's lab-confirmation string names *Diplodia macrospora*, which EPPO treats under the distinct taxon *Stenocarpella macrospora*, not as a synonym of *S. maydis*. | Correct the mismatch only after claim-level source review; specify a validated organism-specific lab method. EPPO states visual examination alone is not appropriate for detection; refer suspect samples to a laboratory. Pathologist/lab review. |
| `charcoal_rot` | Charcoal rot | *Macrophomina phaseolina* | **Syndrome and host-stress claims held.** Need maize-specific evidence; do not import symptom or management claims from other crops without qualification. | Confirm current taxonomy; source root/stalk symptom claims, environmental associations, differential from other stalk rots and regional occurrence; pathologist review. |
| `common_smut` | Common smut | *Ustilago maydis* | **Unresolved diagnostic package.** Taxon label alone does not establish field recognition or differential accuracy. | Source gall morphology by organ/stage, teliospore/microscopy confirmation, seed/soil/residue epidemiology and management claims; pathologist review. |
| `head_smut` | Head smut | *Sphacelotheca reiliana* | **Nomenclature hold.** Legacy name requires current accepted-name/synonym reconciliation. | Verify accepted taxon and synonyms; distinguish systemic infection and reproductive-organ symptoms from common smut; source geographic occurrence and diagnostic protocol; pathologist review. |
| `anthracnose_stalk` | Anthracnose stalk rot | *Colletotrichum graminicola* | **Do not merge disease syndromes.** Foliar anthracnose, stalk rot, and pathogen detection require separate claims even where associated with the same species. | Resolve current taxonomic treatment; source stalk symptoms, internal discoloration, fruiting structures, stage, differential and lab confirmation; pathologist review. |
| `goss_wilt` | Goss's wilt | *Clavibacter michiganensis* subsp. *nebraskensis* | **Geographic transferability hold.** A legacy disease card is not evidence of Nigerian occurrence. | Verify current bacterial taxonomy; establish credible African/Nigerian occurrence or explicitly mark geography unconfirmed; source diagnostics and regulatory relevance; bacteriologist/plant pathologist review. |
| `stewarts_wilt` | Stewart's wilt | *Pantoea stewartii* | **Subspecies and vector specificity required.** Generic *Pantoea* identification is insufficient for a disease claim. | Resolve subspecies taxonomy, vector ecology, host and geographic scope; source validated detection method and differential; bacteriologist/entomologist review. |
| `bacterial_stalk_rot` | Bacterial stalk rot | *Erwinia chrysanthemi* | **P0 identity hold.** The legacy name is broad/dated; *Dickeya zeae* and historical *Erwinia chrysanthemi* pv. *zeae* nomenclature need careful reconciliation. Do not globally replace without organism-level evidence. | Trace original source and isolate identity; establish accepted taxon/synonyms; separate syndrome from causal-agent identification; validate lab protocol; bacteriologist review. |
| `msv` | Maize streak disease | Maize streak virus (MSV), missing in legacy causal-agent field | **P0 taxonomy/ecology package.** Nigerian historical isolate evidence exists, but isolates and grass-host infectivity vary. Vector competence is species- and isolate-dependent. | Add virus taxon and isolate-aware claims; link only evidenced *Cicadulina* vectors; distinguish virus detection, vector presence and maize-transmissible reservoir; current Nigeria surveillance; plant virologist + entomologist review. |
| `mln` | Maize lethal necrosis | Multi-virus syndrome, not one pathogen | **P0 representation correction.** Model MLN as synergistic co-infection of MCMV plus a cereal Potyvirus. The partner virus varies by region; East African SCMV patterns cannot be assumed for Nigeria. Legacy `MCMV + WCMV PCR` is not a universal protocol. | Represent syndrome separately from its component virus taxa; region-specific test panel; source current Nigeria occurrence before asserting presence; plant virologist + diagnostic lab review. |

### Important boundary

This ledger is a controlled curation decision register, not a set of fully written diagnostic cards. It intentionally does not invent symptom descriptions, treatment rates, disease prevalence, test sensitivity/specificity, or Nigerian occurrence where the assembled evidence does not support them.

## 4. P0 curation packets

### MZ10-P0-01 — Northern corn leaf blight identifier

- **Legacy card:** `nclb`
- **Curatable claim:** EPPO Global Database identifies *Exserohilum turcicum* as the preferred name and `SETOTU` as the EPPO code.
- **Source:** EPPO Global Database, taxon `SETOTU`, https://gd.eppo.int/taxon/SETOTU
- **Scope:** nomenclature/identifier only.
- **Not supported:** Nigerian occurrence, prevalence, image diagnosis, symptom specificity, management efficacy.
- **Proposed disposition:** accept the nomenclature correction after a curator captures the dated source record and checks the intended identifier field semantics.
- **Reviewer:** fungal plant pathologist.

### MZ10-P0-02 — Southern corn leaf blight name and synonym

- **Legacy card:** `sclb`
- **Curatable claim:** NCBI Taxonomy lists *Bipolaris maydis* as current name and *Cochliobolus heterostrophus* as a heterotypic synonym.
- **Source:** NCBI Taxonomy Browser, Taxonomy ID 5016, https://www.ncbi.nlm.nih.gov/Taxonomy/Browser/wwwtax.cgi?id=5016&mode=Info
- **Scope:** nomenclature and synonym mapping only.
- **Not supported:** Nigerian distribution, disease symptom criteria, diagnostic assay performance.
- **Proposed disposition:** retain both names with explicit preferred-name/synonym fields; resolve EPPO identifier independently before changing any code.
- **Reviewer:** fungal plant pathologist/taxonomist.

### MZ10-P0-03 — MLN syndrome representation

- **Legacy card:** `mln`
- **Curatable claim:** CIMMYT describes MLN as synergistic co-infection of MCMV and a cereal Potyvirus; the partner virus is not a universal fixed species.
- **Source:** CIMMYT MLN overview, https://mln.cimmyt.org/mln-overview/ and CIMMYT MLN technical manual, https://mln.cimmyt.org/wp-content/uploads/sites/39/2021/10/MLN-Disease-Management_Technical-Manual-CIMMYT.pdf
- **Scope:** syndrome architecture and regional variability.
- **Not supported:** MLN presence in Nigeria; any fixed Nigeria-specific virus pair; universal PCR panel.
- **Proposed disposition:** split component virus taxonomy from syndrome logic; require region-aware test selection and local surveillance evidence.
- **Reviewer:** plant virologist and accredited plant diagnostic laboratory representative.

### MZ10-P0-04 — *Stenocarpella* species mismatch

- **Legacy card:** `ear_rot_diplodia`
- **Curatable claims:** EPPO identifies *Stenocarpella maydis* as preferred name/code `DIPDMA`; EPPO separately identifies *Stenocarpella macrospora* as code `DIPDMC`, with *Diplodia macrospora* as a synonym of the latter.
- **Sources:** https://gd.eppo.int/taxon/DIPDMA/datasheet and https://gd.eppo.int/taxon/DIPDMC/
- **Scope:** taxonomy distinction. The legacy lab-confirmation string is inconsistent with the card's stated causal agent.
- **Additional diagnostic constraint:** EPPO's *S. maydis* datasheet states visual examination at production site is not an appropriate detection method and recommends laboratory testing.
- **Not supported:** a validated GAIA assay, local prevalence, or a field-photo confirmed pathogen diagnosis.
- **Proposed disposition:** block the current lab-confirmation field from operational use pending an organism-specific validated protocol and laboratory review.
- **Reviewer:** fungal plant pathologist and diagnostic laboratory representative.

### MZ10-P0-05 — Bacterial stalk rot identity

- **Legacy card:** `bacterial_stalk_rot`
- **Curatable issue:** legacy *Erwinia chrysanthemi* label is insufficiently specific; MZ-01 identified EPPO's *Dickeya zeae* record as relevant to maize-associated historical nomenclature.
- **Source lead:** EPPO Global Database, *Dickeya zeae*, https://gd.eppo.int/taxon/ERWIZE
- **Scope:** taxonomy investigation lead only.
- **Not supported:** a blanket replacement of all *Erwinia chrysanthemi* isolates with *Dickeya zeae*.
- **Proposed disposition:** retain unresolved identity until original isolate/source evidence is traced.
- **Reviewer:** bacterial plant pathologist/plant bacteriologist.

## 5. Claim-level evidence contract

Each claim is independently versioned. Do not attach one citation to a whole card and treat every statement as supported.

Required claim fields:

| Field | Requirement |
|---|---|
| `claim_id`, `claim_version` | Stable ID and immutable version |
| `claim_text` | One falsifiable proposition; avoid compound paragraphs |
| `claim_type` | Taxonomy, occurrence, symptom, differential, vector, epidemiology, test, management, nutrient response, toxin, etc. |
| `source_id` | Persistent source identity/version |
| `source_locator` | Exact page, section, table, figure, supplementary item, or database field |
| `supporting_passage` | Exact short passage or structured extraction with source location |
| `geography` | Country/state/site/coordinates only to the precision supported |
| `time_scope` | Observation/experiment dates separately from publication date |
| `host_context` | Variety/hybrid, organ, growth stage and production system when reported |
| `method_context` | Sampling frame, sample size, comparator, assay and identification method |
| `evidence_class` | Field survey, experiment, diagnostic validation, taxonomic reference, review, etc. |
| `limitations` | What the source does not establish |
| `contradictions` | Conflicting claims and unresolved discrepancies |
| `content_hash` | SHA-256 over canonical claim payload |
| `review_decision` | Independent reviewer decision bound to exact claim hash |
| `reviewer_scope` | Discipline and competence relevant to the claim |
| `review_timestamp` | Immutable review event timestamp |

Do not store copyrighted source chapters or articles wholesale. Retain bibliographic metadata, permitted short extracts, exact locators, and a faithful paraphrase.

## 6. Expert-review operating model

### 6.1 Required independent disciplines

| Reviewer role | Review scope |
|---|---|
| Maize fungal plant pathologist | Foliar, stalk, ear, smut and fungal taxonomy/symptom claims |
| Plant bacteriologist | Goss's wilt, Stewart's wilt, bacterial stalk rot, bacterial taxonomy and assays |
| Plant virologist | MSV, MLN syndrome, component-virus taxonomy and isolate-specific claims |
| Agricultural entomologist | Vector competence, insect-pathogen relationships and pest differential claims |
| Mycotoxin/food-safety specialist | Aflatoxin/fumonisin/DON claims, sampling, assay interpretation and standards |
| Accredited plant diagnostic laboratory representative | Sample chain-of-custody, validated test protocols, controls, assay limitations |
| Nigerian maize agronomist/extension specialist | Local production context, stage/organ interpretation, transferability and field workflow |

One reviewer may cover more than one role only where their documented qualifications support both scopes. A curator cannot approve their own claim. A second account controlled by the submitter is not independent review.

### 6.2 Reviewer credential gate

Before provisioning a reviewer in MZ-09:

1. Verify degree/professional qualification and relevant specialization.
2. Verify current or recent institutional affiliation independently.
3. Verify relevant maize/pathogen/diagnostic publication or laboratory experience.
4. Collect conflict-of-interest declaration.
5. Record reviewer scope and exclusions.
6. Have a GAIA evidence administrator approve the reviewer profile.
7. Bind the reviewer profile to the verified Supabase Auth UUID through trusted server-side administration.

MZ-09 reviewer registration is an identity binding mechanism, not credential verification. Do not create fictitious reviewers or use placeholder accounts to simulate independent sign-off.

### 6.3 Review decisions

Allowed decisions should be interpreted as follows:

- **accept:** claim is accurate within the exact stated scope and source support.
- **accept_with_qualification:** claim is usable only after narrowing geography, time, method, host, or wording.
- **revise:** claim is potentially supportable but must be rewritten and re-submitted under a new version/hash.
- **reject:** claim is unsupported, contradicted, taxonomically wrong, or unsafe.
- **defer:** reviewer lacks evidence or competence to decide; additional source or specialist required.

Every review must record rationale, reviewer scope, conflict declaration, and the exact claim hash reviewed. A positive review does not automatically promote the claim to `expert_reviewed`; lifecycle transition requires the separately governed promotion process.

## 7. Diagnostic and retrieval release gates

No disease card may enter active diagnostic retrieval merely because its name and causal agent have been populated.

Minimum gates:

1. **Identity:** taxon/syndrome model is coherent, with accepted names, synonyms and uncertainty represented.
2. **Evidence:** each consequential claim has exact source-to-claim provenance.
3. **Geography:** Nigeria/Africa occurrence claims are bounded by place, date and method.
4. **Differential:** lookalikes, co-infections and abiotic mimics are explicit; edges require evidence and reviewer rationale.
5. **Diagnostics:** field indicators are separated from laboratory confirmation; assay performance is not invented.
6. **Expert review:** relevant independent specialist accepts the exact claim version.
7. **Validation:** image/field/lab performance is evaluated on independently adjudicated cases, with difficult negatives and geographic/seasonal holdouts.
8. **Abstention:** insufficient evidence, poor image quality, unseen classes, mixed symptoms and missing views trigger abstention or escalation.
9. **Governance:** versioned data, audit trail, rollback and separately approved production promotion.

No 99% accuracy/confidence statement is permitted until representative, independently adjudicated holdout evaluation demonstrates calibrated performance for the relevant disease classes, regions, seasons, cultivars, devices and image conditions.

## 8. Recommended execution sequence

| Step | Work | Exit evidence |
|---|---|---|
| MZ10.1 | Freeze and export the 18 legacy disease cards with exact content hashes | Immutable baseline manifest |
| MZ10.2 | Resolve five P0 identity/representation issues | Source-linked taxonomy/syndrome claims and documented unresolved fields |
| MZ10.3 | Curate claim packages for the remaining 13 records | Claim-level source locators and explicit geographic limitations |
| MZ10.4 | Build separate source-backed disease differential clusters | Reviewed edge rationales; no speculative graph edges |
| MZ10.5 | Recruit and credential independent reviewers | Verified reviewer profiles, scope and conflict declarations |
| MZ10.6 | Submit claims through the staging MZ-09 API | Immutable review events tied to claim hashes |
| MZ10.7 | Revise claims and adjudicate disputes | Versioned decisions; unresolved claims remain pending |
| MZ10.8 | Design diagnostic validation cases | Independent labels, hard negatives, co-infections, mimics, geography and time splits |
| MZ10.9 | Seek explicit release approval | Signed release record and rollback-ready staging package |

### Immediate priority order

1. NCLB and SCLB nomenclature/identifier corrections.
2. MLN syndrome and virus-component representation.
3. *Stenocarpella maydis* versus *S. macrospora* mismatch and diagnostic method.
4. Bacterial stalk rot organism identity.
5. MSV isolate/vector/grass-reservoir claims.
6. Fusarium/Aspergillus/Gibberella disease-versus-mycotoxin separation.
7. Remaining fungal disease records and geographic evidence.
8. No disease-count expansion until the 18-card baseline is reconciled and the missing African/Nigerian conditions are independently sourced.

## 9. Explicit non-achievements and safety boundary

At this MZ-10 initial release:

- No human expert has reviewed or signed off on the claims.
- No reviewer accounts or review events have been created.
- No MZ-07 claim ledger has been imported into staging.
- No new maize disease card has been added.
- No legacy card has been corrected or promoted in production.
- No staging knowledge card or graph edge has been inserted.
- No embedding has been generated.
- No diagnostic benchmark or image accuracy test has been run.
- No 99% confidence/accuracy claim is justified.
- No claim of current Nigerian MLN, downy mildew, or other disease distribution has been made.

**MZ-10 status: initial scientific curation package complete; expert review execution and source-complete claim adjudication remain open.**

## 10. Core references and source boundaries

1. EPPO Global Database, *Exserohilum turcicum* (`SETOTU`): https://gd.eppo.int/taxon/SETOTU — nomenclature only.
2. NCBI Taxonomy, *Bipolaris maydis*, Taxonomy ID 5016: https://www.ncbi.nlm.nih.gov/Taxonomy/Browser/wwwtax.cgi?id=5016&mode=Info — nomenclature/synonym only.
3. CIMMYT, MLN Overview: https://mln.cimmyt.org/mln-overview/ — MLN syndrome and regional virus-pair context.
4. EPPO Global Database, *Stenocarpella maydis*: https://gd.eppo.int/taxon/DIPDMA/datasheet — taxonomy, biology and diagnostic caveat.
5. EPPO Global Database, *Stenocarpella macrospora*: https://gd.eppo.int/taxon/DIPDMC/ — separate taxon and *Diplodia macrospora* synonym.
6. EFSA (2022), *Pest categorisation of Stenocarpella maydis*: https://pmc.ncbi.nlm.nih.gov/articles/PMC9685344/ — peer-reviewed taxonomic/risk synthesis.
7. Bandyopadhyay et al. (2019), “Identifying and managing plant health risks for key African crops: maize”, DOI 10.19103/AS.2018.0043.08 — African crop-health synthesis; not current Nigerian surveillance.
8. Mesfin et al. (1992), “Studies of Maize Streak Virus Isolates from Grass and Cereal Hosts in Nigeria”, *Plant Disease* 76:789–795, DOI 10.1094/PD-76-0789 — historical Nigerian isolate study; full text remains outstanding in MZ-05.
9. Aliyu et al. (2021), Nigerian maize nutrient imbalance/DRIS study, *Scientific Reports* 11:16018 — experimental nutrient evidence; not validation of photo-only nutrient diagnosis.
10. Aliyu et al. (2022), Nigerian maize nutrient response study, *Environmental Research Letters* 17 064025 — field-trial response evidence; numeric rate discrepancy remains under MZ-06 hold.

**References are claim-specific.** Their presence in this bibliography does not mean every claim in a disease card has been supported or reviewed.

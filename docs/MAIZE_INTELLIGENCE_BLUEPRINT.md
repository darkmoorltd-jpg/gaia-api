# GAIA Maize Intelligence — Evidence-First Build Blueprint

**Status:** Research and curation specification; not a completed maize knowledge base.  
**Crop key:** `maize`  
**Scientific name:** `Zea mays`  
**Phase:** L4 Phase 1 — Anchor crop 1 of 8

## 1. Objective

Build a source-traceable, region-aware maize intelligence collection that supports identification, differential diagnosis, risk assessment, field scouting, laboratory confirmation, and integrated management.

The objective is not to maximize the number of disease labels. The objective is to maximize evidence quality, diagnostic discrimination, geographic relevance, and safe decision support.

A retrieved candidate, a model score, or a visually plausible match is not a confirmed diagnosis. GAIA must be able to return **insufficient evidence**, request additional views, recommend sampling, or refer the case for expert/laboratory confirmation.

## 2. Required knowledge domains

Each domain must have explicit coverage status: `not_started`, `in_progress`, `sourced`, `expert_reviewed`, `validated`, or `not_applicable_with_rationale`.

1. Crop identity, taxonomy, subspecies/groups where relevant, landraces, hybrids, varieties, seed traits, and host range.
2. Seed, seedling, root, crown, stalk, leaf, tassel, silk, ear, kernel, and post-harvest diseases.
3. Fungal, oomycete, bacterial, viral, phytoplasma, mollicute, and other documented pathogens.
4. Insect and arthropod pests, vectors, life stages, feeding signatures, and natural enemies.
5. Plant-parasitic nematodes and root-associated pests.
6. Nutrient deficiencies, toxicities, nutrient interactions, and soil chemistry.
7. Abiotic stress: drought, heat, cold, flooding, waterlogging, salinity, compaction, wind, hail, light, and chemical/herbicide injury.
8. Physiological and developmental disorders, including pollination and kernel-set problems.
9. Phenology and growth-stage ontology, with organ-specific susceptibility windows.
10. Differential diagnosis, symptom overlap, co-infection, pest–pathogen interactions, and lookalikes.
11. Field scouting, sampling, microscopy, culture, immunoassays, PCR/qPCR, toxin testing, and other fit-for-purpose laboratory methods.
12. Prevention, cultural controls, resistant varieties, biological controls, chemical options where locally registered, IPM, resistance stewardship, harvest, and storage.

## 3. Mandatory evidence contract

Every knowledge record must include:

- Stable `card_id`, crop key, category, accepted scientific name, common names, synonyms, and taxonomic authority where applicable.
- Claim-level source references, not just a bibliography attached to the whole crop.
- For each source: title, author/organization, publication year/date, URL/DOI/ISBN or persistent identifier, source type, access date, relevant page/section, and the exact claims it supports.
- Evidence status: `unreviewed`, `draft`, `sourced`, `expert_reviewed`, `validated`, or `deprecated`.
- Reviewer identity/role and review timestamp for expert-reviewed or validated content.
- Geographic scope and limits of transferability.
- Known uncertainty, conflicting evidence, missing data, and conditions under which the claim may not apply.
- Content version and content hash.

A source citation must support the specific claim. A source that merely mentions a pathogen does not automatically support symptom descriptions, prevalence, management efficacy, pesticide rates, resistance, or laboratory thresholds.

### Evidence hierarchy

Prefer, in order, where relevant:

1. Peer-reviewed primary research and systematic reviews.
2. International agricultural research organizations and authoritative crop-health manuals (e.g., CIMMYT, IITA, CGIAR, FAO).
3. National plant protection organizations, accredited diagnostic laboratories, and government agricultural agencies.
4. University extension and recognized plant pathology/entomology departments.
5. Reputable technical references with transparent authorship and citations.

Commercial material may be used as a lead, not as sole support for consequential diagnostic or treatment claims.

## 4. Maize record families

Do not collapse distinct entities into one generic card. Separate cards should represent distinct pathogens, pest species, disorders, nutrient conditions, and diagnostic procedures when their causal identity, symptoms, epidemiology, or management differ.

Suggested families:

- Disease/pathogen records, linked to symptom complexes and diagnostic tests.
- Pest/vector records, with life-stage-specific damage and vector relationships.
- Nutrient and abiotic disorder records, with soil/tissue testing context.
- Growth-stage and organ susceptibility records.
- Differential pairs/groups with explicit discriminators.
- Sampling and laboratory protocol records.
- Management intervention records, with jurisdiction, label, resistance, and safety constraints.

## 5. Diagnostic evidence and abstention

For image-supported diagnosis, record:

- Image view and plant organ.
- Growth stage and field context.
- Symptom location, geometry, colour, texture, distribution, progression, and severity.
- Presence/absence of pathogen signs, pest bodies, frass, honeydew, galls, spores, or other discriminators.
- Contradictory findings and missing views.
- Whether laboratory confirmation is recommended or required.

Never infer pathogen identity from a nonspecific symptom alone. Do not present a heuristic retrieval score as a disease probability. Do not display 99% confidence unless an independently adjudicated and representative holdout evaluation demonstrates calibrated performance for the relevant crop, condition, geography, and image/context distribution.

## 6. Initial source register

These are starting references for discovery and curation. Each individual claim must still be checked against the relevant source passage and recorded at claim level.

| Source | Scope / use |
|---|---|
| CIMMYT, *Maize Diseases: A Guide for Field Identification*, 4th ed. (2004) | Broad field identification reference covering more than 50 fungal, bacterial, viral, and mollicute diseases. https://knowledgecenter.cimmyt.org/bib/45276 |
| IITA chapter, *Identifying and managing plant health risks for key African crops: maize* | African crop-health context; disease and insect pest inventory. https://biblio.iita.org/documents/S19InbkBandyopadhayIdentifyingNothomNodev.pdf |
| APS, *Compendium of Corn Diseases*, 4th ed. | Broad taxonomy of infectious diseases, nematodes, mycotoxins, and abiotic disorders. https://my.apsnet.org/APSStore/APSStore/Product-Detail.aspx?WebsiteKey=2661527a-8d44-496c-a730-8cfeb6239be7&iProductCode=44921KIT |
| USDA APHIS, Appendix C: Common Diseases and Insect Pests of Maize | Organ-based disease and pest inventory; use as a discovery index, then verify current nomenclature. https://www.aphis.usda.gov/sites/default/files/04_12101r_ea.pdf |
| CIMMYT / IPNI, *Guide to Nutrient Deficiency Symptoms* | Maize nutrient deficiency symptom references. https://srfsi.cimmyt.org/wp-content/uploads/sites/53/2021/06/99-Guide-for-Nutrient-Deficiency-Symptoms.pdf |
| Penn State Extension, *Not Every Spot Is the Same: Identifying Corn Leaf Diseases* | Differential identification and lookalikes for foliar disease. https://extension.psu.edu/not-every-spot-is-the-same-identifying-corn-leaf-diseases |
| University of Arkansas Extension, *Corn Diseases* | Field symptom comparisons and management context for several major diseases. https://www.uaex.uada.edu/farm-ranch/pest-management/plant-disease/corn.aspx |

## 7. Existing maize manifest — mandatory audit before promotion

The current legacy maize manifest is a starter index, not a complete or validated knowledge collection. It contains useful candidate records but must not be treated as authoritative without review.

Known audit flags to resolve before records can move beyond `unreviewed`:

- Maize lethal necrosis must represent the documented co-infection combinations accurately and regionally; do not encode a generic virus pair without a source.
- Bacterial stalk rot taxonomy is too broad/possibly outdated in the current starter entry; resolve accepted names and synonyms against current authoritative sources.
- Southern corn leaf blight nomenclature should distinguish accepted pathogen names from historical sexual-stage synonyms.
- Fusarium/Gibberella and Diplodia/Stenocarpella naming requires explicit accepted-name and synonym fields.
- The maize weevil / larger grain borer entries need full lifecycle, damage, storage conditions, sampling, and management evidence.
- The current aflatoxin entry's numeric threshold must not be generalized. Thresholds depend on jurisdiction, commodity use, sampling plan, and regulatory standard; cite the exact applicable standard or omit the number.
- The current manifest's lab-confirmation strings are placeholders, not validated protocols. Replace them with organism-appropriate sampling, test method, limitations, and accredited-lab context.
- The current set under-represents African maize pests and diseases, including regionally important stem borers, downy mildews, maize streak disease/vector ecology, storage pests, and other locally documented problems. Coverage must be established from African evidence, not inferred from North American references.

## 8. Work sequence and release gates

### MZ-01 — Inventory and taxonomy audit
- Export all existing maize cards, edges, and manifest rows.
- Resolve accepted names, synonyms, causal-agent identity, category, and crop/host relationships.
- Flag unsupported, duplicate, ambiguous, or obsolete records.
- No automatic evidence-status promotion.

### MZ-02 — Coverage matrix
- Map records against the 12 knowledge domains, plant organs, growth stages, and target geographies.
- Record gaps as gaps; do not interpret missing records as absence of a threat.

### MZ-03 — Source-backed curation
- Create claim-level source records.
- Separate global evidence from African and Nigeria-specific evidence.
- Record conflicting evidence and source limitations.

### MZ-04 — Differential and diagnostic protocols
- Build lookalike groups and explicit positive/negative discriminators.
- Define additional image views and when field or laboratory confirmation is necessary.
- Add abstention rules for insufficient evidence and mixed infections.

### MZ-05 — Expert review
- Have qualified maize pathologists, entomologists, agronomists, and soil/nutrition specialists review the relevant record families.
- Record reviewer role, scope, decision, and date.

### MZ-06 — Retrieval and evaluation
- Build adjudicated maize cases with difficult negatives, co-infections, abiotic mimics, regional variation, and image-quality failures.
- Measure recall@k, precision@k, MRR/nDCG, class-wise sensitivity/specificity, calibration, abstention quality, and subgroup performance.
- Keep train/development/holdout data separated by source, farm/site, and time to limit leakage.

### MZ-07 — Promotion
- Only source-backed, reviewed, versioned records may be promoted to production retrieval.
- Keep a reproducible staging-to-production data promotion process.
- Release only after tests, expert sign-off, and benchmark gates pass.

## 9. Definition of done

Maize Intelligence is not done when a list of disease names exists. It is ready for a defined release only when:

- The coverage matrix is complete or every gap is explicitly documented.
- Every consequential claim has traceable evidence.
- Taxonomy and synonyms have been reviewed.
- Differential and sampling logic are testable.
- Expert review is recorded.
- Retrieval and end-to-end diagnostic performance are evaluated on an independent holdout.
- Confidence is calibrated and the system abstains appropriately.
- Management advice is jurisdiction-aware and does not invent pesticide registrations, doses, or legal thresholds.
- Versioned data can be reproduced, audited, rolled back, and promoted safely.

**Commercial reality:** traceable evidence is foundational governance, not by itself a billion-dollar moat. Durable advantage comes from proprietary, consented field data; expert-adjudicated outcomes; reliable performance across regions and seasons; farmer and extension workflows; distribution; and measurable economic impact.

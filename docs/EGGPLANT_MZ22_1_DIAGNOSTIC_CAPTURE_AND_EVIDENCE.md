# MZ-22.1 — Eggplant diagnostic intelligence

**Crop:** farmer-declared *Solanum melongena*. **Status:** draft implementation; not certified, deployed or diagnostic authority.

## Scope
- 19 crop-namespaced capture views spanning whole plant, seedling/transplant, leaves, stem, roots, flowers, fruit, fruit flesh and field pattern.
- Eight disease/syndrome discovery packets; eight nutrient leads; six abiotic stress leads; six quarantined pest/root-pest observation leads.
- Organ-specific required views and image-quality profiles.
- No image-based cultivar identification, pathogen/species attribution, definitive diagnosis, treatment authority or pesticide recommendation.

## Evidence limitations
References are international extension and technical sources used to seed discovery leads. They do not establish disease prevalence, cultivar susceptibility, diagnostic sensitivity/specificity or management suitability in Nigeria. The bundle is unreviewed. Local plant pathologists, entomologists and agronomists must review each claim and sources before promotion.

## Required gates
1. API integration and crop-isolation regression tests.
2. Mobile capture profile integration and TypeScript/Expo validation.
3. Review generated schema and migration; apply only to secured staging with staging-only credentials.
4. Synthetic image tests for upload, view completeness, quality rejection, retake, aggregation, abstention and cross-crop isolation.
5. Independent Nigerian expert review and a representative, independently labelled benchmark.
6. Production certification only after all gates pass. Passing CI is not scientific validation.

## Starter references
- UF/IFAS Eggplant Plant Disease Management Guide: https://ask.ifas.ufl.edu/publication/pg047
- UC ANR Eggplant Pest Management Guidelines: https://ipm.ucanr.edu/legacy_assets/PDF/PMG/pmgeggplant.pdf
- Kansas State University Pepper & Eggplant Disease Guide: https://extension.k-state.edu/foodsafety/produce/resources/docs/peppereggplantdisease.pdf
- Kerala Agricultural University Brinjal guide: https://old.celkau.in/Crops/Vegetables/Brinjal/brinjal.aspx
- Infonet Biovision Eggplant guide: https://www.infonet-biovision.org/crops-fruits-vegetables/eggplant-revised

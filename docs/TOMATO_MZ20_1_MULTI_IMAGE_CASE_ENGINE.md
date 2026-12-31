# MZ-20.1 — Tomato multi-image case engine

**Crop:** Tomato (*Solanum lycopersicum*)  
**Status:** Draft implementation; not certified, not deployed, and not diagnostic authority.

## Scope
- 18 tomato-namespaced capture views across whole plant, seedling/transplant, leaf, stem, root, flower, fruit, field pattern.
- Organ-specific required-view sets and capture quality profiles.
- Ten disease/pest/syndrome discovery packets, eight nutrient leads and five abiotic leads.
- Draft leads remain quarantined and unreviewed. They cannot produce a diagnosis, pathogen/species attribution, ranking, or treatment recommendation.
- Existing multi-image case engine, private storage, ownership, retake and abstention controls are reused.

## Scientific boundary
Bacterial wilt is a syndrome-level *Ralstonia* species-complex lead; Fusarium wilt, leaf spots, blights, fruit rots and virus-like symptoms require differential testing. A photograph cannot confirm a pathogen, pathovar, virus, or nematode species. Root-knot lead requires root examination and nematode extraction. Soil/tissue tests are required before nutrient conclusions.

## Evidence sources
- NAERLS National Farmers Help Line — tomato diseases: https://nfhl.naerls.gov.ng/index.php?action=overview
- NIHORT — wilt-tolerant tomato research programme: https://nihort.gov.ng/wp-content/uploads/2026/12/ANNUAL-REPORT-2017-2019.pdf
- NAERLS — heat-tolerant tomato production: https://naerls.gov.ng/wp-content/uploads/2022/11/Heat-Tolerant-Tomato-Production-Under-Irrigation.pdf
- Agriculture Nigeria — tomato pests and diseases: https://www.agriculturenigeria.com/pests-and-diseases-of-tomatoes/
- Texas A&M Plant Disease Handbook — tomato: https://plantdiseasehandbook.tamu.edu/food-crops/vegetable-crops/tomato/

Sources are extension/research starting points, not an expert-reviewed diagnostic corpus. Verify nomenclature, local relevance, and each claim independently before any future promotion.

## Release gates
1. Unit tests and API CI.
2. Migration and crop-tag check on secured staging only.
3. Synthetic upload, crop isolation, multi-view aggregation, retake/abstention tests.
4. Independent plant-pathology review and benchmark before diagnostic authority.

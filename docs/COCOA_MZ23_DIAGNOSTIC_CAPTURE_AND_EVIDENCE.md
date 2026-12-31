# MZ-23 — Cocoa diagnostic capture and evidence

**Crop:** Theobroma cacao. **Status:** draft implementation; not certified, deployed or diagnostic authority.

## Capture coverage
- `cocoa_whole_tree` — whole_plant
- `cocoa_canopy` — canopy
- `cocoa_young_leaf` — leaf
- `cocoa_mature_leaf` — leaf
- `cocoa_leaf_underside` — leaf
- `cocoa_leaf_lesion_closeup` — leaf
- `cocoa_swollen_shoot` — shoot
- `cocoa_stem_canker_external` — stem
- `cocoa_stem_canker_margin` — stem
- `cocoa_bark_cross_section` — stem
- `cocoa_flower_cushion` — flower
- `cocoa_cherelle` — pod
- `cocoa_immature_pod` — pod
- `cocoa_mature_pod` — pod
- `cocoa_pod_lesion_closeup` — pod
- `cocoa_pod_cross_section` — pod_flesh
- `cocoa_root_collar` — root
- `cocoa_root_washed` — root
- `cocoa_field_pattern` — field

## Discovery leads
- Black pod disease — Phytophthora spp.. Quarantined; image evidence is not pathogen confirmation.
- Cocoa swollen shoot disease — Cacao swollen shoot badnavirus complex. Quarantined; image evidence is not pathogen confirmation.
- Phytophthora stem canker — Phytophthora spp.. Quarantined; image evidence is not pathogen confirmation.
- Thread blight — Marasmiellus scandens. Quarantined; image evidence is not pathogen confirmation.
- Pink disease — Erythricium salmonicolor. Quarantined; image evidence is not pathogen confirmation.
- Cocoa anthracnose — Colletotrichum spp.. Quarantined; image evidence is not pathogen confirmation.

## Evidence limitations
Sources seed observation leads only. They do not establish Nigerian prevalence, cultivar susceptibility, diagnostic sensitivity/specificity or management suitability. Local plant pathologist/agronomist review and an independently labelled benchmark are mandatory before promotion.

## Release gates
1. API/mobile integration and crop-isolation regression tests.
2. Synthetic tests for capture completeness, quality rejection, retake, aggregation and abstention.
3. Independent Nigerian expert review of each claim and source.
4. Representative, independently labelled holdout benchmark.
5. Production release only after all gates pass.

## References
- Manual for Cocoa Extension in Ghana: https://cgspace.cgiar.org/server/api/core/bitstreams/48c5a0b9-c71b-4c86-9869-e76f5f0d0ea8/content
- Ghana Cocoa Board Integrated Pest Management Plan: https://cocobod.gh/resource_files/integrated-pest-management-plan-for-the-ghana-tree-crop-diversification-project.pdf
- International Cocoa Organization: Pests & Diseases: https://www.icco.org/pests-diseases/

# MZ-23 — Millet diagnostic capture and evidence

**Crop:** Pennisetum glaucum (syn. Cenchrus americanus). **Status:** draft implementation; not certified, deployed or diagnostic authority.

## Capture coverage
- `millet_whole_plant` — whole_plant
- `millet_seedling` — seedling
- `millet_upper_leaf` — leaf
- `millet_lower_leaf` — leaf
- `millet_leaf_underside` — leaf
- `millet_leaf_lesion_closeup` — leaf
- `millet_stem_base` — stem
- `millet_stem_cross_section` — stem
- `millet_root_washed` — root
- `millet_tiller_cluster` — tiller
- `millet_boot_stage` — panicle
- `millet_panicle_full` — panicle
- `millet_panicle_closeup` — panicle
- `millet_floret_closeup` — floret
- `millet_grain_closeup` — grain
- `millet_field_pattern` — field
- `millet_seed_lot` — seed

## Discovery leads
- Pearl millet downy mildew — Sclerospora graminicola. Quarantined; image evidence is not pathogen confirmation.
- Pearl millet ergot — Claviceps fusiformis. Quarantined; image evidence is not pathogen confirmation.
- Pearl millet smut — Moesziomyces penicillariae. Quarantined; image evidence is not pathogen confirmation.
- Pearl millet rust — Puccinia penniseti. Quarantined; image evidence is not pathogen confirmation.

## Evidence limitations
Sources seed observation leads only. They do not establish Nigerian prevalence, cultivar susceptibility, diagnostic sensitivity/specificity or management suitability. Local plant pathologist/agronomist review and an independently labelled benchmark are mandatory before promotion.

## Release gates
1. API/mobile integration and crop-isolation regression tests.
2. Synthetic tests for capture completeness, quality rejection, retake, aggregation and abstention.
3. Independent Nigerian expert review of each claim and source.
4. Representative, independently labelled holdout benchmark.
5. Production release only after all gates pass.

## References
- ICRISAT Style Guide: pearl millet and sorghum diseases: https://oar.icrisat.org/10794/1/ICRISAT%20Style%20Guide.pdf
- ICAR-AICRP on Pearl Millet: Pathological management: https://www.aicpmip.res.in/pathogolical.html
- Infonet Biovision: Millet crop guide: https://modules.oc4d.org/en-infonet/export/print%24ct%24132%24crops.html

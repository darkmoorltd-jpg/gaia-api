# MZ-23 — Sorghum diagnostic capture and evidence

**Crop:** Sorghum bicolor. **Status:** draft implementation; not certified, deployed or diagnostic authority.

## Capture coverage
- `sorghum_whole_plant` — whole_plant
- `sorghum_seedling` — seedling
- `sorghum_upper_leaf` — leaf
- `sorghum_lower_leaf` — leaf
- `sorghum_leaf_underside` — leaf
- `sorghum_leaf_lesion_closeup` — leaf
- `sorghum_stem_base` — stem
- `sorghum_stem_split` — stem
- `sorghum_root_washed` — root
- `sorghum_tiller_cluster` — tiller
- `sorghum_boot_stage` — panicle
- `sorghum_panicle_full` — panicle
- `sorghum_panicle_closeup` — panicle
- `sorghum_floret_closeup` — floret
- `sorghum_grain_closeup` — grain
- `sorghum_field_pattern` — field
- `sorghum_seed_lot` — seed

## Discovery leads
- Sorghum anthracnose — Colletotrichum graminicola. Quarantined; image evidence is not pathogen confirmation.
- Sorghum downy mildew — Peronosclerospora sorghi. Quarantined; image evidence is not pathogen confirmation.
- Sorghum grain mould complex — Multiple fungi including Fusarium and Curvularia spp.. Quarantined; image evidence is not pathogen confirmation.
- Sorghum ergot — Claviceps africana. Quarantined; image evidence is not pathogen confirmation.
- Sorghum smut complex — Sporisorium spp.. Quarantined; image evidence is not pathogen confirmation.
- Sorghum rust — Puccinia purpurea. Quarantined; image evidence is not pathogen confirmation.

## Evidence limitations
Sources seed observation leads only. They do not establish Nigerian prevalence, cultivar susceptibility, diagnostic sensitivity/specificity or management suitability. Local plant pathologist/agronomist review and an independently labelled benchmark are mandatory before promotion.

## Release gates
1. API/mobile integration and crop-isolation regression tests.
2. Synthetic tests for capture completeness, quality rejection, retake, aggregation and abstention.
3. Independent Nigerian expert review of each claim and source.
4. Representative, independently labelled holdout benchmark.
5. Production release only after all gates pass.

## References
- ICRISAT improved production technologies for rainy season sorghum: https://oar.icrisat.org/2394/1/Improved-production-technologies-for-rainy.pdf
- ICRISAT Style Guide: sorghum diseases: https://oar.icrisat.org/10794/1/ICRISAT%20Style%20Guide.pdf
- Millets Research Institute: sorghum disease symptoms: https://www.millets.res.in/farmer/2025/Millets_chalisa/English/2Millets_chalisa_kharif_sorghum.pdf
- African Organic Agriculture: Sorghum: https://www.accessagriculture.org/sites/default/files/2025-12/FiBL%20African%20Organic%20Agriculture%20-%20Sorghum.pdf

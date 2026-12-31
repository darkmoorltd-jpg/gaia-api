# MZ-19.1 — Yam (*Dioscorea* spp.) multi-image diagnostic foundation

**Status:** implementation draft; scientific claims quarantined; not diagnostic-release eligible.

## Scope implemented in this milestone draft
- Explicit species scope: *D. rotundata*, *D. alata*, *D. cayenensis*, *D. dumetorum*, *D. bulbifera*, and unknown. Species is farmer-declared or independently reviewed; the image engine does not infer species.
- 19 crop-namespaced views across vine, stem, leaf, root, tuber, tuber flesh, field and storage.
- Organ-specific required-view rules and capture quality profiles.
- Six draft claim packets: anthracnose syndrome; virus-associated mosaic/distortion syndrome; nematode-associated dry-rot syndrome; root-knot nematode damage; tuber rot syndrome; insect-pest injury syndrome.
- Eight nutrient and five abiotic discovery leads, all unreviewed.
- Crop-specific laboratory escalation for viral syndromes, tuber rot/nematodes and pest identity.
- Database view-tag migration authored but not applied to any environment.

## Scientific boundaries
- Anthracnose symptoms do not establish *Colletotrichum* species. Older species labels and species-complex taxonomy require current expert review.
- Mosaic and distortion are symptom syndromes, not proof of Yam mosaic virus or any single virus. Use validated assays selected for species and region.
- Dry rot, root-knot injury and microbial tuber rot are distinct but may coexist. Visual inspection cannot identify nematode or pathogen species.
- Tuber mould appearance cannot establish mycotoxin presence or concentration.
- Nutrient and abiotic leads require field context, soil/tissue tests and measured properties.
- No treatment recommendation, diagnosis ranking, probability or definitive diagnosis is enabled.

## Reference registry
The versioned JSON packet bundle records source identifiers, URLs and limitations. Core sources include IITA's yam crop overview; a peer-reviewed Nigerian anthracnose survey; IITA's West African yam seed systems publication; the Annual Review of Phytopathology review on plant-parasitic nematodes in sub-Saharan Africa; and the Plant Pathology review on Nigerian seed-yam health.

## Image dataset gate
No external image dataset is assumed available, licensed or validated. Before model benchmarking:
1. Obtain written access and permitted-use terms from the dataset owner.
2. Record original source, collection protocol, consent/license and provenance per image.
3. Capture species, region, growth stage, organ, view, symptom and laboratory result where applicable.
4. Require independent expert labels and adjudication; pathogen-specific labels require appropriate lab evidence.
5. Split by farm/trial and acquisition event to prevent near-duplicate leakage.
6. Publish class balance, inter-rater agreement, sensitivity/specificity, abstention and out-of-distribution results.

## Deployment and validation boundary
This branch is isolated from `main`. No database migration has been applied, no staging or production data has been modified, and no mobile integration or live end-to-end test has been performed. The staging security/certification gate remains a separate prerequisite. This implementation must not be merged into a production auto-deploy path until that gate is cleared.

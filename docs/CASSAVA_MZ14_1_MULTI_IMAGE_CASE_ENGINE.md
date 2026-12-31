# MZ-14.1 — Cassava multi-image diagnostic integration

## Scope
Cassava (*Manihot esculenta*) is integrated into the persistent multi-image diagnostic case engine. This milestone adds capture configuration and quarantined discovery evidence; it does not enable definitive diagnosis.

## Capture profiles
All 13 view tags are namespaced with `cassava_`:
- `cassava_whole_plant`
- `cassava_upper_leaf`, `cassava_lower_leaf`, `cassava_leaf_closeup`
- `cassava_petiole_axil`
- `cassava_green_stem_external`, `cassava_woody_stem_canker`
- `cassava_stem_cutting_buds`
- `cassava_root_system`
- `cassava_storage_root_exterior`, `cassava_storage_root_cross_section`, `cassava_root_rot_closeup`
- `cassava_field_pattern`

The matrix distinguishes leaves, petioles, stems, planting material, roots, storage roots and field pattern. A cassava storage root is botanically a tuberous root; UI and documentation should not call it a true tuber.

Each view has explicit short-edge resolution, sharpness and glare thresholds. Glare rejection remains controlled by the existing feature flag. Quality checks do not verify species, crop identity, organ identity or disease.

## Draft evidence bundle
Five disease/syndrome packets are quarantined:
1. Cassava mosaic disease.
2. Cassava bacterial blight.
3. Cassava anthracnose disease.
4. Cassava root rot syndrome.
5. Cassava bud necrosis / planting-material bud damage.

Eight nutrient and five abiotic discovery leads are also included as draft-only observations. They are not seeded into the production knowledge base and are not diagnostic claims.

The root-rot packet deliberately models a syndrome with multiple possible causes. It does not infer a single pathogen from a root photograph. Pathogen species/pathovar attribution requires appropriate laboratory evidence. Cassava mosaic visual features likewise do not identify virus species or prove infection.

Source registry includes IITA reference/field guides, an IITA root-rot review, and Nigerian NAERLS extension material. Source references are evidence provenance, not independent expert approval or proof of local prevalence.

## Release safeguards
- Cassava views are isolated from maize and rice view tags at the API boundary.
- The database view-tag constraint is extended by migration `202612310008_mz14_1_cassava_capture_view_tags.sql`.
- Draft cassava claims keep the diagnostic release gate closed, even if a retrieval pack claims its own gate is open.
- L5 remains observation-only; no diagnosis, ranking, probability or treatment authority is added.
- Laboratory and field confirmation remain separate from image observations.

## Validation boundary
CI regression tests cover tag isolation, crop-specific required views, quality-profile coverage, draft evidence loading, structured differential coverage and the fail-closed release gate. These are automated tests, not live Supabase Storage persistence or physical-device tests. Do not mark MZ-14.1 fully operational until the migration is applied to staging and a synthetic live image-upload/analysis roundtrip is verified.

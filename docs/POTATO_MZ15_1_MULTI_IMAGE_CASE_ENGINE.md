# MZ-15.1 — Irish potato multi-image diagnostic integration

## Crop identity and scope
This milestone adds Irish potato (*Solanum tuberosum*) to the persistent crop diagnostic case engine. It is distinct from sweet potato (*Ipomoea batatas*), which is not included here.

The work adds crop-scoped capture requirements, image-quality profiles, view-specific quarantined evidence, structured differentials, laboratory escalation rules and regression tests. It does not enable definitive diagnosis.

## Fourteen capture views
- Canopy: `potato_whole_plant`
- Leaves: `potato_upper_leaf`, `potato_lower_leaf`, `potato_leaf_underside`, `potato_lesion_closeup`
- Stems: `potato_stem_base`, `potato_stem_cross_section`
- Roots: `potato_root_system`
- Planting material: `potato_seed_tuber_sprouts`
- Tubers: `potato_tuber_exterior`, `potato_tuber_eye_closeup`, `potato_tuber_cross_section`, `potato_tuber_rot_closeup`
- Field: `potato_field_pattern`

Each view has explicit short-edge pixel, sharpness and glare thresholds. Required views are organ-specific; a tuber investigation requires exterior and cross-section evidence plus a rot close-up.

## Draft claim packets
Five disease/syndrome packets are included:
1. Late blight — classified as an oomycete disease, not a true fungus.
2. Early blight.
3. Blackleg and bacterial soft rot complex — no species-level attribution from images.
4. Bacterial wilt / brown rot syndrome — latent infection and internal vascular symptoms are explicitly considered.
5. Fusarium dry rot syndrome — storage-stage symptoms and mixed/secondary decay limitations are retained.

The bundle includes source references from Cornell Cooperative Extension, Oregon State University Extension, CABI's Nigeria potato production guidance, AHDB, UC ANR, the British Society for Plant Pathology, FAO/IPGRI, FAO post-harvest material and UNECE. References support bounded symptom descriptions; they are not independent expert review or evidence of local prevalence.

Six nutrient and five abiotic discovery leads are included as unreviewed draft observations. They are not seeded into the knowledge base and cannot establish a nutrient or abiotic diagnosis.

## Diagnostic safeguards
- Potato capture tags are namespaced and isolated from maize, rice and cassava.
- The SQL migration extends the existing allowed view-tag constraint.
- Draft potato leads force the definitive diagnostic release gate closed.
- Late blight has a separate oomycete laboratory escalation.
- Pectobacterium/Dickeya blackleg-soft rot symptoms remain a bacterial complex; species cannot be visually inferred.
- Bacterial wilt/brown rot requires laboratory and phytosanitary confirmation where consequential.
- L5 remains observation-only; no diagnosis, ranking, probability or treatment authority is added.

## Validation boundary
CI tests cover crop-view isolation, quality-profile coverage, required views, evidence loading, differential domains, laboratory escalation and fail-closed release behavior. These tests do not prove live Supabase Storage persistence, real image quality performance, mobile-device capture or expert validity.

Migration `202612310009_mz15_1_potato_capture_view_tags.sql` must be applied to staging before live synthetic-image testing. Production database state remains unchanged until an independently reviewed rollout.

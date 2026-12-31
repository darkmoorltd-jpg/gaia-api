# MZ-16.1 — Sweet potato multi-image diagnostic integration

## Crop identity
Sweet potato is *Ipomoea batatas*. It is distinct from Irish potato (*Solanum tuberosum*). This milestone adds sweet potato to the crop-scoped multi-image case engine using GAIA canonical crop key `sweet_potato`.

## Fifteen capture views
- Canopy: `sweetpotato_whole_plant`
- Leaves: `sweetpotato_upper_leaf`, `sweetpotato_lower_leaf`, `sweetpotato_leaf_underside`, `sweetpotato_leaf_lesion_closeup`
- Vines: `sweetpotato_vine_base`, `sweetpotato_vine_cross_section`, `sweetpotato_petiole_node`
- Fibrous roots: `sweetpotato_fibrous_root_system`
- Storage roots: `sweetpotato_storage_root_exterior`, `sweetpotato_storage_root_cross_section`, `sweetpotato_root_damage_closeup`
- Field and propagation/storage context: `sweetpotato_field_pattern`, `sweetpotato_planting_vine_cutting`, `sweetpotato_storage_root_storage`

Each view has explicit pixel, sharpness and glare thresholds. These are engineering capture-quality heuristics, not scientifically calibrated diagnostic thresholds. Organ-specific required views remain bounded by the case engine's current eight-image cap.

## Draft disease and pest claim packets
1. Sweetpotato virus disease complex (SPVD): associated with synergistic SPCSV + SPFMV co-infection; images cannot establish either virus.
2. Sweetpotato weevil damage (*Cylas* spp.): tunnels and feeding injury; species identification requires specimen-based examination.
3. Alternaria leaf, petiole and vine blight complex: species-level identification requires laboratory evidence.
4. Root-knot nematode damage (*Meloidogyne* spp.): root galls/cracking are not specific; extraction and identification required.
5. Storage-root rot syndrome: multiple fungi/bacteria and postharvest factors can overlap.
6. Soil rot / pox syndrome: *Streptomyces ipomoeae* is one documented cause; no local occurrence is inferred.

Eight nutrient and five abiotic leads are included as unreviewed discovery prompts only. They are not seeded into the KB and cannot authorize a diagnosis.

## Safeguards
- Sweet potato tags are namespaced and isolated from maize, rice, cassava and Irish potato.
- All claim packets and discovery leads remain draft/quarantined.
- L5 remains observation-only. No diagnosis, candidate ranking, probability or treatment authority is added.
- Definitive release remains closed for sweet potato.
- Visual symptoms do not establish virus, bacterial, fungal, nematode or weevil species.
- Geographic occurrence and local prevalence are not inferred from non-Nigerian sources.

## Source registry
- CIP, Sweetpotato Pests and Diseases: https://cipotato.org/sweetpotato/sweetpotato-pests-and-diseases/
- CIP, Diseases of Sweetpotato (2023): https://cipotato.org/publication/diseases-of-sweetpotato/
- IITA, Sweetpotato in West Africa: https://biblio.iita.org/documents/S09InbkAkorodaSweetpotatoNothomNodev.pdf
- IITA, Integrated Pest Management in Tropical Regions: https://biblio.iita.org/documents/S17InbkLeggIntegratedNothomNodev.pdf
- WSU Extension, Sweetpotato Pests and Diseases: https://vegetables.wsu.edu/sweetpotato-pests-and-diseases/
- Texas A&M AgriLife, Sweet Potato Plant Disease Handbook: https://plantdiseasehandbook.tamu.edu/food-crops/vegetable-crops/sweet-potato/
- CIP, Sweetpotato: Major pests, diseases, and nutritional disorders: https://cgspace.cgiar.org/items/9c810720-c9b5-4598-b779-169560077c35

These sources bound the draft symptom language; they are not independent expert validation, a Nigerian prevalence survey or permission to issue definitive diagnoses.

## Validation boundary
This milestone must pass CI and be reviewed before its staging migration is applied. Live Storage, real-image quality, mobile-to-API and expert validation remain separate gates. Production database changes are not part of MZ-16.1.

# MZ-21.1 — Pepper diagnostic capture and evidence architecture

**Crop scope:** farmer-declared *Capsicum* species; no photo-based species confirmation.  
**Status:** draft implementation; not certified, not deployed, and not diagnostic authority.

## Capture matrix
18 pepper-namespaced views cover whole plant, seedling/transplant, upper/lower leaf, leaf underside, lesions, leaf curl, stem exterior/cross-section, washed roots, flowers, green/ripe fruit, fruit lesions, calyx attachment, fruit cross-section and field pattern. Organ-specific required-view sets and quality profiles are defined in `app/services/pepper_diagnostics.py`.

## Draft evidence packets
Eight disease/syndrome discovery packets cover anthracnose-like lesions, bacterial spot-like lesions, bacterial wilt syndrome, Phytophthora blight, Cercospora-like leaf spot, virus-like mosaic, leaf-curl syndrome and fruit rot/blossom-end differential. Eight nutrient leads and six abiotic leads are included. Five pest leads are surfaced only as quarantined observation leads. They cannot assign insect species or trigger control recommendations; independent entomology review is required before promotion.

## Scientific safeguards
- Farmer-declared *Capsicum* species is metadata, not image-verified taxonomy.
- No pathogen, virus, nematode, insect species, pathovar or cultivar attribution from photographs.
- Nutrient conclusions require representative soil and tissue analysis.
- Fruit rot, blossom-end rot, sunscald and secondary colonisation must remain differential possibilities.
- Draft claims are quarantined; no diagnosis ranking, treatment authority, pesticide recommendation or spray schedule.
- Independent Nigerian plant-pathology and entomology review and a representative benchmark are mandatory before promotion.

## References and limitations
The NAERLS National Farmers Help Line portal is a Nigerian extension starting point, not a pepper-specific diagnostic key. UC IPM pepper guidelines provide a technical research starting point but reflect California production conditions. Each claim must be checked against primary literature and local extension evidence before review approval.

## Release gates
1. API unit and regression tests.
2. Review generated schema and SQL migration.
3. Apply migration only to secured staging after allowlist and staging-only credentials are verified.
4. Synthetic image upload, crop isolation, multi-view aggregation, retake and abstention tests.
5. Independent expert review and benchmark before any diagnostic authority.

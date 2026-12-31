# MZ-18.1 — Groundnut multi-image diagnostic integration

**Crop:** Groundnut / peanut (*Arachis hypogaea*)  
**Status:** implementation draft; not diagnostic-release eligible.

## Scope
- 17 crop-namespaced capture views spanning whole plant, seedling, leaf surfaces/lesions, stem, roots/nodules, pegs, pods, kernels and field pattern.
- View-specific image quality thresholds and organ-specific required-view rules.
- Seven quarantined evidence packets: rosette complex, early leaf spot, late leaf spot, rust, stem/pod rot syndrome, Aspergillus crown rot/seedling blight, and bacterial wilt syndrome.
- Eight nutrient discovery leads and five abiotic-stress leads.
- Groundnut-specific escalation for laboratory identification of fungal/bacterial/viral syndromes and aflatoxin testing.

## Safety and scientific limits
- All claim packets are draft and unreviewed; no diagnosis ranking, probability or treatment authority is granted.
- Rosette is represented as a multi-agent viral complex. Images cannot identify component viruses or vectors.
- Early/late leaf spot overlap; surface distribution is a clue, not pathogen identification.
- Stem/pod rot remains a syndrome pending laboratory confirmation.
- Aspergillus appearance does not identify species or establish aflatoxin presence/concentration. A validated analytical assay is required.
- Calcium and pod-fill questions require pegging-zone soil sampling; foliage alone is insufficient.
- Nutrient and abiotic leads are unreviewed and require soil/tissue/field measurements.

## Source registry
- ICRISAT, *A Farmer's Guide to Groundnut Production in Nigeria*.
- ICRISAT, *Groundnut Diseases and their Control*.
- IITA, *Better Groundnut Through Good Agricultural Practices: for Farmers in Nigeria*.
- NAERLS, *Disease and Management of Groundnut*.
- Africa Soil Health Consortium / ICRISAT, groundnut aflatoxin guidance.

## Validation boundary
Automated tests verify routing, view isolation, quality-profile completeness, required views, evidence packet safety language and migration tag coverage. They do not constitute field trials, expert review, live storage tests or mobile-to-staging end-to-end validation.

# MZ-19.4 — Yam Morphological Reference System

**Status:** draft implementation. Descriptor catalogue is source-linked but not yet independently reviewed by a yam taxonomist. It is not an identification key, species classifier or disease diagnostic system.

## Purpose

Provide a consistent field language for describing yam morphology across farmer onboarding, extension-agent visits, research observations and later curated datasets. The system records what an observer can see and measure. It does not infer species from images.

## Evidence basis

The descriptor structure follows the IPGRI/IITA *Descriptors for Yam (Dioscorea spp.)* (1997), the IITA Yam descriptors maintained through Genesys, and published IITA research characterizing yam accessions.

The source descriptors cover young and mature stems, stem cross-section, wings, ridges, spines, leaf type and shape, petiole, aerial tubers, tuber shape, skin and flesh traits. The system adds a practical multi-view capture protocol and explicit uncertainty fields for GAIA use.

## Morphology domains

1. **Leaf and petiole:** arrangement, simple/compound/lobed type, blade outline, apex/base, upper/lower colour, venation, hairiness, texture, petiole length/colour and petiole wings.
2. **Vine and stem:** twining habit/direction, cross-section, wings and their position, ridges, spines and their position, hairiness, waxiness, colour, diameter, internode length and branching.
3. **Underground tuber and corm:** tuber count, shape, relationship, skin colour/texture, surface roots, root distribution, skin thickness, corm presence and separability.
4. **Tuber flesh:** colour at head/centre/base, uniformity, texture, oxidation and time after cutting, and gum release.
5. **Aerial tubers/bulbils:** presence, leaf-axil position, count, shape, dimensions and surface.
6. **Roots and basal attachment:** root category, spininess, distribution and visible condition.

## Growth-stage context

The reference separates emergence, vegetative growth, tuber bulking, and senescence/harvest. A descriptor should only be interpreted in the context of the growth stage at which it was recorded. A missing observation is not a negative observation.

## Capture protocol

The reference defines multi-view capture for upper/lower leaf surfaces, petiole junction, vine habit, stem base, stem cross-section where permitted, whole tuber, and cut tuber at harvest. It records farmer declaration, resolved concept if available, cultivar/landrace, location, date, planting date, growth stage, plant/hill ID, observer role, scale reference and view tag.

Where practical, sample at least three separate plants/hills. Keep individual plant observations separate; do not pool them before expert review. Do not excavate a live plant solely to obtain tuber images. Tuber and flesh observations belong at normal harvest or an approved sampling event.

## Comparative notes — not an identification key

- *Dioscorea alata*: stem wings and aerial tubers may be useful supporting observations. Their presence/absence in a single image is not conclusive.
- Guinea-yam groups: twining direction, stem wings/ridges, spines and tuber dormancy have been used in field keys. They must be recorded using standardized conventions and reviewed as a combination, not as independent proof.
- *Dioscorea dumetorum*: compound/trifoliate foliage is reported in general Dioscorea literature. Record leaf type across multiple mature nodes; do not identify from one leaf.
- *Dioscorea bulbifera*: large aerial bulbils and heart-shaped leaves are useful field characters in the published species key. Capture bulbils attached in vine context.
- *Dioscorea cayenensis*: do not separate yellow and white Guinea yam solely by leaf colour or tuber flesh colour. Cultivar and environment variation require multiple traits and expert review.

The MZ-19.3 taxonomic concept remains separate from morphological observations. A concept ID resolved from a farmer declaration is not a morphology-based species confirmation.

## Interpretation and safety boundaries

- No single morphological trait is sufficient for species confirmation.
- No numeric species confidence is emitted.
- The allowed outputs are structured observations, missing-view prompts and a curator review queue.
- Species prediction, disease prediction and treatment recommendations are explicitly disallowed.
- Use `not_observed`, `not_applicable`, `uncertain`, and `damaged_or_unreadable` rather than filling gaps with guesses.
- Do not taste or deliberately handle unknown yam sap. Record irritation/exudate only under approved field-safety procedures.
- Root/tuber damage, rot and discoloration are condition observations, not taxonomic traits.

## Implementation

- Data: `data/yam/mz19_4_yam_morphology_reference_v1.0.0-draft.json`
- Loader: `app/services/yam_morphology.py`
- Read-only endpoint: `GET /yam/morphology/reference`
- Tests: `tests/test_mz19_1_yam_diagnostic.py`

The endpoint serves the versioned catalogue. It does not persist farmer observations; a separate governed observation-capture workflow with consent, ownership, provenance and retention controls is required before collecting field records at scale.

## Release gates

1. Independent review by a yam taxonomist and an IITA/NACGRAB or equivalent crop descriptor specialist.
2. Verify each descriptor definition and coding scale against the primary IPGRI/IITA manual.
3. Add voucher-linked reference specimens, locality and cultivar/landrace metadata.
4. Review Nigerian farmer terminology and translation for major yam-growing zones.
5. Build and benchmark a structured observation-capture UX before any species-identification research.
6. Keep definitive species identification and diagnostic authority disabled until separate validation and approval.

## Sources

- IPGRI/IITA (1997), *Descriptors for Yam (Dioscorea spp.)*: https://cropgenebank.sgrp.cgiar.org/images/file/learning_space/descriptors_yam.pdf
- IITA yam descriptor list (Genesys, 2017): https://www.genesys-pgr.org/descriptorlists/50613f4c-03e7-4be4-9b1c-5268a6a5458f
- Girma et al. (2015), morphological, SSR and ploidy analysis of *D. alata* accessions: https://biblio.iita.org/documents/S15ArtGirmatessemaMorphologicalInthomNodev.pdf-bb0b794bd01f203706b63fdccab4d5b8.pdf
- Sartie et al. (2012), morphological characterization of yam accessions: https://biblio.iita.org/documents/S12ArtSartieGeneticInthomNodev.pdf-e1c6554ad35cee267ddfe511147edac7.pdf
- Bhattacharjee et al. (2011), *Dioscorea* crop biology and morphological diversity: https://biblio.iita.org/documents/U11InbkBhattacharjeeDioscoreaNothomDev.pdf-61e9e4ea95947bbb95aa36658f29059c.pdf

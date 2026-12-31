# GAIA Rice Intelligence — MZ-13.1 Draft Baseline

**Crop:** Rice (*Oryza sativa*)  
**Bundle:** `data/rice/mz13_1_rice_claim_packet_bundle_v1.0.0-draft.json`  
**Status:** Draft / quarantine. Nothing in this bundle is approved for diagnosis, ranked prediction, or farmer-facing treatment selection.

## Scope

This baseline establishes structured, source-linked discovery packets for rice diseases, nutrient-deficiency leads, abiotic-stress leads, capture views, and laboratory escalation. It is a curation input—not a diagnosis model and not evidence that a disease occurs in a particular Nigerian state or farm.

## Disease claim packets

The initial set covers blast; bacterial leaf blight; bacterial leaf streak; sheath blight; brown spot; rice yellow mottle virus; tungro; sheath rot; false smut; stem rot; bakanae; bacterial panicle blight; and narrow brown leaf spot.

Important differentials must remain explicit:

- Blast vs brown spot: compare lesion shape, length, pointed ends, centers, margins, and plant stage. IRRI describes blast lesions as typically elongated/spindle-shaped and notes confusion with brown spot. citeturn483989search0
- Bacterial leaf blight vs bacterial leaf streak: margin-originating blight lesions must not be conflated with translucent interveinal streaks. Nigeria's NAERLS rice manual describes both separately. citeturn483989search36
- Sheath blight vs sheath rot vs stem rot: capture the lower sheath, flag-leaf sheath, and split stem separately. citeturn483989search7turn483989search40
- RYMV and tungro are distinct viral disease entities; yellowing/stunting alone cannot distinguish them. AfricaRice's manual highlights RYMV as a major inland-valley rice disease. citeturn483989search37

## Nutrient and abiotic discovery leads

Eight nutrient leads are included: N, P, K, S, Zn, Fe, Mg, and Ca. Eight abiotic leads are included: drought, waterlogging, salinity, acidity/acid-sulfate stress, iron toxicity, herbicide injury, heat at flowering, and cold stress.

All are deliberately labelled **not diagnostic**. Symptom overlap is substantial. Tissue/soil/water tests and field context are required before a deficiency or abiotic cause can be confirmed.

## Capture protocol

The proposed view matrix includes whole plant, age-ordered upper/lower leaves, both leaf surfaces, transmitted-light leaf image, lower sheath at waterline, flag-leaf sheath, split stem, washed roots, whole panicle, panicle close-up, and grain close-up.

The API's existing crop capture schema must be inspected before wiring these tags into runtime. Do not silently assume the rice tags are accepted by the existing maize-specific capture matrix or database constraints.

## Release gates

1. Resolve taxonomy and synonyms against current authoritative taxonomic registries.
2. Verify each source and claim at claim level; source existence alone is not claim validation.
3. Obtain independent review by rice pathologists, bacteriologists/virologists, and agronomists appropriate to each claim.
4. Review Nigeria/Africa relevance with local evidence; do not infer occurrence from global disease catalogues.
5. Add negative and confusable cases to a rice-specific evaluation set.
6. Validate image capture, quality gates, and field-context requirements.
7. Keep all claims quarantined until evidence status is explicitly promoted through the governed review workflow.

## Source registry

The JSON bundle includes IRRI Rice Knowledge Bank, AfricaRice, Nigeria's NAERLS, Texas A&M AgriLife Extension, TNAU, and OECD reference records. The initial source list is a research starting point; each claim still requires source-level verification and reviewer sign-off.

## Non-goals

- No database seeding or knowledge-base writes.
- No production or staging schema changes.
- No disease probability, ranking, or definitive diagnosis.
- No automatic fungicide, bactericide, or pesticide prescription.
- No claims of Nigeria-specific prevalence or confirmed local occurrence.

## Next engineering step

Inspect the existing diagnostic case engine's crop-specific capture profiles, image limits, view-tag constraints, and tests. Add rice support only through a versioned crop configuration and regression tests; do not weaken maize validation or release gates.

# MZ-19.2 — Species-aware yam case registration

**Status:** implementation draft; migration authored, not applied; no production release.

## Registration contract
- A new diagnostic case with `crop_key = yam` must include `yam_species`.
- Allowed farmer declarations: `Dioscorea rotundata`, `Dioscorea alata`, `Dioscorea cayenensis`, `Dioscorea dumetorum`, `Dioscorea bulbifera`, or `unknown`.
- Other crop cases must not submit yam species metadata.
- The species value is persisted on `gaia_diagnostic_cases.yam_species`.
- The mobile workflow requires a selection before creating the case and clears the current draft case if the farmer changes that selection.
- The API returns the declared species with case creation and analysis metadata.

## Taxonomic safety
The species field is farmer-declared metadata, not a computer-vision prediction or taxonomic verification. GAIA must not infer species from a leaf or tuber photograph. `unknown` is a valid and encouraged selection when the farmer is uncertain. Species-specific disease claims remain unavailable until independently supported by authoritative taxonomic and diagnostic evidence.

## Visual observer contract
The declared species is passed to the observation-only visual component as context with explicit instructions not to identify, verify or infer species from the image. This does not enable diagnosis, candidate ranking, probability, or treatment recommendations.

## Database migration
`supabase/migrations/202612310014_mz19_2_yam_species_case_metadata.sql` adds a nullable column and an allowlist constraint. Nullable values preserve compatibility with historical cases and non-yam crops. The API enforces species selection for newly created yam cases. Apply only after staging security prerequisites are met.

## Validation
Tests cover accepted/rejected species values, non-yam isolation, migration allowlist, and the visual observer's non-inferential species prompt. Live staging verification remains pending.

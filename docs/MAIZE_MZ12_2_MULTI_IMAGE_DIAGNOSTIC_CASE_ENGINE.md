# MZ-12.2 — Persistent Multi-Image Diagnostic Case Engine

Date: 2026-12-31  
Status: Backend and mobile integration implemented on `main`; staging schema applied and verified. Production deployment and device-level end-to-end verification remain pending.

## Architecture

A diagnostic assessment is now a persistent case, not a chain of unrelated single-image scans.

1. The authenticated mobile client creates a case.
2. Each organ-specific photograph is uploaded to a private object bucket and registered as immutable evidence metadata.
3. The API binds every image to the verified JWT subject and case owner.
4. The API validates MIME type, image bytes, SHA-256, resolution, sharpness, exposure and view-specific requirements.
5. The analysis engine retrieves an L4 candidate pack separately for every view, then merges candidates by stable card ID while preserving the views that retrieved each candidate.
6. L5 observation-only vision extraction evaluates each image independently. It cannot select a diagnosis, rank candidates, or return a diagnostic probability.
7. The API aggregates support/contradiction observations across views, preserves view attribution and source references, and abstains when evidence is insufficient or the scientific release gate is closed.

## API contract

All routes require a valid Supabase Bearer token.

### Create case

`POST /diagnostic-cases` — multipart fields: `crop_key`, optional `growth_stage`, optional `region_code`.

The API derives `owner_user_id` from the verified JWT. The client cannot assign case ownership.

### Attach image

`POST /diagnostic-cases/{case_id}/images` — multipart fields: `image`, `view_tag`.

Supported views:
- Ear: `ear_husk_intact`, `ear_husk_opened`, `ear_kernel_closeup`, `ear_base`, `ear_tip`
- Tassel: `tassel_full`, `tassel_closeup`
- Leaf/context: `upper_blade`, `underside_shade`, `whole_plant`
- Stalk: `lower_stalk_external`, `stalk_split`
- Root: `root_crown`, `root_washed`

Limits: 8 images per case, 15 MB per image, JPEG/PNG/WebP only. The API verifies that declared MIME matches decoded file format, enforces per-view quality thresholds, stores the object privately, and records SHA-256, dimensions, view tag, organ, quality report and storage path. Duplicate byte-identical images in the same case are rejected.

### Retrieve case

`GET /diagnostic-cases/{case_id}` returns the owner-scoped case and image metadata. It does not expose storage object URLs.

### Analyze case

`POST /diagnostic-cases/{case_id}/analyze` performs integrity verification, quality rechecks, per-view L4 retrieval, candidate union, required-view evaluation, observation-only visual extraction and cross-view aggregation.

The case is locked during analysis to prevent concurrent duplicate processing. One scan is charged per complete case analysis, not per uploaded image. Missing required views do not incur a scan charge. If the visual observation service returns no usable evidence, the scan is refunded where the scan service permits.

## Minimum view requirements

| Organ | Minimum views |
|---|---|
| Ear | Husk opened + kernel close-up |
| Tassel | Full tassel + close-up |
| Leaf | Upper surface + underside + whole-plant context |
| Stalk | External lower stalk + split stalk |
| Root | Crown + washed root |

Additional candidate-specific `required_views` are enforced when present in the knowledge card. Whole-plant context does not create unrelated organ requirements.

## Evidence aggregation semantics

Each observation retains:
- `card_id`
- `view_tag`
- supporting or contradicting observation text
- per-view insufficiency state and reason
- evidence status of the knowledge card
- source references carried by the knowledge card

The API does not sum per-image match scores, average scores, or convert the number of uploaded images into confidence. Evidence counts are descriptive only.

## Security and data boundary

- Private bucket: `gaia-diagnostic-evidence`.
- Case and image tables: `gaia_diagnostic_cases`, `gaia_diagnostic_case_images`.
- RLS is enabled on both tables.
- `PUBLIC`, `anon`, and `authenticated` have no table privileges; `service_role` is the only database role granted table access.
- Every read and write is additionally scoped by the authenticated JWT subject in the API.
- Images are stored privately and are not made publicly addressable.
- Image hashes are verified again before analysis.
- The case image ledger enforces a composite foreign key binding the image owner to the case owner.

Migrations:
- `202612310004_mz12_2_diagnostic_case_engine.sql`
- `202612310005_mz12_2_case_table_privilege_hardening.sql`

Both migrations have been applied to staging project `ceyngigjjkdpejvqeuzq`. The tables, private bucket, RLS flags and role privileges were queried after migration and verified. Production Supabase was not modified.

The API feature gate `DIAGNOSTIC_CASE_ENGINE_ENABLED` defaults to `false`. The allowed Supabase project reference defaults to staging (`ceyngigjjkdpejvqeuzq`). All case routes return 404 unless the flag is explicitly enabled and the configured Supabase project matches the allowlist. Do not enable this on the production service until the production schema migration, storage bucket, and deployment verification have been approved.

## Current release boundary

This increment is a real persistent multi-image evidence workflow. It is not yet a definitive diagnosis engine.

- L5 output is explicitly observation-only while the release gate remains closed.
- The response remains `diagnostic_status=provisional_triage`.
- The case-level diagnostic adjudicator is deliberately not enabled.
- MZ-11.2 draft claim packets have not been promoted into the operational knowledge base.
- Independent expert review and a representative multi-view holdout benchmark are still required.
- Organ selection is still farmer-supplied metadata; no model verifies that the tagged organ is actually in frame.
- Model-reported visual observations are not expert-verified findings.

## Verification state

- Backend unit-test workflow for commit `10bef94e89e174a5db4b2b484f941b5607f38cf5`: passed; staging-only feature-gate tests added afterward and awaiting their latest CI run.
- Staging schema and privilege verification: passed.
- Mobile TypeScript and Expo bundle validation: running at the time of this report.
- Android APK build: running/queued at the time of this report.
- Render production deployment: not yet verified live.
- Physical-device upload, offline/retry, and full API-to-storage-to-analysis smoke tests: not yet performed.

## Next increment

MZ-12.3 should add a case-level evidence adjudicator that reasons over the aggregated per-view observations, maps each observation to versioned claim IDs and source registry records, and produces explicit abstention reasons. It must remain non-diagnostic until the expert-reviewed benchmark and release approval are in place.

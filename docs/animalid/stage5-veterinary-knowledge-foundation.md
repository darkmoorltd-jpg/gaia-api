# AnimalID Stage 5 — Veterinary Disease Knowledge Foundation

Date: 2026-12-27

## Delivered

Applied the Stage 5 schema to Supabase project `pxvtvuwlpzwlkdoxjrep` and committed its migration to `darkmoorltd-jpg/gaia-api`.

Migration:
`supabase/migrations/20261227073000_gaia_animalid_stage5_veterinary_knowledge_schema.sql`

Commit:
`1c9b785a5ef7b44c5f5cbf2b8ead613c4c577d35`

## Tables

- `gaia_vet_diseases`: canonical disease concepts, pathogen type, zoonotic status, WOAH listing status, evidence and review state.
- `gaia_vet_disease_hosts`: source-backed host/reservoir/vector relationships linked to canonical GAIA species.
- `gaia_vet_disease_signs`: species-specific clinical signs with specificity and source provenance.
- `gaia_vet_diagnostic_tests`: test methods, specimens, interpretation and optional sensitivity/specificity values.
- `gaia_vet_management_guidance`: treatment, supportive care, biosecurity, vaccination, prevention, reporting and public-health guidance.
- `gaia_vet_review_events`: append-only style review event records and rationale.

All six tables have RLS enabled. Direct access is revoked from `anon` and `authenticated`; `service_role` is granted server-side access. Never expose the service-role key to the mobile app.

## Initial disease index

Seven disease concepts were seeded as pending, source-linked records:

1. African swine fever
2. Foot-and-mouth disease
3. Peste des petits ruminants
4. Contagious bovine pleuropneumonia
5. Newcastle disease
6. High pathogenicity avian influenza
7. Rabies

These are disease index records, not complete clinical knowledge entries. Host relationships, signs, diagnostics and management guidance remain empty pending disease-chapter-level evidence review.

## Sources registered

- WOAH Animal Diseases portal: https://www.woah.org/en/what-we-do/animal-health-and-welfare/animal-diseases/
- WOAH Codes and Manuals: https://www.woah.org/en/what-we-do/standards/codes-%20and-manuals/
- WOAH WAHIS: https://wahis.woah.org/

WOAH's portal distinguishes listed diseases from other important diseases. The diagnostic manuals provide standardized approaches to diagnosis. WAHIS contains officially validated disease information reported by Veterinary Services; it is surveillance context, not an individual animal diagnostic result.

## Verification

- Six tables exist.
- RLS enabled on all six.
- `anon` SELECT: false.
- `authenticated` SELECT: false.
- `service_role` SELECT: true.
- Seven disease index records present.
- Zero host associations, clinical signs, diagnostic tests, management guidance records, or review events have been fabricated.

## Not yet delivered

- No API endpoints or worker integration.
- No veterinary UI integration.
- No expert approvals.
- No Render deployment.
- No diagnostic benchmark or image end-to-end test.

Next implementation should add authenticated, role-checked reviewer endpoints and a server-only read API that returns approved evidence only, with clear escalation for suspected notifiable or zoonotic disease.

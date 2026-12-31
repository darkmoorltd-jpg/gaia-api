# MZ-08 — Staging Evidence Governance

**Repository:** `darkmoorltd-jpg/gaia-api`  
**Branch:** `main`  
**Staging project:** `gaia-v1-5-5-staging` (`ceyngigjjkdpejvqeuzq`)  
**Date:** 2026-12-31  
**Status:** Migration applied to staging and basic transactional verification passed. No production changes.

## Implemented

Migration: `supabase/migrations/202612310002_mz08_staging_evidence_governance.sql`

Private PostgreSQL schema: `l4_governance` (not the exposed `public` schema).

Tables:
- `sources` — persistent source identity, publication/version, access level and provenance metadata.
- `claims` — versioned atomic scientific claims, scope, limitations, contradictions and content hash.
- `claim_sources` — many-to-many source links, passage location, short excerpt, source version and whether the source supports the claim.
- `reviewers` — reviewer credentials, expertise and affiliation reference.
- `review_events` — immutable reviewer decisions tied to an exact claim version and content hash.
- `audit_events` — immutable audit trail for source, claim, claim-source and reviewer record mutations.

Security:
- RLS enabled on all six governance tables.
- No `anon` or `authenticated` schema/table grants or policies.
- `service_role` has schema usage and select/insert only.
- No update/delete table grants are issued; corrections are represented by new claim/source versions or additional events.
- Review and audit rows have database triggers that reject UPDATE/DELETE.
- Governance tables live in a private schema, not exposed through the Data API.

## Verification performed

1. Confirmed staging project is `ACTIVE_HEALTHY`, PostgreSQL 17.12.
2. Applied migration `mz08_staging_evidence_governance` successfully.
3. Confirmed all six tables exist with RLS enabled.
4. Confirmed `anon` and `authenticated` have no SELECT privileges; `service_role` has SELECT/INSERT.
5. Ran a transaction-scoped fixture test inserting a source, claim, source link, reviewer, and review event; confirmed audit triggers and append-only mutation guard; transaction rolled back.
6. Confirmed all six governance tables remain empty after test rollback.

Test SQL: `supabase/tests/mz08_staging_evidence_governance_test.sql`.

## Important security finding — pre-existing staging tables

Supabase Security Issues reports three **critical** RLS-disabled tables in the staging project's exposed `public` schema:
- `public.kb_cards`
- `public.kb_crops`
- `public.kb_edges`

They contain the existing L4 knowledge corpus (357 cards, 101 crops, 559 edges). These were pre-existing and are not part of this MZ-08 migration. I did **not** enable RLS automatically: doing so without a reviewed access policy could silently block the current L4 API or break retrieval. However, while RLS remains disabled, the tables are exposed to the risk described by Supabase's security advisor. This must be treated as a separate critical remediation item, with actual API access patterns inspected before applying policies.

Supabase also changed the default exposure behavior for newly created public tables; this design avoids that issue by keeping governance data in a private schema. See the [Supabase Data API exposure guidance](https://supabase.com/changelog/45329-breaking-change-tables-not-exposed-to-data-and-graphql-api-automatically).

## Not done / boundaries

- No production database migration or data modification.
- No MZ-07 claim ledger import yet; source metadata and exact passage locations must be reconciled first.
- No named reviewers or expert decisions inserted.
- No reviewer identity/authentication workflow or application API endpoint implemented.
- No automatic status promotion from review events to `expert_reviewed` or `validated`.
- No end-to-end API integration test. The service-role connection path from GAIA backend remains to be wired and tested.
- Audit actor currently records the database execution role (`current_user`); the trusted backend must separately populate `created_by` with a verified actor reference. Do not treat client-supplied actor text as proof of identity.

## Next work

MZ-09 should implement the backend-only service layer and tests for source/claim ingestion, immutable claim versioning, reviewer authentication, conflict-of-interest capture, review event submission and explicit state-transition gates. Do not connect client apps directly to this private schema.
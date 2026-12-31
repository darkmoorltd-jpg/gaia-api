# MZ-09 — Backend Evidence Governance Service

**Date:** 2026-12-31  
**Repository branch:** main  
**Staging Supabase project:** ceyngigjjkdpejvqeuzq  
**Status:** Backend API and staging RPC boundary implemented; database integration checks passed. Application-level test suite authored but not executed in this environment.

## 1. Delivered

### Backend API
New router: app/routers/evidence_governance.py, mounted from app/main.py.

Endpoints:
- POST /evidence-governance/sources — curator/admin creates a source.
- POST /evidence-governance/claims — curator/admin creates a versioned claim.
- POST /evidence-governance/claim-sources — curator/admin attaches a source and exact passage metadata.
- POST /evidence-governance/reviewers — evidence admin binds an expert profile to a Supabase Auth user UUID.
- POST /evidence-governance/reviews — registered reviewer submits an immutable decision.
- GET /evidence-governance/claims/{claim_id}/{claim_version} — retrieves claim, evidence links and review history.

### Authorization model
- Every endpoint requires a verified Supabase bearer JWT.
- Authorization reads only server-controlled app_metadata, never user-editable user_metadata.
- Roles: gaia_evidence_admin, gaia_evidence_curator, gaia_evidence_reviewer.
- Reviewer submission also requires an active reviewers.auth_user_id binding to the verified JWT subject.
- Database rejects self-review by the claim author.
- Review submission requires an explicit independence declaration and an exact match to the immutable claim content hash.
- Claim hashes are calculated server-side using canonical JSON and SHA-256.
- New claims are forced to discovered / pending; clients cannot create a claim already marked expert_reviewed or validated.
- Review events never automatically promote a claim to expert_reviewed or validated.

### Database boundary
Migration: supabase/migrations/202612310003_mz09_evidence_governance_rpc.sql.

It adds an Auth UUID binding for reviewers and six SECURITY DEFINER RPC functions in public. The functions are executable only by service_role; public, anon and authenticated are explicitly revoked. The RPC functions are the only API bridge into the private l4_governance schema. The browser must never receive the service-role key.

## 2. Environment safety

The router is disabled by default unless EVIDENCE_GOVERNANCE_ENABLED=true. It also verifies that SUPABASE_URL resolves to the allowlisted staging project ref ceyngigjjkdpejvqeuzq (configurable only through the server-side EVIDENCE_GOVERNANCE_ALLOWED_PROJECT_REF).

This guard is intentional. The existing Render gaia-api service deploys commits from main automatically and currently points to the production Supabase project. The MZ-09 RPC migration was applied only to staging. Therefore:
- Production API deployment must leave EVIDENCE_GOVERNANCE_ENABLED unset/false.
- Do not enable the feature on the production API while its SUPABASE_URL points to production and the MZ-09 migration is absent there.
- To activate the feature, configure a separate staging API service with staging SUPABASE_URL, its staging service-role secret, EVIDENCE_GOVERNANCE_ENABLED=true, and the staging project ref. The production project fails the hard allowlist check even if the feature flag is accidentally enabled.
- Provision roles only through trusted Supabase Auth Admin operations that write app_metadata. Do not let users edit their own roles.
- Reviewer profile registration is not credential verification. An administrator must independently validate qualifications and conflict disclosures before provisioning a reviewer.

## 3. Verification

### Staging SQL integration tests executed successfully

Transaction-scoped tests passed for:
- Source creation.
- Claim creation with actor attribution.
- Source-to-claim linking.
- Reviewer identity binding.
- Review submission.
- Review-event append-only enforcement.
- anon and authenticated denied execution of privileged RPCs.
- service_role allowed to execute privileged RPCs.
- Claim retrieval.
- Claim author blocked from reviewing their own claim.

All test fixtures were rolled back. The governance tables remain empty.

Test file: supabase/tests/mz09_evidence_governance_rpc_test.sql.

### Application tests authored, not executed

File: tests/test_evidence_governance.py.

Covers server-controlled role extraction, rejection of user-metadata privilege escalation, claim payload validation, status-promotion input rejection, review decision allowlist, missing bearer token, and disabled-by-default behavior. Python unit tests were not run; do not interpret authored tests as passing.

## 4. Known remaining gates

1. Create a separate staging API deployment with the staging Supabase URL and secret; do not repoint the production service.
2. Configure server-controlled Supabase app_metadata roles for approved staff.
3. Verify expert credentials, institutional affiliation and conflicts before creating reviewer profiles.
4. Run Python tests and full API integration tests against staging.
5. Add rate limiting, structured security logging and operational alerting before wider rollout.
6. Implement a separately reviewed claim lifecycle transition service; no automatic expert-reviewed/validated promotion exists.
7. Address the previously identified critical RLS findings on staging public.kb_cards, public.kb_crops, and public.kb_edges without breaking L4 retrieval.

## 5. Production boundaries

- MZ-09 database migration applied to staging only.
- No MZ-07 claim ledger imported.
- No real reviewer profiles or review decisions created.
- No maize disease knowledge cards promoted.
- No diagnostic model performance claim changed.
- The production API feature flag remains disabled by default; verify the Render environment does not set it to true.

## 6. Current maize inventory count (not a diagnostic capability claim)

The existing maize inventory contains 29 records:
- 13 fungal
- 3 bacterial
- 2 viral
- 6 insect-pest
- 2 storage-pest
- 1 nematode
- 1 parasitic weed
- 1 mycotoxin

These are 29 inventory records, not 29 independently validated diseases. Pest, weed and toxin-risk entries are not all diseases. The records are not all sourced or expert-reviewed, and no claim of diagnostic accuracy follows from the count.

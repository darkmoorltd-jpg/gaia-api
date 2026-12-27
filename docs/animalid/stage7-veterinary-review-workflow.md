# AnimalID Stage 7 — Veterinary Review Workflow

## Purpose
This stage adds credential-gated review of veterinary knowledge. It does not certify any disease claim or reviewer by default.

## Database objects
- `public.gaia_vet_reviewers`: controlled reviewer registry. A reviewer must be active and credential_verified. Credential verification requires a verifier user ID and timestamp.
- `public.gaia_vet_review_entity(...)`: atomic status update plus immutable review-event insertion.
- `public.gaia_vet_review_events`: existing audit ledger.

The reviewer registry has RLS enabled. Direct access is revoked from anon and authenticated; only the backend service role can read or administer it. The review RPC is executable only by service_role. Reviewer identities are bound to the authenticated Supabase user ID, not user-editable profile metadata.

## API
All endpoints require a valid Supabase access token.

### GET /animalid/veterinary/review-queue
Requires an active, credential-verified reviewer. Returns pending records from:
- disease
- host
- sign
- diagnostic_test
- management_guidance

### POST /animalid/veterinary/review
Body:
```json
{
  "entity_table": "sign",
  "entity_id": "UUID",
  "decision": "approved",
  "rationale": "Evidence and species scope were checked against the cited official manual."
}
```

Allowed decisions: `approved`, `rejected`. Rationale must contain at least 20 characters. The database RPC rechecks reviewer status and pending state, updates the record and writes its audit event in one transaction. Repeated or stale decisions fail rather than silently overwriting a prior review.

## Reviewer onboarding
No reviewer is auto-created. A project administrator must verify professional credentials outside the app, then insert the reviewer into `gaia_vet_reviewers` using a trusted administrative process. Never accept credential claims from user_metadata or a client-submitted form as verification.

Required values:
- `auth_user_id`: existing Supabase Auth user UUID
- `reviewer_name`
- `reviewer_role`: veterinarian, veterinary_epidemiologist, veterinary_diagnostic_specialist, or veterinary_administrator
- `credential_reference`: verifiable registration/licence identifier
- `credential_verified`: true only after independent verification
- `verified_by` and `verified_at`

## Evidence and safety constraints
- A source's identity verification does not approve individual claims.
- Pending evidence is not exposed through the approved disease index or differential endpoint.
- A reviewer decision must include rationale; source IDs are retained in the audit event where the reviewed record has a direct source.
- The differential endpoint remains an evidence-match ranking, not a confirmed diagnosis or calibrated probability.
- No disease-host or clinical-sign records have been promoted by this migration.

## Verification performed
- Migration applied successfully to the connected Supabase project.
- Reviewer table RLS is enabled.
- anon/authenticated SELECT privileges are false; service_role SELECT is true.
- Review RPC EXECUTE privileges are false for anon/authenticated and true for service_role.
- Reviewer registry currently contains zero records. Therefore the review API correctly denies reviewer access until independently verified reviewers are provisioned.

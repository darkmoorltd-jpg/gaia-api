# AnimalID Stage 14 — Controlled Veterinary Evidence Candidate Review

## Purpose
Connects Stage 13's extracted evidence candidate table to the credential-gated Veterinary Review Centre.

## Workflow
1. The extractor stores verbatim candidate passages as pending records.
2. Only active, credential-verified reviewers can list or adjudicate candidates.
3. Review decisions are accepted, rejected, duplicate, or needs_clarification.
4. Every decision requires a rationale of at least 20 characters and is written atomically with a veterinary review audit event.
5. An accepted candidate remains an accepted candidate. It is not inserted into clinical signs, diagnostic tests, management guidance, host relationships, or other canonical knowledge automatically.

## API
- GET /animalid/veterinary/evidence-candidates?review_status=pending&limit=50
- Optional filters: candidate_type and disease_key.
- POST /animalid/veterinary/evidence-candidates/{candidate_id}/review
  - body: decision, rationale.
  - Requires a verified reviewer bearer session.

## Security
- API checks Supabase token subject against gaia_vet_reviewers.
- RPC independently checks active credential-verified reviewer registry entry.
- RPC locks the candidate row and only changes pending records.
- Function execution is revoked from public, anon, authenticated and granted to service_role.
- Audit event records source ID, reviewer identity/role, decision, rationale, candidate type and explicit promotion_performed=false.

## Limitations / next gate
- No canonical promotion endpoint exists. Promotion needs a separate mapping/review workflow that validates candidate type, source rights, exact evidence context, target schema and duplicate/conflict status.
- There are currently no provisioned veterinary reviewers, so the workflow is not yet usable by an expert until an administrator verifies and provisions reviewer accounts.
- No candidate data has been extracted yet; Stage 13 worker has not been run in production.

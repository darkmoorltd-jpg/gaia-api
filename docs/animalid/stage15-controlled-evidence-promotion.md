# AnimalID Stage 15 — Controlled Evidence Promotion

## Objective
Promote an accepted evidence candidate into a *pending* canonical veterinary record, retaining source lineage and requiring a second review before it can be used by farmer-facing diagnostic or guidance endpoints.

## Supported mappings
- `clinical_sign` → `gaia_vet_disease_signs` with specificity `unknown`; optional species must be a canonical AnimalID taxon.
- `diagnostic_test` → `gaia_vet_diagnostic_tests`; specimen and performance metrics remain null until independently supplied and validated.
- `management_guidance` → `gaia_vet_management_guidance`; reviewer must provide a valid guidance type; guidance remains veterinarian-required and jurisdiction-neutral.

Host relationships and epidemiology facts are deliberately not auto-mapped. They require structured taxon/population context not represented by the current extractor's candidate schema.

## Transaction and safeguards
- Only active credential-verified reviewers can invoke promotion.
- Candidate must already be accepted and not previously promoted.
- Source and disease references must exist.
- Candidate row is locked during promotion.
- Existing target duplicates are checked.
- Canonical target record is inserted with `review_status='pending'`.
- Source excerpt, locator, checksum, extractor version and candidate ID are preserved in target metadata.
- Candidate stores the target table, target ID and promotion timestamp.
- Audit events record both candidate promotion and canonical record submission.
- Promotion is idempotency-guarded by candidate row state; repeat attempts fail safely.

## API
`POST /animalid/veterinary/evidence-candidates/{candidate_id}/promote`
Body may include `guidance_type` for management guidance or `species_taxon_id` for clinical signs.

## Critical limitation
Promotion is not approval. Existing approved-only API endpoints will not expose these records until a separate credential-verified expert review approves the canonical record. Host and epidemiology candidates require a later structured adjudication design.

# AnimalID Stage 13 — Controlled Veterinary Evidence Extraction

## Purpose
Stage 13 adds a deterministic extraction layer between registered authoritative source pages and the credential-gated Veterinary Review Centre. It proposes evidence candidates; it does not promote them into canonical veterinary knowledge.

## Sources in this initial adapter
The worker processes only registered WOAH source keys for:
- African swine fever
- Foot-and-mouth disease
- Rabies

It accepts HTTPS pages only from `woah.org` and `www.woah.org`, follows redirects only when the final host remains allowlisted, and rejects non-HTML or unexpectedly short content.

## Extraction
The worker reads visible page content and groups paragraphs/list items beneath headings. It then applies conservative deterministic rules for:
- clinical signs
- diagnostic methods
- management and control guidance

Each candidate stores the exact source sentence as both `claim_text` and `evidence_excerpt`, the source heading as a locator, a SHA-256 source checksum, extractor version, rule-based method, and a deliberately modest heuristic confidence. The confidence is not a calibrated probability.

## Storage and governance
Candidates are stored in `gaia_vet_evidence_candidates` with:
- source and disease foreign keys
- candidate type and stable fingerprint
- exact excerpt and source locator
- source checksum and extractor version
- review status and reviewer audit fields

All rows default to `pending`. The table has RLS enabled, no anon/authenticated privileges, and service-role-only access. Candidate records are separate from canonical signs, tests and management guidance.

## Run
Dry run:
```bash
python -m app.workers.veterinary_evidence_extractor
```

Persist pending candidates:
```bash
python -m app.workers.veterinary_evidence_extractor --apply
```

Required environment:
- `SUPABASE_URL`
- `SUPABASE_SERVICE_KEY`

The worker uses idempotent conflict handling keyed by source, candidate type, candidate key and source checksum. A changed source page produces a new extraction version rather than overwriting earlier candidates.

## Known limitations
- This is deterministic section-and-keyword extraction, not semantic understanding.
- It may miss content hidden in PDFs, tables, accordions, images or dynamically rendered components.
- It can produce false positives and false negatives.
- It does not infer species-host relationships.
- It does not resolve conflicting publications or establish evidence quality.
- It does not extract from non-WOAH sources yet.
- It does not approve candidates or modify existing canonical veterinary records.

A qualified reviewer must inspect the original source and applicability before any candidate can be used. A future stage should add conflict detection, document/PDF ingestion, source hierarchy, and reviewer actions for candidates.

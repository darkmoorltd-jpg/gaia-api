-- Stage 13: controlled veterinary evidence candidate staging.
-- Candidates are not canonical knowledge and remain pending expert review.
create table if not exists public.gaia_vet_evidence_candidates (
  candidate_id uuid primary key default gen_random_uuid(),
  source_id uuid not null references public.gaia_taxon_sources(source_id) on delete restrict,
  disease_id uuid references public.gaia_vet_diseases(disease_id) on delete restrict,
  candidate_type text not null check (candidate_type in ('clinical_sign','host_relationship','diagnostic_test','management_guidance','epidemiology_fact')),
  candidate_key text not null,
  claim_text text not null check (length(btrim(claim_text)) >= 12),
  evidence_excerpt text not null check (length(btrim(evidence_excerpt)) >= 12),
  source_locator text,
  source_checksum text not null,
  extraction_method text not null check (extraction_method in ('deterministic_rule','human_submitted','machine_assisted')),
  extractor_version text not null,
  extraction_confidence numeric(5,4) check (extraction_confidence between 0 and 1),
  review_status text not null default 'pending' check (review_status in ('pending','accepted','rejected','duplicate','needs_clarification')),
  review_rationale text,
  reviewed_by uuid references auth.users(id) on delete set null,
  reviewed_at timestamptz,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint gaia_vet_candidate_review_consistency check (
    (review_status = 'pending' and reviewed_at is null)
    or (review_status <> 'pending' and reviewed_at is not null)
  )
);
create unique index if not exists gaia_vet_evidence_candidate_dedupe
  on public.gaia_vet_evidence_candidates(source_id, candidate_type, candidate_key, source_checksum);
create index if not exists gaia_vet_evidence_candidates_queue_idx
  on public.gaia_vet_evidence_candidates(review_status, candidate_type, created_at);
create index if not exists gaia_vet_evidence_candidates_disease_idx
  on public.gaia_vet_evidence_candidates(disease_id, review_status);
alter table public.gaia_vet_evidence_candidates enable row level security;
revoke all on public.gaia_vet_evidence_candidates from public, anon, authenticated;
grant select, insert, update, delete on public.gaia_vet_evidence_candidates to service_role;

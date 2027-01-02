-- EUDR parcel-level JRC baseline assessment and immutable source lineage.
create table if not exists public.eudr_forest_baseline_assessments (
  id uuid primary key default gen_random_uuid(),
  batch_id uuid not null references public.batches(id) on delete cascade,
  farm_id uuid references public.farms(id) on delete set null,
  owner_id uuid not null references auth.users(id) on delete cascade,
  dataset_name text not null default 'JRC GFC2020',
  dataset_version text not null,
  source_uri text not null,
  source_sha256_hex text not null check (source_sha256_hex ~ '^[0-9a-f]{64}$'),
  geometry_sha256_hex text not null check (geometry_sha256_hex ~ '^[0-9a-f]{64}$'),
  processing_version text not null,
  status text not null check (status in ('screened','incomplete_coverage','no_valid_data','failed')),
  legal_status text not null default 'NOT_ASSESSED' check (legal_status = 'NOT_ASSESSED'),
  result_payload jsonb not null default '{}'::jsonb check (jsonb_typeof(result_payload) = 'object'),
  assessed_at timestamptz not null default now(),
  created_at timestamptz not null default now()
);
create index if not exists eudr_forest_baseline_assessments_batch_latest_idx on public.eudr_forest_baseline_assessments (batch_id, assessed_at desc);
create index if not exists eudr_forest_baseline_assessments_farm_latest_idx on public.eudr_forest_baseline_assessments (farm_id, assessed_at desc);
create table if not exists public.eudr_forest_baseline_evidence (
  id uuid primary key default gen_random_uuid(),
  assessment_id uuid not null references public.eudr_forest_baseline_assessments(id) on delete cascade,
  evidence_type text not null check (evidence_type in ('jrc_forest_cover_2020','glad_post_cutoff_disturbance','sentinel_current_observation')),
  source_name text not null,
  source_version text,
  source_uri text,
  source_sha256_hex text check (source_sha256_hex is null or source_sha256_hex ~ '^[0-9a-f]{64}$'),
  geometry_sha256_hex text not null check (geometry_sha256_hex ~ '^[0-9a-f]{64}$'),
  metadata jsonb not null default '{}'::jsonb check (jsonb_typeof(metadata) = 'object'),
  acquired_at timestamptz,
  recorded_at timestamptz not null default now()
);
create index if not exists eudr_forest_baseline_evidence_assessment_idx on public.eudr_forest_baseline_evidence (assessment_id, recorded_at);
alter table public.eudr_forest_baseline_assessments enable row level security;
alter table public.eudr_forest_baseline_evidence enable row level security;
drop policy if exists eudr_forest_baseline_assessments_owner_select on public.eudr_forest_baseline_assessments;
create policy eudr_forest_baseline_assessments_owner_select on public.eudr_forest_baseline_assessments for select to authenticated using (owner_id = (select auth.uid()));
drop policy if exists eudr_forest_baseline_evidence_owner_select on public.eudr_forest_baseline_evidence;
create policy eudr_forest_baseline_evidence_owner_select on public.eudr_forest_baseline_evidence for select to authenticated using (exists (select 1 from public.eudr_forest_baseline_assessments a where a.id = assessment_id and a.owner_id = (select auth.uid())));
revoke all on public.eudr_forest_baseline_assessments from anon, authenticated;
revoke all on public.eudr_forest_baseline_evidence from anon, authenticated;
grant select on public.eudr_forest_baseline_assessments to authenticated;
grant select on public.eudr_forest_baseline_evidence to authenticated;
grant all on public.eudr_forest_baseline_assessments to service_role;
grant all on public.eudr_forest_baseline_evidence to service_role;

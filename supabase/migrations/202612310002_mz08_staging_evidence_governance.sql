-- MZ-08: staging-only claim provenance and adjudication governance.
-- Private schema: not exposed through PostgREST. Backend service-role access only.
begin;

create schema if not exists l4_governance;
revoke all on schema l4_governance from public, anon, authenticated;
grant usage on schema l4_governance to service_role;

create table if not exists l4_governance.sources (
  source_id text primary key,
  title text not null,
  authors text,
  publisher text,
  published_at date,
  doi text,
  accession text,
  canonical_url text,
  source_type text not null check (source_type in (
    'primary_research','extension_or_government','reference_database',
    'secondary','field_observation','regulatory_standard'
  )),
  version_label text,
  retrieved_at timestamptz,
  access_level text not null default 'metadata_only' check (access_level in (
    'full_text','partial_full_text','abstract','indexed_excerpt','metadata_only','secondary_summary'
  )),
  source_notes text,
  created_at timestamptz not null default now(),
  created_by text
);

create table if not exists l4_governance.claims (
  claim_id text not null,
  claim_version integer not null check (claim_version > 0),
  crop_key text not null,
  claim_text text not null check (length(trim(claim_text)) >= 10),
  claim_type text not null check (claim_type in (
    'taxonomy','occurrence','prevalence','relative_abundance','symptom',
    'diagnostic_method','vector_competence','host_range','phenology',
    'nutrient_response','management_efficacy','historical_status','other'
  )),
  evidence_class text check (evidence_class in (
    'field_observation','field_survey','controlled_experiment','diagnostic_validation',
    'taxonomic_reference','systematic_review','narrative_review',
    'extension_guidance','regulatory_standard','expert_opinion'
  )),
  evidence_status text not null default 'discovered' check (evidence_status in (
    'discovered','source_located','passage_verified','curator_adjudicated',
    'expert_review_pending','expert_reviewed','validated','hold_full_text',
    'hold_conflict','hold_taxonomy','rejected_unsupported','deprecated'
  )),
  curator_disposition text not null default 'pending' check (curator_disposition in (
    'pending','accept_scoped','accept_descriptive_only','restrict',
    'hold_full_text','hold_conflict','hold_taxonomy','reject_unsupported'
  )),
  study_context jsonb not null default '{}'::jsonb,
  geographic_scope text not null,
  temporal_scope text,
  limitations text[] not null default '{}',
  contradictions text[] not null default '{}',
  curator_rationale text,
  content_hash text not null,
  created_at timestamptz not null default now(),
  created_by text,
  primary key (claim_id, claim_version)
);

create table if not exists l4_governance.claim_sources (
  claim_id text not null,
  claim_version integer not null,
  source_id text not null references l4_governance.sources(source_id),
  passage_location text,
  short_excerpt text check (short_excerpt is null or length(short_excerpt) <= 500),
  access_level text not null check (access_level in (
    'full_text','partial_full_text','abstract','indexed_excerpt','metadata_only','secondary_summary'
  )),
  supports_claim boolean not null,
  source_version text,
  extraction_notes text,
  created_at timestamptz not null default now(),
  created_by text,
  primary key (claim_id, claim_version, source_id, supports_claim),
  foreign key (claim_id, claim_version)
    references l4_governance.claims(claim_id, claim_version)
);

create table if not exists l4_governance.reviewers (
  reviewer_id uuid primary key default gen_random_uuid(),
  display_name text not null,
  credentials text not null,
  institution text,
  expertise_domains text[] not null default '{}',
  affiliation_reference text,
  active boolean not null default true,
  created_at timestamptz not null default now(),
  created_by text
);

create table if not exists l4_governance.review_events (
  review_event_id uuid primary key default gen_random_uuid(),
  claim_id text not null,
  claim_version integer not null,
  reviewer_id uuid not null references l4_governance.reviewers(reviewer_id),
  reviewer_role text not null,
  decision text not null check (decision in (
    'accept','accept_with_restriction','revise','reject','unresolved'
  )),
  rationale text not null check (length(trim(rationale)) >= 10),
  independence_declared boolean not null,
  conflict_declaration text,
  claim_content_hash text not null,
  reviewed_at timestamptz not null,
  signature_reference text,
  created_at timestamptz not null default now(),
  created_by text,
  foreign key (claim_id, claim_version)
    references l4_governance.claims(claim_id, claim_version)
);

create table if not exists l4_governance.audit_events (
  audit_event_id bigint generated always as identity primary key,
  table_name text not null,
  operation text not null check (operation in ('INSERT','UPDATE','DELETE')),
  record_key jsonb not null,
  old_record jsonb,
  new_record jsonb,
  actor text,
  occurred_at timestamptz not null default now()
);

-- Every governance table is private and protected. No browser-role policies/grants.
do $$
declare t text;
begin
  foreach t in array array['sources','claims','claim_sources','reviewers','review_events','audit_events'] loop
    execute format('alter table l4_governance.%I enable row level security', t);
    execute format('revoke all on l4_governance.%I from public, anon, authenticated', t);
    execute format('grant select, insert on l4_governance.%I to service_role', t);
  end loop;
end $$;

grant usage, select on all sequences in schema l4_governance to service_role;
alter default privileges in schema l4_governance revoke all on tables from public, anon, authenticated;
alter default privileges in schema l4_governance grant select, insert on tables to service_role;
alter default privileges in schema l4_governance grant usage, select on sequences to service_role;

-- Append-only review and audit records: no update/delete privilege and trigger-level guard.
create or replace function l4_governance.reject_immutable_mutation()
returns trigger language plpgsql set search_path = '' as $$
begin
  raise exception 'append-only governance record: % is prohibited', tg_op
    using errcode = '55000';
end;
$$;
revoke all on function l4_governance.reject_immutable_mutation() from public, anon, authenticated;

create trigger review_events_append_only
before update or delete on l4_governance.review_events
for each row execute function l4_governance.reject_immutable_mutation();
create trigger audit_events_append_only
before update or delete on l4_governance.audit_events
for each row execute function l4_governance.reject_immutable_mutation();

-- Audit mutable source/claim/reviewer/claim-source records. Review and audit rows are immutable.
create or replace function l4_governance.write_audit_event()
returns trigger language plpgsql security invoker set search_path = '' as $$
declare
  oldj jsonb;
  newj jsonb;
  keyj jsonb;
begin
  if tg_op <> 'INSERT' then oldj := to_jsonb(old); end if;
  if tg_op <> 'DELETE' then newj := to_jsonb(new); end if;
  keyj := coalesce(newj, oldj);
  insert into l4_governance.audit_events(table_name, operation, record_key, old_record, new_record, actor)
  values (tg_table_name, tg_op,
    case when tg_table_name = 'claims' then jsonb_build_object('claim_id',keyj->'claim_id','claim_version',keyj->'claim_version')
         when tg_table_name = 'claim_sources' then jsonb_build_object('claim_id',keyj->'claim_id','claim_version',keyj->'claim_version','source_id',keyj->'source_id')
         else coalesce(keyj->'source_id',keyj->'reviewer_id') end,
    oldj, newj, current_user);
  if tg_op = 'DELETE' then return old; else return new; end if;
end;
$$;
revoke all on function l4_governance.write_audit_event() from public, anon, authenticated;

create trigger sources_audit after insert or update or delete on l4_governance.sources
for each row execute function l4_governance.write_audit_event();
create trigger claims_audit after insert or update or delete on l4_governance.claims
for each row execute function l4_governance.write_audit_event();
create trigger claim_sources_audit after insert or update or delete on l4_governance.claim_sources
for each row execute function l4_governance.write_audit_event();
create trigger reviewers_audit after insert or update or delete on l4_governance.reviewers
for each row execute function l4_governance.write_audit_event();

-- RLS policies are deliberately service-role only. service_role also has BYPASSRLS.
-- No anon/authenticated policies are created; governance is backend-only.

create index if not exists claims_status_idx
  on l4_governance.claims(evidence_status, curator_disposition);
create index if not exists claims_crop_type_idx
  on l4_governance.claims(crop_key, claim_type);
create index if not exists claim_sources_source_idx
  on l4_governance.claim_sources(source_id);
create index if not exists review_events_claim_idx
  on l4_governance.review_events(claim_id, claim_version, reviewed_at desc);
create index if not exists audit_events_table_time_idx
  on l4_governance.audit_events(table_name, occurred_at desc);

commit;

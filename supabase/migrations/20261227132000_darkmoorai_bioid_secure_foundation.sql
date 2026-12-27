-- DarkmoorAI BioID foundation: encrypted biometric templates and auditable consent.
create schema if not exists bioid_private;
revoke all on schema bioid_private from public, anon, authenticated;
grant usage on schema bioid_private to service_role;

create table if not exists bioid_private.enrollments (
  id uuid primary key default gen_random_uuid(),
  farmer_id uuid not null references auth.users(id) on delete cascade,
  status text not null default 'pending'
    check (status in ('pending','enrolled','verification_required','revoked','deleted','manual_review')),
  template_ciphertext bytea,
  template_key_version smallint,
  model_id text,
  model_version text,
  consent_version text not null,
  consented_at timestamptz not null,
  enrolled_at timestamptz,
  revoked_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (farmer_id),
  check ((status = 'enrolled' and template_ciphertext is not null and template_key_version is not null and model_id is not null and model_version is not null) or status <> 'enrolled')
);

create table if not exists bioid_private.events (
  id uuid primary key default gen_random_uuid(),
  farmer_id uuid references auth.users(id) on delete set null,
  enrollment_id uuid references bioid_private.enrollments(id) on delete set null,
  event_type text not null check (event_type in ('consent_granted','enrollment_started','enrollment_succeeded','enrollment_failed','verification_succeeded','verification_failed','liveness_failed','manual_review','consent_withdrawn','template_deleted')),
  outcome text not null check (outcome in ('success','failure','pending','review')),
  reason_code text,
  model_id text,
  model_version text,
  request_id uuid not null default gen_random_uuid(),
  created_at timestamptz not null default now()
);

create index if not exists bioid_events_farmer_created_idx on bioid_private.events (farmer_id, created_at desc);
create index if not exists bioid_events_request_idx on bioid_private.events (request_id);

alter table bioid_private.enrollments enable row level security;
alter table bioid_private.events enable row level security;
-- No client policies by design. Only the trusted backend service role can access these tables.
revoke all on bioid_private.enrollments from public, anon, authenticated;
revoke all on bioid_private.events from public, anon, authenticated;
grant select, insert, update, delete on bioid_private.enrollments to service_role;
grant select, insert on bioid_private.events to service_role;

comment on schema bioid_private is 'Non-exposed storage for DarkmoorAI BioID sensitive biometric records.';
comment on table bioid_private.enrollments is 'Encrypted biometric templates only; never expose through Supabase Data API.';
comment on table bioid_private.events is 'Metadata-only biometric audit trail. Never store face images, embeddings, or identity numbers here.';

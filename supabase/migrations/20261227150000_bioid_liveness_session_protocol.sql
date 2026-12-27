-- DarkmoorAI BioID: short-lived liveness challenge session metadata.
-- This stores protocol state only, never images, video frames, or face embeddings.
create table if not exists bioid_private.liveness_sessions (
  id uuid primary key default gen_random_uuid(),
  farmer_id uuid not null references auth.users(id) on delete cascade,
  status text not null default 'issued'
    check (status in ('issued','expired','completed','failed','cancelled')),
  challenge_sequence jsonb not null
    check (jsonb_typeof(challenge_sequence) = 'array' and jsonb_array_length(challenge_sequence) between 2 and 4),
  nonce_hash bytea not null,
  attempt_count smallint not null default 0 check (attempt_count between 0 and 5),
  max_attempts smallint not null default 3 check (max_attempts between 1 and 5),
  issued_at timestamptz not null default now(),
  expires_at timestamptz not null,
  completed_at timestamptz,
  request_id uuid not null default gen_random_uuid(),
  created_at timestamptz not null default now(),
  check (expires_at > issued_at),
  check ((status = 'completed' and completed_at is not null) or status <> 'completed')
);
create index if not exists bioid_liveness_user_created_idx
  on bioid_private.liveness_sessions (farmer_id, created_at desc);
create index if not exists bioid_liveness_expiry_idx
  on bioid_private.liveness_sessions (expires_at)
  where status = 'issued';
alter table bioid_private.liveness_sessions enable row level security;
revoke all on bioid_private.liveness_sessions from public, anon, authenticated;
grant select, insert, update on bioid_private.liveness_sessions to service_role;
comment on table bioid_private.liveness_sessions is
  'Short-lived challenge metadata only. Never store selfies, video frames, embeddings, or biometric templates here.';

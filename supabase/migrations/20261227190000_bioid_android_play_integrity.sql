-- BioID Android Play Integrity: private attestation metadata and session-bound RPCs.
create table if not exists bioid_private.android_attestations (
  id uuid primary key default gen_random_uuid(),
  session_id uuid not null references bioid_private.liveness_sessions(id) on delete cascade,
  farmer_id uuid not null references auth.users(id) on delete cascade,
  token_digest bytea not null check (octet_length(token_digest) = 32),
  request_hash text not null check (length(request_hash) = 43),
  package_name text not null,
  certificate_sha256_digest text not null,
  app_recognition_verdict text not null,
  device_recognition_verdict text[] not null default '{}',
  app_licensing_verdict text,
  provider_timestamp_ms bigint not null,
  verified_at timestamptz not null default now(),
  constraint android_attestations_one_per_session unique(session_id),
  constraint android_attestations_token_unique unique(token_digest)
);
alter table bioid_private.android_attestations enable row level security;
revoke all on bioid_private.android_attestations from public, anon, authenticated;
grant select, insert on bioid_private.android_attestations to service_role;

create or replace function public.bioid_get_android_attestation_context(
  p_session_id uuid, p_farmer_id uuid, p_nonce_hash_hex text
)
returns table(session_id uuid, farmer_id uuid, challenge_sequence jsonb, expires_at timestamptz, status text)
language plpgsql security definer set search_path = ''
as $$
begin
  if p_nonce_hash_hex is null or p_nonce_hash_hex !~ '^[0-9a-f]{64}$' then return; end if;
  return query
  select s.id, s.farmer_id, s.challenge_sequence, s.expires_at, s.status
  from bioid_private.liveness_sessions s
  where s.id = p_session_id and s.farmer_id = p_farmer_id
    and s.nonce_hash = decode(p_nonce_hash_hex, 'hex')
    and s.status = 'issued' and s.expires_at > now()
  limit 1;
end;
$$;
revoke all on function public.bioid_get_android_attestation_context(uuid,uuid,text) from public, anon, authenticated;
grant execute on function public.bioid_get_android_attestation_context(uuid,uuid,text) to service_role;

create or replace function public.bioid_record_android_attestation(
  p_session_id uuid, p_farmer_id uuid, p_nonce_hash_hex text,
  p_token_digest_hex text, p_request_hash text, p_package_name text,
  p_certificate_sha256_digest text, p_app_recognition_verdict text,
  p_device_recognition_verdict text[], p_app_licensing_verdict text,
  p_provider_timestamp_ms bigint
)
returns table(attestation_id uuid, session_id uuid, verified_at timestamptz)
language plpgsql security definer set search_path = ''
as $$
declare
  v_session bioid_private.liveness_sessions%rowtype;
  v_id uuid;
  v_verified_at timestamptz;
begin
  if p_nonce_hash_hex is null or p_nonce_hash_hex !~ '^[0-9a-f]{64}$'
     or p_token_digest_hex is null or p_token_digest_hex !~ '^[0-9a-f]{64}$'
     or p_request_hash is null or length(p_request_hash) <> 43
     or p_package_name is null or p_certificate_sha256_digest is null
     or p_app_recognition_verdict <> 'PLAY_RECOGNIZED'
     or not ('MEETS_DEVICE_INTEGRITY' = any(coalesce(p_device_recognition_verdict, array[]::text[]))) then
    return;
  end if;
  select * into v_session from bioid_private.liveness_sessions s
  where s.id = p_session_id and s.farmer_id = p_farmer_id
    and s.nonce_hash = decode(p_nonce_hash_hex, 'hex')
    and s.status = 'issued' and s.expires_at > now()
  for update;
  if not found then return; end if;

  insert into bioid_private.android_attestations (
    session_id, farmer_id, token_digest, request_hash, package_name,
    certificate_sha256_digest, app_recognition_verdict,
    device_recognition_verdict, app_licensing_verdict, provider_timestamp_ms
  ) values (
    p_session_id, p_farmer_id, decode(p_token_digest_hex, 'hex'), p_request_hash,
    p_package_name, p_certificate_sha256_digest, p_app_recognition_verdict,
    coalesce(p_device_recognition_verdict, array[]::text[]), p_app_licensing_verdict,
    p_provider_timestamp_ms
  ) on conflict do nothing
  returning id, bioid_private.android_attestations.verified_at into v_id, v_verified_at;
  if v_id is null then return; end if;
  return query select v_id, p_session_id, v_verified_at;
end;
$$;
revoke all on function public.bioid_record_android_attestation(uuid,uuid,text,text,text,text,text,text,text[],text,bigint) from public, anon, authenticated;
grant execute on function public.bioid_record_android_attestation(uuid,uuid,text,text,text,text,text,text,text[],text,bigint) to service_role;

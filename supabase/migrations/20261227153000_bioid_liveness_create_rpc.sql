-- BioID liveness session creation is exposed only through a service-role RPC.
alter table bioid_private.liveness_sessions
  add column if not exists consent_version text,
  add column if not exists consented_at timestamptz;

create or replace function public.bioid_create_liveness_session(
  p_farmer_id uuid,
  p_challenge_sequence jsonb,
  p_nonce_hash_hex text,
  p_issued_at timestamptz,
  p_expires_at timestamptz,
  p_consent_version text,
  p_consented_at timestamptz
)
returns table(id uuid, status text, expires_at timestamptz, request_id uuid)
language plpgsql
security definer
set search_path = ''
as $$
begin
  if p_consent_version is null or length(trim(p_consent_version)) = 0 then
    raise exception 'consent version required';
  end if;
  if p_expires_at <= p_issued_at or p_expires_at > p_issued_at + interval '2 minutes' then
    raise exception 'invalid session expiry';
  end if;
  if jsonb_typeof(p_challenge_sequence) <> 'array'
     or jsonb_array_length(p_challenge_sequence) not between 2 and 4 then
    raise exception 'invalid challenge sequence';
  end if;
  return query
  insert into bioid_private.liveness_sessions (
    farmer_id, status, challenge_sequence, nonce_hash,
    attempt_count, max_attempts, issued_at, expires_at,
    consent_version, consented_at
  ) values (
    p_farmer_id, 'issued', p_challenge_sequence, decode(p_nonce_hash_hex, 'hex'),
    0, 3, p_issued_at, p_expires_at, p_consent_version, p_consented_at
  )
  returning bioid_private.liveness_sessions.id,
            bioid_private.liveness_sessions.status,
            bioid_private.liveness_sessions.expires_at,
            bioid_private.liveness_sessions.request_id;
end;
$$;

revoke all on function public.bioid_create_liveness_session(uuid,jsonb,text,timestamptz,timestamptz,text,timestamptz) from public, anon, authenticated;
grant execute on function public.bioid_create_liveness_session(uuid,jsonb,text,timestamptz,timestamptz,text,timestamptz) to service_role;

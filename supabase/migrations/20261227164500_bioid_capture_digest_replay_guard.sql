create table if not exists bioid_private.capture_submissions (
  id uuid primary key default gen_random_uuid(),
  session_id uuid not null references bioid_private.liveness_sessions(id) on delete cascade,
  farmer_id uuid not null references auth.users(id) on delete cascade,
  capture_digest bytea not null check (octet_length(capture_digest) = 32),
  received_at timestamptz not null default now(),
  unique (session_id, capture_digest)
);

alter table bioid_private.capture_submissions enable row level security;
revoke all on bioid_private.capture_submissions from public, anon, authenticated;
grant select, insert on bioid_private.capture_submissions to service_role;

create or replace function public.bioid_consume_liveness_attempt(
  p_session_id uuid,
  p_farmer_id uuid,
  p_nonce_hash_hex text,
  p_capture_digest_hex text
)
returns table(
  id uuid,
  status text,
  challenge_sequence jsonb,
  attempt_count smallint,
  max_attempts smallint,
  expires_at timestamptz
)
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_nonce bytea;
  v_digest bytea;
  v_session bioid_private.liveness_sessions%rowtype;
begin
  if p_nonce_hash_hex is null or p_nonce_hash_hex !~ '^[0-9a-fA-F]{64}$'
     or p_capture_digest_hex is null or p_capture_digest_hex !~ '^[0-9a-fA-F]{64}$' then
    raise exception 'invalid digest' using errcode = '22023';
  end if;
  v_nonce := decode(p_nonce_hash_hex, 'hex');
  v_digest := decode(p_capture_digest_hex, 'hex');

  select * into v_session
    from bioid_private.liveness_sessions s
   where s.id = p_session_id
     and s.farmer_id = p_farmer_id
     and s.nonce_hash = v_nonce
   for update;

  if not found or v_session.status <> 'issued' then
    return;
  end if;

  if v_session.expires_at <= now() then
    update bioid_private.liveness_sessions set status = 'expired' where id = p_session_id;
    return;
  end if;

  if v_session.attempt_count >= v_session.max_attempts then
    update bioid_private.liveness_sessions set status = 'failed' where id = p_session_id;
    return;
  end if;

  insert into bioid_private.capture_submissions(session_id, farmer_id, capture_digest)
  values (p_session_id, p_farmer_id, v_digest)
  on conflict (session_id, capture_digest) do nothing;

  if not found then
    return;
  end if;

  return query
  update bioid_private.liveness_sessions s
     set attempt_count = (s.attempt_count + 1)::smallint
   where s.id = p_session_id
  returning s.id, s.status, s.challenge_sequence,
            s.attempt_count, s.max_attempts, s.expires_at;
end;
$$;

revoke all on function public.bioid_consume_liveness_attempt(uuid,uuid,text,text) from public, anon, authenticated;
grant execute on function public.bioid_consume_liveness_attempt(uuid,uuid,text,text) to service_role;
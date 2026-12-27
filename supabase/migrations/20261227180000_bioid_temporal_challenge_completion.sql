create or replace function public.bioid_get_temporal_observations(
  p_session_id uuid,
  p_farmer_id uuid,
  p_nonce_hash_hex text
)
returns table (
  session_id uuid,
  challenge_sequence jsonb,
  session_status text,
  session_expires_at timestamptz,
  sequence_no smallint,
  received_at timestamptz,
  observation_ciphertext_hex text,
  model_id text,
  observation_set_digest text
)
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_nonce bytea;
  v_session bioid_private.liveness_sessions%rowtype;
  v_digest text;
begin
  if p_nonce_hash_hex is null or p_nonce_hash_hex !~ '^[0-9a-fA-F]{64}$' then
    raise exception 'invalid nonce hash' using errcode = '22023';
  end if;
  v_nonce := decode(p_nonce_hash_hex, 'hex');

  select * into v_session
    from bioid_private.liveness_sessions s
   where s.id = p_session_id
     and s.farmer_id = p_farmer_id
     and s.nonce_hash = v_nonce;

  if not found or v_session.status <> 'issued' or v_session.expires_at <= now() then
    return;
  end if;

  if exists (
    select 1 from bioid_private.live_frame_receipts f
     where f.session_id = p_session_id
       and f.observation_ciphertext is null
  ) then
    return;
  end if;

  select encode(sha256(convert_to(
    coalesce(string_agg(
      f.sequence_no::text || ':' || encode(f.observation_ciphertext, 'hex') || ':' ||
      to_char(f.received_at at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
      '|' order by f.sequence_no
    ), ''),
    'UTF8'
  )), 'hex')
  into v_digest
  from bioid_private.live_frame_receipts f
  where f.session_id = p_session_id;

  return query
  select v_session.id, v_session.challenge_sequence, v_session.status,
         v_session.expires_at, f.sequence_no, f.received_at,
         encode(f.observation_ciphertext, 'hex'), f.model_id, v_digest
    from bioid_private.live_frame_receipts f
   where f.session_id = p_session_id
   order by f.sequence_no;
end;
$$;

create or replace function public.bioid_finalize_temporal_challenge(
  p_session_id uuid,
  p_farmer_id uuid,
  p_nonce_hash_hex text,
  p_expected_observation_set_digest text,
  p_temporal_passed boolean,
  p_verified_actions jsonb
)
returns table (
  session_id uuid,
  session_status text,
  temporal_challenge_verified boolean,
  completed_at timestamptz
)
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_nonce bytea;
  v_session bioid_private.liveness_sessions%rowtype;
  v_current_digest text;
  v_now timestamptz := now();
begin
  if p_nonce_hash_hex is null or p_nonce_hash_hex !~ '^[0-9a-fA-F]{64}$'
     or p_expected_observation_set_digest is null
     or p_expected_observation_set_digest !~ '^[0-9a-f]{64}$'
     or p_temporal_passed is null
     or p_verified_actions is null
     or jsonb_typeof(p_verified_actions) <> 'array'
     or jsonb_array_length(p_verified_actions) > 4 then
    raise exception 'invalid temporal completion payload' using errcode = '22023';
  end if;
  v_nonce := decode(p_nonce_hash_hex, 'hex');

  select * into v_session
    from bioid_private.liveness_sessions s
   where s.id = p_session_id
     and s.farmer_id = p_farmer_id
     and s.nonce_hash = v_nonce
   for update;

  if not found or v_session.status <> 'issued' then
    return;
  end if;
  if v_session.expires_at <= v_now then
    update bioid_private.liveness_sessions
       set status = 'expired'
     where id = p_session_id;
    delete from bioid_private.live_frame_receipts where session_id = p_session_id;
    return;
  end if;

  if exists (
    select 1 from bioid_private.live_frame_receipts f
     where f.session_id = p_session_id
       and f.observation_ciphertext is null
  ) then
    return;
  end if;

  select encode(sha256(convert_to(
    coalesce(string_agg(
      f.sequence_no::text || ':' || encode(f.observation_ciphertext, 'hex') || ':' ||
      to_char(f.received_at at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),
      '|' order by f.sequence_no
    ), ''),
    'UTF8'
  )), 'hex')
  into v_current_digest
  from bioid_private.live_frame_receipts f
  where f.session_id = p_session_id;

  if v_current_digest <> p_expected_observation_set_digest then
    return;
  end if;

  update bioid_private.liveness_sessions
     set status = case when p_temporal_passed then 'completed' else 'failed' end,
         completed_at = v_now
   where id = p_session_id;

  delete from bioid_private.live_frame_receipts where session_id = p_session_id;

  return query
  select p_session_id,
         case when p_temporal_passed then 'completed' else 'failed' end::text,
         p_temporal_passed,
         v_now;
end;
$$;

revoke all on function public.bioid_get_temporal_observations(uuid,uuid,text) from public, anon, authenticated;
revoke all on function public.bioid_finalize_temporal_challenge(uuid,uuid,text,text,boolean,jsonb) from public, anon, authenticated;
grant execute on function public.bioid_get_temporal_observations(uuid,uuid,text) to service_role;
grant execute on function public.bioid_finalize_temporal_challenge(uuid,uuid,text,text,boolean,jsonb) to service_role;

alter table bioid_private.live_frame_receipts
  add column if not exists observation_ciphertext bytea,
  add column if not exists model_id text;

alter table bioid_private.live_frame_receipts
  add constraint live_frame_observation_ciphertext_size
  check (observation_ciphertext is null or octet_length(observation_ciphertext) between 29 and 4096);

alter table bioid_private.live_frame_receipts
  add constraint live_frame_model_id_size
  check (model_id is null or length(model_id) between 1 and 120);

create or replace function public.bioid_record_live_frame(
  p_session_id uuid,
  p_farmer_id uuid,
  p_nonce_hash_hex text,
  p_sequence_no integer,
  p_frame_digest_hex text,
  p_observation_ciphertext_hex text,
  p_model_id text
)
returns table (
  session_id uuid,
  accepted_sequence_no smallint,
  received_at timestamptz,
  frame_count bigint,
  session_expires_at timestamptz
)
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_nonce bytea;
  v_digest bytea;
  v_ciphertext bytea;
  v_session bioid_private.liveness_sessions%rowtype;
  v_expected integer;
  v_received timestamptz := now();
begin
  if p_nonce_hash_hex is null or p_nonce_hash_hex !~ '^[0-9a-fA-F]{64}$'
     or p_frame_digest_hex is null or p_frame_digest_hex !~ '^[0-9a-fA-F]{64}$'
     or p_observation_ciphertext_hex is null
     or length(p_observation_ciphertext_hex) < 58
     or length(p_observation_ciphertext_hex) > 8192
     or p_observation_ciphertext_hex !~ '^[0-9a-fA-F]+$'
     or mod(length(p_observation_ciphertext_hex), 2) <> 0
     or p_model_id is null or length(p_model_id) < 1 or length(p_model_id) > 120
     or p_sequence_no is null or p_sequence_no < 0 or p_sequence_no > 59 then
    raise exception 'invalid frame observation metadata' using errcode = '22023';
  end if;

  v_nonce := decode(p_nonce_hash_hex, 'hex');
  v_digest := decode(p_frame_digest_hex, 'hex');
  v_ciphertext := decode(p_observation_ciphertext_hex, 'hex');

  select * into v_session
    from bioid_private.liveness_sessions s
   where s.id = p_session_id
     and s.farmer_id = p_farmer_id
     and s.nonce_hash = v_nonce
   for update;

  if not found or v_session.status <> 'issued' then
    return;
  end if;
  if v_session.expires_at <= v_received then
    update bioid_private.liveness_sessions set status = 'expired' where id = p_session_id;
    delete from bioid_private.live_frame_receipts where session_id = p_session_id;
    return;
  end if;

  select coalesce(max(f.sequence_no) + 1, 0) into v_expected
    from bioid_private.live_frame_receipts f
   where f.session_id = p_session_id;

  if p_sequence_no <> v_expected then
    return;
  end if;

  insert into bioid_private.live_frame_receipts(
    session_id, farmer_id, sequence_no, frame_digest, received_at,
    observation_ciphertext, model_id
  ) values (
    p_session_id, p_farmer_id, p_sequence_no::smallint, v_digest, v_received,
    v_ciphertext, p_model_id
  )
  on conflict do nothing;

  if not found then
    return;
  end if;

  return query
  select p_session_id, p_sequence_no::smallint, v_received,
         (select count(*) from bioid_private.live_frame_receipts f where f.session_id = p_session_id),
         v_session.expires_at;
end;
$$;

revoke all on function public.bioid_record_live_frame(uuid,uuid,text,integer,text) from public, anon, authenticated, service_role;
revoke all on function public.bioid_record_live_frame(uuid,uuid,text,integer,text,text,text) from public, anon, authenticated;
grant execute on function public.bioid_record_live_frame(uuid,uuid,text,integer,text,text,text) to service_role;

comment on column bioid_private.live_frame_receipts.observation_ciphertext is
  'AES-256-GCM ciphertext of server-derived per-frame yaw/blink signals; never plaintext. Short-lived sensitive biometric-derived data.';
comment on column bioid_private.live_frame_receipts.model_id is
  'Pinned landmark model identifier used for this observation; metadata only.';

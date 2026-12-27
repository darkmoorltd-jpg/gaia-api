create table if not exists bioid_private.live_frame_receipts (
  id uuid primary key default gen_random_uuid(),
  session_id uuid not null references bioid_private.liveness_sessions(id) on delete cascade,
  farmer_id uuid not null references auth.users(id) on delete cascade,
  sequence_no smallint not null check (sequence_no between 0 and 59),
  frame_digest bytea not null check (octet_length(frame_digest) = 32),
  received_at timestamptz not null default now(),
  unique (session_id, sequence_no),
  unique (session_id, frame_digest)
);

alter table bioid_private.live_frame_receipts enable row level security;
revoke all on bioid_private.live_frame_receipts from public, anon, authenticated;
grant select, insert on bioid_private.live_frame_receipts to service_role;

create or replace function public.bioid_record_live_frame(
  p_session_id uuid,
  p_farmer_id uuid,
  p_nonce_hash_hex text,
  p_sequence_no integer,
  p_frame_digest_hex text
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
  v_session bioid_private.liveness_sessions%rowtype;
  v_expected integer;
  v_received timestamptz := now();
begin
  if p_nonce_hash_hex is null or p_nonce_hash_hex !~ '^[0-9a-fA-F]{64}$'
     or p_frame_digest_hex is null or p_frame_digest_hex !~ '^[0-9a-fA-F]{64}$'
     or p_sequence_no is null or p_sequence_no < 0 or p_sequence_no > 59 then
    raise exception 'invalid frame metadata' using errcode = '22023';
  end if;
  v_nonce := decode(p_nonce_hash_hex, 'hex');
  v_digest := decode(p_frame_digest_hex, 'hex');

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
    return;
  end if;

  select coalesce(max(f.sequence_no) + 1, 0) into v_expected
    from bioid_private.live_frame_receipts f
   where f.session_id = p_session_id;

  if p_sequence_no <> v_expected then
    return;
  end if;

  insert into bioid_private.live_frame_receipts(
    session_id, farmer_id, sequence_no, frame_digest, received_at
  ) values (
    p_session_id, p_farmer_id, p_sequence_no::smallint, v_digest, v_received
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

revoke all on function public.bioid_record_live_frame(uuid,uuid,text,integer,text) from public, anon, authenticated;
grant execute on function public.bioid_record_live_frame(uuid,uuid,text,integer,text) to service_role;

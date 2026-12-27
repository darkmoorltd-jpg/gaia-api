create or replace function public.bioid_consume_liveness_attempt(
  p_session_id uuid,
  p_farmer_id uuid,
  p_nonce_hash_hex text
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
begin
  if p_nonce_hash_hex is null or p_nonce_hash_hex !~ '^[0-9a-fA-F]{64}$' then
    raise exception 'invalid nonce hash' using errcode = '22023';
  end if;
  v_nonce := decode(p_nonce_hash_hex, 'hex');

  update bioid_private.liveness_sessions s
     set status = case
       when s.expires_at <= now() then 'expired'
       when s.attempt_count >= s.max_attempts then 'failed'
       else s.status
     end
   where s.id = p_session_id
     and s.farmer_id = p_farmer_id
     and s.nonce_hash = v_nonce
     and s.status = 'issued'
     and (s.expires_at <= now() or s.attempt_count >= s.max_attempts);

  return query
  update bioid_private.liveness_sessions s
     set attempt_count = (s.attempt_count + 1)::smallint
   where s.id = p_session_id
     and s.farmer_id = p_farmer_id
     and s.nonce_hash = v_nonce
     and s.status = 'issued'
     and s.expires_at > now()
     and s.attempt_count < s.max_attempts
  returning s.id, s.status, s.challenge_sequence,
            s.attempt_count, s.max_attempts, s.expires_at;
end;
$$;

revoke all on function public.bioid_consume_liveness_attempt(uuid,uuid,text) from public, anon, authenticated;
grant execute on function public.bioid_consume_liveness_attempt(uuid,uuid,text) to service_role;

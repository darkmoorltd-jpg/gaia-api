
create or replace function public.bioid_get_liveness_session(
  p_session_id uuid,
  p_farmer_id uuid
)
returns table(
  id uuid,
  status text,
  challenge_sequence jsonb,
  expires_at timestamptz,
  attempt_count smallint,
  max_attempts smallint
)
language sql
security definer
set search_path = ''
as $$
  select s.id, s.status, s.challenge_sequence, s.expires_at,
         s.attempt_count, s.max_attempts
  from bioid_private.liveness_sessions s
  where s.id = p_session_id and s.farmer_id = p_farmer_id
  limit 1;
$$;

create or replace function public.bioid_cancel_liveness_session(
  p_session_id uuid,
  p_farmer_id uuid
)
returns table(id uuid, status text)
language plpgsql
security definer
set search_path = ''
as $$
begin
  return query
  update bioid_private.liveness_sessions s
     set status = 'cancelled'
   where s.id = p_session_id
     and s.farmer_id = p_farmer_id
     and s.status = 'issued'
     and s.expires_at > now()
  returning s.id, s.status;
end;
$$;

revoke all on function public.bioid_get_liveness_session(uuid,uuid) from public, anon, authenticated;
revoke all on function public.bioid_cancel_liveness_session(uuid,uuid) from public, anon, authenticated;
grant execute on function public.bioid_get_liveness_session(uuid,uuid) to service_role;
grant execute on function public.bioid_cancel_liveness_session(uuid,uuid) to service_role;

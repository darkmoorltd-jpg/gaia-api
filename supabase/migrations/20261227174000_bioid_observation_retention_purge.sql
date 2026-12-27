create or replace function public.bioid_purge_expired_observations()
returns integer
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_deleted integer := 0;
begin
  update bioid_private.liveness_sessions
     set status = 'expired'
   where status = 'issued'
     and expires_at <= now();

  delete from bioid_private.live_frame_receipts f
   using bioid_private.liveness_sessions s
   where s.id = f.session_id
     and (
       s.status <> 'issued'
       or s.expires_at <= now()
       or f.received_at < now() - interval '2 minutes'
     );

  get diagnostics v_deleted = row_count;
  return v_deleted;
end;
$$;

revoke all on function public.bioid_purge_expired_observations() from public, anon, authenticated;
grant execute on function public.bioid_purge_expired_observations() to service_role;

select cron.schedule(
  'darkmoorai-bioid-expired-observation-purge',
  '* * * * *',
  'select public.bioid_purge_expired_observations();'
);

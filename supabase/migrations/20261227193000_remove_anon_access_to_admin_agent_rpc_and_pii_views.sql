-- No unauthenticated client may invoke administrative or agent SECURITY DEFINER RPCs.
do $$
declare r record;
begin
  for r in
    select p.oid::regprocedure as signature
    from pg_proc p join pg_namespace n on n.oid=p.pronamespace
    where n.nspname='public' and p.prosecdef
      and (p.proname like 'admin\_%' escape '\' or p.proname like 'agent\_%' escape '\')
  loop
    execute format('revoke all on function %s from public, anon', r.signature);
    execute format('grant execute on function %s to authenticated, service_role', r.signature);
  end loop;
end $$;

-- These legacy convenience views include government IDs, bank account numbers,
-- KYC images or personal scan history. They are not used by the current clients.
revoke all on public.agent_registrations_rich from public, anon, authenticated;
revoke all on public.farmer_scan_history_rich from public, anon, authenticated;
grant select on public.agent_registrations_rich to service_role;
grant select on public.farmer_scan_history_rich to service_role;
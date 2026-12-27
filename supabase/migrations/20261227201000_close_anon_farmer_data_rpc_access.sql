create or replace function public.can_access_farmer(p_farmer_id uuid)
returns boolean
language plpgsql
security definer
set search_path = public, auth
as $$
declare v_my_role text; v_my_state text; v_farmer_state text;
begin
  if auth.uid() is null or p_farmer_id is null then return false; end if;
  if public.is_admin() then return true; end if;
  if auth.uid() = p_farmer_id then return true; end if;

  select role, operating_state into v_my_role, v_my_state
  from public.user_profiles where user_id = auth.uid();

  if v_my_role = 'agent' then
    return exists (
      select 1 from public.farmer_registry
      where user_id = p_farmer_id and registered_by_agent = auth.uid()
    );
  end if;

  if v_my_role = 'ministry' and v_my_state is not null then
    select state into v_farmer_state from public.farmer_registry where user_id = p_farmer_id;
    return v_farmer_state = v_my_state;
  end if;

  return false;
end;
$$;
revoke all on function public.can_access_farmer(uuid) from public, anon;
grant execute on function public.can_access_farmer(uuid) to authenticated, service_role;

do $$
declare r record;
begin
  for r in
    select p.oid::regprocedure as signature
    from pg_proc p join pg_namespace n on n.oid=p.pronamespace
    where n.nspname='public' and p.proname in (
      'claim_staged_farmer','ensure_farm_for_farmer','farmer_my_data',
      'farmer_ndfr_complete','get_farm_polygon','get_farmer_card',
      'save_farm_polygon','update_farm_polygon',
      'ministry_farmer_full_profile','ministry_farmer_registry',
      'ministry_farmers_list','ministry_lookup_farmer','ministry_farmer_stats',
      'ministry_create_subsidy'
    )
  loop
    execute format('revoke all on function %s from public, anon', r.signature);
    execute format('grant execute on function %s to authenticated, service_role', r.signature);
  end loop;
end $$;

revoke all on function public.test_create_farmer(text,text,text,text,text) from public, anon, authenticated, service_role;
revoke all on function public.log_farmer_changes() from public, anon, authenticated, service_role;
revoke all on function public.tg_farmer_registry_lock_after_approval() from public, anon, authenticated, service_role;
revoke all on function public.tg_sync_agent_wallet_from_farmer() from public, anon, authenticated, service_role;
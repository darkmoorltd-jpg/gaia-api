-- Trigger functions are not API endpoints. Remove direct RPC execute grants.
revoke all on function public.enforce_verified_farmer_bvn() from public, anon, authenticated, service_role;
revoke all on function public.enforce_farmer_registry_bvn_proof() from public, anon, authenticated, service_role;
revoke all on function public.enforce_farmer_identity_cross_table_uniqueness() from public, anon, authenticated, service_role;
revoke all on function public.enforce_verified_farmer_nin() from public, anon, authenticated, service_role;
revoke all on function public.require_farmer_profile_bvn() from public, anon, authenticated, service_role;
revoke all on function public.sync_farmer_verification_farm_data() from public, anon, authenticated, service_role;

-- Agent operations are available only to signed-in clients (and trusted service-role jobs).
do $$
declare r record;
begin
  for r in
    select p.oid::regprocedure as signature
    from pg_proc p join pg_namespace n on n.oid=p.pronamespace
    where n.nspname='public'
      and p.proname in (
        'agent_complete_farmer_registration',
        'agent_list_farmer_farms',
        'agent_my_farmers',
        'agent_save_bank_accounts',
        'agent_save_bank_details',
        'agent_save_farm_polygon',
        'agent_set_primary_farm',
        'agent_delete_farm',
        'agent_lookup_farmer_by_phone',
        'agent_save_farmer_social',
        'agent_submit_verification'
      )
  loop
    execute format('revoke all on function %s from public, anon', r.signature);
    execute format('grant execute on function %s to authenticated, service_role', r.signature);
  end loop;
end $$;

-- Farmer verification and administrative review RPCs must never be callable by anon.
do $$
declare r record;
begin
  for r in
    select p.oid::regprocedure as signature
    from pg_proc p join pg_namespace n on n.oid=p.pronamespace
    where n.nspname='public'
      and p.proname in (
        'submit_verification',
        'admin_farmer_verification_detail',
        'admin_farmer_consent_audit',
        'admin_farmer_identity_audit',
        'admin_list_pending_verifications',
        'admin_approve_farmer_verification',
        'admin_reject_farmer_verification',
        'admin_save_verification_checklist',
        'admin_farmer_full_review'
      )
  loop
    execute format('revoke all on function %s from public, anon', r.signature);
    execute format('grant execute on function %s to authenticated', r.signature);
  end loop;
end $$;
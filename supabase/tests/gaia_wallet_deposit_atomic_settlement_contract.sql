-- Contract checks for wallet deposit settlement security boundaries.
do $$
begin
  if has_function_privilege('anon','public.wallet_deposit_settle(uuid,text,numeric,text,text)','execute')
     or has_function_privilege('authenticated','public.wallet_deposit_settle(uuid,text,numeric,text,text)','execute')
     or not has_function_privilege('service_role','public.wallet_deposit_settle(uuid,text,numeric,text,text)','execute') then
    raise exception 'wallet_deposit_settle_grants_invalid';
  end if;
  if has_function_privilege('anon','public.wallet_dva_deposit_settle(uuid,text,text,numeric,text,jsonb)','execute')
     or has_function_privilege('authenticated','public.wallet_dva_deposit_settle(uuid,text,text,numeric,text,jsonb)','execute')
     or not has_function_privilege('service_role','public.wallet_dva_deposit_settle(uuid,text,text,numeric,text,jsonb)','execute') then
    raise exception 'wallet_dva_deposit_settle_grants_invalid';
  end if;
  if not exists(select 1 from pg_indexes where schemaname='public' and indexname='wallet_deposit_provider_ref_uidx') then
    raise exception 'wallet_deposit_provider_ref_unique_index_missing';
  end if;
end $$;
create or replace function public.farmer_withdraw_data_consent(p_reason text default null)
returns uuid language plpgsql security definer set search_path=public as $$
declare v_latest public.farmer_data_consents%rowtype; v_id uuid; v_role text;
begin
  if auth.uid() is null then raise exception 'Authentication required'; end if;
  select role into v_role from public.user_profiles where user_id=auth.uid();
  if v_role <> 'farmer' then raise exception 'Only the farmer may withdraw their consent'; end if;
  select * into v_latest from public.farmer_data_consents
  where farmer_user_id=auth.uid() and record_type in ('sensitive_data_consent','sensitive_data_withdrawal')
  order by captured_at desc limit 1;
  if not found or v_latest.record_type <> 'sensitive_data_consent' or v_latest.status <> 'granted' then
    raise exception 'No active optional sensitive-data consent exists';
  end if;
  insert into public.farmer_data_consents(
    farmer_user_id,captured_by_agent,status,record_type,privacy_notice_version,terms_version,
    method,language,affirmative_attestation,bvn_provider_disclosure_accepted,
    bvn_provider_disclosure_acknowledged,notice_hash,terms_hash,statement,
    sensitive_data_explicit,sensitive_data_categories
  ) values(
    auth.uid(),null,'withdrawn','sensitive_data_withdrawal',v_latest.privacy_notice_version,v_latest.terms_version,
    'electronic',v_latest.language,true,false,false,v_latest.notice_hash,v_latest.terms_hash,
    'Farmer initiated withdrawal of optional sensitive-data consent. Reason: '||coalesce(nullif(trim(p_reason),''),'not specified'),
    false,v_latest.sensitive_data_categories
  ) returning id into v_id;

  update public.farmer_verifications
  set disability = null,
      kyc_data = coalesce(kyc_data,'{}'::jsonb) #- '{farm_data,disability}' #- '{farm_data,vulnerability_status}'
  where user_id=auth.uid();

  update public.farmer_registry
  set disability = null, vulnerability_status = '{}'::text[]
  where user_id=auth.uid();

  update public.user_profiles
  set disability = null, vulnerability_status = '{}'::text[]
  where user_id=auth.uid();

  return v_id;
end $$;
revoke all on function public.farmer_withdraw_data_consent(text) from public,anon;
grant execute on function public.farmer_withdraw_data_consent(text) to authenticated;
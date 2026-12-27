alter table public.farmer_data_consents
  alter column captured_by_agent drop not null;

create or replace function public.farmer_withdraw_data_consent(p_reason text default null)
returns uuid
language plpgsql
security definer
set search_path = public
as $$
declare v_latest public.farmer_data_consents%rowtype;
declare v_id uuid;
declare v_role text;
begin
  if auth.uid() is null then raise exception 'Authentication required'; end if;
  select role into v_role from public.user_profiles where user_id = auth.uid();
  if v_role <> 'farmer' then raise exception 'Only the farmer may withdraw their consent'; end if;
  select * into v_latest
  from public.farmer_data_consents
  where farmer_user_id = auth.uid() and status = 'granted'
  order by captured_at desc limit 1;
  if not found then raise exception 'No active consent record exists'; end if;
  insert into public.farmer_data_consents (
    farmer_user_id, captured_by_agent, status, privacy_notice_version, terms_version,
    method, language, affirmative_attestation, bvn_provider_disclosure_accepted,
    notice_hash, terms_hash, statement, sensitive_data_explicit, sensitive_data_categories
  ) values (
    auth.uid(), null, 'withdrawn', v_latest.privacy_notice_version, v_latest.terms_version,
    'electronic', v_latest.language, true, false,
    v_latest.notice_hash, v_latest.terms_hash,
    'Farmer initiated withdrawal of consent. Reason: ' || coalesce(nullif(trim(p_reason),''),'not specified'),
    false, '{}'
  ) returning id into v_id;
  update public.user_profiles set ndpa_consent = false, ndpa_consent_at = now()
  where user_id = auth.uid();
  update public.farmer_registry set ndpa_consent = false, ndpa_consent_at = now()
  where user_id = auth.uid();
  return v_id;
end;
$$;
revoke all on function public.farmer_withdraw_data_consent(text) from public, anon;
grant execute on function public.farmer_withdraw_data_consent(text) to authenticated;
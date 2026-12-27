create or replace function public.agent_record_farmer_consent(
  p_farmer_id uuid,
  p_privacy_notice_version text,
  p_terms_version text,
  p_method text,
  p_language text,
  p_bvn_provider_disclosure_accepted boolean,
  p_notice_hash text,
  p_terms_hash text,
  p_statement text
) returns uuid
language plpgsql
security definer
set search_path = public
as $$
declare v_id uuid;
begin
  if auth.uid() is null then raise exception 'Authentication required'; end if;
  if not exists (
    select 1 from public.user_profiles a
    where a.user_id = auth.uid() and a.role = 'agent'
  ) then raise exception 'Only an authorised field agent may attest assisted consent'; end if;
  if not exists (
    select 1 from public.user_profiles f
    where f.user_id = p_farmer_id
      and f.role = 'farmer'
      and f.registered_by_agent_id = auth.uid()
  ) then raise exception 'Farmer is not registered by this agent'; end if;
  if p_privacy_notice_version <> 'GAIA-PRIVACY-2026-12-27'
    or p_terms_version <> 'GAIA-TERMS-2026-12-27' then
    raise exception 'The current privacy notice and terms must be accepted';
  end if;
  if position(p_privacy_notice_version in coalesce(p_notice_hash,'')) = 0
    or position(p_terms_version in coalesce(p_terms_hash,'')) = 0 then
    raise exception 'The complete current legal documents must be presented before consent is recorded';
  end if;
  if p_method not in ('agent_attested_in_person','electronic','assisted_readout') then
    raise exception 'Invalid consent method';
  end if;
  if coalesce(length(trim(p_statement)),0) < 40 then
    raise exception 'Consent statement evidence is required';
  end if;
  if coalesce(p_bvn_provider_disclosure_accepted,false) is not true then
    raise exception 'Separate BVN provider disclosure acceptance is required';
  end if;
  insert into public.farmer_data_consents (
    farmer_user_id, captured_by_agent, privacy_notice_version, terms_version,
    method, language, affirmative_attestation, bvn_provider_disclosure_accepted,
    notice_hash, terms_hash, statement
  ) values (
    p_farmer_id, auth.uid(), p_privacy_notice_version, p_terms_version,
    p_method, coalesce(nullif(p_language,''),'en'), true,
    true, md5(p_notice_hash), md5(p_terms_hash), p_statement
  ) returning id into v_id;
  update public.user_profiles set ndpa_consent = true, ndpa_consent_at = now()
  where user_id = p_farmer_id;
  update public.farmer_registry set ndpa_consent = true, ndpa_consent_at = now()
  where user_id = p_farmer_id;
  return v_id;
end;
$$;
revoke all on function public.agent_record_farmer_consent(uuid,text,text,text,text,boolean,text,text,text) from public, anon;
grant execute on function public.agent_record_farmer_consent(uuid,text,text,text,text,boolean,text,text,text) to authenticated;
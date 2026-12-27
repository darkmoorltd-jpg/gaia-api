alter table public.farmer_data_consents
  add column if not exists sensitive_data_explicit boolean not null default false,
  add column if not exists sensitive_data_categories text[] not null default '{}';

create or replace function public.agent_record_farmer_sensitive_consent(
  p_farmer_id uuid,
  p_categories text[],
  p_statement text
) returns uuid
language plpgsql
security definer
set search_path = public
as $$
declare v_latest public.farmer_data_consents%rowtype;
declare v_id uuid;
begin
  if auth.uid() is null then raise exception 'Authentication required'; end if;
  if not exists (
    select 1 from public.user_profiles a
    where a.user_id = auth.uid() and a.role = 'agent'
  ) then raise exception 'Only an authorised field agent may attest assisted consent'; end if;
  if not exists (
    select 1 from public.user_profiles f
    where f.user_id = p_farmer_id and f.role = 'farmer'
      and f.registered_by_agent_id = auth.uid()
  ) then raise exception 'Farmer is not registered by this agent'; end if;
  if coalesce(array_length(p_categories,1),0) = 0
    or not (p_categories <@ array['disability','vulnerability_status']::text[]) then
    raise exception 'Invalid sensitive data categories';
  end if;
  if coalesce(length(trim(p_statement)),0) < 40 then
    raise exception 'Explicit consent evidence is required';
  end if;
  select * into v_latest from public.farmer_data_consents
  where farmer_user_id = p_farmer_id and status = 'granted'
    and privacy_notice_version = 'GAIA-PRIVACY-2026-12-27'
  order by captured_at desc limit 1;
  if not found then raise exception 'Current privacy notice consent is required first'; end if;
  insert into public.farmer_data_consents (
    farmer_user_id, captured_by_agent, status, privacy_notice_version, terms_version,
    method, language, affirmative_attestation, bvn_provider_disclosure_accepted,
    notice_hash, terms_hash, statement, sensitive_data_explicit, sensitive_data_categories
  ) values (
    p_farmer_id, auth.uid(), 'granted', v_latest.privacy_notice_version, v_latest.terms_version,
    'agent_attested_in_person', v_latest.language, true, false,
    v_latest.notice_hash, v_latest.terms_hash, p_statement, true, p_categories
  ) returning id into v_id;
  return v_id;
end;
$$;
revoke all on function public.agent_record_farmer_sensitive_consent(uuid,text[],text) from public, anon;
grant execute on function public.agent_record_farmer_sensitive_consent(uuid,text[],text) to authenticated;

create or replace function public.admin_farmer_consent_audit(p_farmer_id uuid)
returns json
language plpgsql
security definer
set search_path = public
as $$
declare v_history json;
declare v_latest json;
begin
  if not public.is_admin() then raise exception 'admin only'; end if;
  select coalesce(json_agg(json_build_object(
    'id', c.id,
    'status', c.status,
    'privacy_notice_version', c.privacy_notice_version,
    'terms_version', c.terms_version,
    'consent_version', c.terms_version,
    'method', c.method,
    'timestamp', c.captured_at,
    'ip_address', c.ip_address,
    'captured_by_agent', c.captured_by_agent,
    'language', c.language,
    'bvn_provider_disclosure_accepted', c.bvn_provider_disclosure_accepted,
    'sensitive_data_explicit', c.sensitive_data_explicit,
    'sensitive_data_categories', c.sensitive_data_categories,
    'notice_hash', c.notice_hash,
    'terms_hash', c.terms_hash,
    'statement', c.statement
  ) order by c.captured_at desc), '[]'::json)
  into v_history
  from public.farmer_data_consents c
  where c.farmer_user_id = p_farmer_id;
  select to_json(c) into v_latest
  from public.farmer_data_consents c
  where c.farmer_user_id = p_farmer_id
  order by c.captured_at desc limit 1;
  return json_build_object(
    'valid', coalesce((v_latest->>'status') = 'granted'
      and v_latest->>'privacy_notice_version' = 'GAIA-PRIVACY-2026-12-27'
      and v_latest->>'terms_version' = 'GAIA-TERMS-2026-12-27', false),
    'current_privacy_version', 'GAIA-PRIVACY-2026-12-27',
    'current_terms_version', 'GAIA-TERMS-2026-12-27',
    'latest', v_latest,
    'history', v_history
  );
end;
$$;

create or replace function public.admin_farmer_identity_audit(p_farmer_id uuid)
returns json
language plpgsql
security definer
set search_path = public
as $$
declare v_registry record;
declare v_profile record;
begin
  if not public.is_admin() then raise exception 'admin only'; end if;
  select nin_verified, bvn_verified, bvn_verified_at, bvn_verification_provider
  into v_registry from public.farmer_registry where user_id = p_farmer_id;
  select bvn_verified, bvn_verified_at, bvn_verification_provider
  into v_profile from public.user_profiles where user_id = p_farmer_id;
  return json_build_object(
    'nin_verified', coalesce(v_registry.nin_verified,false),
    'bvn_verified', coalesce(v_registry.bvn_verified, v_profile.bvn_verified, false),
    'bvn_verified_at', coalesce(v_registry.bvn_verified_at, v_profile.bvn_verified_at),
    'bvn_provider', coalesce(v_registry.bvn_verification_provider, v_profile.bvn_verification_provider)
  );
end;
$$;
revoke all on function public.admin_farmer_identity_audit(uuid) from public, anon;
grant execute on function public.admin_farmer_identity_audit(uuid) to authenticated;
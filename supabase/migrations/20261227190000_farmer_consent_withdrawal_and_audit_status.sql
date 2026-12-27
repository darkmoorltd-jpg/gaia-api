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
    auth.uid(), auth.uid(), 'withdrawn', v_latest.privacy_notice_version, v_latest.terms_version,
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

create or replace function public.admin_farmer_consent_audit(p_farmer_id uuid)
returns json
language plpgsql
security definer
set search_path = public
as $$
declare v_history json;
declare v_latest json;
declare v_sensitive json;
declare v_latest_event json;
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
    and c.bvn_provider_disclosure_accepted = true
  order by c.captured_at desc limit 1;

  select to_json(c) into v_sensitive
  from public.farmer_data_consents c
  where c.farmer_user_id = p_farmer_id
    and c.sensitive_data_explicit = true
  order by c.captured_at desc limit 1;

  select to_json(c) into v_latest_event
  from public.farmer_data_consents c
  where c.farmer_user_id = p_farmer_id
  order by c.captured_at desc limit 1;

  return json_build_object(
    'valid', coalesce((v_latest_event->>'status') = 'granted'
      and v_latest_event->>'privacy_notice_version' = 'GAIA-PRIVACY-2026-12-27'
      and v_latest_event->>'terms_version' = 'GAIA-TERMS-2026-12-27', false),
    'status', coalesce(v_latest_event->>'status','not_recorded'),
    'current_privacy_version', 'GAIA-PRIVACY-2026-12-27',
    'current_terms_version', 'GAIA-TERMS-2026-12-27',
    'latest', v_latest,
    'latest_sensitive', v_sensitive,
    'latest_event', v_latest_event,
    'history', v_history
  );
end;
$$;
revoke all on function public.admin_farmer_consent_audit(uuid) from public, anon;
grant execute on function public.admin_farmer_consent_audit(uuid) to authenticated;
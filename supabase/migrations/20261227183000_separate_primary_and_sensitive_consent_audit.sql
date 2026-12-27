create or replace function public.admin_farmer_consent_audit(p_farmer_id uuid)
returns json
language plpgsql
security definer
set search_path = public
as $$
declare v_history json;
declare v_latest json;
declare v_sensitive json;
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

  return json_build_object(
    'valid', coalesce((v_latest->>'status') = 'granted'
      and v_latest->>'privacy_notice_version' = 'GAIA-PRIVACY-2026-12-27'
      and v_latest->>'terms_version' = 'GAIA-TERMS-2026-12-27', false),
    'current_privacy_version', 'GAIA-PRIVACY-2026-12-27',
    'current_terms_version', 'GAIA-TERMS-2026-12-27',
    'latest', v_latest,
    'latest_sensitive', v_sensitive,
    'history', v_history
  );
end;
$$;
revoke all on function public.admin_farmer_consent_audit(uuid) from public, anon;
grant execute on function public.admin_farmer_consent_audit(uuid) to authenticated;
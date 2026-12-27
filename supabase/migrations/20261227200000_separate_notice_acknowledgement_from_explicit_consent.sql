alter table public.user_profiles
  add column if not exists ndpa_notice_acknowledged boolean not null default false,
  add column if not exists ndpa_notice_acknowledged_at timestamptz;
alter table public.farmer_registry
  add column if not exists ndpa_notice_acknowledged boolean not null default false,
  add column if not exists ndpa_notice_acknowledged_at timestamptz;
update public.user_profiles set ndpa_notice_acknowledged=true,
  ndpa_notice_acknowledged_at=coalesce(ndpa_consent_at,now())
where ndpa_consent=true and ndpa_notice_acknowledged=false;
update public.farmer_registry set ndpa_notice_acknowledged=true,
  ndpa_notice_acknowledged_at=coalesce(ndpa_consent_at,now())
where ndpa_consent=true and ndpa_notice_acknowledged=false;

alter table public.farmer_data_consents
  add column if not exists record_type text not null default 'registration_acknowledgement',
  add column if not exists bvn_provider_disclosure_acknowledged boolean not null default false;
update public.farmer_data_consents set bvn_provider_disclosure_acknowledged=true
where bvn_provider_disclosure_accepted=true;
alter table public.farmer_data_consents drop constraint if exists farmer_data_consents_status_check;
alter table public.farmer_data_consents add constraint farmer_data_consents_status_check
  check (status in ('acknowledged','granted','withdrawn','superseded'));
alter table public.farmer_data_consents drop constraint if exists farmer_data_consents_record_type_check;
alter table public.farmer_data_consents add constraint farmer_data_consents_record_type_check
  check (record_type in ('registration_acknowledgement','sensitive_data_consent','sensitive_data_withdrawal'));

drop function if exists public.agent_record_farmer_consent(uuid,text,text,text,text,boolean,text,text,text);
create function public.agent_record_farmer_consent(
  p_farmer_id uuid,p_privacy_notice_version text,p_terms_version text,p_method text,p_language text,
  p_bvn_provider_disclosure_acknowledged boolean,p_notice_hash text,p_terms_hash text,p_statement text
) returns uuid language plpgsql security definer set search_path=public as $$
declare v_id uuid;
begin
  if auth.uid() is null then raise exception 'Authentication required'; end if;
  if not exists(select 1 from public.user_profiles a where a.user_id=auth.uid() and a.role='agent') then
    raise exception 'Only an authorised field agent may attest assisted notice delivery';
  end if;
  if not exists(select 1 from public.user_profiles f where f.user_id=p_farmer_id and f.role='farmer' and f.registered_by_agent_id=auth.uid()) then
    raise exception 'Farmer is not registered by this agent';
  end if;
  if p_privacy_notice_version <> 'GAIA-PRIVACY-2026-12-27' or p_terms_version <> 'GAIA-TERMS-2026-12-27' then
    raise exception 'The current privacy notice and terms must be acknowledged';
  end if;
  if position(p_privacy_notice_version in coalesce(p_notice_hash,''))=0 or position(p_terms_version in coalesce(p_terms_hash,''))=0 then
    raise exception 'The complete current legal documents must be presented before acknowledgement is recorded';
  end if;
  if p_method not in ('agent_attested_in_person','electronic','assisted_readout') then raise exception 'Invalid acknowledgement method'; end if;
  if coalesce(length(trim(p_statement)),0)<40 then raise exception 'Acknowledgement evidence is required'; end if;
  if p_bvn_provider_disclosure_acknowledged is not true then raise exception 'The BVN verification disclosure must be acknowledged'; end if;
  insert into public.farmer_data_consents(
    farmer_user_id,captured_by_agent,status,record_type,privacy_notice_version,terms_version,
    method,language,affirmative_attestation,bvn_provider_disclosure_accepted,
    bvn_provider_disclosure_acknowledged,notice_hash,terms_hash,statement
  ) values(
    p_farmer_id,auth.uid(),'acknowledged','registration_acknowledgement',p_privacy_notice_version,p_terms_version,
    p_method,coalesce(nullif(p_language,''),'en'),true,false,true,md5(p_notice_hash),md5(p_terms_hash),p_statement
  ) returning id into v_id;
  update public.user_profiles set ndpa_notice_acknowledged=true,ndpa_notice_acknowledged_at=now(),ndpa_consent=false where user_id=p_farmer_id;
  update public.farmer_registry set ndpa_notice_acknowledged=true,ndpa_notice_acknowledged_at=now(),ndpa_consent=false where user_id=p_farmer_id;
  return v_id;
end $$;
revoke all on function public.agent_record_farmer_consent(uuid,text,text,text,text,boolean,text,text,text) from public,anon;
grant execute on function public.agent_record_farmer_consent(uuid,text,text,text,text,boolean,text,text,text) to authenticated,service_role;

create or replace function public.agent_record_farmer_sensitive_consent(p_farmer_id uuid,p_categories text[],p_statement text)
returns uuid language plpgsql security definer set search_path=public as $$
declare v_latest public.farmer_data_consents%rowtype; v_id uuid;
begin
  if auth.uid() is null then raise exception 'Authentication required'; end if;
  if not exists(select 1 from public.user_profiles a where a.user_id=auth.uid() and a.role='agent') then raise exception 'Only an authorised field agent may attest assisted consent'; end if;
  if not exists(select 1 from public.user_profiles f where f.user_id=p_farmer_id and f.role='farmer' and f.registered_by_agent_id=auth.uid()) then raise exception 'Farmer is not registered by this agent'; end if;
  if coalesce(array_length(p_categories,1),0)=0 or not (p_categories <@ array['disability','vulnerability_status']::text[]) then raise exception 'Invalid sensitive data categories'; end if;
  if coalesce(length(trim(p_statement)),0)<40 then raise exception 'Explicit consent evidence is required'; end if;
  select * into v_latest from public.farmer_data_consents
  where farmer_user_id=p_farmer_id and record_type='registration_acknowledgement'
    and status in ('acknowledged','granted') and privacy_notice_version='GAIA-PRIVACY-2026-12-27'
  order by captured_at desc limit 1;
  if not found then raise exception 'Current privacy notice acknowledgement is required first'; end if;
  insert into public.farmer_data_consents(
    farmer_user_id,captured_by_agent,status,record_type,privacy_notice_version,terms_version,
    method,language,affirmative_attestation,bvn_provider_disclosure_accepted,
    bvn_provider_disclosure_acknowledged,notice_hash,terms_hash,statement,
    sensitive_data_explicit,sensitive_data_categories
  ) values(
    p_farmer_id,auth.uid(),'granted','sensitive_data_consent',v_latest.privacy_notice_version,v_latest.terms_version,
    'agent_attested_in_person',v_latest.language,true,false,false,v_latest.notice_hash,v_latest.terms_hash,
    p_statement,true,p_categories
  ) returning id into v_id;
  return v_id;
end $$;
revoke all on function public.agent_record_farmer_sensitive_consent(uuid,text[],text) from public,anon;
grant execute on function public.agent_record_farmer_sensitive_consent(uuid,text[],text) to authenticated,service_role;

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
  return v_id;
end $$;
revoke all on function public.farmer_withdraw_data_consent(text) from public,anon;
grant execute on function public.farmer_withdraw_data_consent(text) to authenticated;

create or replace function public.admin_farmer_consent_audit(p_farmer_id uuid)
returns json language plpgsql security definer set search_path=public as $$
declare v_history json; v_latest json; v_sensitive json; v_latest_event json;
begin
  if not public.is_admin() then raise exception 'admin only'; end if;
  select coalesce(json_agg(json_build_object(
    'id',c.id,'status',c.status,'record_type',c.record_type,
    'privacy_notice_version',c.privacy_notice_version,'terms_version',c.terms_version,
    'consent_version',c.terms_version,'method',c.method,'timestamp',c.captured_at,
    'ip_address',c.ip_address,'captured_by_agent',c.captured_by_agent,'language',c.language,
    'bvn_provider_disclosure_acknowledged',c.bvn_provider_disclosure_acknowledged,
    'sensitive_data_explicit',c.sensitive_data_explicit,'sensitive_data_categories',c.sensitive_data_categories,
    'notice_hash',c.notice_hash,'terms_hash',c.terms_hash,'statement',c.statement
  ) order by c.captured_at desc),'[]'::json) into v_history
  from public.farmer_data_consents c where c.farmer_user_id=p_farmer_id;
  select to_json(c) into v_latest from public.farmer_data_consents c
  where c.farmer_user_id=p_farmer_id and c.record_type='registration_acknowledgement'
  order by c.captured_at desc limit 1;
  select to_json(c) into v_sensitive from public.farmer_data_consents c
  where c.farmer_user_id=p_farmer_id and c.record_type in ('sensitive_data_consent','sensitive_data_withdrawal')
  order by c.captured_at desc limit 1;
  select to_json(c) into v_latest_event from public.farmer_data_consents c
  where c.farmer_user_id=p_farmer_id order by c.captured_at desc limit 1;
  return json_build_object(
    'valid',coalesce((v_latest->>'status') in ('acknowledged','granted')
      and v_latest->>'privacy_notice_version'='GAIA-PRIVACY-2026-12-27'
      and v_latest->>'terms_version'='GAIA-TERMS-2026-12-27',false),
    'status',coalesce(v_latest->>'status','not_recorded'),
    'current_privacy_version','GAIA-PRIVACY-2026-12-27',
    'current_terms_version','GAIA-TERMS-2026-12-27',
    'latest',v_latest,'latest_sensitive',v_sensitive,'latest_event',v_latest_event,'history',v_history
  );
end $$;
revoke all on function public.admin_farmer_consent_audit(uuid) from public,anon;
grant execute on function public.admin_farmer_consent_audit(uuid) to authenticated,service_role;

create or replace function public.farmer_my_consent_status()
returns json language plpgsql security definer set search_path=public as $$
declare v_profile record; v_sensitive json; v_active boolean:=false;
begin
  if auth.uid() is null then raise exception 'Authentication required'; end if;
  select ndpa_notice_acknowledged,ndpa_notice_acknowledged_at
  into v_profile from public.user_profiles where user_id=auth.uid();
  select to_json(c) into v_sensitive from public.farmer_data_consents c
  where c.farmer_user_id=auth.uid()
    and c.record_type in ('sensitive_data_consent','sensitive_data_withdrawal')
  order by c.captured_at desc limit 1;
  v_active:=coalesce(v_sensitive->>'record_type'='sensitive_data_consent' and v_sensitive->>'status'='granted',false);
  return json_build_object(
    'notice_acknowledged',coalesce(v_profile.ndpa_notice_acknowledged,false),
    'notice_acknowledged_at',v_profile.ndpa_notice_acknowledged_at,
    'sensitive_consent_active',v_active,
    'sensitive_data_categories',case when v_active then v_sensitive->'sensitive_data_categories' else '[]'::json end
  );
end $$;
revoke all on function public.farmer_my_consent_status() from public,anon;
grant execute on function public.farmer_my_consent_status() to authenticated;
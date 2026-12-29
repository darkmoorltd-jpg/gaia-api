create or replace function public.identity_country_jurisdiction_detail(p_country_code character)
returns jsonb language plpgsql security definer
set search_path = pg_catalog, public, auth
as $function$
declare v_actor uuid := auth.uid(); v_profile jsonb; v_capabilities jsonb; v_submissions jsonb;
begin
 if v_actor is null then raise exception 'IDENTITY_COUNTRY_DETAIL_AUTH_REQUIRED' using errcode='42501'; end if;
 if not public.has_warehouse_role(array['super_admin']::text[]) and not exists (
  select 1 from public.identity_onboarding_admin_assignments a where a.admin_user_id=v_actor
   and a.country_code=p_country_code and a.active and a.revoked_at is null
 ) then raise exception 'IDENTITY_COUNTRY_DETAIL_COUNTRY_ADMIN_REQUIRED' using errcode='42501'; end if;
 select to_jsonb(p) into v_profile from public.country_jurisdiction_profiles p where p.country_code=p_country_code;
 if v_profile is null then raise exception 'IDENTITY_COUNTRY_DETAIL_NOT_FOUND' using errcode='P0002'; end if;
 select coalesce(jsonb_agg(to_jsonb(c) order by c.capability_key),'[]'::jsonb) into v_capabilities
 from public.country_operational_capabilities c where c.country_code=p_country_code;
 select coalesce(jsonb_agg(jsonb_build_object('id',c.id,'country_code',c.country_code,'revision',c.revision,
  'configuration',c.configuration,'legal_evidence_reference',c.legal_evidence_reference,'status',c.status,
  'submitted_by',c.submitted_by,'submitted_at',c.submitted_at,'reviewed_by',c.reviewed_by,'reviewed_at',c.reviewed_at,
  'review_reason_code',c.review_reason_code,'review_notes',c.review_notes) order by c.revision desc),'[]'::jsonb)
 into v_submissions from public.identity_country_configurations c where c.country_code=p_country_code;
 return jsonb_build_object('country_code',p_country_code,'profile',v_profile,'capabilities',v_capabilities,'submissions',v_submissions);
end;$function$;
revoke all on function public.identity_country_jurisdiction_detail(character) from public,anon;
grant execute on function public.identity_country_jurisdiction_detail(character) to authenticated;

create or replace function public.identity_global_audit_feed(p_country_code character default null,p_limit integer default 100,p_offset integer default 0)
returns jsonb language plpgsql security definer
set search_path = pg_catalog, public, auth
as $function$
declare v_actor uuid := auth.uid(); v_rows jsonb; v_total bigint;
begin
 if v_actor is null then raise exception 'IDENTITY_AUDIT_AUTH_REQUIRED' using errcode='42501'; end if;
 if p_limit < 1 or p_limit > 250 or p_offset < 0 then raise exception 'IDENTITY_AUDIT_INVALID_PAGINATION' using errcode='22023'; end if;
 if not public.has_warehouse_role(array['super_admin']::text[]) and (p_country_code is null or not exists(
  select 1 from public.identity_onboarding_admin_assignments a where a.admin_user_id=v_actor and a.country_code=p_country_code and a.active and a.revoked_at is null
 )) then raise exception 'IDENTITY_AUDIT_COUNTRY_SCOPE_REQUIRED' using errcode='42501'; end if;
 with events as (
  select e.id::text event_id,e.country_code,'country_configuration'::text domain,e.action,e.actor_user_id,e.reason_code,e.notes,e.created_at,e.configuration_id::text resource_id,e.revision
  from public.identity_country_config_events e where p_country_code is null or e.country_code=p_country_code
  union all
  select a.id::text,a.country_code,'country_admin_assignment'::text,a.action,a.actor_user_id,a.reason_code,a.notes,a.created_at,a.assignment_id::text,null::integer
  from public.identity_admin_assignment_events a where p_country_code is null or a.country_code=p_country_code
  union all
  select x.id::text,x.country_code,'country_configuration_activation'::text,'activated'::text,x.activated_by,null::text,null::text,x.activated_at,x.configuration_id::text,x.revision
  from public.identity_country_config_activations x where p_country_code is null or x.country_code=p_country_code
 ) select count(*) into v_total from events;
 with events as (
  select e.id::text event_id,e.country_code,'country_configuration'::text domain,e.action,e.actor_user_id,e.reason_code,e.notes,e.created_at,e.configuration_id::text resource_id,e.revision
  from public.identity_country_config_events e where p_country_code is null or e.country_code=p_country_code
  union all
  select a.id::text,a.country_code,'country_admin_assignment'::text,a.action,a.actor_user_id,a.reason_code,a.notes,a.created_at,a.assignment_id::text,null::integer
  from public.identity_admin_assignment_events a where p_country_code is null or a.country_code=p_country_code
  union all
  select x.id::text,x.country_code,'country_configuration_activation'::text,'activated'::text,x.activated_by,null::text,null::text,x.activated_at,x.configuration_id::text,x.revision
  from public.identity_country_config_activations x where p_country_code is null or x.country_code=p_country_code
 )
 select coalesce(jsonb_agg(jsonb_build_object('id',event_id,'country_code',country_code,'domain',domain,'action',action,
  'actor_user_id',actor_user_id,'reason_code',reason_code,'notes',notes,'created_at',created_at,'resource_id',resource_id,'revision',revision)
  order by created_at desc),'[]'::jsonb) into v_rows
 from (select * from events order by created_at desc limit p_limit offset p_offset) page;
 return jsonb_build_object('events',v_rows,'total',v_total,'limit',p_limit,'offset',p_offset);
end;$function$;
revoke all on function public.identity_global_audit_feed(character,integer,integer) from public,anon;
grant execute on function public.identity_global_audit_feed(character,integer,integer) to authenticated;
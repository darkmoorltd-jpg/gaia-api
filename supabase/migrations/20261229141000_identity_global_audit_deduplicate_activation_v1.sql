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
 ) select count(*) into v_total from events;
 with events as (
  select e.id::text event_id,e.country_code,'country_configuration'::text domain,e.action,e.actor_user_id,e.reason_code,e.notes,e.created_at,e.configuration_id::text resource_id,e.revision
  from public.identity_country_config_events e where p_country_code is null or e.country_code=p_country_code
  union all
  select a.id::text,a.country_code,'country_admin_assignment'::text,a.action,a.actor_user_id,a.reason_code,a.notes,a.created_at,a.assignment_id::text,null::integer
  from public.identity_admin_assignment_events a where p_country_code is null or a.country_code=p_country_code
 )
 select coalesce(jsonb_agg(jsonb_build_object('id',event_id,'country_code',country_code,'domain',domain,'action',action,
  'actor_user_id',actor_user_id,'reason_code',reason_code,'notes',notes,'created_at',created_at,'resource_id',resource_id,'revision',revision)
  order by created_at desc),'[]'::jsonb) into v_rows
 from (select * from events order by created_at desc limit p_limit offset p_offset) page;
 return jsonb_build_object('events',v_rows,'total',v_total,'limit',p_limit,'offset',p_offset);
end;$function$;
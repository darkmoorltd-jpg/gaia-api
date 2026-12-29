-- GAIA Global Identity: platform readiness is independent of provider verification.
-- "platform_ready" means GAIA administration and workflow infrastructure is available.
-- It does NOT mean jurisdiction-specific legal review or government identity providers are verified.

create table if not exists public.identity_jurisdiction_platform_registry (
  country_code text primary key references public.country_jurisdiction_profiles(country_code) on delete restrict,
  platform_status text not null default 'platform_ready' check (platform_status in ('platform_ready','suspended')),
  legal_requirements_status text not null default 'not_assessed'
    check (legal_requirements_status in ('not_assessed','evidence_submitted','under_review','approved')),
  provider_integration_status text not null default 'deferred'
    check (provider_integration_status in ('deferred','in_progress','verified')),
  enabled_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  updated_by uuid null
);

insert into public.identity_jurisdiction_platform_registry(country_code, platform_status, legal_requirements_status, provider_integration_status)
select country_code, 'platform_ready', 'not_assessed', 'deferred'
from public.country_jurisdiction_profiles
on conflict (country_code) do nothing;

create table if not exists public.identity_jurisdiction_platform_events (
  id uuid primary key default gen_random_uuid(),
  country_code text not null references public.identity_jurisdiction_platform_registry(country_code) on delete restrict,
  action text not null check (action in ('platform_enabled','platform_suspended')),
  actor_user_id uuid not null,
  reason_code text not null,
  notes text null,
  created_at timestamptz not null default now()
);

alter table public.identity_jurisdiction_platform_registry enable row level security;
alter table public.identity_jurisdiction_platform_events enable row level security;
revoke all on public.identity_jurisdiction_platform_registry from public, anon, authenticated;
revoke all on public.identity_jurisdiction_platform_events from public, anon, authenticated;

create or replace function public.identity_platform_readiness_list(p_country_code character default null)
returns jsonb language plpgsql security definer set search_path=pg_catalog,public,auth
as $function$
declare v_actor uuid:=auth.uid(); v_is_super boolean; v_rows jsonb; v_total bigint; v_ready bigint;
begin
 if v_actor is null then raise exception 'IDENTITY_PLATFORM_AUTH_REQUIRED' using errcode='42501'; end if;
 v_is_super:=public.has_warehouse_role(array['super_admin']::text[]);
 if not v_is_super and p_country_code is not null and not exists(
   select 1 from public.identity_onboarding_admin_assignments a where a.admin_user_id=v_actor
   and a.country_code=p_country_code and a.active and a.revoked_at is null
 ) then raise exception 'IDENTITY_PLATFORM_COUNTRY_SCOPE_REQUIRED' using errcode='42501'; end if;
 select count(*),count(*) filter(where r.platform_status='platform_ready') into v_total,v_ready
 from public.identity_jurisdiction_platform_registry r
 where (p_country_code is null or r.country_code=p_country_code)
 and (v_is_super or exists(select 1 from public.identity_onboarding_admin_assignments a
   where a.admin_user_id=v_actor and a.country_code=r.country_code and a.active and a.revoked_at is null));
 select coalesce(jsonb_agg(jsonb_build_object('country_code',r.country_code,'platform_status',r.platform_status,
 'platform_ready',r.platform_status='platform_ready','legal_requirements_status',r.legal_requirements_status,
 'provider_integration_status',r.provider_integration_status,'enabled_at',r.enabled_at,'updated_at',r.updated_at)
 order by r.country_code),'[]'::jsonb) into v_rows from public.identity_jurisdiction_platform_registry r
 where (p_country_code is null or r.country_code=p_country_code)
 and (v_is_super or exists(select 1 from public.identity_onboarding_admin_assignments a
   where a.admin_user_id=v_actor and a.country_code=r.country_code and a.active and a.revoked_at is null));
 return jsonb_build_object('total_jurisdictions',v_total,'platform_ready_jurisdictions',v_ready,
 'provider_verification_deferred',true,'jurisdictions',v_rows);
end;$function$;

create or replace function public.identity_platform_set_status(
  p_country_code character,p_platform_status text,p_reason_code text,p_notes text default null
) returns jsonb language plpgsql security definer
set search_path = pg_catalog, public, auth
as $function$
declare v_actor uuid:=auth.uid(); v_row public.identity_jurisdiction_platform_registry%rowtype;
begin
  if v_actor is null then raise exception 'IDENTITY_PLATFORM_AUTH_REQUIRED' using errcode='42501'; end if;
  if not public.has_warehouse_role(array['super_admin']::text[]) then
    raise exception 'IDENTITY_PLATFORM_SUPER_ADMIN_REQUIRED' using errcode='42501';
  end if;
  if p_platform_status not in ('platform_ready','suspended') then
    raise exception 'IDENTITY_PLATFORM_INVALID_STATUS' using errcode='22023';
  end if;
  if p_reason_code !~ '^[A-Z0-9_.-]{3,64}$' then
    raise exception 'IDENTITY_PLATFORM_INVALID_REASON' using errcode='22023';
  end if;
  update public.identity_jurisdiction_platform_registry
    set platform_status=p_platform_status,updated_at=now(),updated_by=v_actor
    where country_code=p_country_code returning * into v_row;
  if not found then raise exception 'IDENTITY_PLATFORM_COUNTRY_NOT_FOUND' using errcode='P0002'; end if;
  insert into public.identity_jurisdiction_platform_events(country_code,action,actor_user_id,reason_code,notes)
    values(p_country_code,case when p_platform_status='platform_ready' then 'platform_enabled' else 'platform_suspended' end,
      v_actor,p_reason_code,left(p_notes,2000));
  return jsonb_build_object('country_code',v_row.country_code,'platform_status',v_row.platform_status,
    'legal_requirements_status',v_row.legal_requirements_status,
    'provider_integration_status',v_row.provider_integration_status,'updated_at',v_row.updated_at);
end;
$function$;

revoke all on function public.identity_platform_readiness_list(character) from public,anon;
revoke all on function public.identity_platform_set_status(character,text,text,text) from public,anon;
grant execute on function public.identity_platform_readiness_list(character) to authenticated;
grant execute on function public.identity_platform_set_status(character,text,text,text) to authenticated;
comment on table public.identity_jurisdiction_platform_registry is
  'GAIA platform availability per jurisdiction. Platform readiness is distinct from legal approval and provider verification.';

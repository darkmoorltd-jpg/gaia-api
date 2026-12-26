-- GAIA AnimalID + AquacultureID authenticated case storage
-- Applied to Supabase project pxvtvuwlpzwlkdoxjrep on 2026-12-26.
-- Backend verifies the Supabase JWT and supplies its sub as p_owner.
-- Public RPCs are executable only by service_role; service credentials never enter mobile.

create schema if not exists gaia_casework;
create table if not exists gaia_casework.domain_cases (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null,
  domain text not null check (domain in ('veterinary','aquaculture')),
  case_reference text not null unique,
  species_label text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  intake_payload jsonb not null default '{}'::jsonb,
  diagnostic_result jsonb,
  diagnostic_run_id uuid,
  diagnostic_status text not null default 'not_run'
    check (diagnostic_status in ('not_run','differential_available','insufficient_verified_knowledge','failed')),
  constraint domain_cases_payload_object check (jsonb_typeof(intake_payload)='object')
);
create index if not exists domain_cases_owner_domain_created_idx
  on gaia_casework.domain_cases(owner_id,domain,created_at desc);
alter table gaia_casework.domain_cases enable row level security;
revoke all on schema gaia_casework from public, anon, authenticated;
grant usage on schema gaia_casework to service_role;
revoke all on gaia_casework.domain_cases from public, anon, authenticated;
grant select,insert,update on gaia_casework.domain_cases to service_role;

create or replace function public.gaia_domain_case_submit(p_owner uuid,p_domain text,p_payload jsonb)
returns jsonb language plpgsql security definer set search_path='' as $$
declare d text; cid uuid; ref text; result jsonb; run_id uuid; status_text text;
  symptoms jsonb; absents jsonb; normalized_payload jsonb;
begin
  d:=case when lower(coalesce(p_domain,'')) in ('animal','animalid','vet','veterinary','veterinaryid') then 'veterinary'
          when lower(coalesce(p_domain,'')) in ('aqua','aquaculture','aquacultureid') then 'aquaculture' else null end;
  if p_owner is null or d is null or jsonb_typeof(coalesce(p_payload,'{}'::jsonb)) <> 'object' then
    raise exception 'Invalid case submission';
  end if;
  if length(coalesce(p_payload->>'symptoms','')) > 8000
     or length(coalesce(p_payload->>'presenting_complaint','')) > 8000 then
    raise exception 'Case description too long';
  end if;
  ref := upper(case when d='veterinary' then 'VET' else 'AQUA' end) || '-' ||
         to_char(clock_timestamp(),'YYMMDDHH24MISS') || '-' || upper(substr(replace(gen_random_uuid()::text,'-',''),1,6));
  insert into gaia_casework.domain_cases(owner_id,domain,case_reference,species_label,intake_payload)
  values(p_owner,d,ref,nullif(btrim(coalesce(p_payload->>'species','')),''),p_payload)
  returning id into cid;
  symptoms := case when jsonb_typeof(p_payload->'symptoms')='array' then p_payload->'symptoms'
    when nullif(btrim(coalesce(p_payload->>'symptoms','')),'') is not null then jsonb_build_array(btrim(p_payload->>'symptoms'))
    else '[]'::jsonb end;
  absents := case when jsonb_typeof(p_payload->'absent_symptoms')='array' then p_payload->'absent_symptoms' else '[]'::jsonb end;
  normalized_payload := p_payload || jsonb_build_object('symptoms',symptoms,'absent_symptoms',absents);
  result := gaia_knowledge.differential_diagnose_v3(d,normalized_payload);
  run_id := gaia_knowledge.persist_differential_run(d,p_owner,cid,normalized_payload,result);
  status_text := case when jsonb_array_length(coalesce(result->'candidates','[]'::jsonb)) > 0
    then 'differential_available' else 'insufficient_verified_knowledge' end;
  update gaia_casework.domain_cases set diagnostic_result=result,diagnostic_run_id=run_id,
    diagnostic_status=status_text,updated_at=now() where id=cid and owner_id=p_owner;
  return jsonb_build_object('case_id',cid,'case_reference',ref,'domain',d,
    'diagnostic_status',status_text,'diagnostic_run_id',run_id,'result',result);
end; $$;

create or replace function public.gaia_domain_case_history(p_owner uuid,p_domain text default null,p_limit integer default 30)
returns jsonb language sql security definer set search_path='' as $$
  select coalesce(jsonb_agg(to_jsonb(x) order by x.created_at desc),'[]'::jsonb)
  from (select id,owner_id,domain,case_reference,species_label,created_at,updated_at,
      intake_payload,diagnostic_result,diagnostic_run_id,diagnostic_status
    from gaia_casework.domain_cases where owner_id=p_owner
      and (p_domain is null or domain=case when lower(p_domain) in ('animal','animalid','vet','veterinary','veterinaryid') then 'veterinary'
        when lower(p_domain) in ('aqua','aquaculture','aquacultureid') then 'aquaculture' else null end)
    order by created_at desc limit greatest(1,least(coalesce(p_limit,30),100))) x;
$$;
revoke all on function public.gaia_domain_case_submit(uuid,text,jsonb) from public,anon,authenticated;
revoke all on function public.gaia_domain_case_history(uuid,text,integer) from public,anon,authenticated;
grant execute on function public.gaia_domain_case_submit(uuid,text,jsonb) to service_role;
grant execute on function public.gaia_domain_case_history(uuid,text,integer) to service_role;
